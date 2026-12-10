#!/usr/bin/env python3
"""
Automated Verification Test for MANTRA ROV Reactive Waypoint Obstacle Avoidance.
Tests:
1. Manual Mode Isolation (ROV never moves erratically on its own when in manual mode).
2. Autonomous Clear Path (Waypoint cruise uninterrupted).
3. Autonomous Obstacle Encounter (Reactive steering while maintaining forward progress).
4. Obstacle Clearing & Handoff (Return to direct waypoint tracking).
5. Joystick D-Pad Toggle.
"""

import time
import math
import sys
import os
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan, Joy
from mavros_msgs.msg import OverrideRCIn, State, StatusText
from std_msgs.msg import Bool, String

ws_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ws_dir, 'src/orca4/orca_bringup/scripts'))
from obstacle_avoidance_node import MantraObstacleAvoidance


class AvoidanceTester(Node):
    def __init__(self):
        super().__init__('avoidance_tester')
        self.pub_scan = self.create_publisher(LaserScan, '/sonar/scan', 10)
        self.pub_joy = self.create_publisher(Joy, '/joy', 10)
        self.pub_state = self.create_publisher(State, '/mavros/state', 10)
        self.pub_mode = self.create_publisher(String, '/control/mode', 10)
        self.pub_auto_rc = self.create_publisher(OverrideRCIn, '/control/autonomous/rc_override', 10)

        self.sub_rc = self.create_subscription(
            OverrideRCIn, '/control/avoidance/rc_override', self.rc_callback, 10)
        self.sub_status = self.create_subscription(
            Bool, '/control/avoidance_enabled', self.status_callback, 10)
        self.sub_qgc = self.create_subscription(
            StatusText, '/mavros/statustext/send', self.qgc_callback, 10)

        self.last_rc = None
        self.rc_count = 0
        self.status_val = None
        self.last_qgc_msg = None

    def rc_callback(self, msg):
        self.last_rc = msg
        self.rc_count += 1

    def status_callback(self, msg):
        self.status_val = msg.data

    def qgc_callback(self, msg):
        self.last_qgc_msg = msg


