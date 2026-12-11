"""
Mini Top-Down 8-Thruster T200 Vector Load Visualization (ISA-101 Color-by-Exception).
Replaces cramped raw PWM text rows with bidirectional effort bars mapped against
the ±40 N / 1100..1900 us T200 actuator envelope:
  - Normal (< 85%)      : Restrained steel blue
  - High load (> 85%)   : Industrial Amber (#F59E0B)
  - Saturated (>= 99%)  : Offshore Crimson (#DC2626)
  - No RC_OUT in REAL   : Honest 'N/A (NO RC_OUT)' state (zero fake synthesized PWMs)
"""

from typing import List, Optional

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import QSizePolicy, QWidget

from .tokens import get_tokens


class ThrusterTopDownWidget(QWidget):
    """Compact top-down ROV propulsion load diagram for T1..T8 (4 vectored + 4 heave)."""

    THRUSTER_LABELS = (
        ("T1", "FL 45°"),
        ("T2", "FR 45°"),
        ("T3", "RL 45°"),
        ("T4", "RR 45°"),
        ("T5", "V-FL"),
        ("T6", "V-FR"),
        ("T7", "V-RL"),
        ("T8", "V-RR"),
    )

    def __init__(self, op_mode: str = "sim", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.op_mode = "real" if str(op_mode).lower() == "real" else "sim"
        self.theme_mode = "dark"
        self._pwms: List[int] = [1500] * 8
        self._has_data: bool = False
        self._source: str = "none"
        self.setMinimumHeight(185)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    @property
    def peak_load_pct(self) -> float:
        if not self._has_data:
            return 0.0
        return max(min(100.0, abs(p - 1500) / 4.0) for p in self._pwms)

    def set_theme(self, mode: str) -> None:
        self.theme_mode = mode
        self.update()

    def set_thruster_pwms(self, pwms: List[int], source: str = "rc_out") -> None:
        if not pwms or len(pwms) < 8:
            return
        if self.op_mode == "real" and source == "sim_estimate":
            return
        self._pwms = [max(1100, min(1900, int(v))) for v in pwms[:8]]
        self._has_data = True
        self._source = source
        self.update()

    def _bar_color(self, load_pct: float, tokens: dict) -> QColor:
        mag = abs(load_pct)
        if mag >= 99.0:
            return QColor("#DC2626")
        if mag > 85.0:
            return QColor("#F59E0B")
        return QColor(tokens["bar_normal"])

    def paintEvent(self, _event):
        t = get_tokens(self.theme_mode)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        painter.fillRect(QRectF(0, 0, w, h), QColor(t["bg_well"]))
        painter.setPen(QPen(QColor(t["border"]), 1.0))
        painter.drawRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0))

        mono_sm = QFont("JetBrains Mono", 8)
        mono_sm.setBold(True)
        painter.setFont(mono_sm)

        # Header status line inside canvas
        peak = self.peak_load_pct
        if not self._has_data:
            src_txt = "N/A (AWAITING /mavros/rc/out)" if self.op_mode == "real" else "STANDBY (SIM)"
            hdr_col = QColor(t["text_muted"])
        else:
            tag = "EST (SIM)" if self._source == "sim_estimate" else "RC_OUT"
            src_txt = f"{tag} | PEAK {peak:4.0f}% (±40 N)"
            hdr_col = self._bar_color(peak, t) if peak > 85.0 else QColor(t["text_secondary"])

        painter.setPen(hdr_col)
        painter.drawText(QRectF(8, 4, w - 16, 16), Qt.AlignLeft | Qt.AlignVCenter, "8x T200 PROPULSION LOAD")
        painter.drawText(QRectF(8, 4, w - 16, 16), Qt.AlignRight | Qt.AlignVCenter, src_txt)

        # Center miniature top-down ROV frame silhouette
        cx = w * 0.50
        cy = 24.0 + (h - 30.0) * 0.50
        hull_w = min(68.0, w * 0.18)
        hull_h = min(92.0, (h - 44.0) * 0.68)
        hull_rect = QRectF(cx - hull_w / 2.0, cy - hull_h / 2.0, hull_w, hull_h)
        painter.setBrush(QColor(t["hull_fill"]))
        painter.setPen(QPen(QColor(t["hull_stroke"]), 1.3))
        painter.drawRoundedRect(hull_rect, 6.0, 6.0)

        # Bow arrow pointing UP (FWD +X)
        bow = QPolygonF([
            QPointF(cx, hull_rect.top() + 8.0),
            QPointF(cx - 7.0, hull_rect.top() + 20.0),
            QPointF(cx + 7.0, hull_rect.top() + 20.0),
        ])
        painter.setBrush(QColor(t["text_secondary"]))
        painter.setPen(Qt.NoPen)
        painter.drawPolygon(bow)
        painter.setPen(QColor(t["text_secondary"]))
        painter.drawText(QRectF(cx - 24, cy - 4, 48, 16), Qt.AlignCenter, "ROV")

        # Left column: T1, T3, T5, T7 (Port side: FL, RL, V-FL, V-RL)
        # Right column: T2, T4, T6, T8 (Starboard side: FR, RR, V-FR, V-RR)
        left_indices = [0, 4, 6, 2]   # T1(FL), T5(V-FL), T7(V-RL), T3(RL)
        right_indices = [1, 5, 7, 3]  # T2(FR), T6(V-FR), T8(V-RR), T4(RR)

        col_w = max(72.0, (hull_rect.left() - 18.0))
        row_top = 26.0
        avail_h = max(110.0, h - row_top - 8.0)
        row_step = avail_h / 4.0

        def _draw_gauge(idx: int, x0: float, y0: float, gw: float):
            t_name, t_role = self.THRUSTER_LABELS[idx]
            pwm = self._pwms[idx]
            signed_pct = ((pwm - 1500) / 400.0) * 100.0 if self._has_data else 0.0
            signed_pct = max(-100.0, min(100.0, signed_pct))
            force_n = (signed_pct / 100.0) * 40.0

            painter.setPen(QColor(t["text_primary"]))
            lbl = f"{t_name} {t_role}"
            val_txt = f"{force_n:+4.0f}N" if self._has_data else "N/A"
            painter.drawText(QRectF(x0, y0, gw, 13), Qt.AlignLeft | Qt.AlignVCenter, lbl)
            painter.setPen(self._bar_color(signed_pct, t) if abs(signed_pct) > 85.0 else QColor(t["text_secondary"]))
            painter.drawText(QRectF(x0, y0, gw, 13), Qt.AlignRight | Qt.AlignVCenter, val_txt)

            # Bidirectional bar track (-40N .. 0 .. +40N)
            bar_y = y0 + 15.0
            bar_h = 8.0
            painter.setBrush(QColor(t["bar_track"]))
            painter.setPen(QPen(QColor(t["border"]), 1.0))
            painter.drawRoundedRect(QRectF(x0, bar_y, gw, bar_h), 2.0, 2.0)

            mid_x = x0 + gw * 0.5
            if self._has_data and abs(signed_pct) >= 1.0:
                span = (abs(signed_pct) / 100.0) * (gw * 0.5 - 1.0)
                bx = mid_x if signed_pct > 0 else (mid_x - span)
                painter.setBrush(self._bar_color(signed_pct, t))
                painter.setPen(Qt.NoPen)
                painter.drawRect(QRectF(bx, bar_y + 1.0, span, bar_h - 2.0))

            # Center zero tick
            painter.setPen(QPen(QColor(t["border_strong"]), 1.0))
            painter.drawLine(QPointF(mid_x, bar_y), QPointF(mid_x, bar_y + bar_h))

        for row_i, t_idx in enumerate(left_indices):
            _draw_gauge(t_idx, 8.0, row_top + row_i * row_step, col_w)

        right_x0 = hull_rect.right() + 10.0
        right_w = max(72.0, w - right_x0 - 8.0)
        for row_i, t_idx in enumerate(right_indices):
            _draw_gauge(t_idx, right_x0, row_top + row_i * row_step, right_w)

        painter.end()
