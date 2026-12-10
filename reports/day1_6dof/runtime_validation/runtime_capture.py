#!/usr/bin/env python3
"""
MANTRA ROV - Gazebo Sim Runtime Telemetry Capture Suite
File: reports/day1_6dof/runtime_validation/runtime_capture.py

Spawns Gazebo Sim headless with the local underwater world,
runs standardized hydrodynamic test procedures (buoyancy heave, surge step,
pendulum roll decay, and multi-axis impulses), captures high-frequency odometry
and ground-truth states, and serializes raw telemetry to runtime_data/*.csv.
"""

import os
import sys
import time
import math
import subprocess
import re
import numpy as np

# Gazebo Transport & Protobuf
from gz.transport13 import Node
from gz.msgs10.entity_wrench_pb2 import EntityWrench
from gz.msgs10.entity_pb2 import Entity
from gz.msgs10.pose_pb2 import Pose
from gz.msgs10.boolean_pb2 import Boolean
from gz.msgs10.odometry_pb2 import Odometry
from gz.msgs10.double_pb2 import Double

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, "runtime_data")
os.makedirs(DATA_DIR, exist_ok=True)

WS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
WORLD_PATH = os.path.join(WS_DIR, "src", "bluerov2_gz", "worlds", "bluerov2_heavy_underwater.world")


def quat_to_euler(x, y, z, w):
    """Converts quaternion [x, y, z, w] to Euler angles [roll, pitch, yaw] in radians."""
    sinr_cosp = 2.0 * (w * x + y * z)
    cosr_cosp = 1.0 - 2.0 * (x * x + y * y)
    roll = math.atan2(sinr_cosp, cosr_cosp)

    sinp = 2.0 * (w * y - z * x)
    if abs(sinp) >= 1.0:
        pitch = math.copysign(math.pi / 2.0, sinp)
    else:
        pitch = math.asin(sinp)

    siny_cosp = 2.0 * (w * z + x * y)
    cosy_cosp = 1.0 - 2.0 * (y * y + z * z)
    yaw = math.atan2(siny_cosp, cosy_cosp)

    return roll, pitch, yaw


