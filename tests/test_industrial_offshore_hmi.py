#!/usr/bin/env python3
"""
Verification Suite for MANTRA ROV Industrial Offshore HMI (ISA-101 Refactor).
Covers:
1. Default `--mode sim` compatibility & `--mode real` complete Gazebo isolation (zero fake PWM).
2. Global E-STOP / KILL immediate disarm + ControlArbiter/Ros2MoosBridge latch + safe RESET E-STOP release.
3. Single Source of Truth for ARMED (/mavros/state immune to telemetry race) + Auto Black-Box CSV logger.
4. 500 ms Per-Source Stale Telemetry Watchdog & KPI visual dimming.
5. Continuous Unwrapped Tether Turns Counter across 0 <-> 360 deg & zero reset.
6. Contextual Control Law Panel (PID vs 18-State LQR-I + FF toggle) & Armed switch interlock.
7. Dual Theme (Dark Bridge & High-Contrast Sunlight), 1920x1080 zero-scrollbar budget, yaw wrap breaker,
   and static security/portability checks (direct argv subprocesses, zero local user paths).
"""

import glob
import math
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

WS_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if WS_ROOT not in sys.path:
    sys.path.insert(0, WS_ROOT)
sys.path.insert(0, os.path.join(WS_ROOT, "src", "moos_bridge", "moos_bridge"))
sys.path.insert(0, os.path.join(WS_ROOT, "src", "orca4", "orca_bringup", "scripts"))

import pytest
import rclpy
from mavros_msgs.msg import OverrideRCIn, State
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication, QLabel, QPushButton, QScrollArea, QStyle, QStyleOptionButton,
    QStyleOptionTab, QTabBar, QWidget,
)
from std_msgs.msg import Bool, String

import dashboard_control
import pid_tuner
from control_arbiter import ControlArbiter
from hmi.safety import break_yaw_wrap_segments
from ros2_moos_bridge import Ros2MoosBridge


class FakeRosLink:
    """Lightweight deterministic transport stub for fast headless PyQt5 unit tests."""

    def __init__(self):
        self.arm_calls = []
        self.mode_calls = []
        self.law_calls = []
        self.dive_under_calls = []
        self.estop_latched_calls = []
        self.speed_calls = []
        self.remote_params = []

    def trigger_estop(self):
        self.estop_latched_calls.append(True)
        self.mode_calls.append("MANUAL")
        self.arm_calls.append(False)

    def release_estop(self):
        self.estop_latched_calls.append(False)
        self.mode_calls.append("MANUAL")

    def set_arm(self, state: bool):
        self.arm_calls.append(bool(state))

    def set_mode(self, mode_name: str):
        self.mode_calls.append(str(mode_name))

    def set_controller_type(self, ctrl_type: str):
        self.law_calls.append(str(ctrl_type))

    def set_dive_under(self, enabled: bool):
        self.dive_under_calls.append(bool(enabled))

    def set_target_speed(self, spd: float):
        self.speed_calls.append(float(spd))

    def set_target_heading(self, hdg: float):
        pass

    def set_target_depth(self, dep: float):
        pass

    def set_hold_setpoint(self, x: float, y: float, z: float):
        pass

    def set_remote_params(self, node: str, params: dict):
        self.remote_params.append((node, dict(params)))
        return True


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["dashboard_control.py"])
    return app


@pytest.fixture(scope="module")
def ros_ctx():
    if not rclpy.ok():
        rclpy.init()
    yield


def test_cli_defaults_to_sim_and_pid_tuner_shim_exports():
    args_default = dashboard_control.parse_cli_args([])
    assert args_default.mode == "sim"
    assert args_default.theme == "dark"

    args_real = dashboard_control.parse_cli_args(["--mode", "real", "--theme", "light"])
    assert args_real.mode == "real"
    assert args_real.theme == "light"

    # Backward-compatible shim exports
    assert pid_tuner.PidTunerGui is dashboard_control.OffshoreControlWindow
    assert pid_tuner.DashboardControlGui is dashboard_control.OffshoreControlWindow
    assert pid_tuner.RovControlSystemGui is dashboard_control.OffshoreControlWindow


