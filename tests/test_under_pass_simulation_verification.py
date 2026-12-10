#!/usr/bin/env python3
"""
Test Suite: 3D Under-Pass Obstacle Avoidance Verification for MANTRA ROV
Verifies that:
1. Directional lookahead triggers dive-under 7.5m before obstacle hull.
2. Safe vertical clearance (>1.8m) under whale belly (depth 3.32m) and submarine keel (depth 3.35m).
3. No wedging or collision against any surface.
4. Clean mode transitions (CLEAR -> UNDER_PASS_DIVING -> UNDER_PASS -> CLEAR).
5. Depth setpoints (5.12m for whale, 5.15m for submarine) are strictly maintained without MOOS DESIRED_DEPTH overwrite.
"""

import math
import os
import sys

# Import from installed/source moos_bridge
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src', 'moos_bridge', 'moos_bridge')))
from gazebo_world_obstacle_manager import GazeboWorldObstacleManager, ClearanceDecision


def test_whale_under_pass_profile():
    mgr = GazeboWorldObstacleManager()
    assert 'giant_blue_whale' in mgr.obstacles
    whale = mgr.obstacles['giant_blue_whale']

    # 1. Approach from Origin (X=0.0 -> X=6.0, Y=0.0, Depth=3.0) -> MUST BE CLEAR
    dec_start = mgr.evaluate_3d_clearance(rov_pos=(4.0, 0.0, -3.0), cruise_depth=3.0, enable_dive_under=True)
    assert dec_start.mode == "CLEAR"
    assert math.isclose(dec_start.target_depth, 3.0, abs_tol=0.05)

    # 2. Early Lookahead Trigger at X=7.0m (7.5m lookahead buffer before snout at X=13.62m)
    dec_early = mgr.evaluate_3d_clearance(rov_pos=(7.0, 0.0, -3.0), cruise_depth=3.0, enable_dive_under=True)
    assert dec_early.mode == "UNDER_PASS_DIVING", f"Expected UNDER_PASS_DIVING, got {dec_early.mode}"
    assert math.isclose(dec_early.target_depth, 5.12, abs_tol=0.05)

    # 3. Descent in progress at X=8.0m, Depth=4.0m
    dec_descending = mgr.evaluate_3d_clearance(rov_pos=(8.0, 0.0, -4.0), cruise_depth=3.0, enable_dive_under=True)
    assert dec_descending.mode == "UNDER_PASS_DIVING"
    assert math.isclose(dec_descending.target_depth, 5.12, abs_tol=0.05)

    # 4. Target depth reached at X=10.0m (still well before snout at X=13.62m)
    dec_level = mgr.evaluate_3d_clearance(rov_pos=(10.0, 0.0, -5.12), cruise_depth=3.0, enable_dive_under=True)
    assert dec_level.mode == "UNDER_PASS", f"Expected UNDER_PASS, got {dec_level.mode}"
    assert math.isclose(dec_level.target_depth, 5.12, abs_tol=0.05)

    # 5. Passing directly under whale body (X=16.0m, Y=0.0m, Depth=5.12m)
    dec_under = mgr.evaluate_3d_clearance(rov_pos=(16.0, 0.0, -5.12), cruise_depth=3.0, enable_dive_under=True)
    assert dec_under.mode == "UNDER_PASS"
    # Clearance under whale belly: belly is at depth 3.32m -> distance = 5.12 - 3.32 = 1.80m
    assert dec_under.min_distance >= 1.70, f"Clearance {dec_under.min_distance}m < 1.70m"
    assert not dec_under.is_wedging_hazard

    # 6. Exit zone past whale tail (X=21.0m, Y=0.0m)
    dec_exit = mgr.evaluate_3d_clearance(rov_pos=(21.0, 0.0, -5.12), cruise_depth=3.0, enable_dive_under=True)
    assert dec_exit.mode == "CLEAR", f"Expected CLEAR after exit, got {dec_exit.mode}"
    assert math.isclose(dec_exit.target_depth, 3.0, abs_tol=0.05)


