#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
FASE 3 — PEREKAM DATA RIIL TIME-SERIES SIL 4-WAYPOINT PANTAI SADENG (20 Hz)
===============================================================================
Menjalankan stack penuh ROS 2 Humble + Gazebo Harmonic (Headless Server) +
ArduSub SITL (Vectored_6DOF, STABILIZE 400 Hz, NavEKF3) + MOOS-IvP (pHelmIvP)
secara sekuensial dan seragam untuk ke-3 mode kendali SIL:
  1. PID     -> CASCADED PID
  2. LQRI    -> LQR-I (18-ST)
  3. FF_LQRI -> Proposed FF + LQR-I

Merekam sinyal autentik 20 Hz dari topik ROS 2 tanpa data sintetis/dummy:
  - /model/bluerov2_heavy/odometry  (Gazebo Ground-Truth 6-DOF pose & twist)
  - /mavros/local_position/pose     (ArduSub NavEKF3 24-state pose estimation)
  - /rov_control/telemetry          (MOOS-ROS bridge CTE, target depth/hdg, mode)
  - /cmd_vel                        (Commanded body velocity twist)
  - /mavros/rc/override & /rc/out   (MAVLink RC override & 8-thruster PWM T1-T8)

Output Non-Destruktif:
  - ./control_benchmarks/data/sil_phase3/SIL_4WP_<MODE>_timeseries.csv
  - ./control_benchmarks/data/sil_phase3/sil_phase3_recorded_summary.json
