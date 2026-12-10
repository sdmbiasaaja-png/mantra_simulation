#!/usr/bin/env python3
"""
Automated 8-Thruster Runtime Actuation and Allocation Validation
For BlueROV2 Heavy in Gazebo Sim (Harmonic)

Tests:
1. Individual Thruster Tests (T1 to T8, +5.0 N step for 1.5s)
2. Directional Allocation Tests (Pure Surge, Sway, Heave, Roll, Pitch, Yaw)
"""

import os
import sys
import time
import subprocess
import csv
import math
import numpy as np
from scipy.spatial.transform import Rotation as R

from gz.transport13 import Node
from gz.msgs10.odometry_pb2 import Odometry
from gz.msgs10.double_pb2 import Double

# Paths
import os
WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
WORLD_PATH = f'{WS_DIR}/src/bluerov2_gz/worlds/bluerov2_heavy_underwater.world'
OUT_DIR = f'{WS_DIR}/reports/day1_6dof/final_day1_audit'
CSV_PATH = f'{OUT_DIR}/thruster_runtime_results.csv'
SUMMARY_PATH = f'{OUT_DIR}/thruster_test_summary.csv'

# Ensure output directory exists
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(f'{OUT_DIR}/figures', exist_ok=True)

# Allocation Matrix (FLU frame)
# Derived from link poses and joint axes in model.sdf
# Columns: T1..T8
T_FLU = np.array([
    [-0.7067, -0.7074,  0.7070,  0.7071,  0.0000,  0.0000,  0.0000,  0.0000],
    [-0.7075,  0.7068, -0.7072,  0.7071,  0.0000,  0.0000,  0.0000,  0.0000],
    [ 0.0000,  0.0000,  0.0000,  0.0000, -1.0000, -1.0000, -1.0000, -1.0000],
    [ 0.0000,  0.0000,  0.0000,  0.0000,  0.2150, -0.2150,  0.2150, -0.2150],
    [ 0.0000,  0.0000,  0.0000,  0.0000,  0.1180,  0.1180, -0.1180, -0.1180],
    [-0.1641,  0.1640,  0.1641, -0.1640,  0.0000,  0.0000,  0.0000,  0.0000]
])

# FRD Transformation: [x, -y, -z, K, -M, -N]
R_FLU_to_FRD = np.diag([1.0, -1.0, -1.0, 1.0, -1.0, -1.0])
T_FRD = R_FLU_to_FRD @ T_FLU

# Pseudo-inverse of T_FRD for command allocation
T_FRD_pinv = np.linalg.pinv(T_FRD)

print("T_FRD Allocation Matrix:")
print(np.round(T_FRD, 4))
print("\nPseudo-inverse T_FRD_pinv:")
print(np.round(T_FRD_pinv, 4))


class ThrusterExperiment:
    def __init__(self):
        self.node = Node()
        self.latest_odom = None
        self.odom_count = 0
        self.data_records = []
        self.current_cmd = [0.0] * 8
        self.active_phase = "INIT"

        # Publishers
        self.pubs = []
        for i in range(1, 9):
            topic = f'/model/bluerov2_heavy/joint/thruster{i}_joint/cmd_thrust'
            pub = self.node.advertise(topic, Double)
            self.pubs.append(pub)

        # Subscriber
        self.sub = self.node.subscribe(Odometry, '/model/bluerov2_heavy/odometry', self.odom_callback)

    def odom_callback(self, msg):
        self.latest_odom = msg
        self.odom_count += 1

        # Extract timestamp
        sec = msg.header.stamp.sec
        nsec = msg.header.stamp.nsec
        t_sim = sec + nsec * 1e-9

        # Pose (ENU)
        px = msg.pose.position.x
        py = msg.pose.position.y
        pz = msg.pose.position.z
        qx = msg.pose.orientation.x
        qy = msg.pose.orientation.y
        qz = msg.pose.orientation.z
        qw = msg.pose.orientation.w

        rot = R.from_quat([qx, qy, qz, qw])
        rpy = rot.as_euler('xyz', degrees=True)
        roll, pitch, yaw = rpy[0], rpy[1], rpy[2]

        # Twist in body frame (FLU from Gazebo)
        # Gazebo Harmonic odometry publishes twist in body frame (FLU)
        vx_flu = msg.twist.linear.x
        vy_flu = msg.twist.linear.y
        vz_flu = msg.twist.linear.z
        wx_flu = msg.twist.angular.x
        wy_flu = msg.twist.angular.y
        wz_flu = msg.twist.angular.z

        # Convert body velocities to FRD
        u_frd = vx_flu
        v_frd = -vy_flu
        w_frd = -vz_flu
        p_frd = wx_flu
        q_frd = -wy_flu
        r_frd = -wz_flu

        self.data_records.append({
            't_sim': t_sim,
            'phase': self.active_phase,
            'cmd_T1': self.current_cmd[0],
            'cmd_T2': self.current_cmd[1],
            'cmd_T3': self.current_cmd[2],
            'cmd_T4': self.current_cmd[3],
            'cmd_T5': self.current_cmd[4],
            'cmd_T6': self.current_cmd[5],
            'cmd_T7': self.current_cmd[6],
            'cmd_T8': self.current_cmd[7],
            'x_enu': px,
            'y_enu': py,
            'z_enu': pz,
            'roll_deg': roll,
            'pitch_deg': pitch,
            'yaw_deg': yaw,
            'u_frd': u_frd,
            'v_frd': v_frd,
            'w_frd': w_frd,
            'p_frd': p_frd,
            'q_frd': q_frd,
            'r_frd': r_frd
        })

    def set_thrust_commands(self, cmds):
        self.current_cmd = list(cmds)
        msg = Double()
        for i in range(8):
            msg.data = float(cmds[i])
            self.pubs[i].publish(msg)

    def zero_thrusters(self):
        self.set_thrust_commands([0.0] * 8)


