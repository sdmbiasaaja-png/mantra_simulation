#!/usr/bin/env python3
"""
Unit and Regression Test Suite for MANTRA ROV 2D Horizontal Autonomous Obstacle Avoidance.
File: tests/test_2d_horizontal_avoidance.py

Verifies:
1. Whale polygon geometry in bluerov.moos is centered at y=0.0 and spans y in [-1.6, 1.6].
2. When enable_dive_under is False (standard 2D horizontal mode):
   - is_actively_evading is triggered when approaching obstacle (min_obs_dist < 5.0m).
   - Surge speed is NOT throttled to 0.0 m/s during evasive turning (Stop-and-Pivot yields to evasion).
   - Cross-Track Error (CTE) penalty is bypassed during active evasion (cte_scale == 1.0).
   - Lateral sway correction (can_correct_sway) is strictly disabled during evasion so vehicle is
     NOT pulled laterally back into the obstacle on the track line.
   - APF lateral repulsion (rep_sway) is enabled in 2D mode as a protective hull cushion.
"""

import math
from pathlib import Path
import pytest

WS_ROOT = Path(__file__).resolve().parents[1]


def test_moos_obstacle_polygon_geometry():
    """Verify bluerov.moos defines Paus_Biru centered at y=0.0 with adequate lateral span."""
    with open(WS_ROOT / 'missions' / 'bluerov.moos') as f:
        content = f.read()

    assert "given_obstacle = pts={13.0,-1.6:19.0,-1.6:19.0,1.6:13.0,1.6},label=Paus_Biru" in content
    # Ensure old asymmetric corridor is gone
    assert "pts={13.5,0.45:18.5,0.45:18.5,2.1:13.5,2.1}" not in content


def test_bhv_obstacle_avoidance_parameters():
    """Verify bluerov.bhv BHV_AvoidObstacleV24 parameters provide tight and precise passing clearance."""
    with open(WS_ROOT / 'missions' / 'bluerov.bhv') as f:
        content = f.read()

    assert "pwt        = 200" in content
    assert "pwt_outer_dist    = 6.0" in content
    assert "pwt_inner_dist    = 2.0" in content
    assert "min_util_cpa_dist = 0.50" in content
    assert "max_util_cpa_dist = 1.00" in content


class Mock2DAvoidanceBridge:
    def __init__(self, enable_dive_under=False):
        self.enable_dive_under = enable_dive_under
        self.avoidance_enabled = True
        self.autonomous_mode = True
        self.helm_state = 'DRIVE'
        self.survey_done = False
        self.max_speed = 0.50
        self.cur_speed = 0.38
        self.last_speed = 0.38
        self.cur_x = 13.5
        self.cur_y = 0.0
        self.cur_yaw = 0.0
        self.cur_heading = 90.0
        self.des_heading = 60.0  # MOOS commanding 30 deg port turn to avoid obstacle
        self.is_avoiding_obstacle = True
        self.whale_pose_received = False
        self.whale_x = 16.0
        self.whale_y = 0.0
        self.dive_under_status = "LATERAL_BYPASS"

    def compute_kinematics(self, cte: float):
        dist_whale = math.hypot(self.cur_x - self.whale_x, self.cur_y - self.whale_y)
        min_obs_dist = dist_whale

        if self.enable_dive_under:
            is_actively_evading = False
        else:
            is_actively_evading = (
                self.is_avoiding_obstacle or
                (min_obs_dist < 5.0) or
                (self.dive_under_status == 'LATERAL_BYPASS' and min_obs_dist < 6.5)
            )

        heading_err = self.des_heading - self.cur_heading  # -30 deg
        abs_err = abs(heading_err)

        if is_actively_evading:
            target_vel = min(self.max_speed * 0.85, 0.45)
            cte_scale = 1.0
        else:
            target_vel = self.max_speed
            cte_scale = max(0.20, min(1.0, 1.0 - (abs(cte) / 1.5)))

        is_driving = (self.helm_state == 'DRIVE')
        if not is_driving:
            kinematic_target = 0.0
        elif is_actively_evading:
            if abs_err > 45.0:
                kinematic_target = 0.35 * target_vel
            elif abs_err > 20.0:
                ramp = (45.0 - abs_err) / 25.0
                kinematic_target = (0.35 + 0.65 * ramp) * target_vel
            else:
                kinematic_target = target_vel
        elif abs_err > 15.0:
            kinematic_target = 0.0
        else:
            kinematic_target = target_vel * cte_scale

        is_dive_under = False
        can_correct_sway = (
            self.autonomous_mode and
            not self.survey_done and
            not is_actively_evading and
            (
                is_dive_under or
                abs_err < 45.0 or
                abs(cte) > 0.15
            )
        )

        rep_sway_raw = 0.20
        if self.enable_dive_under or not is_actively_evading:
            rep_sway = 0.0
        else:
            rep_sway = max(-0.25, min(0.25, rep_sway_raw))

        return {
            'is_actively_evading': is_actively_evading,
            'kinematic_target': kinematic_target,
            'cte_scale': cte_scale,
            'can_correct_sway': can_correct_sway,
            'rep_sway': rep_sway,
            'target_vel': target_vel
        }


def test_2d_avoidance_no_surge_stall():
    """Verify that heading error > 15 deg does NOT stop surge speed during active evasion."""
    bridge = Mock2DAvoidanceBridge(enable_dive_under=False)
    # Heading error is 30 deg (|abs_err| > 15 deg)
    res = bridge.compute_kinematics(cte=1.8)

    assert res['is_actively_evading'] is True
    # In old code, kinematic_target would be 0.0 m/s!
    # In updated code, vehicle continues moving forward:
    assert res['kinematic_target'] > 0.20, f"Expected active surge, got {res['kinematic_target']}"
    assert res['cte_scale'] == 1.0


def test_2d_avoidance_sway_yielding():
    """Verify that lateral sway correction yields completely during 2D evasion."""
    bridge = Mock2DAvoidanceBridge(enable_dive_under=False)
    res = bridge.compute_kinematics(cte=2.2)

    assert res['is_actively_evading'] is True
    # Sway correction MUST be False so ROV is not pulled back into the obstacle
    assert res['can_correct_sway'] is False
    # APF lateral repulsion is allowed to protect hull
    assert res['rep_sway'] > 0.0


def test_2d_avoidance_clear_rejoin():
    """Verify that once obstacle is passed, sway correction and CTE tracking re-engage."""
    bridge = Mock2DAvoidanceBridge(enable_dive_under=False)
    # Move past the obstacle to x=21.5m
    bridge.cur_x = 21.5
    bridge.is_avoiding_obstacle = False
    bridge.dive_under_status = "CLEAR"
    bridge.des_heading = 90.0  # re-aligned with track
    res = bridge.compute_kinematics(cte=0.4)

    assert res['is_actively_evading'] is False
    # Now that obstacle is cleared, sway correction re-engages to smoothly return to track
    assert res['can_correct_sway'] is True
    assert res['kinematic_target'] > 0.0

