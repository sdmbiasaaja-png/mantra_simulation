"""
Engineer View Real-Time Diagnostic Oscilloscopes & Step Response Suite (ISA-101).
Features:
- 3 Diagnostic Sub-Views: 'Attitude & Velocity', '2D Track & Hold', 'Step & Disturbance'
- Yaw wrap-around breaker (0 <-> 360 deg transitions never draw vertical jump lines)
- Custom 3-button console toolbar ('Pause', 'Reset Zoom', 'Export 300 DPI') replacing NavigationToolbar2QT
- 100% functional Dual Theme recoloring (Dark Bridge & High-Contrast Sunlight)
- Bounded collections.deque buffers for leak-free multi-hour offshore deployments
"""

import collections
import csv
import math
import os
from datetime import datetime
from typing import Deque, Optional

import matplotlib
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .safety import break_yaw_wrap_segments
from .tokens import get_tokens
from .widgets import VitalKpiCard, set_variant

try:
    import scipy.io as sio
except ImportError:
    sio = None


class EngineerPlotsPanel(QWidget):
    """Modular Engineer View containing 3 real-time Matplotlib canvases and step-test controls."""

    open3dTwinRequested = pyqtSignal()
    stepTestRequested = pyqtSignal(str)
    stopStepTestRequested = pyqtSignal()

    def __init__(self, op_mode: str = "sim", max_points: int = 3600, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.op_mode = "real" if str(op_mode).lower() == "real" else "sim"
        self.max_points = int(max_points)
        self.theme_mode = "dark"
        self.paused = False

        self.sub_tabs = QTabWidget()
        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(4)

        # Top Engineer Action Bar (Custom Console Toolbar + 1-Click 3D Digital Twin)
        bar = QFrame()
        bar.setProperty("role", "well")
        bar_lay = QHBoxLayout(bar)
        bar_lay.setContentsMargins(8, 4, 8, 4)
        bar_lay.setSpacing(6)

        self.lbl_eng_summary = QLabel("CTE: 0.0 cm  |  Yaw Err: +0.0 deg  |  Stream: 20 Hz Window")
        self.lbl_eng_summary.setProperty("role", "mono_readout")
        bar_lay.addWidget(self.lbl_eng_summary)
        bar_lay.addStretch(1)

        self.btn_pause = QPushButton("Pause")
        self.btn_pause.clicked.connect(self.toggle_pause)
        self.btn_reset_zoom = QPushButton("Reset Zoom")
        self.btn_reset_zoom.clicked.connect(self.reset_zoom)
        self.btn_export_png = QPushButton("Export 300 DPI")
        self.btn_export_png.clicked.connect(self.export_active_plot_300dpi)
        self.btn_open_3d = QPushButton("Open 3D Digital Twin")
        self.btn_open_3d.clicked.connect(self.open3dTwinRequested.emit)

        bar_lay.addWidget(self.btn_pause)
        bar_lay.addWidget(self.btn_reset_zoom)
        bar_lay.addWidget(self.btn_export_png)
        bar_lay.addWidget(self.btn_open_3d)
        root.addWidget(bar)
        root.addWidget(self.sub_tabs, 1)

        # =====================================================================
        # SUB-TAB 0: ATTITUDE & VELOCITY
        # =====================================================================
        tab_att = QWidget()
        lay_att = QVBoxLayout(tab_att)
        lay_att.setContentsMargins(4, 4, 4, 4)
        self.fig_nav = Figure(figsize=(8, 6), dpi=100)
        self.fig_nav.subplots_adjust(left=0.08, right=0.98, top=0.94, bottom=0.08, hspace=0.38)
        self.canvas_nav = FigureCanvas(self.fig_nav)

        self.ax_yaw = self.fig_nav.add_subplot(311)
        self.ax_depth = self.fig_nav.add_subplot(312)
        self.ax_speed = self.fig_nav.add_subplot(313)

        (self.line_yaw,) = self.ax_yaw.plot([], [], lw=1.6, label="Measured Heading")
        (self.line_des_yaw,) = self.ax_yaw.plot([], [], "--", lw=1.3, label="Target Heading")
        self.ax_yaw.set_ylim(-5, 365)
        self.ax_yaw.set_ylabel("Heading (deg)")

        (self.line_depth,) = self.ax_depth.plot([], [], lw=1.6, label="Measured Depth")
        (self.line_des_depth,) = self.ax_depth.plot([], [], "--", lw=1.3, label="Target Depth")
        self.ax_depth.set_ylabel("Depth (m)")

        (self.line_speed,) = self.ax_speed.plot([], [], lw=1.6, label="Measured Speed")
        (self.line_des_speed,) = self.ax_speed.plot([], [], "--", lw=1.3, label="Target Speed")
        self.ax_speed.set_ylabel("Surge (m/s)")
        self.ax_speed.set_xlabel("Elapsed Time (s)")

        lay_att.addWidget(self.canvas_nav, 1)
        self.sub_tabs.addTab(tab_att, "Attitude & Velocity")

        # =====================================================================
        # SUB-TAB 1: 2D TRACK & HOLD
        # =====================================================================
        tab_trk = QWidget()
        lay_trk = QVBoxLayout(tab_trk)
        lay_trk.setContentsMargins(4, 4, 4, 4)
        self.fig_pos = Figure(figsize=(8, 6), dpi=100)
        self.fig_pos.subplots_adjust(left=0.09, right=0.98, top=0.93, bottom=0.09, hspace=0.34)
        self.canvas_pos = FigureCanvas(self.fig_pos)

        self.ax_traj = self.fig_pos.add_subplot(211)
        self.ax_dev = self.fig_pos.add_subplot(212)

        survey_x = [0.0, 24.0, 24.0, 0.0, 0.0]
        survey_y = [0.0, 0.0, -8.0, -8.0, 0.0]
        (self.line_survey_ref,) = self.ax_traj.plot(survey_x, survey_y, ":", lw=1.2, label="Survey Corridor")
        (self.line_traj,) = self.ax_traj.plot([], [], lw=1.7, label="Measured Track")
        (self.point_robot,) = self.ax_traj.plot([], [], "o", markersize=6, label="ROV Position")
        self.ax_traj.set_xlabel("East X (m)")
        self.ax_traj.set_ylabel("North Y (m)")

        (self.line_dx,) = self.ax_dev.plot([], [], lw=1.4, label="Surge dX (cm)")
        (self.line_dy,) = self.ax_dev.plot([], [], lw=1.4, label="Sway dY (cm)")
        (self.line_dz,) = self.ax_dev.plot([], [], lw=1.4, label="Heave dZ (cm)")
        self.ax_dev.set_xlabel("Elapsed Time (s)")
        self.ax_dev.set_ylabel("Hold Deviation (cm)")

        lay_trk.addWidget(self.canvas_pos, 1)
        self.sub_tabs.addTab(tab_trk, "2D Track & Hold")

        # =====================================================================
        # SUB-TAB 2: STEP & DISTURBANCE
        # =====================================================================
        tab_stp = QWidget()
        lay_stp = QVBoxLayout(tab_stp)
        lay_stp.setContentsMargins(4, 4, 4, 4)
        lay_stp.setSpacing(5)

        ctl_row = QHBoxLayout()
        ctl_row.setSpacing(6)
        self.btn_step_yaw = QPushButton("Step Heading (+45 deg)")
        self.btn_step_yaw.clicked.connect(lambda: self.stepTestRequested.emit("yaw"))
        self.btn_step_depth = QPushButton("Step Depth (+1.0 m)")
        self.btn_step_depth.clicked.connect(lambda: self.stepTestRequested.emit("depth"))
        ctl_row.addWidget(self.btn_step_yaw)
        ctl_row.addWidget(self.btn_step_depth)

        # Current pulse injection only exists in simulation mode!
        self.btn_step_disturb: Optional[QPushButton] = None
        if self.op_mode == "sim":
            self.btn_step_disturb = QPushButton("Current Pulse (+25 N Sim)")
            self.btn_step_disturb.clicked.connect(lambda: self.stepTestRequested.emit("disturbance"))
            ctl_row.addWidget(self.btn_step_disturb)

        self.btn_step_abort = QPushButton("Stop Test")
        self.btn_step_abort.clicked.connect(self.stopStepTestRequested.emit)
        self.btn_export_csv = QPushButton("Export CSV / MAT")
        self.btn_export_csv.clicked.connect(self._emit_csv_export)
        ctl_row.addWidget(self.btn_step_abort)
        ctl_row.addStretch(1)
        ctl_row.addWidget(self.btn_export_csv)
        lay_stp.addLayout(ctl_row)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(6)
        self.card_tr = VitalKpiCard("Rise Time", "s", "--")
        self.card_ts = VitalKpiCard("Settling (2%)", "s", "--")
        self.card_mp = VitalKpiCard("Overshoot", "%", "--")
        self.card_ess = VitalKpiCard("Steady Error", "unit", "--")
        for c in (self.card_tr, self.card_ts, self.card_mp, self.card_ess):
            c.lbl_value.setStyleSheet("font-size: 14pt; font-weight: 700;")
            kpi_row.addWidget(c)
        lay_stp.addLayout(kpi_row)

        self.lbl_step_status = QLabel("Ready — Select a closed-loop transient test above.")
        self.lbl_step_status.setProperty("role", "mono_readout")
        lay_stp.addWidget(self.lbl_step_status)

        self.fig_test = Figure(figsize=(8, 4.5), dpi=100)
        self.fig_test.subplots_adjust(left=0.09, right=0.98, top=0.91, bottom=0.12)
        self.canvas_test = FigureCanvas(self.fig_test)
        self.ax_test = self.fig_test.add_subplot(111)
        (self.line_test_act,) = self.ax_test.plot([], [], lw=1.8, label="Measured Response")
        (self.line_test_tgt,) = self.ax_test.plot([], [], "--", lw=1.4, label="Step Reference")
        self.ax_test.set_xlabel("Step Elapsed Time (s)")
        self.ax_test.set_ylabel("Amplitude")
        lay_stp.addWidget(self.canvas_test, 1)

        self.sub_tabs.addTab(tab_stp, "Step & Disturbance")

        # Bounded step-test ring buffers (zero unbounded list growth)
        self.step_times: Deque[float] = collections.deque(maxlen=5000)
        self.step_actuals: Deque[float] = collections.deque(maxlen=5000)
        self.step_targets: Deque[float] = collections.deque(maxlen=5000)
        self.step_errors: Deque[float] = collections.deque(maxlen=5000)
        self._zoom_window_sec = 25.0

        self.apply_theme("dark")

    def toggle_pause(self) -> None:
        self.paused = not self.paused
        self.btn_pause.setText("Resume" if self.paused else "Pause")
        set_variant(self.btn_pause, "amber" if self.paused else "default")

    def reset_zoom(self) -> None:
        self._zoom_window_sec = 25.0
        self.ax_yaw.set_ylim(-5, 365)
        self.canvas_nav.draw_idle()
        self.canvas_pos.draw_idle()
        self.canvas_test.draw_idle()

    def apply_theme(self, mode: str) -> None:
        self.theme_mode = "light" if str(mode).lower() == "light" else "dark"
        t = get_tokens(self.theme_mode)

        titles = (
            (self.ax_yaw, "Heading Tracking (0 - 360 deg, Wrap-Protected)"),
            (self.ax_depth, "Depth Regulation (m)"),
            (self.ax_speed, "Surge Velocity Tracking (m/s)"),
            (self.ax_traj, "Georeferenced ENU Trajectory (East X vs North Y)"),
            (self.ax_dev, "3D Station-Keeping Deviation (cm)"),
            (self.ax_test, "Closed-Loop Transient Step Response"),
        )

        for fig in (self.fig_nav, self.fig_pos, self.fig_test):
            fig.patch.set_facecolor(t["plot_fig"])

        for ax, title in titles:
            ax.set_facecolor(t["plot_ax"])
            ax.set_title(title, fontsize=9.5, fontweight="bold", color=t["text_primary"], loc="left")
            ax.tick_params(colors=t["text_secondary"], labelsize=8.5)
            ax.xaxis.label.set_color(t["text_secondary"])
            ax.yaxis.label.set_color(t["text_secondary"])
            ax.grid(True, linestyle="--", linewidth=0.6, color=t["plot_grid"], alpha=0.85)
            for spine in ax.spines.values():
                spine.set_color(t["border_strong"])

        for ln in (self.line_yaw, self.line_depth, self.line_speed, self.line_traj, self.line_dx, self.line_test_act):
            ln.set_color(t["plot_meas"])
        for ln in (self.line_des_yaw, self.line_des_depth, self.line_des_speed, self.line_dy, self.line_test_tgt):
            ln.set_color(t["plot_target"])
        for ln in (self.line_dz, self.point_robot):
            ln.set_color(t["plot_aux"])
        self.line_survey_ref.set_color(t["text_muted"])

        for ax, _ in titles:
            leg = ax.legend(loc="upper right", fontsize=8, frameon=True)
            leg.get_frame().set_facecolor(t["bg_panel"])
            leg.get_frame().set_edgecolor(t["border"])
            for txt in leg.get_texts():
                txt.set_color(t["text_primary"])

        self.canvas_nav.draw_idle()
        self.canvas_pos.draw_idle()
        self.canvas_test.draw_idle()

    def redraw(
        self,
        times: Deque[float],
        headings: Deque[float],
        des_headings: Deque[float],
        depths: Deque[float],
        des_depths: Deque[float],
        speeds: Deque[float],
        des_speeds: Deque[float],
        raw_x: Deque[float],
        raw_y: Deque[float],
        dx_cm: Deque[float],
        dy_cm: Deque[float],
        dz_cm: Deque[float],
        cur_x: float,
        cur_y: float,
    ) -> None:
        if self.paused or not times:
            return

        t_list = list(times)
        n = len(t_list)
        idx = self.sub_tabs.currentIndex()

        if idx == 0:
            if len(headings) == n:
                ty, hy = break_yaw_wrap_segments(t_list, list(headings))
                self.line_yaw.set_data(ty, hy)
            if len(des_headings) == n:
                td, hd = break_yaw_wrap_segments(t_list, list(des_headings))
                self.line_des_yaw.set_data(td, hd)
            if len(depths) == n:
                self.line_depth.set_data(t_list, list(depths))
            if len(des_depths) == n:
                self.line_des_depth.set_data(t_list, list(des_depths))
            if len(speeds) == n:
                self.line_speed.set_data(t_list, list(speeds))
            if len(des_speeds) == n:
                self.line_des_speed.set_data(t_list, list(des_speeds))

            x_min = max(0.0, t_list[-1] - self._zoom_window_sec)
            x_max = max(self._zoom_window_sec, t_list[-1] + 1.0)
            self.ax_yaw.set_xlim(x_min, x_max)
            self.ax_depth.set_xlim(x_min, x_max)
            self.ax_speed.set_xlim(x_min, x_max)

            if depths and des_depths:
                all_d = list(depths)[-400:] + list(des_depths)[-400:]
                self.ax_depth.set_ylim(min(all_d) - 0.5, max(all_d) + 0.5)
            if speeds and des_speeds:
                all_s = list(speeds)[-400:] + list(des_speeds)[-400:]
                self.ax_speed.set_ylim(min(-0.1, min(all_s) - 0.2), max(1.0, max(all_s) + 0.2))

            self.canvas_nav.draw_idle()

        elif idx == 1:
            if raw_x and raw_y:
                rx, ry = list(raw_x), list(raw_y)
                self.line_traj.set_data(rx, ry)
                self.point_robot.set_data([cur_x], [cur_y])
                min_x, max_x = min(rx + [0.0, 24.0]), max(rx + [0.0, 24.0])
                min_y, max_y = min(ry + [-8.0, 0.0]), max(ry + [-8.0, 0.0])
                self.ax_traj.set_xlim(min_x - 2.5, max_x + 2.5)
                self.ax_traj.set_ylim(min_y - 2.5, max_y + 2.5)

            if len(dx_cm) == n:
                self.line_dx.set_data(t_list, list(dx_cm))
            if len(dy_cm) == n:
                self.line_dy.set_data(t_list, list(dy_cm))
            if len(dz_cm) == n:
                self.line_dz.set_data(t_list, list(dz_cm))

            x_min = max(0.0, t_list[-1] - self._zoom_window_sec)
            x_max = max(self._zoom_window_sec, t_list[-1] + 1.0)
            self.ax_dev.set_xlim(x_min, x_max)
            if dx_cm and dy_cm and dz_cm:
                vals = list(dx_cm)[-400:] + list(dy_cm)[-400:] + list(dz_cm)[-400:]
                bound = max(15.0, max(abs(v) for v in vals) * 1.15)
                self.ax_dev.set_ylim(-bound, bound)
            self.canvas_pos.draw_idle()

        elif idx == 2 and self.step_times:
            st = list(self.step_times)
            sa = list(self.step_actuals)
            sr = list(self.step_targets)
            self.line_test_act.set_data(st, sa)
            self.line_test_tgt.set_data(st, sr)
            self.ax_test.set_xlim(0.0, max(10.0, st[-1] + 0.5))
            all_y = sa + sr
            if all_y:
                lo, hi = min(all_y), max(all_y)
                pad = max(0.5, (hi - lo) * 0.15)
                self.ax_test.set_ylim(lo - pad, hi + pad)
            self.canvas_test.draw_idle()

    def export_active_plot_300dpi(self, target_path: Optional[str] = None) -> Optional[str]:
        idx = self.sub_tabs.currentIndex()
        fig = (self.fig_nav, self.fig_pos, self.fig_test)[idx]
        if not target_path:
            ws_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
            out_dir = os.path.join(ws_dir, "logs", "exports")
            os.makedirs(out_dir, exist_ok=True)
            default_file = os.path.join(
                out_dir, f"mantra_plot_tab{idx}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            )
            target_path, _ = QFileDialog.getSaveFileName(
                self, "Export 300 DPI Plot", default_file, "PNG Image (*.png)"
            )
        if target_path:
            fig.savefig(target_path, dpi=300, facecolor=fig.get_facecolor())
            return target_path
        return None

    def _emit_csv_export(self) -> Optional[str]:
        if not self.step_times:
            return None
        ws_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        out_dir = os.path.join(ws_dir, "logs", "exports")
        os.makedirs(out_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_csv = os.path.join(out_dir, f"mantra_step_response_{stamp}.csv")
        csv_path, _ = QFileDialog.getSaveFileName(self, "Export Step Response CSV", default_csv, "CSV (*.csv)")
        if not csv_path:
            return None
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["t_s", "actual", "target", "error"])
            for t_v, a_v, r_v, e_v in zip(self.step_times, self.step_actuals, self.step_targets, self.step_errors):
                w.writerow([f"{t_v:.4f}", f"{a_v:.4f}", f"{r_v:.4f}", f"{e_v:.4f}"])
        if sio is not None:
            mat_path = os.path.splitext(csv_path)[0] + ".mat"
            sio.savemat(
                mat_path,
                {
                    "t": list(self.step_times),
                    "actual": list(self.step_actuals),
                    "target": list(self.step_targets),
                    "error": list(self.step_errors),
                },
            )
        return csv_path

    def compute_and_show_step_kpis(self, step_type: str, baseline: float, target: float) -> None:
        if len(self.step_times) < 4:
            return
        st = list(self.step_times)
        sa = list(self.step_actuals)
        se = list(self.step_errors)
        delta = abs(target - baseline)
        if step_type == "yaw":
            delta = abs(((target - baseline + 180.0) % 360.0) - 180.0)

        ess = abs(se[-1])
        unit = "deg" if step_type == "yaw" else ("m" if step_type == "depth" else "cm")
        self.card_ess.lbl_unit.setText(unit)
        self.card_ess.set_value_text(f"{ess:.2f}")

        if delta > 1e-3:
            prog = [1.0 - (abs(e) / delta) for e in se]
            t10 = next((t for t, p in zip(st, prog) if p >= 0.10), None)
            t90 = next((t for t, p in zip(st, prog) if p >= 0.90), None)
            self.card_tr.set_value_text(f"{(t90 - t10):.2f}" if (t10 is not None and t90 is not None and t90 >= t10) else "--")
            peak_over = max(0.0, (max(prog) - 1.0) * 100.0)
            self.card_mp.set_value_text(f"{peak_over:.1f}")
            band = max(0.02 * delta, 0.02)
            ts = "--"
            for idx in range(len(se)):
                if all(abs(x) <= band for x in se[idx:]):
                    ts = f"{st[idx]:.2f}"
                    break
            self.card_ts.set_value_text(ts)
        else:
            self.card_tr.set_value_text("--")
            self.card_mp.set_value_text("--")
            self.card_ts.set_value_text("--")
