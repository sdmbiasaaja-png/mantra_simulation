#!/usr/bin/env python3
"""
ROS 2 <-> MOOS-IvP Bridge for BlueROV2
---------------------------------------
Connects ROS 2 (Gazebo / ArduSub / MAVROS) to MOOS-IvP (MOOSDB, pHelmIvP, pMarineViewer).

Data Flow:
- Subscribes to ROS 2 Odometry / Pose -> extracts position, orientation, depth, speed
- Publishes navigation variables to MOOSDB (NAV_X, NAV_Y, NAV_HEADING, NAV_DEPTH, NAV_SPEED, NODE_REPORT_LOCAL)
- Subscribes to MOOSDB helm decision variables (DESIRED_HEADING, DESIRED_SPEED, DESIRED_DEPTH)
- Computes closed-loop heading and depth rates -> publishes geometry_msgs/Twist to /cmd_vel
"""

import math
import os
import json
import stat
import time
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist, PoseStamped, Vector3
from mavros_msgs.msg import Altitude, State
from mavros_msgs.srv import CommandBool, SetMode
from sensor_msgs.msg import Imu
from std_msgs.msg import String, Bool, Float64
from std_srvs.srv import SetBool
import sys
import numpy as np
import pymoos

try:
    from moos_bridge.gazebo_world_obstacle_manager import get_obstacle_manager, ClearanceDecision
except ImportError:
    try:
        from gazebo_world_obstacle_manager import get_obstacle_manager, ClearanceDecision
    except ImportError:
        sys.path.append(os.path.dirname(__file__))
        from gazebo_world_obstacle_manager import get_obstacle_manager, ClearanceDecision

# Optional import of validated 6-DOF Fossen / LQR-I / FF+LQR-I benchmark controllers (read-only)
_BENCHMARK_CONTROLLERS_AVAILABLE = False
try:
    _colcon_ws_env = os.environ.get('COLCON_WS', '')
    _ws_candidates = [
        os.path.join(_colcon_ws_env, 'control_benchmarks') if _colcon_ws_env else '',
        os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'control_benchmarks')),
        os.path.expanduser('~/Documents/mantrarov_ws/control_benchmarks'),
    ]
    for _cand in _ws_candidates:
        if os.path.isdir(_cand) and _cand not in sys.path:
            sys.path.append(_cand)
            break
    from fossen_benchmark_plant import FossenBenchmarkPlant
    from controllers_6dof_suite import LQRIController, ProposedFFLQRIController
    _BENCHMARK_CONTROLLERS_AVAILABLE = True
except Exception:
    FossenBenchmarkPlant = None
    LQRIController = None
    ProposedFFLQRIController = None


def yaw_to_compass_heading(yaw_rad: float) -> float:
    """
    Convert ROS ENU yaw (0 = +X / East, CCW positive in radians)
    to MOOS compass heading (0 = +Y / North, CW positive in degrees [0, 360)).
    
    ENU frame:
      yaw = 0 rad    -> East  -> MOOS heading = 90 deg
      yaw = +pi/2 rad -> North -> MOOS heading = 0 deg
      yaw = pi rad    -> West  -> MOOS heading = 270 deg
      yaw = -pi/2 rad -> South -> MOOS heading = 180 deg
    """
    yaw_deg = math.degrees(yaw_rad)
    heading = (90.0 - yaw_deg) % 360.0
    return heading


def wrap_deg(err: float) -> float:
    """Wrap angle error to [-180, 180] degrees."""
    return (err + 180.0) % 360.0 - 180.0


def quaternion_to_euler(w: float, x: float, y: float, z: float):
    """Calculate roll, pitch, yaw (in radians) from quaternion."""
    # Roll (x-axis rotation)
    sinr_cosp = 2.0 * (w * x + y * z)
    cosr_cosp = 1.0 - 2.0 * (x * x + y * y)
    roll = math.atan2(sinr_cosp, cosr_cosp)

    # Pitch (y-axis rotation)
    sinp = 2.0 * (w * y - z * x)
    if abs(sinp) >= 1:
        pitch = math.copysign(math.pi / 2.0, sinp)
    else:
        pitch = math.asin(sinp)

    # Yaw (z-axis rotation)
    siny_cosp = 2.0 * (w * z + x * y)
    cosy_cosp = 1.0 - 2.0 * (y * y + z * z)
    yaw = math.atan2(siny_cosp, cosy_cosp)

    return roll, pitch, yaw


