#!/usr/bin/env python3
"""
Integration & Verification Suite for Live Gazebo 6-DOF Controller Architecture Selector
('PID', 'LQRI', 'FF_LQRI'), Self-Echo Depth Guard, and 3D Dummy Obstacle Sync.
"""

import json
import os
import sys
import unittest
from std_msgs.msg import Float64, String

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "moos_bridge", "moos_bridge")))
import rclpy
from ros2_moos_bridge import Ros2MoosBridge


class TestLiveControllerSelector(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not rclpy.ok():
            rclpy.init()

    def setUp(self):
        self.bridge = Ros2MoosBridge()
        self.bridge.moos_connected = True
        self.bridge.autonomous_mode = True
        self.bridge.helm_state = 'DRIVE'
        self.bridge.cur_x = 5.0
        self.bridge.cur_y = -0.5
        self.bridge.cur_depth = 2.8
        self.bridge.des_depth = 3.0
        self.bridge.cur_heading = 85.0
        self.bridge.des_heading = 90.0
        self.bridge.des_speed = 0.45
        self.bridge.cur_speed = 0.35

    def tearDown(self):
        self.bridge.destroy_node()

    def test_controller_switching_pid_lqri_ff_lqri(self):
        """Verify live switching across PID, LQRI (18-state), and FF_LQRI (Fossen FF + LQR-I)."""
        self.assertIsNotNone(self.bridge._fossen_plant)
        self.assertIsNotNone(self.bridge._lqri_ctrl)
        self.assertIsNotNone(self.bridge._ff_lqri_ctrl)

        for mode_name in ('PID', 'LQRI', 'FF_LQRI'):
            msg = String()
            msg.data = mode_name
            self.bridge.controller_type_cb(msg)
            self.assertEqual(self.bridge.controller_type, mode_name)

            for _ in range(5):
                self.bridge.control_loop()

            # Vehicle is at 85 deg heading vs 90 deg desired (CW turn -> negative FLU wz)
            self.assertGreater(self.bridge.last_speed, 0.05)
            self.assertLess(self.bridge.last_yaw_rate, 0.0)
            # Vehicle is at y=-0.5 (South of track y=0) -> positive FLU sway (+North)
            self.assertGreater(self.bridge.last_sway_speed, 0.0)

    def test_target_depth_self_echo_ignored(self):
        """Publishing /control/target_depth internally must NOT trigger false 16s STEP TEST lock."""
        self.bridge.enable_dive_under = False
        self.bridge._update_dive_under_state_machine()
        echo_msg = Float64()
        echo_msg.data = self.bridge._last_pub_target_depth
        self.bridge.target_depth_cb(echo_msg)
        self.assertFalse(hasattr(self.bridge, 'step_depth_active'))

        # Genuine external command on /control/cmd_target_depth MUST engage step test lock
        ext_msg = Float64()
        ext_msg.data = 4.25
        self.bridge.cmd_target_depth_cb(ext_msg)
        self.assertTrue(hasattr(self.bridge, 'step_depth_active'))
        self.assertAlmostEqual(self.bridge.des_depth, 4.25, places=2)

    def test_dummy_obstacle_3d_manager_sync(self):
        """Adding and clearing dummy obstacles updates GazeboWorldObstacleManager."""
        self.bridge.obstacle_mgr.add_or_update_dummy_obstacle('Dummy_Obs_Test', 12.0, -4.0, radius=1.1)
        self.assertIn('Dummy_Obs_Test', self.bridge.obstacle_mgr.obstacles)
        self.bridge.obstacle_mgr.clear_dummy_obstacles()
        self.assertNotIn('Dummy_Obs_Test', self.bridge.obstacle_mgr.obstacles)
        self.assertIn('research_submarine', self.bridge.obstacle_mgr.obstacles)


if __name__ == '__main__':
    unittest.main()