def test_estop_immediate_disarm_arbiter_latch_and_safe_release(qapp, ros_ctx):
    fake_ros = FakeRosLink()
    with tempfile.TemporaryDirectory() as tmpdir:
        win = dashboard_control.OffshoreControlWindow(
            op_mode="real", ros_link=fake_ros, blackbox_dir=tmpdir
        )
        try:
            win.update_state({"connected": True, "armed": True, "mode": "STABILIZE"})
            assert win.is_armed is True
            assert win.btn_reset_estop.isHidden() is True

            # 1. Press E-STOP: immediate disarm without dialog + latch True + show RESET E-STOP
            win.trigger_estop()
            assert win.estop_active is True
            assert win.is_armed is False
            assert fake_ros.estop_latched_calls[-1] is True
            assert fake_ros.arm_calls[-1] is False
            assert win.btn_reset_estop.isHidden() is False
            assert win.btn_arm.isEnabled() is False

            # Attempting to arm or switch mode while E-STOP is latched must be blocked
            arm_count_before = len(fake_ros.arm_calls)
            win.arm_motors(bypass_interlock=True)
            assert len(fake_ros.arm_calls) == arm_count_before

            # 2. Verify ControlArbiter & Ros2MoosBridge enforce E-STOP latch and RESET E-STOP release
            arbiter = ControlArbiter()
            bridge = Ros2MoosBridge()
            captured_rc = []
            arbiter.publisher.publish = lambda m: captured_rc.append(list(m.channels[:6]))
            try:
                arbiter.state_callback(State(connected=True, armed=True))
                arbiter.autonomous = True
                auto_rc = OverrideRCIn()
                auto_rc.channels = [1500, 1500, 1500, 1500, 1750, 1500] + [OverrideRCIn.CHAN_NOCHANGE] * 12
                arbiter.autonomous_callback(auto_rc)

                # Latch E-STOP on backend
                arbiter.estop_callback(Bool(data=True))
                bridge.autonomous_mode = True
                bridge.estop_cb(Bool(data=True))
                assert arbiter.estop_active is True
                assert bridge.estop_active is True
                assert bridge.autonomous_mode is False

                arbiter.publish_control()
                assert captured_rc[-1] == [1500, 1500, 1500, 1500, 1500, 1500]

                # Mode requests while latched must be ignored
                arbiter.mode_request_callback(String(data="AUTO_PRESISI"))
                assert arbiter.autonomous is False

                # 3. Operator presses RESET E-STOP -> latch clears cleanly back to safe DISARMED / MANUAL
                win.release_estop()
                assert win.estop_active is False
                assert fake_ros.estop_latched_calls[-1] is False
                assert win.btn_reset_estop.isHidden() is True
                assert win.is_armed is False
                assert win.btn_arm.isEnabled() is True

                arbiter.estop_callback(Bool(data=False))
                bridge.estop_cb(Bool(data=False))
                assert arbiter.estop_active is False
                assert arbiter.autonomous is False
                assert bridge.estop_active is False
                assert bridge.autonomous_mode is False
            finally:
                try:
                    if hasattr(bridge, "moos") and bridge.moos is not None:
                        bridge.moos.close(True)
                except Exception:
                    pass
                bridge.destroy_node()
                arbiter.destroy_node()
        finally:
            win.close()


def test_single_source_of_truth_armed_and_auto_blackbox(qapp):
    fake_ros = FakeRosLink()
    with tempfile.TemporaryDirectory() as tmpdir:
        win = dashboard_control.OffshoreControlWindow(
            op_mode="real", ros_link=fake_ros, blackbox_dir=tmpdir
        )
        try:
            # 1. /mavros/state reports ARMED -> starts Black-Box CSV automatically
            win.update_state({"connected": True, "armed": True, "mode": "STABILIZE"})
            assert win.is_armed is True
            assert win.blackbox.is_recording is True
            csv_path = win.blackbox.active_path
            assert csv_path is not None and os.path.isfile(csv_path)

            # Feed telemetry with conflicting armed=False -> MUST NOT override /mavros/state!
            win.update_telemetry({"time": 10.0, "armed": False, "depth": 2.5, "heading": 90.0, "speed": 0.6})
            assert win.is_armed is True
            assert win.blackbox.row_count == 1

            # 2. /mavros/state reports DISARMED -> closes Black-Box CSV cleanly
            win.update_state({"connected": True, "armed": False, "mode": "MANUAL"})
            assert win.is_armed is False
            assert win.blackbox.is_recording is False

            # Conflicting telemetry armed=True MUST NOT re-arm UI once /mavros/state is active!
            win.update_telemetry({"time": 10.5, "armed": True, "depth": 2.5, "heading": 92.0, "speed": 0.1})
            assert win.is_armed is False

            files = glob.glob(os.path.join(tmpdir, "mantra_blackbox_*.csv"))
            assert len(files) == 1
            with open(files[0], "r", encoding="utf-8") as f:
                lines = [ln.strip() for ln in f if ln.strip()]
            assert len(lines) == 2  # header + 1 armed telemetry row
        finally:
            win.close()