class Ros2MoosBridge(Node):
    def __init__(self):
        super().__init__('ros2_moos_bridge')

        # Declare parameters
        self.declare_parameter('moos_host', 'localhost')
        self.declare_parameter('moos_port', 9000)
        self.declare_parameter('moos_community', 'bluerov')
        self.declare_parameter('vessel_name', 'bluerov')
        self.declare_parameter('vessel_type', 'UUV')
        self.declare_parameter('odom_topic', '/mavros/local_position/pose')
        self.declare_parameter('cmd_vel_topic', '/cmd_vel')
        self.declare_parameter('control_rate_hz', 20.0)
        self.declare_parameter('nav_publish_rate_hz', 10.0)
        self.declare_parameter('imu_topic', '/mavros/imu/data')
        self.declare_parameter('depth_topic', '/mavros/altitude')
        self.declare_parameter('origin_lat', -8.190439)
        self.declare_parameter('origin_lon', 110.798392)

        # Controller gains & limits
        # Tuned for stable waypoint tracking without oscillation:
        # - Ki=0 eliminates integral windup / limit-cycle
        # - D-term uses heading-error derivative (not raw IMU rate) for clarity
        # - max_yaw_accel high to prevent lag-induced oscillation
        self.declare_parameter('kp_yaw', 0.95)
        self.declare_parameter('ki_yaw', 0.05)
        self.declare_parameter('kd_yaw', 0.55)
        self.declare_parameter('kp_depth', 1.2)
        self.declare_parameter('ki_depth', 0.0)
        self.declare_parameter('kd_depth', 0.45)
        self.declare_parameter('max_yaw_rate', 1.2)       # rad/s — snappy pivot
        self.declare_parameter('max_depth_rate', 0.65)    # m/s — rapid vertical response per specification
        self.declare_parameter('max_speed', 0.38)          # m/s — governed cruise speed for rock-solid stability & zero-overshoot
        self.declare_parameter('max_yaw_accel', 4.0)      # rad/s^2 — instant yaw response
        self.declare_parameter('max_speed_accel', 0.30)   # m/s^2 — smooth acceleration ramp
        self.declare_parameter('max_speed_decel', 0.50)   # m/s^2 — deceleration ramp
        self.declare_parameter('max_depth_accel', 1.2)    # m/s^2 — fast vertical acceleration
        self.declare_parameter('fast_auto_mode', False)
        self.declare_parameter('kp_speed', 0.85)
        self.declare_parameter('ki_speed', 0.45)
        self.declare_parameter('kd_speed', 0.10)
        self.declare_parameter('kp_sway', 1.35)
        self.declare_parameter('ki_sway', 0.45)
        self.declare_parameter('kd_sway', 0.35)
        self.declare_parameter('max_sway_speed', 0.65)
        self.declare_parameter('reset_survey', False)
        self.declare_parameter('avoidance_enabled', True)
        # [NEW FEATURE: 3D DIVE-UNDER] Modular additive 3D obstacle avoidance parameter (default False; enabled by sim_launch.py)
        self.declare_parameter('enable_dive_under', False)
        # Selectable control architecture: 'PID', 'LQRI', or 'FF_LQRI'
        self.declare_parameter('controller_type', 'PID')
        # Blind current standard (default False -> ocean current is NEVER fed directly to any controller)
        self.declare_parameter('enable_current_feedforward', False)

        # Retrieve parameters
        self.moos_host = self.get_parameter('moos_host').get_parameter_value().string_value
        self.moos_port = self.get_parameter('moos_port').get_parameter_value().integer_value
        self.moos_community = self.get_parameter('moos_community').get_parameter_value().string_value
        self.vessel_name = self.get_parameter('vessel_name').get_parameter_value().string_value
        self.vessel_type = self.get_parameter('vessel_type').get_parameter_value().string_value
        self.odom_topic = self.get_parameter('odom_topic').get_parameter_value().string_value
        self.cmd_vel_topic = self.get_parameter('cmd_vel_topic').get_parameter_value().string_value
        self.imu_topic = self.get_parameter('imu_topic').get_parameter_value().string_value
        self.depth_topic = self.get_parameter('depth_topic').get_parameter_value().string_value
        self.origin_lat = self.get_parameter('origin_lat').get_parameter_value().double_value
        self.origin_lon = self.get_parameter('origin_lon').get_parameter_value().double_value
        self.control_rate = self.get_parameter('control_rate_hz').get_parameter_value().double_value
        nav_publish_rate = self.get_parameter('nav_publish_rate_hz').get_parameter_value().double_value
        self.nav_publish_period = 1.0 / max(1.0, nav_publish_rate)

        self.kp_yaw = self.get_parameter('kp_yaw').get_parameter_value().double_value
        self.ki_yaw = self.get_parameter('ki_yaw').get_parameter_value().double_value
        self.kd_yaw = self.get_parameter('kd_yaw').get_parameter_value().double_value
        self.kp_depth = self.get_parameter('kp_depth').get_parameter_value().double_value
        self.ki_depth = self.get_parameter('ki_depth').get_parameter_value().double_value
        self.kd_depth = self.get_parameter('kd_depth').get_parameter_value().double_value
        self.max_yaw_rate = self.get_parameter('max_yaw_rate').get_parameter_value().double_value
        self.max_depth_rate = self.get_parameter('max_depth_rate').get_parameter_value().double_value
        self.max_speed = self.get_parameter('max_speed').get_parameter_value().double_value
        self.max_yaw_accel = self.get_parameter('max_yaw_accel').get_parameter_value().double_value
        self.max_speed_accel = self.get_parameter('max_speed_accel').get_parameter_value().double_value
        self.max_speed_decel = self.get_parameter('max_speed_decel').get_parameter_value().double_value
        self.max_depth_accel = self.get_parameter('max_depth_accel').get_parameter_value().double_value
        self.fast_auto_mode = self.get_parameter('fast_auto_mode').get_parameter_value().bool_value
        self.avoidance_enabled = self.get_parameter('avoidance_enabled').get_parameter_value().bool_value
        # Disturbance Rejection & Sadeng Environment Monitoring
        self.current_fx = 0.0
        self.current_fy = 0.0
        self.current_fz = 0.0
        self.sadeng_current_active = False
        # [NEW FEATURE: 3D DIVE-UNDER & GAZEBO 3D SPATIAL PERCEPTION]
        self.obstacle_mgr = get_obstacle_manager()
        self.dive_under_decision = None
        self.dive_under_status_text = "CLEAR — Survey Depth 2.0m | Target: 2.00m"
        self.enable_dive_under = self.get_parameter('enable_dive_under').get_parameter_value().bool_value
        self.controller_type = self.get_parameter('controller_type').get_parameter_value().string_value.upper().strip() or 'PID'
        self.enable_current_feedforward = self.get_parameter('enable_current_feedforward').get_parameter_value().bool_value
        self._user_speed_override = False
        self._last_sadeng_poll_time = 0.0
        self._last_pub_target_depth = None
        self._last_pub_target_depth_time = 0.0
        self._prev_kinematic_target = 0.0
        self._fossen_plant = None
        self._lqri_ctrl = None
        self._ff_lqri_ctrl = None
        self.estop_active = False
        self._last_aw_active = False
        self._last_tau_sat_ratio = 0.0
        self._init_benchmark_controllers()
        self.dive_under_status = "IDLE"  # IDLE, OVER_PASS, UNDER_PASS_DIVING, UNDER_PASS, LATERAL_BYPASS, RECOVERING
        self.dive_under_clearance = 0.0
        self.dive_under_target_depth = 2.0
        self.dive_under_obstacle_name = ""
        self.fls_obstacle_info = None
        self.mbes_seabed_depth = 8.0
        self.survey_done = False
        self.goto_active = False
        self.active_survey_points = [(0.0, 0.0), (24.0, 0.0), (24.0, -8.0), (0.0, -8.0), (0.0, 0.0)]
        self.dummy_obstacles = {}
        self.dummy_obs_counter = 0
        self.kp_speed = self.get_parameter('kp_speed').get_parameter_value().double_value
        self.ki_speed = self.get_parameter('ki_speed').get_parameter_value().double_value
        self.kd_speed = self.get_parameter('kd_speed').get_parameter_value().double_value
        self.kp_sway = self.get_parameter('kp_sway').get_parameter_value().double_value
        self.ki_sway = self.get_parameter('ki_sway').get_parameter_value().double_value
        self.kd_sway = self.get_parameter('kd_sway').get_parameter_value().double_value
        self.max_sway_speed = self.get_parameter('max_sway_speed').get_parameter_value().double_value
        self.speed_err_integral = 0.0
        self.sway_err_integral = 0.0
        self.depth_err_integral = 0.0
        self.last_speed_err = 0.0
        self.last_sway_err = 0.0
        self.last_sway_speed = 0.0
        self.filtered_d_sway = 0.0
        self.cur_sway_speed = 0.0
        self.cross_track_error = 0.0

        # State variables
        self.cur_x = 0.0
        self.cur_y = 0.0
        self.cur_heading = 0.0
        self.last_cur_heading = None
        self.cur_depth = 0.0
        self.cur_speed = 0.0
        self.cur_yaw = 0.0
        self.cur_pitch = 0.0
        self.cur_roll = 0.0
        self.imu_received = False
        self.depth_received = False
        self.filtered_depth_rate = 0.0
        self.filtered_yaw_rate = 0.0

        self.last_heading_err = 0.0
        self.heading_err_integral = 0.0
        self.filtered_heading_rate = 0.0
        self.last_depth_err = 0.0
        self.last_control_time = None
        self.last_yaw_rate = 0.0
        self.last_speed = 0.0
        self.last_depth_rate = 0.0
        self.last_pose_time = None
        self.last_pose_x = None
        self.last_pose_y = None
        self.last_moos_publish_time = None
        self.path_points = []
        # Keep a session-long track instead of a short moving tail. Points are
        # sampled by distance below, so this remains bounded without dropping
        # the route every few seconds at high pose-update rates.
        self.path_max_points = 10000
        self.path_sample_distance = 0.05

        # Desired variables from MOOS Helm
        self.des_heading = 0.0
        self.des_speed = 0.0
        self.des_depth = 0.0
        self.helm_active = False
        self.autonomous_mode = False
        self.mode_initialized = False
        self.helm_state = 'PARK'
        self.helm_allstop = ''
        self._deploy_recovery_count = 0

        self.get_logger().info('Starting ROS2-MOOS Bridge...')
        self.get_logger().info(f'Connecting to MOOSDB at {self.moos_host}:{self.moos_port} ({self.moos_community})')

        self.pose_received = False

        # ROS 2 Subscriptions & Publishers
        qos_best_effort = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=10
        )
        if self.odom_topic == '/mavros/local_position/pose':
            self.create_subscription(PoseStamped, self.odom_topic, self.pose_cb, qos_best_effort)
        else:
            self.create_subscription(Odometry, self.odom_topic, self.odom_cb, 10)
            self.create_subscription(
                PoseStamped, '/mavros/local_position/pose', self.pose_cb, qos_best_effort)

        # Fallback subscription to Gazebo ground truth odometry until MAVROS EKF initializes
        self.create_subscription(
            Odometry, '/model/bluerov2_heavy/odometry', self.gz_odom_cb, qos_best_effort)

        self.cmd_pub = self.create_publisher(Twist, self.cmd_vel_topic, 10)
        self.vision_pose_pub = self.create_publisher(PoseStamped, '/mavros/vision_pose/pose', 10)
        self.telemetry_pub = self.create_publisher(String, '/rov_control/telemetry', 10)
        self.set_auto_client = self.create_client(SetBool, '/control/set_autonomous')
        self.conn_client = self.create_client(SetBool, '/conn')
        self.arm_client = self.create_client(CommandBool, '/mavros/cmd/arming')
        self.set_mode_client = self.create_client(SetMode, '/mavros/set_mode')
        self.mode_req_pub = self.create_publisher(String, '/control/mode_request', 10)
        self.hold_3d_pub = self.create_publisher(Bool, '/control/hold_3d', 10)
        self._last_received_mode = 'MANUAL'
        self._is_applying_mode = False
        self.hold_3d_mode = False
        self.ardusub_mode = 'MANUAL'
        self.is_armed = False
        self.create_subscription(State, '/mavros/state', self.state_cb, 10)
        self.create_subscription(
            String, '/control/mode', self.mode_cb, 10)
        self.create_subscription(
            Bool, '/control/avoidance_enabled', self.avoidance_cb, 10)
        self.create_subscription(Imu, self.imu_topic, self.imu_cb, qos_best_effort)
        self.create_subscription(Altitude, self.depth_topic, self.depth_cb, qos_best_effort)
        self.create_subscription(Float64, '/control/target_heading', self.target_heading_cb, 10)
        self.create_subscription(Float64, '/control/target_depth', self.target_depth_cb, 10)
        self.create_subscription(Float64, '/control/cmd_target_depth', self.cmd_target_depth_cb, 10)
        self.target_depth_pub = self.create_publisher(Float64, '/control/target_depth', 10)
        self.create_subscription(Float64, '/control/target_speed', self.target_speed_cb, 10)
        self.create_subscription(String, '/control/controller_type', self.controller_type_cb, 10)
        self.create_subscription(Bool, '/control/estop', self.estop_cb, 10)

        # Dynamic Blue Whale Tracking (directly on Leg 1 at depth 3.0m)
        self.whale_x = 16.0
        self.whale_y = 0.0
        self.whale_z = -3.0
        self.whale_yaw = -0.146
        self.whale_pose_received = False
        self.create_subscription(PoseStamped, '/whale/pose', self.whale_pose_cb, 10)

        # [NEW FEATURE: 3D DIVE-UNDER] Subscriptions for 3D dive-under toggle and acoustic sensors
        self.create_subscription(Bool, '/control/enable_dive_under', self.dive_under_toggle_cb, 10)
        self.create_subscription(String, '/mantra/fls_3d/obstacle', self.fls_obstacle_cb, 10)
        self.create_subscription(Float64, '/mantra/mbes/seabed_depth', self.mbes_seabed_cb, 10)
        self.create_subscription(Vector3, '/environment/ocean_current', self.ocean_current_cb, 10)

        self.add_on_set_parameters_callback(self.parameters_callback)

        # Control Loop Timer
        timer_period = 1.0 / max(1.0, self.control_rate)
        self.create_timer(timer_period, self.control_loop)

        # Heartbeat timer to keep MOOSDB and pMarineViewer updated (5 Hz)
        self.last_obstacle_publish_time = 0.0
        self.create_timer(0.2, self.nav_heartbeat_timer)

        self.get_logger().info(f'Bridge active! Subscribed to {self.odom_topic}, publishing to {self.cmd_vel_topic}')

        # Initialize pymoos comms at the end of __init__ after all attributes exist
        self.moos = pymoos.comms()
        self.moos.set_on_connect_callback(self.on_moos_connect)
        self.moos_connected = False

        try:
            self.moos.run(self.moos_host, self.moos_port, f'{self.vessel_name}_ros_bridge')
        except Exception as e:
            self.get_logger().error(f'Failed to initiate MOOS comms: {e}')


    def _init_benchmark_controllers(self):
        """Initialize read-only 6-DOF Fossen plant + LQR-I & FF+LQR-I controllers for live Gazebo testing."""
        if not _BENCHMARK_CONTROLLERS_AVAILABLE:
            return
        try:
            dt_ctrl = 1.0 / max(1.0, float(self.control_rate))
            self._fossen_plant = FossenBenchmarkPlant()
            self._lqri_ctrl = LQRIController(self._fossen_plant, dt=dt_ctrl)
            self._ff_lqri_ctrl = ProposedFFLQRIController(
                self._fossen_plant, dt=dt_ctrl, enable_current_feedforward=False
            )
        except Exception as exc:
            self.get_logger().warn(f'Benchmark 6-DOF controllers unavailable: {exc}')

    def set_controller_type(self, ctrl_name: str) -> bool:
        if not isinstance(ctrl_name, str):
            self.get_logger().warn('⚠️ [CONTROLLER] Ignoring non-string controller_type')
            return False
        norm = ctrl_name.upper().strip().replace('-', '_').replace('+', '_').replace(' ', '_')
        if norm in ('FF_LQRI', 'PROPOSED_FF_LQRI', 'FFLQRI'):
            norm = 'FF_LQRI'
        elif norm in ('LQRI', 'LQR_I', 'LQR'):
            norm = 'LQRI'
        elif norm in ('PID', 'CASCADED_PID'):
            norm = 'PID'
        else:
            self.get_logger().warn(f'⚠️ [CONTROLLER] Rejecting unsupported controller_type: {ctrl_name!r}')
            return False
        if norm != getattr(self, 'controller_type', 'PID'):
            self.controller_type = norm
            if self._lqri_ctrl is not None:
                self._lqri_ctrl.reset()
            if self._ff_lqri_ctrl is not None:
                self._ff_lqri_ctrl.reset()
            self.speed_err_integral = 0.0
            self.sway_err_integral = 0.0
            self.heading_err_integral = 0.0
            self.depth_err_integral = 0.0
            self.last_cur_heading = None
            self.filtered_heading_rate = 0.0
            self.get_logger().info(f'🎛️ [CONTROLLER] Active control law switched to: {self.controller_type}')
        return True

    def controller_type_cb(self, msg: String):
        self.set_controller_type(msg.data)

    def estop_cb(self, msg: Bool):
        active = bool(msg.data)
        self.estop_active = active
        self.autonomous_mode = False
        self.hold_3d_mode = False
        self.goto_active = False
        self._last_received_mode = 'MANUAL'
        self._last_aw_active = False
        self._last_tau_sat_ratio = 0.0
        self.cmd_pub.publish(Twist())
        if active and self.moos_connected:
            try:
                t_now = pymoos.time()
                self.moos.notify('MOOS_MANUAL_OVERRIDE', 'true', t_now)
                self.moos.notify('DEPLOY', 'false', t_now)
            except Exception:
                pass

    def avoidance_cb(self, msg: Bool):
        self.avoidance_enabled = msg.data
        if self.moos_connected:
            t_now = pymoos.time()
            self.moos.notify('AVOID', 'true' if self.avoidance_enabled else 'false', t_now)
        self.get_logger().info(f"🕹️ [ROS2-MOOS] Obstacle Avoidance: {'ENABLED (AVOID=true)' if self.avoidance_enabled else 'DISABLED (AVOID=false)'}")

    # [NEW FEATURE: 3D DIVE-UNDER] Callbacks for 3D Dive-Under & Sonar Feeds
    def dive_under_toggle_cb(self, msg: Bool):
        self.enable_dive_under = bool(msg.data)
        if self.moos_connected:
            t_now = pymoos.time()
            self.moos.notify('DIVE_UNDER_STATUS', 'ENABLED' if self.enable_dive_under else 'DISABLED', t_now)
            if self.enable_dive_under:
                self.moos.notify('AVOID', 'false', t_now)
                self.moos.notify('OBSTACLE_ALERT', 'name=avdobs24_Paus_Biru#action=delete', t_now)
                self.moos.notify('OBSTACLE_ALERT', 'name=avdobs24_Kapal_Selam#action=delete', t_now)
            else:
                if self.dive_under_status != "IDLE":
                    # Restore to normal cruising depth and legacy avoidance
                    self.dive_under_status = "IDLE"
                    self.des_depth = 3.0
                    self.moos.notify('CONST_DEPTH_UPDATES', 'depth=3.0', t_now)
                    if hasattr(self, 'target_depth_pub'):
                        dp_msg = Float64()
                        dp_msg.data = 3.0
                        self.target_depth_pub.publish(dp_msg)
                self.moos.notify('AVOID', 'true' if self.avoidance_enabled else 'false', t_now)
                self.prime_obstacle_alerts()
        self.get_logger().info(f"🕹️ [ROS2-MOOS] 3D Dive-Under Mode: {'ENABLED' if self.enable_dive_under else 'DISABLED'}")

    def fls_obstacle_cb(self, msg: String):
        try:
            if not isinstance(msg.data, str) or len(msg.data) > 16384:
                return
            parsed = json.loads(msg.data)
            if isinstance(parsed, dict):
                self.fls_obstacle_info = parsed
        except Exception:
            pass

    def mbes_seabed_cb(self, msg: Float64):
        val = float(msg.data)
        if math.isfinite(val) and 0.5 <= val <= 100.0:
            self.mbes_seabed_depth = val

    def ocean_current_cb(self, msg: Vector3):
        fx = float(msg.x)
        fy = float(msg.y)
        fz = float(msg.z)
        if not all(math.isfinite(v) for v in (fx, fy, fz)):
            return
        self.current_fx = max(-100.0, min(100.0, fx))
        self.current_fy = max(-100.0, min(100.0, fy))
        self.current_fz = max(-100.0, min(100.0, fz))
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
                if not isinstance(data, dict):
                    continue
                ts = float(data.get('timestamp', 0.0))
                fx = float(data.get('fx', 0.0))
                fy = float(data.get('fy', 0.0))
                fz = float(data.get('fz', 0.0))
                if not all(math.isfinite(v) for v in (ts, fx, fy, fz)):
                    continue
                if data.get('active', False) and (time.time() - ts < 600.0):
                    self.current_fx = max(-100.0, min(100.0, fx))
                    self.current_fy = max(-100.0, min(100.0, fy))
                    self.current_fz = max(-100.0, min(100.0, fz))
                    return True
            except Exception:
                pass
        return False

    def target_heading_cb(self, msg: Float64):
        hdg = float(msg.data)
        if not math.isfinite(hdg):
            return
        self.des_heading = (hdg + 360.0) % 360.0
        self.step_heading_active = time.monotonic() + 16.0
        self.helm_active = True
        self.get_logger().info(f"🎯 [STEP TEST] Setpoint heading diubah ke: {self.des_heading:.1f}° (prioritas step test 16s)")

    def target_depth_cb(self, msg: Float64):
        raw_val = float(msg.data)
        if not math.isfinite(raw_val):
            return
        val = max(0.0, min(8.50, raw_val))
        # Ignore self-published echo on /control/target_depth
        if (
            self._last_pub_target_depth is not None
            and (time.monotonic() - getattr(self, '_last_pub_target_depth_time', 0.0)) < 0.35
            and abs(val - self._last_pub_target_depth) < 1e-3
        ):
            return
        if getattr(self, 'enable_dive_under', False) and abs(val - getattr(self, 'dive_under_target_depth', 3.0)) < 0.1:
            self.des_depth = val
            return
        self._apply_external_target_depth(val)

    def cmd_target_depth_cb(self, msg: Float64):
        raw_val = float(msg.data)
        if not math.isfinite(raw_val):
            return
        self._apply_external_target_depth(max(0.50, min(8.50, raw_val)))

    def _apply_external_target_depth(self, val: float):
        self.des_depth = val
        self.step_depth_active = time.monotonic() + 16.0
        self.helm_active = True
        if hasattr(self, 'target_depth_pub'):
            dp_msg = Float64()
            dp_msg.data = float(max(0.50, min(8.50, self.des_depth)))
            self._last_pub_target_depth = dp_msg.data
            self._last_pub_target_depth_time = time.monotonic()
            self.target_depth_pub.publish(dp_msg)
        self.get_logger().info(f"🎯 [STEP TEST] Setpoint kedalaman diubah ke: {self.des_depth:.2f} m (prioritas step test 16s)")

    def target_speed_cb(self, msg: Float64):
        spd = float(msg.data)
        if not math.isfinite(spd):
            return
        self.set_cruise_speed(spd)

    def set_cruise_speed(self, speed: float):
        if not math.isfinite(float(speed)):
            return
        req_speed = max(0.15, min(1.5, float(speed)))
        self.max_speed = req_speed
        self._user_speed_override = True
        if self.moos_connected:
            t_now = pymoos.time()
            self.moos.notify('WAYPOINT_SURVEY_UPDATES', f'speed={self.max_speed:.2f}', t_now)
        self.get_logger().info(f"⚡ [CRUISE SPEED] Kecepatan survei diubah ke: {self.max_speed:.2f} m/s (Direct UI command)")

    def state_cb(self, msg: State):
        self.ardusub_mode = msg.mode
        self.is_armed = msg.armed

    def reset_survey(self):
        self.survey_done = False
        self._survey_hold_triggered = False
        self.goto_active = False
        self.speed_err_integral = 0.0
        self.sway_err_integral = 0.0
        self.heading_err_integral = 0.0
        self.depth_err_integral = 0.0
        self.last_yaw_rate = 0.0
        if getattr(self, '_lqri_ctrl', None) is not None:
            self._lqri_ctrl.reset()
        if getattr(self, '_ff_lqri_ctrl', None) is not None:
            self._ff_lqri_ctrl.reset()
        self.active_survey_points = [(0.0, 0.0), (24.0, 0.0), (24.0, -8.0), (0.0, -8.0), (0.0, 0.0)]
        self.path_points.clear()
        if self.moos_connected:
            t_now = pymoos.time()
            deploy_flag = 'true' if getattr(self, 'autonomous_mode', False) else 'false'
            self.moos.notify('DEPLOY', deploy_flag, t_now)
            self.moos.notify('MOOS_MANUAL_OVERRIDE', 'false' if deploy_flag == 'true' else 'true', t_now)
            self.moos.notify('RETURN', 'false', t_now)
            self.moos.notify('LOITER', 'false', t_now)
            self.moos.notify('SURVEY_DONE', 'false', t_now)
            self.moos.notify('GOTO_ACTIVE', 'false', t_now)
            self.moos.notify('AVOID', 'true' if self.avoidance_enabled else 'false', t_now)
            points_str = "points=24,0:24,-8:0,-8:0,0 # repeat=0"
            self.moos.notify('WAYPOINT_SURVEY_UPDATES', points_str, t_now)

            # Hapus jejak merah lama di pMarineViewer dan refresh garis hijau rute 4 waypoint
            self.moos.notify('VIEW_SEGLIST', 'label=rov_track,active=false', t_now)
            self.moos.notify('VIEW_SEGLIST', 'pts={0,0:24,0:24,-8:0,-8:0,0},label=survey_target,edge_color=lawn_green,vertex_color=red,edge_size=2,vertex_size=5', t_now)

            self.get_logger().info('Survey & red track trail reset cleanly to 4-waypoint rectangle.')

    def _compute_remaining_survey_points(self, vx: float, vy: float):
        """Menentukan titik-titik survei yang tersisa di depan ROV berdasarkan posisi saat ini."""
        base_pts = [(0.0, 0.0), (24.0, 0.0), (24.0, -8.0), (0.0, -8.0), (0.0, 0.0)]
        pts = getattr(self, 'active_survey_points', None)
        if not pts or len(pts) < 2:
            pts = list(base_pts)
            self.active_survey_points = pts

        # Jika survei sudah selesai atau ROV sudah berada diam di origin (0,0),
        # maka seluruh rute kotak lama sudah tuntas, sisa rute kotak adalah kosong.
        if getattr(self, 'survey_done', False) or (math.hypot(vx, vy) < 2.5 and getattr(self, '_current_arbiter_mode', '') not in ('AUTO_PRESISI', 'AUTO_FAST')):
            return []

        best_seg = 0
        min_d = float('inf')
        best_u = 0.0

        for i in range(len(pts) - 1):
            p1 = pts[i]
            p2 = pts[i + 1]
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            seg_len_sq = dx * dx + dy * dy
            if seg_len_sq < 1e-4:
                continue
            u = ((vx - p1[0]) * dx + (vy - p1[1]) * dy) / seg_len_sq
            u_clamped = max(0.0, min(1.0, u))
            proj_x = p1[0] + u_clamped * dx
            proj_y = p1[1] + u_clamped * dy
            d = math.hypot(vx - proj_x, vy - proj_y)
            if d < min_d:
                min_d = d
                best_seg = i
                best_u = u

        # Cek apakah ROV sudah dekat (< 2.0m) atau sudah melewati target segmen ini
        dist_to_next = math.hypot(vx - pts[best_seg + 1][0], vy - pts[best_seg + 1][1])
        if best_u > 0.85 or dist_to_next < 2.0:
            remaining = pts[best_seg + 2:]
        else:
            remaining = pts[best_seg + 1:]

        # Filter keluar titik origin (0,0) dari sisa rute tengah agar ROV tidak berhenti sebelum waypoint tambahan
        return [p for p in remaining if math.hypot(p[0], p[1]) > 0.5]

    def parameters_callback(self, params):
        from rcl_interfaces.msg import SetParametersResult
        numeric_bounds = {
            'kp_yaw': (0.0, 10.0),
            'ki_yaw': (0.0, 5.0),
            'kd_yaw': (0.0, 10.0),
            'max_yaw_rate': (0.05, 3.0),
            'max_speed': (0.15, 1.5),
            'kp_depth': (0.0, 10.0),
            'kd_depth': (0.0, 10.0),
            'ki_depth': (0.0, 5.0),
            'kp_speed': (0.0, 10.0),
            'ki_speed': (0.0, 5.0),
            'kd_speed': (0.0, 10.0),
            'kp_sway': (0.0, 10.0),
            'ki_sway': (0.0, 5.0),
            'kd_sway': (0.0, 10.0),
            'max_sway_speed': (0.05, 1.5),
        }
        for param in params:
            if param.name in numeric_bounds:
                try:
                    val = float(param.value)
                except (TypeError, ValueError):
                    return SetParametersResult(successful=False, reason=f'Non-numeric {param.name}')
                lo, hi = numeric_bounds[param.name]
                if not math.isfinite(val) or not (lo <= val <= hi):
                    return SetParametersResult(successful=False, reason=f'{param.name} must be finite in [{lo}, {hi}]')
                if param.name == 'max_speed':
                    self.set_cruise_speed(val)
                else:
                    setattr(self, param.name, val)
            elif param.name == 'fast_auto_mode':
                if hasattr(self, 'fast_auto_mode') and self.fast_auto_mode != bool(param.value):
                    if self.moos_connected:
                        t_now = pymoos.time()
                        self.path_points.clear()
                        self.moos.notify('VIEW_SEGLIST', 'label=rov_track,active=false', t_now)
                self.fast_auto_mode = bool(param.value)
            elif param.name == 'avoidance_enabled':
                self.avoidance_enabled = bool(param.value)
                if self.moos_connected:
                    t_now = pymoos.time()
                    self.moos.notify('AVOID', 'true' if self.avoidance_enabled else 'false', t_now)
                self.get_logger().info(f'🕹️ [PARAM] Obstacle Avoidance set to: {self.avoidance_enabled}')
            elif param.name == 'enable_dive_under':
                self.enable_dive_under = bool(param.value)
                if self.moos_connected:
                    t_now = pymoos.time()
                    self.moos.notify('DIVE_UNDER_STATUS', 'ENABLED' if self.enable_dive_under else 'DISABLED', t_now)
                    if self.enable_dive_under:
                        self.moos.notify('AVOID', 'false', t_now)
                        self.moos.notify('OBSTACLE_ALERT', 'name=avdobs24_Paus_Biru#action=delete', t_now)
                        self.moos.notify('OBSTACLE_ALERT', 'name=avdobs24_Kapal_Selam#action=delete', t_now)
                    else:
                        if self.dive_under_status != "IDLE":
                            self.dive_under_status = "IDLE"
                            self.des_depth = 3.0
                            self.moos.notify('CONST_DEPTH_UPDATES', 'depth=3.0', t_now)
                            if hasattr(self, 'target_depth_pub'):
                                dp_msg = Float64()
                                dp_msg.data = 3.0
                                self.target_depth_pub.publish(dp_msg)
                        self.moos.notify('AVOID', 'true' if self.avoidance_enabled else 'false', t_now)
                        self.prime_obstacle_alerts()
                self.get_logger().info(f'🕹️ [PARAM] 3D Dive-Under Avoidance set to: {self.enable_dive_under}')
            elif param.name == 'controller_type':
                if not self.set_controller_type(str(param.value)):
                    return SetParametersResult(successful=False, reason=f'Unsupported controller_type: {param.value}')
            elif param.name == 'enable_current_feedforward':
                self.enable_current_feedforward = bool(param.value)
            elif param.name == 'reset_survey':
                if param.value:
                    self.reset_survey()
        self.get_logger().info(f'Parameters updated: Kp={self.kp_yaw:.2f}, Ki={self.ki_yaw:.2f}, Kd={self.kd_yaw:.2f}, max_speed={self.max_speed:.2f}')
        return SetParametersResult(successful=True)

    def request_arbiter_autonomous(self, enable: bool):
        """Notify control_arbiter service to grant or release autonomous RC control, and ensure armed state."""
        try:
            if hasattr(self, 'set_auto_client') and self.set_auto_client.service_is_ready():
                req = SetBool.Request()
                req.data = enable
                self.set_auto_client.call_async(req)

            if hasattr(self, 'conn_client') and self.conn_client.service_is_ready():
                req_conn = SetBool.Request()
                req_conn.data = enable
                self.conn_client.call_async(req_conn)

            if enable:
                # Auto-arm FCU if disarmed so autonomous navigation starts immediately
                if not getattr(self, 'is_armed', False) and hasattr(self, 'arm_client') and self.arm_client.service_is_ready():
                    arm_req = CommandBool.Request()
                    arm_req.value = True
                    self.arm_client.call_async(arm_req)
                    self.get_logger().info('🚀 [AUTO-ARM] Motors armed for autonomous operation.')

                # Ensure ArduSub is in STABILIZE mode: 400 Hz internal Roll/Pitch/Yaw-rate gyro stabilization
                # while keeping Throttle/Heave (Ch3) 100% direct without ALT_HOLD barometer conflict!
                if getattr(self, 'ardusub_mode', 'MANUAL') != 'STABILIZE' and hasattr(self, 'set_mode_client') and self.set_mode_client.service_is_ready():
                    mode_req = SetMode.Request()
                    mode_req.custom_mode = 'STABILIZE'
                    self.set_mode_client.call_async(mode_req)
                    self.get_logger().info('⚓ [AUTO-MODE] Setting ArduSub mode to STABILIZE (400Hz Roll/Pitch/Yaw-Rate + Direct Heave).')
        except Exception as e:
            self.get_logger().warn(f'Failed to configure autonomous services: {e}')

    def mode_cb(self, message: String):
        """Authoritative status feedback from control_arbiter."""
        mode_str = message.data.upper().strip()
        if getattr(self, '_current_arbiter_mode', '') == mode_str:
            return
        self._current_arbiter_mode = mode_str
        self._last_received_mode = mode_str
        self.apply_mode(mode_str, source='arbiter')

    def apply_mode(self, mode_str: str, source: str = 'arbiter'):
        """Synchronize MOOSDB state with the authoritative ROS mode without circular loops."""
        try:
            mode_str = mode_str.upper().strip()
            is_manual = ('MANUAL' in mode_str)
            is_hold = ('HOLD' in mode_str or '3D' in mode_str)
            is_fast = ('FAST' in mode_str)
            is_prec = any(k in mode_str for k in ('AUTO', 'PRECIS'))

            if is_hold:
                self.hold_3d_mode = True
                self.autonomous_mode = False
                self._last_received_mode = 'HOLD'
                self.des_depth = max(2.0, self.cur_depth) if self.cur_depth > 0.3 else 3.0
                self.des_heading = self.cur_heading
                self.des_speed = 0.0

                if self.moos_connected:
                    t_now = pymoos.time()
                    self.moos.notify('DEPLOY', 'false', t_now)
                    self.moos.notify('MOOS_MANUAL_OVERRIDE', 'true', t_now)
                    self.moos.notify('HOLD', 'true', t_now)
                    self.moos.notify('HOLD_3D', 'true', t_now)

                self.get_logger().info(f'⚓ [MODE] HOLD AKTIF (Target Depth={self.des_depth:.2f}m, Heading={self.des_heading:.1f}°).')
                self.publish_telemetry(0.0, 0.0, 0.0, 0.0)
                return

            self.hold_3d_mode = False

            if is_manual:
                self.autonomous_mode = False
                self.fast_auto_mode = False
                self._last_received_mode = 'MANUAL'

                if self.moos_connected:
                    t_now = pymoos.time()
                    self.moos.notify('DEPLOY', 'false', t_now)
                    self.moos.notify('MOOS_MANUAL_OVERRIDE', 'true', t_now)
                    self.moos.notify('HOLD', 'false', t_now)
                    self.moos.notify('HOLD_3D', 'false', t_now)

                self.get_logger().info('🕹️ [MODE] Mode switched to MANUAL (Pilot in control).')
                self.publish_telemetry()
                return

            # Autonomous mode (Precision or Fast)
            self.autonomous_mode = True
            self.survey_done = False
            self._survey_hold_triggered = False
            if not getattr(self, 'goto_active', False) and not getattr(self, 'enable_dive_under', False):
                self.des_depth = 3.0
                if hasattr(self, 'step_depth_active'):
                    delattr(self, 'step_depth_active')
                if hasattr(self, 'target_depth_pub'):
                    dp_msg = Float64()
                    dp_msg.data = 3.0
                    self._last_pub_target_depth = 3.0
                    self._last_pub_target_depth_time = time.monotonic()
                    self.target_depth_pub.publish(dp_msg)
            elif self.des_depth < 0.5:
                self.des_depth = 3.0
            self.sadeng_current_active = self.is_sadeng_active()
            self.speed_err_integral = 0.0
            self.sway_err_integral = 0.0
            self.heading_err_integral = 0.0
            self.last_yaw_rate = 0.0
            if getattr(self, '_lqri_ctrl', None) is not None:
                self._lqri_ctrl.reset()
            if getattr(self, '_ff_lqri_ctrl', None) is not None:
                self._ff_lqri_ctrl.reset()
            if math.hypot(self.cur_x, self.cur_y) < 3.5 and not getattr(self, 'goto_active', False):
                self.path_points = [(self.cur_x, self.cur_y)]
                if self.moos_connected:
                    self.moos.notify('VIEW_SEGLIST', 'label=rov_track,active=false', pymoos.time())
            self.fast_auto_mode = is_fast
            if not getattr(self, '_user_speed_override', False):
                self.max_speed = 0.65 if is_fast else 0.42
            target_str = 'AUTO_FAST' if is_fast else 'AUTO_PRESISI'
            self._last_received_mode = target_str

            if self.moos_connected:
                t_now = pymoos.time()
                self.moos.notify('DEPLOY', 'true', t_now)
                self.moos.notify('MOOS_MANUAL_OVERRIDE', 'false', t_now)
                self.moos.notify('HOLD', 'false', t_now)
                self.moos.notify('HOLD_3D', 'false', t_now)
                self.moos.notify('RETURN', 'false', t_now)
                self.moos.notify('LOITER', 'false', t_now)
                self.moos.notify('SURVEY_DONE', 'false', t_now)
                if not getattr(self, 'goto_active', False):
                    self.moos.notify('GOTO_ACTIVE', 'false', t_now)
                    self.moos.notify('WAYPOINT_SURVEY_UPDATES', 'points=24,0:24,-8:0,-8:0,0 # repeat=0', t_now)
                    self.moos.notify('CONST_DEPTH_UPDATES', 'depth=3.0', t_now)
                else:
                    self.moos.notify('GOTO_ACTIVE', 'true', t_now)
                self.moos.notify('FAST', 'true' if is_fast else 'false', t_now)
                self.moos.notify(
                    'AVOID',
                    'true' if (self.avoidance_enabled and not getattr(self, 'enable_dive_under', False)) else 'false',
                    t_now,
                )
                self.prime_obstacle_alerts()

            self.get_logger().info(f'[MODE] Mode switched to {target_str}.')

            self.publish_telemetry()
        finally:
            pass

    def on_moos_connect(self):
        """Callback when connected to MOOSDB."""
        try:
            self.moos_connected = True
            self.get_logger().info('Successfully connected to MOOSDB!')
            
            # Register for Helm decision variables
            self.moos.register('DESIRED_HEADING', 0)
            self.moos.register('DESIRED_SPEED', 0)
            self.moos.register('DESIRED_DEPTH', 0)
            self.moos.register('HELM_VERBOSE', 0)
            self.moos.register('MOOS_MANUAL_OVERRIDE', 0)
            self.moos.register('IVPHELM_STATE', 0)
            self.moos.register('IVPHELM_ALLSTOP', 0)
            self.moos.register('DEPLOY', 0)
            self.moos.register('HOLD', 0)
            self.moos.register('HOLD_3D', 0)
            self.moos.register('FAST', 0)
            self.moos.register('AVOID', 0)
            self.moos.register('SURVEY_DONE', 0)
            self.moos.register('ROV_AVOIDING', 0)
            self.moos.register('OBSTACLE_ALERT', 0)
            self.moos.register('GOTO_ACTIVE', 0)
            self.moos.register('GOTO_UPDATES', 0)
            self.moos.register('DUMMY_OBSTACLE', 0)
            self.moos.register('CLEAR_DUMMY_OBSTACLES', 0)
            self.moos.register('INSERT_SURVEY_WAYPOINT', 0)
            t_now = pymoos.time()
            if getattr(self, 'autonomous_mode', False):
                self.moos.notify('DEPLOY', 'true', t_now)
                self.moos.notify('RETURN', 'false', t_now)
                self.moos.notify('LOITER', 'false', t_now)
                self.moos.notify('HOLD_3D', 'false', t_now)
                self.moos.notify('MOOS_MANUAL_OVERRIDE', 'false', t_now)
            elif getattr(self, 'hold_3d_mode', False):
                self.moos.notify('DEPLOY', 'false', t_now)
                self.moos.notify('MOOS_MANUAL_OVERRIDE', 'true', t_now)
                self.moos.notify('HOLD_3D', 'true', t_now)
            else:
                self.moos.notify('DEPLOY', 'false', t_now)
                self.moos.notify('MOOS_MANUAL_OVERRIDE', 'true', t_now)
                self.moos.notify('HOLD_3D', 'false', t_now)

            # Immediately publish initial vehicle state and obstacle visuals to pMarineViewer
            self.publish_navigation(force=True)
            self.publish_visual_obstacles()
            self.publish_whale_contact()
        except Exception as e:
            self.get_logger().error(f'Error in on_moos_connect: {e}')
        return True

    def whale_pose_cb(self, msg: PoseStamped):
        wx = float(msg.pose.position.x)
        wy = float(msg.pose.position.y)
        wz = float(msg.pose.position.z)
        qx = float(msg.pose.orientation.x)
        qy = float(msg.pose.orientation.y)
        qz = float(msg.pose.orientation.z)
        qw = float(msg.pose.orientation.w)
        if not all(math.isfinite(v) for v in (wx, wy, wz, qx, qy, qz, qw)):
            return
        self.whale_pose_received = True
        self.whale_x = wx
        self.whale_y = wy
        self.whale_z = wz
        siny_cosp = 2.0 * (qw * qz + qx * qy)
        cosy_cosp = 1.0 - 2.0 * (qy * qy + qz * qz)
        self.whale_yaw = math.atan2(siny_cosp, cosy_cosp)
        if hasattr(self, 'obstacle_mgr'):
            self.obstacle_mgr.update_dynamic_pose(
                'giant_blue_whale',
                x=self.whale_x,
                y=self.whale_y,
                z=self.whale_z,
                yaw=self.whale_yaw,
            )

    def publish_whale_contact(self):
        """Publish live moving Blue Whale contact, animated fin/tail contour, and dynamic obstacle to MOOSDB."""
        if not self.moos_connected:
            return
        t_now = pymoos.time()

        # Synchronize gentle oceanic drift circuit (duration: 80.0s matching whale_animator_node, stroke: 15.0s)
        total_time = 80.0
        t_sim = t_now % total_time
        tau_drift = 2.0 * math.pi * (t_sim / total_time)
        tau_stroke = 2.0 * math.pi * (t_sim / 15.0)

        # 1. In-place gentle drift (centered at x=16.0, y=0.0, z=-3.0 directly on Leg 1)
        x_w = 16.0 + 0.28 * math.sin(tau_drift)
        y_w = 0.0 + 0.18 * math.cos(2.0 * tau_drift)
        z_w = -3.0 + 0.12 * math.sin(tau_drift)
        yaw_w = math.pi + 0.13 * math.sin(tau_stroke)

        # Override with live pose if ROS 2 topic active
        if self.whale_pose_received:
            x_w = self.whale_x
            y_w = self.whale_y
            z_w = self.whale_z
            yaw_w = self.whale_yaw

        # 2. Relaxed biological cetacean undulation (liuk-liuk sirip dada, ekor, dan badan)
        # 15s gentle cycle with traveling wave delay down the spine and active flipper strokes
        phi = tau_stroke
        flipper_flutter = 0.12 * math.cos(phi)
        flipper_sweep = 0.08 * math.sin(phi)
        fluke_sway = 0.28 * math.sin(phi - 1.9)

        local_contour = [
            (2.0, 0.0 + 0.03 * math.sin(phi)),                          # Moncong (rostrum)
            (1.6, 0.25 + 0.04 * math.sin(phi - 0.2)),                  # Rahang kiri
            (0.8, 0.35 + 0.06 * math.sin(phi - 0.4)),                  # Bahu depan kiri
            (0.3 + flipper_sweep, 0.75 + flipper_flutter),              # Sirip dada kiri (pectoral flipper tip)
            (0.1, 0.36 + 0.08 * math.sin(phi - 0.5)),                  # Belakang sirip dada kiri
            (-0.3, 0.32 + 0.10 * math.sin(phi - 0.6)),                 # Torso depan kiri
            (-0.8, 0.25 + 0.16 * math.sin(phi - 1.0)),                 # Torso tengah kiri
            (-1.4, 0.14 + 0.22 * math.sin(phi - 1.4)),                 # Pangkal ekor kiri
            (-1.8, 0.10 + 0.26 * math.sin(phi - 1.7)),                 # Peduncle kiri
            (-2.2, 0.50 + fluke_sway),                                 # Ujung sirip ekor kiri (fluke tip)
            (-2.05, fluke_sway),                                       # Lekukan tengah ekor (median notch)
            (-2.2, -0.50 + fluke_sway),                                # Ujung sirip ekor kanan (fluke tip)
            (-1.8, -0.10 + 0.26 * math.sin(phi - 1.7)),                # Peduncle kanan
            (-1.4, -0.14 + 0.22 * math.sin(phi - 1.4)),                # Pangkal ekor kanan
            (-0.8, -0.25 + 0.16 * math.sin(phi - 1.0)),                # Torso tengah kanan
            (-0.3, -0.32 + 0.10 * math.sin(phi - 0.6)),                # Torso depan kanan
            (0.1, -0.36 + 0.08 * math.sin(phi - 0.5)),                 # Belakang sirip dada kanan
            (0.3 + flipper_sweep, -(0.75 + flipper_flutter)),         # Sirip dada kanan (pectoral flipper tip)
            (0.8, -0.35 + 0.06 * math.sin(phi - 0.4)),                 # Bahu depan kanan
            (1.6, -0.25 + 0.04 * math.sin(phi - 0.2)),                 # Rahang kanan
        ]

        cos_y = math.cos(yaw_w)
        sin_y = math.sin(yaw_w)
        world_pts = []
        for lx, ly in local_contour:
            wx = x_w + lx * cos_y - ly * sin_y
            wy = y_w + lx * sin_y + ly * cos_y
            world_pts.append(f"{wx:.2f},{wy:.2f}")
        pts_str = ":".join(world_pts)

        # Publish biological animated contour polygon in pMarineViewer (no trajectory trail)
        whale_spec = (
            f"pts={{{pts_str}}},label=Paus_Biru,edge_color=cyan,fill_color=dodger_blue,"
            f"fill_transparency=0.6,edge_size=2"
        )
        self.moos.notify('VIEW_POLYGON', whale_spec, t_now)

    def prime_obstacle_alerts(self):
        """Ensure IvP Helm obstacle avoidance behaviors are primed for Paus Biru and Kapal Selam."""
        if not self.moos_connected:
            return
        t_now = pymoos.time()
        if not getattr(self, 'avoidance_enabled', True) or getattr(self, 'enable_dive_under', False):
            # Suppress 2D avoidance when disabled or superseded by 3D Dive-Under.
            self.moos.notify('AVOID', 'false', t_now)
            self.moos.notify('OBSTACLE_ALERT', 'name=avdobs24_Paus_Biru#action=delete', t_now)
            self.moos.notify('OBSTACLE_ALERT', 'name=avdobs24_Kapal_Selam#action=delete', t_now)
            return

        # 1. Alert for Paus_Biru (Leg 1 obstacle centered at X=16, Y=0.0)
        whale_alert = "name=avdobs24_Paus_Biru#poly=pts={13.0,-1.6:19.0,-1.6:19.0,1.6:13.0,1.6}#id=Paus_Biru"
        self.moos.notify('OBSTACLE_ALERT', whale_alert, t_now)
        # 2. Alert for Kapal_Selam (Leg 3 obstacle)
        sub_alert = "name=avdobs24_Kapal_Selam#poly=pts={6.8,-8.6:9.2,-8.6:9.2,-7.4:6.8,-7.4}#id=Kapal_Selam"
        self.moos.notify('OBSTACLE_ALERT', sub_alert, t_now)
        # 3. Prime any active dummy obstacles
        for d_label, d_obs in list(getattr(self, 'dummy_obstacles', {}).items()):
            d_pts = d_obs.get('pts_str', '')
            if d_pts:
                alert_spec = f"name=avdobs24_{d_label}#poly=pts={{{d_pts}}}#id={d_label}"
                self.moos.notify('OBSTACLE_ALERT', alert_spec, t_now)

    def publish_visual_obstacles(self):
        """Publish visual obstacle polygons and planned trajectory to MOOSDB for pMarineViewer rendering."""
        if not self.moos_connected:
            return
        t_now = pymoos.time()
        self.last_obstacle_publish_time = time.monotonic()
        self.prime_obstacle_alerts()

        # Note: Paus_Biru polygon is published dynamically with lifelike articulation in publish_whale_contact()

        # 1. Kapal Selam Riset on Leg 3 corridor at x=8.0, y=-8.0 (Identical 2.4m x 1.2m ratio)
        sub_spec = (
            "pts={6.8,-8.6:9.2,-8.6:9.2,-7.4:6.8,-7.4},"
            "label=Kapal_Selam,edge_color=yellow,fill_color=orange,"
            "fill_transparency=0.6,edge_size=2"
        )
        self.moos.notify('VIEW_POLYGON', sub_spec, t_now)

        # 2. Always guarantee planned survey trajectory is visible in pMarineViewer
        if hasattr(self, 'active_survey_points') and self.active_survey_points:
            pts_fmt = ":".join(f"{px:.1f},{py:.1f}" for px, py in self.active_survey_points)
        else:
            pts_fmt = "0,0:24,0:24,-8:0,-8:0,0"
        pts_str = f"pts={{{pts_fmt}}},label=survey_target,edge_color=lawn_green,vertex_color=red,edge_size=2,vertex_size=5"
        self.moos.notify('VIEW_SEGLIST', pts_str, t_now)

        # 3. Re-publish active dummy obstacles visual polygons in pMarineViewer
        for d_label, d_obs in list(getattr(self, 'dummy_obstacles', {}).items()):
            d_pts = d_obs.get('pts_str', '')
            if d_pts:
                poly_spec = (
                    f"pts={{{d_pts}}},label={d_label},edge_color=orange,fill_color=coral,"
                    f"fill_transparency=0.45,edge_size=2,vertex_size=3,active=true"
                )
                self.moos.notify('VIEW_POLYGON', poly_spec, t_now)

    def nav_heartbeat_timer(self):
        """Periodic heartbeat to ensure MOOSDB / pMarineViewer receives vehicle reports and obstacle visuals."""
        if not self.moos_connected:
            return
        now = time.monotonic()
        if self.last_moos_publish_time is None or (now - self.last_moos_publish_time) >= 0.2:
            self.publish_navigation(force=True)
        # Publish dynamic moving whale contact at 5 Hz
        self.publish_whale_contact()
        if (now - self.last_obstacle_publish_time) >= 3.0:
            self.publish_visual_obstacles()

    def publish_navigation(self, force: bool = False):
        """Publish vehicle navigation state and node report to MOOSDB."""
        if not self.moos_connected:
            return

        now = time.monotonic()
        if (
            not force
            and self.last_moos_publish_time is not None
            and now - self.last_moos_publish_time < self.nav_publish_period
        ):
            return
        self.last_moos_publish_time = now
        t_now = pymoos.time()

        earth_radius = 6378137.0
        latitude = self.origin_lat + math.degrees(self.cur_y / earth_radius)
        longitude = self.origin_lon + math.degrees(
            self.cur_x / (earth_radius * math.cos(math.radians(self.origin_lat)))
        )

        if (
            not self.path_points
            or math.hypot(
                self.cur_x - self.path_points[-1][0],
                self.cur_y - self.path_points[-1][1],
            ) >= self.path_sample_distance
        ):
            self.path_points.append((self.cur_x, self.cur_y))
        if len(self.path_points) > self.path_max_points:
            self.path_points = self.path_points[-self.path_max_points:]

        seg_pts = ":".join(
            f"{px:.2f},{py:.2f}" for px, py in self.path_points
        )
        seglist_spec = (
            f"pts={{{seg_pts}}},"
            f"label=rov_track,source=ros2_moos_bridge,"
            f"edge_color=red,vertex_color=red,vertex_size=2,edge_size=2,"
            f"active=true"
        )

        # 1. Primary Navigation Variables for pHelmIvP
        self.moos.notify('NAV_X', float(self.cur_x), t_now)
        self.moos.notify('NAV_Y', float(self.cur_y), t_now)
        self.moos.notify('NAV_HEADING', float(self.cur_heading), t_now)
        self.moos.notify('NAV_DEPTH', float(self.cur_depth), t_now)
        self.moos.notify('NAV_SPEED', float(self.cur_speed), t_now)
        self.moos.notify('NAV_YAW', float(self.cur_yaw), t_now)
        self.moos.notify('NAV_PITCH', float(self.cur_pitch), t_now)
        self.moos.notify('NAV_ROLL', float(self.cur_roll), t_now)

        # 2. Persistent track for pMarineViewer (red line like ArduSub)
        self.moos.notify('VIEW_SEGLIST', seglist_spec, t_now)

        # 3. Node Report String for pMarineViewer & pNodeReporter
        node_report = (
            f"NAME={self.vessel_name},"
            f"TYPE={self.vessel_type},"
            f"TIME={t_now:.2f},"
            f"X={self.cur_x:.2f},"
            f"Y={self.cur_y:.2f},"
            f"LAT={latitude:.8f},"
            f"LON={longitude:.8f},"
            f"SPD={self.cur_speed:.2f},"
            f"HDG={self.cur_heading:.2f},"
            f"DEP={self.cur_depth:.2f},"
            f"LENGTH=3.0,"
            f"COLOR=red,"
            f"MODE=DRIVE"
        )
        self.moos.notify('NODE_REPORT_LOCAL', node_report, t_now)
        self.moos.notify('NODE_REPORT', node_report, t_now)

    def process_pose(self, px: float, py: float, pz: float, qw: float, qx: float, qy: float, qz: float, vx: float = 0.0):
        """Update internal state and notify MOOSDB."""
        if not all(math.isfinite(float(v)) for v in (px, py, pz, qw, qx, qy, qz, vx)):
            return
        roll, pitch, yaw = quaternion_to_euler(qw, qx, qy, qz)
        self.cur_x = px
        self.cur_y = py
        gz_fresh = hasattr(self, '_last_gz_odom_time') and (time.monotonic() - self._last_gz_odom_time < 0.5)
        if gz_fresh or not self.imu_received:
            self.cur_yaw = yaw
            self.cur_pitch = pitch
            self.cur_roll = roll
        self.cur_heading = yaw_to_compass_heading(self.cur_yaw)
        self.cur_depth = max(0.0, -pz)
        self.depth_received = True
        now = time.monotonic()
        if self.last_pose_time is not None and self.last_pose_x is not None:
            raw_dt = now - self.last_pose_time
            dt = (1.0 / max(1.0, self.control_rate)) if raw_dt < 0.005 else max(0.02, min(1.0, raw_dt))
            # World velocity derivatives
            dx_w = px - self.last_pose_x
            dy_w = py - self.last_pose_y
            raw_vx_w = dx_w / dt
            raw_vy_w = dy_w / dt
            
            # Rotate world velocity into vehicle body frame (Surge / Sway)
            cos_yaw = math.cos(self.cur_yaw)
            sin_yaw = math.sin(self.cur_yaw)
            body_vx = cos_yaw * raw_vx_w + sin_yaw * raw_vy_w
            body_vy = -sin_yaw * raw_vx_w + cos_yaw * raw_vy_w
            
            # Direct twist surge if available from Odometry: DO NOT TAKE ABS (Preserve sign!)
            if abs(vx) > 0.001:
                vx_surge = 0.35 * vx + 0.65 * getattr(self, 'cur_speed', 0.0)
            else:
                vx_surge = 0.20 * body_vx + 0.80 * getattr(self, 'cur_speed', 0.0)
                
            self.cur_speed = vx_surge
            self.cur_sway_speed = 0.45 * body_vy + 0.55 * getattr(self, 'cur_sway_speed', 0.0)
        self.last_pose_time = now
        self.last_pose_x = px
        self.last_pose_y = py

        self.publish_navigation()

    def imu_cb(self, msg: Imu):
        """Use the IMU attitude and yaw rate as fallback when Gazebo ground-truth odometry is inactive."""
        q = msg.orientation
        if msg.orientation_covariance[0] < 0.0:
            return
        if not all(math.isfinite(float(v)) for v in (q.w, q.x, q.y, q.z, msg.angular_velocity.z)):
            return
        gz_fresh = hasattr(self, '_last_gz_odom_time') and (time.monotonic() - self._last_gz_odom_time < 0.5)
        if not gz_fresh:
            roll, pitch, yaw = quaternion_to_euler(q.w, q.x, q.y, q.z)
            self.cur_yaw = yaw
            self.cur_pitch = pitch
            self.cur_roll = roll
            self.cur_heading = yaw_to_compass_heading(yaw)
            alpha = 0.50
            self.filtered_yaw_rate = (
                alpha * msg.angular_velocity.z + (1.0 - alpha) * self.filtered_yaw_rate
            )
        self.imu_received = True

    def depth_cb(self, msg: Altitude):
        """Convert MAVROS relative altitude (negative underwater) to MOOS depth."""
        if not math.isfinite(msg.relative):
            return
        self.cur_depth = max(0.0, -float(msg.relative))
        self.depth_received = True
        # Avoid using mavros/altitude as it can be unreliable in SITL 
        # (e.g. publishing bottom clearance instead of surface depth).
        # We rely on process_pose (Z coordinate) instead.
        pass

    def gz_odom_cb(self, msg: Odometry):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        vx = float(msg.twist.twist.linear.x)
        wz = float(msg.twist.twist.angular.z)
        if not all(math.isfinite(float(v)) for v in (p.x, p.y, p.z, q.w, q.x, q.y, q.z, vx, wz)):
            return
        self._last_gz_odom_time = time.monotonic()
        self.filtered_yaw_rate = 0.65 * wz + 0.35 * self.filtered_yaw_rate
        self.gz_yaw_rate_active = True
        self.process_pose(p.x, p.y, p.z, q.w, q.x, q.y, q.z, vx)

        # Forward Gazebo Ground Truth to MAVROS Vision Pose for ArduSub EKF3 alignment
        if hasattr(self, 'vision_pose_pub'):
            vp = PoseStamped()
            vp.header.stamp = self.get_clock().now().to_msg()
            vp.header.frame_id = 'map'
            vp.pose = msg.pose.pose
            self.vision_pose_pub.publish(vp)

    def odom_cb(self, msg: Odometry):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        vx = msg.twist.twist.linear.x
        self.process_pose(p.x, p.y, p.z, q.w, q.x, q.y, q.z, vx)

    def pose_cb(self, msg: PoseStamped):
        self.pose_received = True
        # If Gazebo odometry is not active, process MAVROS local pose
        if not hasattr(self, '_last_gz_odom_time') or (time.monotonic() - self._last_gz_odom_time > 1.0):
            p = msg.pose.position
            q = msg.pose.orientation
            self.process_pose(p.x, p.y, p.z, q.w, q.x, q.y, q.z, 0.0)

    def control_loop(self):
        """Fetch MOOS Helm decisions and publish /cmd_vel."""
        if not self.moos_connected:
            return

        try:
            mail_items = self.moos.fetch()
        except Exception as exc:
            self.get_logger().warn(f'⚠️ [MOOS] Failed to fetch mail: {exc}')
            mail_items = []

        for m in mail_items:
            src = m.source().lower()
            # Drop self-generated mail immediately to prevent circular echo loops
            if src in ('ros2_moos_bridge', self.vessel_name.lower(), self.moos_community.lower()):
                continue
            self.last_moos_mail_time = time.time()

            if m.is_double():
                val_d = m.double()
                if not math.isfinite(val_d):
                    continue
                if m.key() == 'DESIRED_HEADING':
                    # Pure IvP Helm Heading: Never override or lock heading in the bridge!
                    # BHV_Waypoint in pHelmIvP maintains 100% authority over the survey square path.
                    if not hasattr(self, 'step_heading_active') or time.monotonic() > self.step_heading_active:
                        self.des_heading = val_d % 360.0
                    self.helm_active = True
                elif m.key() == 'DESIRED_SPEED':
                    self.des_speed = max(0.0, min(2.0, val_d))
                    self.helm_active = True
                elif m.key() == 'DESIRED_DEPTH':
                    if getattr(self, 'enable_dive_under', False) and getattr(self, 'dive_under_status', '') in ('DIVING', 'UNDER_PASS_DIVING', 'UNDER_PASS', 'PASSING_UNDER', 'OVER_PASS'):
                        # Dive-under vertical maneuver has absolute priority over default MOOS cruise depth
                        pass
                    else:
                        if not hasattr(self, 'step_depth_active') or time.monotonic() > self.step_depth_active:
                            val = max(0.0, min(8.50, val_d))
                            # Prevent premature/emergency allstop surfacing (depth 0.0) during active autonomous mission!
                            if getattr(self, 'autonomous_mode', False) and val < 0.5:
                                self.des_depth = 3.0
                            else:
                                self.des_depth = val
                    self.helm_active = True
                elif m.key() == 'ROV_AVOIDING':
                    if getattr(self, 'enable_dive_under', False):
                        self.is_avoiding_obstacle = False
                    else:
                        self.is_avoiding_obstacle = (val_d > 0.5)
            elif m.is_string():
                if m.key() == 'ROV_AVOIDING':
                    if getattr(self, 'enable_dive_under', False):
                        self.is_avoiding_obstacle = False
                    else:
                        self.is_avoiding_obstacle = (m.string().lower() == 'true')
                elif m.key() == 'IVPHELM_STATE':
                    state_str = m.string()
                    if state_str != self.helm_state:
                        self.get_logger().info(f'pHelmIvP State changed: {self.helm_state} -> {state_str}')
                    self.helm_state = state_str
                elif m.key() == 'IVPHELM_ALLSTOP':
                    allstop_str = m.string()
                    if allstop_str != getattr(self, 'helm_allstop', ''):
                        self.helm_allstop = allstop_str
                        if 'error' in allstop_str.lower():
                            self.get_logger().warn(f'⚠️ [HELM ALLSTOP] IvP Helm AllStop reported: {allstop_str}')
                elif m.key() in ('HOLD', 'HOLD_3D'):
                    val = m.string().lower()
                    now_cmd = time.monotonic()
                    if (now_cmd - getattr(self, '_last_moos_cmd_time', 0.0)) >= 0.3:
                        if val == 'true' and getattr(self, '_current_arbiter_mode', '') != 'HOLD':
                            self._last_moos_cmd_time = now_cmd
                            self.hold_3d_mode = True
                            self.autonomous_mode = False
                            self.goto_active = False
                            self.get_logger().info('⚓ [pMarineViewer] HOLD triggered via MOOS.')
                            m_req = String()
                            m_req.data = 'HOLD'
                            self.mode_req_pub.publish(m_req)
                        elif val == 'false' and getattr(self, '_current_arbiter_mode', '') == 'HOLD':
                            self._last_moos_cmd_time = now_cmd
                            self.hold_3d_mode = False
                            self.get_logger().info('🕹️ [pMarineViewer] HOLD cancelled via MOOS.')
                            m_req = String()
                            m_req.data = 'MANUAL'
                            self.mode_req_pub.publish(m_req)
                elif m.key() == 'MOOS_MANUAL_OVERRIDE':
                    val = m.string().lower()
                    now_cmd = time.monotonic()
                    if val == 'true':
                        if (getattr(self, 'autonomous_mode', False) or getattr(self, 'goto_active', False)) and not getattr(self, 'hold_3d_mode', False) and getattr(self, '_current_arbiter_mode', '') != 'HOLD' and (now_cmd - getattr(self, '_last_moos_cmd_time', 0.0)) >= 0.3:
                            self._last_moos_cmd_time = now_cmd
                            self.goto_active = False
                            self.autonomous_mode = False
                            self.get_logger().info('🕹️ [pMarineViewer] Manual Override triggered.')
                            m_req = String()
                            m_req.data = 'MANUAL'
                            self.mode_req_pub.publish(m_req)
                elif m.key() == 'DEPLOY':
                    val = m.string().lower()
                    now_cmd = time.monotonic()
                    if val == 'true':
                        target = 'AUTO_FAST' if getattr(self, 'fast_auto_mode', False) else 'AUTO_PRESISI'
                        if getattr(self, '_current_arbiter_mode', '') != target and (now_cmd - getattr(self, '_last_moos_cmd_time', 0.0)) >= 0.3:
                            self._last_moos_cmd_time = now_cmd
                            self.get_logger().info(f'🚀 [pMarineViewer] DEPLOY engaged: {target}.')
                            m_req = String()
                            m_req.data = target
                            self.mode_req_pub.publish(m_req)
                    elif val == 'false':
                        if (getattr(self, 'autonomous_mode', False) or getattr(self, 'goto_active', False)) and not getattr(self, 'hold_3d_mode', False) and getattr(self, '_current_arbiter_mode', '') != 'HOLD' and (now_cmd - getattr(self, '_last_moos_cmd_time', 0.0)) >= 0.3:
                            self._last_moos_cmd_time = now_cmd
                            self.goto_active = False
                            self.autonomous_mode = False
                            self.get_logger().info('🛑 [pMarineViewer] DEPLOY stopped.')
                            m_req = String()
                            m_req.data = 'MANUAL'
                            self.mode_req_pub.publish(m_req)
                elif m.key() == 'FAST':
                    is_fast = (m.string().lower() == 'true')
                    if self.fast_auto_mode != is_fast:
                        self.fast_auto_mode = is_fast
                        self.get_logger().info(f"⚡ [pMarineViewer] Mode Kecepatan: {'FAST (0.85 m/s)' if self.fast_auto_mode else 'PRESISI (0.60 m/s)'}")
                elif m.key() == 'SURVEY_DONE':
                    if m.string().lower() == 'true':
                        if not getattr(self, 'survey_done', False):
                            self.survey_done = True
                            self.get_logger().info('🏁 [SURVEY COMPLETED] BlueROV2 reached starting point (0, 0)! Holding station at origin.')
                    elif m.string().lower() == 'false':
                        self.survey_done = False
                elif m.key() == 'RETURN':
                    if m.string().lower() == 'true':
                        self.survey_done = False
                        self.get_logger().info('🏠 [pMarineViewer] RETURN engaged. Returning to origin (0, 0)...')
                elif m.key() == 'AVOID':
                    self.avoidance_enabled = (m.string().lower() == 'true')
                elif m.key() == 'GOTO_ACTIVE':
                    val = (m.string().lower() == 'true')
                    self.goto_active = val
                    if val:
                        self.autonomous_mode = True
                        self.hold_3d_mode = False
                        self.survey_done = False
                        self.get_logger().info('📍 [pMarineViewer] GoTo Point aktif: mengarahkan ROV langsung ke titik target.')
                        now_cmd = time.monotonic()
                        if getattr(self, '_current_arbiter_mode', '') not in ('AUTO_PRESISI', 'AUTO_FAST') and (now_cmd - getattr(self, '_last_moos_cmd_time', 0.0)) >= 0.3:
                            self._last_moos_cmd_time = now_cmd
                            m_req = String()
                            m_req.data = 'AUTO_PRESISI'
                            self.mode_req_pub.publish(m_req)
                elif m.key() == 'DUMMY_OBSTACLE':
                    val_str = m.string().strip()
                    if len(val_str) > 256 or len(self.dummy_obstacles) >= 50:
                        continue
                    try:
                        # Format: x=12.5,y=-3.2
                        parts = {}
                        for p in val_str.split(','):
                            if '=' in p:
                                k, v = p.split('=', 1)
                                parts[k.strip().lower()] = float(v.strip())
                        ox = parts.get('x', 0.0)
                        oy = parts.get('y', 0.0)
                        if not (math.isfinite(ox) and math.isfinite(oy)) or abs(ox) > 500.0 or abs(oy) > 500.0:
                            raise ValueError('Dummy obstacle coordinates out of bounds')
                        
                        self.dummy_obs_counter += 1
                        label = f"Dummy_Obs_{self.dummy_obs_counter}"
                        
                        # Generate 8-point polygon with compact radius 1.1m (well-proportioned for 24x8m arena)
                        r = 1.1
                        n_pts = 8
                        pts = []
                        for i in range(n_pts):
                            ang = 2.0 * math.pi * i / n_pts
                            px = ox + r * math.cos(ang)
                            py = oy + r * math.sin(ang)
                            pts.append(f"{px:.2f},{py:.2f}")
                        pts_str = ":".join(pts)
                        
                        self.dummy_obstacles[label] = {
                            'x': ox,
                            'y': oy,
                            'pts_str': pts_str,
                            'time': time.monotonic()
                        }
                        if hasattr(self, 'obstacle_mgr') and self.obstacle_mgr is not None:
                            self.obstacle_mgr.add_or_update_dummy_obstacle(label, ox, oy, radius=r)
                        
                        t_now = pymoos.time()
                        # Visual polygon in pMarineViewer (orange fill & border)
                        poly_spec = (
                            f"pts={{{pts_str}}},label={label},edge_color=orange,fill_color=coral,"
                            f"fill_transparency=0.45,edge_size=2,vertex_size=3,active=true"
                        )
                        self.moos.notify('VIEW_POLYGON', poly_spec, t_now)
                        
                        # Obstacle alert for IvP Helm BHV_AvoidObstacleV24 (template prefix avdobs24_)
                        alert_spec = f"name=avdobs24_{label}#poly=pts={{{pts_str}}}#id={label}"
                        self.moos.notify('OBSTACLE_ALERT', alert_spec, t_now)
                        self.moos.notify('GIVEN_OBSTACLE', f"pts={{{pts_str}}},label={label},duration=100000", t_now)
                        self.moos.notify('TRACKED_FEATURE', f"x={ox:.2f},y={oy:.2f},label={label}", t_now)
                        
                        self.get_logger().info(
                            f"🚧 [DUMMY OBSTACLE] Ditambahkan di ({ox:.2f}, {oy:.2f}) [Label: {label}, Radius: {r}m]. Visual pMarineViewer & BHV_AvoidObstacleV24 AKTIF (Tanpa objek fisik di Gazebo)!"
                        )
                    except Exception as e:
                        self.get_logger().warn(f"⚠️ Gagal membuat dummy obstacle dari '{val_str}': {e}")
                elif m.key() == 'CLEAR_DUMMY_OBSTACLES':
                    if m.string().lower() == 'true':
                        t_now = pymoos.time()
                        for d_label, d_obs in list(self.dummy_obstacles.items()):
                            d_pts = d_obs.get('pts_str', '')
                            clear_spec = f"pts={{{d_pts}}},label={d_label},active=false"
                            self.moos.notify('VIEW_POLYGON', clear_spec, t_now)
                            self.moos.notify('OBSTACLE_ALERT', f"name=avdobs24_{d_label}#action=delete", t_now)
                            self.moos.notify('OBM_RESOLVED', d_label, t_now)
                        self.dummy_obstacles.clear()
                        if hasattr(self, 'obstacle_mgr') and self.obstacle_mgr is not None:
                            self.obstacle_mgr.clear_dummy_obstacles()
                        self.get_logger().info('🗑️ [DUMMY OBSTACLES] Semua rintangan dummy di pMarineViewer telah dibersihkan.')
                elif m.key() == 'INSERT_SURVEY_WAYPOINT':
                    val_str = m.string().strip()
                    if len(val_str) > 256:
                        continue
                    try:
                        # Format: x=28.0,y=0.0
                        parts = {}
                        for p in val_str.split(','):
                            if '=' in p:
                                k, v = p.split('=', 1)
                                parts[k.strip().lower()] = float(v.strip())
                        nx = parts.get('x', None)
                        ny = parts.get('y', None)
                        if nx is not None and ny is not None:
                            if not (math.isfinite(nx) and math.isfinite(ny)) or abs(nx) > 500.0 or abs(ny) > 500.0:
                                raise ValueError('Survey waypoint coordinates out of bounds')
                            t_now = pymoos.time()
                            # Hitung sisa titik rute survei di depan ROV (bersih tanpa origin di tengah)
                            remaining_pts = self._compute_remaining_survey_points(self.cur_x, self.cur_y)
                            if len(remaining_pts) >= 48:
                                remaining_pts = remaining_pts[:48]
                            
                            # Rute baru: sisa rute kotak -> titik tambahan user -> kembali ke origin (0, 0)
                            new_route = remaining_pts + [(nx, ny), (0.0, 0.0)]
                            
                            self.active_survey_points = list(new_route)
                            pts_str = ":".join(f"{px:.1f},{py:.1f}" for px, py in new_route)
                            self.moos.notify('WAYPOINT_SURVEY_UPDATES', f"points={pts_str} # repeat=0", t_now)
                            
                            # Perbarui visual seglist warna hijau di pMarineViewer dari posisi ROV ke titik baru & sisa rute
                            vis_pts = f"{self.cur_x:.1f},{self.cur_y:.1f}:" + pts_str
                            seg_spec = f"pts={{{vis_pts}}},label=survey_target,edge_color=lawn_green,vertex_color=red,edge_size=2,vertex_size=5"
                            self.moos.notify('VIEW_SEGLIST', seg_spec, t_now)
                            
                            # Aktifkan mode Autonomous & seketika hilangkan lingkaran station keeping di (0,0)
                            self.autonomous_mode = True
                            self.hold_3d_mode = False
                            self.survey_done = False
                            self.goto_active = False
                            self.moos.notify('DEPLOY', 'true', t_now)
                            self.moos.notify('MOOS_MANUAL_OVERRIDE', 'false', t_now)
                            self.moos.notify('SURVEY_DONE', 'false', t_now)
                            self.moos.notify('GOTO_ACTIVE', 'false', t_now)
                            self.moos.notify('HOLD', 'false', t_now)
                            self.moos.notify('HOLD_3D', 'false', t_now)
                            self.moos.notify('RETURN', 'false', t_now)
                            self.moos.notify('LOITER', 'false', t_now)
                            
                            now_cmd = time.monotonic()
                            if getattr(self, '_current_arbiter_mode', '') not in ('AUTO_PRESISI', 'AUTO_FAST') and (now_cmd - getattr(self, '_last_moos_cmd_time', 0.0)) >= 0.3:
                                self._last_moos_cmd_time = now_cmd
                                m_req = String()
                                m_req.data = 'AUTO_PRESISI'
                                self.mode_req_pub.publish(m_req)
                            
                            self.get_logger().info(
                                f"🎯 [SURVEY EXTENSION] Titik tuju tambahan ({nx:.2f}, {ny:.2f}) ditambahkan ke rute survei! "
                                f"Rute aktif: {pts_str}"
                            )
                    except Exception as e:
                        self.get_logger().warn(f"⚠️ Gagal menyisipkan titik survei dari '{val_str}': {e}")

        if getattr(self, 'estop_active', False):
            self.autonomous_mode = False
            self.hold_3d_mode = False
            self.cmd_pub.publish(Twist())
            self.publish_telemetry(0.0, 0.0, 0.0, 0.0)
            return

        if not self.autonomous_mode:
            # Tetap publish telemetry agar PID Tuner & Dashboard selalu ter-update secara real-time
            heading_err = 0.0
            if getattr(self, 'hold_3d_mode', False):
                heading_err = wrap_deg(self.des_heading - self.cur_heading)
            self.publish_telemetry(0.0, 0.0, heading_err, 0.0)
            return

        now = time.monotonic()
        if (now - getattr(self, '_last_sadeng_poll_time', 0.0)) >= 1.0:
            self._last_sadeng_poll_time = now
            self.sadeng_current_active = self.is_sadeng_active()

        # Continuously ensure motors are armed and in MANUAL direct mixer mode during autonomous driving
        if not getattr(self, 'is_armed', False) and (now - getattr(self, '_last_arm_attempt', 0.0)) >= 1.0:
            self._last_arm_attempt = now
            if hasattr(self, 'arm_client') and self.arm_client.service_is_ready():
                arm_req = CommandBool.Request()
                arm_req.value = True
                self.arm_client.call_async(arm_req)
                self.get_logger().info('🚀 [AUTO-ARM] Motors armed for autonomous operation.')

        if getattr(self, 'ardusub_mode', 'MANUAL') != 'STABILIZE' and (now - getattr(self, '_last_mode_attempt', 0.0)) >= 1.0:
            self._last_mode_attempt = now
            if hasattr(self, 'set_mode_client') and self.set_mode_client.service_is_ready():
                mode_req = SetMode.Request()
                mode_req.custom_mode = 'STABILIZE'
                self.set_mode_client.call_async(mode_req)
                self.get_logger().info('⚓ [AUTO-MODE] Setting ArduSub mode to STABILIZE (400Hz Roll/Pitch/Yaw-Rate + Direct Heave).')

        # If helm is not driving (e.g. behavior completed, parked, idle)
        # or survey completed and ROV arrived back at origin (0, 0)
        is_back_at_origin = (getattr(self, 'survey_done', False) and math.hypot(self.cur_x, self.cur_y) < 2.5)

        # Auto-recovery: If autonomous mode is active and vehicle is not finished at origin,
        # ensure IvP Helm is kept DEPLOYED and not stalled in PARK!
        if self.autonomous_mode and not is_back_at_origin and self.helm_state != 'DRIVE':
            now_rec = time.monotonic()
            is_behavior_error = 'error' in getattr(self, 'helm_allstop', '').lower()
            rec_interval = 4.0 if is_behavior_error else 2.0
            if (now_rec - getattr(self, '_last_deploy_recovery_time', 0.0)) >= rec_interval:
                self._last_deploy_recovery_time = now_rec
                self._deploy_recovery_count = getattr(self, '_deploy_recovery_count', 0) + 1
                if self.moos_connected:
                    t_now = pymoos.time()
                    if is_behavior_error and self.avoidance_enabled and self._deploy_recovery_count > 2:
                        self.get_logger().warn('⚠️ [AUTO-RECOVERY] Resetting avoidance state to recover IvP Helm from BehaviorError.')
                        self.moos.notify('AVOID', 'false', t_now)
                        self.moos.notify('AVOID', 'true', t_now + 0.1)
                        self._deploy_recovery_count = 0
                    self.moos.notify('DEPLOY', 'true', t_now)
                    self.moos.notify('MOOS_MANUAL_OVERRIDE', 'false', t_now)
                    self.moos.notify('HOLD', 'false', t_now)
                    self.moos.notify('HOLD_3D', 'false', t_now)
                    self.moos.notify('SURVEY_DONE', 'false', t_now)
                    self.get_logger().info('🔄 [AUTO-RECOVERY] Re-deploying IvP Helm to maintain continuous autonomous mission.')
        elif self.helm_state == 'DRIVE':
            self._deploy_recovery_count = 0

        if (self.helm_state != 'DRIVE') or is_back_at_origin:
            self.des_speed = 0.0
            if not self.autonomous_mode:
                self.des_heading = self.cur_heading  # maintain current heading
            if is_back_at_origin and not getattr(self, '_survey_hold_triggered', False):
                self._survey_hold_triggered = True
                self.autonomous_mode = False
                self.hold_3d_mode = True
                m_req = String()
                m_req.data = 'HOLD'
                self.mode_req_pub.publish(m_req)
                self.get_logger().info('⚓ [SURVEY COMPLETED] ROV arrived at origin (0,0). Switching to 3D Station Keeping (HOLD).')

        # Proximity check to known/dummy obstacles directly (ensures 100% reliable avoidance detection)
        min_obs_dist = float('inf')
        for d_obs in getattr(self, 'dummy_obstacles', {}).values():
            dist = math.hypot(self.cur_x - d_obs['x'], self.cur_y - d_obs['y'])
            if dist < min_obs_dist:
                min_obs_dist = dist
        # Check Kapal_Selam obstacle at (8.0, -8.0)
        dist_sub = math.hypot(self.cur_x - 8.0, self.cur_y - (-8.0))
        if dist_sub < min_obs_dist:
            min_obs_dist = dist_sub
        # Check Paus_Biru obstacle if live or active
        if getattr(self, 'whale_pose_received', False):
            dist_whale = math.hypot(self.cur_x - self.whale_x, self.cur_y - self.whale_y)
            if dist_whale < min_obs_dist:
                min_obs_dist = dist_whale
        else:
            # Nominal Paus_Biru is centered at (16.0, 0.0) directly along Leg 1 corridor
            dist_whale = math.hypot(self.cur_x - 16.0, self.cur_y - 0.0)
            if dist_whale < min_obs_dist:
                min_obs_dist = dist_whale

        # Always update 3D spatial clearance evaluator so spatial assessment and APF repulsion vectors are maintained
        self._update_dive_under_state_machine()

        # Calculate Cross-Track Error (CTE) and Body Lateral Deviation relative to active survey track first
        cte = 0.0
        e_body_sway = 0.0
        best_hdg_diff = 0.0
        best_d = float('inf')
        best_proj = (self.cur_x, self.cur_y)
        best_seg_end = None
        best_seg_u = 0.0
        if getattr(self, 'autonomous_mode', False) and hasattr(self, 'active_survey_points') and len(self.active_survey_points) >= 2:
            pts = self.active_survey_points
            best_lat_proj = (self.cur_x, self.cur_y)
            for i in range(len(pts) - 1):
                p1 = pts[i]
                p2 = pts[i + 1]
                dx = p2[0] - p1[0]
                dy = p2[1] - p1[1]
                seg_len_sq = dx * dx + dy * dy
                if seg_len_sq < 1e-4:
                    continue
                u = ((self.cur_x - p1[0]) * dx + (self.cur_y - p1[1]) * dy) / seg_len_sq
                u_clamped = max(0.0, min(1.0, u))
                proj_x = p1[0] + u_clamped * dx
                proj_y = p1[1] + u_clamped * dy
                d = math.hypot(self.cur_x - proj_x, self.cur_y - proj_y)

                # True perpendicular projection onto the infinite track line (prevents along-track corner overshoot from acting as CTE)
                lat_proj_x = p1[0] + u * dx
                lat_proj_y = p1[1] + u * dy
                perp_d = math.hypot(self.cur_x - lat_proj_x, self.cur_y - lat_proj_y)

                seg_hdg = math.degrees(math.atan2(dx, dy)) % 360.0
                hdg_diff = abs(wrap_deg(seg_hdg - self.des_heading))
                cost = d + (2.5 if hdg_diff > 60.0 else (0.6 if hdg_diff > 30.0 else 0.0))

                if cost < best_d:
                    best_d = cost
                    cte = perp_d
                    best_proj = (proj_x, proj_y)
                    best_lat_proj = (lat_proj_x, lat_proj_y)
                    best_hdg_diff = hdg_diff
                    best_seg_end = p2
                    best_seg_u = u

            err_w_x = best_lat_proj[0] - self.cur_x
            err_w_y = best_lat_proj[1] - self.cur_y
            cos_yaw = math.cos(self.cur_yaw)
            sin_yaw = math.sin(self.cur_yaw)
            e_body_sway = -sin_yaw * err_w_x + cos_yaw * err_w_y

        self.cross_track_error = cte

        obs_dist_mgr = getattr(self, 'dive_under_clearance', 99.0)
        if getattr(self, 'enable_dive_under', False):
            self.is_actively_evading = False
            self.is_avoiding_obstacle = False
        else:
            # Active 2D evasion ONLY when IvP Helm signals ROV_AVOIDING or desired heading diverges around nearby obstacle
            self.is_actively_evading = bool(
                getattr(self, 'avoidance_enabled', True) and (
                    getattr(self, 'is_avoiding_obstacle', False) or
                    (best_hdg_diff > 20.0 and (min_obs_dist < 6.5 or obs_dist_mgr < 4.5))
                )
            )

        # Calculate Heading Error in degrees [-180, 180]
        heading_err = wrap_deg(self.des_heading - self.cur_heading)
        now = time.monotonic()
        if self.last_control_time is None:
            dt = 1.0 / max(1.0, self.control_rate)
        else:
            raw_dt = now - self.last_control_time
            dt = (1.0 / max(1.0, self.control_rate)) if raw_dt < 0.005 else max(0.02, min(0.5, raw_dt))
        self.last_control_time = now

        heading_error_rad = math.radians(heading_err)
        abs_err = abs(heading_err)

        # =========================================================================
        # CASCADED HEADING CONTROLLER (IMU Gyro Damping — Zero Finite-Diff Chatter)
        # =========================================================================
        s_meas = max(0.1, min(1.2, abs(self.cur_speed)))
        sched_kp = self.kp_yaw * (1.15 - 0.30 * ((s_meas - 0.1) / 1.1))
        sched_kd = max(0.55, self.kd_yaw) * (0.85 + 0.30 * ((s_meas - 0.1) / 1.1))

        p_term = sched_kp * heading_error_rad

        # Prefer direct IMU yaw-rate gyro (FLU +z = CCW, matching -d(compass_hdg)/dt) to eliminate 20Hz finite-diff jitter
        prev_hdg = self.cur_heading if getattr(self, 'last_cur_heading', None) is None else self.last_cur_heading
        delta_hdg_deg = wrap_deg(self.cur_heading - prev_hdg)
        self.last_cur_heading = self.cur_heading
        raw_pv_rate = math.radians(delta_hdg_deg) / dt
        raw_derr = -raw_pv_rate
        if not hasattr(self, 'filtered_heading_rate'):
            self.filtered_heading_rate = 0.0
        self.filtered_heading_rate = 0.35 * raw_derr + 0.65 * self.filtered_heading_rate
        has_direct_yaw_rate = getattr(self, 'imu_received', False) or (
            hasattr(self, '_last_gz_odom_time') and (time.monotonic() - self._last_gz_odom_time < 0.5)
        )
        d_rate_signal = self.filtered_yaw_rate if has_direct_yaw_rate else self.filtered_heading_rate

        # Smooth, continuous counter-rudder damping blend (no discontinuous gain jump)
        if (heading_error_rad * d_rate_signal < 0.0) and (abs_err < 25.0):
            cr_blend = min(1.0, abs(heading_error_rad * d_rate_signal) / 0.05) * (1.0 - abs_err / 25.0)
            eff_kd = sched_kd * (1.0 + 0.25 * cr_blend)
        else:
            eff_kd = sched_kd
        d_term = eff_kd * d_rate_signal

        # Single bounded integral term (double integrator l1_sigma_hat removed to eliminate limit-cycle hunting)
        if abs_err < 20.0 and abs(self.ki_yaw) > 1e-6:
            self.heading_err_integral += heading_error_rad * dt
            self.heading_err_integral = max(-0.25, min(0.25, self.heading_err_integral))
        else:
            self.heading_err_integral *= 0.90

        i_term = self.ki_yaw * self.heading_err_integral
        self.last_heading_err = heading_err

        desired_rate = -(p_term + d_term + i_term)
        desired_rate = self.max_yaw_rate * math.tanh(desired_rate / max(0.01, self.max_yaw_rate))

        # Smooth micro-deadband when aligned (< 0.8 deg)
        if abs_err < 0.8:
            desired_rate *= max(0.0, abs_err - 0.15) / 0.65

        eff_yaw_limit = min(self.max_yaw_rate, 0.70) if getattr(self, 'is_actively_evading', False) else self.max_yaw_rate
        yaw_rate_clamped = max(-eff_yaw_limit, min(eff_yaw_limit, desired_rate))

        eff_yaw_accel = 2.0 if getattr(self, 'is_actively_evading', False) else self.max_yaw_accel
        max_delta = eff_yaw_accel * dt
        yaw_rate_clamped = max(
            self.last_yaw_rate - max_delta,
            min(self.last_yaw_rate + max_delta, yaw_rate_clamped),
        )

        # Calculate Depth Error in meters (MOOS depth > 0 underwater; ROS linear.z < 0 descend)
        depth_err = self.des_depth - self.cur_depth
        if abs(depth_err) < 2.0 and abs(self.ki_depth) > 1e-6:
            self.depth_err_integral += depth_err * dt
            self.depth_err_integral = max(-1.0, min(1.0, self.depth_err_integral))
        else:
            self.depth_err_integral *= 0.90

        measured_depth_rate = -(depth_err - self.last_depth_err) / dt
        self.filtered_depth_rate = 0.2 * measured_depth_rate + 0.8 * self.filtered_depth_rate
        d_depth_err = -self.filtered_depth_rate
        self.last_depth_err = depth_err

        depth_rate = -(self.kp_depth * depth_err + self.ki_depth * self.depth_err_integral + self.kd_depth * d_depth_err)
        depth_rate_clamped = max(-self.max_depth_rate, min(self.max_depth_rate, depth_rate))
        max_depth_delta = self.max_depth_accel * dt
        depth_rate_clamped = max(
            self.last_depth_rate - max_depth_delta,
            min(self.last_depth_rate + max_depth_delta, depth_rate_clamped),
        )

        # Effective cruise speed honors both UI speed override and MOOS Helm DESIRED_SPEED
        eff_max_speed = (
            self.max_speed
            if getattr(self, '_user_speed_override', False)
            else max(self.max_speed, self.des_speed)
        )
        keep_corner_headway = bool(
            self.sadeng_current_active
            or (self.des_speed >= 0.50 and not getattr(self, '_user_speed_override', False))
        )

        is_driving = (self.helm_state == 'DRIVE' and not is_back_at_origin and not getattr(self, 'survey_done', False))
        if is_driving:
            if getattr(self, 'enable_dive_under', False) and getattr(self, 'dive_under_status', '') in ('DIVING', 'UNDER_PASS_DIVING', 'UNDER_PASS'):
                target_depth = getattr(self, 'dive_under_target_depth', 5.15)
                depth_gap = abs(self.cur_depth - target_depth)
                if getattr(self, 'dive_under_status', '') in ('DIVING', 'UNDER_PASS_DIVING') and depth_gap > 0.30:
                    target_vel = 0.12
                else:
                    target_vel = min(eff_max_speed, 0.40)
            elif getattr(self, 'is_actively_evading', False):
                target_vel = min(eff_max_speed * 0.85, 0.45)
            else:
                target_vel = eff_max_speed

            # Decelerate ONLY when approaching the upcoming segment endpoint (never when departing a corner!)
            if best_seg_end is not None and best_seg_u > 0.50:
                dist_corner = math.hypot(self.cur_x - best_seg_end[0], self.cur_y - best_seg_end[1])
                if dist_corner < 2.5:
                    min_corner_floor = 0.22 if keep_corner_headway else 0.18
                    corner_cap = 0.20 + (target_vel - 0.20) * (dist_corner / 2.5)
                    target_vel = min(target_vel, max(min_corner_floor, corner_cap))
        else:
            target_vel = 0.0

        if getattr(self, 'is_actively_evading', False):
            cte_scale = 1.0
        elif keep_corner_headway and self.cur_speed < target_vel * 0.70:
            # Never starve surge setpoint when fighting opposing head currents
            cte_scale = max(0.75, min(1.0, 1.0 - (abs(cte) / 4.0)))
        else:
            cte_scale = max(0.25, min(1.0, 1.0 - (abs(cte) / 2.2)))

        if not is_driving:
            kinematic_target = 0.0
        elif getattr(self, 'is_actively_evading', False):
            if abs_err > 45.0:
                kinematic_target = max(0.22, 0.45 * target_vel)
            elif abs_err > 20.0:
                ramp = (45.0 - abs_err) / 25.0
                kinematic_target = max(0.22, (0.45 + 0.55 * ramp) * target_vel)
            else:
                kinematic_target = target_vel
        elif keep_corner_headway:
            # Under strong ocean currents / high-authority tracking, maintain minimum headway
            # during sharp corner pivots so the vehicle is never swept backwards off track.
            min_headway = max(0.22, 0.35 * target_vel)
            if abs_err > 45.0:
                kinematic_target = min_headway
            elif abs_err > 12.0:
                ramp = (45.0 - abs_err) / 33.0
                kinematic_target = min_headway + ramp * max(0.0, target_vel * cte_scale - min_headway)
            else:
                kinematic_target = target_vel * cte_scale
        elif abs_err > 15.0:
            # Calm-water Stop-and-Pivot: halt forward surge to pivot cleanly with zero corner overshoot
            kinematic_target = 0.0
        elif abs_err > 6.0:
            ramp = (15.0 - abs_err) / 9.0
            kinematic_target = ramp * (target_vel * cte_scale)
        else:
            kinematic_target = target_vel * cte_scale

        if kinematic_target < 0.01:
            fwd_speed = 0.0
            self.speed_err_integral = 0.0
        else:
            speed_err = kinematic_target - self.cur_speed
            if abs(speed_err) < 0.015:
                speed_err = 0.0

            if abs_err < 75.0 or keep_corner_headway:
                self.speed_err_integral += speed_err * dt
                self.speed_err_integral = max(-3.0, min(3.0, self.speed_err_integral))
            else:
                self.speed_err_integral *= 0.98

            raw_d_speed = (speed_err - self.last_speed_err) / dt
            self.last_speed_err = speed_err

            if not hasattr(self, 'filtered_d_speed'):
                self.filtered_d_speed = 0.0
            self.filtered_d_speed = 0.25 * raw_d_speed + 0.75 * self.filtered_d_speed
            d_speed = self.filtered_d_speed

            pid_effort = self.kp_speed * speed_err + self.ki_speed * self.speed_err_integral + self.kd_speed * d_speed

            if getattr(self, 'enable_current_feedforward', False):
                cos_y = math.cos(self.cur_yaw)
                sin_y = math.sin(self.cur_yaw)
                f_surge_ext = cos_y * self.current_fx + sin_y * self.current_fy
                u_ff = max(-0.20, min(0.20, -f_surge_ext / 30.0))
            else:
                u_ff = 0.0

            target_speed = kinematic_target + pid_effort + u_ff
            target_speed = max(0.0, min(1.5, target_speed))

            eff_accel = max(getattr(self, 'max_speed_accel', 0.30), 0.45 if keep_corner_headway else 0.30)
            if target_speed > self.last_speed:
                max_delta = eff_accel * dt
                fwd_speed = min(self.last_speed + max_delta, target_speed)
            else:
                max_delta = getattr(self, 'max_speed_decel', 0.50) * dt
                fwd_speed = max(self.last_speed - max_delta, target_speed)

            if not getattr(self, 'is_actively_evading', False) and abs(cte) > 0.6:
                min_cte_floor = 0.65 if (self.cur_speed < kinematic_target * 0.75) else (0.40 if keep_corner_headway else 0.25)
                cte_headroom_scale = max(min_cte_floor, 1.0 - (abs(cte) - 0.6) / 2.5)
                fwd_speed *= cte_headroom_scale

            if keep_corner_headway and is_driving:
                fwd_speed = max(0.18, fwd_speed)

        # --- Holonomic Lateral Sway Trimming (Straight-Segment Current Offset & Crab Control) ---
        is_actively_evading = getattr(self, 'is_actively_evading', False)
        is_dive_under = (
            getattr(self, 'enable_dive_under', False) and
            getattr(self, 'dive_under_status', '') in ('DIVING', 'UNDER_PASS_DIVING', 'UNDER_PASS', 'RECOVERING', 'OVER_PASS')
        )
        # Sway control yields whenever IvP Helm steers an obstacle-avoidance detour (best_hdg_diff >= 25 deg)
        can_correct_sway = (
            self.autonomous_mode and
            not getattr(self, 'survey_done', False) and
            not is_actively_evading and
            (is_dive_under or best_hdg_diff < 25.0) and
            (
                is_dive_under or
                abs_err < 45.0 or
                abs(cte) > 0.15
            )
        )

        if getattr(self, 'enable_current_feedforward', False):
            cos_y = math.cos(self.cur_yaw)
            sin_y = math.sin(self.cur_yaw)
            f_sway_ext = -sin_y * self.current_fx + cos_y * self.current_fy
            v_ff = max(-0.35, min(0.35, -f_sway_ext / 30.0))
        else:
            v_ff = 0.0

        if can_correct_sway:
            fade = min(1.0, max(0.0, (abs(e_body_sway) - 0.02) / 0.06))
            effective_sway_err = e_body_sway * fade

            self.sway_err_integral += effective_sway_err * dt
            self.sway_err_integral = max(-1.5, min(1.5, self.sway_err_integral))

            raw_d_sway = (effective_sway_err - getattr(self, 'last_sway_err', 0.0)) / dt
            self.last_sway_err = effective_sway_err
            if not hasattr(self, 'filtered_d_sway'):
                self.filtered_d_sway = 0.0
            self.filtered_d_sway = 0.20 * raw_d_sway + 0.80 * self.filtered_d_sway

            kp_trim = getattr(self, 'kp_sway', 1.35)
            ki_trim = getattr(self, 'ki_sway', 0.45)
            kd_trim = getattr(self, 'kd_sway', 0.35)
            max_sway_trim = getattr(self, 'max_sway_speed', 0.65)

            sway_effort = (
                kp_trim * effective_sway_err +
                ki_trim * self.sway_err_integral +
                kd_trim * self.filtered_d_sway +
                v_ff
            )
            raw_sway_cmd = max(-max_sway_trim, min(max_sway_trim, sway_effort))

            max_sway_delta = 1.50 * dt
            sway_speed = max(
                self.last_sway_speed - max_sway_delta,
                min(self.last_sway_speed + max_sway_delta, raw_sway_cmd)
            )
        elif self.autonomous_mode and not is_actively_evading and best_hdg_diff < 25.0 and abs(v_ff) > 0.02:
            sway_speed = v_ff
        else:
            sway_speed = 0.0
            if is_actively_evading or best_hdg_diff >= 25.0:
                self.sway_err_integral = 0.0
            elif hasattr(self, 'sway_err_integral'):
                self.sway_err_integral *= 0.80
            self.last_sway_err = 0.0
            self.last_sway_speed = 0.0

        # =========================================================================
        # OPTIONAL LIVE 6-DOF MIMO LQR-I / PROPOSED FF + LQR-I ARCHITECTURE
        # =========================================================================
        if getattr(self, 'controller_type', 'PID') not in ('LQRI', 'FF_LQRI'):
            self._last_aw_active = False
            self._last_tau_sat_ratio = min(1.0, max(abs(fwd_speed) / max(0.25, self.max_speed), abs(yaw_rate_clamped) / max(0.25, self.max_yaw_rate)))

        if (
            getattr(self, 'controller_type', 'PID') in ('LQRI', 'FF_LQRI')
            and self._fossen_plant is not None
        ):
            fwd_speed, sway_speed, depth_rate_clamped, yaw_rate_clamped = self._compute_model_based_twist(
                dt=dt,
                kinematic_target=kinematic_target,
                best_proj=best_proj,
                can_correct_sway=can_correct_sway,
                eff_max_speed=eff_max_speed,
            )
        self._prev_kinematic_target = kinematic_target

        # Continuous 3D APF Repulsion Vector (Safety cushion when 3D Dive-Under or active 2D evasion is engaged)
        rep_surge = 0.0
        rep_sway = 0.0
        rep_depth_rate = 0.0
        if (
            getattr(self, 'dive_under_decision', None) is not None
            and (getattr(self, 'enable_dive_under', False) or getattr(self, 'is_actively_evading', False))
        ):
            rep_vx, rep_vy, rep_vz = self.dive_under_decision.repulsive_vel
            if abs(rep_vx) > 1e-4 or abs(rep_vy) > 1e-4 or abs(rep_vz) > 1e-4:
                cos_yaw = math.cos(self.cur_yaw)
                sin_yaw = math.sin(self.cur_yaw)
                rep_surge = cos_yaw * rep_vx + sin_yaw * rep_vy
                rep_sway = -sin_yaw * rep_vx + cos_yaw * rep_vy
                rep_depth_rate = rep_vz

                if getattr(self, 'enable_dive_under', False) or not getattr(self, 'is_actively_evading', False):
                    rep_sway = 0.0
                else:
                    rep_sway = max(-0.20, min(0.20, rep_sway))

        # Allow Speed PID integral headroom when PID is active; keep model-based controllers tightly bounded near target speed
        if getattr(self, 'controller_type', 'PID') in ('LQRI', 'FF_LQRI'):
            surge_cap = max(eff_max_speed * 1.30, 0.58)
        else:
            surge_cap = 1.50 if (self.cur_speed < kinematic_target - 0.05) else max(eff_max_speed * 1.25, self.max_speed, 0.85)
        if getattr(self, 'is_actively_evading', False):
            rep_surge_clamped = max(-0.05, min(0.20, rep_surge))
            final_surge = max(0.20, min(surge_cap, fwd_speed + rep_surge_clamped))
        else:
            final_surge = max(-0.25, min(surge_cap, fwd_speed + rep_surge))
        final_sway = max(-self.max_sway_speed, min(self.max_sway_speed, sway_speed + rep_sway))
        final_depth_rate = max(-self.max_depth_rate, min(self.max_depth_rate, depth_rate_clamped + rep_depth_rate))

        # Build ROS 2 Twist Command with finite safety guard
        cmd = Twist()
        if all(math.isfinite(v) for v in (final_surge, final_sway, final_depth_rate, yaw_rate_clamped)):
            cmd.linear.x = final_surge
            cmd.linear.y = final_sway
            cmd.linear.z = final_depth_rate
            cmd.angular.x = 0.0
            cmd.angular.y = 0.0
            cmd.angular.z = yaw_rate_clamped
            self.last_speed = fwd_speed
            self.last_sway_speed = sway_speed
            self.last_depth_rate = depth_rate_clamped
            self.last_yaw_rate = yaw_rate_clamped
        else:
            self.get_logger().error('⚠️ [SAFETY] Non-finite twist computed; zeroing /cmd_vel output.')
            final_surge = 0.0
            yaw_rate_clamped = 0.0
            sway_speed = 0.0

        self.cmd_pub.publish(cmd)

        self.publish_telemetry(final_surge, yaw_rate_clamped, heading_err, kinematic_target, sway_speed)

    def _compute_model_based_twist(
        self,
        dt: float,
        kinematic_target: float,
        best_proj,
        can_correct_sway: bool,
        eff_max_speed: float,
    ):
        """
        Adapter between ROS 2 Gazebo (ENU/FLU) and validated 6-DOF Fossen MIMO controllers (NED/FRD):
        - 'LQRI'    -> 18-state LQRIController (CARE optimal feedback + integral anti-windup)
        - 'FF_LQRI' -> ProposedFFLQRIController (Fossen inverse dynamics tau_FF + 18-state LQR-I)
        """
        ctrl = self._ff_lqri_ctrl if self.controller_type == 'FF_LQRI' else self._lqri_ctrl
        if ctrl is None or self._fossen_plant is None:
            return 0.0, 0.0, 0.0, 0.0
        ctrl.dt = float(dt)

        # 1. Measured state in NED / FRD
        psi_ned = ((math.radians(self.cur_heading) + math.pi) % (2.0 * math.pi)) - math.pi
        eta = np.array([
            float(self.cur_y),          # North (m)
            float(self.cur_x),          # East (m)
            float(self.cur_depth),      # Down (m)
            float(self.cur_roll),       # phi (rad)
            float(-self.cur_pitch),     # theta FRD (rad)
            float(psi_ned),             # psi NED (rad)
        ], dtype=float)

        has_direct_yaw_rate = getattr(self, 'imu_received', False) or (
            hasattr(self, '_last_gz_odom_time') and (time.monotonic() - self._last_gz_odom_time < 0.5)
        )
        wz_flu = self.filtered_yaw_rate if has_direct_yaw_rate else getattr(self, 'filtered_heading_rate', 0.0)
        nu = np.array([
            float(self.cur_speed),                  # u surge (m/s)
            float(-getattr(self, 'cur_sway_speed', 0.0)),  # v sway FRD (+starboard)
            float(self.filtered_depth_rate),        # w heave FRD (+down)
            0.0,
            0.0,
            float(-wz_flu),                         # r yaw rate FRD (+CW)
        ], dtype=float)

        # 2. Desired reference state in NED / FRD
        psi_d = ((math.radians(self.des_heading) + math.pi) % (2.0 * math.pi)) - math.pi
        carrot_dist = 0.65 * kinematic_target
        if can_correct_sway:
            east_d = float(best_proj[0]) + carrot_dist * math.sin(psi_d)
            north_d = float(best_proj[1]) + carrot_dist * math.cos(psi_d)
        else:
            east_d = float(self.cur_x) + carrot_dist * math.sin(psi_d)
            north_d = float(self.cur_y) + carrot_dist * math.cos(psi_d)

        eta_d = np.array([north_d, east_d, float(self.des_depth), 0.0, 0.0, psi_d], dtype=float)
        nu_d = np.array([float(kinematic_target), 0.0, 0.0, 0.0, 0.0, 0.0], dtype=float)
        u_acc_d = max(-0.5, min(0.5, (kinematic_target - getattr(self, '_prev_kinematic_target', 0.0)) / max(0.02, dt)))
        nu_dot_d = np.array([u_acc_d, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=float)

        # 3. Freeze/decay horizontal & yaw integral memory during obstacle avoidance detours
        #    so accumulated survey-line integral pull never fights BHV_AvoidObstacleV24 or APF!
        avoiding_now = bool(getattr(self, 'is_actively_evading', False) or (not can_correct_sway))
        saved_z_horiz = None
        if avoiding_now and hasattr(ctrl, 'z'):
            ctrl.z[0] *= 0.50
            ctrl.z[1] *= 0.50
            ctrl.z[5] *= 0.70
            saved_z_horiz = ctrl.z[[0, 1, 5]].copy()

        # 4. Compute 6-DOF FRD body wrench tau_cmd = [X, Y, Z, K, M, N]^T
        tau_cmd, _tau_raw, _info = ctrl.compute(eta_d, nu_d, nu_dot_d, eta, nu, self._fossen_plant)

        if saved_z_horiz is not None and hasattr(ctrl, 'z'):
            ctrl.z[0] = saved_z_horiz[0]
            ctrl.z[1] = saved_z_horiz[1]
            ctrl.z[5] = saved_z_horiz[2]

        # Actuator saturation bounds (BlueROV2 Heavy 8x T200 physical envelope) + back-calculation anti-windup
        tau_bounds = np.array([113.1, 113.1, 160.0, 34.9, 19.2, 30.2], dtype=float)
        tau_sat = np.clip(tau_cmd, -tau_bounds, tau_bounds)
        self._last_tau_sat_ratio = float(min(1.0, np.max(np.abs(tau_cmd) / tau_bounds)))
        self._last_aw_active = bool((not avoiding_now) and np.any(np.abs(tau_cmd - tau_sat) > 1e-3))
        if not avoiding_now:
            ctrl.update_anti_windup(tau_sat, tau_cmd)

        # 5. Map net wrench to FLU setpoints using reference damping, not measured velocity.
        tau_net_z = float(tau_sat[2]) + float(self._fossen_plant.W - self._fossen_plant.B)
        d_ref = np.diag(self._fossen_plant.damping(nu_d))
        d_x_ref = max(14.0, float(d_ref[0]))
        d_y_ref = max(20.0, float(d_ref[1]))
        d_z_ref = max(22.0, float(d_ref[2]))
        d_r_ref = max(3.0, float(d_ref[5]))

        u_raw = 0.0 if kinematic_target < 0.01 else max(
            0.0, min(max(eff_max_speed * 1.25, 0.55), float(tau_sat[0]) / (d_x_ref * 4.5))
        )
        max_u_delta = max(getattr(self, 'max_speed_accel', 0.30), 0.45) * dt
        u_cmd = max(self.last_speed - max_u_delta, min(self.last_speed + max_u_delta, u_raw))

        v_raw = -float(tau_sat[1]) / (d_y_ref * 5.0) if can_correct_sway else 0.0
        v_raw = max(-self.max_sway_speed, min(self.max_sway_speed, v_raw))
        max_v_delta = 1.20 * dt
        v_cmd_flu = max(self.last_sway_speed - max_v_delta, min(self.last_sway_speed + max_v_delta, v_raw))

        vz_raw = -tau_net_z / (d_z_ref * 3.5)
        vz_raw = max(-self.max_depth_rate, min(self.max_depth_rate, vz_raw))
        max_vz_delta = self.max_depth_accel * dt
        vz_cmd_flu = max(self.last_depth_rate - max_vz_delta, min(self.last_depth_rate + max_vz_delta, vz_raw))

        wz_cmd_flu = -float(tau_sat[5]) / (d_r_ref * 4.0)
        wz_cmd_flu = max(-self.max_yaw_rate, min(self.max_yaw_rate, wz_cmd_flu))
        max_yaw_delta = self.max_yaw_accel * dt
        wz_cmd_flu = max(self.last_yaw_rate - max_yaw_delta, min(self.last_yaw_rate + max_yaw_delta, wz_cmd_flu))

        return u_cmd, v_cmd_flu, vz_cmd_flu, wz_cmd_flu

    # =========================================================================
    # [3D DIVE-UNDER & GAZEBO 3D SPATIAL CLEARANCE EVALUATOR]
    # =========================================================================
    def _update_dive_under_state_machine(self):
        """
        [DYNAMIC 3D PERCEPTION & CLEARANCE EVALUATOR]
        Replaces hardcoded corridor boxes with real-time 3D bounding geometry from Gazebo.
        1. OVER-PASS: If obstacle is deeper than ROV (e.g. research_submarine at depth 4.8m,
           giant_blue_whale at depth 4.5m), commands cruise depth 2.00m (+2.24m clearance)
           and bypasses 2D avoidance so ROV glides smoothly ABOVE the hull.
        2. UNDER-PASS: If obstacle is shallow and seabed gap >= 2.95m, plunges safely beneath it.
        3. LATERAL-BYPASS: If vertical clearance is constrained, swerves smoothly around perimeter.
        4. Injects 3D APF repulsion to guarantee zero wedging or physical hull contact.
        """
        rov_pos = (self.cur_x, self.cur_y, -self.cur_depth)
        if self.enable_dive_under or self.avoidance_enabled:
            decision = self.obstacle_mgr.evaluate_3d_clearance(
                rov_pos=rov_pos,
                cruise_depth=3.00,
                enable_dive_under=self.enable_dive_under,
                lookahead_distance=14.0,
            )
        else:
            decision = ClearanceDecision(mode="CLEAR", target_depth=3.00)

        self.dive_under_decision = decision
        self.dive_under_status = decision.mode
        self.dive_under_status_text = decision.status_text
        self.dive_under_obstacle_name = decision.active_obstacle
        self.dive_under_clearance = decision.min_distance
        self.dive_under_target_depth = decision.target_depth

        step_depth_locked = hasattr(self, 'step_depth_active') and (time.monotonic() <= self.step_depth_active)
        if self.enable_dive_under and not step_depth_locked:
            prev_des = getattr(self, 'des_depth', 3.0)
            self.des_depth = decision.target_depth
            if abs(self.des_depth - prev_des) > 0.3:
                self.depth_err_integral = 0.0

        t_now = pymoos.time() if self.moos_connected else time.time()
        if self.moos_connected:
            if decision.mode in ("OVER_PASS", "UNDER_PASS", "UNDER_PASS_DIVING"):
                self.moos.notify('DIVE_UNDER_ACTIVE', 'true', t_now)
                self.moos.notify('AVOID', 'false', t_now)
                self.moos.notify('OBSTACLE_ALERT', 'name=avdobs24_Paus_Biru#action=delete', t_now)
                self.moos.notify('OBSTACLE_ALERT', 'name=avdobs24_Kapal_Selam#action=delete', t_now)
                self.moos.notify('CONST_DEPTH_UPDATES', f"depth={decision.target_depth:.2f}", t_now)
                self.moos.notify('DIVE_UNDER_STATUS', f"{decision.mode} ({decision.active_obstacle})", t_now)
                self.moos.notify('DIVE_UNDER_CLEARANCE', f"{decision.min_distance:.2f}", t_now)
                self.moos.notify('DIVE_UNDER_TARGET_DEPTH', f"{decision.target_depth:.2f}", t_now)
            elif decision.mode == "LATERAL_BYPASS":
                self.moos.notify('DIVE_UNDER_ACTIVE', 'false', t_now)
                self.moos.notify('AVOID', 'true', t_now)
                self.moos.notify('DIVE_UNDER_STATUS', f"LATERAL_BYPASS ({decision.active_obstacle})", t_now)
            else:
                self.moos.notify('DIVE_UNDER_ACTIVE', 'false', t_now)
                if not getattr(self, 'enable_dive_under', False) and getattr(self, 'avoidance_enabled', False):
                    self.moos.notify('AVOID', 'true', t_now)
                else:
                    self.moos.notify('AVOID', 'false', t_now)
                self.moos.notify('CONST_DEPTH_UPDATES', 'depth=3.00', t_now)
                self.moos.notify('DIVE_UNDER_STATUS', "IDLE", t_now)
                self.moos.notify('DIVE_UNDER_TARGET_DEPTH', "3.00", t_now)

        # Publish commanded des_depth to /control/target_depth without triggering self-echo step lock
        if hasattr(self, 'target_depth_pub') and self.des_depth > 0.05:
            dp_msg = Float64()
            dp_msg.data = float(max(0.50, min(8.50, self.des_depth)))
            self._last_pub_target_depth = dp_msg.data
            self._last_pub_target_depth_time = time.monotonic()
            self.target_depth_pub.publish(dp_msg)

    def publish_telemetry(self, fwd_speed=0.0, yaw_rate_clamped=0.0, heading_err=0.0, kinematic_target=0.0, sway_cmd=0.0):
        """Publish rich telemetry for web dashboard / PID tuner across all modes."""
        import json
        now = time.monotonic()
        last_m = getattr(self, '_last_received_mode', '')

        if getattr(self, 'hold_3d_mode', False) or last_m in ('3D_HOLD', 'HOLD_3D', 'POS_HOLD'):
            active_mode_str = "3D HOLD"
        elif getattr(self, 'goto_active', False):
            active_mode_str = "GOTO WAYPOINT"
        elif self.autonomous_mode or last_m in ('FAST', 'AUTONOMOUS', 'AUTO_PRESISI', 'PRECISION'):
            if self.fast_auto_mode or last_m == 'FAST':
                active_mode_str = "AUTONOMOUS FAST"
            else:
                active_mode_str = "AUTONOMOUS PRESISI"
        else:
            active_mode_str = "MANUAL"

        if getattr(self, 'enable_dive_under', False):
            du_text = getattr(self, 'dive_under_status_text', f"CLEAR — Survey Depth 3.0m | Target: {self.des_depth:.2f}m")
        else:
            du_text = "2D AVOIDANCE (Standard)"

        telemetry_data = {
            'time': now,
            'mode': active_mode_str,
            'controller_type': getattr(self, 'controller_type', 'PID'),
            'estop_active': bool(getattr(self, 'estop_active', False)),
            'aw_active': bool(getattr(self, '_last_aw_active', False)),
            'tau_sat_ratio': round(float(getattr(self, '_last_tau_sat_ratio', 0.0)), 3),
            'sadeng_active': bool(getattr(self, 'sadeng_current_active', False)),
            'autonomous': self.autonomous_mode,
            'fast_auto_mode': self.fast_auto_mode,
            'avoidance_enabled': self.avoidance_enabled,
            'ardusub_mode': getattr(self, 'ardusub_mode', 'MANUAL'),
            'armed': bool(getattr(self, 'is_armed', False)),
            'x': round(self.cur_x, 3),
            'y': round(self.cur_y, 3),
            'depth': round(self.cur_depth, 3),
            'des_depth': round(self.des_depth, 3),
            'heading': round(self.cur_heading, 1),
            'des_heading': round(self.des_heading, 1),
            'roll': round(math.degrees(self.cur_roll), 1),
            'pitch': round(math.degrees(self.cur_pitch), 1),
            'yaw': round(self.cur_heading, 1),
            'heading_err': round(heading_err, 2),
            'cte': round(getattr(self, 'cross_track_error', 0.0), 3),
            'speed': round(self.cur_speed, 2),
            'sway_speed': round(getattr(self, 'cur_sway_speed', 0.0), 2),
            'fwd_cmd': round(fwd_speed, 2),
            'sway_cmd': round(sway_cmd, 2),
            'yaw_rate_cmd': round(yaw_rate_clamped, 3),
            'kp_yaw': round(self.kp_yaw, 2),
            'ki_yaw': round(self.ki_yaw, 3),
            'kd_yaw': round(self.kd_yaw, 2),
            'kp_speed': round(self.kp_speed, 2),
            'ki_speed': round(self.ki_speed, 3),
            'kd_speed': round(self.kd_speed, 2),
            'kp_sway': round(self.kp_sway, 2),
            'ki_sway': round(self.ki_sway, 3),
            'kd_sway': round(self.kd_sway, 2),
            'max_speed': round(self.max_speed, 2),
            'kinematic_target': round(kinematic_target, 2),
            'moos_connected': bool(getattr(self, 'moos_connected', False)),
            'last_moos_mail_time': round(getattr(self, 'last_moos_mail_time', 0.0), 3),
            'ivphelm_state': getattr(self, 'helm_state', 'STANDBY'),
            # [NEW FEATURE: 3D DIVE-UNDER] Telemetry parameters
            'enable_dive_under': bool(getattr(self, 'enable_dive_under', False)),
            'dive_under_status': getattr(self, 'dive_under_status', 'IDLE'),
            'dive_under_status_text': du_text,
            'dive_under_clearance': round(float(getattr(self, 'dive_under_clearance', 0.0)), 2),
            'dive_under_target_depth': round(float(getattr(self, 'dive_under_target_depth', 2.0)), 2),
            'dive_under_obs_name': getattr(self, 'dive_under_obstacle_name', ''),
            'sub_x': 8.0,
            'sub_y': -8.0,
            'sub_depth': 3.00,
            'sub_yaw': 3.14159,
            'whale_x': round(float(getattr(self, 'whale_x', 16.0)), 2),
            'whale_y': round(float(getattr(self, 'whale_y', 0.0)), 2),
            'whale_z': round(float(getattr(self, 'whale_z', -3.0)), 2),
            'whale_yaw': round(float(getattr(self, 'whale_yaw', 3.14159)), 2),
            'dummy_obstacles': [
                {'x': d['x'], 'y': d['y'], 'label': k}
                for k, d in getattr(self, 'dummy_obstacles', {}).items()
            ],
            'seabed_depth': round(float(getattr(self, 'mbes_seabed_depth', 8.0)), 2)
        }
        status_msg = String()
        status_msg.data = json.dumps(telemetry_data)
        self.telemetry_pub.publish(status_msg)


    def destroy_node(self):
        try:
            if hasattr(self, 'moos') and self.moos is not None:
                self.moos.close(True)
        except Exception:
            pass
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = Ros2MoosBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()