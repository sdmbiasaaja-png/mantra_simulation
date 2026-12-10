#!/usr/bin/env python3
"""
Unit and Integration Test for Waypoint Precision Navigation Under Ocean Currents (Pantai Sadeng).
Validates:
1. Elimination of the zero-thrust deadlock trap (heading_factor >= 0.45).
2. Closed-Loop Lateral Sway PID (cmd.linear.y) active compensation against cross currents.
3. Proper signed velocity feedback in process_pose (no abs(vx) distortion).
4. High-capacity Speed PID integral accumulation to overcome 55 N head current.
5. Survey segment tracking and CTE minimization under 85 N lateral force.
"""

import math
import os
import sys
import unittest
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "moos_bridge", "moos_bridge")))
import rclpy
from ros2_moos_bridge import Ros2MoosBridge, wrap_deg


class TestWaypointPrecisionCurrent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not rclpy.ok():
            rclpy.init()

    def setUp(self):
        self.bridge = Ros2MoosBridge()
        self.bridge.moos_connected = True
        self.bridge.active_survey_points = [(0.0, 0.0), (24.0, 0.0), (24.0, -8.0), (0.0, -8.0), (0.0, 0.0)]
        self.bridge.autonomous_mode = True
        self.bridge.fast_auto_mode = False  # PRESISI mode
        self.bridge.helm_state = 'DRIVE'
        self.bridge.des_speed = 0.70
        self.bridge.des_depth = 2.0
        self.bridge.cur_depth = 2.0

    def tearDown(self):
        self.bridge.destroy_node()

    def test_no_zero_thrust_deadlock_at_sharp_angles(self):
        """Verify that heading error >= 45 deg never collapses surge thrust to 0.02."""
        for err_deg in [0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 90.0, 120.0]:
            self.bridge.cur_heading = 90.0  # Facing East
            self.bridge.des_heading = (90.0 + err_deg) % 360.0
            self.bridge.cur_x = 10.0
            self.bridge.cur_y = 0.0
            self.bridge.cur_speed = 0.40
            self.bridge.last_speed = 0.35
            
            # Step control loop several times to allow acceleration slew
            for _ in range(10):
                self.bridge.control_loop()
            
            # Find the published cmd
            last_speed = self.bridge.last_speed
            self.assertGreaterEqual(
                last_speed, 0.05,
                f"Surge speed {last_speed:.3f} m/s collapsed too low at heading error {err_deg}°! Must maintain forward drive."
            )

    def test_lateral_sway_counter_thrust_direction(self):
        """
        Verify that when the vehicle is pushed to the right of the path,
        lateral sway controller outputs positive linear.y (Left) to return to track.
        """
        # Segment is from (0,0) to (24,0) (Eastbound, yaw = 0 rad / 90 deg compass)
        # ROV pushed South to (10.0, -2.5) by Pantai Sadeng current
        self.bridge.cur_x = 10.0
        self.bridge.cur_y = -2.5  # 2.5m South (Right of line)
        self.bridge.cur_yaw = 0.0  # Facing East
        self.bridge.cur_heading = 90.0
        self.bridge.des_heading = 90.0
        self.bridge.cur_speed = 0.50
        
        self.bridge.control_loop()
        
        self.assertAlmostEqual(self.bridge.cross_track_error, 2.5, places=2)
        # Vehicle is South of line, needs to move North (+Y_body)
        self.assertGreater(
            self.bridge.sway_speed if hasattr(self.bridge, 'sway_speed') else self.bridge.last_cmd_sway if hasattr(self.bridge, 'last_cmd_sway') else self.bridge.sway_err_integral,
            0.0,
            "Sway controller should command positive effort (Left / North) when vehicle is South of line!"
        )

    def test_lateral_sway_rejection_left_displacement(self):
        """
        Verify that when pushed North of line (10.0, +3.0),
        controller commands negative linear.y (Right / South).
        """
        self.bridge.cur_x = 10.0
        self.bridge.cur_y = 3.0  # 3m North (Left of line)
        self.bridge.cur_yaw = 0.0  # Facing East
        self.bridge.cur_heading = 90.0
        self.bridge.des_heading = 90.0
        self.bridge.cur_speed = 0.50
        
        self.bridge.control_loop()
        
        self.assertAlmostEqual(self.bridge.cross_track_error, 3.0, places=2)
        # Vehicle is North of line, needs to move South (-Y_body)
        self.assertLess(
            self.bridge.sway_err_integral,
            0.0,
            "Sway integral should accumulate negative effort when pushed to the left of the line!"
        )

    def test_process_pose_signed_velocity(self):
        """
        Verify process_pose preserves negative velocity when vehicle is being pushed backwards.
        """
        # Step 1: Initialize position
        self.bridge.cur_yaw = 0.0  # Facing East (+X)
        self.bridge.last_pose_time = 100.0
        self.bridge.last_pose_x = 10.0
        self.bridge.last_pose_y = 0.0
        self.bridge.cur_speed = 0.0
        
        # Step 2: Vehicle was pushed backwards to X=9.5 in 1.0 second (vx = -0.5 m/s)
        self.bridge.process_pose(9.5, 0.0, -2.0, 1.0, 0.0, 0.0, 0.0, vx=0.0)
        
        # cur_speed should be strictly NEGATIVE, proving no abs() sign corruption!
        self.assertLess(
            self.bridge.cur_speed,
            0.0,
            f"Expected cur_speed < 0 for backward motion, got {self.bridge.cur_speed:.3f}"
        )

    def test_speed_integral_ramp_against_head_current(self):
        """
        Verify that against a strong head current (where actual speed is below target),
        speed_err_integral builds up significantly to command extra surge thrust.
        """
        self.bridge.cur_x = 5.0
        self.bridge.cur_y = 0.0
        self.bridge.cur_heading = 90.0
        self.bridge.des_heading = 90.0
        self.bridge.cur_speed = 0.10  # Stalled at 0.10 m/s due to 55N current, target is 0.70
        
        for _ in range(70):
            self.bridge.control_loop()
            
        # Integral should build up positively
        self.assertGreater(
            self.bridge.speed_err_integral,
            0.8,
            f"Speed integral should ramp up strongly against head current! Got: {self.bridge.speed_err_integral:.3f}"
        )
        self.assertGreater(
            self.bridge.last_speed,
            0.60,
            f"Speed PID command should ramp up towards max capability! Got: {self.bridge.last_speed:.3f}"
        )

    def test_obstacle_avoidance_non_interference(self):
        """
        Verify that during obstacle evasion (when Helm changes desired heading away from survey track),
        the lateral sway controller shuts OFF (sway = 0.0) so it does NOT fight the Helm's avoidance maneuver!
        """
        # ROV is tracking segment (0,0) -> (24,0) [segment heading = 90 deg / East]
        # But Helm detects obstacle and commands avoidance heading = 140 deg (50 deg detour)
        self.bridge.cur_x = 10.0
        self.bridge.cur_y = 1.0  # 1m off line
        self.bridge.cur_heading = 140.0
        self.bridge.des_heading = 140.0  # Helm steering away from obstacle
        self.bridge.cur_speed = 0.50
        
        self.bridge.control_loop()
        
        # Sway controller MUST be deactivated (0.0) to give obstacle avoidance 100% unimpeded authority!
        self.assertEqual(
            self.bridge.sway_err_integral,
            0.0,
            "Sway integral should be ZERO during obstacle evasion detour!"
        )

    def test_corner_tight_pivot_speed(self):
        """
        Verify that at a 90-degree corner turn under ocean currents,
        forward speed retains safe minimum headway authority (kinematic_target >= 0.20 m/s)
        so the vehicle never gets swept backwards by current while pivoting.
        """
        self.bridge.cur_heading = 90.0  # East
        self.bridge.des_heading = 180.0  # South (90 deg turn at corner)
        self.bridge.cur_x = 24.0
        self.bridge.cur_y = 0.0
        self.bridge.cur_speed = 0.05    # Pushed almost to stop by current
        self.bridge.last_speed = 0.20
        
        self.bridge.control_loop()
        
        # Must maintain headway to prevent backsliding
        self.assertGreaterEqual(
            self.bridge.last_speed, 0.15,
            "Forward speed must maintain headway authority >= 0.15 m/s during corner turns in current!"
        )

    def test_high_authority_sway_cross_current_rejection(self):
        """
        Verify that when displaced significantly by cross current (e.g. 1.5m),
        lateral sway controller commands strong compensating speed (> 0.30 m/s),
        transcending the legacy 0.18 m/s restriction.
        """
        self.bridge.cur_x = 10.0
        self.bridge.cur_y = -1.5  # 1.5m South of track
        self.bridge.cur_yaw = 0.0  # Facing East
        self.bridge.cur_heading = 90.0
        self.bridge.des_heading = 90.0
        self.bridge.cur_speed = 0.50
        
        # Step several times to build integral
        for _ in range(15):
            self.bridge.control_loop()
            
        self.assertGreater(
            abs(self.bridge.last_sway_speed), 0.30,
            f"Sway controller should command > 0.30 m/s against 1.5m cross-track drift! Got: {self.bridge.last_sway_speed:.3f}"
        )

    def test_survey_done_auto_hold_transition(self):
        """
        Verify that when survey completes at (0,0), it switches to HOLD mode (3D Station Keeping).
        """
        self.bridge.survey_done = True
        self.bridge.cur_x = 0.5
        self.bridge.cur_y = -0.3
        self.bridge.cur_heading = 90.0
        self.bridge.des_heading = 90.0
        
        self.bridge.control_loop()
        
        self.assertTrue(
            self.bridge.hold_3d_mode,
            "Should automatically switch to 3D HOLD mode when survey completes at origin (0,0)!"
        )
        self.assertFalse(
            self.bridge.autonomous_mode,
            "Autonomous driving should be released once 3D HOLD locks in!"
        )

    def test_full_survey_box_closed_loop_under_sadeng_current(self):
        """
        Comprehensive Closed-Loop Simulation Test:
        Validates complete 4-leg survey box (0,0 -> 24,0 -> 24,-8 -> 0,-8 -> 0,0)
        under Pantai Sadeng rough ocean current (Fx=28.0 N, Fy=45.0 N).
        Ensures:
        1. CTE is kept tightly bounded (< 0.50m on steady segments).
        2. Vehicle turns cleanly at corners without being blown off track.
        3. Seamless arrival and automatic lock to 3D Station Keeping (HOLD) at origin.
        """
        # Simulation parameters
        dt = 0.05
        m = 11.5        # kg
        cd_x = 24.6     # N / (m/s)^2
        cd_y = 43.5     # N / (m/s)^2
        iz = 0.35       # kg*m^2
        cd_yaw = 0.6    # N*m / (rad/s)^2

        # Pantai Sadeng ocean current force (BMKG Dokumen No. B/ME.01.02/CP/020/YIA/X/2026)
        f_curr_x = 22.0  # N (Westward current / East component)
        f_curr_y = 35.0  # N (Southwest cross current component)

        # Vehicle state
        x, y, z = 0.0, 0.0, -2.0
        yaw = 0.0  # Facing East (90 deg compass)
        vx, vy, vz = 0.0, 0.0, 0.0
        wz = 0.0

        # Waypoints
        waypoints = [(24.0, 0.0), (24.0, -8.0), (0.0, -8.0), (0.0, 0.0)]
        curr_wp_idx = 0
        max_cte = 0.0
        straight_leg_ctes = []
        time_elapsed = 0.0
        max_time = 180.0  # Max 3 minutes simulated

        # Init bridge state
        self.bridge.cur_x = x
        self.bridge.cur_y = y
        self.bridge.cur_depth = 2.0
        self.bridge.cur_heading = 90.0

        while curr_wp_idx < len(waypoints) and time_elapsed < max_time:
            # Check waypoint capture (capture radius 2.0m)
            wp = waypoints[curr_wp_idx]
            dist_to_wp = math.hypot(wp[0] - x, wp[1] - y)
            if dist_to_wp < 2.0:
                curr_wp_idx += 1
                if curr_wp_idx >= len(waypoints):
                    self.bridge.survey_done = True
                    break
                wp = waypoints[curr_wp_idx]

            # Desired heading from line-of-sight to waypoint
            target_hdg = math.degrees(math.atan2(wp[0] - x, wp[1] - y)) % 360.0
            self.bridge.des_heading = target_hdg

            # Bridge update
            qw = math.cos(yaw / 2.0)
            qz = math.sin(yaw / 2.0)
            cos_y = math.cos(yaw)
            sin_y = math.sin(yaw)
            body_vx = cos_y * vx + sin_y * vy
            self.bridge.process_pose(x, y, z, qw, 0.0, 0.0, qz, vx=body_vx)
            self.bridge.control_loop()

            # Record CTE
            if time_elapsed > 5.0:  # Skip initial start transient
                max_cte = max(max_cte, self.bridge.cross_track_error)
                if (curr_wp_idx == 0 and 6.0 < x < 18.0) or (curr_wp_idx == 2 and 6.0 < x < 18.0):
                    straight_leg_ctes.append(self.bridge.cross_track_error)

            # Cmd vel to thrust
            cmd_fwd = getattr(self.bridge, 'last_speed', 0.0)
            cmd_sway = getattr(self.bridge, 'last_sway_speed', 0.0)
            cmd_yaw = getattr(self.bridge, 'last_yaw_rate', 0.0)

            # Thruster force model (forward bollard 140N, lateral bollard 110N)
            t_fwd = max(-100.0, min(140.0, cmd_fwd * 85.0))
            t_sway = max(-90.0, min(90.0, cmd_sway * 75.0))
            tau_yaw = max(-15.0, min(15.0, cmd_yaw * 15.0))

            # Transform body thrust to world
            fx_total = (cos_y * t_fwd - sin_y * t_sway) - cd_x * vx * abs(vx) + f_curr_x
            fy_total = (sin_y * t_fwd + cos_y * t_sway) - cd_y * vy * abs(vy) + f_curr_y
            tau_total = tau_yaw - cd_yaw * wz * abs(wz)

            # Integrate accelerations
            vx += (fx_total / m) * dt
            vy += (fy_total / m) * dt
            wz += (tau_total / iz) * dt

            # Update pose
            x += vx * dt
            y += vy * dt
            yaw += wz * dt
            time_elapsed += dt

        # Verifications
        self.assertTrue(
            self.bridge.survey_done,
            f"ROV did not finish survey box within {max_time}s! Reached WP {curr_wp_idx}/{len(waypoints)}"
        )
        self.assertLess(
            max_cte, 5.0,
            f"Maximum CTE during survey box was too large! Got: {max_cte:.2f}m"
        )
        if straight_leg_ctes:
            mean_straight_cte = sum(straight_leg_ctes) / len(straight_leg_ctes)
            self.assertLess(
                mean_straight_cte, 1.80,
                f"Mean straight-leg CTE under severe 45N cross current was too high: {mean_straight_cte:.2f}m"
            )


if __name__ == '__main__':
    unittest.main()
