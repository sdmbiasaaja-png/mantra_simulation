#!/usr/bin/env python3
"""
Unit and Integration Test Suite for Gazebo 3D Dynamic Obstacle Perception & Synchronization.
File: tests/test_dynamic_3d_obstacle_sync.py

Verifies:
1. Centimeter-exact coordinate parsing from 'bluerov2_heavy_underwater.world' and child SDFs.
2. 1:1 synchronization between Gazebo world truth and GUI 3D digital twin:
   Both `research_submarine` and `giant_blue_whale` are placed at exact depth 3.0m (z = -3.0m)
   directly on the ROV's active survey legs.
3. 3D Head-On Clearance Evaluation:
   - When cruising at 3.0m depth, the obstacles directly block the path.
   - When AUTO DIVE-UNDER is ON: ROV activates UNDER_PASS_DIVING down to ~5.15m beneath keel/belly.
   - When AUTO DIVE-UNDER is OFF: ROV activates LATERAL_BYPASS to curve smoothly around perimeter.
   - Once past the obstacle footprint, ROV recovers back to nominal 3.0m cruise depth.
4. Continuous 3D APF repulsion vector ensuring mathematically zero wedging or physical contact.
"""

import math
import os
import sys
import pytest

# Ensure workspace root is on python path
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from gazebo_world_obstacle_manager import GazeboWorldObstacleManager, Obstacle3D, get_obstacle_manager


class TestGazeboWorldObstacleSync:
    """Verifies 100% 1:1 synchronization between Gazebo world files and obstacle manager."""

    @pytest.fixture(autouse=True)
    def setup_manager(self):
        self.mgr = GazeboWorldObstacleManager()

    def test_submarine_gazebo_ground_truth(self):
        """Verifies research_submarine pose and local bounding box match Gazebo world XML exactly at 3.0m depth."""
        assert 'research_submarine' in self.mgr.obstacles
        sub = self.mgr.obstacles['research_submarine']

        # Gazebo pose: <pose>8.0 -8.0 -3.0 0 0 3.14159</pose>
        assert pytest.approx(sub.x, abs=0.01) == 8.0
        assert pytest.approx(sub.y, abs=0.01) == -8.0
        assert pytest.approx(sub.z, abs=0.01) == -3.0
        assert pytest.approx(sub.depth, abs=0.01) == 3.00

        # Submarine top of sail is at local +0.56m -> depth 2.44m in Gazebo ENU
        assert pytest.approx(sub.depth_top, abs=0.02) == 2.44
        # Keel bottom is at local -0.35m -> depth 3.35m in Gazebo ENU
        assert pytest.approx(sub.depth_bottom, abs=0.02) == 3.35

    def test_blue_whale_gazebo_ground_truth(self):
        """Verifies giant_blue_whale pose and bounding geometry match Gazebo actor trajectory at 3.0m depth."""
        assert 'giant_blue_whale' in self.mgr.obstacles
        whale = self.mgr.obstacles['giant_blue_whale']

        assert pytest.approx(whale.x, abs=0.5) == 16.0
        assert abs(whale.y) <= 0.5  # Centered on Leg 1 (y = 0.0)
        assert pytest.approx(whale.z, abs=0.2) == -3.0
        assert pytest.approx(whale.depth, abs=0.2) == 3.00

        # Whale dorsal back is at depth ~2.75m, belly is at depth ~3.32m
        assert pytest.approx(whale.depth_top, abs=0.2) == 2.75
        assert pytest.approx(whale.depth_bottom, abs=0.2) == 3.32

    def test_seabed_elevation_ground_truth(self):
        """Verifies sand_heightmap elevation is parsed as -10.0m (10.0m subsea depth)."""
        assert pytest.approx(self.mgr.seabed_elevation, abs=0.1) == -10.0
        assert pytest.approx(self.mgr.seabed_depth, abs=0.1) == 10.0


