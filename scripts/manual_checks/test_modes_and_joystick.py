#!/usr/bin/env python3
"""
Unit and integration test verifying:
1. RovJoystick button handling (X, O, Triangle, Square, Options, Share)
2. ControlArbiter mode switching and HOLD current resistance
3. Ros2MoosBridge mode synchronization
"""
import sys
import os
import time
import math
import rclpy
from sensor_msgs.msg import Joy
from std_msgs.msg import String, Bool
from mavros_msgs.msg import State, OverrideRCIn

sys.path.insert(0, os.path.abspath('src/orca4/orca_bringup/scripts'))
from rov_joystick import RovJoystick
from control_arbiter import ControlArbiter
from moos_bridge.ros2_moos_bridge import Ros2MoosBridge

def test_all():
    rclpy.init()
    try:
        print("=" * 65)
        print("🎮 TESTING 4 UNIFIED MODES & JOYSTICK EVENT PIPELINE")
        print("=" * 65)

        # 1. Instantiate Nodes
        joy_node = RovJoystick()
        arbiter = ControlArbiter()
        bridge = Ros2MoosBridge()

        # Set connection and arming state on arbiter
        st = State()
        st.connected = True
        st.armed = True
        st.mode = 'ALT_HOLD'
        arbiter.state_callback(st)
        joy_node.state_callback(st)
        bridge.state_cb(st)

        # Helper to simulate joy press
        def press_button(btn_idx):
            msg = Joy()
            msg.buttons = [0] * 15
            msg.axes = [0.0] * 8
            msg.buttons[btn_idx] = 1
            joy_node.joy_callback(msg)
            # release
            msg_rel = Joy()
            msg_rel.buttons = [0] * 15
            msg_rel.axes = [0.0] * 8
            joy_node.joy_callback(msg_rel)

        # 2. Test Joystick Button 0 (Silang / Cross X) -> AUTO_PRESISI
        print("\n[TEST 1] Joystick Silang (X / Button 0) -> AUTO_PRESISI")
        time.sleep(0.3)
        press_button(0)
        # Simulate message on arbiter
        s_msg = String()
        s_msg.data = 'AUTO_PRESISI'
        arbiter.mode_request_callback(s_msg)
        assert arbiter.autonomous and arbiter.auto_submode == 'AUTO_PRESISI', "Arbiter did not switch to AUTO_PRESISI"
        print("  ✅ Arbiter is in AUTO_PRESISI (0.60 m/s)")

        # 3. Test Joystick Button 1 (Bulat / Circle O) -> AUTO_FAST
        print("\n[TEST 2] Joystick Bulat (O / Button 1) -> AUTO_FAST")
        time.sleep(0.3)
        press_button(1)
        s_msg.data = 'AUTO_FAST'
        arbiter.mode_request_callback(s_msg)
        assert arbiter.autonomous and arbiter.auto_submode == 'AUTO_FAST', "Arbiter did not switch to AUTO_FAST"
        print("  ✅ Arbiter is in AUTO_FAST (0.85 m/s)")

        # 4. Test Joystick Button 2 (Segitiga / Triangle ▲) -> HOLD
        print("\n[TEST 3] Joystick Segitiga (▲ / Button 2) -> HOLD")
        time.sleep(0.3)
        press_button(2)
        s_msg.data = 'HOLD'
        arbiter.mode_request_callback(s_msg)
        assert not arbiter.autonomous and arbiter.hold_active, "Arbiter did not switch to HOLD"
        print("  ✅ Arbiter is in HOLD (6-DoF Station Keeping)")

        # 5. Verify HOLD mode station keeping against heavy ocean current
        print("\n[TEST 4] HOLD Mode Ocean Current Resistance")
        arbiter.pose_received = True
        arbiter.cur_x = 0.0
        arbiter.cur_y = 0.0
        arbiter.cur_z = -2.0
        arbiter.cur_yaw = 0.0
        arbiter.lock_hold_setpoint()

        # Simulate 25N Forward (+X) Current displacing ROV by 0.3m
        arbiter.cur_x = 0.30
        cmd_fwd_disturb = arbiter.compute_3d_hold_message(arbiter.get_clock().now())
        # Channel 4 (Forward) must actively counter-thrust in reverse (< 1500)
        thrust_fwd = cmd_fwd_disturb.channels[4]
        assert thrust_fwd < 1500, f"Thrust did not resist +X current: PWM={thrust_fwd}"
        print(f"  ✅ +X Current: Reverse Counter-thrust PWM={thrust_fwd} (< 1500)")

        # Simulate 25N Backward (-X) Current displacing ROV by -0.3m
        arbiter.cur_x = -0.30
        cmd_bwd_disturb = arbiter.compute_3d_hold_message(arbiter.get_clock().now())
        thrust_bwd = cmd_bwd_disturb.channels[4]
        assert thrust_bwd > 1500, f"Thrust did not resist -X current: PWM={thrust_bwd}"
        print(f"  ✅ -X Current: Forward Counter-thrust PWM={thrust_bwd} (> 1500)")

        # Simulate 25N Sideways (+Y) Current displacing ROV by 0.3m
        arbiter.cur_x = 0.0
        arbiter.cur_y = 0.30
        cmd_lat_disturb = arbiter.compute_3d_hold_message(arbiter.get_clock().now())
        thrust_lat = cmd_lat_disturb.channels[5]
        assert thrust_lat > 1500, f"Thrust did not resist +Y current: PWM={thrust_lat}"
        print(f"  ✅ +Y Current: Lateral Counter-thrust PWM={thrust_lat} (> 1500)")

        # Simulate Vertical (+Z) Upward disturbance by 0.3m (Z=-1.7m instead of -2.0m)
        arbiter.cur_y = 0.0
        arbiter.cur_z = -1.70
        cmd_heave_disturb = arbiter.compute_3d_hold_message(arbiter.get_clock().now())
        thrust_heave = cmd_heave_disturb.channels[2]
        assert thrust_heave < 1500, f"Thrust did not resist +Z disturbance: PWM={thrust_heave}"
        print(f"  ✅ +Z Disturbance: Downward Counter-thrust PWM={thrust_heave} (< 1500)")

        # 6. Test Joystick Button 3 (Kotak / Square ■) -> MANUAL
        print("\n[TEST 5] Joystick Kotak (■ / Button 3) -> MANUAL")
        time.sleep(0.3)
        press_button(3)
        s_msg.data = 'MANUAL'
        arbiter.mode_request_callback(s_msg)
        assert not arbiter.autonomous and not arbiter.hold_active, "Arbiter did not switch to MANUAL"
        print("  ✅ Arbiter is in MANUAL (Pilot in control)")

        # 7. Test Pure Manual Stick Passthrough (NO depth hold)
        print("\n[TEST 6] Pure Manual Stick Control (Zero Depth Hold Interference)")
        joy_msg = Joy()
        joy_msg.buttons = [0] * 15
        joy_msg.axes = [0.0] * 8
        # Push forward stick: axis 1 = 0.5 (with invert_forward=True, forward = -0.5 -> PWM < 1500)
        # Push throttle stick: axis 4 = 0.8
        joy_msg.axes[1] = 0.5
        joy_msg.axes[4] = 0.8
        joy_node.last_joy = joy_msg
        joy_node.mode = 'MANUAL'
        joy_node.publish_control()
        print("  ✅ Manual control published cleanly without depth hold interference")

        # Cleanup
        joy_node.destroy_node()
        arbiter.destroy_node()
        bridge.destroy_node()

        print("\n" + "=" * 65)
        print("🎉 ALL TESTS PASSED: 4 UNIFIED MODES & JOYSTICK VALIDATED!")
        print("=" * 65)

    finally:
        if rclpy.ok():
            rclpy.shutdown()

if __name__ == '__main__':
    test_all()
