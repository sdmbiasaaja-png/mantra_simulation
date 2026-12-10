#!/usr/bin/env python3

import math
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Joy
from mavros_msgs.msg import OverrideRCIn, State
from mavros_msgs.srv import CommandBool
from std_msgs.msg import String, Bool
from rcl_interfaces.srv import SetParameters
from rcl_interfaces.msg import Parameter, ParameterType


class RovJoystick(Node):
    def __init__(self):
        super().__init__('rov_joystick')
        self.declare_parameter('deadzone', 0.08)
        self.declare_parameter('input_timeout', 0.5)

        # Linux DualShock 4 axes: left XY = 0/1, triggers = 2/5, right XY = 3/4.
        self.declare_parameter('axis_throttle', 4)
        self.declare_parameter('axis_forward', 1)
        self.declare_parameter('axis_lateral', 0)
        self.declare_parameter('axis_yaw', 3)
        self.declare_parameter('invert_throttle', True)
        self.declare_parameter('invert_forward', True)
        self.declare_parameter('invert_lateral', False)
        self.declare_parameter('invert_yaw', False)

        self.declare_parameter('button_l1', 4)
        self.declare_parameter('button_r1', 5)
        self.declare_parameter('axis_l2', 2)
        self.declare_parameter('axis_r2', 5)
        self.declare_parameter('invert_roll', False)
        self.declare_parameter('invert_pitch', False)

        # Button Mode Mapping (DualShock 4 standard indices)
        self.declare_parameter('button_mode', 0)     # Cross / Silang (X) -> AUTO_PRESISI
        self.declare_parameter('button_fast', 1)     # Circle / Bulat (O) -> AUTO_FAST
        self.declare_parameter('button_hold', 2)     # Triangle / Segitiga (▲) -> HOLD
        self.declare_parameter('button_manual', 3)   # Square / Kotak (■) -> MANUAL

        self.declare_parameter('rc_center', 1500)
        self.declare_parameter('max_rc_pwm_offset', 400)

        self.last_joy = None
        self.last_joy_time = None
        self.last_buttons = []
        self.last_axes = []
        self.armed = False
        self.mode = 'MANUAL'
        self.current_roll = 0.0
        self._l2_calibrated = False
        self._r2_calibrated = False

        # ROS 2 Publishers
        self.publisher = self.create_publisher(
            OverrideRCIn, '/control/manual/rc_override', 10)
        self.mode_req_pub = self.create_publisher(
            String, '/control/mode_request', 10)
        self.avoidance_pub = self.create_publisher(
            Bool, '/control/avoidance_enabled', 10)
        self.avoidance_enabled = True

        # ROS 2 Subscriptions
        self.create_subscription(Joy, '/joy', self.joy_callback, 10)
        self.create_subscription(String, '/control/mode', self.mode_callback, 10)
        self.create_subscription(State, '/mavros/state', self.state_callback, 10)

        # ROS 2 Service Clients
        self.arm_client = self.create_client(CommandBool, '/mavros/cmd/arming')
        self.bridge_param_client = self.create_client(
            SetParameters, '/ros2_moos_bridge/set_parameters')

        # 20 Hz control loop
        self.timer = self.create_timer(0.05, self.publish_control)
        self.get_logger().info('🎮 RovJoystick Node initialized and ready.')

    def mode_callback(self, message: String):
        raw = message.data.upper().strip()
        if raw != self.mode:
            self.mode = raw
            self.get_logger().info(f'🔄 [JOYSTICK] Synced active mode: {self.mode}')

    def state_callback(self, message: State):
        self.armed = message.armed

    def set_arm_state(self, state: bool):
        action_name = 'ARM' if state else 'DISARM'
        if self.arm_client.service_is_ready():
            request = CommandBool.Request()
            request.value = state
            self.arm_client.call_async(request)
            self.get_logger().info(f'⚡ [JOYSTICK] Sent {action_name} request to /mavros/cmd/arming')
            print(f'\n⚡ [JOYSTICK] >>> REQUESTED {action_name} MOTORS <<<\n', flush=True)
        else:
            self.get_logger().warn(f'⚠️ Arming service /mavros/cmd/arming not ready for {action_name}')

    def set_bridge_avoidance(self, is_enabled: bool):
        self.avoidance_enabled = bool(is_enabled)
        b_msg = Bool()
        b_msg.data = self.avoidance_enabled
        self.avoidance_pub.publish(b_msg)

        if self.bridge_param_client.service_is_ready():
            request = SetParameters.Request()
            param = Parameter()
            param.name = 'avoidance_enabled'
            param.value.type = ParameterType.PARAMETER_BOOL
            param.value.bool_value = self.avoidance_enabled
            request.parameters = [param]
            self.bridge_param_client.call_async(request)
        status_str = 'AKTIF (ENABLED)' if self.avoidance_enabled else 'NONAKTIF (STANDBY)'
        self.get_logger().info(f'🛡️ [JOYSTICK] Obstacle Avoidance: {status_str}')
        print(f'🛡️ [JOYSTICK] Obstacle Avoidance: {status_str}', flush=True)

    def joy_callback(self, message: Joy):
        self.last_joy = message
        self.last_joy_time = self.get_clock().now()

        if not self.last_buttons:
            self.last_buttons = [0] * len(message.buttons)
        if not self.last_axes:
            self.last_axes = [0.0] * len(message.axes)

        def just_pressed(idx):
            if idx < len(message.buttons) and idx < len(self.last_buttons):
                return message.buttons[idx] == 1 and self.last_buttons[idx] == 0
            return False

        def axis_just_triggered(idx, val):
            if idx < len(message.axes) and idx < len(self.last_axes):
                cur_match = (abs(message.axes[idx] - val) < 0.3) or (val > 0 and message.axes[idx] > 0.5) or (val < 0 and message.axes[idx] < -0.5)
                old_match = (abs(self.last_axes[idx] - val) < 0.3) or (val > 0 and self.last_axes[idx] > 0.5) or (val < 0 and self.last_axes[idx] < -0.5)
                return cur_match and not old_match
            return False

        btn_prec = int(self.get_parameter('button_mode').value)      # Default: 0 (Silang / Cross X)
        btn_fast = int(self.get_parameter('button_fast').value)      # Default: 1 (Bulat / Circle O)
        btn_hold = int(self.get_parameter('button_hold').value)      # Default: 2 (Segitiga / Triangle ▲)
        btn_manual = int(self.get_parameter('button_manual').value)  # Default: 3 (Kotak / Square ■)

        # 1. Silang / Cross (X) -> AUTO_PRESISI
        if just_pressed(btn_prec):
            msg = String()
            msg.data = 'AUTO_PRESISI'
            self.mode_req_pub.publish(msg)
            self.set_bridge_avoidance(True)
            self.get_logger().info('🕹️ [JOYSTICK SILANG/X] >>> Meminta Mode: AUTO_PRESISI')
            print('\n🕹️ [JOYSTICK SILANG/X] >>> Meminta Mode: AUTO_PRESISI (0.60 m/s)\n', flush=True)

        # 2. Bulat / Circle (O) -> AUTO_FAST
        elif just_pressed(btn_fast):
            msg = String()
            msg.data = 'AUTO_FAST'
            self.mode_req_pub.publish(msg)
            self.set_bridge_avoidance(True)
            self.get_logger().info('🕹️ [JOYSTICK BULAT/O] >>> Meminta Mode: AUTO_FAST')
            print('\n🕹️ [JOYSTICK BULAT/O] >>> Meminta Mode: AUTO_FAST (0.85 m/s)\n', flush=True)

        # 3. Segitiga / Triangle (▲) -> HOLD (Station Keeping: Tahan X, Y, Z, Yaw)
        elif just_pressed(btn_hold):
            msg = String()
            if 'HOLD' in self.mode:
                msg.data = 'MANUAL'
                self.get_logger().info('🕹️ [JOYSTICK SEGITIGA/▲] >>> Meminta Mode: MANUAL (Toggle Off HOLD)')
                print('\n🕹️ [JOYSTICK SEGITIGA/▲] >>> Meminta Mode: MANUAL (Toggle Off HOLD)\n', flush=True)
            else:
                msg.data = 'HOLD'
                self.get_logger().info('🕹️ [JOYSTICK SEGITIGA/▲] >>> Meminta Mode: HOLD')
                print('\n⚓ [JOYSTICK SEGITIGA/▲] >>> Meminta Mode: HOLD (Station Keeping 6-DoF)\n', flush=True)
            self.mode_req_pub.publish(msg)

        # 4. Kotak / Square (■) -> MANUAL (Pilot Kendali Penuh)
        elif just_pressed(btn_manual):
            msg = String()
            msg.data = 'MANUAL'
            self.mode_req_pub.publish(msg)
            self.get_logger().info('🕹️ [JOYSTICK KOTAK/■] >>> Meminta Mode: MANUAL')
            print('\n🕹️ [JOYSTICK KOTAK/■] >>> Meminta Mode: MANUAL (Pilot Kendali Penuh)\n', flush=True)

        # 5. D-Pad KIRI (Axis 6 == 1.0 / Button 13) -> OBSTACLE AVOIDANCE NONAKTIF (OFF)
        elif axis_just_triggered(6, 1.0) or just_pressed(13):
            self.set_bridge_avoidance(False)

        # 6. D-Pad KANAN (Axis 6 == -1.0 / Button 14 / Button L3=10) -> OBSTACLE AVOIDANCE AKTIF (ON)
        elif axis_just_triggered(6, -1.0) or just_pressed(14) or just_pressed(10):
            self.set_bridge_avoidance(True)

        # 7. ARM dari Options(9) ATAU D-Pad ATAS (Axis 7 == 1.0 atau Button 11)
        elif just_pressed(9) or axis_just_triggered(7, 1.0) or just_pressed(11):
            self.set_arm_state(True)

        # 8. DISARM dari Share(8) ATAU D-Pad BAWAH (Axis 7 == -1.0 atau Button 12)
        elif just_pressed(8) or axis_just_triggered(7, -1.0) or just_pressed(12):
            self.set_arm_state(False)

        self.last_buttons = list(message.buttons)
        self.last_axes = list(message.axes)

    def axis(self, index: int, invert: bool = False) -> float:
        if self.last_joy is None or index < 0 or index >= len(self.last_joy.axes):
            return 0.0
        value = float(self.last_joy.axes[index])
        if not math.isfinite(value):
            return 0.0
        deadzone = float(self.get_parameter('deadzone').value)
        value = 0.0 if abs(value) < deadzone else max(-1.0, min(1.0, value))
        return -value if invert else value

    def publish_control(self):
        # ROLL: L1 / R1
        b_l1 = self.get_parameter('button_l1').value
        b_r1 = self.get_parameter('button_r1').value
        target_roll = 0.0
        if self.last_joy is not None and b_l1 < len(self.last_joy.buttons) and b_r1 < len(self.last_joy.buttons):
            if self.last_joy.buttons[b_r1]:
                target_roll = 1.0
            elif self.last_joy.buttons[b_l1]:
                target_roll = -1.0

        ramp_speed = 0.02
        if self.current_roll < target_roll:
            self.current_roll = min(self.current_roll + ramp_speed, target_roll)
        elif self.current_roll > target_roll:
            self.current_roll = max(self.current_roll - ramp_speed, target_roll)
        roll = -self.current_roll if self.get_parameter('invert_roll').value else self.current_roll

        # PITCH: L2 and R2 axes (guard against Linux joy_node uninitialized 0.0 trigger state)
        a_l2 = self.get_parameter('axis_l2').value
        a_r2 = self.get_parameter('axis_r2').value
        pitch = 0.0
        if self.last_joy is not None and a_l2 < len(self.last_joy.axes) and a_r2 < len(self.last_joy.axes):
            raw_l2 = float(self.last_joy.axes[a_l2])
            raw_r2 = float(self.last_joy.axes[a_r2])
            if not (math.isfinite(raw_l2) and math.isfinite(raw_r2)):
                raw_l2, raw_r2 = 1.0, 1.0
            if abs(raw_l2) > 0.01:
                self._l2_calibrated = True
            if abs(raw_r2) > 0.01:
                self._r2_calibrated = True
            eff_l2 = raw_l2 if self._l2_calibrated else 1.0
            eff_r2 = raw_r2 if self._r2_calibrated else 1.0
            pressed_l2 = (1.0 - eff_l2) / 2.0
            pressed_r2 = (1.0 - eff_r2) / 2.0
            pitch = pressed_r2 - pressed_l2
            if abs(pitch) < self.get_parameter('deadzone').value:
                pitch = 0.0
        if self.get_parameter('invert_pitch').value:
            pitch = -pitch

        throttle = self.axis(
            self.get_parameter('axis_throttle').value,
            self.get_parameter('invert_throttle').value,
        )
        yaw = self.axis(
            self.get_parameter('axis_yaw').value,
            self.get_parameter('invert_yaw').value,
        )
        forward = self.axis(
            self.get_parameter('axis_forward').value,
            self.get_parameter('invert_forward').value,
        )
        lateral = self.axis(
            self.get_parameter('axis_lateral').value,
            self.get_parameter('invert_lateral').value,
        )

        # In HOLD mode: if pilot is actively nudging sticks (> 0.15), send values so Arbiter slews setpoint.
        # Otherwise, send neutral (0.0) so Arbiter executes rock-solid station keeping without interference.
        is_hold = ('HOLD' in self.mode)
        if is_hold and self.armed:
            pilot_moving = (abs(forward) > 0.15 or abs(lateral) > 0.15 or abs(yaw) > 0.15 or abs(throttle) > 0.15)
            if not pilot_moving:
                throttle = 0.0
                forward = 0.0
                lateral = 0.0
                yaw = 0.0

        # In MANUAL mode: raw joystick values are sent directly. NO depth-hold interference!
        self.publish_values(throttle, yaw, forward, lateral, roll, pitch)

    def publish_values(self, throttle: float, yaw: float, forward: float, lateral: float, roll: float = 0.0, pitch: float = 0.0):
        message = OverrideRCIn()
        message.channels = [OverrideRCIn.CHAN_NOCHANGE] * 18
        # ArduSub mapping: Pitch(0), Roll(1), Throttle(2), Yaw(3), Forward(4), Lateral(5)
        message.channels[0] = self.rc_value(pitch)
        message.channels[1] = self.rc_value(roll)
        message.channels[2] = self.rc_value(throttle)
        message.channels[3] = self.rc_value(yaw)
        message.channels[4] = self.rc_value(forward)
        message.channels[5] = self.rc_value(lateral)
        self.publisher.publish(message)

    def rc_value(self, value: float) -> int:
        val = float(value)
        if not math.isfinite(val):
            val = 0.0
        center = int(self.get_parameter('rc_center').value)
        pwm_offset = max(0, min(400, int(self.get_parameter('max_rc_pwm_offset').value)))
        pwm = center + int(round(pwm_offset * max(-1.0, min(1.0, val))))
        return max(1100, min(1900, pwm))


def main(args=None):
    rclpy.init(args=args)
    node = RovJoystick()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()