"""
ISA-101 / OpenBridge Color Discipline & Dual-Theme Stylesheet Engine.
Eliminates inline neon hex colors and provides a single source of truth for:
1. Dark Bridge Mode (Default): Matte charcoal #11151B, slate panels #1A2029, soft text #E5E7EB.
2. High-Contrast Sunlight Mode: Bright deck-readable #F8FAFC / #FFFFFF, crisp ink #0F172A.
Semantic colors strictly reserved for Color-by-Exception:
- Nominal / Armed / Dry : Soft Emerald (#10B981 / #059669)
- Caution / Stale / >85%: Industrial Amber (#F59E0B / #D97706)
- Critical / Leak / ESTOP: Offshore Crimson (#DC2626 / #B91C1C)
"""

import glob
import math
import os
import struct
import subprocess
import threading
import wave
from typing import Dict, Tuple

from PyQt5.QtCore import QPoint
from PyQt5.QtGui import QColor, QFontDatabase, QPainter, QPixmap, QPolygon
from PyQt5.QtWidgets import QApplication

UI_FONT_STACK = "'Inter', 'IBM Plex Sans', 'DejaVu Sans', sans-serif"
MONO_FONT_STACK = "'JetBrains Mono', 'IBM Plex Mono', 'DejaVu Sans Mono', monospace"

DARK_TOKENS: Dict[str, str] = {
    "mode": "dark",
    "bg_window": "#11151B",
    "bg_panel": "#1A2029",
    "bg_header": "#151A22",
    "bg_well": "#12171F",
    "bg_btn": "#222A36",
    "bg_btn_hover": "#2B3544",
    "bg_btn_active": "#2C3A4E",
    "border": "#2D3748",
    "border_strong": "#475569",
    "border_active": "#64748B",
    "text_primary": "#E5E7EB",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "text_stale": "#526075",
    "nominal_fg": "#10B981",
    "nominal_bg": "#0D2B22",
    "nominal_border": "#059669",
    "warning_fg": "#F59E0B",
    "warning_bg": "#33240C",
    "warning_border": "#D97706",
    "critical_fg": "#FCA5A5",
    "critical_solid": "#DC2626",
    "critical_bg": "#3B1216",
    "critical_border": "#DC2626",
    "neutral_badge_bg": "#1E2633",
    "neutral_badge_fg": "#CBD5E1",
    "sim_badge_bg": "#1E293B",
    "sim_badge_fg": "#94A3B8",
    "plot_fig": "#141921",
    "plot_ax": "#11151B",
    "plot_grid": "#242E3D",
    "plot_meas": "#38BDF8",
    "plot_target": "#F59E0B",
    "plot_aux": "#10B981",
    "hull_fill": "#222B38",
    "hull_stroke": "#64748B",
    "bar_track": "#11151B",
    "bar_normal": "#3B82F6",
}

LIGHT_TOKENS: Dict[str, str] = {
    "mode": "light",
    "bg_window": "#F8FAFC",
    "bg_panel": "#FFFFFF",
    "bg_header": "#F1F5F9",
    "bg_well": "#F1F5F9",
    "bg_btn": "#E2E8F0",
    "bg_btn_hover": "#CBD5E1",
    "bg_btn_active": "#1E293B",
    "border": "#CBD5E1",
    "border_strong": "#94A3B8",
    "border_active": "#0F172A",
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "text_stale": "#94A3B8",
    "nominal_fg": "#047857",
    "nominal_bg": "#DCFCE7",
    "nominal_border": "#10B981",
    "warning_fg": "#B45309",
    "warning_bg": "#FEF3C7",
    "warning_border": "#D97706",
    "critical_fg": "#991B1B",
    "critical_solid": "#DC2626",
    "critical_bg": "#FEE2E2",
    "critical_border": "#DC2626",
    "neutral_badge_bg": "#E2E8F0",
    "neutral_badge_fg": "#1E293B",
    "sim_badge_bg": "#E2E8F0",
    "sim_badge_fg": "#475569",
    "plot_fig": "#FFFFFF",
    "plot_ax": "#F8FAFC",
    "plot_grid": "#CBD5E1",
    "plot_meas": "#0369A1",
    "plot_target": "#D97706",
    "plot_aux": "#047857",
    "hull_fill": "#E2E8F0",
    "hull_stroke": "#334155",
    "bar_track": "#E2E8F0",
    "bar_normal": "#0284C7",
}


