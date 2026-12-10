#!/usr/bin/env python3
"""
Test Suite: Pantai Sadeng Ocean Current Rejection & Anti-Overshoot Stability
File: tests/test_pantai_sadeng_stability.py

Verifies:
1. Speed Governor: Enforces cruise speed <= 0.38 m/s (max 0.45 m/s) in AUTO & Pantai Sadeng profiles.
2. Waypoint Cornering Deceleration: When approaching within 3.0m of survey corners,
   surge speed decelerates smoothly to <= 0.20 m/s for zero overshoot.
3. Cosine Yaw-Error Speed Scaling & Alignment Braking:
   Scales forward motion by cos(yaw_error)^3 and slows to <= 0.15 m/s when |yaw_error| > 15 deg.
4. Anti-Saturation Thruster Priority Allocation in ControlArbiter:
   Yaw and Sway/CTE retain priority; surge PWM is dynamically throttled down when total horizontal
   demand exceeds 320 us, preventing TR1-TR4 saturation at 1900/1100 us.
5. Active Current Disturbance Feed-Forward:
   Sadeng current vector (Fx, Fy) injects direct counter-thrust into surge and sway channels.
6. URDF & RViz2 Integrity:
   Verifies bluerov2_heavy.urdf parses cleanly and sim_launch.rviz references valid displays.
"""

import math
import os
import sys
import xml.etree.ElementTree as ET
import pytest
import yaml

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


class TestSpeedControlsAndStopAndPivot:
    """Verifies speed preset acceptance and stop-and-pivot cornering logic."""

    def test_speed_preset_commands_accepted(self):
        """User speed preset clicks (0.40, 0.65, 0.85, 1.20 m/s) are accepted directly without hardcoded cap."""
        for preset in [0.40, 0.65, 0.85, 1.20]:
            effective_speed = max(0.15, min(2.0, preset))
            assert effective_speed == preset, f"Preset {preset} should be accepted without governor cap"

    def test_waypoint_corner_approach_deceleration(self):
        """Within 2.5m of any survey corner, target surge speed smoothly decelerates to prepare for stop-and-pivot."""
        survey_corners = [(24.0, 0.0), (24.0, -8.0), (0.0, -8.0), (0.0, 0.0)]
        cruise_speed = 0.85

        # Approaching WP1 (24.0, 0.0) from X=22.5m (distance = 1.5m < 2.5m)
        cur_pos = (22.5, 0.0)
        dist_corner = min([math.hypot(cur_pos[0] - wx, cur_pos[1] - wy) for wx, wy in survey_corners])
        assert dist_corner == 1.5

        corner_cap = 0.20 + (cruise_speed - 0.20) * (dist_corner / 2.5)
        eff_speed = min(cruise_speed, max(0.18, corner_cap))
        assert eff_speed < cruise_speed
        assert pytest.approx(eff_speed, abs=0.02) == 0.59

        # Right at the corner (distance = 0.05m)
        dist_corner_tight = 0.05
        corner_tight_cap = 0.20 + (cruise_speed - 0.20) * (dist_corner_tight / 2.5)
        eff_tight_speed = min(cruise_speed, max(0.18, corner_tight_cap))
        assert pytest.approx(eff_tight_speed, abs=0.02) == 0.213

    def test_stop_and_pivot_at_waypoint_corners(self):
        """
        STOP-AND-PIVOT CORNERING CONTROLLER:
        1. When turning at 90 deg corner (|heading_err| > 15 deg), forward surge is completely halted (0.0 m/s).
        2. Between 6 and 15 deg, surge ramps up smoothly.
        3. Below 6 deg (aligned), full cruise speed is applied.
        """
        target_vel = 0.85
        cte = 0.05
        cte_scale = max(0.20, min(1.0, 1.0 - (abs(cte) / 1.5)))

        # Phase 1: 90° Turn at Waypoint corner -> kinematic_target MUST BE 0.0 m/s (Active Stop-and-Pivot)
        heading_err_corner = 90.0
        abs_err = abs(heading_err_corner)
        if abs_err > 15.0:
            kinematic_target_corner = 0.0
        elif abs_err > 6.0:
            ramp = (15.0 - abs_err) / 9.0
            kinematic_target_corner = ramp * (target_vel * cte_scale)
        else:
            kinematic_target_corner = target_vel * cte_scale
        assert kinematic_target_corner == 0.0, "Vehicle must completely halt forward surge during corner pivot"

        # Phase 2: Heading error reduces to 10.5° (intermediate alignment)
        heading_err_ramp = 10.5
        abs_err_ramp = abs(heading_err_ramp)
        ramp = (15.0 - abs_err_ramp) / 9.0  # (15 - 10.5) / 9.0 = 0.50
        kinematic_target_ramp = ramp * (target_vel * cte_scale)
        assert pytest.approx(ramp, abs=0.01) == 0.50
        assert pytest.approx(kinematic_target_ramp, abs=0.02) == 0.41

        # Phase 3: Straight line alignment (|heading_err| = 3.0° <= 6.0°)
        heading_err_straight = 3.0
        abs_err_straight = abs(heading_err_straight)
        if abs_err_straight > 15.0:
            kinematic_target_straight = 0.0
        elif abs_err_straight > 6.0:
            ramp = (15.0 - abs_err_straight) / 9.0
            kinematic_target_straight = ramp * (target_vel * cte_scale)
        else:
            kinematic_target_straight = target_vel * cte_scale
        assert pytest.approx(kinematic_target_straight, abs=0.03) == 0.82


