"""
Reusable ISA-101 Industrial Offshore Widgets:
- SectionCard: Clean titled container without sci-fi codes or underscores.
- HoldConfirmButton: Press-and-hold safety interlock button (prevents accidental ARM at sea).
- VitalKpiCard: 22 pt tabular monospace readout with dimmed unit and STALE visual dimming.
"""

from typing import Optional

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import (
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .tokens import get_tokens


def repolish(widget: Optional[QWidget]) -> None:
    if widget is None:
        return
    st = widget.style()
    if st is not None:
        st.unpolish(widget)
        st.polish(widget)
    widget.update()


def set_variant(btn: Optional[QPushButton], variant: str) -> None:
    if btn is None:
        return
    if btn.property("variant") != variant:
        btn.setProperty("variant", variant)
        repolish(btn)


def set_badge(lbl: Optional[QLabel], text: str, severity: str = "neutral") -> None:
    if lbl is None:
        return
    lbl.setText(text)
    if lbl.property("role") != "badge":
        lbl.setProperty("role", "badge")
    if lbl.property("severity") != severity:
        lbl.setProperty("severity", severity)
    repolish(lbl)


def make_spinbox(
    min_val: float,
    max_val: float,
    step: float,
    decimals: int = 2,
    value: Optional[float] = None,
) -> QDoubleSpinBox:
    sb = QDoubleSpinBox()
    sb.setDecimals(decimals)
    sb.setRange(min_val, max_val)
    sb.setSingleStep(step)
    if value is not None:
        sb.setValue(value)
    return sb


class SectionCard(QFrame):
    """Clean ISA-101 titled container card with compact vertical rhythm."""

    def __init__(self, title: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setProperty("role", "card")
        self.outer_layout = QVBoxLayout(self)
        self.outer_layout.setContentsMargins(8, 6, 8, 6)
        self.outer_layout.setSpacing(5)

        self.header_row = QHBoxLayout()
        self.header_row.setContentsMargins(0, 0, 0, 0)
        self.header_row.setSpacing(6)

        self.lbl_title = QLabel(title.upper())
        self.lbl_title.setProperty("role", "card_title")
        self.header_row.addWidget(self.lbl_title)
        self.header_row.addStretch(1)
        self.outer_layout.addLayout(self.header_row)

        self.body_layout = QVBoxLayout()
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(5)
        self.outer_layout.addLayout(self.body_layout)


class HoldConfirmButton(QPushButton):
    """
    Safety interlock button requiring a continuous press-and-hold (default 550 ms)
    before emitting `confirmed`. Short taps display a brief 'HOLD TO CONFIRM' hint.
    """

    confirmed = pyqtSignal()

    def __init__(
        self,
        label: str,
        hold_ms: int = 550,
        variant: str = "emerald",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(label, parent)
        self._base_label = label
        self._hold_ms = max(200, int(hold_ms))
        self._progress = 0.0
        self._theme_mode = "dark"
        self.setProperty("variant", variant)

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(40)
        self._tick_timer.timeout.connect(self._on_tick)

        self._hint_timer = QTimer(self)
        self._hint_timer.setSingleShot(True)
        self._hint_timer.timeout.connect(self._restore_label)

    def set_base_label(self, label: str) -> None:
        self._base_label = label
        if not self._tick_timer.isActive() and not self._hint_timer.isActive():
            self.setText(label)

    def set_theme(self, mode: str) -> None:
        self._theme_mode = mode
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.isEnabled():
            self._hint_timer.stop()
            self._progress = 0.05
            self.setText("HOLDING...")
            self._tick_timer.start()
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._tick_timer.isActive():
            self._tick_timer.stop()
            if self._progress < 1.0:
                self._progress = 0.0
                self.setText("HOLD 0.6s!")
                self._hint_timer.start(1100)
                self.update()
        super().mouseReleaseEvent(event)

    def _on_tick(self) -> None:
        self._progress += 40.0 / float(self._hold_ms)
        if self._progress >= 1.0:
            self._tick_timer.stop()
            self._progress = 0.0
            self.setText(self._base_label)
            self.update()
            self.confirmed.emit()
        else:
            self.update()

    def _restore_label(self) -> None:
        self._progress = 0.0
        self.setText(self._base_label)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._progress > 0.01:
            t = get_tokens(self._theme_mode)
            painter = QPainter(self)
            fill = QColor(t["nominal_fg"])
            fill.setAlpha(95)
            w = int(self.width() * min(1.0, self._progress))
            painter.fillRect(1, 1, w, self.height() - 2, fill)
            painter.end()


class VitalKpiCard(QFrame):
    """High-visibility 22 pt tabular monospace KPI card with STALE visual dimming."""

    def __init__(self, title: str, unit: str, initial: str = "0.00", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setProperty("role", "well")
        self._is_stale = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(2)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        self.lbl_title = QLabel(title.upper())
        self.lbl_title.setProperty("role", "card_title")
        self.lbl_stale_tag = QLabel("STALE")
        self.lbl_stale_tag.setProperty("role", "badge")
        self.lbl_stale_tag.setProperty("severity", "warning")
        self.lbl_stale_tag.setVisible(False)
        top.addWidget(self.lbl_title)
        top.addStretch(1)
        top.addWidget(self.lbl_stale_tag)
        lay.addLayout(top)

        val_row = QHBoxLayout()
        val_row.setContentsMargins(0, 0, 0, 0)
        val_row.setSpacing(5)
        self.lbl_value = QLabel(initial)
        self.lbl_value.setProperty("role", "kpi_value")
        self.lbl_value.setProperty("stale", "false")
        self.lbl_unit = QLabel(unit)
        self.lbl_unit.setProperty("role", "unit_label")
        self.lbl_unit.setAlignment(Qt.AlignBottom | Qt.AlignLeft)
        val_row.addWidget(self.lbl_value)
        val_row.addWidget(self.lbl_unit)
        val_row.addStretch(1)
        lay.addLayout(val_row)

    def set_value_text(self, text: str) -> None:
        if self.lbl_value.text() != text:
            self.lbl_value.setText(text)

    def set_stale(self, stale: bool, lost: bool = False) -> None:
        stale_bool = bool(stale)
        sev = "critical" if lost else "warning"
        tag_txt = "LOST" if lost else "STALE"
        changed = (stale_bool != self._is_stale) or (self.lbl_stale_tag.text() != tag_txt)
        self._is_stale = stale_bool
        self.lbl_stale_tag.setVisible(stale_bool)
        if stale_bool:
            set_badge(self.lbl_stale_tag, tag_txt, sev)
        if changed:
            self.lbl_value.setProperty("stale", "true" if stale_bool else "false")
            repolish(self.lbl_value)
