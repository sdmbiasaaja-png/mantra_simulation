"""
Pilot View Optical Feed & Minimal Integrated Subsea HUD (ISA-101 Compliant):
- Top Compass Tape (sliding heading scale + target heading bug)
- Right Depth & Altitude Ladder (depth scale + target depth marker)
- Thin Center Artificial Horizon (pitch/roll attitude reference)
- Clean optical placeholder when live camera topic has not published frames yet
"""

import math
from typing import Optional

from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QImage, QPainter, QPen
from PyQt5.QtWidgets import QSizePolicy, QWidget

from .tokens import get_tokens


class CameraHudWidget(QWidget):
    """Primary Pilot View optical viewport with minimal non-cluttered subsea HUD."""

    open3dRequested = pyqtSignal()

    def __init__(self, op_mode: str = "sim", camera_topic: str = "/stereo_left", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.op_mode = "real" if str(op_mode).lower() == "real" else "sim"
        self.camera_topic = camera_topic
        self.theme_mode = "dark"
        self._frame: Optional[QImage] = None

        self.heading_deg: float = 0.0
        self.target_heading_deg: float = 0.0
        self.depth_m: float = 0.0
        self.target_depth_m: float = 2.0
        self.altitude_m: float = 8.0
        self.roll_deg: float = 0.0
        self.pitch_deg: float = 0.0
        self.is_stale: bool = False
        self.estop_active: bool = False
        self.leak_detected: bool = False

        self.setMinimumSize(420, 260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_theme(self, mode: str) -> None:
        self.theme_mode = mode
        self.update()

    def update_frame(self, qimg: QImage) -> None:
        if qimg is not None and not qimg.isNull():
            self._frame = qimg
            self.update()

    def update_hud_state(
        self,
        heading: float,
        des_heading: float,
        depth: float,
        des_depth: float,
        altitude: float,
        roll: float,
        pitch: float,
        stale: bool = False,
        estop: bool = False,
        leak: bool = False,
    ) -> None:
        self.heading_deg = float(heading) % 360.0
        self.target_heading_deg = float(des_heading) % 360.0
        self.depth_m = float(depth)
        self.target_depth_m = float(des_depth)
        self.altitude_m = float(altitude)
        self.roll_deg = float(roll)
        self.pitch_deg = float(pitch)
        self.is_stale = bool(stale)
        self.estop_active = bool(estop)
        self.leak_detected = bool(leak)
        self.update()

    def mouseDoubleClickEvent(self, event):
        if self._frame is None:
            self.open3dRequested.emit()
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, _event):
        t = get_tokens(self.theme_mode)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        bg_col = QColor("#0E131A") if self.theme_mode == "dark" else QColor("#E2E8F0")
        painter.fillRect(QRectF(0, 0, w, h), bg_col)

        # 1. Optical video frame or clean standby placeholder
        if self._frame is not None and not self._frame.isNull():
            scaled = self._frame.scaled(int(w), int(h), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            ox = (w - scaled.width()) * 0.5
            oy = (h - scaled.height()) * 0.5
            painter.drawImage(QPointF(ox, oy), scaled)
        else:
            font_lbl = QFont("JetBrains Mono", 10)
            font_lbl.setBold(True)
            painter.setFont(font_lbl)
            painter.setPen(QColor(t["text_muted"]))
            mode_note = "SIMULATION STANDBY — DOUBLE-CLICK FOR 3D DIGITAL TWIN" if self.op_mode == "sim" else "AWAITING SUBSEA OPTICAL STREAM"
            painter.drawText(
                QRectF(20, h * 0.5 - 38, w - 70, 22),
                Qt.AlignCenter,
                f"NO VIDEO SIGNAL  ({self.camera_topic})",
            )
            font_sub = QFont("Inter", 9)
            painter.setFont(font_sub)
            painter.drawText(QRectF(20, h * 0.5 + 22, w - 70, 20), Qt.AlignCenter, mode_note)

        hud_fg = QColor("#E5E7EB") if (self._frame is not None or self.theme_mode == "dark") else QColor("#0F172A")
        if self.is_stale:
            hud_fg.setAlpha(115)
        hud_muted = QColor(hud_fg)
        hud_muted.setAlpha(155)
        amber = QColor("#F59E0B")

        mono = QFont("JetBrains Mono", 9)
        mono.setBold(True)
        painter.setFont(mono)

        # 2. Top Compass Tape (±45 deg around current heading)
        tape_w = min(380.0, w - 120.0)
        tape_x = (w - tape_w) * 0.5
        tape_y = 10.0
        tape_h = 26.0
        scrim = QColor(15, 23, 34, 155) if self.theme_mode == "dark" else QColor(248, 250, 252, 195)
        painter.fillRect(QRectF(tape_x, tape_y, tape_w, tape_h), scrim)
        painter.setPen(QPen(hud_muted, 1.0))
        painter.drawRect(QRectF(tape_x, tape_y, tape_w, tape_h))

        px_per_deg = (tape_w * 0.5) / 45.0
        center_x = tape_x + tape_w * 0.5
        base_deg = int(round(self.heading_deg))
        for offset in range(-45, 46):
            deg = (base_deg + offset) % 360
            tx = center_x + (deg - self.heading_deg if abs(deg - self.heading_deg) <= 180 else ((deg - self.heading_deg + 180) % 360 - 180)) * px_per_deg
            if tx < tape_x + 6 or tx > tape_x + tape_w - 6:
                continue
            if deg % 15 == 0:
                painter.setPen(QPen(hud_fg, 1.2))
                painter.drawLine(QPointF(tx, tape_y + tape_h - 7), QPointF(tx, tape_y + tape_h))
                cardinal = {0: "N", 90: "E", 180: "S", 270: "W"}.get(deg, f"{deg:03d}")
                painter.drawText(QRectF(tx - 16, tape_y + 2, 32, 14), Qt.AlignCenter, cardinal)
            elif deg % 5 == 0:
                painter.setPen(QPen(hud_muted, 1.0))
                painter.drawLine(QPointF(tx, tape_y + tape_h - 4), QPointF(tx, tape_y + tape_h))

        # Target heading bug on compass tape
        hdg_diff = ((self.target_heading_deg - self.heading_deg + 180.0) % 360.0) - 180.0
        if abs(hdg_diff) <= 45.0:
            bug_x = center_x + hdg_diff * px_per_deg
            painter.setPen(QPen(amber, 2.0))
            painter.drawLine(QPointF(bug_x, tape_y + 2), QPointF(bug_x, tape_y + tape_h - 2))

        # Center lubber line
        painter.setPen(QPen(QColor("#10B981"), 2.0))
        painter.drawLine(QPointF(center_x, tape_y + tape_h - 8), QPointF(center_x, tape_y + tape_h + 4))

        # 3. Thin Artificial Horizon at center
        cx = w * 0.5
        cy = h * 0.5
        roll_rad = math.radians(max(-60.0, min(60.0, self.roll_deg)))
        pitch_px = max(-60.0, min(60.0, self.pitch_deg)) * 1.8
        half_span = min(85.0, w * 0.16)

        painter.save()
        painter.translate(cx, cy + pitch_px)
        painter.rotate(-math.degrees(roll_rad))
        thin_pen = QPen(hud_muted, 1.1)
        painter.setPen(thin_pen)
        painter.drawLine(QPointF(-half_span, 0), QPointF(-18.0, 0))
        painter.drawLine(QPointF(18.0, 0), QPointF(half_span, 0))
        painter.restore()

        # Fixed aircraft/ROV bore reticle
        painter.setPen(QPen(hud_fg, 1.4))
        painter.drawLine(QPointF(cx - 8, cy), QPointF(cx + 8, cy))
        painter.drawLine(QPointF(cx, cy - 6), QPointF(cx, cy + 6))

        # 4. Right Depth Scale Ladder
        lad_w = 50.0
        lad_x = w - lad_w - 8.0
        lad_y = 46.0
        lad_h = max(120.0, h - 92.0)
        painter.fillRect(QRectF(lad_x, lad_y, lad_w, lad_h), scrim)
        painter.setPen(QPen(hud_muted, 1.0))
        painter.drawRect(QRectF(lad_x, lad_y, lad_w, lad_h))

        mid_y = lad_y + lad_h * 0.5
        px_per_m = (lad_h * 0.5) / 3.0  # ±3 m window around current depth
        min_d = max(0.0, self.depth_m - 3.0)
        max_d = self.depth_m + 3.0
        d_tick = math.floor(min_d * 2.0) / 2.0
        while d_tick <= max_d:
            ty = mid_y + (d_tick - self.depth_m) * px_per_m
            if lad_y + 8 <= ty <= lad_y + lad_h - 8:
                is_whole = abs(d_tick - round(d_tick)) < 1e-3
                painter.setPen(QPen(hud_fg if is_whole else hud_muted, 1.0))
                painter.drawLine(QPointF(lad_x, ty), QPointF(lad_x + (8 if is_whole else 5), ty))
                if is_whole:
                    painter.drawText(QRectF(lad_x + 10, ty - 7, lad_w - 12, 14), Qt.AlignLeft | Qt.AlignVCenter, f"{d_tick:.0f}m")
            d_tick += 0.5

        # Target depth bug on right ladder
        d_err = self.target_depth_m - self.depth_m
        if abs(d_err) <= 3.0:
            by = mid_y + d_err * px_per_m
            painter.setPen(QPen(amber, 2.0))
            painter.drawLine(QPointF(lad_x, by), QPointF(lad_x + 12, by))

        # Current depth marker box
        painter.fillRect(QRectF(lad_x + 1, mid_y - 9, lad_w - 2, 18), QColor(16, 185, 129, 55))
        painter.setPen(QPen(QColor("#10B981"), 1.2))
        painter.drawText(QRectF(lad_x + 2, mid_y - 9, lad_w - 4, 18), Qt.AlignCenter, f"{self.depth_m:.1f}m")

        # 5. Priority Critical Banners (LEAK / E-STOP / STALE)
        if self.leak_detected or self.estop_active or self.is_stale:
            if self.leak_detected:
                b_txt, b_col = "ALERT: SUBSEA ENCLOSURE LEAK DETECTED", QColor("#DC2626")
            elif self.estop_active:
                b_txt, b_col = "E-STOP LATCHED — THRUSTERS KILLED (1500 us)", QColor("#DC2626")
            else:
                b_txt, b_col = "TELEMETRY STALE (> 500 ms)", QColor("#D97706")
            painter.fillRect(QRectF(10, 10, 290, 24), b_col)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(QRectF(16, 10, 278, 24), Qt.AlignLeft | Qt.AlignVCenter, b_txt)

        painter.setPen(QPen(QColor(t["border"]), 1.0))
        painter.drawRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0))
        painter.end()