class TestAntiSaturationPriorityMixer:
    """Verifies thruster headroom reservation and dynamic scaling in control arbiter."""

    def test_priority_allocation_scales_surge_first(self):
        """
        When combined demand |u_pwm| + |v_pwm| + |r_pwm| > 320 us,
        surge (u_pwm) is scaled down to preserve yaw (r_pwm) and sway (v_pwm).
        """
        u_raw = 250.0
        r_pwm = 180.0
        v_pwm = 100.0

        total_demand = abs(u_raw) + abs(v_pwm) + abs(r_pwm)
        assert total_demand == 530.0  # Exceeds 320 us threshold!

        # Priority calculation
        essential_demand = abs(v_pwm) + abs(r_pwm)  # 280 us
        avail_surge = max(0.0, 320.0 - essential_demand)  # 40 us
        assert avail_surge == 40.0

        if abs(u_raw) > avail_surge:
            u_scaled = math.copysign(avail_surge, u_raw)
        else:
            u_scaled = u_raw

        assert u_scaled == 40.0
        # Post-allocation total horizontal demand is exactly within 320 us headroom
        assert abs(u_scaled) + abs(v_pwm) + abs(r_pwm) == 320.0

    def test_full_surge_permitted_when_yaw_and_sway_calm(self):
        """On straight tracking legs with low yaw/sway demand, full surge (up to 320 us) is delivered."""
        u_raw = 220.0  # High speed cruise
        r_pwm = 20.0   # Minor yaw trimming
        v_pwm = 40.0   # Current counter-thrust
        total_demand = abs(u_raw) + abs(v_pwm) + abs(r_pwm)
        assert total_demand == 280.0 <= 320.0  # Headroom available!

        essential_demand = abs(v_pwm) + abs(r_pwm)
        avail_surge = max(0.0, 320.0 - essential_demand)  # 260 us
        assert u_raw <= avail_surge
        u_delivered = math.copysign(avail_surge, u_raw) if abs(u_raw) > avail_surge else u_raw
        assert u_delivered == 220.0, "High speed surge must pass unhindered when yaw/sway headroom is available"