def test_stale_telemetry_watchdog_500ms_and_kpi_dimming(qapp):
    fake_ros = FakeRosLink()
    with tempfile.TemporaryDirectory() as tmpdir:
        win = dashboard_control.OffshoreControlWindow(
            op_mode="real", ros_link=fake_ros, blackbox_dir=tmpdir
        )
        try:
            win.watchdog.mark_received("telemetry", ts=100.0)
            win.run_system_watchdog(now=100.20)
            assert win.watchdog.telemetry_status(now=100.20) == "LIVE"
            assert win.kpi_depth.lbl_value.property("stale") == "false"
            assert win.kpi_depth.lbl_stale_tag.isHidden() is True

            # > 500 ms without packet -> STALE badge + dimmed KPI value
            win.run_system_watchdog(now=100.65)
            assert win.watchdog.telemetry_status(now=100.65) == "STALE"
            assert win.kpi_depth.lbl_value.property("stale") == "true"
            assert win.kpi_depth.lbl_stale_tag.isHidden() is False
            assert "STALE" in win.lbl_hud_heartbeat.text()

            # > 2.0 s -> LOST
            win.run_system_watchdog(now=102.50)
            assert win.watchdog.telemetry_status(now=102.50) == "LOST"
            assert win.kpi_depth.lbl_stale_tag.text() == "LOST"

            # Fresh telemetry packet restores LIVE immediately
            win.watchdog.mark_received("telemetry", ts=102.60)
            win.run_system_watchdog(now=102.65)
            assert win.watchdog.telemetry_status(now=102.65) == "LIVE"
            assert win.kpi_depth.lbl_value.property("stale") == "false"
        finally:
            win.close()


def test_tether_turns_unwrapped_counter_and_reset(qapp):
    fake_ros = FakeRosLink()
    with tempfile.TemporaryDirectory() as tmpdir:
        win = dashboard_control.OffshoreControlWindow(
            op_mode="real", ros_link=fake_ros, blackbox_dir=tmpdir
        )
        try:
            # Rotate +540 deg (+1.50 CW turns) across 0/360 boundary
            headings_cw = [0, 90, 180, 270, 355, 5, 90, 180]
            for idx, h in enumerate(headings_cw):
                win.update_telemetry({"time": 1.0 + idx * 0.1, "heading": h})
            assert abs(win.tether_tracker.turns - 1.50) < 1e-3
            assert win.lbl_tether_turns.text() == "+1.50 CW"

            # Continue another +180 deg -> +2.00 CW triggers warning severity
            win.update_telemetry({"time": 3.0, "heading": 270})
            win.update_telemetry({"time": 3.1, "heading": 0})
            assert abs(win.tether_tracker.turns - 2.00) < 1e-3
            assert win.tether_tracker.severity() == "warning"

            # Reset counter -> 0.00 NEUTRAL without jumping on next identical heading
            win.reset_tether_turns()
            assert abs(win.tether_tracker.turns) < 1e-6
            assert win.lbl_tether_turns.text() == "0.00 NEUTRAL"
            win.update_telemetry({"time": 3.2, "heading": 350})  # -10 deg CCW
            assert abs(win.tether_tracker.turns - (-10.0 / 360.0)) < 1e-3
        finally:
            win.close()