def main():
    print("=== Starting Headless Gazebo Sim ===")
    env = os.environ.copy()
    env['GZ_SIM_RESOURCE_PATH'] = f'{WS_DIR}/src/bluerov2_gz/models:{WS_DIR}/src/bluerov2_gz/worlds:{WS_DIR}/src/orca4/orca_description/models:{WS_DIR}/src/orca4/orca_description/worlds:' + env.get('GZ_SIM_RESOURCE_PATH', '')
    env['GZ_SIM_SYSTEM_PLUGIN_PATH'] = f'{WS_DIR}/install/ardupilot_gazebo/lib/ardupilot_gazebo:{WS_DIR}/install/ardupilot_gazebo/lib:' + env.get('GZ_SIM_SYSTEM_PLUGIN_PATH', '')
    env['GZ_VERSION'] = 'harmonic'

    cmd = ['gz', 'sim', '-v', '1', '-r', '-s', WORLD_PATH]
    proc = subprocess.Popen(cmd, env=env)

    # Allow Gazebo to initialize
    time.sleep(3)

    exp = ThrusterExperiment()

    # Wait for first odometry
    t0 = time.time()
    while exp.latest_odom is None and time.time() - t0 < 10.0:
        time.sleep(0.1)

    if exp.latest_odom is None:
        print("ERROR: Did not receive odometry from Gazebo!")
        proc.terminate()
        return

    print("Odometry received. Running experimental sequence...")

    test_summaries = []

    # Helper function to run a step test
    def run_step_test(phase_name, thrust_vector_8, duration=1.5, settle_time=1.0):
        print(f"--> Running test: {phase_name} (Thrust: {np.round(thrust_vector_8, 2)})")
        exp.active_phase = phase_name

        # Baseline snapshot
        idx_start = len(exp.data_records)
        t_start = time.time()
        while time.time() - t_start < duration:
            exp.set_thrust_commands(thrust_vector_8)
            time.sleep(0.02)

        idx_pulse_end = len(exp.data_records)

        # Settle
        exp.active_phase = f"{phase_name}_SETTLE"
        t_settle = time.time()
        while time.time() - t_settle < settle_time:
            exp.zero_thrusters()
            time.sleep(0.02)

        idx_end = len(exp.data_records)

        # Analyze response during pulse
        records = exp.data_records[idx_start:idx_pulse_end]
        if records:
            dt = records[-1]['t_sim'] - records[0]['t_sim']
            du = records[-1]['u_frd'] - records[0]['u_frd']
            dv = records[-1]['v_frd'] - records[0]['v_frd']
            dw = records[-1]['w_frd'] - records[0]['w_frd']
            dp = records[-1]['p_frd'] - records[0]['p_frd']
            dq = records[-1]['q_frd'] - records[0]['q_frd']
            dr = records[-1]['r_frd'] - records[0]['r_frd']
            acc_u = du / max(dt, 1e-4)
            acc_v = dv / max(dt, 1e-4)
            acc_w = dw / max(dt, 1e-4)
            acc_p = dp / max(dt, 1e-4)
            acc_q = dq / max(dt, 1e-4)
            acc_r = dr / max(dt, 1e-4)
            test_summaries.append({
                'test': phase_name,
                'duration_s': dt,
                'delta_u': du, 'delta_v': dv, 'delta_w': dw,
                'delta_p': dp, 'delta_q': dq, 'delta_r': dr,
                'acc_u': acc_u, 'acc_v': acc_v, 'acc_w': acc_w,
                'acc_p': acc_p, 'acc_q': acc_q, 'acc_r': acc_r
            })

    # 1. Baseline resting (2.0s)
    print("--> Baseline resting...")
    exp.active_phase = "BASELINE"
    t_base = time.time()
    while time.time() - t_base < 2.0:
        exp.zero_thrusters()
        time.sleep(0.02)

    # 2. Individual Thruster Tests (T1 to T8 with +5.0 N)
    for i in range(8):
        cmd_vec = [0.0] * 8
        cmd_vec[i] = 5.0
        run_step_test(f"THRUSTER_{i+1}_POS_5N", cmd_vec, duration=1.5, settle_time=1.0)

    # 3. Combined DOF Tests
    # A. Pure Surge (+10 N in FRD)
    tau_surge = np.array([10.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    cmd_surge = T_FRD_pinv @ tau_surge
    run_step_test("COMBINED_SURGE_POS_10N", cmd_surge, duration=2.0, settle_time=1.5)

    # B. Pure Sway (+10 N in FRD)
    tau_sway = np.array([0.0, 10.0, 0.0, 0.0, 0.0, 0.0])
    cmd_sway = T_FRD_pinv @ tau_sway
    run_step_test("COMBINED_SWAY_POS_10N", cmd_sway, duration=2.0, settle_time=1.5)

    # C. Pure Heave (+10 N in FRD, which is downward)
    tau_heave_down = np.array([0.0, 0.0, 10.0, 0.0, 0.0, 0.0])
    cmd_heave_down = T_FRD_pinv @ tau_heave_down
    run_step_test("COMBINED_HEAVE_DOWN_10N", cmd_heave_down, duration=2.0, settle_time=1.5)

    # D. Pure Heave (-10 N in FRD, which is upward)
    tau_heave_up = np.array([0.0, 0.0, -10.0, 0.0, 0.0, 0.0])
    cmd_heave_up = T_FRD_pinv @ tau_heave_up
    run_step_test("COMBINED_HEAVE_UP_10N", cmd_heave_up, duration=2.0, settle_time=1.5)

    # E. Pure Yaw (+1.0 N.m in FRD)
    tau_yaw = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 1.0])
    cmd_yaw = T_FRD_pinv @ tau_yaw
    run_step_test("COMBINED_YAW_POS_1NM", cmd_yaw, duration=2.0, settle_time=1.5)

    # F. Pure Pitch (+1.0 N.m in FRD)
    tau_pitch = np.array([0.0, 0.0, 0.0, 0.0, 1.0, 0.0])
    cmd_pitch = T_FRD_pinv @ tau_pitch
    run_step_test("COMBINED_PITCH_POS_1NM", cmd_pitch, duration=2.0, settle_time=1.5)

    # G. Pure Roll (+1.0 N.m in FRD)
    tau_roll = np.array([0.0, 0.0, 0.0, 1.0, 0.0, 0.0])
    cmd_roll = T_FRD_pinv @ tau_roll
    run_step_test("COMBINED_ROLL_POS_1NM", cmd_roll, duration=2.0, settle_time=1.5)

    # Stop thrusters
    exp.zero_thrusters()
    time.sleep(0.5)

    # Clean termination
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()

    print(f"\nExperiment complete. Total records: {len(exp.data_records)}")

    # Write raw data CSV
    fieldnames = list(exp.data_records[0].keys())
    with open(CSV_PATH, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(exp.data_records)
    print(f"Raw data saved to {CSV_PATH}")

    # Write summary CSV
    summary_fieldnames = list(test_summaries[0].keys())
    with open(SUMMARY_PATH, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=summary_fieldnames)
        writer.writeheader()
        writer.writerows(test_summaries)
    print(f"Summary saved to {SUMMARY_PATH}")

    # Print summary
    print("\n=== EXPERIMENTAL SUMMARY ===")
    for s in test_summaries:
        print(f"{s['test']:<26}: acc_u={s['acc_u']:+6.3f}, acc_v={s['acc_v']:+6.3f}, acc_w={s['acc_w']:+6.3f}, acc_p={s['acc_p']:+6.3f}, acc_q={s['acc_q']:+6.3f}, acc_r={s['acc_r']:+6.3f}")


if __name__ == '__main__':
    main()

