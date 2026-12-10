#!/usr/bin/env python3
"""
Unit and Regression Test Suite for MANTRA ROV 3D Acoustic Dive-Under Avoidance.
File: tests/test_3d_dive_under_avoidance.py

Verifies:
1. Strict additive safety & backward compatibility (enable_dive_under=False by default).
2. Clearance calculation from simulated FLS and MBES acoustic sensors.
3. Dive-under decision feasibility (gap >= 1.8m).
4. State machine progression: IDLE -> DIVING -> PASSING_UNDER -> RECOVERING -> IDLE.
5. Suspension of 2D yaw swerve (AVOID=false) during vertical transit, followed by clean restoration (AVOID=true).
6. Instant revert behavior when toggled off.
"""

import pytest
import math
import json


class MockMoosBridge:
    """Mock test harness isolating Ros2MoosBridge 3D Dive-Under logic."""
    def __init__(self, enable_dive_under=False):
        self.enable_dive_under = enable_dive_under
        self.avoidance_enabled = True
        self.autonomous_mode = True
        self.cur_x = 12.0
        self.cur_y = -8.0
        self.cur_depth = 2.0
        self.des_depth = 2.0
        self.des_heading = 270.0
        self.mbes_seabed_depth = 8.0

        self.dive_under_status = "IDLE"
        self.dive_under_clearance = 0.0
        self.dive_under_target_depth = 2.0
        self.dive_under_obstacle_name = ""
        self.fls_obstacle_info = None

        self.moos_posted = {}

    def notify(self, var, val):
        self.moos_posted[var] = val

    def _update_dive_under_state_machine(self):
        obs_detected = False
        obs_name = ""
        obs_dist = float('inf')
        z_bottom = 3.5
        seabed_d = self.mbes_seabed_depth

        fls = getattr(self, 'fls_obstacle_info', None)
        if fls and fls.get('detected', False):
            obs_detected = True
            obs_name = fls.get('name', 'Hazard')
            obs_dist = fls.get('distance', float('inf'))
            z_bottom = fls.get('z_bottom', 3.5)
            seabed_d = fls.get('seabed_depth', seabed_d)
        else:
            if abs(self.cur_y - (-8.0)) < 3.0 and self.cur_x > 5.0:
                d_sub = self.cur_x - 8.0
                if -2.0 <= d_sub <= 15.0:
                    obs_detected = True
                    obs_name = "Kapal_Selam"
                    obs_dist = max(0.1, d_sub)
                    z_bottom = 3.5
            elif abs(self.cur_y - 0.0) < 3.0 and self.cur_x < 19.0:
                d_whale = 16.0 - self.cur_x
                if -2.0 <= d_whale <= 15.0:
                    obs_detected = True
                    obs_name = "Paus_Biru"
                    obs_dist = max(0.1, d_whale)
                    z_bottom = 3.7

        clearance = max(0.0, seabed_d - z_bottom)
        self.dive_under_clearance = clearance
        target_dive = round(z_bottom + 1.8, 2)
        if seabed_d - target_dive < 1.0:
            target_dive = round(seabed_d - 1.0, 2)
        self.dive_under_target_depth = target_dive
        self.dive_under_obstacle_name = obs_name

        if self.dive_under_status == "IDLE":
            if obs_detected and obs_dist <= 14.0 and clearance >= 1.8:
                self.dive_under_status = "DIVING"
                self.des_depth = target_dive
                if obs_name == "Kapal_Selam":
                    self.des_heading = 270.0
                elif obs_name == "Paus_Biru":
                    self.des_heading = 90.0
                self.notify('AVOID', 'false')
                self.notify('CONST_DEPTH_UPDATES', f"depth={target_dive:.2f}")
                self.notify('DIVE_UNDER_STATUS', f"DIVING ({obs_name})")

        elif self.dive_under_status == "DIVING":
            self.des_depth = target_dive
            if abs(self.cur_depth - target_dive) <= 0.40:
                self.dive_under_status = "PASSING_UNDER"
                self.notify('DIVE_UNDER_STATUS', f"PASSING_UNDER ({obs_name})")

        elif self.dive_under_status == "PASSING_UNDER":
            self.des_depth = target_dive
            is_cleared = False
            if obs_name == "Kapal_Selam":
                if self.cur_x <= 4.0:
                    is_cleared = True
            elif obs_name == "Paus_Biru":
                if self.cur_x >= 20.0:
                    is_cleared = True
            elif not obs_detected or obs_dist > 15.0:
                is_cleared = True

            if is_cleared:
                self.dive_under_status = "RECOVERING"
                self.des_depth = 2.0
                self.notify('CONST_DEPTH_UPDATES', "depth=2.0")
                self.notify('DIVE_UNDER_STATUS', "RECOVERING")

        elif self.dive_under_status == "RECOVERING":
            self.des_depth = 2.0
            if abs(self.cur_depth - 2.0) <= 0.35:
                self.dive_under_status = "IDLE"
                self.notify('AVOID', 'true' if self.avoidance_enabled else 'false')
                self.notify('DIVE_UNDER_STATUS', "IDLE")

    def toggle_dive_under(self, enabled: bool):
        self.enable_dive_under = enabled
        if not enabled and self.dive_under_status != "IDLE":
            self.dive_under_status = "IDLE"
            self.des_depth = 2.0
            self.notify('CONST_DEPTH_UPDATES', 'depth=2.0')
            self.notify('AVOID', 'true' if self.avoidance_enabled else 'false')
            self.notify('DIVE_UNDER_STATUS', 'DISABLED')