def test_contextual_law_panel_bridge_mapping_and_armed_interlock(qapp, ros_ctx):
    fake_ros = FakeRosLink()
    bridge = Ros2MoosBridge()
    with tempfile.TemporaryDirectory() as tmpdir:
        win = dashboard_control.OffshoreControlWindow(
            op_mode="sim", ros_link=fake_ros, blackbox_dir=tmpdir
        )
        try:
            # Default is CASCADED PID -> Page 0
            assert win.active_controller_type == "PID"
            assert win.law_panel.stack.currentIndex() == 0

            # Switch to 18-STATE LQR-I while disarmed -> Page 1, default FF=ON -> dispatches 'FF_LQRI'
            win.request_law_family_switch("LQRI")
            assert win.law_panel.stack.currentIndex() == 1
            assert win.law_panel.ff_enabled is True
            assert win.active_controller_type == "FF_LQRI"
            assert fake_ros.law_calls[-1] == "FF_LQRI"
            assert bridge.set_controller_type(fake_ros.law_calls[-1]) is True
            assert bridge.controller_type == "FF_LQRI"

            # Toggle FF -> OFF -> dispatches 'LQRI'
            win.law_panel.btn_ff_toggle.click()
            assert win.law_panel.ff_enabled is False
            assert win.active_controller_type == "LQRI"
            assert fake_ros.law_calls[-1] == "LQRI"
            assert bridge.set_controller_type(fake_ros.law_calls[-1]) is True
            assert bridge.controller_type == "LQRI"

            # Toggle FF -> ON -> dispatches 'FF_LQRI'
            win.law_panel.btn_ff_toggle.click()
            assert win.law_panel.ff_enabled is True
            assert win.active_controller_type == "FF_LQRI"

            # Armed Safety Interlock: switching law while ARMED opens confirmation bar first!
            win.update_state({"connected": True, "armed": True, "mode": "STABILIZE"})
            win.request_law_family_switch("PID")
            assert win.active_controller_type == "FF_LQRI"  # Not switched yet!
            assert win.law_interlock_bar.isHidden() is False

            # Confirm switch -> executes cleanly
            win.confirm_pending_law_switch()
            assert win.active_controller_type == "PID"
            assert win.law_panel.stack.currentIndex() == 0
            assert fake_ros.law_calls[-1] == "PID"
        finally:
            try:
                if hasattr(bridge, "moos") and bridge.moos is not None:
                    bridge.moos.close(True)
            except Exception:
                pass
            bridge.destroy_node()
            win.close()


def test_real_mode_isolation_dual_theme_and_1080p_zero_scrollbar(qapp):
    fake_ros = FakeRosLink()
    with tempfile.TemporaryDirectory() as tmpdir:
        # 1. Verify `--mode real` strips ALL Gazebo widgets & rejects fake synthesized PWMs
        win_real = dashboard_control.OffshoreControlWindow(
            op_mode="real", initial_theme="dark", ros_link=fake_ros, blackbox_dir=tmpdir
        )
        # 2. Verify `--mode sim` keeps Simulation Tools drawer
        win_sim = dashboard_control.OffshoreControlWindow(
            op_mode="sim", initial_theme="dark", ros_link=fake_ros, blackbox_dir=tmpdir
        )
        try:
            assert win_real.sim_tools_card is None
            assert not hasattr(win_real, "btn_return_origin")
            assert win_real.engineer_panel.btn_step_disturb is None
            assert win_real.tabs.currentIndex() == 0  # Pilot View default in real mode

            # Fake sim_estimate PWMs must be ignored in real mode
            win_real.update_thruster_meta({"pwms": [1700] * 8, "source": "sim_estimate"})
            assert win_real.thruster_diagram._has_data is False
            # Real rc_out PWMs are accepted
            win_real.update_thruster_meta({"pwms": [1880] * 8, "source": "rc_out"})
            assert win_real.thruster_diagram._has_data is True
            assert win_real.thruster_diagram.peak_load_pct > 85.0

            assert win_sim.sim_tools_card is not None
            assert hasattr(win_sim, "btn_return_origin")

            # 3. Smoke test rendering & 1920x1016 (GNOME 1080p client height) zero-scrollbar check
            for w in (win_real, win_sim):
                for theme in ("dark", "light"):
                    w.apply_theme(theme)
                    w.resize(1920, 1016)
                    w.show()
                    qapp.processEvents()
                    assert len(w.left_container.findChildren(QScrollArea)) == 0
                    assert w.left_container.minimumSizeHint().height() <= 860

                    expected_fig = "#ffffff" if theme == "light" else "#141921"
                    got_hex = matplotlib_rgb_to_hex(w.engineer_panel.fig_nav.get_facecolor())
                    assert got_hex == expected_fig
        finally:
            win_real.close()
            win_sim.close()


