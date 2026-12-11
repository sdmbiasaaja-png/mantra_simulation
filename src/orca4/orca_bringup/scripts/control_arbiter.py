#!/usr/bin/env python3

import math
import json
import os
import stat
import time
import rclpy
from geometry_msgs.msg import PoseStamped, Point, Vector3
from nav_msgs.msg import Odometry
from mavros_msgs.msg import OverrideRCIn, State
from mavros_msgs.srv import SetMode
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from std_msgs.msg import String, Bool, Float64
from std_srvs.srv import SetBool


class ControlArbiter(Node):
    def __init__(self):
        super().__init__('control_arbiter')
        self.declare_parameter('input_timeout', 0.5)
        # 3D Station-Keeping Gains (Critically Damped & Anti-Spinning for Strong Ocean Currents)
        self.declare_parameter('kp_surge', 95.0)
        self.declare_parameter('ki_surge', 25.0)
        self.declare_parameter('kd_surge', 85.0)
        self.declare_parameter('kp_sway', 115.0)
        self.declare_parameter('ki_sway', 30.0)
        self.declare_parameter('kd_sway', 95.0)
        self.declare_parameter('kp_heave', 105.0)
        self.declare_parameter('ki_heave', 25.0)
        self.declare_parameter('kd_heave', 70.0)
        self.declare_parameter('kp_yaw', 450.0)
        self.declare_parameter('ki_yaw', 35.0)
        self.declare_parameter('kd_yaw', 180.0)

        self.autonomous = False
        self.auto_submode = 'AUTONOMOUS'
        self.armed = False
        self.connected = False
        self.last_state_mono = None
        self.state_timeout_sec = 2.5
        self._state_stale_warned = False
        self.hold_active = False
        self.hold_3d_active = False
        self.estop_active = False

        self.manual_message = None
        self.autonomous_message = None
        self.manual_time = None
        self.autonomous_time = None
        self.avoidance_message = None
        self.avoidance_time = None

        # Position and Velocity tracking state
        self.cur_x = 0.0
        self.cur_y = 0.0
        self.cur_z = -2.0
        self.cur_yaw = 0.0
        self.cur_vx = 0.0
        self.cur_vy = 0.0
        self.cur_vz = 0.0
        self.cur_wz = 0.0
        self.pose_received = False
        self.gz_odom_received = False

        # 3D Position Hold Target Setpoint
        self.hold_target_x = 0.0
        self.hold_target_y = 0.0
        self.hold_target_z = -2.0
        self.hold_target_yaw = 0.0
        self.hold_setpoint_locked = False

        # PID Integrals & Derivatives (World & Body Frame)
        self.err_x_integral = 0.0
        self.err_y_integral = 0.0
        self.err_surge_integral = 0.0
        self.err_sway_integral = 0.0
        self.err_heave_integral = 0.0
        self.err_yaw_integral = 0.0
        self.last_err_surge = 0.0
        self.last_err_sway = 0.0
        self.last_err_heave = 0.0
        self.last_err_yaw = 0.0
        self.last_hold_time = None
        self.last_body_vx = 0.0
        self.last_body_vy = 0.0
        self.last_body_vz = 0.0
        self.filt_ext_surge = 0.0
        self.filt_ext_sway = 0.0
        self.filt_ext_heave = 0.0
        self.last_cmd_surge = 0.0
        self.last_cmd_sway = 0.0
        self.last_cmd_heave = 0.0
        self.last_cmd_yaw = 0.0

        self.publisher = self.create_publisher(
            OverrideRCIn, '/mavros/rc/override', 10)
        self.mode_publisher = self.create_publisher(String, '/control/mode', 10)
        self.conn_client = self.create_client(SetBool, '/conn')
        self.set_mode_client = self.create_client(SetMode, '/mavros/set_mode')

        self.create_subscription(
            OverrideRCIn, '/control/manual/rc_override',
            self.manual_callback, 10)
        self.create_subscription(
            OverrideRCIn, '/control/autonomous/rc_override',
            self.autonomous_callback, 10)
        self.create_subscription(
            OverrideRCIn, '/control/avoidance/rc_override',
            self.avoidance_callback, 10)
        self.create_subscription(
            Bool, '/control/hold_3d',
            self.hold_3d_callback, 10)
        self.create_subscription(
            Bool, '/control/estop',
            self.estop_callback, 10)
        self.create_subscription(
            String, '/control/mode_request',
            self.mode_request_callback, 10)
        self.create_subscription(
            Point, '/control/hold_3d_setpoint',
            self.hold_setpoint_callback, 10)
        self.create_subscription(
            Float64, '/control/target_depth',
            self.target_depth_callback, 10)
        self.create_subscription(State, '/mavros/state', self.state_callback, 10)
        self.create_subscription(
            Vector3, '/environment/ocean_current',
            self.ocean_current_callback, 10)

        # Active current monitoring attributes
        self.current_fx = 0.0
        self.current_fy = 0.0
        self.current_fz = 0.0
        self.sadeng_current_active = False

        # Pose subscriptions with BEST_EFFORT QoS
        qos_best_effort = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=10
        )
        self.create_subscription(
            PoseStamped, '/mavros/local_position/pose',
            self.pose_callback, qos_best_effort)
        self.create_subscription(
            Odometry, '/model/bluerov2_heavy/odometry',
            self.gz_odom_callback, qos_best_effort)

        self.mode_service = self.create_service(
            SetBool, '/control/set_autonomous', self.set_autonomous)
        self.timer = self.create_timer(0.05, self.publish_control)
        self.add_on_set_parameters_callback(self.parameters_callback)

    def parameters_callback(self, params):
        from rcl_interfaces.msg import SetParametersResult
        for param in params:
            try:
                val = float(param.value)
            except (TypeError, ValueError):
                return SetParametersResult(successful=False, reason=f'Non-numeric parameter {param.name}')
            if not math.isfinite(val):
                return SetParametersResult(successful=False, reason=f'Non-finite parameter {param.name}')
            if param.name == 'input_timeout':
                if not (0.05 <= val <= 5.0):
                    return SetParametersResult(successful=False, reason='input_timeout must be in [0.05, 5.0]')
            elif param.name.startswith(('kp_', 'ki_', 'kd_')):
                if not (0.0 <= val <= 2000.0):
                    return SetParametersResult(successful=False, reason=f'{param.name} must be in [0.0, 2000.0]')
            self.get_logger().info(f"⚓ [PARAM UPDATE] /control_arbiter {param.name} = {val}")
        return SetParametersResult(successful=True)

    def set_ardusub_mode(self, mode_name: str):
        try:
            if hasattr(self, 'set_mode_client') and self.set_mode_client.service_is_ready():
                req = SetMode.Request()
                req.custom_mode = mode_name
                self.set_mode_client.call_async(req)
        except Exception:
            pass

    def _has_fresh_gz_odom(self) -> bool:
        if not getattr(self, 'gz_odom_received', False):
            return False
        last_mono = getattr(self, '_last_gz_odom_mono', None)
        if last_mono is None:
            return True
        if (time.monotonic() - last_mono) > 1.0:
            self.gz_odom_received = False
            return False
        return True

    def pose_callback(self, msg: PoseStamped):
        if not self._has_fresh_gz_odom():
            now = self.get_clock().now()
            px = float(msg.pose.position.x)
            py = float(msg.pose.position.y)
            pz = float(msg.pose.position.z)
            qx = float(msg.pose.orientation.x)
            qy = float(msg.pose.orientation.y)
            qz = float(msg.pose.orientation.z)
            qw = float(msg.pose.orientation.w)
            if not all(math.isfinite(v) for v in (px, py, pz, qx, qy, qz, qw)):
                return
            siny_cosp = 2.0 * (qw * qz + qx * qy)
            cosy_cosp = 1.0 - 2.0 * (qy * qy + qz * qz)
            yaw = math.atan2(siny_cosp, cosy_cosp)

            if getattr(self, '_last_pose_time', None) is not None and getattr(self, 'pose_received', False):
                dt = (now - self._last_pose_time).nanoseconds / 1e9
                if 0.01 <= dt <= 0.3:
                    raw_vx = (px - self.cur_x) / dt
                    raw_vy = (py - self.cur_y) / dt
                    raw_vz = (pz - self.cur_z) / dt
                    d_yaw = (yaw - self.cur_yaw + math.pi) % (2.0 * math.pi) - math.pi
                    raw_wz = d_yaw / dt
                    a = 0.45
                    self.cur_vx = a * raw_vx + (1.0 - a) * self.cur_vx
                    self.cur_vy = a * raw_vy + (1.0 - a) * self.cur_vy
                    self.cur_vz = a * raw_vz + (1.0 - a) * self.cur_vz
                    self.cur_wz = a * raw_wz + (1.0 - a) * self.cur_wz

            self.cur_x = px
            self.cur_y = py
            self.cur_z = pz
            self.cur_yaw = yaw
            self._last_pose_time = now
            self.pose_received = True

    def gz_odom_callback(self, msg: Odometry):
        px = float(msg.pose.pose.position.x)
        py = float(msg.pose.pose.position.y)
        pz = float(msg.pose.pose.position.z)
        vx = float(msg.twist.twist.linear.x)
        vy = float(msg.twist.twist.linear.y)
        vz = float(msg.twist.twist.linear.z)
        wz = float(msg.twist.twist.angular.z)
        qx = float(msg.pose.pose.orientation.x)
        qy = float(msg.pose.pose.orientation.y)
        qz = float(msg.pose.pose.orientation.z)
        qw = float(msg.pose.pose.orientation.w)
        if not all(math.isfinite(v) for v in (px, py, pz, vx, vy, vz, wz, qx, qy, qz, qw)):
            return
        self.cur_x = px
        self.cur_y = py
        self.cur_z = pz
        self.cur_vx = vx
        self.cur_vy = vy
        self.cur_vz = vz
        self.cur_wz = wz
        siny_cosp = 2.0 * (qw * qz + qx * qy)
        cosy_cosp = 1.0 - 2.0 * (qy * qy + qz * qz)
        self.cur_yaw = math.atan2(siny_cosp, cosy_cosp)
        self.pose_received = True
        self.gz_odom_received = True
        self._last_gz_odom_mono = time.monotonic()

    def ocean_current_callback(self, msg: Vector3):
        fx = float(msg.x)
        fy = float(msg.y)
        fz = float(msg.z)
        if not all(math.isfinite(v) for v in (fx, fy, fz)):
            return
        self.current_fx = fx
        self.current_fy = fy
        self.current_fz = fz
        self.sadeng_current_active = bool(abs(self.current_fx) > 0.5 or abs(self.current_fy) > 0.5)

    def is_sadeng_active(self) -> bool:
        if getattr(self, 'sadeng_current_active', False):
            return True
        runtime_base = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache")
        candidates = (
            os.path.join(runtime_base, "mantrarov", "current_state.json"),
            os.path.expanduser("~/.cache/mantrarov/current_state.json"),
        )
        for state_file in candidates:
            if not os.path.exists(state_file):
                continue
            try:
                flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0)
                fd = os.open(state_file, flags)
                try:
                    st = os.fstat(fd)
                    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_size > 4096:
                        continue
                    raw = os.read(fd, 4096).decode('utf-8')
                finally:
                    os.close(fd)
                data = json.loads(raw)
                if (
                    isinstance(data, dict)
                    and data.get('active', False)
                    and isinstance(data.get('timestamp'), (int, float))
                    and math.isfinite(float(data['timestamp']))
                    and (time.time() - float(data['timestamp']) < 600.0)
                ):
                    return True
            except Exception:
                pass
        return False

    def target_depth_callback(self, msg: Float64):
        val = float(msg.data)
        if not math.isfinite(val):
            self.get_logger().warn('⚠️ [ARBITER] Ignoring non-finite /control/target_depth')
            return
        # Safe clamp depth setpoint between 0.50m (shallow step test) and 8.50m (safe seabed margin)
        val_clamped = max(0.50, min(8.50, abs(val)))
        new_target_z = -val_clamped
        if abs(new_target_z - getattr(self, 'hold_target_z', -2.0)) > 0.02:
            if abs(new_target_z - getattr(self, 'hold_target_z', -2.0)) > 0.4:
                # Zero Integral Reset on setpoint transition to eliminate windup overshoot!
                self.err_heave_integral = 0.0
            self.hold_target_z = new_target_z
            self.get_logger().info(f"⚓ [ARBITER DEPTH TARGET] Target Z set to: {self.hold_target_z:.2f} m")

    def hold_setpoint_callback(self, msg: Point):
        tx = float(msg.x)
        ty = float(msg.y)
        tz = float(msg.z)
        if not all(math.isfinite(v) for v in (tx, ty, tz)):
            self.get_logger().warn('⚠️ [ARBITER] Ignoring non-finite /control/hold_3d_setpoint')
            return
        self.hold_target_x = max(-500.0, min(500.0, tx))
        self.hold_target_y = max(-500.0, min(500.0, ty))
        self.hold_target_z = max(-8.50, min(-0.25, tz))
        self.hold_setpoint_locked = True
        self.reset_hold_pid()
        self.get_logger().info(
            f'🎯 [3D HOLD SETPOINT UPDATED] Target: X={self.hold_target_x:.2f}m, Y={self.hold_target_y:.2f}m, Z={self.hold_target_z:.2f}m'
        )

    def lock_hold_setpoint(self):
        self.hold_target_x = self.cur_x if self.pose_received else 0.0
        self.hold_target_y = self.cur_y if self.pose_received else 0.0
        self.hold_target_z = self.cur_z if self.pose_received else 0.0
        self.hold_target_yaw = self.cur_yaw if self.pose_received else 0.0
        self.hold_setpoint_locked = True
        self.reset_hold_pid()
        self.get_logger().info(
            f'⚓ [3D HOLD LOCKED] Target: X={self.hold_target_x:.2f}m, Y={self.hold_target_y:.2f}m, Z={self.hold_target_z:.2f}m, Yaw={math.degrees(self.hold_target_yaw):.1f}°'
        )

    def reset_hold_pid(self):
        self.err_x_integral = 0.0
        self.err_y_integral = 0.0
        self.err_surge_integral = 0.0
        self.err_sway_integral = 0.0
        self.err_heave_integral = 0.0
        self.err_yaw_integral = 0.0
        self.last_err_surge = 0.0
        self.last_err_sway = 0.0
        self.last_err_heave = 0.0
        self.last_err_yaw = 0.0
        self.last_hold_time = None
        self.last_body_vx = 0.0
        self.last_body_vy = 0.0
        self.last_body_vz = 0.0
        self.filt_ext_surge = 0.0
        self.filt_ext_sway = 0.0
        self.filt_ext_heave = 0.0
        self.last_cmd_surge = 0.0
        self.last_cmd_sway = 0.0
        self.last_cmd_heave = 0.0
        self.last_cmd_yaw = 0.0

    def call_conn(self, enable: bool):
        try:
            if hasattr(self, 'conn_client') and self.conn_client.service_is_ready():
                req = SetBool.Request()
                req.data = enable
                self.conn_client.call_async(req)
        except Exception:
            pass

    def estop_callback(self, message: Bool):
        if bool(message.data):
            self.estop_active = True
            self.autonomous = False
            self.hold_active = False
            self.hold_3d_active = False
            self.hold_setpoint_locked = False
            self.manual_message = None
            self.manual_time = None
            self.autonomous_message = None
            self.autonomous_time = None
            self.avoidance_message = None
            self.avoidance_time = None
            self.reset_hold_pid()
            self.call_conn(False)
            self.publisher.publish(self.neutral_message())
            mode_msg = String()
            mode_msg.data = 'MANUAL'
            self.mode_publisher.publish(mode_msg)
            self.get_logger().error('🛑 [E-STOP LATCHED] Emergency stop engaged! Forcing neutral 1500 us PWM & MANUAL.')
        else:
            if getattr(self, 'estop_active', False):
                self.get_logger().info('✅ [E-STOP RESET] Emergency stop latch released -> Safe DISARMED / MANUAL.')
            self.estop_active = False
            self.autonomous = False
            self.hold_active = False
            self.hold_3d_active = False
            self.hold_setpoint_locked = False
            self.manual_message = None
            self.manual_time = None
            self.autonomous_message = None
            self.autonomous_time = None
            self.reset_hold_pid()
            self.publisher.publish(self.neutral_message())
            mode_msg = String()
            mode_msg.data = 'MANUAL'
            self.mode_publisher.publish(mode_msg)

    def mode_request_callback(self, message: String):
        if getattr(self, 'estop_active', False):
            self.get_logger().warn('🛑 [ARBITER] Ignoring mode_request while E-STOP latch is active.')
            return
        now_sec = self.get_clock().now().nanoseconds / 1e9
        raw = message.data.strip()
        req = raw.upper()
        prev_mode = 'HOLD' if getattr(self, 'hold_active', False) else ('AUTO_FAST' if self.autonomous and 'FAST' in getattr(self, 'auto_submode', '') else ('AUTO_PRESISI' if self.autonomous else 'MANUAL'))

        # Determine target mode
        if 'HOLD' in req or '3D' in req:
            target_mode = 'HOLD'
        elif 'MANUAL' in req:
            target_mode = 'MANUAL'
        elif 'FAST' in req:
            target_mode = 'AUTO_FAST'
        elif 'AUTO' in req or 'PRECIS' in req:
            target_mode = 'AUTO_PRESISI'
        else:
            self.get_logger().warn(f'⚠️ [ARBITER] Unknown mode request: {raw}')
            return

        # If already in the target mode, ignore to prevent redundant resets and mode flapping
        if target_mode == prev_mode:
            return

        # Anti-flapping debounce: minimum 0.25s between contradictory mode switches
        if (now_sec - getattr(self, '_last_mode_switch_time', 0.0)) < 0.25:
            self.get_logger().warn(f'⏳ [ARBITER] Mengabaikan mode flapping cepat ke {target_mode} (Anti-Flap Debounce)')
            return
        self._last_mode_switch_time = now_sec

        if target_mode == 'HOLD':
            self.autonomous = False
            self.hold_active = True
            self.hold_3d_active = True
            self.call_conn(False)
            self.lock_hold_setpoint()
            self.set_ardusub_mode('STABILIZE')
            self.get_logger().info(f'⚓ [ARBITER] Mode Switch: {prev_mode} -> HOLD (Requested: {raw})')
            print(f'\n⚓ [ARBITER] >>> MODE SWITCHED TO: HOLD (Station Keeping 6-DoF STABILIZE Aktif) <<<\n', flush=True)
        elif target_mode == 'MANUAL':
            self.autonomous = False
            self.hold_active = False
            self.hold_3d_active = False
            self.hold_setpoint_locked = False
            self.reset_hold_pid()
            self.call_conn(False)
            self.set_ardusub_mode('MANUAL')
            self.autonomous_message = None
            self.autonomous_time = None
            self.manual_message = None
            self.manual_time = None
            self.publisher.publish(self.neutral_message())
            self.get_logger().info(f'🕹️ [ARBITER] Mode Switch: {prev_mode} -> MANUAL (Requested: {raw})')
            print(f'\n🕹️ [ARBITER] >>> MODE SWITCHED TO: MANUAL (Pilot Kendali Penuh) <<<\n', flush=True)
        elif target_mode == 'AUTO_FAST':
            self.autonomous = True
            self.hold_active = False
            self.hold_3d_active = False
            self.hold_setpoint_locked = False
            self.reset_hold_pid()
            self.auto_submode = 'AUTO_FAST'
            self.call_conn(True)
            self.set_ardusub_mode('STABILIZE')
            self.get_logger().info(f'🚀 [ARBITER] Mode Switch: {prev_mode} -> AUTO_FAST (Requested: {raw})')
            print(f'\n🚀 [ARBITER] >>> MODE SWITCHED TO: AUTO_FAST (0.85 m/s Cruise) <<<\n', flush=True)
        elif target_mode == 'AUTO_PRESISI':
            self.autonomous = True
            self.hold_active = False
            self.hold_3d_active = False
            self.hold_setpoint_locked = False
            self.reset_hold_pid()
            self.auto_submode = 'AUTO_PRESISI'
            self.call_conn(True)
            self.set_ardusub_mode('STABILIZE')
            self.get_logger().info(f'🎯 [ARBITER] Mode Switch: {prev_mode} -> AUTO_PRESISI (Requested: {raw})')
            print(f'\n🎯 [ARBITER] >>> MODE SWITCHED TO: AUTO_PRESISI (0.60 m/s Precision) <<<\n', flush=True)

    def hold_3d_callback(self, message: Bool):
        if getattr(self, 'estop_active', False):
            return
        if message.data and not getattr(self, 'hold_active', False):
            self.hold_active = True
            self.hold_3d_active = True
            self.autonomous = False
            self.lock_hold_setpoint()
            self.set_ardusub_mode('STABILIZE')
            self.get_logger().info('⚓ [ARBITER] HOLD activated via /control/hold_3d (STABILIZE)')
        elif not message.data and getattr(self, 'hold_active', False):
            self.hold_active = False
            self.hold_3d_active = False
            self.hold_setpoint_locked = False
            self.reset_hold_pid()
            self.set_ardusub_mode('MANUAL')
            self.get_logger().info('🕹️ [ARBITER] HOLD deactivated via /control/hold_3d')

    @staticmethod
    def _sanitize_rc_message(message: OverrideRCIn):
        if message is None or not hasattr(message, 'channels') or len(message.channels) < 6:
            return None
        clean = OverrideRCIn()
        chans = [int(x) for x in message.channels]
        if len(chans) < 18:
            chans.extend([int(OverrideRCIn.CHAN_NOCHANGE)] * (18 - len(chans)))
        for idx in range(6):
            v = chans[idx]
            if v != int(OverrideRCIn.CHAN_NOCHANGE) and v != 0:
                chans[idx] = max(1100, min(1900, v))
        clean.channels = chans[:18]
        return clean

    def avoidance_callback(self, message):
        clean = self._sanitize_rc_message(message)
        if clean is not None:
            self.avoidance_message = clean
            self.avoidance_time = self.get_clock().now()

    def manual_callback(self, message):
        clean = self._sanitize_rc_message(message)
        if clean is not None:
            self.manual_message = clean
            self.manual_time = self.get_clock().now()

    def autonomous_callback(self, message):
        clean = self._sanitize_rc_message(message)
        if clean is not None:
            self.autonomous_message = clean
            self.autonomous_time = self.get_clock().now()

    def state_callback(self, message):
        self.armed = bool(message.armed)
        self.connected = bool(message.connected)
        self.last_state_mono = time.monotonic()
        self._state_stale_warned = False

    def set_autonomous(self, request, response):
        if getattr(self, 'estop_active', False) and request.data:
            response.success = False
            response.message = 'estop_latched'
            return response
        self.autonomous = request.data
        if not self.autonomous:
            self.hold_active = False
            self.hold_3d_active = False
            self.hold_setpoint_locked = False
            self.reset_hold_pid()
            self.autonomous_message = None
            self.autonomous_time = None
            self.manual_message = None
            self.manual_time = None
            self.publisher.publish(self.neutral_message())
        else:
            self.hold_active = False
            self.hold_3d_active = False
            self.hold_setpoint_locked = False
            self.reset_hold_pid()
            self.call_conn(True)
            self.set_ardusub_mode('STABILIZE')
        response.success = True
        response.message = 'autonomous' if self.autonomous else 'manual'
        self.get_logger().info(f'Control mode: {response.message}')
        return response

    def compute_3d_hold_message(self, now):
        if not self.hold_setpoint_locked:
            self.lock_hold_setpoint()

        if self.last_hold_time is None:
            dt = 0.05
        else:
            dt = (now - self.last_hold_time).nanoseconds / 1e9
            dt = max(0.01, min(0.2, dt))
        self.last_hold_time = now

        # Errors in World (East-North-Up) Frame
        err_x = self.hold_target_x - self.cur_x
        err_y = self.hold_target_y - self.cur_y
        err_z = self.hold_target_z - self.cur_z

        err_yaw = (self.hold_target_yaw - self.cur_yaw + math.pi) % (2.0 * math.pi) - math.pi
        # Smooth heading calm zone (0.85 deg deadband, linear fade to 2.8 deg) to eliminate micro-hunting
        fade_yaw = min(1.0, max(0.0, (abs(err_yaw) - 0.015) / 0.035))
        err_yaw = err_yaw * fade_yaw

        # Transform Position Errors to Robot Body Frame (Surge / Sway) with 2cm calm zone
        horiz_dist = math.hypot(err_x, err_y)
        fade_pos = min(1.0, max(0.0, (horiz_dist - 0.02) / 0.05)) if horiz_dist < 0.07 else 1.0
        cos_y = math.cos(self.cur_yaw)
        sin_y = math.sin(self.cur_yaw)
        err_surge = (cos_y * err_x + sin_y * err_y) * fade_pos
        err_sway = (-sin_y * err_x + cos_y * err_y) * fade_pos

        # Velocity in Robot Body Frame:
        # If gz_odom_received is True, msg.twist.twist.linear is ALREADY in the base_link body frame!
        # Rotating an already-body-frame velocity leads to 90-degree cross-coupling instability.
        if self._has_fresh_gz_odom():
            body_vx = self.cur_vx
            body_vy = self.cur_vy
            body_vz = self.cur_vz
        else:
            body_vx = cos_y * self.cur_vx + sin_y * self.cur_vy
            body_vy = -sin_y * self.cur_vx + cos_y * self.cur_vy
            body_vz = self.cur_vz

        # Velocity Damping terms (using true robot body velocities)
        d_surge = -body_vx
        d_sway = -body_vy
        d_heave = -body_vz
        d_yaw = -self.cur_wz

        self.last_err_surge = err_surge
        self.last_err_sway = err_sway
        self.last_err_heave = err_z
        self.last_err_yaw = err_yaw

        kp_surge = self.get_parameter('kp_surge').value
        ki_surge = self.get_parameter('ki_surge').value
        kd_surge = self.get_parameter('kd_surge').value

        kp_sway = self.get_parameter('kp_sway').value
        ki_sway = self.get_parameter('ki_sway').value
        kd_sway = self.get_parameter('kd_sway').value

        kp_heave = self.get_parameter('kp_heave').value
        ki_heave = self.get_parameter('ki_heave').value
        kd_heave = self.get_parameter('kd_heave').value

        kp_yaw = self.get_parameter('kp_yaw').value
        ki_yaw = self.get_parameter('ki_yaw').value
        kd_yaw = self.get_parameter('kd_yaw').value

        # Conditional World-Frame Anti-Windup Clamping:
        # Prevents integral windup overshoot by only integrating if output is not saturated
        # or if error opposes the current output direction (unwinding).
        max_int_horiz = 340.0 / max(1.0, max(ki_surge, ki_sway))
        max_int_heave = 340.0 / max(1.0, ki_heave)
        max_int_yaw = 240.0 / max(1.0, ki_yaw)

        # Rotate previous body command into world frame to strictly compare against world errors
        cmd_w_x = cos_y * getattr(self, 'last_cmd_surge', 0.0) - sin_y * getattr(self, 'last_cmd_sway', 0.0)
        cmd_w_y = sin_y * getattr(self, 'last_cmd_surge', 0.0) + cos_y * getattr(self, 'last_cmd_sway', 0.0)

        if abs(getattr(self, 'last_cmd_surge', 0.0)) < 360.0 or (cmd_w_x * err_x < 0):
            self.err_x_integral = max(-max_int_horiz, min(max_int_horiz, self.err_x_integral + err_x * dt))
        if abs(getattr(self, 'last_cmd_sway', 0.0)) < 360.0 or (cmd_w_y * err_y < 0):
            self.err_y_integral = max(-max_int_horiz, min(max_int_horiz, self.err_y_integral + err_y * dt))
        if abs(getattr(self, 'last_cmd_heave', 0.0)) < 360.0 or (self.last_cmd_heave * err_z < 0):
            self.err_heave_integral = max(-max_int_heave, min(max_int_heave, self.err_heave_integral + err_z * dt))
        if abs(getattr(self, 'last_cmd_yaw', 0.0)) < 300.0 or (self.last_cmd_yaw * err_yaw < 0):
            self.err_yaw_integral = max(-max_int_yaw, min(max_int_yaw, self.err_yaw_integral + err_yaw * dt))

        # Project World Integral into Current Body Frame (Surge / Sway)
        int_surge = cos_y * self.err_x_integral + sin_y * self.err_y_integral
        int_sway = -sin_y * self.err_x_integral + cos_y * self.err_y_integral
        self.err_surge_integral = int_surge
        self.err_sway_integral = int_sway

        # Critically Damped Linear PID calibrated for ArduSub STABILIZE (zero roll tilt, zero hunting)
        cmd_surge = kp_surge * err_surge + ki_surge * int_surge + kd_surge * d_surge
        cmd_sway = kp_sway * err_sway + ki_sway * int_sway + kd_sway * d_sway
        cmd_heave = kp_heave * err_z + ki_heave * self.err_heave_integral + kd_heave * d_heave
        cmd_yaw = 0.45 * (kp_yaw * err_yaw + ki_yaw * self.err_yaw_integral + kd_yaw * d_yaw)

        # Gentle progressive stiction compensation only outside calm band (zero step-jump chattering)
        if abs(cmd_surge) > 12.0:
            cmd_surge += math.copysign(8.0, cmd_surge) * min(1.0, (abs(cmd_surge) - 12.0) / 25.0)
        if abs(cmd_sway) > 12.0:
            cmd_sway += math.copysign(8.0, cmd_sway) * min(1.0, (abs(cmd_sway) - 12.0) / 25.0)

        # Anti-Spin Priority Decoupling (Heading Authority Reservation):
        yaw_headroom = max(160.0, 400.0 - abs(cmd_yaw) * 0.75)
        horiz_norm = math.hypot(cmd_surge, cmd_sway)
        if horiz_norm > yaw_headroom:
            scale = yaw_headroom / horiz_norm
            cmd_surge *= scale
            cmd_sway *= scale

        # Full throw limits (±400 PWM horizontal/vertical, ±180 PWM yaw rate in STABILIZE)
        cmd_surge = max(-400.0, min(400.0, cmd_surge))
        cmd_sway = max(-400.0, min(400.0, cmd_sway))
        cmd_heave = max(-400.0, min(400.0, cmd_heave))
        cmd_yaw = max(-180.0, min(180.0, cmd_yaw))

        self.last_cmd_surge = cmd_surge
        self.last_cmd_sway = cmd_sway
        self.last_cmd_heave = cmd_heave
        self.last_cmd_yaw = cmd_yaw

        msg = OverrideRCIn()
        msg.channels = [OverrideRCIn.CHAN_NOCHANGE] * 18
        msg.channels[0] = 1500  # Pitch
        msg.channels[1] = 1500  # Roll
        msg.channels[2] = int(round(1500 + cmd_heave))  # Throttle (Z)
        msg.channels[3] = int(round(1500 - cmd_yaw))    # Yaw
        msg.channels[4] = int(round(1500 + cmd_surge))  # Forward (X)
        msg.channels[5] = int(round(1500 - cmd_sway))   # Lateral (Y)
        return msg

    def publish_control(self):
        if getattr(self, 'estop_active', False):
            self.autonomous = False
            self.hold_active = False
            self.hold_3d_active = False
            self.reset_hold_pid()
            self.publisher.publish(self.neutral_message())
            mode = String()
            mode.data = 'MANUAL'
            self.mode_publisher.publish(mode)
            return
        now = self.get_clock().now()
        mono_now = time.monotonic()
        if self.last_state_mono is None or (mono_now - self.last_state_mono) > self.state_timeout_sec:
            if (self.connected or self.armed or self.autonomous or self.hold_active or self.hold_3d_active) and not self._state_stale_warned:
                self.get_logger().warn('⚠️ [FAILSAFE] /mavros/state heartbeat lost or stale (>2.5s); forcing neutral RC & safe state.')
                self._state_stale_warned = True
            self.connected = False
            self.armed = False
            self.autonomous = False
            self.hold_active = False
            self.hold_3d_active = False
            self.hold_setpoint_locked = False

        timeout = float(self.get_parameter('input_timeout').value)
        message = None
        timestamp = None
        avoidance_active = False

        is_hold = getattr(self, 'hold_active', False) or getattr(self, 'hold_3d_active', False)

        if is_hold:
            self.autonomous = False
            # Closed-Loop Station Keeping: Always execute PID controller against current!
            # If pilot displaces stick, reposition the locked setpoint smoothly:
            if self.manual_message is not None and self.manual_time is not None:
                age_m = (now - self.manual_time).nanoseconds / 1e9
                if age_m < timeout:
                    ch_surge = self.manual_message.channels[4] - 1500
                    ch_sway = 1500 - self.manual_message.channels[5]
                    ch_heave = self.manual_message.channels[2] - 1500
                    ch_yaw = 1500 - self.manual_message.channels[3]
                    dt_slew = 0.05

                    cos_y = math.cos(self.cur_yaw)
                    sin_y = math.sin(self.cur_yaw)

                    if abs(ch_surge) > 60:
                        v_s = (ch_surge / 400.0) * 0.40
                        self.hold_target_x += (cos_y * v_s) * dt_slew
                        self.hold_target_y += (sin_y * v_s) * dt_slew

                    if abs(ch_sway) > 60:
                        v_sw = (ch_sway / 400.0) * 0.40
                        self.hold_target_x += (-sin_y * v_sw) * dt_slew
                        self.hold_target_y += (cos_y * v_sw) * dt_slew

                    if abs(ch_heave) > 60:
                        v_h = (ch_heave / 400.0) * 0.30
                        self.hold_target_z = max(-8.50, min(-0.25, self.hold_target_z + v_h * dt_slew))

                    if abs(ch_yaw) > 60:
                        v_y = (ch_yaw / 400.0) * 0.50
                        self.hold_target_yaw = (self.hold_target_yaw + v_y * dt_slew + math.pi) % (2.0 * math.pi) - math.pi

            message = self.compute_3d_hold_message(now)
            timestamp = now

        elif self.autonomous and self.armed:
            if self.avoidance_message is not None and self.avoidance_time is not None:
                age_avoid = (now - self.avoidance_time).nanoseconds / 1e9
                if age_avoid < timeout:
                    message = self.avoidance_message
                    timestamp = self.avoidance_time
                    avoidance_active = True

            if not avoidance_active:
                message = self.autonomous_message
                timestamp = self.autonomous_time

            # Ensure target operational depth (hold_target_z, e.g. -2.0m cruise or -5.0m dive-under) is always actively controlled & locked!
            if message is not None and hasattr(message, 'channels') and len(message.channels) > 2:
                kp_h = float(self.get_parameter('kp_heave').value)
                ki_h = float(self.get_parameter('ki_heave').value)
                kd_h = float(self.get_parameter('kd_heave').value)
                target_z = getattr(self, 'hold_target_z', -2.0)
                err_z = target_z - self.cur_z
                d_heave = -self.cur_vz
                self.err_heave_integral = max(-10.0, min(10.0, self.err_heave_integral + err_z * 0.05))
                cmd_heave = kp_h * err_z + ki_h * self.err_heave_integral + kd_h * d_heave
                cmd_heave = max(-400.0, min(400.0, cmd_heave))
                self.last_cmd_heave = cmd_heave
                message.channels[2] = int(round(1500 + cmd_heave))

            # --- ANTI-SATURATION THRUSTER PRIORITY ALLOCATION (Yaw & Sway/CTE over Surge) ---
            # Order of Priority:
            # 1. Depth/Heave (handled by channels[2] above)
            # 2. Heading/Yaw (channels[3])
            # 3. Sway/CTE & Current Rejection (channels[5])
            # 4. Surge Forward Speed (channels[4]) gets remainder of horizontal headroom (max 320 us out of 400 us)
            if message is not None and hasattr(message, 'channels') and len(message.channels) >= 6:
                ch_yaw_raw = message.channels[3]
                ch_fwd_raw = message.channels[4]
                ch_lat_raw = message.channels[5]
                if (ch_yaw_raw != OverrideRCIn.CHAN_NOCHANGE and
                    ch_fwd_raw != OverrideRCIn.CHAN_NOCHANGE and
                    ch_lat_raw != OverrideRCIn.CHAN_NOCHANGE):

                    r_pwm = max(-240.0, min(240.0, float(1500 - ch_yaw_raw)))
                    u_pwm = float(ch_fwd_raw - 1500)
                    v_pwm = float(1500 - ch_lat_raw)

                    # Dynamic Headroom Mixer: If total horizontal demand > 340 us (out of 400 us max),
                    # prioritize yaw and sway/CTE by scaling down surge demand first while keeping yaw bounded
                    total_horiz_demand = abs(u_pwm) + abs(v_pwm) + abs(r_pwm)
                    if total_horiz_demand > 340.0:
                        essential_demand = abs(v_pwm) + abs(r_pwm)
                        avail_surge = max(0.0, 340.0 - essential_demand)
                        if abs(u_pwm) > avail_surge:
                            u_pwm = math.copysign(avail_surge, u_pwm) if abs(u_pwm) > 1e-3 else 0.0

                    message.channels[3] = int(round(1500 - r_pwm))
                    message.channels[4] = int(round(1500 + u_pwm))
        else:
            message = self.manual_message
            timestamp = self.manual_time

        if message is None or timestamp is None:
            message = self.neutral_message()
        else:
            age = (now - timestamp).nanoseconds / 1e9
            if age > timeout and not is_hold:
                message = self.neutral_message()

        if not self.connected or not self.armed:
            message = self.neutral_message()
            self.reset_hold_pid()
        else:
            message = self._sanitize_rc_message(message) or self.neutral_message()

        self.publisher.publish(message)
        mode = String()
        if is_hold:
            mode.data = 'HOLD'
        elif self.autonomous:
            sub = getattr(self, 'auto_submode', 'AUTONOMOUS')
            if 'FAST' in sub:
                mode.data = 'AUTO_FAST'
            else:
                mode.data = 'AUTO_PRESISI'
        else:
            mode.data = 'MANUAL'
        self.mode_publisher.publish(mode)

    @staticmethod
    def neutral_message():
        message = OverrideRCIn()
        message.channels = [OverrideRCIn.CHAN_NOCHANGE] * 18
        for index in (0, 1, 2, 3, 4, 5):
            message.channels[index] = 1500
        return message


def main(args=None):
    rclpy.init(args=args)
    node = ControlArbiter()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
