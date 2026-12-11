"""
Asynchronous ROS 2 / MAVROS Transport Thread for MANTRA ROV Offshore Console.
- Strict mode isolation: in `--mode real`, NEVER synthesizes fake 8-thruster PWMs from OverrideRCIn.
- Provides instant Global E-STOP (`trigger_estop`) and safe latch release (`release_estop`).
- Subscribes gracefully to MAVROS hardware sensors (Battery, Temp, StatusText/Leak, EstimatorStatus).
- Direct argv subprocess invocations only (shell=False everywhere).
"""

import json
import math
import os
import shlex
import time
from typing import Dict

import rclpy
from geometry_msgs.msg import Point, PoseStamped, TwistStamped
from mavros_msgs.msg import OverrideRCIn, State
from mavros_msgs.srv import CommandBool, SetMode
from PyQt5.QtCore import QThread, pyqtSignal
from PyQt5.QtGui import QImage
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import GetParameters, SetParameters
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import BatteryState, Image, Imu, LaserScan, Temperature
from std_msgs.msg import Bool, Float64, String
from std_srvs.srv import SetBool

from .tokens import spawn_reaped

try:
    from mavros_msgs.msg import RCOut
except ImportError:
    RCOut = None

try:
    from mavros_msgs.msg import EstimatorStatus
except ImportError:
    EstimatorStatus = None

try:
    from mavros_msgs.msg import StatusText
except ImportError:
    StatusText = None

try:
    from mavros_msgs.msg import Altitude
except ImportError:
    Altitude = None