def _text_fit_errors(win):
    errors = []

    def check(widget, text, rect, kind):
        if not text:
            return
        if "\n" in text:
            errors.append(f"{kind}: multiline text requires a separate layout check: {text!r}")
            return
        metrics = widget.fontMetrics()
        width, height = metrics.horizontalAdvance(text), metrics.height()
        if width > rect.width() or height > rect.height():
            errors.append(
                f"{kind} {text!r}: text {width}x{height}, available "
                f"{rect.width()}x{rect.height()}"
            )

    for widget in win.findChildren(QWidget):
        if not widget.isVisible():
            continue
        if isinstance(widget, QPushButton):
            option = QStyleOptionButton()
            widget.initStyleOption(option)
            rect = widget.style().subElementRect(QStyle.SE_PushButtonContents, option, widget)
            if not widget.icon().isNull() or widget.menu() is not None:
                errors.append(f"button {widget.text()!r}: icon/menu text geometry not supported")
                continue
            check(widget, widget.text().replace("&&", "\0").replace("&", "").replace("\0", "&"), rect, "button")
        elif isinstance(widget, QLabel):
            text = widget.text()
            if not text or widget.wordWrap():
                continue
            if widget.textFormat() == Qt.RichText or (
                widget.textFormat() == Qt.AutoText and Qt.mightBeRichText(text)
            ):
                errors.append(f"label {text!r}: rich text requires document layout measurement")
                continue
            rect = widget.contentsRect().adjusted(widget.margin(), widget.margin(), -widget.margin(), -widget.margin())
            indent = widget.indent()
            if indent < 0:
                indent = widget.fontMetrics().horizontalAdvance("x") // 2 if widget.frameWidth() else 0
            if widget.alignment() & (Qt.AlignLeft | Qt.AlignRight):
                rect.setWidth(max(0, rect.width() - indent))
            check(widget, text, rect, "label")
        elif isinstance(widget, QTabBar):
            for index in range(widget.count()):
                if not widget.isTabVisible(index):
                    continue
                option = QStyleOptionTab()
                option.initFrom(widget)
                option.rect = widget.tabRect(index)
                option.text = widget.tabText(index)
                option.shape = widget.shape()
                if index == widget.currentIndex():
                    option.state |= QStyle.State_Selected
                rect = widget.style().subElementRect(QStyle.SE_TabBarTabText, option, widget)
                check(widget, widget.tabText(index).replace("&&", "\0").replace("&", "").replace("\0", "&"), rect, f"tab {index}")
    return errors


@pytest.mark.parametrize("size", [(1920, 1080), (1920, 1016)], ids=["1080p", "1016-client"])
@pytest.mark.parametrize("op_mode", ["sim", "real"])
@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize("tab_index", [0, 1, 2])
def test_cockpit_layout_matrix(qapp, tmp_path, op_mode, theme, tab_index, size):
    win = dashboard_control.OffshoreControlWindow(
        op_mode=op_mode, initial_theme=theme, ros_link=FakeRosLink(),
        blackbox_dir=str(tmp_path),
    )
    try:
        win.tabs.setCurrentIndex(tab_index)
        win.show()
        qapp.processEvents()
        win.resize(*size)
        qapp.processEvents()
        assert win.tabs.currentIndex() == tab_index
        assert (win.width(), win.height()) == size
        assert not win.left_container.findChildren(QScrollArea)
        errors = _text_fit_errors(win)
        if not 345 <= win.left_container.width() <= 360:
            errors.append(f"Sidebar width {win.left_container.width()} px is outside 345–360 px")
        for widget in (win.hud_header, win.left_container, win.tabs, win.btn_estop):
            assert widget.isVisible(), f"{widget} is not visible"
            parent = widget.parentWidget()
            while parent is not None and parent is not win:
                if parent.isVisible():
                    top_left = widget.mapTo(parent, widget.rect().topLeft())
                    bottom_right = widget.mapTo(parent, widget.rect().bottomRight())
                    if not (parent.rect().contains(top_left) and parent.rect().contains(bottom_right)):
                        errors.append(f"{widget} clipped by {parent} in {op_mode}/{theme}/tab {tab_index}")
                parent = parent.parentWidget()
        assert not errors, "Text clipping:\n" + "\n".join(errors)
    finally:
        win.close()
        qapp.processEvents()