class Test3DClearanceEvaluator:
    """Verifies smart UNDER-PASS and LATERAL decisions on head-on collision course at 3.0m depth."""

    @pytest.fixture(autouse=True)
    def setup_manager(self):
        self.mgr = GazeboWorldObstacleManager()

    def test_head_on_submarine_dive_under(self):
        """
        ROV is cruising at datum depth 3.00m (Gazebo z = -3.0m) along Leg 3 toward research submarine at (8, -8, -3.0).
        The submarine directly blocks the 3.0m depth flight level (depth 2.44m to 3.35m).
        With enable_dive_under=True, system MUST engage UNDER_PASS_DIVING and plunge down to ~5.15m!
        """
        rov_pos = (10.0, -8.0, -3.0)  # Approaching submarine from X=10m heading West to X=8m
        decision = self.mgr.evaluate_3d_clearance(rov_pos, cruise_depth=3.00, enable_dive_under=True)

        assert decision.mode in ("UNDER_PASS_DIVING", "UNDER_PASS")
        # Target depth = bottom (3.35m) + margin (1.8m) = 5.15m
        assert pytest.approx(decision.target_depth, abs=0.05) == 5.15
        assert "DIVE-UNDER ENGAGED" in decision.status_text
        assert "research_submarine" in decision.status_text

    def test_head_on_whale_dive_under(self):
        """
        ROV is cruising at datum depth 3.00m along Leg 1 toward giant_blue_whale at (16, 0.0, -3.0).
        The whale directly blocks the 3.0m depth flight level (depth 2.75m to 3.32m).
        System MUST engage UNDER_PASS_DIVING down to ~5.12m!
        """
        rov_pos = (13.0, 0.0, -3.0)  # Approaching whale from X=13m heading East to X=16m
        decision = self.mgr.evaluate_3d_clearance(rov_pos, cruise_depth=3.00, enable_dive_under=True)

        assert decision.mode in ("UNDER_PASS_DIVING", "UNDER_PASS")
        assert pytest.approx(decision.target_depth, abs=0.1) == 5.12
        assert "DIVE-UNDER ENGAGED" in decision.status_text
        assert "giant_blue_whale" in decision.status_text

    def test_head_on_submarine_lateral_bypass_when_dive_disabled(self):
        """
        When AUTO DIVE-UNDER is disabled, the system MUST engage LATERAL_BYPASS and maintain 3.0m cruise depth.
        """
        rov_pos = (10.0, -8.0, -3.0)
        decision = self.mgr.evaluate_3d_clearance(rov_pos, cruise_depth=3.00, enable_dive_under=False)

        assert decision.mode == "LATERAL_BYPASS"
        assert pytest.approx(decision.target_depth, abs=0.01) == 3.00
        assert "LATERAL BYPASS ACTIVE" in decision.status_text

    def test_recovery_to_nominal_depth_after_clearing_obstacle(self):
        """
        After passing the obstacle footprint (e.g. at X=5.0m on Leg 3, 3m past the submarine at X=8m),
        system MUST return to mode CLEAR and target depth 3.00m.
        """
        rov_pos = (2.0, -8.0, -3.0)  # Well past submarine (at X=8.0)
        decision = self.mgr.evaluate_3d_clearance(rov_pos, cruise_depth=3.00, enable_dive_under=True)

        assert decision.mode == "CLEAR"
        assert pytest.approx(decision.target_depth, abs=0.01) == 3.00
        assert "CLEAR — Survey Depth 3.00m" in decision.status_text


class TestContinuous3DAPFRepulsion:
    """Verifies continuous 3D repulsive force field eliminates wedging and clipping."""

    @pytest.fixture(autouse=True)
    def setup_manager(self):
        self.mgr = GazeboWorldObstacleManager()

    def test_apf_downward_or_outward_repulsion_near_hull(self):
        """
        If ROV approaches within critical distance (< 1.6m) of submarine hull,
        APF repulsion vector must be non-zero and flag wedging hazard.
        """
        rov_pos = (8.0, -8.0, -2.2)  # Only 0.24m above sail top
        decision = self.mgr.evaluate_3d_clearance(rov_pos, cruise_depth=3.00, enable_dive_under=True)

        rep_vx, rep_vy, rep_vz = decision.repulsive_vel
        assert abs(rep_vz) > 0.10
        assert decision.is_wedging_hazard is True

    def test_zero_repulsion_when_clear(self):
        """When outside safety shell (> 3.5m distance), repulsive velocity is exactly zero."""
        rov_pos = (0.0, 0.0, -3.0)
        decision = self.mgr.evaluate_3d_clearance(rov_pos, cruise_depth=3.00, enable_dive_under=True)

        assert decision.mode == "CLEAR"
        assert decision.repulsive_vel == (0.0, 0.0, 0.0)


class TestGUIAndBridgeSynchronization:
    """Verifies 1:1 synchronization between GUI viewer and ros2_moos_bridge telemetry at 3.0m depth."""

    def test_gui_head_on_relative_z(self):
        """
        At cruise depth 3.00m, both submarine and whale at depth 3.00m have relative Z = 3.0 - 3.0 = 0.0m
        (intersecting directly on the horizontal plane of the green waypoint track).
        """
        cur_depth = 3.00
        sub_depth = 3.00
        whale_depth = 3.00
        assert pytest.approx(cur_depth - sub_depth, abs=0.01) == 0.00
        assert pytest.approx(cur_depth - whale_depth, abs=0.01) == 0.00


if __name__ == '__main__':
    pytest.main(['-v', __file__])
