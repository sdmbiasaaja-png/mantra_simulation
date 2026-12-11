"""
MANTRA ROV — Industrial Offshore Ground Control Console (ISA-101 / OpenBridge).
Main Window orchestrating:
- Strict `--mode real` vs `--mode sim` hardware/simulation isolation
- Permanent Global E-STOP / KILL (F12 / Ctrl+K) + Safe RESET E-STOP Latch Release
- Hold-to-Confirm ARM Interlock & Armed Control-Law Switch Interlock
- Single Source of Truth ARMED (/mavros/state primary) + Auto Black-Box CSV Logger
- 500 ms Per-Source Stale Telemetry Watchdog with KPI visual dimming
- Contextual Control Law Selector (Cascaded PID vs 18-State LQR-I + Fossen FF toggle)
- Pilot View (Optical HUD + Tactical Map/Sonar + Tether Counter + 8-Thruster Vector Map)
- Engineer View (Wrap-safe Attitude/Velocity, 2D Track/Hold, Step Response + 300 DPI Export)
- 100% Functional Dual Theme (Dark Bridge & High-Contrast Sunlight)
"""

import collections
import json
import math
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from typing import Any, Deque, Dict, List, Optional

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QImage, QKeySequence
from PyQt5.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QShortcut,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .blackbox import BlackBoxRecorder
from .camera_hud import CameraHudWidget
from .health import SubseaHealthModel
from .law_panel import ContextualLawPanel
from .plots import EngineerPlotsPanel
from .safety import ControlLawMapper, StaleWatchdog
from .tether import TetherTurnsTracker
from .thruster_diagram import ThrusterTopDownWidget
from .tokens import (
    build_console_qss,
    register_application_fonts,
    resolve_alert_sound,
    resolve_spinbox_icons,
    spawn_reaped,
)
from .widgets import (
    HoldConfirmButton,
    SectionCard,
    VitalKpiCard,
    make_spinbox,
    repolish,
    set_badge,
    set_variant,
)

try:
    from mantra_3d_viewer import PMarineCanvas, RVizSonarCanvas, TacticalViewportWidget
except Exception:
    PMarineCanvas = None
    RVizSonarCanvas = None
    TacticalViewportWidget = None


def safe_float(val: Any, default: float = 0.0) -> float:
    try:
        f = float(val)
        return f if math.isfinite(f) else default
    except (TypeError, ValueError):
        return default