def test_topbar_feedforward_control(qapp, tmp_path):
    fake_ros = FakeRosLink()
    win = dashboard_control.OffshoreControlWindow(
        op_mode="sim", ros_link=fake_ros, blackbox_dir=str(tmp_path)
    )
    try:
        win.show()
        win.btn_arch_lqri.click()
        qapp.processEvents()
        buttons = [button for button in win.hud_header.findChildren(QPushButton)
                   if "FF" in button.text().upper() or "FEEDFORWARD" in button.text().upper()]
        assert len(buttons) == 1, "Expected one feedforward control in the top bar"
        button = buttons[0]
        assert button.isVisible() and button.isEnabled()
        initial = win.law_panel.ff_enabled
        button.click()
        assert win.law_panel.ff_enabled is not initial
        assert fake_ros.law_calls[-1] == ("FF_LQRI" if not initial else "LQRI")
        button.click()
        assert win.law_panel.ff_enabled is initial
        assert fake_ros.law_calls[-1] == ("FF_LQRI" if initial else "LQRI")
    finally:
        win.close()
        qapp.processEvents()


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_ff_controls_bidirectional_sync_and_pid_disabled(qapp, tmp_path, theme):
    ros = FakeRosLink()
    win = dashboard_control.OffshoreControlWindow(
        op_mode="real", initial_theme=theme, ros_link=ros, blackbox_dir=str(tmp_path)
    )
    try:
        win.show()
        qapp.processEvents()
        chip = win.btn_ff_chip
        sidebar = win.law_panel.btn_ff_toggle
        assert win.active_controller_type == "PID"
        assert not chip.isEnabled()
        calls = list(ros.law_calls)
        chip.click()
        assert ros.law_calls == calls
        assert win.active_controller_type == "PID"

        win.btn_arch_lqri.click()
        assert chip.isEnabled() and sidebar.isVisible()
        assert win.active_controller_type == "FF_LQRI"
        assert win.law_panel.ff_enabled and "ON" in chip.text() and "ON" in sidebar.text()
        sidebar.click()
        assert not win.law_panel.ff_enabled and not win.ff_enabled
        assert "OFF" in chip.text() and "OFF" in sidebar.text()
        assert win.active_controller_type == ros.law_calls[-1] == "LQRI"
        chip.click()
        assert win.law_panel.ff_enabled and win.ff_enabled
        assert "ON" in chip.text() and "ON" in sidebar.text()
        assert win.active_controller_type == ros.law_calls[-1] == "FF_LQRI"
        assert "FF + LQR-I" in win.law_panel.lbl_lqri_dispatch.text()
        win.update_telemetry({"time": 1.0})
        assert "Law: FF + LQR-I" in win.engineer_panel.lbl_eng_summary.text()
        win.btn_arch_pid.click()
        assert win.active_controller_type == "PID" and not chip.isEnabled()
    finally:
        win.close()
        qapp.processEvents()


def test_armed_ff_interlock_cancel_confirm_and_return_to_active(qapp, tmp_path):
    ros = FakeRosLink()
    win = dashboard_control.OffshoreControlWindow(
        op_mode="real", ros_link=ros, blackbox_dir=str(tmp_path)
    )
    try:
        win.show()
        win.btn_arch_lqri.click()
        win.update_state({"connected": True, "armed": True, "mode": "STABILIZE"})
        qapp.processEvents()
        before = list(ros.law_calls)
        win.btn_ff_chip.click()
        assert win._pending_backend_law == "LQRI"
        assert not win.law_interlock_bar.isHidden()
        assert win.active_controller_type == "FF_LQRI"
        assert win.ff_enabled and win.law_panel.ff_enabled
        assert "ON" in win.btn_ff_chip.text() and "ON" in win.law_panel.btn_ff_toggle.text()
        assert ros.law_calls == before
        win.btn_cancel_law.click()
        assert win._pending_backend_law is None and win.law_interlock_bar.isHidden()
        assert win.active_controller_type == "FF_LQRI" and ros.law_calls == before

        win.law_panel.btn_ff_toggle.click()
        assert win._pending_backend_law == "LQRI" and ros.law_calls == before
        win.btn_confirm_law.click()
        assert win._pending_backend_law is None and win.law_interlock_bar.isHidden()
        assert win.active_controller_type == ros.law_calls[-1] == "LQRI"
        assert not win.ff_enabled and not win.law_panel.ff_enabled
        assert "OFF" in win.btn_ff_chip.text() and "OFF" in win.law_panel.btn_ff_toggle.text()

        before = list(ros.law_calls)
        win.btn_arch_pid.click()
        assert win._pending_backend_law == "PID" and ros.law_calls == before
        win.btn_arch_lqri.click()
        assert win._pending_backend_law is None and win.law_interlock_bar.isHidden()
        assert win.active_controller_type == "LQRI" and ros.law_calls == before

        win.btn_arch_pid.click()
        win.btn_confirm_law.click()
        assert win.active_controller_type == ros.law_calls[-1] == "PID"
        assert not win.btn_ff_chip.isEnabled()
        assert win._pending_backend_law is None and win.law_interlock_bar.isHidden()
    finally:
        win.close()
        qapp.processEvents()


