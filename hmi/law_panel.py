"""
Contextual Control Law Parameter Panel (ISA-101 Zero-Scrollbar Sidebar Widget).
Automatically switches via QStackedWidget between:
  Page 0 — CASCADED PID (Baseline / Fallback):
           Compact loop selector [Yaw | Depth | Speed | 3D Hold] exposing all PID spinboxes
           without stacking 4 tall cards vertically.
  Page 1 — 18-STATE LQR-I (Optimal):
           Displays locked Q/R status ('FROZEN'), anti-windup constant ('Tt = 1.0 s'),
           live anti-windup & actuator saturation indicators, and 1 additive toggle:
           'Fossen Feedforward (FF): ON / OFF' (default ON -> 'FF_LQRI', OFF -> 'LQRI').
"""

from typing import Optional

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .widgets import SectionCard, make_spinbox, set_badge, set_variant


class ContextualLawPanel(SectionCard):
    """Compact contextual control-law parameter card (~250 px height, zero scrollbar)."""

    ffToggled = pyqtSignal(bool)
    applyYawPidRequested = pyqtSignal()
    applyDepthPidRequested = pyqtSignal()
    applySpeedPidRequested = pyqtSignal()
    applyHoldPidRequested = pyqtSignal()
    loadSadengHoldRequested = pyqtSignal()
    restoreDefaultsRequested = pyqtSignal()
    loadPresetRequested = pyqtSignal()
    savePresetRequested = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__("Control Law Parameters", parent)

        self.stack = QStackedWidget()
        self.body_layout.addWidget(self.stack)

        # =====================================================================
        # PAGE 0: CASCADED PID (SEGMENTED YAW / DEPTH / SPEED / 3D HOLD)
        # =====================================================================
        page_pid = QWidget()
        pid_lay = QVBoxLayout(page_pid)
        pid_lay.setContentsMargins(0, 0, 0, 0)
        pid_lay.setSpacing(4)

        loop_bar = QHBoxLayout()
        loop_bar.setSpacing(3)
        self.btn_loop_yaw = QPushButton("Yaw")
        self.btn_loop_depth = QPushButton("Depth")
        self.btn_loop_speed = QPushButton("Speed")
        self.btn_loop_hold = QPushButton("3D Hold")
        self._loop_buttons = [
            self.btn_loop_yaw,
            self.btn_loop_depth,
            self.btn_loop_speed,
            self.btn_loop_hold,
        ]
        for idx, b in enumerate(self._loop_buttons):
            b.clicked.connect(lambda _=False, i=idx: self.select_pid_subloop(i))
            loop_bar.addWidget(b)
        pid_lay.addLayout(loop_bar)

        self.pid_loop_stack = QStackedWidget()
        pid_lay.addWidget(self.pid_loop_stack)

        # Subpage 0: Heading (Yaw) PID
        self.spin_kp_yaw = make_spinbox(0.0, 10.0, 0.05, 2, 0.95)
        self.spin_ki_yaw = make_spinbox(0.0, 5.0, 0.01, 2, 0.00)
        self.spin_kd_yaw = make_spinbox(0.0, 10.0, 0.05, 2, 0.55)
        self.spin_max_yaw_rate = make_spinbox(0.1, 3.0, 0.10, 2, 1.20)
        self.pid_loop_stack.addWidget(
            self._build_4spin_page(
                ("Kp Yaw", self.spin_kp_yaw),
                ("Ki Yaw", self.spin_ki_yaw),
                ("Kd Yaw", self.spin_kd_yaw),
                ("Max Rate (rad/s)", self.spin_max_yaw_rate),
                "Apply Yaw PID",
                self.applyYawPidRequested.emit,
            )
        )

        # Subpage 1: Depth (Heave) PID
        self.spin_kp_depth = make_spinbox(0.0, 10.0, 0.05, 2, 0.70)
        self.spin_ki_depth = make_spinbox(0.0, 5.0, 0.01, 2, 0.00)
        self.spin_kd_depth = make_spinbox(0.0, 10.0, 0.05, 2, 0.25)
        self.spin_max_depth_rate = make_spinbox(0.05, 2.0, 0.05, 2, 0.30)
        self.pid_loop_stack.addWidget(
            self._build_4spin_page(
                ("Kp Depth", self.spin_kp_depth),
                ("Ki Depth", self.spin_ki_depth),
                ("Kd Depth", self.spin_kd_depth),
                ("Max Sink (m/s)", self.spin_max_depth_rate),
                "Apply Depth PID",
                self.applyDepthPidRequested.emit,
            )
        )

        # Subpage 2: Surge Speed PID
        self.spin_kp_speed = make_spinbox(0.0, 10.0, 0.05, 2, 0.85)
        self.spin_ki_speed = make_spinbox(0.0, 5.0, 0.01, 2, 0.45)
        self.spin_kd_speed = make_spinbox(0.0, 10.0, 0.05, 2, 0.10)
        self.spin_max_speed = make_spinbox(0.15, 1.50, 0.05, 2, 0.80)
        self.pid_loop_stack.addWidget(
            self._build_4spin_page(
                ("Kp Speed", self.spin_kp_speed),
                ("Ki Speed", self.spin_ki_speed),
                ("Kd Speed", self.spin_kd_speed),
                ("Max Speed (m/s)", self.spin_max_speed),
                "Apply Speed PID",
                self.applySpeedPidRequested.emit,
            )
        )

        # Subpage 3: 3D Hold Station-Keeping PID (axis selector keeps height compact!)
        hold_page = QWidget()
        hold_lay = QVBoxLayout(hold_page)
        hold_lay.setContentsMargins(0, 2, 0, 0)
        hold_lay.setSpacing(4)

        axis_row = QHBoxLayout()
        lbl_ax = QLabel("Hold Axis:")
        lbl_ax.setProperty("role", "field_label")
        self.combo_hold_axis = QComboBox()
        self.combo_hold_axis.addItems(["Surge (X)", "Sway (Y)", "Heave (Z)", "Yaw (Hdg)"])
        axis_row.addWidget(lbl_ax)
        axis_row.addWidget(self.combo_hold_axis, 1)
        hold_lay.addLayout(axis_row)

        self.hold_axis_stack = QStackedWidget()
        self.combo_hold_axis.currentIndexChanged.connect(self.hold_axis_stack.setCurrentIndex)

        self.spin_kp_surge = make_spinbox(0.0, 600.0, 5.0, 1, 95.0)
        self.spin_ki_surge = make_spinbox(0.0, 300.0, 2.0, 1, 25.0)
        self.spin_kd_surge = make_spinbox(0.0, 600.0, 5.0, 1, 85.0)
        self.spin_kp_sway = make_spinbox(0.0, 600.0, 5.0, 1, 115.0)
        self.spin_ki_sway = make_spinbox(0.0, 300.0, 2.0, 1, 30.0)
        self.spin_kd_sway = make_spinbox(0.0, 600.0, 5.0, 1, 95.0)
        self.spin_kp_heave = make_spinbox(0.0, 600.0, 5.0, 1, 85.0)
        self.spin_ki_heave = make_spinbox(0.0, 300.0, 2.0, 1, 25.0)
        self.spin_kd_heave = make_spinbox(0.0, 600.0, 5.0, 1, 55.0)
        self.spin_kp_hold_yaw = make_spinbox(0.0, 900.0, 10.0, 1, 450.0)
        self.spin_ki_hold_yaw = make_spinbox(0.0, 300.0, 2.0, 1, 35.0)
        self.spin_kd_hold_yaw = make_spinbox(0.0, 600.0, 5.0, 1, 180.0)

        for kp_s, ki_s, kd_s in (
            (self.spin_kp_surge, self.spin_ki_surge, self.spin_kd_surge),
            (self.spin_kp_sway, self.spin_ki_sway, self.spin_kd_sway),
            (self.spin_kp_heave, self.spin_ki_heave, self.spin_kd_heave),
            (self.spin_kp_hold_yaw, self.spin_ki_hold_yaw, self.spin_kd_hold_yaw),
        ):
            aw = QWidget()
            ag = QGridLayout(aw)
            ag.setContentsMargins(0, 0, 0, 0)
            ag.setHorizontalSpacing(6)
            ag.setVerticalSpacing(3)
            for col_i, (nm, sp) in enumerate((("Kp", kp_s), ("Ki", ki_s), ("Kd", kd_s))):
                l_nm = QLabel(nm)
                l_nm.setProperty("role", "field_label")
                ag.addWidget(l_nm, 0, col_i)
                ag.addWidget(sp, 1, col_i)
            self.hold_axis_stack.addWidget(aw)
        hold_lay.addWidget(self.hold_axis_stack)

        hold_btns = QHBoxLayout()
        hold_btns.setSpacing(4)
        btn_apply_hold = QPushButton("Apply Hold")
        btn_apply_hold.setToolTip("Apply hold gains")
        btn_apply_hold.clicked.connect(self.applyHoldPidRequested.emit)
        btn_sadeng_hold = QPushButton("Sadeng Preset")
        btn_sadeng_hold.clicked.connect(self.loadSadengHoldRequested.emit)
        hold_btns.addWidget(btn_apply_hold)
        hold_btns.addWidget(btn_sadeng_hold)
        hold_lay.addLayout(hold_btns)
        self.pid_loop_stack.addWidget(hold_page)

        # Preset management row
        preset_row = QHBoxLayout()
        preset_row.setSpacing(4)
        btn_def = QPushButton("Defaults")
        btn_def.clicked.connect(self.restoreDefaultsRequested.emit)
        btn_load = QPushButton("Load")
        btn_load.setToolTip("Load PID preset from JSON")
        btn_load.clicked.connect(self.loadPresetRequested.emit)
        btn_save = QPushButton("Save")
        btn_save.setToolTip("Save PID preset to JSON")
        btn_save.clicked.connect(self.savePresetRequested.emit)
        preset_row.addWidget(btn_def)
        preset_row.addWidget(btn_load)
        preset_row.addWidget(btn_save)
        pid_lay.addLayout(preset_row)

        self.stack.addWidget(page_pid)

        # =====================================================================
        # PAGE 1: 18-STATE LQR-I OPTIMAL + FOSSEN FEEDFORWARD (FF) TOGGLE
        # =====================================================================
        page_lqri = QWidget()
        lqri_lay = QVBoxLayout(page_lqri)
        lqri_lay.setContentsMargins(0, 2, 0, 0)
        lqri_lay.setSpacing(5)

        grid_meta = QGridLayout()
        grid_meta.setContentsMargins(0, 0, 0, 0)
        grid_meta.setHorizontalSpacing(6)
        grid_meta.setVerticalSpacing(4)

        l_qr = QLabel("Q / R Weights:")
        l_qr.setProperty("role", "field_label")
        self.lbl_qr_frozen = QLabel("FROZEN (CARE)")
        set_badge(self.lbl_qr_frozen, "FROZEN (CARE)", "nominal")
        grid_meta.addWidget(l_qr, 0, 0)
        grid_meta.addWidget(self.lbl_qr_frozen, 0, 1)

        l_tt = QLabel("Anti-Windup Tt:")
        l_tt.setProperty("role", "field_label")
        self.lbl_tt_val = QLabel("1.0 s")
        self.lbl_tt_val.setToolTip("Anti-windup Tt: 1.0 s (Blind Current)")
        self.lbl_tt_val.setProperty("role", "mono_readout")
        grid_meta.addWidget(l_tt, 1, 0)
        grid_meta.addWidget(self.lbl_tt_val, 1, 1)

        l_aw = QLabel("Anti-Windup:")
        l_aw.setProperty("role", "field_label")
        self.lbl_aw_state = QLabel("IDLE")
        set_badge(self.lbl_aw_state, "IDLE", "neutral")
        grid_meta.addWidget(l_aw, 2, 0)
        grid_meta.addWidget(self.lbl_aw_state, 2, 1)

        l_sat = QLabel("Actuator Load:")
        l_sat.setProperty("role", "field_label")
        self.bar_sat = QProgressBar()
        self.bar_sat.setRange(0, 100)
        self.bar_sat.setValue(0)
        self.bar_sat.setFormat("%p%")
        self.bar_sat.setFixedHeight(16)
        grid_meta.addWidget(l_sat, 3, 0)
        grid_meta.addWidget(self.bar_sat, 3, 1)

        lqri_lay.addLayout(grid_meta)

        self.ff_enabled = True
        self.btn_ff_toggle = QPushButton("Fossen Feedforward (FF): ON")
        set_variant(self.btn_ff_toggle, "active")
        self.btn_ff_toggle.setToolTip(
            "ON -> Proposed Fossen 6-DOF Inverse Dynamics FF + 18-State LQR-I ('FF_LQRI')\n"
            "OFF -> Pure 18-State MIMO LQR-I ('LQRI')"
        )
        self.btn_ff_toggle.clicked.connect(self._on_ff_clicked)
        lqri_lay.addWidget(self.btn_ff_toggle)

        self.lbl_lqri_dispatch = QLabel("Requested Dispatch: FF + LQR-I (18-State)")
        self.lbl_lqri_dispatch.setProperty("role", "mono_readout")
        self.lbl_lqri_dispatch.setWordWrap(True)
        lqri_lay.addWidget(self.lbl_lqri_dispatch)
        lqri_lay.addStretch(1)

        self.stack.addWidget(page_lqri)
        self.select_pid_subloop(0)

    def _build_4spin_page(self, s1, s2, s3, s4, btn_label: str, callback) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 2, 0, 0)
        lay.setSpacing(4)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(3)
        for idx, (lbl_txt, sb) in enumerate((s1, s2, s3, s4)):
            r, c = divmod(idx, 2)
            lbl = QLabel(lbl_txt)
            lbl.setProperty("role", "field_label")
            grid.addWidget(lbl, r * 2, c)
            grid.addWidget(sb, r * 2 + 1, c)
        lay.addLayout(grid)
        btn = QPushButton(btn_label)
        btn.clicked.connect(callback)
        lay.addWidget(btn)
        return w

    def select_pid_subloop(self, index: int) -> None:
        self.pid_loop_stack.setCurrentIndex(index)
        for i, btn in enumerate(self._loop_buttons):
            set_variant(btn, "active" if i == index else "default")

    def set_law_family(self, base_family: str, ff_enabled: Optional[bool] = None) -> None:
        if ff_enabled is not None:
            self.set_ff_state(ff_enabled, emit_signal=False)
        is_lqri = str(base_family).upper().strip() in ("LQRI", "FF_LQRI", "18-STATE LQR-I")
        self.stack.setCurrentIndex(1 if is_lqri else 0)
        self.lbl_title.setText(
            "18-STATE LQR-I PARAMETERS" if is_lqri else "CASCADED PID PARAMETERS"
        )

    def set_ff_state(self, enabled: bool, emit_signal: bool = False) -> None:
        self.ff_enabled = bool(enabled)
        if self.ff_enabled:
            self.btn_ff_toggle.setText("Fossen Feedforward (FF): ON")
            set_variant(self.btn_ff_toggle, "active")
            self.lbl_lqri_dispatch.setText("Requested Dispatch: FF + LQR-I (18-State)")
        else:
            self.btn_ff_toggle.setText("Fossen Feedforward (FF): OFF")
            set_variant(self.btn_ff_toggle, "default")
            self.lbl_lqri_dispatch.setText("Requested Dispatch: LQR-I (18-State Pure)")
        if emit_signal:
            self.ffToggled.emit(self.ff_enabled)

    def _on_ff_clicked(self) -> None:
        self.set_ff_state(not self.ff_enabled, emit_signal=True)

    def update_lqri_diagnostics(self, aw_active: bool, sat_ratio: float) -> None:
        pct = int(round(max(0.0, min(100.0, float(sat_ratio) * 100.0))))
        self.bar_sat.setValue(pct)
        if aw_active or pct >= 99:
            set_badge(self.lbl_aw_state, "ACTIVE (CLAMP)", "warning" if pct < 99 else "critical")
        else:
            set_badge(self.lbl_aw_state, "IDLE", "nominal" if pct > 0 else "neutral")