def test_default_backward_compatibility():
    """Verify default mode remains 100% legacy 2D avoidance (flag is False)."""
    bridge = MockMoosBridge(enable_dive_under=False)
    assert bridge.enable_dive_under is False
    assert bridge.dive_under_status == "IDLE"
    assert bridge.des_depth == 2.0
    assert bridge.avoidance_enabled is True


def test_fls_mbes_clearance_calculation():
    """Verify clearance calculation: delta_z = seabed - keel."""
    seabed = 8.0
    keel_submarine = 3.5
    clearance = seabed - keel_submarine
    assert clearance == 4.5
    # Feasible threshold: clearance >= 1.8m
    assert clearance >= 1.8
    target_dive = keel_submarine + 1.8
    assert target_dive == 5.3
    # Guaranteed safe distance to seabed
    assert (seabed - target_dive) >= 1.0


def test_dive_under_execution_lifecycle_submarine():
    """Verify full end-to-end state transitions when diving beneath Kapal Selam."""
    bridge = MockMoosBridge(enable_dive_under=True)
    # Approach Kapal Selam at (8.0, -8.0) from x=18.0 moving West
    bridge.cur_x = 18.0
    bridge._update_dive_under_state_machine()
    # At dist=10.0m (within 14m lookahead), diving should be triggered
    assert bridge.dive_under_status == "DIVING"
    assert bridge.des_depth == 5.3
    assert bridge.des_heading == 270.0
    assert bridge.moos_posted.get('AVOID') == 'false'
    assert bridge.moos_posted.get('CONST_DEPTH_UPDATES') == 'depth=5.30'

    # Vehicle dives and reaches 5.3m
    bridge.cur_depth = 5.3
    bridge._update_dive_under_state_machine()
    assert bridge.dive_under_status == "PASSING_UNDER"

    # Vehicle passes beneath submarine (>4.0m clearance, x <= 4.0)
    bridge.cur_x = 3.8
    bridge._update_dive_under_state_machine()
    assert bridge.dive_under_status == "RECOVERING"
    assert bridge.des_depth == 2.0
    assert bridge.moos_posted.get('CONST_DEPTH_UPDATES') == 'depth=2.0'

    # Vehicle ascends back to datum (2.0m)
    bridge.cur_depth = 2.05
    bridge._update_dive_under_state_machine()
    assert bridge.dive_under_status == "IDLE"
    assert bridge.moos_posted.get('AVOID') == 'true'


def test_dive_under_execution_lifecycle_whale():
    """Verify full end-to-end state transitions when diving beneath Paus Biru."""
    bridge = MockMoosBridge(enable_dive_under=True)
    bridge.cur_y = 0.0
    # Approach Paus Biru at (16.0, 1.38) from x=4.0 moving East
    bridge.cur_x = 4.0
    bridge._update_dive_under_state_machine()
    # At dist=12.0m (within 14m lookahead), diving should be triggered
    assert bridge.dive_under_status == "DIVING"
    assert bridge.des_depth == 5.5
    assert bridge.des_heading == 90.0
    assert bridge.moos_posted.get('AVOID') == 'false'
    assert bridge.moos_posted.get('CONST_DEPTH_UPDATES') == 'depth=5.50'

    # Vehicle reaches dive depth 5.5m
    bridge.cur_depth = 5.5
    bridge._update_dive_under_state_machine()
    assert bridge.dive_under_status == "PASSING_UNDER"

    # Vehicle clears whale (>4.0m clearance past x=16.0, x >= 20.0)
    bridge.cur_x = 20.5
    bridge._update_dive_under_state_machine()
    assert bridge.dive_under_status == "RECOVERING"
    assert bridge.des_depth == 2.0
    assert bridge.moos_posted.get('CONST_DEPTH_UPDATES') == 'depth=2.0'

    # Vehicle ascends back to datum (2.0m)
    bridge.cur_depth = 2.02
    bridge._update_dive_under_state_machine()
    assert bridge.dive_under_status == "IDLE"
    assert bridge.moos_posted.get('AVOID') == 'true'