def get_tokens(mode: str) -> Dict[str, str]:
    return LIGHT_TOKENS if str(mode).lower().strip() == "light" else DARK_TOKENS


def spawn_reaped(cmd):
    """Spawn a child process with shell=False and reap asynchronously to avoid zombie PIDs."""
    proc = subprocess.Popen(cmd, shell=False)
    threading.Thread(target=proc.wait, daemon=True).start()
    return proc


def register_application_fonts() -> None:
    """Register optional user TTF fonts once QApplication exists (zero crash in headless mode)."""
    user_fonts_dir = os.path.expanduser("~/.local/share/fonts")
    if os.path.isdir(user_fonts_dir):
        for font_file in glob.glob(os.path.join(user_fonts_dir, "*.ttf")):
            try:
                QFontDatabase.addApplicationFont(font_file)
            except Exception:
                pass


def resolve_spinbox_icons(ws_dir: str) -> Tuple[str, str, str, str]:
    """Return existing spinbox arrow icons in config/icons (creates in temp cache only if absent)."""
    icon_dir = os.path.join(ws_dir, "config", "icons")
    up_dark = os.path.join(icon_dir, "spin_up_dark.png")
    down_dark = os.path.join(icon_dir, "spin_down_dark.png")
    up_light = os.path.join(icon_dir, "spin_up_light.png")
    down_light = os.path.join(icon_dir, "spin_down_light.png")
    if all(os.path.isfile(p) for p in (up_dark, down_dark, up_light, down_light)):
        return up_dark, down_dark, up_light, down_light

    cache_dir = os.path.join(os.path.expanduser("~/.cache"), "mantrarov", "icons")
    os.makedirs(cache_dir, exist_ok=True)
    up_dark = os.path.join(cache_dir, "spin_up_dark.png")
    down_dark = os.path.join(cache_dir, "spin_down_dark.png")
    up_light = os.path.join(cache_dir, "spin_up_light.png")
    down_light = os.path.join(cache_dir, "spin_down_light.png")

    if QApplication.instance() is not None and not all(
        os.path.isfile(p) for p in (up_dark, down_dark, up_light, down_light)
    ):
        for path, color_hex, is_up in (
            (up_dark, "#94A3B8", True),
            (down_dark, "#94A3B8", False),
            (up_light, "#334155", True),
            (down_light, "#334155", False),
        ):
            try:
                pm = QPixmap(14, 14)
                pm.fill(QColor(0, 0, 0, 0))
                painter = QPainter(pm)
                painter.setRenderHint(QPainter.Antialiasing)
                painter.setBrush(QColor(color_hex))
                painter.setPen(QColor(color_hex))
                pts = [QPoint(7, 3), QPoint(2, 10), QPoint(12, 10)] if is_up else [QPoint(7, 11), QPoint(2, 4), QPoint(12, 4)]
                painter.drawPolygon(QPolygon(pts))
                painter.end()
                pm.save(path)
            except Exception:
                pass
    return up_dark, down_dark, up_light, down_light


def resolve_alert_sound(ws_dir: str) -> str:
    """Locate existing workspace alarm WAV without writing into tracked config/ on import."""
    custom_wav = os.path.join(ws_dir, "config", "bluerov_alarm.wav")
    if os.path.isfile(custom_wav) and os.path.getsize(custom_wav) > 1000:
        return custom_wav
    cache_dir = os.path.join(os.path.expanduser("~/.cache"), "mantrarov")
    os.makedirs(cache_dir, exist_ok=True)
    fallback_wav = os.path.join(cache_dir, "bluerov_alarm.wav")
    if os.path.isfile(fallback_wav) and os.path.getsize(fallback_wav) > 1000:
        return fallback_wav
    try:
        sample_rate = 22050
        num_samples = int(sample_rate * 0.18)
        with wave.open(fallback_wav, "w") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            for idx in range(num_samples):
                t = float(idx) / sample_rate
                env = math.sin(math.pi * min(1.0, t / 0.18))
                val = env * math.sin(2.0 * math.pi * 920.0 * t)
                wav_file.writeframesraw(struct.pack("<h", int(val * 14000.0)))
    except Exception:
        pass
    return fallback_wav


