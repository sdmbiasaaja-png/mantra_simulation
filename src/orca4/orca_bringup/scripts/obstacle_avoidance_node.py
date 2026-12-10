#!/usr/bin/env python3
"""
MANTRA ROV - Reactive Waypoint Obstacle Avoidance Node (ROS 2 Humble)
Integrates Ping360 Sonar, Autonomous Waypoint Tracking, and Joystick D-Pad.

Behavior:
1. MANUAL Mode: Avoidance remains completely standby. Pilot has 100% full, uninterrupted control.
2. AUTONOMOUS Mode:
   - Clear path: Waypoint navigation commands flow directly to the vehicle (direct path to waypoint).
   - Obstacle detected ahead (< d_safe): Reactive APF steers around the obstacle while maintaining
     continuous forward progress towards the target waypoint.
   - Cleared obstacle: Avoidance seamlessly hands heading back to the mission waypoint planner.
"""

import math
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import Joy, LaserScan
from geometry_msgs.msg import PoseStamped
from mavros_msgs.msg import OverrideRCIn, State, StatusText
from std_msgs.msg import Bool, String


class MantraObstacleAvoidance(Node):
    def __init__(self):
        super().__init__('mantra_obstacle_avoidance')

        # Parameters - Tuned for smooth semi-circular trajectory avoidance, zero collisions, and depth awareness
        self.declare_parameter('enabled', True)
        self.declare_parameter('d_safe', 8.0)              # Expanded alert trigger distance (meters)
        self.declare_parameter('d_critical', 1.5)          # Critical distance threshold (meters)
        self.declare_parameter('y_corridor', 1.8)          # Focused lateral collision corridor (meters)
        self.declare_parameter('safe_radius_same_z', 3.2)  # Enforced min safe radius at same Z-depth (meters)
        self.declare_parameter('safe_radius_diff_z', 2.0)  # Safe radius when vertical clearance exists (meters)
        self.declare_parameter('z_collision_thresh', 1.8)  # Z-depth collision layer threshold (meters)
        self.declare_parameter('max_yaw_effort', 0.35)     # Max yaw deflection effort
        self.declare_parameter('max_sway_effort', 0.60)    # Lateral sway thrust effort (~200 PWM)
        self.declare_parameter('evasion_hold_sec', 1.5)    # Smooth clearance release duration
        self.declare_parameter('smoothing_alpha', 0.30)    # Butter-smooth low-pass filter
        self.declare_parameter('dpad_axis_idx', 6)         # D-Pad Horizontal (Axis 6)
        self.declare_parameter('min_valid_range', 0.35)    # Blind zone / ROV frame rejection (meters)
        self.declare_parameter('enable_dive_under', False) # Yield to 3D Dive-Under only when explicitly active

        self.avoidance_enabled = self.get_parameter('enabled').value
        self.last_dpad_val = 0.0
        self.is_armed = False
        self.is_connected = False
        self.is_autonomous = False

        self.latest_scan = None
        self.last_scan_time = None
        self.latest_autonomous_rc = None
        self.last_autonomous_rc_time = None
        
        # Evasion state machine & anti-chatter hysteresis
        self.is_evading = False
        self.locked_evade_side = 1.0  # +1.0 = Starboard (Right), -1.0 = Port (Left)
        self.clearance_timer = 0.0
        self.smoothed_yaw = 1500.0
        self.smoothed_sway = 1500.0
        self.smoothed_surge = 1600.0
        self.last_loop_time = None

        # Semi-circular trajectory & depth-aware tracking state
        self.obs_world_x = 0.0
        self.obs_world_y = 0.0
        self.obs_world_z = -5.0
        self.is_same_depth = True
        self.initial_obs_phi = 0.0

        # Subscribers
        self.sub_joy = self.create_subscription(
            Joy, '/joy', self.joy_callback, 10)
        self.sub_scan = self.create_subscription(
            LaserScan, '/sonar/scan', self.scan_callback, 10)
        self.sub_state = self.create_subscription(
            State, '/mavros/state', self.state_callback, 10)
        self.sub_mode = self.create_subscription(
            String, '/control/mode', self.mode_callback, 10)
        self.sub_auto_rc = self.create_subscription(
            OverrideRCIn, '/control/autonomous/rc_override', self.auto_rc_callback, 10)
        qos_best_effort = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=10
        )
        self.sub_pose = self.create_subscription(
            PoseStamped, '/mavros/local_position/pose', self.pose_callback, qos_best_effort)
        self.sub_whale = self.create_subscription(
            PoseStamped, '/whale/pose', self.whale_callback, 10)
        self.current_x = 0.0
        self.current_y = 0.0
        self.current_z = -5.0  # Default operating depth (meters)
        self.current_yaw = 0.0
        self.whale_pos = None
        self.last_whale_time = None
        self.enable_dive_under = bool(self.get_parameter('enable_dive_under').value)

        # Subscription for 3D dive-under mode coordination
        self.sub_dive_under = self.create_subscription(
            Bool, '/control/enable_dive_under', self.dive_under_cb, 10)

        # Publishers
        self.pub_rc = self.create_publisher(
            OverrideRCIn, '/control/avoidance/rc_override', 10)
        self.pub_status = self.create_publisher(
            Bool, '/control/avoidance_enabled', 10)
        self.pub_info = self.create_publisher(
            String, '/control/avoidance_info', 10)
        self.pub_qgc_statustext = self.create_publisher(
            StatusText, '/mavros/statustext/send', 10)
        self.last_qgc_warn_time = None

        # Timer: 20 Hz
        self.timer = self.create_timer(0.05, self.control_loop)
        self.get_logger().info(
            f"MANTRA ROV Reactive Waypoint Obstacle Avoidance Started. Avoidance: {'ACTIVE' if self.avoidance_enabled else 'STANDBY'}")

    def state_callback(self, msg: State):
        self.is_armed = msg.armed
        self.is_connected = msg.connected

    def mode_callback(self, msg: String):
        # Active in AUTONOMOUS, FAST, PRECISION, and AVOIDANCE modes
        m = msg.data.upper().strip()
        self.is_autonomous = any(k in m for k in ('AUTO', 'FAST', 'PRECIS', 'AVOID'))

    def auto_rc_callback(self, msg: OverrideRCIn):
        self.latest_autonomous_rc = msg
        self.last_autonomous_rc_time = self.get_clock().now()

    def whale_callback(self, msg: PoseStamped):
        wx, wy, wz = float(msg.pose.position.x), float(msg.pose.position.y), float(msg.pose.position.z)
        if not all(math.isfinite(v) for v in (wx, wy, wz)):
            return
        self.whale_pos = (wx, wy, wz)
        self.last_whale_time = self.get_clock().now()

    def dive_under_cb(self, msg: Bool):
        self.enable_dive_under = bool(msg.data)

    def pose_callback(self, msg: PoseStamped):
        # MAVROS local position Z: underwater is negative (e.g., -5.0m is 5m deep)
        px, py, pz = float(msg.pose.position.x), float(msg.pose.position.y), float(msg.pose.position.z)
        qx, qy, qz, qw = float(msg.pose.orientation.x), float(msg.pose.orientation.y), float(msg.pose.orientation.z), float(msg.pose.orientation.w)
        if not all(math.isfinite(v) for v in (px, py, pz, qx, qy, qz, qw)):
            return
        self.current_x = px
        self.current_y = py
        self.current_z = pz
        siny_cosp = 2.0 * (qw * qz + qx * qy)
        cosy_cosp = 1.0 - 2.0 * (qy * qy + qz * qz)
        self.current_yaw = math.atan2(siny_cosp, cosy_cosp)

    def joy_callback(self, msg: Joy):
        axis_idx = self.get_parameter('dpad_axis_idx').value
        current_dpad = 0.0
        if 0 <= axis_idx < len(msg.axes):
            raw_dpad = float(msg.axes[axis_idx])
            current_dpad = raw_dpad if math.isfinite(raw_dpad) else 0.0

        dpad_btn_pressed = False
        if len(msg.buttons) > 14 and (msg.buttons[13] == 1 or msg.buttons[14] == 1):
            dpad_btn_pressed = True

        triggered = (abs(current_dpad) > 0.7 and abs(self.last_dpad_val) < 0.3) or dpad_btn_pressed
        if triggered:
            self.avoidance_enabled = not self.avoidance_enabled
            status_str = "AKTIF (ENABLED)" if self.avoidance_enabled else "NONAKTIF (STANDBY)"
            self.get_logger().warn(f"🕹️ [JOYSTICK D-PAD] Mode Obstacle Avoidance: {status_str}")

            b_msg = Bool()
            b_msg.data = self.avoidance_enabled
            self.pub_status.publish(b_msg)

        self.last_dpad_val = current_dpad

    def scan_callback(self, msg: LaserScan):
        self.latest_scan = msg
        self.last_scan_time = self.get_clock().now()

    def control_loop(self):
        # 1. STANDBY when 3D Dive-Under is active (yielding to vertical dive-under)
        if getattr(self, 'enable_dive_under', True):
            self.publish_info("STANDBY: 3D Acoustic Dive-Under Active (Yielding 2D)")
            return

        # 2. STANDBY when Avoidance disabled, Disarmed, or in MANUAL flight
        if not self.avoidance_enabled or not self.is_armed or not self.is_connected:
            self.publish_info("STANDBY: Vehicle not ready or Avoidance disabled")
            return

        # 3. In MANUAL mode, pilot has full control. Do NOT interfere or drift.
        if not self.is_autonomous:
            self.publish_info("STANDBY: Manual flight (Pilot in control)")
            return

        # 3. Check sensor / target data availability
        has_sonar = (self.latest_scan is not None and self.last_scan_time is not None and 
                     (self.get_clock().now() - self.last_scan_time).nanoseconds / 1e9 <= 1.5)
        has_whale = (self.whale_pos is not None and self.last_whale_time is not None and 
                     (self.get_clock().now() - self.last_whale_time).nanoseconds / 1e9 <= 2.5)

        if not has_sonar and not has_whale:
            self.publish_info("STANDBY: Awaiting sonar or obstacle target data")
            return

        # Compute loop dt
        now_time = self.get_clock().now()
        if self.last_loop_time is None:
            dt = 0.05
        else:
            dt = (now_time - self.last_loop_time).nanoseconds / 1e9
            dt = max(0.01, min(0.2, dt))
        self.last_loop_time = now_time

        scan = self.latest_scan if has_sonar else None
        d_safe = float(self.get_parameter('d_safe').value)
        d_crit = float(self.get_parameter('d_critical').value)
        y_corridor = float(self.get_parameter('y_corridor').value)
        min_valid = float(self.get_parameter('min_valid_range').value)
        evasion_hold_sec = float(self.get_parameter('evasion_hold_sec').value)
        max_yaw = float(self.get_parameter('max_yaw_effort').value)
        max_sway = float(self.get_parameter('max_sway_effort').value)
        safe_r_same_z = float(self.get_parameter('safe_radius_same_z').value)
        safe_r_diff_z = float(self.get_parameter('safe_radius_diff_z').value)
        z_thresh = float(self.get_parameter('z_collision_thresh').value)

        # Baseline autonomous cruise inputs
        base_yaw = 1500
        base_surge = 1600
        base_depth = 1500
        if self.latest_autonomous_rc is not None and len(self.latest_autonomous_rc.channels) > 4:
            auto_yaw = self.latest_autonomous_rc.channels[3]
            if 1100 <= auto_yaw <= 1900:
                base_yaw = auto_yaw
            auto_fwd = self.latest_autonomous_rc.channels[4]
            if 1100 <= auto_fwd <= 1900:
                base_surge = auto_fwd
            auto_depth = self.latest_autonomous_rc.channels[2]
            if 1100 <= auto_depth <= 1900:
                base_depth = auto_depth

        min_front_dist = float('inf')
        min_flank_dist = float('inf')
        tot_front_weight = 0.0
        tot_front_x = 0.0
        tot_front_y = 0.0
        has_flank_obstacle = False
        obs_detected_z = self.current_z

        if has_sonar and scan is not None:
            for i, r in enumerate(scan.ranges):
                if math.isinf(r) or math.isnan(r) or r < min_valid or r > d_safe:
                    continue

                angle = scan.angle_min + i * scan.angle_increment
                x_b = r * math.cos(angle)
                y_b = r * math.sin(angle)

                # 1. Front collision corridor:
                # Must be ahead in forward sector (x_b > 0.35m, |angle| < 0.95 rad (~55 deg), and within y_corridor)
                if x_b > 0.35 and abs(angle) < 0.95 and abs(y_b) < y_corridor:
                    if r < min_front_dist:
                        min_front_dist = r
                    weight = max(0.01, (d_safe - r))
                    tot_front_weight += weight
                    tot_front_x += weight * x_b
                    tot_front_y += weight * y_b

                # 2. Flank obstacle monitoring (alongside vehicle: -0.8m <= x_b <= 1.2m and within 1.5m)
                if -0.8 <= x_b <= 1.2 and abs(y_b) < 1.5:
                    if r < min_flank_dist:
                        min_flank_dist = r
                    if r < 1.2:
                        has_flank_obstacle = True

        # 3. Dynamic Moving Whale Proximity & 3D Interception Safeguard
        if self.whale_pos is not None and self.last_whale_time is not None:
            w_age = (self.get_clock().now() - self.last_whale_time).nanoseconds / 1e9
            if w_age < 1.5:
                wx, wy, wz = self.whale_pos
                dx = wx - self.current_x
                dy = wy - self.current_y
                dist_2d = math.hypot(dx, dy)
                dz = abs(wz - self.current_z)
                if dist_2d < (d_safe + 4.0):
                    cos_psi = math.cos(self.current_yaw)
                    sin_psi = math.sin(self.current_yaw)
                    w_xb = dx * cos_psi + dy * sin_psi
                    w_yb = -dx * sin_psi + dy * cos_psi
                    w_dist_hull = max(0.2, dist_2d - 1.8)

                    if w_xb > 0.4 and abs(w_yb) < (y_corridor + 2.5) and w_dist_hull <= d_safe:
                        if w_dist_hull < min_front_dist:
                            min_front_dist = w_dist_hull
                        w_weight = max(0.01, (d_safe - w_dist_hull)) * 3.0
                        tot_front_weight += w_weight
                        tot_front_x += w_weight * w_xb
                        tot_front_y += w_weight * w_yb
                        obs_detected_z = wz

                    if abs(w_xb) < 3.2 and abs(w_yb) < 3.2 and w_dist_hull < 2.8:
                        has_flank_obstacle = True
                        if w_dist_hull < min_flank_dist:
                            min_flank_dist = w_dist_hull

        # Depth-Aware Evaluation: Check if ROV is at exact same depth as obstacle
        delta_z = abs(self.current_z - obs_detected_z)
        is_same_depth = (delta_z <= z_thresh)
        safe_contour_radius = safe_r_same_z if is_same_depth else safe_r_diff_z

        if min_front_dist <= d_safe:
            # 4. ACTIVE SEMI-CIRCULAR GLIDE EVASION:
            # Generate mathematically smooth semi-circular trajectory around obstacle perimeter
            if tot_front_weight > 0.0:
                cb_x = tot_front_x / tot_front_weight
                cb_y = tot_front_y / tot_front_weight
            else:
                cb_x = min_front_dist
                cb_y = 0.0

            cos_psi = math.cos(self.current_yaw)
            sin_psi = math.sin(self.current_yaw)
            curr_obs_x = self.current_x + (cb_x * cos_psi - cb_y * sin_psi)
            curr_obs_y = self.current_y + (cb_x * sin_psi + cb_y * cos_psi)

            if not self.is_evading:
                self.is_evading = True
                self.obs_world_x = curr_obs_x
                self.obs_world_y = curr_obs_y
                self.obs_world_z = obs_detected_z
                self.is_same_depth = is_same_depth

                # Determine and lock bypass side:
                if cb_y > 0.03:
                    self.locked_evade_side = 1.0   # Obstacle on port -> Evade starboard (+1)
                elif cb_y < -0.03:
                    self.locked_evade_side = -1.0  # Obstacle on starboard -> Evade port (-1)
                else:
                    self.locked_evade_side = 1.0   # Head-on -> COLREGs Rule 14 Starboard (+1)

                dx_init = self.current_x - self.obs_world_x
                dy_init = self.current_y - self.obs_world_y
                self.initial_obs_phi = math.atan2(dy_init, dx_init)
                depth_msg = "SAME-DEPTH CRITICAL (Enforcing 3.2m Lateral Buffer)" if is_same_depth else "VERTICAL SEPARATION (Safe Clearance)"
                self.get_logger().info(f"🔄 [SEMI-CIRCLE AVOIDANCE] Initiating Smooth Arc around ({self.obs_world_x:.1f}, {self.obs_world_y:.1f}) [{depth_msg}]")

            # Continuously update obstacle center with low-pass filtering
            self.obs_world_x = 0.15 * curr_obs_x + 0.85 * self.obs_world_x
            self.obs_world_y = 0.15 * curr_obs_y + 0.85 * self.obs_world_y

            # Semi-Circle Geometry (Pure Pursuit / Tangential Field):
            s = self.locked_evade_side
            rel_x = self.current_x - self.obs_world_x
            rel_y = self.current_y - self.obs_world_y
            curr_r = math.hypot(rel_x, rel_y)
            phi = math.atan2(rel_y, rel_x)

            # 1. Tangential unit vector around semi-circle perimeter
            # s = +1 (Starboard/CW): (sin phi, -cos phi)
            # s = -1 (Port/CCW): (-sin phi, cos phi)
            tx = s * math.sin(phi)
            ty = -s * math.cos(phi)

            # 2. Radial correction vector pointing away from obstacle center
            rx = math.cos(phi) if curr_r > 0.01 else 1.0
            ry = math.sin(phi) if curr_r > 0.01 else 0.0

            # Radial boundary error: pushes outward if r < safe_contour_radius, pulls in if r > safe_contour_radius
            rad_err = (safe_contour_radius - curr_r) / max(0.5, safe_contour_radius)
            k_rad = 0.80

            # Blended desired heading vector
            v_des_x = tx + k_rad * rad_err * rx
            v_des_y = ty + k_rad * rad_err * ry
            des_heading = math.atan2(v_des_y, v_des_x)

            # Smooth heading error wrapped to [-pi, pi]
            heading_err = math.atan2(math.sin(des_heading - self.current_yaw), math.cos(des_heading - self.current_yaw))

            # Threat scaling [0.0, 1.0]
            threat = max(0.0, min(1.0, (d_safe - min_front_dist) / max(0.1, d_safe - d_crit)))

            # Pure Pursuit smooth proportional steering
            yaw_gain = 1.45
            yaw_effort = max(-1.0, min(1.0, yaw_gain * heading_err))
            yaw_offset = 135.0 * yaw_effort

            # Minimal lateral assist (eliminates crabbing/nyamping, pure smooth forward gliding)
            sway_offset = s * 16.0

            # Smooth continuous surge progress along the arc
            target_surge = max(1550.0, float(base_surge) - 15.0 * threat)
            target_sway = 1500.0 + sway_offset
            target_yaw = 1500.0 + yaw_offset

            # In ArduSub, if obstacle is on port, steer right (target_yaw > 1500)
            if s > 0:
                target_yaw = max(1515.0, target_yaw)
            else:
                target_yaw = min(1485.0, target_yaw)

            self.clearance_timer = evasion_hold_sec
            min_dist = min_front_dist

        elif self.is_evading and has_flank_obstacle:
            # 5. FLANK PASSING PHASE:
            # Maintain smooth contour tangential heading around obstacle perimeter (NO sudden yaw reset or crabbing!)
            self.clearance_timer = evasion_hold_sec
            rel_x = self.current_x - self.obs_world_x
            rel_y = self.current_y - self.obs_world_y
            phi = math.atan2(rel_y, rel_x)
            s = self.locked_evade_side
            tx = s * math.sin(phi)
            ty = -s * math.cos(phi)
            des_heading = math.atan2(ty, tx)
            heading_err = math.atan2(math.sin(des_heading - self.current_yaw), math.cos(des_heading - self.current_yaw))
            yaw_effort = max(-1.0, min(1.0, 1.25 * heading_err))
            target_yaw = 1500.0 + 110.0 * yaw_effort
            target_surge = float(base_surge)
            target_sway = 1500.0 + s * 12.0
            min_dist = min_flank_dist

        elif self.is_evading and self.clearance_timer > 0.0:
            # 6. POST-PASS SMOOTH BLEND PHASE:
            # Obstacle safely passed behind vehicle. Smoothly blend heading back onto mission waypoint line
            self.clearance_timer -= dt
            hold_ratio = max(0.0, min(1.0, self.clearance_timer / evasion_hold_sec))
            target_surge = float(base_surge)
            target_yaw = float(base_yaw) * (1.0 - hold_ratio) + self.smoothed_yaw * hold_ratio
            target_sway = 1500.0 + self.locked_evade_side * 8.0 * hold_ratio
            min_dist = min_flank_dist

        else:
            # 7. PATH FULLY CLEAR: Return control completely to autonomous waypoint follower
            if self.is_evading:
                self.get_logger().info("🟢 [SEMI-CIRCLE COMPLETE] Obstacle perimeter safely circumnavigated. Waypoint course resumed.")
                self.is_evading = False
                self.smoothed_yaw = float(base_yaw)
                self.smoothed_sway = 1500.0
                st = StatusText()
                st.severity = StatusText.NOTICE
                st.text = "[AVOID] Rintangan Terlewati -> Melanjutkan Waypoint"
                self.pub_qgc_statustext.publish(st)

            self.publish_info(f"CLEAR: Direct Waypoint Course (Min={min_front_dist:.1f}m)")
            return

        # Low-pass filter for buttery-smooth thruster transitions
        alpha = float(self.get_parameter('smoothing_alpha').value)
        self.smoothed_yaw = alpha * target_yaw + (1.0 - alpha) * self.smoothed_yaw
        self.smoothed_sway = alpha * target_sway + (1.0 - alpha) * self.smoothed_sway
        self.smoothed_surge = alpha * target_surge + (1.0 - alpha) * self.smoothed_surge

        yaw_pwm = int(round(self.smoothed_yaw))
        sway_pwm = int(round(self.smoothed_sway))
        surge_pwm = int(round(self.smoothed_surge))

        # Ground / Seafloor Proximity Safeguard (Seabed is at Z ~ -10m)
        depth_pwm = base_depth
        if self.current_z < -8.2:
            # Too close to seabed! Command ascent upward away from ground
            depth_pwm = max(1580, base_depth)

        # Build OverrideRCIn message
        rc_msg = OverrideRCIn()
        rc_msg.channels = [OverrideRCIn.CHAN_NOCHANGE] * 18
        rc_msg.channels[0] = 1500       # Pitch
        rc_msg.channels[1] = 1500       # Roll
        rc_msg.channels[2] = depth_pwm  # Safe depth (prevents seabed collision)
        rc_msg.channels[3] = yaw_pwm    # Steering evasion around obstacle
        rc_msg.channels[4] = surge_pwm  # Continuous forward progress to waypoint
        rc_msg.channels[5] = sway_pwm   # Lateral passing clearance

        self.pub_rc.publish(rc_msg)

        now_sec = now_time.nanoseconds / 1e9
        if (
            self.last_qgc_warn_time is None
            or (now_sec - self.last_qgc_warn_time) > 2.5
        ):
            self.last_qgc_warn_time = now_sec
            steer_dir = "KANAN" if self.locked_evade_side > 0 else "KIRI"
            st = StatusText()
            st.severity = StatusText.WARNING
            dist_str = f"{min_dist:.1f}m" if not math.isinf(min_dist) else "CLEAR"
            st.text = f"[AVOID] Rintangan {dist_str} -> Menghindar ke {steer_dir}"
            self.pub_qgc_statustext.publish(st)

        info_dist = f"{min_dist:.2f}m" if not math.isinf(min_dist) else "PASSING"
        info_text = f"AVOID: Dist={info_dist} | Side={'RIGHT' if self.locked_evade_side > 0 else 'LEFT'} | Yaw={yaw_pwm} | Sway={sway_pwm} | Fwd={surge_pwm}"
        self.publish_info(info_text)
        self.get_logger().info(
            f"🛡️ [AVOIDANCE ENGAGED] Dist={info_dist} -> Evade {'RIGHT' if self.locked_evade_side > 0 else 'LEFT'} (Yaw={yaw_pwm}, Sway={sway_pwm}) | Fwd={surge_pwm}",
            throttle_duration_sec=0.5
        )

    def publish_info(self, text: str):
        msg = String()
        msg.data = text
        self.pub_info.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = MantraObstacleAvoidance()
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