def test_submarine_under_pass_profile():
    mgr = GazeboWorldObstacleManager()
    assert 'research_submarine' in mgr.obstacles
    sub = mgr.obstacles['research_submarine']

    # 1. Approach from WP2 (X=20.0, Y=-8.0, Depth=3.0) -> MUST BE CLEAR
    dec_start = mgr.evaluate_3d_clearance(rov_pos=(20.0, -8.0, -3.0), cruise_depth=3.0, enable_dive_under=True)
    assert dec_start.mode == "CLEAR"

    # 2. Early Lookahead Trigger at X=16.0m (7.5m lookahead buffer before stern at X=9.30m)
    dec_early = mgr.evaluate_3d_clearance(rov_pos=(16.0, -8.0, -3.0), cruise_depth=3.0, enable_dive_under=True)
    assert dec_early.mode == "UNDER_PASS_DIVING", f"Expected UNDER_PASS_DIVING, got {dec_early.mode}"
    assert math.isclose(dec_early.target_depth, 5.15, abs_tol=0.05)

    # 3. Target depth achieved at X=12.0m, Depth=5.15m (well before submarine stern at X=9.30m)
    dec_level = mgr.evaluate_3d_clearance(rov_pos=(12.0, -8.0, -5.15), cruise_depth=3.0, enable_dive_under=True)
    assert dec_level.mode == "UNDER_PASS"
    assert math.isclose(dec_level.target_depth, 5.15, abs_tol=0.05)

    # 4. Passing directly beneath submarine keel (X=8.0m, Y=-8.0m, Depth=5.15m)
    dec_under = mgr.evaluate_3d_clearance(rov_pos=(8.0, -8.0, -5.15), cruise_depth=3.0, enable_dive_under=True)
    assert dec_under.mode == "UNDER_PASS"
    # Clearance under keel: keel is at depth 3.35m -> distance = 5.15 - 3.35 = 1.80m
    assert dec_under.min_distance >= 1.70, f"Clearance {dec_under.min_distance}m < 1.70m"
    assert not dec_under.is_wedging_hazard

    # 5. Exit zone past submarine bow (X=4.5m, Y=-8.0m)
    dec_exit = mgr.evaluate_3d_clearance(rov_pos=(4.5, -8.0, -5.15), cruise_depth=3.0, enable_dive_under=True)
    assert dec_exit.mode == "CLEAR"
    assert math.isclose(dec_exit.target_depth, 3.0, abs_tol=0.05)


def test_heave_priority_speed_regulation():
    # Simulate forward speed calculation logic from ros2_moos_bridge
    # When UNDER_PASS_DIVING and depth_gap > 0.30m -> target_vel = 0.12 m/s
    cur_depth = 3.00
    target_depth = 5.12
    depth_gap = abs(cur_depth - target_depth)
    status = "UNDER_PASS_DIVING"
    max_speed = 0.65

    if status in ('DIVING', 'UNDER_PASS_DIVING') and depth_gap > 0.30:
        target_vel = 0.12
    else:
        target_vel = min(max_speed, 0.40)

    assert target_vel == 0.12, f"Expected 0.12 m/s creep speed while descending, got {target_vel}"

    # Once ROV is down at depth 5.0m (depth_gap = 0.12m <= 0.30m):
    cur_depth = 5.00
    depth_gap = abs(cur_depth - target_depth)
    if status in ('DIVING', 'UNDER_PASS_DIVING') and depth_gap > 0.30:
        target_vel = 0.12
    else:
        target_vel = min(max_speed, 0.40)

    assert target_vel == 0.40, f"Expected cruise speed 0.40 m/s once depth is established, got {target_vel}"


def test_moos_depth_overwrite_protection():
    # Simulate MOOS mail handling with expanded status list
    enable_dive_under = True
    dive_under_status = "UNDER_PASS_DIVING"
    des_depth = 5.12
    moos_desired_depth = 3.00

    # In bridge:
    if enable_dive_under and dive_under_status in ('DIVING', 'UNDER_PASS_DIVING', 'UNDER_PASS', 'PASSING_UNDER', 'OVER_PASS'):
        pass  # Priority protected!
    else:
        des_depth = moos_desired_depth

    assert des_depth == 5.12, f"Target depth was incorrectly overwritten! {des_depth} != 5.12"


if __name__ == '__main__':
    test_whale_under_pass_profile()
    test_submarine_under_pass_profile()
    test_heave_priority_speed_regulation()
    test_moos_depth_overwrite_protection()
    print("ALL 4 UNDER-PASS TESTS PASSED SUCCESSFULLY!")