def run_tests():
    rclpy.init()
    tester = AvoidanceTester()
    node = MantraObstacleAvoidance()

    executor = rclpy.executors.SingleThreadedExecutor()
    executor.add_node(tester)
    executor.add_node(node)

    print("[TEST 1] Testing State connection & Initial MANUAL Mode Isolation...")
    st = State()
    st.armed = True
    st.connected = True
    tester.pub_state.publish(st)

    mode = String()
    mode.data = 'MANUAL'
    tester.pub_mode.publish(mode)

    for _ in range(5):
        executor.spin_once(timeout_sec=0.05)

    assert node.is_armed == True, "Node should be armed"
    assert node.is_autonomous == False, "Node should be in manual mode"

    # Obstacle present at 1.5m in front of vehicle while in MANUAL mode
    scan = LaserScan()
    scan.header.stamp = tester.get_clock().now().to_msg()
    scan.angle_min = -math.pi / 2.0
    scan.angle_max = math.pi / 2.0
    scan.angle_increment = math.pi / 180.0
    scan.range_min = 0.5
    scan.range_max = 25.0
    scan.ranges = [20.0] * 180
    for idx in range(80, 100):
        scan.ranges[idx] = 1.5

    tester.rc_count = 0
    tester.pub_scan.publish(scan)
    for _ in range(5):
        executor.spin_once(timeout_sec=0.05)

    assert tester.rc_count == 0, "In MANUAL mode, avoidance MUST NOT move the vehicle!"
    print("  -> PASSED: In MANUAL mode, vehicle stays 100% still without random drift.")

    print("\n[TEST 2] Testing AUTONOMOUS Mode with CLEAR Path...")
    # First ensure scan is cleared (> 5.0m) before activating autonomous
    scan_clear = LaserScan()
    scan_clear.header.stamp = tester.get_clock().now().to_msg()
    scan_clear.angle_min = -math.pi / 2.0
    scan_clear.angle_max = math.pi / 2.0
    scan_clear.angle_increment = math.pi / 180.0
    scan_clear.range_min = 0.5
    scan_clear.range_max = 25.0
    scan_clear.ranges = [10.0] * 180
    for _ in range(5):
        tester.pub_scan.publish(scan_clear)
        executor.spin_once(timeout_sec=0.02)

    mode.data = 'AUTONOMOUS'
    for _ in range(5):
        tester.pub_mode.publish(mode)
        executor.spin_once(timeout_sec=0.02)

    auto_rc = OverrideRCIn()
    auto_rc.channels = [1500] * 18
    auto_rc.channels[2] = 1530 # Depth
    auto_rc.channels[4] = 1620 # Forward cruise towards waypoint

    tester.rc_count = 0
    for _ in range(5):
        tester.pub_auto_rc.publish(auto_rc)
        tester.pub_scan.publish(scan_clear)
        executor.spin_once(timeout_sec=0.05)

    assert tester.rc_count == 0, "When path is clear, avoidance must not intervene (direct waypoint course)"
    print("  -> PASSED: Path clear -> Direct waypoint navigation without interference.")

    print("\n[TEST 3] Testing AUTONOMOUS Obstacle Encounter (1.8m ahead on left)...")
    scan_obstacle = LaserScan()
    scan_obstacle.header.stamp = tester.get_clock().now().to_msg()
    scan_obstacle.angle_min = -math.pi / 2.0
    scan_obstacle.angle_max = math.pi / 2.0
    scan_obstacle.angle_increment = math.pi / 180.0
    scan_obstacle.range_min = 0.5
    scan_obstacle.range_max = 25.0
    scan_obstacle.ranges = [10.0] * 180
    # Left sector obstacle (angles > 0: index 100 to 120)
    for idx in range(100, 120):
        scan_obstacle.ranges[idx] = 1.8

    tester.rc_count = 0
    scan_obstacle.header.stamp = tester.get_clock().now().to_msg()
    tester.pub_scan.publish(scan_obstacle)
    for _ in range(10):
        executor.spin_once(timeout_sec=0.05)
        if tester.rc_count > 0:
            break
    for _ in range(3):
        executor.spin_once(timeout_sec=0.02)

    assert tester.rc_count > 0, "Avoidance must intervene when obstacle detected in autonomous path"
    rc = tester.last_rc
    print(f"  -> Generated Evasion: Yaw={rc.channels[3]}, Sway={rc.channels[5]}, Surge={rc.channels[4]}, Depth={rc.channels[2]}")
    assert rc.channels[3] > 1500, f"Obstacle on left -> Must steer RIGHT (Yaw > 1500 in ArduSub), got {rc.channels[3]}"
    assert rc.channels[5] > 1500, f"Obstacle on left -> Must strafe RIGHT (Sway > 1500 in ArduSub), got {rc.channels[5]}"
    assert rc.channels[4] >= 1550, f"Must maintain forward progress toward waypoint (Surge >= 1550), got {rc.channels[4]}"
    assert rc.channels[2] == 1530, f"Must preserve autonomous depth channel (1530), got {rc.channels[2]}"
    assert tester.last_qgc_msg is not None, "QGroundControl must receive StatusText alert!"
    print(f"  -> QGC Alert Sent: '{tester.last_qgc_msg.text}' (Severity={tester.last_qgc_msg.severity})")
    print("  -> PASSED: Evasion steers safely around obstacle while maintaining forward progress!")

    print("\n[TEST 4] Testing Obstacle Clearing & Return to Mission...")
    # Fast-forward clearance hold timer to test transition back to waypoint tracking
    node.clearance_timer = 0.05
    time.sleep(0.08)

    scan_clear.header.stamp = tester.get_clock().now().to_msg()
    for _ in range(10):
        node.last_scan_time = node.get_clock().now()
        node.latest_scan = scan_clear
        executor.spin_once(timeout_sec=0.05)
        if not node.is_evading:
            break

    # Once cleared, verify no more avoidance RC messages are published
    tester.rc_count = 0
    for _ in range(5):
        executor.spin_once(timeout_sec=0.05)

    assert tester.rc_count == 0, "Once obstacle cleared and hold timer expired, direct mission course resumes"
    assert tester.last_qgc_msg is not None and "Rintangan Terlewati" in tester.last_qgc_msg.text, "QGC must receive clear notification!"
    print(f"  -> QGC Clear Alert: '{tester.last_qgc_msg.text}'")
    print("  -> PASSED: Obstacle cleared -> Seamless return to waypoint tracking.")

    print("\n[TEST 5] Testing Joystick D-Pad Toggle...")
    joy = Joy()
    joy.axes = [0.0] * 8
    joy.buttons = [0] * 15
    joy.axes[6] = -1.0 # D-Pad right
    tester.pub_joy.publish(joy)
    for _ in range(5):
        executor.spin_once(timeout_sec=0.05)

    assert node.avoidance_enabled == False, "D-Pad toggle should disable avoidance"
    print("  -> Mode toggled to DISABLED.")

    tester.rc_count = 0
    tester.pub_scan.publish(scan_obstacle)
    for _ in range(5):
        executor.spin_once(timeout_sec=0.05)
    assert tester.rc_count == 0, "When disabled, avoidance node must NOT intervene"
    print("  -> PASSED: When disabled, overrides suppressed.")

    print("\n=======================================================")
    print(" ALL 5 REACTIVE WAYPOINT AVOIDANCE TESTS PASSED (100%) ")
    print("=======================================================")

    tester.destroy_node()
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    run_tests()