def build_console_qss(mode: str, spin_up_icon: str = "", spin_down_icon: str = "") -> str:
    """Build complete ISA-101 QSS stylesheet for either 'dark' (Dark Bridge) or 'light' (Sunlight)."""
    t = get_tokens(mode)
    is_light = t["mode"] == "light"
    active_btn_fg = "#FFFFFF" if is_light else "#F8FAFC"
    up_url = spin_up_icon.replace("\\", "/")
    down_url = spin_down_icon.replace("\\", "/")

    spin_arrows_qss = ""
    if up_url and os.path.isfile(spin_up_icon):
        spin_arrows_qss = f"""
        QDoubleSpinBox::up-arrow {{ image: url("{up_url}"); width: 9px; height: 9px; }}
        QDoubleSpinBox::down-arrow {{ image: url("{down_url}"); width: 9px; height: 9px; }}
        """

    return f"""
    QMainWindow, QWidget#centralWidget {{
        background-color: {t['bg_window']};
        color: {t['text_primary']};
        font-family: {UI_FONT_STACK};
        font-size: 11px;
    }}
    QWidget {{
        color: {t['text_primary']};
        font-family: {UI_FONT_STACK};
    }}
    QFrame[role="header"] {{
        background-color: {t['bg_header']};
        border: 1px solid {t['border']};
        border-radius: 3px;
    }}
    QFrame[role="health_strip"] {{
        background-color: {t['bg_panel']};
        border: 1px solid {t['border']};
        border-radius: 3px;
    }}
    QFrame[role="card"] {{
        background-color: {t['bg_panel']};
        border: 1px solid {t['border']};
        border-radius: 3px;
    }}
    QFrame[role="well"] {{
        background-color: {t['bg_well']};
        border: 1px solid {t['border']};
        border-radius: 3px;
    }}
    QLabel {{
        background: transparent;
        border: none;
    }}
    QLabel[role="brand_title"] {{
        color: {t['text_primary']};
        font-size: 12.5px;
        font-weight: 700;
        letter-spacing: 0.3px;
    }}
    QLabel[role="brand_sub"] {{
        color: {t['text_secondary']};
        font-size: 9.5px;
        font-weight: 500;
    }}
    QLabel[role="card_title"] {{
        color: {t['text_secondary']};
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 0.5px;
    }}
    QLabel[role="field_label"] {{
        color: {t['text_secondary']};
        font-size: 10.5px;
        font-weight: 600;
    }}
    QLabel[role="unit_label"] {{
        color: {t['text_muted']};
        font-size: 10px;
        font-weight: 600;
    }}
    QLabel[role="mono_readout"] {{
        color: {t['text_primary']};
        font-family: {MONO_FONT_STACK};
        font-size: 10.5px;
        font-weight: 600;
    }}
    QLabel[role="mono_readout"][stale="true"] {{
        color: {t['text_stale']};
    }}
    QLabel[role="kpi_value"] {{
        color: {t['text_primary']};
        font-family: {MONO_FONT_STACK};
        font-size: 22pt;
        font-weight: 700;
    }}
    QLabel[role="kpi_value"][stale="true"] {{
        color: {t['text_stale']};
    }}
    QLabel[role="badge"] {{
        font-family: {MONO_FONT_STACK};
        font-size: 10px;
        font-weight: 700;
        padding: 3px 7px;
        border-radius: 2px;
        background-color: {t['neutral_badge_bg']};
        color: {t['neutral_badge_fg']};
        border: 1px solid {t['border']};
    }}
    QLabel[role="badge"][severity="nominal"] {{
        background-color: {t['nominal_bg']};
        color: {t['nominal_fg']};
        border: 1px solid {t['nominal_border']};
    }}
    QLabel[role="badge"][severity="warning"] {{
        background-color: {t['warning_bg']};
        color: {t['warning_fg']};
        border: 1px solid {t['warning_border']};
    }}
    QLabel[role="badge"][severity="critical"] {{
        background-color: {t['critical_bg']};
        color: {t['critical_fg']};
        border: 1px solid {t['critical_border']};
    }}
    QLabel[role="badge"][severity="sim"] {{
        background-color: {t['sim_badge_bg']};
        color: {t['sim_badge_fg']};
        border: 1px solid {t['border']};
    }}
    QPushButton {{
        background-color: {t['bg_btn']};
        color: {t['text_primary']};
        border: 1px solid {t['border']};
        border-radius: 3px;
        padding: 4px 8px;
        font-size: 10.5px;
        font-weight: 600;
        min-height: 22px;
    }}
    QPushButton:hover {{
        background-color: {t['bg_btn_hover']};
        border-color: {t['border_strong']};
    }}
    QPushButton:disabled {{
        background-color: {t['bg_well']};
        color: {t['text_muted']};
        border-color: {t['border']};
    }}
    QPushButton[variant="active"] {{
        background-color: {t['bg_btn_active']};
        color: {active_btn_fg};
        border: 1px solid {t['border_active']};
        font-weight: 700;
    }}
    QPushButton[variant="emerald"] {{
        background-color: {t['nominal_bg']};
        color: {t['nominal_fg']};
        border: 1px solid {t['nominal_border']};
        font-weight: 700;
    }}
    QPushButton[variant="amber"] {{
        background-color: {t['warning_bg']};
        color: {t['warning_fg']};
        border: 1px solid {t['warning_border']};
        font-weight: 700;
    }}
    QPushButton[variant="crimson"] {{
        background-color: {t['critical_bg']};
        color: {t['critical_fg']};
        border: 1px solid {t['critical_border']};
        font-weight: 700;
    }}
    QPushButton[variant="estop"] {{
        background-color: #DC2626;
        color: #FFFFFF;
        border: 2px solid #FCA5A5;
        border-radius: 3px;
        padding: 5px 12px;
        font-family: {MONO_FONT_STACK};
        font-size: 11.5px;
        font-weight: 800;
        letter-spacing: 0.5px;
    }}
    QPushButton[variant="estop"]:hover {{
        background-color: #B91C1C;
    }}
    QPushButton[variant="estop_reset"] {{
        background-color: {t['warning_bg']};
        color: {t['warning_fg']};
        border: 2px solid {t['warning_border']};
        border-radius: 3px;
        padding: 5px 10px;
        font-family: {MONO_FONT_STACK};
        font-size: 10.5px;
        font-weight: 800;
    }}
    QDoubleSpinBox, QComboBox {{
        background-color: {t['bg_well']};
        color: {t['text_primary']};
        border: 1px solid {t['border']};
        border-radius: 2px;
        padding: 2px 6px;
        font-family: {MONO_FONT_STACK};
        font-size: 10.5px;
        font-weight: 600;
        min-height: 21px;
    }}
    QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
        background-color: {t['bg_btn']};
        border-left: 1px solid {t['border']};
        width: 16px;
    }}
    {spin_arrows_qss}
    QTabWidget::pane {{
        background-color: {t['bg_panel']};
        border: 1px solid {t['border']};
        border-radius: 3px;
        top: -1px;
    }}
    QTabBar::tab {{
        background-color: {t['bg_well']};
        color: {t['text_secondary']};
        border: 1px solid {t['border']};
        padding: 5px 14px;
        margin-right: 3px;
        border-top-left-radius: 3px;
        border-top-right-radius: 3px;
        font-size: 10.5px;
        font-weight: 700;
    }}
    QTabBar::tab:selected {{
        background-color: {t['bg_panel']};
        color: {t['text_primary']};
        border-bottom-color: {t['bg_panel']};
    }}
    QSplitter::handle {{
        background-color: {t['border']};
        width: 3px;
    }}
    QPlainTextEdit {{
        background-color: {t['bg_well']};
        color: {t['text_primary']};
        border: 1px solid {t['border']};
        border-radius: 2px;
        font-family: {MONO_FONT_STACK};
        font-size: 10px;
    }}
    """