class Ros2Listener(QThread):
    """Background ROS 2 executor thread decoupled from the PyQt5 UI main loop."""

    telemetry_signal = pyqtSignal(dict)
    state_signal = pyqtSignal(dict)
    mode_signal = pyqtSignal(str)
    rc_signal = pyqtSignal(dict)
    command_signal = pyqtSignal(str)
    pose_signal = pyqtSignal(dict)
    sonar_signal = pyqtSignal(dict)
    camera_signal = pyqtSignal(QImage)
    thrusters_signal = pyqtSignal(list)
    thrusters_meta_signal = pyqtSignal(dict)

    # Offshore vehicle health & observability signals
    battery_signal = pyqtSignal(dict)
    temp_signal = pyqtSignal(float)
    leak_signal = pyqtSignal(bool)
    statustext_signal = pyqtSignal(dict)
    ekf_signal = pyqtSignal(dict)

    _ALLOWED_EXTERNAL_CMDS = frozenset({
        "EXPORT", "TEST_YAW", "TEST_DEPTH", "TEST_DISTURBANCE", "STOP_TEST",
        "TAB_0", "TAB_NAV", "TAB_1", "TAB_POS", "TAB_2", "TAB_TEST",
        "MINIMIZE", "HIDE", "RESTORE", "SHOW", "ESTOP", "RESET_ESTOP",
    })

    def __init__(self, op_mode: str = "sim", camera_topic: str = ""):
        super().__init__()
        self.op_mode = "real" if str(op_mode).lower() == "real" else "sim"
        default_cam = "/camera/image_raw" if self.op_mode == "real" else "/stereo_left"
        self.camera_topic = camera_topic.strip() if camera_topic else default_cam
        self.camera_enabled = True
        self._has_real_rc_out = False

        self._last_vision_pose_mono = 0.0
        self._last_dvl_vel_mono = 0.0
        self._last_bar30_mono = 0.0
        self._last_imu_mono = 0.0

        if not rclpy.ok():
            rclpy.init()
        node_suffix = str(os.getpid())
        self.node = rclpy.create_node(f"mantra_offshore_hmi_{node_suffix}")

        qos_best_effort = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
        )

        # Core telemetry & control state subscriptions
        self.sub = self.node.create_subscription(String, "/rov_control/telemetry", self.callback, 10)
        self.state_sub = self.node.create_subscription(State, "/mavros/state", self.state_callback, 10)
        self.control_mode_sub = self.node.create_subscription(String, "/control/mode", self.control_mode_cb, 10)
        self.rc_sub = self.node.create_subscription(OverrideRCIn, "/mavros/rc/override", self.rc_callback, 10)
        self.cmd_sub = self.node.create_subscription(String, "/pid_tuner/command", self.command_cb, 10)
        self.pose_sub = self.node.create_subscription(
            PoseStamped, "/mavros/local_position/pose", self.pose_callback, qos_best_effort
        )
        self.sonar_sub = self.node.create_subscription(
            LaserScan, "/sonar/scan", self.sonar_callback, qos_best_effort
        )
        self.camera_sub = self.node.create_subscription(
            Image, self.camera_topic, self.camera_callback, qos_best_effort
        )

        if RCOut is not None:
            try:
                self.rc_out_sub = self.node.create_subscription(
                    RCOut, "/mavros/rc/out", self.rc_out_cb, qos_best_effort
                )
            except Exception:
                pass

        # Subsea hardware health & estimator observability subscriptions (graceful degradation)
        try:
            self.batt_sub = self.node.create_subscription(
                BatteryState, "/mavros/battery", self.battery_cb, qos_best_effort
            )
        except Exception:
            pass
        try:
            self.temp_imu_sub = self.node.create_subscription(
                Temperature, "/mavros/imu/temperature_imu", self.temp_imu_cb, qos_best_effort
            )
            self.enclosure_temp_sub = self.node.create_subscription(
                Float64, "/mantra/enclosure_temp", self.enclosure_temp_cb, 10
            )
        except Exception:
            pass
        try:
            self.leak_sub = self.node.create_subscription(
                Bool, "/mantra/leak_detected", self.leak_cb, 10
            )
        except Exception:
            pass
        if StatusText is not None:
            try:
                self.statustext_sub = self.node.create_subscription(
                    StatusText, "/mavros/statustext/recv", self.statustext_cb, 10
                )
            except Exception:
                pass
        if EstimatorStatus is not None:
            try:
                self.est_sub = self.node.create_subscription(
                    EstimatorStatus, "/mavros/estimator_status", self.estimator_status_cb, qos_best_effort
                )
            except Exception:
                pass
        try:
            self.vision_sub = self.node.create_subscription(
                PoseStamped, "/mavros/vision_pose/pose", self.vision_pose_cb, qos_best_effort
            )
            self.vel_sub = self.node.create_subscription(
                TwistStamped, "/mavros/local_position/velocity_body", self.vel_body_cb, qos_best_effort
            )
            self.imu_sub = self.node.create_subscription(
                Imu, "/mavros/imu/data", self.imu_cb, qos_best_effort
            )
            if Altitude is not None:
                self.alt_sub = self.node.create_subscription(
                    Altitude, "/mavros/altitude", self.altitude_cb, qos_best_effort
                )
        except Exception:
            pass

        # Clients & Publishers
        self.arm_client = self.node.create_client(CommandBool, "/mavros/cmd/arming")
        self.set_auto_client = self.node.create_client(SetBool, "/control/set_autonomous")
        self.set_mode_client = self.node.create_client(SetMode, "/mavros/set_mode")

        self.estop_pub = self.node.create_publisher(Bool, "/control/estop", 10)
        self.mode_req_pub = self.node.create_publisher(String, "/control/mode_request", 10)
        self.hold_3d_pub = self.node.create_publisher(Bool, "/control/hold_3d", 10)
        self.hold_setpoint_pub = self.node.create_publisher(Point, "/control/hold_3d_setpoint", 10)
        self.target_heading_pub = self.node.create_publisher(Float64, "/control/target_heading", 10)
        self.target_depth_pub = self.node.create_publisher(Float64, "/control/cmd_target_depth", 10)
        self.target_speed_pub = self.node.create_publisher(Float64, "/control/target_speed", 10)
        self.controller_type_pub = self.node.create_publisher(String, "/control/controller_type", 10)
        self.enable_dive_under_pub = self.node.create_publisher(Bool, "/control/enable_dive_under", 10)

        self.bridge_param_client = self.node.create_client(SetParameters, "/ros2_moos_bridge/set_parameters")
        self.arbiter_param_client = self.node.create_client(SetParameters, "/control_arbiter/set_parameters")
        self.bridge_get_param_client = self.node.create_client(GetParameters, "/ros2_moos_bridge/get_parameters")
        self.arbiter_get_param_client = self.node.create_client(GetParameters, "/control_arbiter/get_parameters")

    # -------------------------------------------------------------------------
    # E-STOP & SAFETY INTERLOCK COMMANDS
    # -------------------------------------------------------------------------
    def trigger_estop(self) -> None:
        """Immediate software KILL: latch /control/estop=True, force MANUAL, and DISARM FCU."""
        try:
            estop_msg = Bool()
            estop_msg.data = True
            self.estop_pub.publish(estop_msg)
        except Exception:
            pass
        try:
            mode_msg = String()
            mode_msg.data = "MANUAL"
            self.mode_req_pub.publish(mode_msg)
        except Exception:
            pass
        self.set_arm(False)

    def release_estop(self) -> None:
        """Release /control/estop latch safely back to DISARMED / MANUAL standby."""
        try:
            estop_msg = Bool()
            estop_msg.data = False
            self.estop_pub.publish(estop_msg)
        except Exception:
            pass
        try:
            mode_msg = String()
            mode_msg.data = "MANUAL"
            self.mode_req_pub.publish(mode_msg)
        except Exception:
            pass

    # -------------------------------------------------------------------------
    # SUBSCRIPTION CALLBACKS
    # -------------------------------------------------------------------------
    def rc_callback(self, msg: OverrideRCIn):
        try:
            heave = (msg.channels[2] - 1500) / 4.0 if len(msg.channels) > 2 and msg.channels[2] > 0 else 0.0
            yaw = (1500 - msg.channels[3]) / 3.5 if len(msg.channels) > 3 and msg.channels[3] > 0 else 0.0
            surge = (msg.channels[4] - 1500) / 4.0 if len(msg.channels) > 4 and msg.channels[4] > 0 else 0.0
            sway = (1500 - msg.channels[5]) / 4.0 if len(msg.channels) > 5 and msg.channels[5] > 0 else 0.0
            self.rc_signal.emit({
                "heave": max(-100.0, min(100.0, heave)),
                "yaw": max(-100.0, min(100.0, yaw)),
                "surge": max(-100.0, min(100.0, surge)),
                "sway": max(-100.0, min(100.0, sway)),
            })
            # CRITICAL FIX: NEVER synthesize fake 8-thruster PWMs in `--mode real`,
            # nor overwrite real `/mavros/rc/out` once received.
            if self.op_mode == "sim" and not self._has_real_rc_out:
                s_val = surge * 3.5
                w_val = sway * 3.5
                y_val = yaw * 3.0
                h_val = heave * 3.5
                est = [
                    int(max(1100, min(1900, 1500 + s_val + w_val + y_val))),
                    int(max(1100, min(1900, 1500 + s_val - w_val - y_val))),
                    int(max(1100, min(1900, 1500 - s_val + w_val - y_val))),
                    int(max(1100, min(1900, 1500 - s_val - w_val + y_val))),
                    int(max(1100, min(1900, 1500 + h_val))),
                    int(max(1100, min(1900, 1500 + h_val))),
                    int(max(1100, min(1900, 1500 + h_val))),
                    int(max(1100, min(1900, 1500 + h_val))),
                ]
                self.thrusters_signal.emit(est)
                self.thrusters_meta_signal.emit({"pwms": est, "source": "sim_estimate"})
        except Exception:
            pass

    def rc_out_cb(self, msg):
        try:
            if hasattr(msg, "channels") and len(msg.channels) >= 8:
                self._has_real_rc_out = True
                pwms = [int(c) for c in msg.channels[:8]]
                self.thrusters_signal.emit(pwms)
                self.thrusters_meta_signal.emit({"pwms": pwms, "source": "rc_out"})
        except Exception:
            pass

    def battery_cb(self, msg: BatteryState):
        try:
            pct = float(msg.percentage) if math.isfinite(msg.percentage) and msg.percentage >= 0.0 else None
            self.battery_signal.emit({
                "voltage": float(msg.voltage),
                "current": float(msg.current) if math.isfinite(msg.current) else 0.0,
                "percentage": pct,
            })
        except Exception:
            pass

    def temp_imu_cb(self, msg: Temperature):
        try:
            if math.isfinite(msg.temperature):
                self.temp_signal.emit(float(msg.temperature))
        except Exception:
            pass

    def enclosure_temp_cb(self, msg: Float64):
        try:
            if math.isfinite(msg.data):
                self.temp_signal.emit(float(msg.data))
        except Exception:
            pass

    def leak_cb(self, msg: Bool):
        try:
            self.leak_signal.emit(bool(msg.data))
        except Exception:
            pass

    def statustext_cb(self, msg):
        try:
            txt = str(getattr(msg, "text", "")).strip()
            sev = int(getattr(msg, "severity", 6))
            if txt:
                self.statustext_signal.emit({"severity": sev, "text": txt})
                if "leak" in txt.lower():
                    self.leak_signal.emit(True)
        except Exception:
            pass

    def _emit_derived_ekf(self):
        now_m = time.monotonic()
        self.ekf_signal.emit({
            "usbl": (now_m - self._last_vision_pose_mono) < 2.5,
            "dvl": (now_m - self._last_dvl_vel_mono) < 2.5,
            "bar30": (now_m - self._last_bar30_mono) < 2.5,
            "imu": (now_m - self._last_imu_mono) < 2.5,
        })

    def vision_pose_cb(self, _msg: PoseStamped):
        self._last_vision_pose_mono = time.monotonic()
        self._emit_derived_ekf()

    def vel_body_cb(self, _msg: TwistStamped):
        self._last_dvl_vel_mono = time.monotonic()
        self._emit_derived_ekf()

    def altitude_cb(self, _msg):
        self._last_bar30_mono = time.monotonic()
        self._emit_derived_ekf()

    def imu_cb(self, _msg: Imu):
        self._last_imu_mono = time.monotonic()
        self._emit_derived_ekf()

    def estimator_status_cb(self, msg):
        try:
            now_m = time.monotonic()
            usbl_ok = bool(getattr(msg, "pos_horiz_abs_status_flag", False)) or (
                (now_m - self._last_vision_pose_mono) < 2.5
            )
            dvl_ok = bool(getattr(msg, "horiz_vel_status_flag", False)) or (
                (now_m - self._last_dvl_vel_mono) < 2.5
            )
            bar30_ok = bool(getattr(msg, "pos_vert_abs_status_flag", False)) or (
                (now_m - self._last_bar30_mono) < 2.5
            )
            imu_ok = bool(getattr(msg, "attitude_status_flag", False)) or (
                (now_m - self._last_imu_mono) < 2.5
            )
            self.ekf_signal.emit({
                "usbl": usbl_ok,
                "dvl": dvl_ok,
                "bar30": bar30_ok,
                "imu": imu_ok,
            })
        except Exception:
            pass

    def control_mode_cb(self, msg: String):
        try:
            self.mode_signal.emit(msg.data)
        except Exception:
            pass

    def command_cb(self, msg: String):
        try:
            if not isinstance(msg.data, str) or len(msg.data) > 64:
                return
            cmd = msg.data.strip().upper()
            if cmd in self._ALLOWED_EXTERNAL_CMDS:
                self.command_signal.emit(cmd)
        except Exception:
            pass

    def set_target_heading(self, heading_deg: float):
        val = float(heading_deg)
        if not math.isfinite(val):
            return
        msg = Float64()
        msg.data = val % 360.0
        self.target_heading_pub.publish(msg)

    def set_target_depth(self, depth_m: float):
        val = float(depth_m)
        if not math.isfinite(val):
            return
        msg = Float64()
        msg.data = max(0.50, min(8.50, val))
        self.target_depth_pub.publish(msg)

    def set_target_speed(self, speed_mps: float):
        val = float(speed_mps)
        if not math.isfinite(val):
            return
        msg = Float64()
        msg.data = max(0.15, min(1.50, val))
        self.target_speed_pub.publish(msg)

    def set_hold_setpoint(self, x: float, y: float, z: float):
        fx, fy, fz = float(x), float(y), float(z)
        if not all(math.isfinite(v) for v in (fx, fy, fz)):
            return
        pt = Point()
        pt.x = max(-500.0, min(500.0, fx))
        pt.y = max(-500.0, min(500.0, fy))
        pt.z = max(-8.50, min(-0.25, fz))
        self.hold_setpoint_pub.publish(pt)

    def set_mode(self, mode_name: str):
        msg = String()
        msg.data = str(mode_name).upper().strip()
        self.mode_req_pub.publish(msg)

    def callback(self, msg: String):
        try:
            if not isinstance(msg.data, str) or len(msg.data) > 32768:
                return
            data = json.loads(msg.data)
            if not isinstance(data, dict):
                return
            data["rx_time"] = time.time()
            self.telemetry_signal.emit(data)
        except Exception:
            pass

    def state_callback(self, msg: State):
        try:
            self.state_signal.emit({
                "time": time.time(),
                "armed": bool(msg.armed),
                "connected": bool(msg.connected),
                "mode": str(msg.mode),
            })
        except Exception:
            pass

    def pose_callback(self, msg: PoseStamped):
        try:
            now_m = time.monotonic()
            self._last_bar30_mono = now_m
            self._last_imu_mono = now_m
            self.pose_signal.emit({
                "time": time.time(),
                "x": float(msg.pose.position.x),
                "y": float(msg.pose.position.y),
                "z": float(msg.pose.position.z),
            })
        except Exception:
            pass

    def sonar_callback(self, msg: LaserScan):
        try:
            self.sonar_signal.emit({
                "ranges": list(msg.ranges),
                "angle_min": float(msg.angle_min),
                "angle_max": float(msg.angle_max),
                "angle_increment": float(msg.angle_increment),
                "range_min": float(msg.range_min),
                "range_max": float(msg.range_max),
            })
        except Exception:
            pass

    def camera_callback(self, msg: Image):
        if not getattr(self, "camera_enabled", True):
            return
        try:
            w, h = msg.width, msg.height
            if msg.encoding in ("rgb8", "bgr8"):
                fmt = QImage.Format_RGB888 if msg.encoding == "rgb8" else QImage.Format_BGR888
                qimg = QImage(msg.data, w, h, msg.step, fmt).copy()
                self.camera_signal.emit(qimg)
            elif msg.encoding == "mono8":
                qimg = QImage(msg.data, w, h, msg.step, QImage.Format_Grayscale8).copy()
                self.camera_signal.emit(qimg)
        except Exception:
            pass

    def set_remote_params(self, target_node: str, param_dict: Dict[str, object]) -> bool:
        try:
            client = self.bridge_param_client if "moos_bridge" in target_node else self.arbiter_param_client
            if not client.service_is_ready():
                return False
            req = SetParameters.Request()
            params = []
            for k, v in param_dict.items():
                p = Parameter()
                p.name = str(k)
                if isinstance(v, bool):
                    p.value = ParameterValue(type=ParameterType.PARAMETER_BOOL, bool_value=bool(v))
                elif isinstance(v, str):
                    p.value = ParameterValue(type=ParameterType.PARAMETER_STRING, string_value=str(v))
                else:
                    p.value = ParameterValue(type=ParameterType.PARAMETER_DOUBLE, double_value=float(v))
                params.append(p)
            req.parameters = params
            client.call_async(req)
            return True
        except Exception:
            return False

    def set_controller_type(self, ctrl_type: str):
        norm = str(ctrl_type).upper().strip()
        if norm not in ("PID", "LQRI", "FF_LQRI"):
            return
        msg = String()
        msg.data = norm
        self.controller_type_pub.publish(msg)
        self.set_remote_params("/ros2_moos_bridge", {"controller_type": norm})

    def _run_arm_cli_fallback(self, val_str: str):
        ws_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        setup_path = os.path.join(ws_dir, "install", "setup.bash")
        cmd_parts = ["source /opt/ros/humble/setup.bash"]
        if os.path.exists(setup_path):
            cmd_parts.append(f"source {shlex.quote(setup_path)}")
        cmd_parts.append(
            f"timeout 3s ros2 service call /mavros/cmd/arming mavros_msgs/srv/CommandBool {shlex.quote(f'{{value: {val_str}}}')}"
        )
        spawn_reaped(["bash", "-c", " && ".join(cmd_parts)])

    def set_arm(self, arm_state: bool):
        val_str = "true" if arm_state else "false"
        try:
            if self.arm_client.service_is_ready():
                req = CommandBool.Request()
                req.value = bool(arm_state)
                self.arm_client.call_async(req)
            else:
                self._run_arm_cli_fallback(val_str)
        except Exception:
            self._run_arm_cli_fallback(val_str)

    def set_dive_under(self, enabled: bool):
        try:
            msg = Bool()
            msg.data = bool(enabled)
            self.enable_dive_under_pub.publish(msg)
            self.set_remote_params("/ros2_moos_bridge", {"enable_dive_under": bool(enabled)})
        except Exception:
            pass

    def run(self):
        try:
            msg = Bool()
            msg.data = False
            self.enable_dive_under_pub.publish(msg)
            self.set_remote_params("/ros2_moos_bridge", {"enable_dive_under": False})
            rclpy.spin(self.node)
        except Exception:
            pass

    def stop(self):
        try:
            self.node.destroy_node()
        except Exception:
            pass
        try:
            if rclpy.ok():
                rclpy.shutdown()
        except Exception:
            pass