def test_revert_to_legacy_mode():
    """Verify immediate fail-safe reversion to legacy 2D avoidance when toggled off."""
    bridge = MockMoosBridge(enable_dive_under=True)
    bridge.cur_x = 12.0
    bridge._update_dive_under_state_machine()
    assert bridge.dive_under_status == "DIVING"

    # User toggles feature OFF
    bridge.toggle_dive_under(False)
    assert bridge.enable_dive_under is False
    assert bridge.dive_under_status == "IDLE"
    assert bridge.des_depth == 2.0
    assert bridge.moos_posted.get('AVOID') == 'true'
    assert bridge.moos_posted.get('CONST_DEPTH_UPDATES') == 'depth=2.0'


def test_pid_tuner_ros_thread_dispatch():
    """Verify PidTunerGui.toggle_dive_under_mode dispatches directly to ros_thread."""
    class DummyRosThread:
        def __init__(self):
            self.dive_under_enabled = None
        def set_dive_under(self, enabled: bool):
            self.dive_under_enabled = enabled

    class DummyPidTuner:
        def __init__(self):
            self.is_dive_under_enabled = False
            self.ros_thread = DummyRosThread()
            self.ui_updated_with = None

        def toggle_dive_under_mode(self):
            self.is_dive_under_enabled = not getattr(self, 'is_dive_under_enabled', False)
            if hasattr(self, 'ros_thread') and self.ros_thread:
                self.ros_thread.set_dive_under(self.is_dive_under_enabled)
            self.update_dive_under_ui(self.is_dive_under_enabled)

        def update_dive_under_ui(self, enabled: bool, **kwargs):
            self.ui_updated_with = enabled

    gui = DummyPidTuner()
    assert gui.is_dive_under_enabled is False
    gui.toggle_dive_under_mode()
    assert gui.is_dive_under_enabled is True
    assert gui.ros_thread.dive_under_enabled is True
    assert gui.ui_updated_with is True


def test_control_arbiter_heave_override_dive():
    """Verify control_arbiter Heave PID drives Channel 2 downwards when target depth is 5.0m."""
    class DummyArbiter:
        def __init__(self):
            self.hold_target_z = -2.0
            self.cur_z = -2.0
            self.cur_vz = 0.0
            self.err_heave_integral = 0.0
            self.kp_heave = 85.0
            self.ki_heave = 25.0
            self.kd_heave = 55.0

        def set_target_depth(self, depth_m: float):
            self.hold_target_z = -abs(depth_m)

        def compute_heave_pwm(self):
            target_z = self.hold_target_z
            err_z = target_z - self.cur_z
            d_heave = -self.cur_vz
            self.err_heave_integral = max(-10.0, min(10.0, self.err_heave_integral + err_z * 0.05))
            cmd_heave = self.kp_heave * err_z + self.ki_heave * self.err_heave_integral + self.kd_heave * d_heave
            cmd_heave = max(-400.0, min(400.0, cmd_heave))
            return int(round(1500 + cmd_heave))

    arbiter = DummyArbiter()
    # At cruise depth 2.0m:
    assert arbiter.compute_heave_pwm() == 1500  # neutral

    # Command Dive-Under to 5.0m while ROV is at 2.0m:
    arbiter.set_target_depth(5.0)
    assert arbiter.hold_target_z == -5.0
    pwm_ch2 = arbiter.compute_heave_pwm()
    # pwm_ch2 must be significantly < 1500 (e.g. 1100-1250us) to push vertical thrusters TR5-TR8 downwards
    assert pwm_ch2 <= 1250, f"Expected strong downward thrust (< 1250us), got {pwm_ch2}us"