===============================================================================
"""

import csv
import json
import math
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np

import rclpy
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from geometry_msgs.msg import Point, PoseStamped, Twist
from nav_msgs.msg import Odometry
from std_msgs.msg import Bool, Float64, String
from mavros_msgs.msg import OverrideRCIn, RCOut, State
from mavros_msgs.srv import CommandBool
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import SetParameters


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WS_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
OUT_DIR = os.environ.get("SIL_PHASE3_OUT_DIR", os.path.join(BASE_DIR, "data", "sil_phase3"))

WAYPOINTS_ENU = [
    (0.0, 0.0),
    (24.0, 0.0),
    (24.0, -8.0),
    (0.0, -8.0),
    (0.0, 0.0),
]


def quat_to_euler_deg(qx, qy, qz, qw):
    sinr_cosp = 2.0 * (qw * qx + qy * qz)
    cosr_cosp = 1.0 - 2.0 * (qx * qx + qy * qy)
    roll = math.atan2(sinr_cosp, cosr_cosp)

    sinp = 2.0 * (qw * qy - qz * qx)
    pitch = math.copysign(math.pi / 2.0, sinp) if abs(sinp) >= 1.0 else math.asin(sinp)

    siny_cosp = 2.0 * (qw * qz + qx * qy)
    cosy_cosp = 1.0 - 2.0 * (qy * qy + qz * qz)
    yaw = math.atan2(siny_cosp, cosy_cosp)
    return math.degrees(roll), math.degrees(pitch), math.degrees(yaw)


def point_to_segment_cte(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    seg_len2 = dx * dx + dy * dy
    if seg_len2 < 1e-9:
        return math.hypot(px - x1, py - y1)
    u = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / seg_len2))
    proj_x = x1 + u * dx
    proj_y = y1 + u * dy
    return math.hypot(px - proj_x, py - proj_y)


def min_cte_to_rectangle(px, py):
    best_cte = 1e9
    best_leg = 1
    for i in range(4):
        x1, y1 = WAYPOINTS_ENU[i]
        x2, y2 = WAYPOINTS_ENU[i + 1]
        d = point_to_segment_cte(px, py, x1, y1, x2, y2)
        if d < best_cte:
            best_cte = d
            best_leg = i + 1
    return best_cte, best_leg


def cleanup_all_sim():
    patterns = [
        "[r]os2 launch orca_bringup",
        "[a]rdusub",
        "[g]z sim",
        "[m]avros_node",
        "[b]ase_controller",
        "orca_base/lib/orca_base/[m]anager",
        "[c]ontrol_arbiter.py",
        "[r]os2_moos_bridge",
        "[r]ov_joystick.py",
        "[w]hale_animator_node.py",
        "[p]arameter_bridge",
        "[p]Antler",
        "[M]OOSDB",
        "[p]HelmIvP",
        "[p]MarineViewer",
        "[p]ObstacleMgr",
    ]
    for pat in patterns:
        subprocess.run(["pkill", "-TERM", "-f", pat], stderr=subprocess.DEVNULL)
    time.sleep(0.8)
    for pat in patterns:
        subprocess.run(["pkill", "-KILL", "-f", pat], stderr=subprocess.DEVNULL)


def restart_moos_helm_clean(moos_file):
    """Restart only pHelmIvP before each obstacle-free run."""
    subprocess.run(["pkill", "-TERM", "-f", "[p]HelmIvP"], stderr=subprocess.DEVNULL)
    time.sleep(0.4)
    import shutil
    moos_home = os.environ.get("MOOS_HOME", os.path.expanduser("~/moos-ivp"))
    helm_bin = shutil.which("pHelmIvP") or os.path.join(moos_home, "bin", "pHelmIvP")
    with open("/tmp/phelm_phase3.log", "w") as lf:
        proc = subprocess.Popen(
            [helm_bin, moos_file, "pHelmIvP"],
            cwd=os.path.dirname(moos_file),
            stdin=subprocess.DEVNULL,
            stdout=lf,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    time.sleep(1.4)
    if proc.poll() is not None:
        raise RuntimeError("pHelmIvP berhenti saat restart; periksa /tmp/phelm_phase3.log")


def make_obstacle_free_world(path: Path):
    """Gazebo cannot remove an actor via UserCommands; omit both obstacles before launch."""
    source = Path(WS_DIR) / "src/bluerov2_gz/worlds/bluerov2_heavy_underwater.world"
    tree = ET.parse(source)
    world = tree.getroot().find("world")
    for selector in ("actor[@name='giant_blue_whale']", "include[name='research_submarine']"):
        world.remove(world.find(selector))
    tree.write(path, encoding="utf-8", xml_declaration=True)


def teleport_shallow():
    result = subprocess.run(
        ["gz", "service", "-s", "/world/bluerov2_heavy_underwater/set_pose",
         "--reqtype", "gz.msgs.Pose", "--reptype", "gz.msgs.Boolean", "--timeout", "2000",
         "--req", 'name: "bluerov2_heavy" position: {x: 0 y: 0 z: -1.5} orientation: {w: 1}'],
        check=True, capture_output=True, text=True, timeout=4,
    )
    if "data: true" not in result.stdout:
        raise RuntimeError(f"Teleport Gazebo gagal: {result.stdout} {result.stderr}")


class SilMissionRecorderNode(Node):
    def __init__(self):
        super().__init__("sil_phase3_4wp_recorder")
        qos_be = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
        )

        self.gt_odom = None
        self.gt_rx_mono = None
        self.ekf_pose = None
        self.ekf_rx_mono = None
        self.mav_state = {"connected": False, "armed": False, "mode": ""}
        self.telem = {}
        self.last_cmd_vel = (0.0, 0.0, 0.0, 0.0)
        self.cmd_vel_intervals_ms = []
        self._prev_cmd_vel_mono = None
        self.rc_override = [1500] * 8
        self.rc_out = [0] * 8
        self.has_rc_out = False

        self.create_subscription(Odometry, "/model/bluerov2_heavy/odometry", self._on_gt_odom, qos_be)
        self.create_subscription(PoseStamped, "/mavros/local_position/pose", self._on_ekf_pose, qos_be)
        self.create_subscription(State, "/mavros/state", self._on_state, 10)
        self.create_subscription(String, "/rov_control/telemetry", self._on_telem, 10)
        self.create_subscription(Twist, "/cmd_vel", self._on_cmd_vel, 10)
        self.create_subscription(OverrideRCIn, "/mavros/rc/override", self._on_rc_override, 10)
        self.create_subscription(RCOut, "/mavros/rc/out", self._on_rc_out, qos_be)

        self.mode_pub = self.create_publisher(String, "/control/mode_request", 10)
        self.ctrl_type_pub = self.create_publisher(String, "/control/controller_type", 10)
        self.dive_under_pub = self.create_publisher(Bool, "/control/enable_dive_under", 10)
        self.avoidance_pub = self.create_publisher(Bool, "/control/avoidance_enabled", 10)
        self.target_depth_pub = self.create_publisher(Float64, "/control/cmd_target_depth", 10)
        self.hold_sp_pub = self.create_publisher(Point, "/control/hold_3d_setpoint", 10)

        self.arm_client = self.create_client(CommandBool, "/mavros/cmd/arming")
        self.bridge_param_client = self.create_client(SetParameters, "/ros2_moos_bridge/set_parameters")

    def _on_gt_odom(self, msg: Odometry):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        v = msg.twist.twist.linear
        w = msg.twist.twist.angular
        rol, pit, yaw = quat_to_euler_deg(q.x, q.y, q.z, q.w)
        self.gt_odom = {
            "x": float(p.x),
            "y": float(p.y),
            "z": float(p.z),
            "depth": float(-p.z),
            "roll_deg": rol,
            "pitch_deg": pit,
            "yaw_deg": yaw,
            "vx": float(v.x),
            "vy": float(v.y),
            "vz": float(v.z),
            "wz": float(w.z),
        }
        self.gt_rx_mono = time.monotonic()

    def _on_ekf_pose(self, msg: PoseStamped):
        p = msg.pose.position
        q = msg.pose.orientation
        rol, pit, yaw = quat_to_euler_deg(q.x, q.y, q.z, q.w)
        self.ekf_pose = {
            "x": float(p.x),
            "y": float(p.y),
            "z": float(p.z),
            "depth": float(-p.z),
            "roll_deg": rol,
            "pitch_deg": pit,
            "yaw_deg": yaw,
        }
        self.ekf_rx_mono = time.monotonic()

    def _on_state(self, msg: State):
        self.mav_state = {
            "connected": bool(msg.connected),
            "armed": bool(msg.armed),
            "mode": str(msg.mode),
        }

    def _on_telem(self, msg: String):
        try:
            self.telem = json.loads(msg.data)
        except Exception:
            pass

    def _on_cmd_vel(self, msg: Twist):
        now_m = time.monotonic()
        if self._prev_cmd_vel_mono is not None:
            dt_ms = (now_m - self._prev_cmd_vel_mono) * 1000.0
            if 5.0 <= dt_ms <= 500.0:
                self.cmd_vel_intervals_ms.append(dt_ms)
        self._prev_cmd_vel_mono = now_m
        self.last_cmd_vel = (
            float(msg.linear.x),
            float(msg.linear.y),
            float(msg.linear.z),
            float(msg.angular.z),
        )

    def _on_rc_override(self, msg: OverrideRCIn):
        if len(msg.channels) >= 8:
            self.rc_override = [int(c) for c in msg.channels[:8]]

    def _on_rc_out(self, msg: RCOut):
        if len(msg.channels) >= 8:
            vals = [int(c) for c in msg.channels[:8]]
            if any(v > 0 for v in vals):
                self.rc_out = vals
                self.has_rc_out = True

    def spin_for(self, seconds: float):
        t_end = time.monotonic() + seconds
        while time.monotonic() < t_end:
            rclpy.spin_once(self, timeout_sec=0.02)

    def set_bridge_params(self, pdict: dict):
        if not self.bridge_param_client.service_is_ready():
            return
        req = SetParameters.Request()
        for k, v in pdict.items():
            p = Parameter()
            p.name = str(k)
            if isinstance(v, bool):
                p.value = ParameterValue(type=ParameterType.PARAMETER_BOOL, bool_value=bool(v))
            elif isinstance(v, str):
                p.value = ParameterValue(type=ParameterType.PARAMETER_STRING, string_value=str(v))
            else:
                p.value = ParameterValue(type=ParameterType.PARAMETER_DOUBLE, double_value=float(v))
            req.parameters.append(p)
        self.bridge_param_client.call_async(req)

    def set_controller_arch(self, arch_key: str):
        m = String()
        m.data = arch_key
        self.ctrl_type_pub.publish(m)
        self.set_bridge_params({"controller_type": arch_key})

    def set_rov_mode(self, mode_str: str):
        m = String()
        m.data = mode_str
        self.mode_pub.publish(m)

    def set_dive_under(self, flag: bool):
        b = Bool()
        b.data = bool(flag)
        self.dive_under_pub.publish(b)
        self.set_bridge_params({"enable_dive_under": bool(flag)})

    def disable_avoidance(self):
        self.avoidance_pub.publish(Bool(data=False))

    def set_target_depth(self, depth_m: float):
        f = Float64()
        f.data = float(depth_m)
        self.target_depth_pub.publish(f)

    def set_hold_setpoint(self, x: float, y: float, z: float):
        pt = Point(x=float(x), y=float(y), z=float(z))
        self.hold_sp_pub.publish(pt)

    def arm_rov(self):
        if self.arm_client.service_is_ready():
            req = CommandBool.Request()
            req.value = True
            self.arm_client.call_async(req)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    cleanup_all_sim()
    time.sleep(0.8)

    print("=" * 86, flush=True)
    print(" FASE 3 — MEREKAM LOG TIME-SERIES RIIL SIL 4-WAYPOINT PANTAI SADENG (HEADLESS)", flush=True)
    print("=" * 86, flush=True)

    world_dir = tempfile.TemporaryDirectory(prefix="sadeng_sil_", dir="/tmp/opencode")
    world_path = Path(world_dir.name) / "bluerov2_heavy_underwater.world"
    make_obstacle_free_world(world_path)
    sim_log = open("/tmp/sil_phase3_sim.log", "w")
    sim_proc = subprocess.Popen(
        [
            "bash", "-c",
            f"source /opt/ros/humble/setup.bash && source {shlex.quote(os.path.join(WS_DIR, 'install/setup.bash'))} && "
            "exec ros2 launch orca_bringup sim_launch.py marine_viewer:=False gzclient:=False rviz:=False whale:=False joystick:=False "
            + shlex.quote(f"world_file:={world_path}")
        ],
        cwd=world_dir.name,
        stdin=subprocess.DEVNULL,
        stdout=sim_log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    sim_log.close()

    rclpy.init()
    node = SilMissionRecorderNode()

    try:
        print("[1/4] Menunggu koneksi Gazebo + ArduSub NavEKF3 + MOOS-IvP...", flush=True)
        t_boot = time.monotonic()
        while time.monotonic() - t_boot < 65.0:
            node.spin_for(0.30)
            if (
                node.mav_state.get("connected")
                and node.telem.get("moos_connected")
                and node.gt_odom is not None
                and node.ekf_pose is not None
            ):
                break
        else:
            raise RuntimeError("Stack SIL tidak siap; periksa /tmp/sil_phase3_sim.log")
        # Beri waktu 4.0 s ekstra agar kovariansi ArduSub NavEKF3 stabil penuh sebelum Run 1
        node.spin_for(4.0)
        print(
            f"  -> Terhubung Penuh! GT=({node.gt_odom is not None}), EKF=({node.ekf_pose is not None}), "
            f"MOOS=({node.telem.get('moos_connected')})",
            flush=True,
        )

        moos_file = os.path.join(WS_DIR, "missions", "bluerov.moos")
        modes = [
            ("PID", "CASCADED PID"),
            ("LQRI", "LQR-I (18-ST)"),
            ("FF_LQRI", "Proposed FF + LQR-I"),
        ]

        summary_runs = []

        for run_i, (arch_key, arch_label) in enumerate(modes, start=1):
            print(f"\n[{run_i+1}/4] === MENJALANKAN & MEREKAM SIL MODE {run_i}/3: {arch_label} ({arch_key}) ===", flush=True)

            # 1. Reset helm and explicitly disable both kinds of avoidance.
            node.set_rov_mode("HOLD")
            node.spin_for(0.3)
            restart_moos_helm_clean(moos_file)
            node.set_dive_under(False)
            node.disable_avoidance()
            node.set_controller_arch(arch_key)
            node.set_bridge_params({
                "enable_dive_under": False,
                "enable_current_feedforward": False,
                "controller_type": arch_key,
            })
            node.spin_for(0.5)

            # 2. Use the same Sadeng wrench in every trial and lock the shallow HOLD before teleporting.
            subprocess.run([sys.executable, "scripts/set_current.py", "--sadeng-normal"],
                           cwd=WS_DIR, timeout=25, check=True)
            node.set_hold_setpoint(0.0, 0.0, -1.50)
            node.set_bridge_params({
                "reset_survey": True,
                "avoidance_enabled": False,
                "enable_dive_under": False,
                "enable_current_feedforward": False,
                "controller_type": arch_key,
            })
            for _ in range(8):
                if node.mav_state.get("armed"):
                    break
                node.arm_rov()
                node.spin_for(0.4)
            node.set_hold_setpoint(0.0, 0.0, -1.50)
            node.set_rov_mode("HOLD")
            node.spin_for(0.3)
            teleport_shallow()
            node.spin_for(4.5)
            # Refresh the initial pose immediately before the step, after arming and HOLD settle.
            teleport_shallow()
            node.spin_for(0.10)
            if (not node.mav_state["armed"] or node.telem.get("avoidance_enabled") is not False
                    or node.telem.get("enable_dive_under") is not False
                    or node.telem.get("controller_type") != arch_key):
                raise RuntimeError(f"Kondisi awal SIL tidak valid: {node.mav_state}, {node.telem}")

            node.cmd_vel_intervals_ms.clear()
            node._prev_cmd_vel_mono = None

            # Apply one fixed initial translation; do not remove subsequent EKF drift.
            now = time.monotonic()
            if any(stamp is None or now - stamp > 0.5 for stamp in (node.gt_rx_mono, node.ekf_rx_mono)):
                raise RuntimeError("GT atau EKF tidak segar saat penyelarasan datum")
            ekf_datum_offset = {k: node.ekf_pose[k] - node.gt_odom[k] for k in ("x", "y", "z")}
            start_depth = node.gt_odom["depth"]
            print(f"  -> Kedalaman GT saat mulai: {start_depth:.3f} m", flush=True)

            node.set_target_depth(3.0)
            node.set_rov_mode("AUTO_PRESISI")
            t_start = time.monotonic()
            t_next_sample = t_start

            visited_wp1 = False
            visited_wp2 = False
            visited_wp3 = False
            visited_wp4 = False
            lap_duration_s = None

            rows = []
            last_print = 0.0
            max_timeout_s = 260.0

            while True:
                now_m = time.monotonic()
                el = now_m - t_start

                # Spin sampai jadwal sampel 20 Hz berikutnya (dt = 0.05 s)
                wait_s = max(0.005, t_next_sample - time.monotonic())
                node.spin_for(wait_s)
                now_m = time.monotonic()
                el = now_m - t_start
                t_next_sample = now_m + 0.05

                if now_m - node.gt_rx_mono > 0.5:
                    raise RuntimeError("Aliran Gazebo ground truth terputus")
                if node.telem.get("avoidance_enabled") or node.telem.get("enable_dive_under"):
                    raise RuntimeError("Avoidance aktif selama perekaman koridor bersih")
                gt = node.gt_odom
                ekf = node.ekf_pose
                if ekf is not None and now_m - node.ekf_rx_mono <= 0.5:
                    ekf_x, ekf_y, ekf_z = (ekf[k] - ekf_datum_offset[k] for k in ("x", "y", "z"))
                    ekf_dep = -ekf_z
                    ekf_rol, ekf_pit, ekf_yaw = ekf["roll_deg"], ekf["pitch_deg"], ekf["yaw_deg"]
                    ekf_err_3d = math.dist((gt["x"], gt["y"], gt["z"]), (ekf_x, ekf_y, ekf_z))
                else:
                    ekf_x = ekf_y = ekf_z = ekf_dep = ekf_rol = ekf_pit = ekf_yaw = float("nan")
                    ekf_err_3d = float("nan")

                x, y, dep = gt["x"], gt["y"], gt["depth"]
                cte_bridge = abs(float(node.telem.get("cte", 0.0)))
                cte_geom, geom_leg = min_cte_to_rectangle(x, y)
                des_dep = 3.0  # Reference step at t=0, including the first telemetry update.
                dep_err = dep - des_dep
                hdg = float(node.telem.get("heading", 0.0))
                des_hdg = float(node.telem.get("des_heading", 0.0))
                hdg_err = float(node.telem.get("heading_err", 0.0))
                spd = float(node.telem.get("speed", 0.0))
                mode_str = str(node.telem.get("mode", ""))

                turn_margin_m = 2.5
                is_cruise_straight = int(
                    lap_duration_s is None and el > 3.0 and spd > 0.15
                    and all(math.hypot(x - wx, y - wy) > turn_margin_m for wx, wy in WAYPOINTS_ENU[:-1])
                )

                # Cek pencapaian 4 waypoint secara berurutan: WP1(24,0) -> WP2(24,-8) -> WP3(0,-8) -> WP4(0,0)
                if math.hypot(x - 24.0, y - 0.0) <= 3.2 or x >= 21.5:
                    visited_wp1 = True
                if visited_wp1 and (math.hypot(x - 24.0, y - (-8.0)) <= 3.2 or y <= -5.8):
                    visited_wp2 = True
                if visited_wp2 and (math.hypot(x - 0.0, y - (-8.0)) <= 3.5 or x <= 4.5):
                    visited_wp3 = True

                rc_ov = node.rc_override
                # ch2: heave, ch3: yaw, ch4: surge, ch5: sway (center 1500, full scale +-400)
                rc_heave = rc_ov[2] if rc_ov[2] > 0 else 1500
                rc_yaw   = rc_ov[3] if rc_ov[3] > 0 else 1500
                rc_surge = rc_ov[4] if rc_ov[4] > 0 else 1500
                rc_sway  = rc_ov[5] if rc_ov[5] > 0 else 1500

                u_norm = [
                    (rc_surge - 1500.0) / 400.0,
                    (rc_sway - 1500.0) / 400.0,
                    (rc_heave - 1500.0) / 400.0,
                    (rc_yaw - 1500.0) / 400.0,
                ]
                norm_effort = math.sqrt(sum(v * v for v in u_norm) / 4.0) * 100.0  # [%]
                is_sat = int(any(abs(c - 1500) >= 395 for c in (rc_surge, rc_sway, rc_heave, rc_yaw)))

                dt_ms_last = node.cmd_vel_intervals_ms[-1] if node.cmd_vel_intervals_ms else 50.0

                row = {
                    "t_sec": round(el, 3),
                    "phase": "HOLD_END" if lap_duration_s is not None else "LAP",
                    "mode_str": mode_str,
                    "controller_arch": arch_key,
                    "leg_idx": geom_leg,
                    "is_cruise_straight": is_cruise_straight,
                    "gt_x_m": round(gt["x"], 4),
                    "gt_y_m": round(gt["y"], 4),
                    "gt_z_m": round(gt["z"], 4),
                    "gt_depth_m": round(gt["depth"], 4),
                    "gt_roll_deg": round(gt["roll_deg"], 3),
                    "gt_pitch_deg": round(gt["pitch_deg"], 3),
                    "gt_yaw_deg": round(gt["yaw_deg"], 3),
                    "ekf_x_m": round(ekf_x, 4) if not math.isnan(ekf_x) else "",
                    "ekf_y_m": round(ekf_y, 4) if not math.isnan(ekf_y) else "",
                    "ekf_depth_m": round(ekf_dep, 4) if not math.isnan(ekf_dep) else "",
                    "ekf_roll_deg": round(ekf_rol, 3) if not math.isnan(ekf_rol) else "",
                    "ekf_pitch_deg": round(ekf_pit, 3) if not math.isnan(ekf_pit) else "",
                    "ekf_yaw_deg": round(ekf_yaw, 3) if not math.isnan(ekf_yaw) else "",
                    "ekf_pos_err_3d_m": round(ekf_err_3d, 4) if not math.isnan(ekf_err_3d) else "",
                    "target_depth_m": round(des_dep, 3),
                    "depth_err_m": round(dep_err, 4),
                    "heading_deg": round(hdg, 2),
                    "des_heading_deg": round(des_hdg, 2),
                    "heading_err_deg": round(hdg_err, 2),
                    "cte_bridge_m": round(cte_bridge, 4),
                    "cte_geom_m": round(cte_geom, 4),
                    "speed_m_s": round(spd, 3),
                    "cmd_vx": round(node.last_cmd_vel[0], 4),
                    "cmd_vy": round(node.last_cmd_vel[1], 4),
                    "cmd_vz": round(node.last_cmd_vel[2], 4),
                    "cmd_wz": round(node.last_cmd_vel[3], 4),
                    "rc_surge_pwm": rc_surge,
                    "rc_sway_pwm": rc_sway,
                    "rc_heave_pwm": rc_heave,
                    "rc_yaw_pwm": rc_yaw,
                    "pwm_t1": node.rc_out[0],
                    "pwm_t2": node.rc_out[1],
                    "pwm_t3": node.rc_out[2],
                    "pwm_t4": node.rc_out[3],
                    "pwm_t5": node.rc_out[4],
                    "pwm_t6": node.rc_out[5],
                    "pwm_t7": node.rc_out[6],
                    "pwm_t8": node.rc_out[7],
                    "rc_effort_rms_pct": round(norm_effort, 3),
                    "cmd_saturated": is_sat,
                    "bridge_dt_ms": round(dt_ms_last, 2),
                }
                rows.append(row)

                if el - last_print >= 15.0:
                    last_print = el
                    print(
                        f"     t={el:5.1f}s | pos=({x:5.2f}, {y:5.2f}, dep={dep:4.2f}m) | "
                        f"CTE={cte_bridge:4.2f}m | WP=({int(visited_wp1)},{int(visited_wp2)},{int(visited_wp3)},{int(visited_wp4)})",
                        flush=True,
                    )

                if lap_duration_s is None:
                    if visited_wp3 and ("HOLD" in mode_str.upper() or math.hypot(x, y) <= 2.4):
                        visited_wp4 = True
                        lap_duration_s = el
                        print(f"  -> Misi 4-Waypoint selesai dalam {lap_duration_s:.2f} s! Merekam 4.5 s 3D HOLD...", flush=True)
                        if "HOLD" not in mode_str.upper():
                            node.set_rov_mode("HOLD")
                    elif el >= max_timeout_s:
                        lap_duration_s = el
                        print(f"  -> [WARN] Timeout {lap_duration_s:.1f} s tercapai; masuk 3D HOLD 4.5 s...", flush=True)
                        node.set_rov_mode("HOLD")
                else:
                    if el - lap_duration_s >= 4.5:
                        break

            csv_out = os.path.join(OUT_DIR, f"SIL_4WP_{arch_key}_timeseries.csv")
            with open(csv_out, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)

            wp_count = sum([visited_wp1, visited_wp2, visited_wp3, visited_wp4])
            mean_dt_ms = float(np.mean(node.cmd_vel_intervals_ms)) if node.cmd_vel_intervals_ms else 50.0
            loop_hz = 1000.0 / max(1.0, mean_dt_ms)

            lap_rows = [r for r in rows if r["phase"] == "LAP" and r["t_sec"] > 3.0]
            cruise_rows = [r for r in lap_rows if r["is_cruise_straight"] == 1]
            cte_arr = np.array([r["cte_bridge_m"] for r in (cruise_rows if cruise_rows else lap_rows)], dtype=float)
            dep_arr = np.array([r["depth_err_m"] for r in lap_rows], dtype=float)

            rec_info = {
                "arch": arch_key,
                "label": arch_label,
                "csv_path": csv_out,
                "samples_count": len(rows),
                "has_rc_out_pwm": bool(node.has_rc_out),
                "mission_completion_time_s": round(float(lap_duration_s), 2),
                "waypoint_reached_count": int(wp_count),
                "cte_rmse_m": round(float(np.sqrt(np.mean(cte_arr ** 2))), 4),
                "depth_rmse_m": round(float(np.sqrt(np.mean(dep_arr ** 2))), 4),
                "bridge_loop_rate_hz": round(loop_hz, 2),
                "bridge_mean_dt_ms": round(mean_dt_ms, 2),
            }
            summary_runs.append(rec_info)
            print(
                f"  -> Tersimpan: {csv_out} ({len(rows)} baris @ {loop_hz:.1f} Hz | "
                f"WP={wp_count}/4 | T={lap_duration_s:.2f}s | CTE={rec_info['cte_rmse_m']:.3f}m | "
                f"DepthRMSE={rec_info['depth_rmse_m']:.3f}m)",
                flush=True,
            )

        sum_json = os.path.join(OUT_DIR, "sil_phase3_recorded_summary.json")
        with open(sum_json, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "current_profile": "BMKG Pantai Sadeng Subsea (Fx=2.0N East, Fy=6.0N North, ENU)",
                    "waypoints_enu": WAYPOINTS_ENU,
                    "start_depth_m": 1.5,
                    "target_depth_m": 3.0,
                    "avoidance_enabled": False,
                    "enable_dive_under": False,
                    "cruise_speed_m_s": 0.38,
                    "runs": summary_runs,
                },
                f,
                indent=2,
            )
        print(f"\n[4/4] Selesai! Ringkasan perekaman SIL tersimpan di: {sum_json}", flush=True)

    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
        # Stop the launcher first so it can reap auxiliary ROS nodes as well.
        if sim_proc.poll() is None:
            sim_proc.send_signal(signal.SIGINT)
            try:
                sim_proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                sim_proc.terminate()
        cleanup_all_sim()
        world_dir.cleanup()


if __name__ == "__main__":
    main()