@pytest.mark.parametrize("prior_request", [False, True], ids=["backend-unknown", "request-unconfirmed"])
def test_armed_reselect_optimistic_law_never_broadcasts_without_confirmation(
    qapp, tmp_path, prior_request
):
    ros = FakeRosLink()
    win = dashboard_control.OffshoreControlWindow(
        op_mode="real", ros_link=ros, blackbox_dir=str(tmp_path)
    )
    try:
        win.show()
        if prior_request:
            # FakeRosLink records requests but never reports backend acceptance.
            win.btn_arch_lqri.click()
            button = win.btn_arch_lqri
            target = "FF_LQRI"
        else:
            button = win.btn_arch_pid
            target = "PID"
        assert win.active_controller_type == target
        win.update_state({"connected": True, "armed": True, "mode": "STABILIZE"})
        before = list(ros.law_calls)
        button.click()
        qapp.processEvents()
        assert ros.law_calls == before, "Reselecting an unconfirmed local law broadcast while armed"
        if not win.law_interlock_bar.isHidden():
            assert win._pending_backend_law == target
            win.btn_confirm_law.click()
            assert ros.law_calls == before + [target]
    finally:
        win.close()
        qapp.processEvents()


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_armed_interlock_prompt_fits_1016_client(qapp, tmp_path, theme):
    ros = FakeRosLink()
    win = dashboard_control.OffshoreControlWindow(
        op_mode="real", initial_theme=theme, ros_link=ros, blackbox_dir=str(tmp_path)
    )
    try:
        win.show()
        qapp.processEvents()
        win.resize(1920, 1016)
        win.update_state({"connected": True, "armed": True, "mode": "STABILIZE"})
        win.btn_arch_lqri.click()
        qapp.processEvents()
        assert (win.width(), win.height()) == (1920, 1016)
        assert not win.law_interlock_bar.isHidden()
        for widget in (win.law_interlock_bar, win.lbl_interlock_prompt,
                       win.btn_confirm_law, win.btn_cancel_law):
            assert widget.isVisible()
            parent = widget.parentWidget()
            while parent is not None and parent is not win:
                assert parent.rect().contains(widget.mapTo(parent, widget.rect().topLeft()))
                assert parent.rect().contains(widget.mapTo(parent, widget.rect().bottomRight()))
                parent = parent.parentWidget()
        errors = _text_fit_errors(win)
        assert not errors, "Text clipping with interlock visible:\n" + "\n".join(errors)
        assert not ros.law_calls
    finally:
        win.close()
        qapp.processEvents()


def matplotlib_rgb_to_hex(rgba) -> str:
    r, g, b = [int(round(c * 255)) for c in rgba[:3]]
    return f"#{r:02x}{g:02x}{b:02x}"


def test_yaw_wrap_breaker_and_static_hygiene():
    # 1. Yaw wrap across 355 -> 5 deg inserts NaN break (zero vertical line)
    t_in = [0.0, 1.0, 2.0, 3.0]
    y_in = [350.0, 358.0, 4.0, 12.0]
    t_out, y_out = break_yaw_wrap_segments(t_in, y_in)
    assert len(y_out) == 5
    assert math.isnan(y_out[2])

    # 2. Static check across dashboard_control.py, pid_tuner.py, and hmi/*.py:
    #    0 occurrences of shell-enabled subprocesses or hardcoded user/UID paths
    target_files = [
        os.path.join(WS_ROOT, "dashboard_control.py"),
        os.path.join(WS_ROOT, "pid_tuner.py"),
    ] + glob.glob(os.path.join(WS_ROOT, "hmi", "*.py"))

    forbidden_shell = "shell" + "=True"
    forbidden_home = "/home/" + "syaamil"
    forbidden_uid = "/run/user/" + "1000"
    for path in target_files:
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
        assert forbidden_shell not in src, f"Forbidden shell invocation in {path}"
        assert forbidden_home not in src, f"Hardcoded user path in {path}"
        assert forbidden_uid not in src, f"Hardcoded UID path in {path}"