class OffshoreControlWindow(QMainWindow):
    """Canonical ISA-101 Offshore Control System Main Window for MANTRA ROV."""

    params_fetched_signal = pyqtSignal(dict)

    def __init__(
        self,
        op_mode: str = "sim",
        initial_theme: str = "dark",
        camera_topic: str = "",
        ros_link: Optional[Any] = None,
        blackbox_dir: Optional[str] = None,
    ):
        super().__init__()
        register_application_fonts()

        self.ws_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        self.op_mode = "real" if str(op_mode).lower().strip() == "real" else "sim"
        self.current_theme = "light" if str(initial_theme).lower().strip() == "light" else "dark"
        default_cam = "/camera/image_raw" if self.op_mode == "real" else "/stereo_left"
        self.camera_topic = camera_topic.strip() if camera_topic else default_cam

        mode_title = "OFFSHORE HARDWARE" if self.op_mode == "real" else "SIL SIMULATION"
        self.setWindowTitle(f"MANTRA ROV — Subsea Control Console [{mode_title}]")
        self.setWindowFlags(
            Qt.Window
            | Qt.WindowTitleHint
            | Qt.WindowSystemMenuHint
            | Qt.WindowMinimizeButtonHint
            | Qt.WindowMaximizeButtonHint
            | Qt.WindowCloseButtonHint
        )

        screen = QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            tw = min(1600, max(1120, int(avail.width() * 0.88)))
            th = min(980, max(760, int(avail.height() * 0.90)))
            tx = avail.x() + max(20, (avail.width() - tw) // 2)
            ty = avail.y() + max(20, (avail.height() - th) // 2)
            self.setGeometry(tx, ty, tw, th)
        else:
            self.setGeometry(40, 40, 1440, 900)
        self.setMinimumSize(960, 560)

        # Core safety, health, tether & black-box engines
        self.watchdog = StaleWatchdog(telemetry_stale_sec=0.50, critical_lost_sec=2.00)
        self.health_model = SubseaHealthModel(op_mode=self.op_mode)
        self.tether_tracker = TetherTurnsTracker(warn_turns=2.0, crit_turns=3.5)
        self.blackbox = BlackBoxRecorder(log_dir=blackbox_dir)

        # Operational state
        self.estop_active: bool = False
        self.is_armed: bool = False
        self.motors_armed: bool = False
        self._mavros_state_received: bool = False
        self.fcu_connected: bool = False
        self.moos_online: bool = False
        self.is_dive_under_enabled: bool = False

        self.current_control_mode: str = "MANUAL"
        self.active_law_family: str = "PID"          # 'PID' or 'LQRI'
        self.ff_enabled: bool = True                 # Default ON when switching to 18-State LQR-I
        self.active_controller_type: str = "PID"     # Backend code: 'PID' | 'LQRI' | 'FF_LQRI'
        self._pending_backend_law: Optional[str] = None

        self.audio_alarm_enabled: bool = True
        self.last_audio_alarm_time: float = 0.0
        self._leak_flash_phase: bool = False
        self.rain_fx_active: bool = False

        # Bounded time-series ring buffers (180 s @ 20 Hz = 3600 samples, zero leak)
        self.max_points = 3600
        self.t0: Optional[float] = None
        self.times: Deque[float] = collections.deque(maxlen=self.max_points)
        self.headings: Deque[float] = collections.deque(maxlen=self.max_points)
        self.des_headings: Deque[float] = collections.deque(maxlen=self.max_points)
        self.depths: Deque[float] = collections.deque(maxlen=self.max_points)
        self.des_depths: Deque[float] = collections.deque(maxlen=self.max_points)
        self.speeds: Deque[float] = collections.deque(maxlen=self.max_points)
        self.des_speeds: Deque[float] = collections.deque(maxlen=self.max_points)
        self.raw_x: Deque[float] = collections.deque(maxlen=self.max_points)
        self.raw_y: Deque[float] = collections.deque(maxlen=self.max_points)
        self.raw_depth: Deque[float] = collections.deque(maxlen=self.max_points)
        self.dx_cm: Deque[float] = collections.deque(maxlen=self.max_points)
        self.dy_cm: Deque[float] = collections.deque(maxlen=self.max_points)
        self.dz_cm: Deque[float] = collections.deque(maxlen=self.max_points)

        # Live vehicle telemetry snapshot
        self.ref_x: Optional[float] = None
        self.ref_y: Optional[float] = None
        self.ref_depth: Optional[float] = None
        self.cur_x: float = 0.0
        self.cur_y: float = 0.0
        self.cur_depth: float = 0.0
        self.cur_des_depth: float = 2.0
        self.cur_seabed_depth: float = 10.0
        self.cur_altitude: float = 10.0
        self.cur_roll: float = 0.0
        self.cur_pitch: float = 0.0
        self.cur_heading: float = 0.0
        self.cur_des_heading: float = 0.0
        self.cur_speed: float = 0.0
        self.cur_des_speed: float = 0.0
        self.cur_cte: float = 0.0
        self.cur_yaw_err: float = 0.0
        self.cur_thrusters: List[int] = [1500] * 8
        self._plots_dirty: bool = False

        # Step test state
        self.step_test_active: bool = False
        self.step_test_type: Optional[str] = None
        self.step_test_t0: Optional[float] = None
        self.step_test_duration: float = 10.0
        self.step_target_val: float = 0.0
        self.step_baseline_val: float = 0.0

        # Debounce timer for cruise speed spinbox
        self._speed_debounce_timer = QTimer(self)
        self._speed_debounce_timer.setSingleShot(True)
        self._speed_debounce_timer.timeout.connect(self._flush_debounced_speed)
        self._pending_speed_val: Optional[float] = None

        # Spinbox arrow icons
        (
            self._spin_up_dark,
            self._spin_down_dark,
            self._spin_up_light,
            self._spin_down_light,
        ) = resolve_spinbox_icons(self.ws_dir)

        # Build UI & apply theme
        self._init_ui()
        self.apply_theme(self.current_theme)

        # Transport setup (injectable for headless unit tests)
        self._owns_ros_thread = ros_link is None
        if ros_link is None:
            from .ros_link import Ros2Listener
            self.ros_thread = Ros2Listener(op_mode=self.op_mode, camera_topic=self.camera_topic)
        else:
            self.ros_thread = ros_link

        self._wire_ros_signals()
        if self._owns_ros_thread and hasattr(self.ros_thread, "start"):
            self.ros_thread.start()
            self.params_fetched_signal.connect(self.on_params_fetched)
            threading.Thread(target=self.fetch_params_worker, daemon=True).start()

        # Decoupled UI timers: Plot redraw ~16.7 Hz (60 ms), Watchdog 10 Hz (100 ms), Clock 1 Hz
        self.plot_timer = QTimer(self)
        self.plot_timer.timeout.connect(self.update_plots)
        self.plot_timer.start(60)

        self.watchdog_timer = QTimer(self)
        self.watchdog_timer.timeout.connect(self.run_system_watchdog)
        self.watchdog_timer.start(100)

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_hud_clock)
        self.clock_timer.start(1000)

        self.append_event_log(f"Console initialized in {self.op_mode.upper()} mode ({self.current_theme.upper()} theme).")

    # =========================================================================
    # UI CONSTRUCTION (ISA-101 ZERO-SCROLLBAR 1920x1080 LAYOUT)
    # =========================================================================
    def _init_ui(self) -> None:
        central = QWidget()
        central.setObjectName("centralWidget")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(5)

        # Safety & Window Keyboard Shortcuts
        QShortcut(QKeySequence("F11"), self, self.toggle_maximize)
        QShortcut(QKeySequence("Ctrl+Q"), self, self.close)
        QShortcut(QKeySequence("F12"), self, self.trigger_estop)
        QShortcut(QKeySequence("Ctrl+K"), self, self.trigger_estop)

        # ---------------------------------------------------------------------
        # ROW 1: TOP COMMAND, CONTROL LAW & PERMANENT E-STOP BAR (42 px)
        # ---------------------------------------------------------------------
        self.hud_header = QFrame()
        self.hud_header.setProperty("role", "header")
        hdr = QHBoxLayout(self.hud_header)
        hdr.setContentsMargins(10, 4, 10, 4)
        hdr.setSpacing(8)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        self.lbl_brand_title = QLabel("MANTRA ROV — OFFSHORE CONTROL CONSOLE")
        self.lbl_brand_title.setProperty("role", "brand_title")
        self.lbl_brand_title.setMinimumWidth(480)
        self.lbl_brand_sub = QLabel("6-DOF Subsea Control & Telemetry System")
        self.lbl_brand_sub.setProperty("role", "brand_sub")
        self.lbl_brand_sub.setMinimumWidth(430)
        brand_col.addWidget(self.lbl_brand_title)
        brand_col.addWidget(self.lbl_brand_sub)
        hdr.addLayout(brand_col)

        self.lbl_mode_pill = QLabel()
        if self.op_mode == "real":
            set_badge(self.lbl_mode_pill, "MODE: REAL HARDWARE", "nominal")
        else:
            set_badge(self.lbl_mode_pill, "MODE: SIL SIM", "sim")
        hdr.addWidget(self.lbl_mode_pill)

        # Validated 2-Architecture Control Law Selector
        law_box = QFrame()
        law_box.setProperty("role", "well")
        law_lay = QHBoxLayout(law_box)
        law_lay.setContentsMargins(6, 2, 6, 2)
        law_lay.setSpacing(4)
        lbl_law = QLabel("LAW:")
        lbl_law.setProperty("role", "card_title")
        self.btn_arch_pid = QPushButton("CASCADED PID")
        self.btn_arch_pid.setMinimumWidth(165)
        set_variant(self.btn_arch_pid, "active")
        self.btn_arch_pid.clicked.connect(lambda: self.request_law_family_switch("PID"))

        self.btn_arch_lqri = QPushButton("18-STATE LQR-I")
        self.btn_arch_lqri.setMinimumWidth(170)
        set_variant(self.btn_arch_lqri, "default")
        self.btn_arch_lqri.clicked.connect(lambda: self.request_law_family_switch("LQRI"))

        law_lay.addWidget(lbl_law)
        law_lay.addWidget(self.btn_arch_pid)
        law_lay.addWidget(self.btn_arch_lqri)
        self.btn_ff_chip = QPushButton("FF: N/A")
        self.btn_ff_chip.setToolTip("Requested feedforward: not applicable to PID; backend state not confirmed")
        self.btn_ff_chip.clicked.connect(lambda: self.on_ff_toggled(not self.ff_enabled))
        law_lay.addWidget(self.btn_ff_chip)
        self.btn_ff_chip.setEnabled(False)
        hdr.addWidget(law_box)

        # Center Dynamic Status Banner
        self.lbl_system_status = QLabel("STANDBY — Awaiting Telemetry Stream")
        self.lbl_system_status.setAlignment(Qt.AlignCenter)
        set_badge(self.lbl_system_status, "STANDBY — Awaiting Telemetry Stream", "neutral")
        hdr.addWidget(self.lbl_system_status, 1)

        # Alarm, Theme & Clock
        self.btn_audio_toggle = QPushButton("ALARM: ON")
        set_variant(self.btn_audio_toggle, "default")
        self.btn_audio_toggle.clicked.connect(self.toggle_audio_alarm)
        hdr.addWidget(self.btn_audio_toggle)

        self.btn_theme_toggle = QPushButton("THEME: DARK")
        self.btn_theme_toggle.setToolTip("Toggle between Dark Bridge Mode and High-Contrast Sunlight Mode")
        self.btn_theme_toggle.clicked.connect(self.toggle_theme)
        hdr.addWidget(self.btn_theme_toggle)

        self.lbl_hud_clock = QLabel(datetime.now().strftime("%H:%M:%S"))
        set_badge(self.lbl_hud_clock, self.lbl_hud_clock.text(), "neutral")
        hdr.addWidget(self.lbl_hud_clock)

        # Safe RESET E-STOP Button (only visible while E-STOP latch is active)
        self.btn_reset_estop = QPushButton("RESET E-STOP")
        set_variant(self.btn_reset_estop, "estop_reset")
        self.btn_reset_estop.setToolTip("Release E-STOP latch back to safe DISARMED / MANUAL state")
        self.btn_reset_estop.setVisible(False)
        self.btn_reset_estop.clicked.connect(self.release_estop)
        hdr.addWidget(self.btn_reset_estop)

        # Permanent Global E-STOP / KILL Button (Top-Right across ALL tabs)
        self.btn_estop = QPushButton("E-STOP / KILL [F12]")
        set_variant(self.btn_estop, "estop")
        self.btn_estop.setToolTip("IMMEDIATE DISARM + Latch 1500 us Neutral PWM (Shortcuts: F12 / Ctrl+K)")
        self.btn_estop.clicked.connect(self.trigger_estop)
        hdr.addWidget(self.btn_estop)

        root.addWidget(self.hud_header)

        # ---------------------------------------------------------------------
        # ROW 2: SUBSEA VEHICLE HEALTH & OBSERVABILITY STRIP (28 px)
        # ---------------------------------------------------------------------
        self.health_strip = QFrame()
        self.health_strip.setProperty("role", "health_strip")
        hs = QHBoxLayout(self.health_strip)
        hs.setContentsMargins(8, 3, 8, 3)
        hs.setSpacing(6)

        self.lbl_health_leak = QLabel()
        self.lbl_health_batt = QLabel()
        self.lbl_health_temp = QLabel()
        self.lbl_hud_heartbeat = QLabel()
        self.lbl_health_ekf = QLabel()
        self.lbl_health_blackbox = QLabel()

        for badge in (
            self.lbl_health_leak,
            self.lbl_health_batt,
            self.lbl_health_temp,
            self.lbl_hud_heartbeat,
            self.lbl_health_ekf,
            self.lbl_health_blackbox,
        ):
            hs.addWidget(badge)
        hs.addStretch(1)
        root.addWidget(self.health_strip)
        self._refresh_health_badges()

        # ---------------------------------------------------------------------
        # INLINE ARMED LAW-SWITCH INTERLOCK BANNER (Hidden by default)
        # ---------------------------------------------------------------------
        self.law_interlock_bar = QFrame()
        self.law_interlock_bar.setProperty("role", "well")
        ib = QHBoxLayout(self.law_interlock_bar)
        ib.setContentsMargins(10, 3, 10, 3)
        ib.setSpacing(8)
        self.lbl_interlock_prompt = QLabel("THRUSTERS ARMED — Confirm control law transition?")
        self.lbl_interlock_prompt.setProperty("role", "mono_readout")
        self.btn_confirm_law = QPushButton("Confirm Law Switch")
        set_variant(self.btn_confirm_law, "amber")
        self.btn_confirm_law.clicked.connect(self.confirm_pending_law_switch)
        self.btn_cancel_law = QPushButton("Cancel")
        self.btn_cancel_law.clicked.connect(self.cancel_pending_law_switch)
        ib.addWidget(self.lbl_interlock_prompt, 1)
        ib.addWidget(self.btn_confirm_law)
        ib.addWidget(self.btn_cancel_law)
        self.law_interlock_bar.setVisible(False)
        root.addWidget(self.law_interlock_bar)

        # ---------------------------------------------------------------------
        # MAIN COCKPIT SPLITTER: LEFT OPERATIONS SIDEBAR | RIGHT VIEWPORT TABS
        # ---------------------------------------------------------------------
        self.main_splitter = QSplitter(Qt.Horizontal)
        self.main_splitter.setChildrenCollapsible(False)
        root.addWidget(self.main_splitter, 1)

        # =====================================================================
        # LEFT OPERATIONS SIDEBAR (ZERO SCROLLBAR AT 1920x1080)
        # =====================================================================
        self.left_container = QWidget()
        self.scroll_area = self.left_container
        self.left_container.setMinimumWidth(350)
        self.left_container.setMaximumWidth(360)
        left_lay = QVBoxLayout(self.left_container)
        left_lay.setContentsMargins(0, 0, 4, 0)
        left_lay.setSpacing(5)
        self.main_splitter.addWidget(self.left_container)

        # 1. PROPULSION INTERLOCK & FLIGHT MODES
        card_prop = SectionCard("Propulsion & Flight Mode")
        self.lbl_motor_status = QLabel()
        self.lbl_motor_status.setAlignment(Qt.AlignCenter)
        set_badge(self.lbl_motor_status, "THRUSTERS DISARMED (SAFE)", "neutral")
        card_prop.body_layout.addWidget(self.lbl_motor_status)

        arm_row = QHBoxLayout()
        arm_row.setSpacing(5)
        self.btn_arm = HoldConfirmButton("ARM (Hold 0.6s)", hold_ms=550, variant="emerald")
        self.btn_arm.setToolTip("Press and hold for 0.6 seconds to ARM thrusters (Safety Interlock)")
        self.btn_arm.confirmed.connect(lambda: self.arm_motors(bypass_interlock=True))
        self.btn_disarm = QPushButton("DISARM")
        set_variant(self.btn_disarm, "crimson")
        self.btn_disarm.setEnabled(False)
        self.btn_disarm.clicked.connect(self.disarm_motors)
        arm_row.addWidget(self.btn_arm)
        arm_row.addWidget(self.btn_disarm)
        card_prop.body_layout.addLayout(arm_row)

        self.lbl_current_mode = QLabel("Active Mode: MANUAL PILOT")
        self.lbl_current_mode.setProperty("role", "mono_readout")
        card_prop.body_layout.addWidget(self.lbl_current_mode)

        mode_grid = QGridLayout()
        mode_grid.setSpacing(4)
        self.btn_mode_manual = QPushButton("Manual")
        set_variant(self.btn_mode_manual, "active")
        self.btn_mode_manual.clicked.connect(lambda: self.set_rov_mode("MANUAL"))

        self.btn_mode_hold = QPushButton("3D Hold")
        self.btn_mode_hold.clicked.connect(lambda: self.set_rov_mode("HOLD"))

        self.btn_mode_prec = QPushButton("Waypoint")
        self.btn_mode_prec.clicked.connect(lambda: self.set_rov_mode("AUTO_PRESISI"))

        self.btn_mode_fast = QPushButton("Fast Cruise")
        self.btn_mode_fast.clicked.connect(lambda: self.set_rov_mode("AUTO_FAST"))

        mode_grid.addWidget(self.btn_mode_manual, 0, 0)
        mode_grid.addWidget(self.btn_mode_hold, 0, 1)
        mode_grid.addWidget(self.btn_mode_prec, 1, 0)
        mode_grid.addWidget(self.btn_mode_fast, 1, 1)
        card_prop.body_layout.addLayout(mode_grid)
        left_lay.addWidget(card_prop)

        # 2. CRUISE VELOCITY & SUBSEA DATUM (1 spinbox + 3 segmented presets)
        card_spd = SectionCard("Cruise Speed & Subsea Datum")
        spd_top = QHBoxLayout()
        spd_top.setSpacing(5)
        lbl_spd = QLabel("m/s:")
        lbl_spd.setProperty("role", "field_label")
        self.spin_flight_speed = make_spinbox(0.15, 1.50, 0.05, 2, 0.65)
        self.spin_flight_speed.valueChanged.connect(self.set_cruise_speed_val)
        self.btn_reset_ref = QPushButton("Zero")
        self.btn_reset_ref.setToolTip("Set current ROV position as relative (0, 0, 0) datum")
        self.btn_reset_ref.clicked.connect(self.reset_reference_point)
        spd_top.addWidget(lbl_spd)
        spd_top.addWidget(self.spin_flight_speed)
        spd_top.addWidget(self.btn_reset_ref)
        card_spd.body_layout.addLayout(spd_top)

        seg_row = QHBoxLayout()
        seg_row.setSpacing(4)
        self.btn_spd_slow = QPushButton("Slow 0.40")
        self.btn_spd_cruise = QPushButton("Mid 0.65")
        set_variant(self.btn_spd_cruise, "active")
        self.btn_spd_max = QPushButton("Max 1.20")
        self.btn_spd_slow.clicked.connect(lambda: self.set_cruise_speed_val(0.40))
        self.btn_spd_cruise.clicked.connect(lambda: self.set_cruise_speed_val(0.65))
        self.btn_spd_max.clicked.connect(lambda: self.set_cruise_speed_val(1.20))
        seg_row.addWidget(self.btn_spd_slow)
        seg_row.addWidget(self.btn_spd_cruise)
        seg_row.addWidget(self.btn_spd_max)
        card_spd.body_layout.addLayout(seg_row)

        self.lbl_pos_dev = QLabel("Datum: (0.00, 0.00, 0.00) m  |  d3D: 0.0 cm")
        self.lbl_pos_dev.setProperty("role", "mono_readout")
        self.lbl_pos_dev.setWordWrap(True)
        card_spd.body_layout.addWidget(self.lbl_pos_dev)
        left_lay.addWidget(card_spd)

        # 3. 3D ACOUSTIC AVOIDANCE
        self.dive_under_card = SectionCard("3D Obstacle Avoidance")
        self.btn_toggle_dive_under = QPushButton("3D Dive-Under: OFF (2D Lateral)")
        self.btn_toggle_dive_under.clicked.connect(self.toggle_dive_under_mode)
        self.lbl_dive_under_status = QLabel("Mode: 2D Lateral Swerve | Seabed: 10.0 m")
        self.lbl_dive_under_status.setProperty("role", "mono_readout")
        self.lbl_dive_under_status.setWordWrap(True)
        self.dive_under_card.body_layout.addWidget(self.btn_toggle_dive_under)
        self.dive_under_card.body_layout.addWidget(self.lbl_dive_under_status)
        left_lay.addWidget(self.dive_under_card)

        # 4. CONTEXTUAL CONTROL LAW PANEL (PID vs 18-STATE LQR-I + FF)
        self.law_panel = ContextualLawPanel()
        self.law_panel.ffToggled.connect(self.on_ff_toggled)
        self.law_panel.applyYawPidRequested.connect(self.apply_yaw_pid)
        self.law_panel.applyDepthPidRequested.connect(self.apply_depth_pid)
        self.law_panel.applySpeedPidRequested.connect(self.apply_speed)
        self.law_panel.applyHoldPidRequested.connect(self.apply_hold_pid)
        self.law_panel.loadSadengHoldRequested.connect(self.load_sadeng_hold_gains)
        self.law_panel.restoreDefaultsRequested.connect(self.reset_to_optimal_defaults)
        self.law_panel.loadPresetRequested.connect(self.load_pid_preset_dialog)
        self.law_panel.savePresetRequested.connect(self.save_pid_preset_dialog)
        left_lay.addWidget(self.law_panel)

        # Expose direct spinbox attributes for backward compatibility
        self.spin_kp_yaw = self.law_panel.spin_kp_yaw
        self.spin_ki_yaw = self.law_panel.spin_ki_yaw
        self.spin_kd_yaw = self.law_panel.spin_kd_yaw
        self.spin_max_yaw_rate = self.law_panel.spin_max_yaw_rate
        self.spin_kp_depth = self.law_panel.spin_kp_depth
        self.spin_ki_depth = self.law_panel.spin_ki_depth
        self.spin_kd_depth = self.law_panel.spin_kd_depth
        self.spin_max_depth_rate = self.law_panel.spin_max_depth_rate
        self.spin_kp_speed = self.law_panel.spin_kp_speed
        self.spin_ki_speed = self.law_panel.spin_ki_speed
        self.spin_kd_speed = self.law_panel.spin_kd_speed
        self.spin_max_speed = self.law_panel.spin_max_speed
        self.spin_kp_surge = self.law_panel.spin_kp_surge
        self.spin_ki_surge = self.law_panel.spin_ki_surge
        self.spin_kd_surge = self.law_panel.spin_kd_surge
        self.spin_kp_sway = self.law_panel.spin_kp_sway
        self.spin_ki_sway = self.law_panel.spin_ki_sway
        self.spin_kd_sway = self.law_panel.spin_kd_sway
        self.spin_kp_heave = self.law_panel.spin_kp_heave
        self.spin_ki_heave = self.law_panel.spin_ki_heave
        self.spin_kd_heave = self.law_panel.spin_kd_heave
        self.spin_kp_hold_yaw = self.law_panel.spin_kp_hold_yaw
        self.spin_ki_hold_yaw = self.law_panel.spin_ki_hold_yaw
        self.spin_kd_hold_yaw = self.law_panel.spin_kd_hold_yaw

        # 5. SIMULATION TOOLS (STRICTLY OMITTED IN `--mode real`!)
        self.sim_tools_card: Optional[SectionCard] = None
        if self.op_mode == "sim":
            self.sim_tools_card = SectionCard("Simulation Tools (Gazebo SIL)")
            sim_r1 = QHBoxLayout()
            sim_r1.setSpacing(4)
            self.btn_return_origin = QPushButton("Reset Spawn")
            self.btn_return_origin.setToolTip("Teleport ROV back to Gazebo spawn origin (0, 0, -2 m)")
            self.btn_return_origin.clicked.connect(self.return_to_origin)

            self.btn_zero_current = QPushButton("0 N")
            self.btn_zero_current.setToolTip("Set simulated current to 0 N")
            self.btn_zero_current.clicked.connect(lambda: self.set_current_gui("STOP"))

            self.btn_rain_fx = QPushButton("Rain: OFF")
            self.btn_rain_fx.clicked.connect(self.toggle_rain_fx)

            sim_r1.addWidget(self.btn_return_origin)
            sim_r1.addWidget(self.btn_zero_current)
            sim_r1.addWidget(self.btn_rain_fx)
            self.sim_tools_card.body_layout.addLayout(sim_r1)

            sim_r2 = QHBoxLayout()
            sim_r2.setSpacing(4)
            btn_sd_norm = QPushButton("Normal")
            btn_sd_norm.setToolTip("Sadeng normal conditions")
            btn_sd_norm.clicked.connect(lambda: self.set_sadeng_condition("NORMAL"))
            btn_sd_wind = QPushButton("Windy")
            btn_sd_wind.setToolTip("Sadeng windy conditions")
            btn_sd_wind.clicked.connect(lambda: self.set_sadeng_condition("BERANGIN"))
            btn_sd_rain = QPushButton("Storm")
            btn_sd_rain.setToolTip("Sadeng storm conditions")
            btn_sd_rain.clicked.connect(lambda: self.set_sadeng_condition("HUJAN"))
            sim_r2.addWidget(btn_sd_norm)
            sim_r2.addWidget(btn_sd_wind)
            sim_r2.addWidget(btn_sd_rain)
            self.sim_tools_card.body_layout.addLayout(sim_r2)

            self.lbl_curr_status = QLabel("Sim Current: 0.0 N (Calm)")
            self.lbl_curr_status.setProperty("role", "mono_readout")
            self.sim_tools_card.body_layout.addWidget(self.lbl_curr_status)
            left_lay.addWidget(self.sim_tools_card)

        left_lay.addStretch(1)

        # =====================================================================
        # RIGHT MAIN WORKSPACE TABS: PILOT VIEW | ENGINEER VIEW | 3D DIGITAL TWIN
        # =====================================================================
        self.tabs = QTabWidget()
        self.tabs.setUsesScrollButtons(True)
        self.tabs.tabBar().setElideMode(Qt.ElideNone)
        self.main_splitter.addWidget(self.tabs)
        self.main_splitter.setStretchFactor(0, 0)
        self.main_splitter.setStretchFactor(1, 1)

        # --- TAB 0: PILOT VIEW ---
        self.pilot_tab = QWidget()
        pilot_split = QSplitter(Qt.Horizontal)
        pilot_split.setChildrenCollapsible(False)
        pilot_outer = QVBoxLayout(self.pilot_tab)
        pilot_outer.setContentsMargins(4, 4, 4, 4)
        pilot_outer.addWidget(pilot_split, 1)

        # Pilot Left (65%): Live Camera HUD + Vital KPI Strip + Event Log
        p_left = QWidget()
        p_left_lay = QVBoxLayout(p_left)
        p_left_lay.setContentsMargins(0, 0, 4, 0)
        p_left_lay.setSpacing(5)

        self.camera_hud = CameraHudWidget(op_mode=self.op_mode, camera_topic=self.camera_topic)
        self.camera_hud.open3dRequested.connect(lambda: self.tabs.setCurrentIndex(2))
        p_left_lay.addWidget(self.camera_hud, 4)

        kpi_strip = QHBoxLayout()
        kpi_strip.setSpacing(6)
        self.kpi_depth = VitalKpiCard("Depth", "m", "0.00")
        self.kpi_altitude = VitalKpiCard("Altitude", "m", "10.00")
        self.kpi_heading = VitalKpiCard("Heading", "deg", "000.0")
        self.kpi_speed = VitalKpiCard("Speed", "m/s", "0.00")
        self._vital_kpis = [self.kpi_depth, self.kpi_altitude, self.kpi_heading, self.kpi_speed]
        for kpi in self._vital_kpis:
            kpi_strip.addWidget(kpi)
        p_left_lay.addLayout(kpi_strip)

        log_card = SectionCard("FCU & Mission Event Log")
        self.event_log = QPlainTextEdit()
        self.event_log.setReadOnly(True)
        self.event_log.setMaximumBlockCount(200)
        self.event_log.setFixedHeight(88)
        log_card.body_layout.addWidget(self.event_log)
        p_left_lay.addWidget(log_card)

        pilot_split.addWidget(p_left)

        # Pilot Right (35%): Tactical Map / Ping360 Sonar + Tether Turns + 8-Thruster Vector Map
        p_right = QWidget()
        p_right.setMinimumWidth(330)
        p_right_lay = QVBoxLayout(p_right)
        p_right_lay.setContentsMargins(4, 0, 0, 0)
        p_right_lay.setSpacing(5)

        map_card = SectionCard("Tactical Map & Acoustic Sonar")
        map_btn_row = QHBoxLayout()
        map_btn_row.setSpacing(4)
        self.btn_pilot_map = QPushButton("Survey Map")
        set_variant(self.btn_pilot_map, "active")
        self.btn_pilot_sonar = QPushButton("Ping360 Sonar")
        map_btn_row.addWidget(self.btn_pilot_map)
        map_btn_row.addWidget(self.btn_pilot_sonar)
        map_card.body_layout.addLayout(map_btn_row)

        self.pilot_tactical_stack = QStackedWidget()
        self.pilot_map_canvas = PMarineCanvas() if PMarineCanvas is not None else QLabel("Map Viewport Unavailable")
        if hasattr(self.pilot_map_canvas, "gotoRequested"):
            self.pilot_map_canvas.gotoRequested.connect(self._on_map_goto_requested)
        self.pilot_sonar_canvas = RVizSonarCanvas() if RVizSonarCanvas is not None else QLabel("Sonar Viewport Unavailable")
        self.pilot_tactical_stack.addWidget(self.pilot_map_canvas)
        self.pilot_tactical_stack.addWidget(self.pilot_sonar_canvas)
        self.pilot_tactical_stack.setMinimumHeight(210)
        map_card.body_layout.addWidget(self.pilot_tactical_stack, 1)

        self.btn_pilot_map.clicked.connect(lambda: self._switch_pilot_tactical(0))
        self.btn_pilot_sonar.clicked.connect(lambda: self._switch_pilot_tactical(1))
        p_right_lay.addWidget(map_card, 3)

        # Tether Turns Card
        tether_card = SectionCard("Umbilical Tether Turns")
        t_row = QHBoxLayout()
        t_row.setSpacing(6)
        self.lbl_tether_turns = QLabel()
        set_badge(self.lbl_tether_turns, "0.00 NEUTRAL", "nominal")
        self.btn_reset_tether = QPushButton("Reset 0")
        self.btn_reset_tether.clicked.connect(self.reset_tether_turns)
        t_row.addWidget(self.lbl_tether_turns, 1)
        t_row.addWidget(self.btn_reset_tether)
        tether_card.body_layout.addLayout(t_row)
        p_right_lay.addWidget(tether_card)

        # 8-Thruster T200 Top-Down Vector Diagram
        thr_card = SectionCard("Propulsion Vector Load (T1 - T8)")
        self.thruster_diagram = ThrusterTopDownWidget(op_mode=self.op_mode)
        thr_card.body_layout.addWidget(self.thruster_diagram, 1)
        p_right_lay.addWidget(thr_card, 3)

        pilot_split.addWidget(p_right)
        pilot_split.setStretchFactor(0, 65)
        pilot_split.setStretchFactor(1, 35)
        self.tabs.addTab(self.pilot_tab, "Pilot View")

        # --- TAB 1: ENGINEER VIEW ---
        self.engineer_panel = EngineerPlotsPanel(op_mode=self.op_mode, max_points=self.max_points)
        self.engineer_panel.open3dTwinRequested.connect(lambda: self.tabs.setCurrentIndex(2))
        self.engineer_panel.stepTestRequested.connect(self.start_step_test)
        self.engineer_panel.stopStepTestRequested.connect(self.stop_step_test)
        self.tabs.addTab(self.engineer_panel, "Engineer View")

        # --- TAB 2: 3D DIGITAL TWIN ---
        self.twin_tab = QWidget()
        twin_lay = QVBoxLayout(self.twin_tab)
        twin_lay.setContentsMargins(4, 4, 4, 4)
        self.tactical_tab_viewport = None
        if TacticalViewportWidget is not None and os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
            try:
                self.tactical_tab_viewport = TacticalViewportWidget()
                if hasattr(self.tactical_tab_viewport, "pmarine") and hasattr(self.tactical_tab_viewport.pmarine, "gotoRequested"):
                    self.tactical_tab_viewport.pmarine.gotoRequested.connect(self._on_map_goto_requested)
                twin_lay.addWidget(self.tactical_tab_viewport, 1)
            except Exception:
                self.tactical_tab_viewport = None
        if self.tactical_tab_viewport is None:
            placeholder_3d = QLabel("3D Digital Twin OpenGL Viewport (Active on Desktop X11/Wayland Display)")
            placeholder_3d.setAlignment(Qt.AlignCenter)
            placeholder_3d.setProperty("role", "mono_readout")
            twin_lay.addWidget(placeholder_3d, 1)
        self.tabs.addTab(self.twin_tab, "3D Digital Twin")

        # Default tab: Pilot View for real offshore hardware, Engineer View (or Pilot) for sim
        self.tabs.setCurrentIndex(0 if self.op_mode == "real" else 1)

    def _switch_pilot_tactical(self, idx: int) -> None:
        self.pilot_tactical_stack.setCurrentIndex(idx)
        set_variant(self.btn_pilot_map, "active" if idx == 0 else "default")
        set_variant(self.btn_pilot_sonar, "active" if idx == 1 else "default")

    def _wire_ros_signals(self) -> None:
        rt = self.ros_thread
        if rt is None:
            return
        for sig_name, slot in (
            ("telemetry_signal", self.update_telemetry),
            ("state_signal", self.update_state),
            ("mode_signal", self.update_control_mode),
            ("command_signal", self.handle_external_command),
            ("pose_signal", self.update_gazebo_pose),
            ("sonar_signal", self.update_sonar),
            ("camera_signal", self.update_camera),
            ("thrusters_signal", self.update_thruster_pwms),
            ("thrusters_meta_signal", self.update_thruster_meta),
            ("battery_signal", self.update_battery),
            ("temp_signal", self.update_temperature),
            ("leak_signal", self.update_leak),
            ("statustext_signal", self.update_statustext),
            ("ekf_signal", self.update_ekf),
        ):
            sig = getattr(rt, sig_name, None)
            if sig is not None and hasattr(sig, "connect"):
                sig.connect(slot)

    # =========================================================================
    # THEME ENGINE (DARK BRIDGE vs HIGH-CONTRAST SUNLIGHT)
    # =========================================================================
    def toggle_theme(self) -> None:
        next_mode = "light" if self.current_theme == "dark" else "dark"
        self.apply_theme(next_mode)

    def apply_theme(self, mode: str) -> None:
        self.current_theme = "light" if str(mode).lower().strip() == "light" else "dark"
        is_light = self.current_theme == "light"
        up_ic = self._spin_up_light if is_light else self._spin_up_dark
        dn_ic = self._spin_down_light if is_light else self._spin_down_dark

        self.setStyleSheet(build_console_qss(self.current_theme, up_ic, dn_ic))
        self.btn_theme_toggle.setText("THEME: SUNLIGHT" if is_light else "THEME: DARK")

        self.camera_hud.set_theme(self.current_theme)
        self.thruster_diagram.set_theme(self.current_theme)
        self.engineer_panel.apply_theme(self.current_theme)
        self.btn_arm.set_theme(self.current_theme)
        if self.tactical_tab_viewport is not None and hasattr(self.tactical_tab_viewport, "set_theme"):
            try:
                self.tactical_tab_viewport.set_theme(self.current_theme)
            except Exception:
                pass
        if hasattr(self.pilot_map_canvas, "theme"):
            self.pilot_map_canvas.theme = self.current_theme
            self.pilot_map_canvas.update()
        if hasattr(self.pilot_sonar_canvas, "theme"):
            self.pilot_sonar_canvas.theme = self.current_theme
            self.pilot_sonar_canvas.update()

    # =========================================================================
    # GLOBAL E-STOP / KILL & SAFE RESET E-STOP LATCH RELEASE
    # =========================================================================
    def trigger_estop(self) -> None:
        """Immediate software KILL without confirmation dialog: DISARM + Latch /control/estop=True."""
        self.estop_active = True
        self._pending_backend_law = None
        self.law_interlock_bar.setVisible(False)
        if self.step_test_active:
            self.stop_step_test()

        if self.ros_thread is not None:
            if hasattr(self.ros_thread, "trigger_estop"):
                self.ros_thread.trigger_estop()
            else:
                if hasattr(self.ros_thread, "set_arm"):
                    self.ros_thread.set_arm(False)
                if hasattr(self.ros_thread, "set_mode"):
                    self.ros_thread.set_mode("MANUAL")

        self.set_armed_ui(False)
        self.update_mode_ui("MANUAL")
        self.btn_arm.setEnabled(False)
        self.btn_reset_estop.setVisible(True)
        self.btn_reset_estop.setEnabled(True)
        set_badge(self.lbl_system_status, "E-STOP LATCHED — THRUSTERS KILLED (1500 us)", "critical")
        self.camera_hud.estop_active = True
        self.camera_hud.update()
        self.append_event_log("EMERGENCY STOP ENGAGED — Disarmed & latched neutral 1500 us PWM.")
        self.play_alarm_sound(force=True)

    def release_estop(self) -> None:
        """Safe operator release of E-STOP latch back to DISARMED / MANUAL standby."""
        self.estop_active = False
        if self.ros_thread is not None and hasattr(self.ros_thread, "release_estop"):
            self.ros_thread.release_estop()
        self.btn_reset_estop.setVisible(False)
        self.set_armed_ui(False)
        self.update_mode_ui("MANUAL")
        self.camera_hud.estop_active = False
        self.camera_hud.update()
        set_badge(self.lbl_system_status, "E-STOP RELEASED — Safe Standby (DISARMED / MANUAL)", "nominal")
        self.append_event_log("E-STOP latch released by operator -> Ready in DISARMED / MANUAL.")

    # =========================================================================
    # ARM / DISARM (SINGLE SOURCE OF TRUTH: /mavros/state) & BLACK-BOX LOGGER
    # =========================================================================
    def arm_motors(self, bypass_interlock: bool = False) -> None:
        if self.estop_active:
            self.append_event_log("ARM blocked: Release RESET E-STOP first.")
            return
        if not bypass_interlock:
            # Programmatic callers without bypass still arm if called directly as legacy API,
            # while UI button uses HoldConfirmButton (550 ms hold).
            pass
        if self.ros_thread is not None and hasattr(self.ros_thread, "set_arm"):
            self.ros_thread.set_arm(True)
        self.append_event_log("ARM command dispatched to FCU.")

    def disarm_motors(self) -> None:
        if self.ros_thread is not None and hasattr(self.ros_thread, "set_arm"):
            self.ros_thread.set_arm(False)
        self.append_event_log("DISARM command dispatched to FCU.")

    def update_state(self, state_data: Dict[str, Any]) -> None:
        """Primary single source of truth for ARMED/DISARMED from /mavros/state."""
        self._mavros_state_received = True
        self.watchdog.mark_received("mavros_state")
        self.fcu_connected = bool(state_data.get("connected", True))
        is_armed = bool(state_data.get("armed", False)) and not self.estop_active
        self.set_armed_ui(is_armed)

    def set_armed_ui(self, is_armed: bool) -> None:
        prev_armed = self.is_armed
        self.is_armed = bool(is_armed) and not self.estop_active
        self.motors_armed = self.is_armed

        # Trigger automatic black-box CSV recording on DISARMED -> ARMED and close on DISARMED
        self.blackbox.on_arm_state_changed(self.is_armed, op_mode=self.op_mode)
        if self.is_armed and not prev_armed and self.blackbox.active_path:
            self.append_event_log(f"FCU ARMED — Auto Black-Box recording: {os.path.basename(self.blackbox.active_path)}")
        elif not self.is_armed and prev_armed:
            self.append_event_log("FCU DISARMED — Black-Box CSV closed safely.")

        if self.estop_active:
            set_badge(self.lbl_motor_status, "E-STOP LATCHED (KILLED)", "critical")
            self.btn_arm.setEnabled(False)
            self.btn_disarm.setEnabled(False)
        elif self.is_armed:
            set_badge(self.lbl_motor_status, "THRUSTERS ARMED (LIVE)", "nominal")
            self.btn_arm.setEnabled(False)
            self.btn_disarm.setEnabled(True)
        else:
            set_badge(self.lbl_motor_status, "THRUSTERS DISARMED (SAFE)", "neutral")
            self.btn_arm.setEnabled(True)
            self.btn_disarm.setEnabled(False)
            self.law_interlock_bar.setVisible(False)
            self._pending_backend_law = None

        self._refresh_health_badges()
        if self.tactical_tab_viewport is not None and hasattr(self.tactical_tab_viewport, "set_thruster_state"):
            self.tactical_tab_viewport.set_thruster_state(self.is_armed, abs(self.cur_speed) > 0.05, self.cur_speed)

    # =========================================================================
    # CONTEXTUAL CONTROL LAW SELECTOR + ARMED INTERLOCK
    # =========================================================================
    def request_law_family_switch(self, family: str) -> None:
        target_backend = ControlLawMapper.ui_to_backend(family, self.ff_enabled)
        if target_backend == self.active_controller_type and self._pending_backend_law:
            self.cancel_pending_law_switch()
            return
        if self.is_armed:
            self._pending_backend_law = target_backend
            self.lbl_interlock_prompt.setText(
                f"INTERLOCK: Vehicle is ARMED. Confirm switch to {target_backend}?"
            )
            self.law_interlock_bar.setVisible(True)
            return
        self.select_controller_architecture(target_backend, broadcast=True)

    def on_ff_toggled(self, enabled: bool) -> None:
        target_backend = ControlLawMapper.ui_to_backend("LQRI", enabled)
        if target_backend == self.active_controller_type and self._pending_backend_law:
            self.law_panel.set_ff_state(self.ff_enabled, emit_signal=False)
            self.cancel_pending_law_switch()
            return
        if self.is_armed:
            # Revert button visual until confirmed
            self.law_panel.set_ff_state(self.ff_enabled, emit_signal=False)
            self._pending_backend_law = target_backend
            self.lbl_interlock_prompt.setText(
                f"INTERLOCK: Vehicle is ARMED. Confirm Fossen FF -> {'ON' if enabled else 'OFF'} ({target_backend})?"
            )
            self.law_interlock_bar.setVisible(True)
            return
        self.ff_enabled = bool(enabled)
        self.select_controller_architecture(target_backend, broadcast=True)

    def confirm_pending_law_switch(self) -> None:
        pending = self._pending_backend_law
        self._pending_backend_law = None
        self.law_interlock_bar.setVisible(False)
        if pending:
            self.select_controller_architecture(pending, broadcast=True, _confirmed=True)

    def cancel_pending_law_switch(self) -> None:
        self._pending_backend_law = None
        self.law_interlock_bar.setVisible(False)

    def select_controller_architecture(
        self,
        arch_name: str,
        broadcast: bool = True,
        force: bool = False,
        _confirmed: bool = False,
    ) -> None:
        """
        Update the selected law and optionally dispatch a request to the backend.
        The selection is not proof that the backend applied it. `force` is retained
        for compatibility and cannot bypass the armed confirmation.
        """
        fam, new_ff = ControlLawMapper.backend_to_ui(arch_name, current_ff=self.ff_enabled)
        norm = ControlLawMapper.ui_to_backend(fam, new_ff)

        if broadcast and self.is_armed and not _confirmed:
            self._pending_backend_law = norm
            self.lbl_interlock_prompt.setText(
                f"INTERLOCK: Vehicle is ARMED. Confirm switch to {norm}?"
            )
            self.law_interlock_bar.setVisible(True)
            return

        self.active_law_family = fam
        self.ff_enabled = new_ff
        self.active_controller_type = norm

        set_variant(self.btn_arch_pid, "active" if fam == "PID" else "default")
        set_variant(self.btn_arch_lqri, "active" if fam == "LQRI" else "default")
        self.law_panel.set_law_family(fam, ff_enabled=self.ff_enabled)
        self.btn_ff_chip.setText(f"FF: {'ON' if self.ff_enabled else 'OFF'}" if fam == "LQRI" else "FF: N/A")
        self.btn_ff_chip.setToolTip(
            "Requested Fossen feedforward: "
            + (("ON" if self.ff_enabled else "OFF") if fam == "LQRI" else "not applicable to PID")
            + "; backend state not confirmed"
        )
        self.btn_ff_chip.setEnabled(fam == "LQRI")
        set_variant(self.btn_ff_chip, "active" if fam == "LQRI" and self.ff_enabled else "default")

        if broadcast and self.ros_thread is not None and hasattr(self.ros_thread, "set_controller_type"):
            self.ros_thread.set_controller_type(norm)
            self.append_event_log(f"Control law requested: {norm} (backend not confirmed)")

    # =========================================================================
    # FLIGHT MODES, CRUISE SPEED, DATUM, TETHER & 3D AVOIDANCE
    # =========================================================================
    def set_rov_mode(self, mode_name: str) -> None:
        if self.estop_active:
            self.append_event_log("Mode change blocked: E-STOP latch is active.")
            return
        self.update_mode_ui(mode_name)
        if "HOLD" in mode_name.upper():
            self.reset_reference_point()
        if self.ros_thread is not None and hasattr(self.ros_thread, "set_mode"):
            self.ros_thread.set_mode(mode_name)

    def update_control_mode(self, mode_str: str) -> None:
        self.update_mode_ui(mode_str)

    def update_mode_ui(self, raw_mode_str: str) -> str:
        self.current_control_mode = str(raw_mode_str)
        up = self.current_control_mode.upper().strip()
        if "HOLD" in up or "3D" in up:
            disp, active_btn = "Station Keep 3D", self.btn_mode_hold
        elif "FAST" in up:
            disp, active_btn = "Auto Fast Cruise", self.btn_mode_fast
        elif any(k in up for k in ("PRESISI", "PRECIS", "AUTO", "GOTO")):
            disp, active_btn = "Waypoint Precision", self.btn_mode_prec
        else:
            disp, active_btn = "Manual Pilot", self.btn_mode_manual

        self.lbl_current_mode.setText(f"Active Mode: {disp.upper()}")
        for btn in (self.btn_mode_manual, self.btn_mode_hold, self.btn_mode_prec, self.btn_mode_fast):
            set_variant(btn, "active" if btn is active_btn else "default")
        return disp

    def set_cruise_speed_val(self, val: float) -> None:
        spd = max(0.15, min(1.50, float(val)))
        if abs(self.spin_flight_speed.value() - spd) > 1e-3:
            self.spin_flight_speed.blockSignals(True)
            self.spin_flight_speed.setValue(spd)
            self.spin_flight_speed.blockSignals(False)
        if abs(self.spin_max_speed.value() - spd) > 1e-3:
            self.spin_max_speed.setValue(spd)

        set_variant(self.btn_spd_slow, "active" if abs(spd - 0.40) < 0.03 else "default")
        set_variant(self.btn_spd_cruise, "active" if abs(spd - 0.65) < 0.03 else "default")
        set_variant(self.btn_spd_max, "active" if abs(spd - 1.20) < 0.03 else "default")

        self._pending_speed_val = spd
        self._speed_debounce_timer.start(120)

    def _flush_debounced_speed(self) -> None:
        if self._pending_speed_val is not None and self.ros_thread is not None:
            if hasattr(self.ros_thread, "set_target_speed"):
                self.ros_thread.set_target_speed(self._pending_speed_val)
            if hasattr(self.ros_thread, "set_remote_params"):
                self.ros_thread.set_remote_params("/ros2_moos_bridge", {"max_speed": float(self._pending_speed_val)})

    def reset_reference_point(self) -> None:
        self.ref_x = self.cur_x
        self.ref_y = self.cur_y
        self.ref_depth = self.cur_depth
        self.dx_cm = collections.deque([(x - self.ref_x) * 100.0 for x in self.raw_x], maxlen=self.max_points)
        self.dy_cm = collections.deque([(y - self.ref_y) * 100.0 for y in self.raw_y], maxlen=self.max_points)
        self.dz_cm = collections.deque([(z - self.ref_depth) * 100.0 for z in self.raw_depth], maxlen=self.max_points)
        self.lbl_pos_dev.setText(
            f"Datum: ({self.ref_x:.2f}, {self.ref_y:.2f}, {self.ref_depth:.2f}) m  |  d3D: 0.0 cm"
        )

    def reset_tether_turns(self) -> None:
        self.tether_tracker.reset()
        set_badge(self.lbl_tether_turns, self.tether_tracker.format_display(), "nominal")
        self.append_event_log("Tether turn counter zeroed.")

    def toggle_dive_under_mode(self) -> None:
        self.is_dive_under_enabled = not getattr(self, "is_dive_under_enabled", False)
        if self.ros_thread is not None and hasattr(self.ros_thread, "set_dive_under"):
            self.ros_thread.set_dive_under(self.is_dive_under_enabled)
        self.update_dive_under_ui(self.is_dive_under_enabled)

    def update_dive_under_ui(
        self,
        enabled: bool,
        status: str = "IDLE",
        clearance: float = 0.0,
        target_depth: float = 2.0,
        obs_name: str = "",
    ) -> None:
        self.is_dive_under_enabled = bool(enabled)
        if self.is_dive_under_enabled:
            self.btn_toggle_dive_under.setText("3D Dive-Under: ON (Active)")
            set_variant(self.btn_toggle_dive_under, "active")
            obs_txt = f" ({obs_name})" if obs_name else ""
            clr_txt = f"{clearance:.1f} m" if clearance > 0 else "Safe"
            self.lbl_dive_under_status.setText(
                f"State: {status}{obs_txt} | Clr: {clr_txt} | Tgt: {target_depth:.2f} m"
            )
        else:
            self.btn_toggle_dive_under.setText("3D Dive-Under: OFF (2D Lateral)")
            set_variant(self.btn_toggle_dive_under, "default")
            self.lbl_dive_under_status.setText(
                f"Mode: 2D Lateral Swerve | Seabed: {self.cur_seabed_depth:.1f} m"
            )

    def _on_map_goto_requested(self, mx: float, my: float) -> None:
        if self.estop_active or self.ros_thread is None:
            return
        if hasattr(self.ros_thread, "set_hold_setpoint"):
            self.ros_thread.set_hold_setpoint(mx, my, -max(2.0, self.cur_depth))
        self.set_rov_mode("HOLD")

    # =========================================================================
    # TELEMETRY, VEHICLE HEALTH & WATCHDOG (> 500 ms STALE DETECTION)
    # =========================================================================
    def update_telemetry(self, data: Dict[str, Any]) -> None:
        self.watchdog.mark_received("telemetry")

        t = safe_float(data.get("time", 0.0))
        if t <= 0.0:
            t = time.monotonic()
        if self.t0 is None:
            self.t0 = t
        t_rel = max(0.0, t - self.t0)
        self.times.append(t_rel)

        hdg = safe_float(data.get("heading", 0.0)) % 360.0
        des_hdg = safe_float(data.get("des_heading", 0.0)) % 360.0
        depth_val = safe_float(data.get("depth", 0.0))
        des_d = safe_float(data.get("des_depth", 2.0))
        spd = safe_float(data.get("speed", 0.0))
        des_spd = safe_float(data.get("kinematic_target", 0.0))

        self.cur_heading = hdg
        self.cur_des_heading = des_hdg
        self.cur_depth = depth_val
        self.cur_des_depth = des_d
        self.cur_speed = spd
        self.cur_des_speed = des_spd
        self.cur_roll = safe_float(data.get("roll", 0.0))
        self.cur_pitch = safe_float(data.get("pitch", 0.0))
        self.cur_x = safe_float(data.get("x", 0.0))
        self.cur_y = safe_float(data.get("y", 0.0))
        self.cur_cte = safe_float(data.get("cte", 0.0))
        self.cur_yaw_err = safe_float(data.get("heading_err", 0.0))
        self.cur_seabed_depth = safe_float(data.get("seabed_depth", 10.0), 10.0)
        self.cur_altitude = max(0.0, self.cur_seabed_depth - self.cur_depth)

        self.headings.append(hdg)
        self.des_headings.append(des_hdg)
        self.depths.append(depth_val)
        self.des_depths.append(des_d)
        self.speeds.append(spd)
        self.des_speeds.append(des_spd)
        self.raw_x.append(self.cur_x)
        self.raw_y.append(self.cur_y)
        self.raw_depth.append(self.cur_depth)

        if self.ref_x is None:
            self.ref_x, self.ref_y, self.ref_depth = self.cur_x, self.cur_y, self.cur_depth

        dx = (self.cur_x - self.ref_x) * 100.0
        dy = (self.cur_y - self.ref_y) * 100.0
        dz = (self.cur_depth - self.ref_depth) * 100.0
        self.dx_cm.append(dx)
        self.dy_cm.append(dy)
        self.dz_cm.append(dz)

        # Update continuous unwrapped tether turns
        self.tether_tracker.update_heading_deg(hdg)
        set_badge(
            self.lbl_tether_turns,
            self.tether_tracker.format_display(),
            self.tether_tracker.severity(),
        )

        # Update Vital KPI Cards (clear stale state immediately on fresh packet)
        for kpi in self._vital_kpis:
            kpi.set_stale(False)
        self.kpi_depth.set_value_text(f"{self.cur_depth:05.2f}")
        self.kpi_altitude.set_value_text(f"{self.cur_altitude:05.2f}")
        self.kpi_heading.set_value_text(f"{self.cur_heading:05.1f}")
        self.kpi_speed.set_value_text(f"{self.cur_speed:04.2f}")

        # Step response capture
        if self.step_test_active:
            if self.step_test_t0 is None:
                self.step_test_t0 = t_rel
            t_step = t_rel - self.step_test_t0
            if self.step_test_type == "yaw":
                act_v = self.cur_heading
                tgt_v = self.step_target_val
                err_v = ((tgt_v - act_v + 180.0) % 360.0) - 180.0
            elif self.step_test_type == "depth":
                act_v = self.cur_depth
                tgt_v = self.step_target_val
                err_v = tgt_v - act_v
            else:
                act_v = dy
                tgt_v = 0.0
                err_v = -dy
            self.engineer_panel.step_times.append(t_step)
            self.engineer_panel.step_actuals.append(act_v)
            self.engineer_panel.step_targets.append(tgt_v)
            self.engineer_panel.step_errors.append(err_v)
            if t_step >= self.step_test_duration:
                self.finish_step_test()

        # Update LQR-I anti-windup & saturation diagnostics
        aw_act = bool(data.get("aw_active", False))
        sat_r = max(safe_float(data.get("tau_sat_ratio", 0.0)), self.thruster_diagram.peak_load_pct / 100.0)
        self.law_panel.update_lqri_diagnostics(aw_act, sat_r)

        # Sync backend control law & mode without racing
        if "moos_connected" in data:
            self.moos_online = bool(data.get("moos_connected", False))
        if "controller_type" in data and self._pending_backend_law is None:
            rx_arch = str(data.get("controller_type", "PID")).upper().strip()
            if rx_arch != self.active_controller_type:
                self.select_controller_architecture(rx_arch, broadcast=False, force=True)
        if "mode" in data and not self.estop_active:
            self.update_mode_ui(str(data["mode"]))
        if "enable_dive_under" in data:
            self.update_dive_under_ui(
                bool(data.get("enable_dive_under", False)),
                str(data.get("dive_under_status", "IDLE")),
                safe_float(data.get("dive_under_clearance", 0.0)),
                safe_float(data.get("dive_under_target_depth", 2.0)),
                str(data.get("dive_under_obs_name", "")),
            )

        # SINGLE SOURCE OF TRUTH FIX: Only fall back to telemetry 'armed' if /mavros/state has NEVER arrived!
        if "armed" in data and not self._mavros_state_received and not self.estop_active:
            self.set_armed_ui(bool(data["armed"]))

        # Record row in Auto Black-Box CSV if currently recording
        if self.blackbox.is_recording:
            snap = {
                "op_mode": self.op_mode,
                "flight_mode": self.current_control_mode,
                "control_law": self.active_controller_type,
                "armed": self.is_armed,
                "estop_active": self.estop_active,
                "x": self.cur_x,
                "y": self.cur_y,
                "depth": self.cur_depth,
                "des_depth": self.cur_des_depth,
                "altitude": self.cur_altitude,
                "roll": self.cur_roll,
                "pitch": self.cur_pitch,
                "heading": self.cur_heading,
                "des_heading": self.cur_des_heading,
                "speed": self.cur_speed,
                "des_speed": self.cur_des_speed,
                "cte": self.cur_cte,
                "tether_turns": self.tether_tracker.turns,
                "thrusters": self.cur_thrusters,
            }
            snap.update(self.health_model.snapshot_for_blackbox())
            self.blackbox.record_sample(snap)

        # Update HUD, summary labels & tactical viewports
        total_dev_cm = math.sqrt(dx * dx + dy * dy + dz * dz)
        self.lbl_pos_dev.setText(
            f"dX:{dx:+5.1f}  dY:{dy:+5.1f}  dZ:{dz:+5.1f} cm  |  d3D:{total_dev_cm:5.1f} cm"
        )
        self.engineer_panel.lbl_eng_summary.setText(
            f"CTE: {abs(self.cur_cte) * 100.0:.1f} cm  |  Yaw Err: {self.cur_yaw_err:+.1f} deg  |  "
            f"Law: { {'PID': 'PID', 'LQRI': 'LQR-I', 'FF_LQRI': 'FF + LQR-I'}[self.active_controller_type] } (requested)"
        )
        self.camera_hud.update_hud_state(
            heading=self.cur_heading,
            des_heading=self.cur_des_heading,
            depth=self.cur_depth,
            des_depth=self.cur_des_depth,
            altitude=self.cur_altitude,
            roll=self.cur_roll,
            pitch=self.cur_pitch,
            stale=False,
            estop=self.estop_active,
            leak=self.health_model.leak_detected,
        )
        if hasattr(self.pilot_map_canvas, "cur_x"):
            self.pilot_map_canvas.cur_x = self.cur_x
            self.pilot_map_canvas.cur_y = self.cur_y
            self.pilot_map_canvas.cur_depth = self.cur_depth
            self.pilot_map_canvas.cur_heading = self.cur_heading
            self.pilot_map_canvas.cur_speed = self.cur_speed
            self.pilot_map_canvas.is_armed = self.is_armed
            self.pilot_map_canvas.trail.append((self.cur_x, self.cur_y))
            self.pilot_map_canvas.update()
        if self.tactical_tab_viewport is not None and hasattr(self.tactical_tab_viewport, "update_telemetry"):
            self.tactical_tab_viewport.update_telemetry(data)

        self._plots_dirty = True

    def update_gazebo_pose(self, _pose_data: Dict[str, Any]) -> None:
        self.watchdog.mark_received("pose")

    def update_thruster_pwms(self, pwms: List[int]) -> None:
        if pwms and len(pwms) >= 8:
            self.cur_thrusters = [int(v) for v in pwms[:8]]
            if not self.thruster_diagram._has_data:
                src = "rc_out" if self.op_mode == "real" else "sim_estimate"
                self.thruster_diagram.set_thruster_pwms(self.cur_thrusters, source=src)

    def update_thruster_meta(self, meta: Dict[str, Any]) -> None:
        pwms = meta.get("pwms", [])
        source = str(meta.get("source", "rc_out"))
        if pwms and len(pwms) >= 8:
            self.watchdog.mark_received("rc_out")
            self.cur_thrusters = [int(v) for v in pwms[:8]]
            self.thruster_diagram.set_thruster_pwms(self.cur_thrusters, source=source)

    def update_battery(self, data: Dict[str, Any]) -> None:
        self.watchdog.mark_received("battery")
        self.health_model.update_battery(
            voltage=safe_float(data.get("voltage", 0.0)),
            current=safe_float(data.get("current", 0.0)),
            percentage=data.get("percentage"),
        )
        self._refresh_health_badges()

    def update_temperature(self, temp_c: float) -> None:
        self.watchdog.mark_received("temp")
        self.health_model.update_temperature(temp_c)
        self._refresh_health_badges()

    def update_leak(self, detected: bool) -> None:
        was_leak = self.health_model.leak_detected
        self.health_model.update_leak(detected)
        self.camera_hud.leak_detected = self.health_model.leak_detected
        self.camera_hud.update()
        if self.health_model.leak_detected and not was_leak:
            self.append_event_log("CRITICAL ALERT: SUBSEA LEAK SENSOR TRIGGERED!")
            self.play_alarm_sound(force=True)
        self._refresh_health_badges()

    def update_statustext(self, data: Dict[str, Any]) -> None:
        txt = str(data.get("text", "")).strip()
        if txt:
            self.append_event_log(f"FCU: {txt}")

    def update_ekf(self, data: Dict[str, Any]) -> None:
        self.watchdog.mark_received("ekf")
        self.health_model.update_ekf_locks(
            usbl=data.get("usbl"),
            dvl=data.get("dvl"),
            bar30=data.get("bar30"),
            imu=data.get("imu"),
        )
        self._refresh_health_badges()

    def update_sonar(self, scan_data: Dict[str, Any]) -> None:
        if hasattr(self.pilot_sonar_canvas, "update_sonar"):
            self.pilot_sonar_canvas.update_sonar(scan_data)
        if self.tactical_tab_viewport is not None and hasattr(self.tactical_tab_viewport, "update_sonar"):
            self.tactical_tab_viewport.update_sonar(scan_data)

    def update_camera(self, qimg: QImage) -> None:
        self.camera_hud.update_frame(qimg)
        if self.tactical_tab_viewport is not None and hasattr(self.tactical_tab_viewport, "update_camera"):
            self.tactical_tab_viewport.update_camera(qimg)

    def _refresh_health_badges(self, now: Optional[float] = None) -> None:
        # 1. LEAK (Priority #1 flashing red if detected)
        leak_txt, leak_sev = self.health_model.format_leak_badge()
        if self.health_model.leak_detected:
            self._leak_flash_phase = not self._leak_flash_phase
            leak_sev = "critical" if self._leak_flash_phase else "warning"
        set_badge(self.lbl_health_leak, leak_txt, leak_sev)

        # 2. BATTERY
        batt_txt, batt_sev = self.health_model.format_battery_badge()
        set_badge(self.lbl_health_batt, batt_txt, batt_sev)

        # 3. TEMPERATURE
        temp_txt, temp_sev = self.health_model.format_temp_badge()
        set_badge(self.lbl_health_temp, temp_txt, temp_sev)

        # 4. HEARTBEAT & STALE (> 500 ms)
        t_state = self.watchdog.telemetry_status(now=now)
        hz = self.watchdog.telemetry_rate_hz(now=now)
        if t_state == "LIVE":
            set_badge(self.lbl_hud_heartbeat, f"HB: {hz:4.1f} Hz LIVE", "nominal")
        elif t_state == "STALE":
            set_badge(self.lbl_hud_heartbeat, "HB: STALE (>500ms)", "warning")
        elif t_state == "LOST":
            set_badge(self.lbl_hud_heartbeat, "HB: COMMS LOST", "critical")
        else:
            set_badge(self.lbl_hud_heartbeat, "HB: STANDBY", "neutral")

        # 5. EKF3 / OBSERVABILITY
        ekf_txt, ekf_sev = self.health_model.format_ekf_badge()
        set_badge(self.lbl_health_ekf, ekf_txt, ekf_sev)

        # 6. AUTO BLACK-BOX RECORDER
        if self.blackbox.is_recording and self.blackbox.active_path:
            set_badge(self.lbl_health_blackbox, f"REC ● CSV ({self.blackbox.row_count})", "nominal")
        else:
            set_badge(self.lbl_health_blackbox, "REC: STANDBY", "neutral")

    def run_system_watchdog(self, now: Optional[float] = None) -> None:
        """10 Hz watchdog enforcing 500 ms telemetry staleness dimming & priority alerts."""
        t_status = self.watchdog.telemetry_status(now=now)
        is_stale = t_status in ("STALE", "LOST")
        is_lost = t_status == "LOST"

        for kpi in self._vital_kpis:
            kpi.set_stale(is_stale, lost=is_lost)
        for lbl in (self.lbl_pos_dev, self.engineer_panel.lbl_eng_summary):
            cur_prop = lbl.property("stale") == "true"
            if cur_prop != is_stale:
                lbl.setProperty("stale", "true" if is_stale else "false")
                repolish(lbl)
        if self.camera_hud.is_stale != is_stale:
            self.camera_hud.is_stale = is_stale
            self.camera_hud.update()

        self._refresh_health_badges(now=now)

        # The transport dispatches requests without controller-state acknowledgement.
        law = {"PID": "PID", "LQRI": "LQR-I", "FF_LQRI": "FF + LQR-I"}[self.active_controller_type]
        # Priority System Banner
        if self.health_model.leak_detected:
            set_badge(self.lbl_system_status, "CRITICAL: ENCLOSURE LEAK DETECTED — RECOVER VEHICLE!", "critical")
            self.play_alarm_sound()
        elif self.estop_active:
            set_badge(self.lbl_system_status, "E-STOP LATCHED — THRUSTERS KILLED (1500 us)", "critical")
        elif t_status == "LOST":
            set_badge(self.lbl_system_status, "CRITICAL: TELEMETRY LINK LOST (> 2.0 s)", "critical")
            self.play_alarm_sound()
        elif t_status == "STALE":
            set_badge(self.lbl_system_status, "CAUTION: TELEMETRY STALE (> 500 ms)", "warning")
        elif t_status == "STANDBY":
            set_badge(self.lbl_system_status, f"STANDBY — Law: {law} (requested; unconfirmed)", "neutral")
        else:
            fcu_tag = "ARMED" if self.is_armed else "SAFE"
            moos_tag = "ONLINE" if self.moos_online else "LOCAL"
            set_badge(
                self.lbl_system_status,
                f"NOMINAL — Law: {law} (requested; unconfirmed) | MOOS: {moos_tag} | FCU: {fcu_tag}",
                "nominal",
            )

    def update_plots(self) -> None:
        if not self._plots_dirty or self.tabs.currentIndex() != 1:
            return
        self._plots_dirty = False
        self.engineer_panel.redraw(
            times=self.times,
            headings=self.headings,
            des_headings=self.des_headings,
            depths=self.depths,
            des_depths=self.des_depths,
            speeds=self.speeds,
            des_speeds=self.des_speeds,
            raw_x=self.raw_x,
            raw_y=self.raw_y,
            dx_cm=self.dx_cm,
            dy_cm=self.dy_cm,
            dz_cm=self.dz_cm,
            cur_x=self.cur_x,
            cur_y=self.cur_y,
        )

    # =========================================================================
    # PID PARAMETER SYNC, PRESETS & STEP RESPONSE SUITE
    # =========================================================================
    def fetch_params_worker(self) -> None:
        time.sleep(0.4)
        rt = self.ros_thread
        if rt is None or not hasattr(rt, "bridge_get_param_client"):
            return
        from rcl_interfaces.msg import ParameterType
        from rcl_interfaces.srv import GetParameters

        params: Dict[str, float] = {}
        try:
            b_names = [
                "kp_yaw", "kd_yaw", "ki_yaw", "kp_depth", "kd_depth", "ki_depth",
                "max_speed", "max_yaw_rate", "max_depth_rate", "kp_speed", "kd_speed", "ki_speed",
            ]
            if rt.bridge_get_param_client.wait_for_service(timeout_sec=1.2):
                req = GetParameters.Request(names=b_names)
                fut = rt.bridge_get_param_client.call_async(req)
                t0 = time.time()
                while not fut.done() and (time.time() - t0) < 1.2:
                    time.sleep(0.05)
                if fut.done() and fut.result() is not None:
                    for nm, val in zip(b_names, fut.result().values):
                        if val.type == ParameterType.PARAMETER_DOUBLE:
                            params[nm] = float(val.double_value)
        except Exception:
            pass
        if params:
            self.params_fetched_signal.emit(params)

    def on_params_fetched(self, p: Dict[str, float]) -> None:
        for key, sb in (
            ("kp_yaw", self.spin_kp_yaw),
            ("ki_yaw", self.spin_ki_yaw),
            ("kd_yaw", self.spin_kd_yaw),
            ("max_yaw_rate", self.spin_max_yaw_rate),
            ("kp_depth", self.spin_kp_depth),
            ("ki_depth", self.spin_ki_depth),
            ("kd_depth", self.spin_kd_depth),
            ("max_depth_rate", self.spin_max_depth_rate),
            ("kp_speed", self.spin_kp_speed),
            ("ki_speed", self.spin_ki_speed),
            ("kd_speed", self.spin_kd_speed),
            ("max_speed", self.spin_max_speed),
        ):
            if key in p and p[key] >= 0.0:
                sb.setValue(p[key])

    def apply_yaw_pid(self) -> None:
        if self.ros_thread is not None and hasattr(self.ros_thread, "set_remote_params"):
            self.ros_thread.set_remote_params(
                "/ros2_moos_bridge",
                {
                    "kp_yaw": self.spin_kp_yaw.value(),
                    "ki_yaw": self.spin_ki_yaw.value(),
                    "kd_yaw": self.spin_kd_yaw.value(),
                    "max_yaw_rate": self.spin_max_yaw_rate.value(),
                },
            )
            self.append_event_log("Updated Heading (Yaw) PID parameters.")

    def apply_depth_pid(self) -> None:
        if self.ros_thread is not None and hasattr(self.ros_thread, "set_remote_params"):
            self.ros_thread.set_remote_params(
                "/ros2_moos_bridge",
                {
                    "kp_depth": self.spin_kp_depth.value(),
                    "ki_depth": self.spin_ki_depth.value(),
                    "kd_depth": self.spin_kd_depth.value(),
                    "max_depth_rate": self.spin_max_depth_rate.value(),
                },
            )
            self.append_event_log("Updated Depth (Heave) PID parameters.")

    def apply_speed(self) -> None:
        if self.ros_thread is not None and hasattr(self.ros_thread, "set_remote_params"):
            self.ros_thread.set_remote_params(
                "/ros2_moos_bridge",
                {
                    "kp_speed": self.spin_kp_speed.value(),
                    "ki_speed": self.spin_ki_speed.value(),
                    "kd_speed": self.spin_kd_speed.value(),
                    "max_speed": self.spin_max_speed.value(),
                },
            )
            self.append_event_log("Updated Surge Velocity PID parameters.")

    def apply_hold_pid(self) -> None:
        if self.ros_thread is not None and hasattr(self.ros_thread, "set_remote_params"):
            self.ros_thread.set_remote_params(
                "/control_arbiter",
                {
                    "kp_surge": self.spin_kp_surge.value(),
                    "ki_surge": self.spin_ki_surge.value(),
                    "kd_surge": self.spin_kd_surge.value(),
                    "kp_sway": self.spin_kp_sway.value(),
                    "ki_sway": self.spin_ki_sway.value(),
                    "kd_sway": self.spin_kd_sway.value(),
                    "kp_heave": self.spin_kp_heave.value(),
                    "ki_heave": self.spin_ki_heave.value(),
                    "kd_heave": self.spin_kd_heave.value(),
                    "kp_yaw": self.spin_kp_hold_yaw.value(),
                    "ki_yaw": self.spin_ki_hold_yaw.value(),
                    "kd_yaw": self.spin_kd_hold_yaw.value(),
                },
            )
            self.append_event_log("Updated 3D Station-Keeping Hold PID parameters.")

    def load_sadeng_hold_gains(self) -> None:
        self.spin_kp_surge.setValue(95.0)
        self.spin_ki_surge.setValue(25.0)
        self.spin_kd_surge.setValue(85.0)
        self.spin_kp_sway.setValue(115.0)
        self.spin_ki_sway.setValue(30.0)
        self.spin_kd_sway.setValue(95.0)
        self.spin_kp_heave.setValue(105.0)
        self.spin_ki_heave.setValue(25.0)
        self.spin_kd_heave.setValue(70.0)
        self.spin_kp_hold_yaw.setValue(450.0)
        self.spin_ki_hold_yaw.setValue(35.0)
        self.spin_kd_hold_yaw.setValue(180.0)
        self.apply_hold_pid()

    def reset_to_optimal_defaults(self) -> None:
        self.spin_kp_yaw.setValue(0.95)
        self.spin_ki_yaw.setValue(0.00)
        self.spin_kd_yaw.setValue(0.55)
        self.spin_max_yaw_rate.setValue(1.20)
        self.spin_kp_depth.setValue(0.70)
        self.spin_ki_depth.setValue(0.00)
        self.spin_kd_depth.setValue(0.25)
        self.spin_max_depth_rate.setValue(0.30)
        self.spin_kp_speed.setValue(0.85)
        self.spin_ki_speed.setValue(0.45)
        self.spin_kd_speed.setValue(0.10)
        self.spin_max_speed.setValue(0.80)
        self.apply_yaw_pid()
        self.apply_depth_pid()
        self.apply_speed()
        self.load_sadeng_hold_gains()

    def save_pid_preset_dialog(self) -> None:
        default_json = os.path.join(self.ws_dir, "config", "pid_preset_optimal.json")
        path, _ = QFileDialog.getSaveFileName(self, "Save PID Preset", default_json, "JSON (*.json)")
        if not path:
            return
        payload = {
            "kp_yaw": self.spin_kp_yaw.value(),
            "ki_yaw": self.spin_ki_yaw.value(),
            "kd_yaw": self.spin_kd_yaw.value(),
            "max_yaw_rate": self.spin_max_yaw_rate.value(),
            "kp_depth": self.spin_kp_depth.value(),
            "ki_depth": self.spin_ki_depth.value(),
            "kd_depth": self.spin_kd_depth.value(),
            "max_depth_rate": self.spin_max_depth_rate.value(),
            "kp_speed": self.spin_kp_speed.value(),
            "ki_speed": self.spin_ki_speed.value(),
            "kd_speed": self.spin_kd_speed.value(),
            "max_speed": self.spin_max_speed.value(),
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

    def load_pid_preset_dialog(self) -> None:
        default_json = os.path.join(self.ws_dir, "config", "pid_preset_optimal.json")
        path, _ = QFileDialog.getOpenFileName(self, "Load PID Preset", default_json, "JSON (*.json)")
        if not path or not os.path.isfile(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            self.on_params_fetched({k: float(v) for k, v in data.items() if isinstance(v, (int, float))})

    def start_step_test(self, test_type: str) -> None:
        if self.estop_active:
            return
        if test_type == "disturbance" and self.op_mode != "sim":
            return
        self.engineer_panel.step_times.clear()
        self.engineer_panel.step_actuals.clear()
        self.engineer_panel.step_targets.clear()
        self.engineer_panel.step_errors.clear()
        self.step_test_type = test_type
        self.step_test_t0 = None
        self.step_test_active = True

        if test_type == "yaw":
            self.step_baseline_val = self.cur_heading
            self.step_target_val = (self.cur_heading + 45.0) % 360.0
            if self.ros_thread is not None and hasattr(self.ros_thread, "set_target_heading"):
                self.ros_thread.set_target_heading(self.step_target_val)
        elif test_type == "depth":
            self.step_baseline_val = self.cur_depth
            self.step_target_val = min(7.5, max(1.0, self.cur_depth + 1.0))
            if self.ros_thread is not None and hasattr(self.ros_thread, "set_target_depth"):
                self.ros_thread.set_target_depth(self.step_target_val)
        elif test_type == "disturbance":
            self.reset_reference_point()
            self.step_baseline_val = 0.0
            self.step_target_val = 0.0
            self.set_current_gui("EAST", force_override=25.0)

        self.engineer_panel.lbl_step_status.setText(f"Running {test_type.upper()} transient test (10.0 s)...")

    def stop_step_test(self) -> None:
        if self.step_test_active and self.step_test_type == "disturbance" and self.op_mode == "sim":
            self.set_current_gui("STOP")
        self.step_test_active = False
        self.engineer_panel.lbl_step_status.setText("Step test stopped.")

    def finish_step_test(self) -> None:
        if self.step_test_type == "disturbance" and self.op_mode == "sim":
            self.set_current_gui("STOP")
        self.step_test_active = False
        self.engineer_panel.compute_and_show_step_kpis(
            self.step_test_type or "yaw",
            self.step_baseline_val,
            self.step_target_val,
        )
        self.engineer_panel.lbl_step_status.setText("Transient test completed — KPIs updated.")

    # =========================================================================
    # SIMULATION-ONLY HELPERS (STRICTLY NO-OP IF CALLED IN `--mode real`)
    # =========================================================================
    def set_current_gui(self, direction: str, force_override: Optional[float] = None) -> None:
        if self.op_mode != "sim":
            return
        script_path = os.path.join(self.ws_dir, "scripts", "set_current.py")
        if not os.path.isfile(script_path):
            return
        if direction == "STOP":
            spawn_reaped([sys.executable, script_path, "--stop"])
            if hasattr(self, "lbl_curr_status"):
                self.lbl_curr_status.setText("Sim Current: 0.0 N (Calm)")
            return
        force = 20.0 if force_override is None else float(force_override)
        fx, fy = (0.0, force) if direction == "EAST" else (force, 0.0)
        spawn_reaped([sys.executable, script_path, "--fx", str(fx), "--fy", str(fy)])
        if hasattr(self, "lbl_curr_status"):
            self.lbl_curr_status.setText(f"Sim Current: Fx={fx:.1f} N, Fy={fy:.1f} N")

    def set_sadeng_condition(self, condition: str) -> None:
        if self.op_mode != "sim":
            return
        script_path = os.path.join(self.ws_dir, "scripts", "set_current.py")
        if not os.path.isfile(script_path):
            return
        flag_map = {
            "NORMAL": ("--sadeng-normal", "Sadeng Normal (Fx=2N, Fy=6N)"),
            "BERANGIN": ("--sadeng-berangin", "Sadeng Windy (Fx=5N, Fy=13N)"),
            "HUJAN": ("--sadeng-hujan", "Sadeng Storm + Rain (Fx=9N, Fy=22N)"),
        }
        flag, desc = flag_map.get(condition.upper(), ("--sadeng-normal", "Sadeng Normal"))
        spawn_reaped([sys.executable, script_path, flag])
        if hasattr(self, "lbl_curr_status"):
            self.lbl_curr_status.setText(f"Sim Current: {desc}")

    def toggle_rain_fx(self) -> None:
        if self.op_mode != "sim":
            return
        self.rain_fx_active = not self.rain_fx_active
        script_path = os.path.join(self.ws_dir, "scripts", "set_current.py")
        if os.path.isfile(script_path):
            spawn_reaped([sys.executable, script_path, "--rain" if self.rain_fx_active else "--stop-rain"])
        if hasattr(self, "btn_rain_fx"):
            self.btn_rain_fx.setText(f"Rain: {'ON' if self.rain_fx_active else 'OFF'}")
            set_variant(self.btn_rain_fx, "active" if self.rain_fx_active else "default")

    def return_to_origin(self) -> None:
        if self.op_mode != "sim":
            return
        script_path = os.path.join(self.ws_dir, "scripts", "reset_rov.py")
        if os.path.isfile(script_path):
            spawn_reaped([sys.executable, script_path])
        if self.ros_thread is not None and hasattr(self.ros_thread, "set_hold_setpoint"):
            self.ros_thread.set_hold_setpoint(0.0, 0.0, -2.0)
        self.append_event_log("Sim spawn reset to origin (0, 0, -2 m).")

    # =========================================================================
    # AUDIO, CLOCK, EXTERNAL COMMANDS & CLEAN SHUTDOWN
    # =========================================================================
    def toggle_audio_alarm(self) -> None:
        self.audio_alarm_enabled = not self.audio_alarm_enabled
        self.btn_audio_toggle.setText("ALARM: ON" if self.audio_alarm_enabled else "ALARM: MUTED")
        set_variant(self.btn_audio_toggle, "default" if self.audio_alarm_enabled else "amber")

    def play_alarm_sound(self, force: bool = False) -> None:
        if not self.audio_alarm_enabled:
            return
        if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
            return
        now = time.time()
        if not force and (now - self.last_audio_alarm_time) < 3.0:
            return
        self.last_audio_alarm_time = now

        def _play():
            try:
                wav_path = resolve_alert_sound(self.ws_dir)
                res = subprocess.run(
                    ["paplay", wav_path],
                    timeout=1.5,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                if res.returncode != 0:
                    subprocess.run(
                        ["aplay", "-q", wav_path],
                        timeout=1.5,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
            except Exception:
                pass

        threading.Thread(target=_play, daemon=True).start()

    def update_hud_clock(self) -> None:
        self.lbl_hud_clock.setText(datetime.now().strftime("%H:%M:%S"))

    def append_event_log(self, message: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.event_log.appendPlainText(f"[{ts}] {message}")

    def handle_external_command(self, cmd_str: str) -> None:
        cmd = str(cmd_str).upper().strip()
        if cmd == "ESTOP":
            self.trigger_estop()
        elif cmd == "RESET_ESTOP":
            self.release_estop()
        elif cmd in ("TAB_0", "TAB_NAV"):
            self.tabs.setCurrentIndex(1)
            self.engineer_panel.sub_tabs.setCurrentIndex(0)
        elif cmd in ("TAB_1", "TAB_POS"):
            self.tabs.setCurrentIndex(1)
            self.engineer_panel.sub_tabs.setCurrentIndex(1)
        elif cmd in ("TAB_2", "TAB_TEST"):
            self.tabs.setCurrentIndex(1)
            self.engineer_panel.sub_tabs.setCurrentIndex(2)
        elif cmd == "TEST_YAW":
            self.start_step_test("yaw")
        elif cmd == "TEST_DEPTH":
            self.start_step_test("depth")
        elif cmd == "TEST_DISTURBANCE" and self.op_mode == "sim":
            self.start_step_test("disturbance")
        elif cmd == "STOP_TEST":
            self.stop_step_test()
        elif cmd in ("MINIMIZE", "HIDE"):
            self.showMinimized()
        elif cmd in ("RESTORE", "SHOW"):
            self.showNormal()

    def toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def closeEvent(self, event):
        self.plot_timer.stop()
        self.watchdog_timer.stop()
        self.clock_timer.stop()
        self.blackbox.close()
        if self._owns_ros_thread and self.ros_thread is not None:
            if hasattr(self.ros_thread, "stop"):
                self.ros_thread.stop()
            if hasattr(self.ros_thread, "wait"):
                self.ros_thread.wait(1500)
        super().closeEvent(event)


# Canonical & backward-compatible class aliases
DashboardControlGui = OffshoreControlWindow
RovControlSystemGui = OffshoreControlWindow
PidTunerGui = OffshoreControlWindow