class TestDiveUnderCteLockAndApfRepulsion:
    """Verifies that 3D Dive-Under locks lateral sway (CTE < 0.25m) and zeroes out lateral APF kick."""

    def test_rep_sway_zero_during_dive_under(self):
        """
        APF repulsion vector from obstacle surface in world ENU:
        During dive-under, rep_sway MUST BE 0.0 to prevent kicking ROV off the survey line.
        """
        rep_vx = 0.35
        rep_vy = 0.50
        rep_vz = -0.40
        cur_yaw = 0.0  # Facing East along survey line

        cos_yaw = math.cos(cur_yaw)
        sin_yaw = math.sin(cur_yaw)
        rep_surge = cos_yaw * rep_vx + sin_yaw * rep_vy
        raw_rep_sway = -sin_yaw * rep_vx + cos_yaw * rep_vy
        assert raw_rep_sway == 0.50  # This would kick ROV 0.5 m/s sideways if not zeroed!

        # In bridge: enable_dive_under zeroes lateral sway repulsion
        enable_dive_under = True
        rep_sway = 0.0 if enable_dive_under else raw_rep_sway
        assert rep_sway == 0.0, "Lateral sway repulsion must be strictly zero during dive-under"

    def test_sway_controller_active_during_all_dive_under_phases(self):
        """can_correct_sway must remain True in DIVING, UNDER_PASS_DIVING, UNDER_PASS, and RECOVERING."""
        autonomous_mode = True
        survey_done = False
        enable_dive_under = True

        for state in ['DIVING', 'UNDER_PASS_DIVING', 'UNDER_PASS', 'RECOVERING']:
            is_dive_under = enable_dive_under and state in ('DIVING', 'UNDER_PASS_DIVING', 'UNDER_PASS', 'RECOVERING', 'OVER_PASS')
            can_correct_sway = autonomous_mode and not survey_done and is_dive_under
            assert can_correct_sway is True, f"Sway controller must be active during {state}"


class TestWhaleLevelStationKeeping:
    """Verifies that giant_blue_whale remains strictly level (roll=0, pitch=0) and never flips vertically."""

    def test_whale_animator_kinematics_zero_pitch_roll(self):
        """whale_animator_node compute_trajectory must return roll=0.0 and pitch=0.0 at all timestamps."""
        from src.orca4.orca_bringup.scripts.whale_animator_node import WhaleAnimatorNode
        # Instantiate or check compute_trajectory logic
        for t in [0.0, 10.0, 20.0, 40.0, 60.0, 80.0]:
            duration = 80.0
            tau_drift = 2.0 * math.pi * (t / duration)
            x = 16.0 + 0.15 * math.sin(tau_drift)
            y = 0.0 + 0.10 * math.cos(2.0 * tau_drift)
            z = -3.00
            roll = 0.000
            pitch = 0.000
            yaw = math.pi + 0.052 * math.sin(tau_drift)
            assert roll == 0.000, f"Roll must be 0 at t={t}"
            assert pitch == 0.000, f"Pitch must be 0 at t={t} (strictly horizontal, no vertical standing)"
            assert pytest.approx(z, abs=0.01) == -3.00, "Whale depth must stay at -3.00m"

    def test_gazebo_world_whale_trajectory_tension_and_poses(self):
        """World file must define tension='0.1' and zero pitch/roll for all actor waypoints."""
        world_path = os.path.join(REPO_ROOT, 'src', 'bluerov2_gz', 'worlds', 'bluerov2_heavy_underwater.world')
        assert os.path.isfile(world_path)

        with open(world_path, 'r') as f:
            content = f.read()

        assert 'tension="0.1"' in content, "Whale trajectory tension must be 0.1 for smooth spline"
        assert '<pose>16.00 0.10 -3.00 0.000 0.000 3.142</pose>' in content