class GazeboRuntimeCapture:
    def __init__(self):
        self.node = None
        self.gz_proc = None
        self.current_records = []
        self.is_recording = False
        self.t_start_sim = None
        self.current_t_rel = 0.0
        self.base_link_id = 12

        self.wrench_persistent_pub = None
        self.wrench_clear_pub = None
        self.wrench_pub = None

        # Applied input tracking for logging
        self.applied_wrench = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]

    def _odometry_cb(self, msg: Odometry):
        if not self.is_recording:
            return

        t_sim = msg.header.stamp.sec + msg.header.stamp.nsec * 1e-9
        if self.t_start_sim is None:
            self.t_start_sim = t_sim

        t_rel = t_sim - self.t_start_sim
        self.current_t_rel = t_rel

        # Pose in world ENU
        px = msg.pose.position.x
        py = msg.pose.position.y
        pz = msg.pose.position.z

        qx = msg.pose.orientation.x
        qy = msg.pose.orientation.y
        qz = msg.pose.orientation.z
        qw = msg.pose.orientation.w

        roll_enu, pitch_enu, yaw_enu = quat_to_euler(qx, qy, qz, qw)

        # Twist in body FLU
        vx_flu = msg.twist.linear.x
        vy_flu = msg.twist.linear.y
        vz_flu = msg.twist.linear.z

        wx_flu = msg.twist.angular.x
        wy_flu = msg.twist.angular.y
        wz_flu = msg.twist.angular.z

        # Transform to Fossen FRD (x forward, y right, z down)
        u_frd = vx_flu
        v_frd = -vy_flu
        w_frd = -vz_flu

        p_frd = wx_flu
        q_frd = -wy_flu
        r_frd = -wz_flu

        # Transform to Fossen NED position
        x_ned = py
        y_ned = px
        z_ned = -pz
        phi_frd = roll_enu
        theta_frd = -pitch_enu
        psi_frd = -yaw_enu + math.pi * 0.5

        rec = {
            't_sim': t_sim,
            't_rel': t_rel,
            'pos_enu_x': px, 'pos_enu_y': py, 'pos_enu_z': pz,
            'quat_x': qx, 'quat_y': qy, 'quat_z': qz, 'quat_w': qw,
            'roll_enu': roll_enu, 'pitch_enu': pitch_enu, 'yaw_enu': yaw_enu,
            'vel_flu_x': vx_flu, 'vel_flu_y': vy_flu, 'vel_flu_z': vz_flu,
            'rate_flu_x': wx_flu, 'rate_flu_y': wy_flu, 'rate_flu_z': wz_flu,
            'pos_ned_x': x_ned, 'pos_ned_y': y_ned, 'pos_ned_z': z_ned,
            'phi_frd': phi_frd, 'theta_frd': theta_frd, 'psi_frd': psi_frd,
            'u_frd': u_frd, 'v_frd': v_frd, 'w_frd': w_frd,
            'p_frd': p_frd, 'q_frd': q_frd, 'r_frd': r_frd,
            'tau_fx': self.applied_wrench[0],
            'tau_fy': self.applied_wrench[1],
            'tau_fz': self.applied_wrench[2],
            'tau_tx': self.applied_wrench[3],
            'tau_ty': self.applied_wrench[4],
            'tau_tz': self.applied_wrench[5],
        }
        self.current_records.append(rec)

    def start_gazebo(self, world_path=WORLD_PATH, headless=True):
        cmd = ['gz', 'sim', '-v', '1', '-r']
        if headless:
            cmd.append('-s')
        cmd.append(world_path)

        print(f"Starting Gazebo Sim ({'headless' if headless else 'GUI'}): {' '.join(cmd)}")
        self.gz_proc = subprocess.Popen(cmd)
        time.sleep(3.5)
        print("Gazebo Sim initialized.")

        # Initialize transport AFTER Gazebo Sim is active
        self.node = Node()
        self.wrench_persistent_pub = self.node.advertise(
            '/world/bluerov2_heavy_underwater/wrench/persistent', EntityWrench)
        self.wrench_clear_pub = self.node.advertise(
            '/world/bluerov2_heavy_underwater/wrench/clear', Entity)
        self.wrench_pub = self.node.advertise(
            '/world/bluerov2_heavy_underwater/wrench', EntityWrench)

        self.node.subscribe(Odometry, '/model/bluerov2_heavy/odometry', self._odometry_cb)

        # Determine base_link entity id
        try:
            out = subprocess.check_output(['gz', 'model', '-m', 'bluerov2_heavy'], timeout=3).decode()
            m = re.search(r'Link \[(\d+)\]\s+- Name: base_link', out)
            if m:
                self.base_link_id = int(m.group(1))
                print(f"Discovered bluerov2_heavy::base_link entity ID: {self.base_link_id}")
        except Exception as e:
            print(f"Using default base_link ID ({self.base_link_id}): {e}")

        # Transport discovery handshake
        time.sleep(1.0)

    def stop_gazebo(self):
        if self.gz_proc:
            print("Stopping Gazebo Sim process...")
            self.gz_proc.terminate()
            try:
                self.gz_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.gz_proc.kill()
            self.gz_proc = None
            time.sleep(1.0)
            print("Gazebo Sim stopped.")

    def set_pose(self, x=0.0, y=0.0, z=-2.0, roll=0.0, pitch=0.0, yaw=0.0):
        req = Pose()
        req.name = 'bluerov2_heavy'
        req.position.x = float(x)
        req.position.y = float(y)
        req.position.z = float(z)

        cy = math.cos(yaw * 0.5)
        sy = math.sin(yaw * 0.5)
        cp = math.cos(pitch * 0.5)
        sp = math.sin(pitch * 0.5)
        cr = math.cos(roll * 0.5)
        sr = math.sin(roll * 0.5)

        req.orientation.w = cr * cp * cy + sr * sp * sy
        req.orientation.x = sr * cp * cy - cr * sp * sy
        req.orientation.y = cr * sp * cy + sr * cp * sy
        req.orientation.z = cr * cp * sy - sr * sp * cy

        ok, res = self.node.request('/world/bluerov2_heavy_underwater/set_pose', req, Pose, Boolean, 2000)
        return ok and res.data

    def apply_wrench(self, fx=0.0, fy=0.0, fz=0.0, tx=0.0, ty=0.0, tz=0.0):
        self.applied_wrench = [fx, fy, fz, tx, ty, tz]
        is_zero = (fx == 0.0 and fy == 0.0 and fz == 0.0 and tx == 0.0 and ty == 0.0 and tz == 0.0)

        ent = Entity()
        ent.id = self.base_link_id
        ent.name = 'bluerov2_heavy::base_link'
        ent.type = 3  # LINK
        self.wrench_clear_pub.publish(ent)
        time.sleep(0.05)

        if not is_zero:
            ew = EntityWrench()
            ew.entity.id = self.base_link_id
            ew.entity.name = 'bluerov2_heavy::base_link'
            ew.entity.type = 3  # LINK
            ew.wrench.force.x = float(fx)
            ew.wrench.force.y = float(fy)
            ew.wrench.force.z = float(fz)
            ew.wrench.torque.x = float(tx)
            ew.wrench.torque.y = float(ty)
            ew.wrench.torque.z = float(tz)
            # Publish EXACTLY ONCE to avoid multiple persistent wrench accumulation
            self.wrench_persistent_pub.publish(ew)

    def save_csv(self, filename):
        filepath = os.path.join(DATA_DIR, filename)
        if not self.current_records:
            print(f"Warning: No records captured for {filename}")
            return filepath

        keys = list(self.current_records[0].keys())
        with open(filepath, 'w') as f:
            f.write(','.join(keys) + '\n')
            for r in self.current_records:
                row = [str(r[k]) for k in keys]
                f.write(','.join(row) + '\n')

        print(f"Saved {len(self.current_records)} samples to: {filepath}")
        return filepath

    # =========================================================================
    # EXPERIMENTS
    # =========================================================================

    def run_test1_baseline(self, duration_sim=6.0):
        print("\n" + "=" * 70)
        print("RUNNING TEST 1: ZERO-INPUT BASELINE (FREE BUOYANT HEAVE)")
        print("=" * 70)
        self.set_pose(x=0.0, y=0.0, z=-2.0, roll=0.0, pitch=0.0, yaw=0.0)
        self.apply_wrench(0, 0, 0, 0, 0, 0)
        time.sleep(0.5)

        self.current_records = []
        self.t_start_sim = None
        self.current_t_rel = 0.0
        self.is_recording = True

        while self.current_t_rel < duration_sim:
            time.sleep(0.02)

        self.is_recording = False
        return self.save_csv("test1_baseline.csv")

    def run_test2_buoyancy_heave(self, duration_sim=12.0):
        print("\n" + "=" * 70)
        print("RUNNING TEST 2: HEAVE RISE & TERMINAL BUOYANT VELOCITY (z=-4.0m to surface)")
        print("=" * 70)
        self.set_pose(x=0.0, y=0.0, z=-4.0, roll=0.0, pitch=0.0, yaw=0.0)
        self.apply_wrench(0, 0, 0, 0, 0, 0)
        time.sleep(0.5)

        self.current_records = []
        self.t_start_sim = None
        self.current_t_rel = 0.0
        self.is_recording = True

        while self.current_t_rel < duration_sim:
            time.sleep(0.02)

        self.is_recording = False
        return self.save_csv("test2_buoyancy_heave.csv")

    def run_test3_surge_step(self, duration_sim=10.0):
        print("\n" + "=" * 70)
        print("RUNNING TEST 3: SURGE STEP FORCE (Fx = +20N for 5s, 0N for 5s)")
        print("=" * 70)
        self.set_pose(x=0.0, y=0.0, z=-2.5, roll=0.0, pitch=0.0, yaw=0.0)
        self.apply_wrench(0, 0, 0, 0, 0, 0)
        time.sleep(0.5)

        self.current_records = []
        self.t_start_sim = None
        self.current_t_rel = 0.0
        self.is_recording = True

        applied_step = False
        stopped_step = False

        while self.current_t_rel < duration_sim:
            t = self.current_t_rel
            if t >= 0.5 and not applied_step:
                print(f"[Sim t={t:.2f}s] Applying Persistent Step Force Fx = +20.0 N")
                self.apply_wrench(fx=20.0, fy=0.0, fz=0.0)
                applied_step = True
            elif t >= 5.5 and not stopped_step:
                print(f"[Sim t={t:.2f}s] Releasing Step Force Fx = 0.0 N (Braking phase)")
                self.apply_wrench(fx=0.0, fy=0.0, fz=0.0)
                stopped_step = True
            time.sleep(0.01)

        self.is_recording = False
        self.apply_wrench(0, 0, 0, 0, 0, 0)
        return self.save_csv("test3_surge_step.csv")

    def run_test4_roll_pitch_decay(self, duration_sim=8.0):
        print("\n" + "=" * 70)
        print("RUNNING TEST 4: ROLL FREE-DECAY PENDULUM (Roll = +10 deg initial tilt)")
        print("=" * 70)
        self.set_pose(x=0.0, y=0.0, z=-2.5, roll=math.radians(10.0), pitch=0.0, yaw=0.0)
        self.apply_wrench(0, 0, 0, 0, 0, 0)
        time.sleep(0.5)

        self.current_records = []
        self.t_start_sim = None
        self.current_t_rel = 0.0
        self.is_recording = True

        while self.current_t_rel < duration_sim:
            time.sleep(0.02)

        self.is_recording = False
        return self.save_csv("test4_roll_pitch_decay.csv")

    def run_test5_coordinate_axes(self, duration_sim=9.0):
        print("\n" + "=" * 70)
        print("RUNNING TEST 5: COORDINATE AXES & SIGN CONSISTENCY (Sequential Impulses)")
        print("=" * 70)
        self.set_pose(x=0.0, y=0.0, z=-3.0, roll=0.0, pitch=0.0, yaw=0.0)
        self.apply_wrench(0, 0, 0, 0, 0, 0)
        time.sleep(0.5)

        self.current_records = []
        self.t_start_sim = None
        self.current_t_rel = 0.0
        self.is_recording = True

        stage = 0
        while self.current_t_rel < duration_sim:
            t = self.current_t_rel
            if 0.5 <= t < 2.0 and stage == 0:
                print(f"[Sim t={t:.2f}s] Stage 1: Body +X Surge Force (+15N)")
                self.apply_wrench(fx=15.0, fy=0.0, fz=0.0)
                stage = 1
            elif 2.0 <= t < 3.0 and stage == 1:
                print(f"[Sim t={t:.2f}s] Stage 1 Pause: Zero force")
                self.apply_wrench(0, 0, 0, 0, 0, 0)
                stage = 2
            elif 3.0 <= t < 4.5 and stage == 2:
                print(f"[Sim t={t:.2f}s] Stage 2: Body +Y FRD Sway Force (+15N Starboard -> -15N FLU)")
                self.apply_wrench(fx=0.0, fy=-15.0, fz=0.0)
                stage = 3
            elif 4.5 <= t < 5.5 and stage == 3:
                print(f"[Sim t={t:.2f}s] Stage 2 Pause: Zero force")
                self.apply_wrench(0, 0, 0, 0, 0, 0)
                stage = 4
            elif 5.5 <= t < 7.0 and stage == 4:
                print(f"[Sim t={t:.2f}s] Stage 3: Body +Mz FRD Yaw Torque (+2.5 Nm CW -> -2.5 Nm FLU)")
                self.apply_wrench(fx=0.0, fy=0.0, fz=0.0, tx=0.0, ty=0.0, tz=-2.5)
                stage = 5
            elif t >= 7.0 and stage == 5:
                print(f"[Sim t={t:.2f}s] Stage 3 Pause: Zero torque")
                self.apply_wrench(0, 0, 0, 0, 0, 0)
                stage = 6
            time.sleep(0.01)

        self.is_recording = False
        self.apply_wrench(0, 0, 0, 0, 0, 0)
        return self.save_csv("test5_coordinate_axes.csv")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Capture Gazebo telemetry for 6-DOF validation")
    parser.add_argument('--test', type=str, default='all', choices=['all', '1', '2', '3', '4', '5', '35'])
    args = parser.parse_args()

    suite = GazeboRuntimeCapture()
    try:
        suite.start_gazebo(headless=True)

        if args.test in ['all', '1']:
            suite.run_test1_baseline()
            time.sleep(1.0)

        if args.test in ['all', '2']:
            suite.run_test2_buoyancy_heave()
            time.sleep(1.0)

        if args.test in ['all', '3', '35']:
            suite.run_test3_surge_step()
            time.sleep(1.0)

        if args.test in ['all', '4']:
            suite.run_test4_roll_pitch_decay()
            time.sleep(1.0)

        if args.test in ['all', '5', '35']:
            suite.run_test5_coordinate_axes()
            time.sleep(1.0)

        print("\nAll requested telemetry capture experiments completed successfully!")

    finally:
        suite.stop_gazebo()


if __name__ == '__main__':
    main()