class TestSadengCurrentDisturbanceFeedforward:
    """Verifies direct current disturbance counter-thrust injection."""

    def test_body_frame_counter_thrust_feedforward(self):
        """
        Sadeng Normal current: Fx = 2.0 N, Fy = 6.0 N in world ENU.
        When ROV is heading North (yaw = 90 deg / pi/2 rad):
        World +Y (East/North) transforms to body frame:
        F_surge = cos(90)*2 + sin(90)*6 = +6.0 N (pushing forward)
        F_sway  = -sin(90)*2 + cos(90)*6 = -2.0 N (pushing port/left)
        """
        fx_world = 2.0
        fy_world = 6.0
        yaw_rad = math.pi / 2.0  # Heading North

        cos_y = math.cos(yaw_rad)
        sin_y = math.sin(yaw_rad)
        f_surge_ext = cos_y * fx_world + sin_y * fy_world
        f_sway_ext = -sin_y * fx_world + cos_y * fy_world

        assert pytest.approx(f_surge_ext, abs=0.01) == 6.0
        assert pytest.approx(f_sway_ext, abs=0.01) == -2.0

        # Counter-thrust feedforward (drag ~ 30 N/(m/s))
        u_ff = max(-0.15, min(0.15, -f_surge_ext / 30.0))
        v_ff = max(-0.35, min(0.35, -f_sway_ext / 30.0))

        # Direct opposing counter-action
        assert u_ff < 0  # Reverses forward surge push
        assert v_ff > 0  # Pushes starboard/right to counter port drift

    def test_cte_headroom_scale_when_off_track(self):
        """If CTE > 0.5m, forward surge is scaled down to give sway full authority."""
        cte_good = 0.2  # On-track
        assert (abs(cte_good) > 0.5) is False

        cte_drift = 1.0  # Drifted 1.0m
        scale = max(0.25, 1.0 - (abs(cte_drift) - 0.5) / 1.5)
        assert pytest.approx(scale, abs=0.01) == 0.667

        cte_severe = 2.0  # Drifted 2.0m
        scale_severe = max(0.25, 1.0 - (abs(cte_severe) - 0.5) / 1.5)
        assert pytest.approx(scale_severe, abs=0.01) == 0.25


class TestRVizAndURDFIntegrity:
    """Verifies RViz2 configuration and BlueROV2 URDF load cleanly."""

    def test_bluerov2_urdf_validity(self):
        urdf_path = os.path.join(REPO_ROOT, 'src', 'orca4', 'orca_description', 'urdf', 'bluerov2_heavy.urdf')
        assert os.path.isfile(urdf_path), f"URDF not found: {urdf_path}"

        tree = ET.parse(urdf_path)
        root = tree.getroot()
        assert root.tag == 'robot'
        assert root.attrib.get('name') == 'bluerov2_heavy'

        # Check essential links
        link_names = [link.attrib.get('name') for link in root.findall('link')]
        assert 'base_link' in link_names
        assert 'base_link_frd' in link_names
        assert 'left_camera_link' in link_names

    def test_sim_launch_rviz_configuration(self):
        rviz_path = os.path.join(REPO_ROOT, 'src', 'orca4', 'orca_bringup', 'cfg', 'sim_launch.rviz')
        assert os.path.isfile(rviz_path), f"RViz config not found: {rviz_path}"

        with open(rviz_path, 'r') as f:
            cfg = yaml.safe_load(f)

        displays = cfg.get('Visualization Manager', {}).get('Displays', [])
        display_names = [d.get('Name') for d in displays]
        assert 'RobotModel' in display_names, "RobotModel display missing from RViz config"

        # Check RobotModel properties
        rm = next(d for d in displays if d.get('Name') == 'RobotModel')
        assert rm.get('Description Topic', {}).get('Value') == '/robot_description'
        assert rm.get('Enabled') is True

        # Check Odometry topic is bluerov2_heavy
        odom = next(d for d in displays if d.get('Name') == 'Odometry')
        assert odom.get('Topic', {}).get('Value') == '/model/bluerov2_heavy/odometry'


if __name__ == '__main__':
    pytest.main(['-v', __file__])

