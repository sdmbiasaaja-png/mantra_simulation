#!/usr/bin/env python3
"""
================================================================================
ROV PID Tuner, Arm Control & 3D Ocean Current Monitor
Classic Proven Native UI with Proportional Fonts & Layout
================================================================================
"""

import sys
import json
import shlex
import subprocess
import collections
import math
import threading
import os
import csv
import wave
import struct
from datetime import datetime
import time
import numpy as np
try:
    import scipy.io
except Exception:
    scipy = None

def _spawn_reaped(cmd):
    """Spawn a child process directly (no shell invocation) and reap it asynchronously to prevent zombie PIDs."""
    proc = subprocess.Popen(cmd, shell=False)
    threading.Thread(target=proc.wait, daemon=True).start()
    return proc


def safe_float(v):
    try:
        f = float(v)
        return 0.0 if math.isnan(f) or math.isinf(f) else f
    except:
        return 0.0


def ensure_alert_sound(filepath=None):
    """Generate subtle acoustic cyber alert sound or load custom metallic warning ding"""
    ws_dir = os.path.dirname(os.path.abspath(__file__))
    custom_wav = os.path.join(ws_dir, 'config', 'bluerov_alarm.wav')
    if filepath is None:
        filepath = custom_wav
    try:
        custom_mp3 = os.path.join(ws_dir, 'config', 'alarm_warning.mp3')
        os.makedirs(os.path.dirname(custom_wav), exist_ok=True)
        
        # 1. Check if persistent config wav exists
        if os.path.exists(custom_wav) and os.path.getsize(custom_wav) > 1000:
            return custom_wav
            
        # 2. Convert custom MP3 if present
        if os.path.exists(custom_mp3) and os.path.getsize(custom_mp3) > 1000:
            res = subprocess.run([
                'gst-launch-1.0', 'filesrc', f'location={custom_mp3}',
                '!', 'decodebin', '!', 'audioconvert', '!', 'audioresample',
                '!', 'wavenc', '!', 'filesink', f'location={custom_wav}'
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2.0)
            if res.returncode == 0 and os.path.exists(custom_wav):
                return custom_wav

        # 3. Check existing workspace wav
        if os.path.exists(filepath) and os.path.getsize(filepath) > 1000:
            return filepath

        # 4. Fallback: synthesize double chirp tone
        sample_rate = 22050
        duration = 0.20
        freq1, freq2 = 880.0, 1320.0
        num_samples = int(sample_rate * duration)
        with wave.open(filepath, 'w') as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            for i in range(num_samples):
                t = float(i) / sample_rate
                if t < 0.08:
                    env = math.sin(math.pi * t / 0.08)
                    val = env * math.sin(2.0 * math.pi * freq1 * t)
                elif t < 0.11:
                    val = 0.0
                else:
                    t2 = t - 0.11
                    env = math.sin(math.pi * t2 / 0.09)
                    val = env * math.sin(2.0 * math.pi * freq2 * t2)
                sample = int(val * 16384.0)
                wav_file.writeframesraw(struct.pack('<h', sample))
    except Exception:
        pass
    return filepath


# GUI imports
import re
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QDoubleSpinBox, QPushButton, 
                             QGroupBox, QGridLayout, QStyleFactory, QCheckBox,
                             QTabWidget, QScrollArea, QFrame, QFileDialog, QMessageBox,
                             QShortcut, QSizePolicy, QSplitter)
from PyQt5.QtGui import (QKeySequence, QIcon, QPixmap, QImage, QColor, QPainter, QPolygon,
                         QPainterPath, QPen, QBrush, QFont, QLinearGradient, QFontMetrics,
                         QFontDatabase)
from PyQt5.QtCore import QThread, pyqtSignal, QTimer, Qt, QPoint, QPointF, QRectF, QSize
import matplotlib.font_manager as _fm
import glob

# Ensure system & user sci-fi HUD fonts (Orbitron, Rajdhani, Share Tech Mono) are registered for Matplotlib
_user_fonts_dir = os.path.expanduser('~/.local/share/fonts')
if os.path.exists(_user_fonts_dir):
    for _font_file in glob.glob(os.path.join(_user_fonts_dir, '*.ttf')):
        try:
            _fm.fontManager.addfont(_font_file)
        except Exception:
            pass


def register_application_fonts():
    """Register custom sci-fi HUD fonts for PyQt (safe to call once QApplication exists)."""
    if os.path.exists(_user_fonts_dir):
        for _font_file in glob.glob(os.path.join(_user_fonts_dir, '*.ttf')):
            try:
                QFontDatabase.addApplicationFont(_font_file)
            except Exception:
                pass



def ensure_spinbox_icons():
    """Generates clean high-contrast arrow icons for QDoubleSpinBox controls in Dark & Light modes."""
    icon_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config', 'icons')
    os.makedirs(icon_dir, exist_ok=True)
    up_dark = os.path.join(icon_dir, 'spin_up_dark.png')
    down_dark = os.path.join(icon_dir, 'spin_down_dark.png')
    up_light = os.path.join(icon_dir, 'spin_up_light.png')
    down_light = os.path.join(icon_dir, 'spin_down_light.png')
    
    if (os.path.exists(up_dark) and os.path.exists(down_dark) and 
        os.path.exists(up_light) and os.path.exists(down_light)):
        return up_dark, down_dark, up_light, down_light

    _app = QApplication.instance()
    need_temp_app = False
    if _app is None:
        try:
            from PyQt5.QtGui import QGuiApplication
            _app = QGuiApplication(sys.argv)
            need_temp_app = True
        except Exception:
            pass

    def _draw_icon(path, color_hex, is_up):
        try:
            pm = QPixmap(16, 16)
            pm.fill(QColor(0, 0, 0, 0))
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor(color_hex))
            p.setPen(QColor(color_hex))
            if is_up:
                p.drawPolygon(QPolygon([QPoint(8, 4), QPoint(3, 11), QPoint(13, 11)]))
            else:
                p.drawPolygon(QPolygon([QPoint(8, 12), QPoint(3, 5), QPoint(13, 5)]))
            p.end()
            pm.save(path)
        except Exception:
            pass

    _draw_icon(up_dark, '#9CA3AF', True)
    _draw_icon(down_dark, '#9CA3AF', False)
    _draw_icon(up_light, '#4B5563', True)
    _draw_icon(down_light, '#4B5563', False)

    return up_dark, down_dark, up_light, down_light


SPIN_UP_DARK, SPIN_DOWN_DARK, SPIN_UP_LIGHT, SPIN_DOWN_LIGHT = ensure_spinbox_icons()
SPIN_UP_ICON = SPIN_UP_DARK
SPIN_DOWN_ICON = SPIN_DOWN_DARK


# =============================================================================
# INDUSTRIAL SUBSEA ROBOT CONTROL HMI WIDGETS (ISA-101 / IEC 62288 / OPENBRIDGE)
# =============================================================================
UI_FONT_FAMILY = "Inter"
MONO_FONT_FAMILY = "JetBrains Mono"


class IndustrialCard(QFrame):
    """
    ISA-101 / OpenBridge Industrial Subsea Control Panel Card.
    Clean 3px precision corners, matte gunmetal surfaces (#111827 / #182232),
    1px structural border (#283548), and left semantic accent bar.
    """
    def __init__(self, title_code="", title_text="", parent=None, chamfer=3.0, led_color=""):
        super().__init__(parent)
        self.raw_title_code = title_code
        self.raw_title_text = title_text
        self.title_text, self.code_badge = self._clean_title(title_code, title_text)
        self.theme = "dark"
        self.chamfer = 3.0
        self.led_color = led_color
        self.setContentsMargins(8, 30 if self.title_text else 8, 8, 8)

    def _clean_title(self, code, text):
        raw = (text if text else code) or ""
        raw = raw.replace("///", "").replace("&&", "&").strip()
        badge = code.strip("[] ") if (code and text) else ""
        return raw.upper(), badge.upper()

    def set_theme(self, mode: str):
        self.theme = mode.lower()
        self.update()

    def set_status(self, mode: str):
        self.status_mode = mode
        self.update()

    def set_status_mode(self, mode: str):
        self.status_mode = mode
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        rect = QRectF(0.5, 0.5, max(1.0, w - 1.0), max(1.0, h - 1.0))

        is_light = getattr(self, 'theme', 'dark') == 'light'
        bg_col = QColor("#FFFFFF") if is_light else QColor("#111827")
        border_col = QColor("#CBD5E1") if is_light else QColor("#283548")
        header_bg = QColor("#F1F5F9") if is_light else QColor("#182232")
        text_col = QColor("#0F172A") if is_light else QColor("#E2E8F0")
        accent_col = QColor(self.led_color) if self.led_color else QColor("#0EA5E9")

        p.setBrush(QBrush(bg_col))
        p.setPen(QPen(border_col, 1.0))
        p.drawRoundedRect(rect, 3.0, 3.0)

        if self.title_text:
            header_h = 24.0
            hdr_rect = QRectF(1.0, 1.0, max(1.0, w - 2.0), header_h)
            p.fillRect(hdr_rect, header_bg)
            p.fillRect(QRectF(1.0, 1.0, 3.0, header_h), accent_col)
            p.setPen(QPen(border_col, 1.0))
            p.drawLine(QPointF(1.0, header_h + 1.0), QPointF(w - 1.0, header_h + 1.0))

            font = QFont(UI_FONT_FAMILY, 8, QFont.Bold)
            p.setFont(font)
            p.setPen(text_col)
            p.drawText(10, 17, self.title_text)

            if self.code_badge:
                b_font = QFont(MONO_FONT_FAMILY, 7, QFont.Bold)
                b_font.setStyleHint(QFont.Monospace)
                p.setFont(b_font)
                p.setPen(QColor("#64748B") if is_light else QColor("#94A3B8"))
                fm = QFontMetrics(b_font)
                bw = fm.horizontalAdvance(self.code_badge)
                p.drawText(int(w - bw - 10), 17, self.code_badge)
        p.end()


class ChamferedHeaderFrame(QFrame):
    """Industrial Top Safety & Interlock Command Bar Frame."""
    def __init__(self, parent=None, chamfer=3.0):
        super().__init__(parent)
        self.chamfer = 3.0
        self.theme = "dark"
        self.setObjectName("hud_header")

    def set_theme(self, mode: str):
        self.theme = mode.lower()
        self.update()

    def set_status(self, mode: str):
        self.status_mode = mode
        self.update()

    def set_status_mode(self, mode: str):
        self.status_mode = mode
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        is_light = getattr(self, 'theme', 'dark') == 'light'
        bg_col = QColor("#FFFFFF") if is_light else QColor("#111827")
        border_col = QColor("#CBD5E1") if is_light else QColor("#283548")
        rect = QRectF(0.5, 0.5, max(1.0, w - 1.0), max(1.0, h - 1.0))
        p.setBrush(QBrush(bg_col))
        p.setPen(QPen(border_col, 1.0))
        p.drawRoundedRect(rect, 3.0, 3.0)
        p.fillRect(QRectF(1.0, 1.0, 3.5, max(1.0, h - 2.0)), QColor("#0EA5E9"))
        p.end()


class ChamferedMetricCard(QFrame):
    """Industrial KPI Readout Card with left semantic indicator bar."""
    def __init__(self, parent=None, chamfer=3.0):
        super().__init__(parent)
        self.chamfer = 3.0
        self.theme = "dark"

    def set_theme(self, mode: str):
        self.theme = mode.lower()
        self.update()

    def set_status(self, mode: str):
        self.status_mode = mode
        self.update()

    def set_status_mode(self, mode: str):
        self.status_mode = mode
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        is_light = getattr(self, 'theme', 'dark') == 'light'
        bg_col = QColor("#FFFFFF") if is_light else QColor("#111827")
        border_col = QColor("#CBD5E1") if is_light else QColor("#283548")
        rect = QRectF(0.5, 0.5, max(1.0, w - 1.0), max(1.0, h - 1.0))
        p.setBrush(QBrush(bg_col))
        p.setPen(QPen(border_col, 1.0))
        p.drawRoundedRect(rect, 3.0, 3.0)
        p.fillRect(QRectF(1.0, 1.0, max(1.0, w - 2.0), 2.0), QColor("#0EA5E9"))
        p.end()


MechaHudPanel = IndustrialCard


class IndustrialButton(QPushButton):
    """
    ISA-101 / OpenBridge Industrial Console PushButton.
    Semantic states:
    - 'emerald': Safety Arm / Nominal Lock (#059669 / #10B981)
    - 'crimson': Emergency Disarm / Abort (#DC2626 / #EF4444)
    - 'active' / 'selected': Active Mode / Active Control Law (#0369A1 / #38BDF8)
    - 'default': Matte Gunmetal Control Tile (#1E293B / #334155)
    """
    def __init__(self, text="", parent=None, status_mode="default", chamfer=3.0):
        super().__init__(text, parent)
        self.status_mode = status_mode
        self.theme = "dark"
        self.chamfer = 3.0
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(28)
        self.setMaximumHeight(32)
        clean_text = self._clean_label(text)
        if clean_text != text:
            self.setText(clean_text)

    def _clean_label(self, raw):
        if not raw:
            return raw
        return raw.replace("///", "").strip().upper()

    def set_theme(self, mode: str):
        self.theme = mode.lower()
        self.update()

    def set_status(self, mode: str):
        self.status_mode = mode
        self.update()

    def set_status_mode(self, mode: str):
        self.status_mode = mode
        self.update()

    def minimumSizeHint(self):
        font = QFont(UI_FONT_FAMILY, 8, QFont.DemiBold)
        fm = QFontMetrics(font)
        w = fm.horizontalAdvance(self.text().replace("&&", "&")) + 14
        return QSize(max(44, min(168, w)), 28)

    def sizeHint(self):
        font = QFont(UI_FONT_FAMILY, 8, QFont.DemiBold)
        fm = QFontMetrics(font)
        w = fm.horizontalAdvance(self.text().replace("&&", "&")) + 18
        return QSize(max(60, min(180, w)), 28)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        rect = QRectF(0.5, 0.5, max(1.0, w - 1.0), max(1.0, h - 1.0))

        is_light = getattr(self, 'theme', 'dark') == 'light'
        is_hover = self.underMouse()
        is_down = self.isDown()
        is_enabled = self.isEnabled()
        mode = self.status_mode

        if not is_enabled:
            bg_col = QColor("#F1F5F9") if is_light else QColor("#0F172A")
            border_col = QColor("#E2E8F0") if is_light else QColor("#1E293B")
            text_col = QColor("#94A3B8") if is_light else QColor("#475569")
        elif mode == 'emerald':
            bg_col = QColor("#047857") if is_down else (QColor("#10B981") if is_hover else QColor("#059669"))
            border_col = QColor("#34D399")
            text_col = QColor("#FFFFFF")
        elif mode == 'crimson':
            bg_col = QColor("#991B1B") if is_down else (QColor("#EF4444") if is_hover else QColor("#DC2626"))
            border_col = QColor("#F87171")
            text_col = QColor("#FFFFFF")
        elif mode in ('active', 'selected'):
            if is_light:
                bg_col = QColor("#0284C7") if not is_down else QColor("#0369A1")
                border_col = QColor("#0369A1")
                text_col = QColor("#FFFFFF")
            else:
                bg_col = QColor("#0284C7") if is_hover else QColor("#0369A1")
                border_col = QColor("#38BDF8")
                text_col = QColor("#F8FAFC")
        else:
            if is_light:
                bg_col = QColor("#E2E8F0") if is_down else (QColor("#F1F5F9") if is_hover else QColor("#FFFFFF"))
                border_col = QColor("#94A3B8") if is_hover else QColor("#CBD5E1")
                text_col = QColor("#0F172A")
            else:
                bg_col = QColor("#0F172A") if is_down else (QColor("#263449") if is_hover else QColor("#1E293B"))
                border_col = QColor("#0EA5E9") if is_hover else QColor("#334155")
                text_col = QColor("#F8FAFC") if is_hover else QColor("#CBD5E1")

        p.setBrush(QBrush(bg_col))
        p.setPen(QPen(border_col, 1.0))
        p.drawRoundedRect(rect, 3.0, 3.0)

        btn_text = self.text().replace("&&", "&")
        font = QFont(UI_FONT_FAMILY, 8, QFont.DemiBold)
        fm = QFontMetrics(font)
        available_w = int(w - 10)
        if fm.horizontalAdvance(btn_text) > available_w:
            font = QFont(UI_FONT_FAMILY, 7, QFont.DemiBold)

        p.setFont(font)
        p.setPen(text_col)
        p.drawText(self.rect().adjusted(3, 0, -3, 0), Qt.AlignCenter, btn_text)
        p.end()


MechaHudButton = IndustrialButton


# Matplotlib imports
import matplotlib
matplotlib.use('Qt5Agg')
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
import matplotlib.pyplot as plt

# MANTRA ROV Multi-Mode Tactical Viewport System (pMarineViewer, RViz Sonar, Gazebo)
from mantra_3d_viewer import (
    Mantra3DPreviewCard, Mantra3DFullscreenDialog,
    TacticalViewportCard, TacticalViewportDialog, TacticalViewportWidget
)

# ROS2 imports
import rclpy
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from geometry_msgs.msg import Point, PoseStamped
from sensor_msgs.msg import LaserScan, Image
from std_msgs.msg import String, Bool, Float64
from std_srvs.srv import SetBool
from mavros_msgs.msg import State, OverrideRCIn, RCOut
from mavros_msgs.srv import CommandBool, SetMode
from rcl_interfaces.srv import SetParameters, GetParameters
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from PyQt5.QtGui import QImage


class Ros2Listener(QThread):
    """Background thread to read ROS 2 topics asynchronously without blocking the UI"""
    telemetry_signal = pyqtSignal(dict)
    state_signal = pyqtSignal(dict)
    mode_signal = pyqtSignal(str)
    rc_signal = pyqtSignal(dict)
    command_signal = pyqtSignal(str)
    pose_signal = pyqtSignal(dict)
    sonar_signal = pyqtSignal(dict)
    camera_signal = pyqtSignal(QImage)
    thrusters_signal = pyqtSignal(list)
    
    def __init__(self):
        super().__init__()
        rclpy.init()
        self.node = rclpy.create_node('pid_tuner_gui_node')
        self.sub = self.node.create_subscription(
            String, '/rov_control/telemetry', self.callback, 10)
        self.state_sub = self.node.create_subscription(
            State, '/mavros/state', self.state_callback, 10)
        self.control_mode_sub = self.node.create_subscription(
            String, '/control/mode', self.control_mode_cb, 10)
        self.rc_sub = self.node.create_subscription(
            OverrideRCIn, '/mavros/rc/override', self.rc_callback, 10)
        self.cmd_sub = self.node.create_subscription(
            String, '/pid_tuner/command', self.command_cb, 10)
        qos_best_effort = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=10
        )
        self.pose_sub = self.node.create_subscription(
            PoseStamped, '/mavros/local_position/pose', self.pose_callback, qos_best_effort)
        self.sonar_sub = self.node.create_subscription(
            LaserScan, '/sonar/scan', self.sonar_callback, qos_best_effort)
        self.camera_sub = self.node.create_subscription(
            Image, '/stereo_left', self.camera_callback, qos_best_effort)
        try:
            self.rc_out_sub = self.node.create_subscription(
                RCOut, '/mavros/rc/out', self.rc_out_cb, qos_best_effort)
        except Exception:
            pass
        self.arm_client = self.node.create_client(
            CommandBool, '/mavros/cmd/arming')
        self.set_auto_client = self.node.create_client(
            SetBool, '/control/set_autonomous')
        self.set_mode_client = self.node.create_client(
            SetMode, '/mavros/set_mode')
        self.mode_req_pub = self.node.create_publisher(String, '/control/mode_request', 10)
        self.hold_3d_pub = self.node.create_publisher(Bool, '/control/hold_3d', 10)
        self.hold_setpoint_pub = self.node.create_publisher(Point, '/control/hold_3d_setpoint', 10)
        self.target_heading_pub = self.node.create_publisher(Float64, '/control/target_heading', 10)
        self.target_depth_pub = self.node.create_publisher(Float64, '/control/cmd_target_depth', 10)
        self.target_speed_pub = self.node.create_publisher(Float64, '/control/target_speed', 10)
        self.controller_type_pub = self.node.create_publisher(String, '/control/controller_type', 10)
        self.enable_dive_under_pub = self.node.create_publisher(Bool, '/control/enable_dive_under', 10)
        self.bridge_param_client = self.node.create_client(SetParameters, '/ros2_moos_bridge/set_parameters')
        self.arbiter_param_client = self.node.create_client(SetParameters, '/control_arbiter/set_parameters')
        self.bridge_get_param_client = self.node.create_client(GetParameters, '/ros2_moos_bridge/get_parameters')
        self.arbiter_get_param_client = self.node.create_client(GetParameters, '/control_arbiter/get_parameters')
        self.camera_enabled = False

    def rc_callback(self, msg: OverrideRCIn):
        try:
            # Map raw PWM (1100..1900, center 1500) to normalized percentage -100%..+100%
            # ch2: heave (z), ch3: yaw, ch4: surge (x), ch5: sway (y)
            heave = (msg.channels[2] - 1500) / 4.0 if len(msg.channels) > 2 and msg.channels[2] > 0 else 0.0
            yaw = (1500 - msg.channels[3]) / 3.5 if len(msg.channels) > 3 and msg.channels[3] > 0 else 0.0
            surge = (msg.channels[4] - 1500) / 4.0 if len(msg.channels) > 4 and msg.channels[4] > 0 else 0.0
            sway = (1500 - msg.channels[5]) / 4.0 if len(msg.channels) > 5 and msg.channels[5] > 0 else 0.0
            self.rc_signal.emit({
                'heave': max(-100.0, min(100.0, heave)),
                'yaw': max(-100.0, min(100.0, yaw)),
                'surge': max(-100.0, min(100.0, surge)),
                'sway': max(-100.0, min(100.0, sway))
            })
            # Synthesize 8-thruster PWMs if raw output is not available
            s_val = surge * 3.5
            w_val = sway * 3.5
            y_val = yaw * 3.0
            h_val = heave * 3.5
            t1 = int(max(1100, min(1900, 1500 + s_val + w_val + y_val)))
            t2 = int(max(1100, min(1900, 1500 + s_val - w_val - y_val)))
            t3 = int(max(1100, min(1900, 1500 - s_val + w_val - y_val)))
            t4 = int(max(1100, min(1900, 1500 - s_val - w_val + y_val)))
            t5 = int(max(1100, min(1900, 1500 + h_val)))
            t6 = int(max(1100, min(1900, 1500 + h_val)))
            t7 = int(max(1100, min(1900, 1500 + h_val)))
            t8 = int(max(1100, min(1900, 1500 + h_val)))
            self.thrusters_signal.emit([t1, t2, t3, t4, t5, t6, t7, t8])
        except Exception:
            pass

    def rc_out_cb(self, msg: RCOut):
        try:
            if hasattr(msg, 'channels') and len(msg.channels) >= 8:
                self.thrusters_signal.emit(list(msg.channels[:8]))
        except Exception:
            pass

    def control_mode_cb(self, msg: String):
        try:
            self.mode_signal.emit(msg.data)
        except Exception:
            pass

    _ALLOWED_EXTERNAL_CMDS = frozenset({
        'EXPORT', 'TEST_YAW', 'TEST_DEPTH', 'TEST_DISTURBANCE', 'STOP_TEST',
        'TAB_0', 'TAB_NAV', 'TAB_1', 'TAB_POS', 'TAB_2', 'TAB_TEST',
        'MINIMIZE', 'HIDE', 'RESTORE', 'SHOW',
    })

    def command_cb(self, msg: String):
        try:
            if not isinstance(msg.data, str) or len(msg.data) > 64:
                return
            cmd = msg.data.strip().upper()
            if cmd in self._ALLOWED_EXTERNAL_CMDS:
                self.command_signal.emit(cmd)
        except Exception:
            pass

    def set_target_heading(self, heading_deg):
        val = float(heading_deg)
        if not math.isfinite(val):
            return
        msg = Float64()
        msg.data = val % 360.0
        self.target_heading_pub.publish(msg)

    def set_target_depth(self, depth_m):
        val = float(depth_m)
        if not math.isfinite(val):
            return
        msg = Float64()
        msg.data = max(0.50, min(8.50, val))
        self.target_depth_pub.publish(msg)

    def set_target_speed(self, speed_mps):
        val = float(speed_mps)
        if not math.isfinite(val):
            return
        msg = Float64()
        msg.data = max(0.15, min(1.50, val))
        self.target_speed_pub.publish(msg)

    def set_hold_setpoint(self, x, y, z):
        fx, fy, fz = float(x), float(y), float(z)
        if not all(math.isfinite(v) for v in (fx, fy, fz)):
            return
        pt = Point()
        pt.x = max(-500.0, min(500.0, fx))
        pt.y = max(-500.0, min(500.0, fy))
        pt.z = max(-8.50, min(-0.25, fz))
        self.hold_setpoint_pub.publish(pt)

    def set_mode(self, mode_name):
        mode_upper = mode_name.upper().strip()
        msg = String()
        msg.data = mode_upper
        self.mode_req_pub.publish(msg)
        
    def callback(self, msg):
        try:
            if not isinstance(msg.data, str) or len(msg.data) > 32768:
                return
            data = json.loads(msg.data)
            if not isinstance(data, dict):
                return
            data['rx_time'] = time.time()
            self.telemetry_signal.emit(data)
        except Exception:
            pass

    def state_callback(self, msg: State):
        try:
            self.state_signal.emit({
                'time': time.time(),
                'armed': msg.armed,
                'connected': msg.connected,
                'mode': msg.mode
            })
        except Exception:
            pass

    def pose_callback(self, msg: PoseStamped):
        try:
            self.pose_signal.emit({
                'time': time.time(),
                'x': msg.pose.position.x,
                'y': msg.pose.position.y,
                'z': msg.pose.position.z
            })
        except Exception:
            pass

    def sonar_callback(self, msg: LaserScan):
        try:
            self.sonar_signal.emit({
                'ranges': list(msg.ranges),
                'angle_min': float(msg.angle_min),
                'angle_max': float(msg.angle_max),
                'angle_increment': float(msg.angle_increment),
                'range_min': float(msg.range_min),
                'range_max': float(msg.range_max)
            })
        except Exception:
            pass

    def camera_callback(self, msg: Image):
        if not getattr(self, 'camera_enabled', False):
            return
        try:
            w, h = msg.width, msg.height
            if msg.encoding in ('rgb8', 'bgr8'):
                fmt = QImage.Format_RGB888 if msg.encoding == 'rgb8' else QImage.Format_BGR888
                qimg = QImage(msg.data, w, h, msg.step, fmt).copy()
                self.camera_signal.emit(qimg)
            elif msg.encoding == 'mono8':
                qimg = QImage(msg.data, w, h, msg.step, QImage.Format_Grayscale8).copy()
                self.camera_signal.emit(qimg)
        except Exception:
            pass

    def set_remote_params(self, target_node: str, param_dict: dict):
        """Native zero-subprocess async ROS 2 parameter update (< 2 ms)."""
        try:
            client = self.bridge_param_client if 'moos_bridge' in target_node else self.arbiter_param_client
            if not client.service_is_ready():
                return False
            req = SetParameters.Request()
            params = []
            for k, v in param_dict.items():
                p = Parameter()
                p.name = str(k)
                if isinstance(v, bool):
                    p.value = ParameterValue(type=ParameterType.PARAMETER_BOOL, bool_value=bool(v))
                elif isinstance(v, str):
                    p.value = ParameterValue(type=ParameterType.PARAMETER_STRING, string_value=str(v))
                else:
                    p.value = ParameterValue(type=ParameterType.PARAMETER_DOUBLE, double_value=float(v))
                params.append(p)
            req.parameters = params
            client.call_async(req)
            return True
        except Exception:
            return False

    def set_controller_type(self, ctrl_type: str):
        norm = str(ctrl_type).upper().strip()
        if norm not in ('PID', 'LQRI', 'FF_LQRI'):
            return
        msg = String()
        msg.data = norm
        self.controller_type_pub.publish(msg)
        self.set_remote_params('/ros2_moos_bridge', {'controller_type': norm})

    def _run_arm_cli_fallback(self, val_str: str):
        ws_dir = os.path.dirname(os.path.abspath(__file__))
        setup_path = os.path.join(ws_dir, 'install', 'setup.bash')
        cmd_parts = ['source /opt/ros/humble/setup.bash']
        if os.path.exists(setup_path):
            cmd_parts.append(f'source {shlex.quote(setup_path)}')
        cmd_parts.append(
            f'timeout 5s ros2 service call /mavros/cmd/arming mavros_msgs/srv/CommandBool {shlex.quote(f"{{value: {val_str}}}")}'
        )
        _spawn_reaped(['bash', '-c', ' && '.join(cmd_parts)])

    def set_arm(self, arm_state: bool):
        val_str = "true" if arm_state else "false"
        try:
            if self.arm_client.service_is_ready():
                req = CommandBool.Request()
                req.value = bool(arm_state)
                self.arm_client.call_async(req)
                print(f"[RosThread] Dispatched async arm command (value: {val_str})")
            else:
                print(f"[RosThread] arm_client service not ready yet, calling via safe CLI fallback...")
                self._run_arm_cli_fallback(val_str)
        except Exception as e:
            print(f"[RosThread] set_arm exception: {e}, attempting safe CLI fallback...")
            self._run_arm_cli_fallback(val_str)

    # [NEW FEATURE: 3D DIVE-UNDER] Toggle publisher method
    def set_dive_under(self, enabled: bool):
        try:
            msg = Bool()
            msg.data = bool(enabled)
            self.enable_dive_under_pub.publish(msg)
            self.set_remote_params('/ros2_moos_bridge', {'enable_dive_under': bool(enabled)})
        except Exception:
            pass
            
    def run(self):
        try:
            msg = Bool()
            msg.data = False
            self.enable_dive_under_pub.publish(msg)
            self.set_remote_params('/ros2_moos_bridge', {'enable_dive_under': False})
            rclpy.spin(self.node)
        except Exception:
            pass
        
    def stop(self):
        try:
            self.node.destroy_node()
        except Exception:
            pass
        try:
            if rclpy.ok():
                rclpy.shutdown()
        except Exception:
            pass


DARK_THEME_QSS = f"""
/* ISA-101 / OPENBRIDGE SUBSEA INDUSTRIAL CONTROL DARK THEME */
QMainWindow, QWidget#centralWidget {{
    background-color: #0B0F17;
}}
QWidget {{
    background-color: #0B0F17;
    color: #E2E8F0;
    font-family: 'Inter', 'IBM Plex Sans', 'Ubuntu', sans-serif;
    font-size: 11px;
}}
QSplitter::handle {{
    background-color: #1E293B;
    width: 4px;
}}
QSplitter::handle:hover {{
    background-color: #0EA5E9;
}}
QScrollArea {{
    background-color: #0B0F17;
    border: none;
}}
QScrollBar:vertical {{
    background: #0B0F17;
    width: 8px;
    margin: 0px;
}}
QScrollBar::handle:vertical {{
    background: #334155;
    min-height: 28px;
    border-radius: 3px;
}}
QScrollBar::handle:vertical:hover {{
    background: #0EA5E9;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    background: #0B0F17;
    height: 6px;
    margin: 0px;
}}
QScrollBar::handle:horizontal {{
    background: #334155;
    min-width: 24px;
    border-radius: 3px;
}}
QScrollBar::handle:horizontal:hover {{
    background: #0EA5E9;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}
QGroupBox {{
    font-weight: 600;
    font-size: 11px;
    background-color: #111827;
    border: 1px solid #283548;
    border-radius: 3px;
    margin-top: 14px;
    padding-top: 12px;
    padding-left: 6px;
    padding-right: 6px;
    padding-bottom: 6px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 8px;
    padding: 2px 7px;
    color: #E2E8F0;
    background: #182232;
    border: 1px solid #283548;
    border-radius: 3px;
    font-weight: 600;
    font-size: 10px;
}}
QPushButton {{
    background-color: #1E293B;
    color: #CBD5E1;
    border: 1px solid #334155;
    border-radius: 3px;
    padding: 4px 8px;
    font-size: 10.5px;
    font-weight: 600;
    min-height: 28px;
    max-height: 32px;
}}
QPushButton:hover {{
    background-color: #263449;
    border: 1px solid #0EA5E9;
    color: #F8FAFC;
}}
QPushButton:pressed {{
    background-color: #0369A1;
    color: #FFFFFF;
    border: 1px solid #38BDF8;
}}
QPushButton:disabled {{
    background-color: #0F172A;
    color: #475569;
    border: 1px solid #1E293B;
}}
QDoubleSpinBox, QSpinBox {{
    background-color: #0F172A;
    color: #F8FAFC;
    border: 1px solid #334155;
    border-radius: 3px;
    padding: 2px 4px;
    padding-right: 16px;
    font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
    font-size: 11px;
    font-weight: 600;
    min-height: 26px;
}}
QDoubleSpinBox:focus, QSpinBox:focus {{
    border: 1px solid #0EA5E9;
    background-color: #131F33;
}}
QDoubleSpinBox::up-button, QSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 15px;
    height: 12px;
    background-color: #1E293B;
    border-left: 1px solid #334155;
    border-bottom: 1px solid #334155;
}}
QDoubleSpinBox::up-button:hover, QSpinBox::up-button:hover {{
    background-color: #334155;
    border-color: #0EA5E9;
}}
QDoubleSpinBox::up-arrow, QSpinBox::up-arrow {{
    image: url({SPIN_UP_DARK});
    width: 8px;
    height: 8px;
}}
QDoubleSpinBox::down-button, QSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 15px;
    height: 12px;
    background-color: #1E293B;
    border-left: 1px solid #334155;
}}
QDoubleSpinBox::down-button:hover, QSpinBox::down-button:hover {{
    background-color: #334155;
    border-color: #0EA5E9;
}}
QDoubleSpinBox::down-arrow, QSpinBox::down-arrow {{
    image: url({SPIN_DOWN_DARK});
    width: 8px;
    height: 8px;
}}
QLineEdit {{
    background-color: #0F172A;
    color: #F8FAFC;
    border: 1px solid #334155;
    border-radius: 3px;
    padding: 3px 6px;
    font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
    font-size: 11px;
}}
QLineEdit:focus {{
    border: 1px solid #0EA5E9;
}}
QCheckBox {{
    color: #94A3B8;
    spacing: 6px;
    font-size: 11px;
    font-weight: 600;
}}
QCheckBox::indicator {{
    width: 13px;
    height: 13px;
    border: 1px solid #334155;
    border-radius: 2px;
    background-color: #0F172A;
}}
QCheckBox::indicator:checked {{
    background-color: #0EA5E9;
    border-color: #38BDF8;
}}
QTabWidget::pane {{
    border: 1px solid #283548;
    background-color: #0B0F17;
    border-radius: 3px;
}}
QTabBar {{
    font-family: 'Inter', 'IBM Plex Sans', 'Ubuntu', sans-serif;
    font-weight: 600;
    font-size: 11px;
}}
QTabBar::tab {{
    background-color: #111827;
    color: #94A3B8;
    border: 1px solid #283548;
    border-bottom: 2px solid transparent;
    padding: 6px 12px;
    font-weight: 600;
    font-size: 10.5px;
    border-top-left-radius: 3px;
    border-top-right-radius: 3px;
    margin-right: 2px;
}}
QTabBar::tab:selected {{
    background-color: #1E293B;
    color: #F8FAFC;
    border: 1px solid #334155;
    border-bottom: 2px solid #0EA5E9;
}}
QTabBar::tab:hover:!selected {{
    background-color: #182232;
    color: #E2E8F0;
}}
QToolBar {{
    background-color: #111827;
    border: 1px solid #283548;
    border-radius: 3px;
    spacing: 3px;
    padding: 2px 4px;
}}
QToolBar > QToolButton {{
    background-color: #1E293B;
    border: 1px solid #334155;
    border-radius: 3px;
    padding: 3px;
    margin: 1px;
}}
QToolBar > QToolButton:hover {{
    background-color: #263449;
    border: 1px solid #0EA5E9;
}}
QToolBar > QToolButton:checked {{
    background-color: #0369A1;
    border: 1px solid #38BDF8;
}}
QToolBar > QLabel {{
    color: #CBD5E1;
    font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
    font-size: 10.5px;
    padding-left: 6px;
}}
"""

LIGHT_THEME_QSS = f"""
/* INDUSTRIAL LIGHT THEME */
QMainWindow, QWidget#centralWidget {{
    background-color: #F3F4F6;
}}
QWidget {{
    background-color: #F3F4F6;
    color: #111827;
    font-family: 'Inter', 'IBM Plex Sans', 'Ubuntu', sans-serif;
    font-size: 12px;
}}
QScrollArea {{
    background-color: #F3F4F6;
    border: none;
}}
QScrollBar:vertical {{
    background: #F3F4F6;
    width: 8px;
    margin: 0px;
    border-radius: 0px;
}}
QScrollBar::handle:vertical {{
    background: #9CA3AF;
    min-height: 28px;
    border-radius: 0px;
}}
QScrollBar::handle:vertical:hover {{
    background: #6B7280;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    background: #F3F4F6;
    height: 6px;
    margin: 0px;
    border-radius: 0px;
}}
QScrollBar::handle:horizontal {{
    background: #D1D5DB;
    min-width: 24px;
    border-radius: 0px;
}}
QScrollBar::handle:horizontal:hover {{
    background: #9CA3AF;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}
QGroupBox {{
    font-weight: 600;
    font-size: 12px;
    background-color: #FFFFFF;
    border: 1px solid #D1D5DB;
    border-radius: 0px;
    margin-top: 14px;
    padding-top: 12px;
    padding-left: 8px;
    padding-right: 8px;
    padding-bottom: 8px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 2px 8px;
    color: #111827;
    background: #E5E7EB;
    border: 1px solid #D1D5DB;
    border-radius: 0px;
    font-weight: 600;
    font-size: 11px;
}}
QPushButton {{
    background-color: #F9FAFB;
    color: #111827;
    border: 1px solid #D1D5DB;
    border-radius: 0px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 500;
    min-height: 28px;
    max-height: 32px;
}}
QPushButton:hover {{
    background-color: #E5E7EB;
    color: #111827;
}}
QPushButton:pressed {{
    background-color: #D1D5DB;
    color: #111827;
}}
QPushButton:disabled {{
    background-color: #F3F4F6;
    color: #9CA3AF;
    border: 1px solid #E5E7EB;
}}
QDoubleSpinBox, QSpinBox {{
    background-color: #FFFFFF;
    color: #111827;
    border: 1px solid #D1D5DB;
    border-radius: 0px;
    padding: 2px 4px;
    padding-right: 16px;
    font-size: 12px;
    font-weight: 500;
    min-height: 26px;
}}
QDoubleSpinBox:focus, QSpinBox:focus {{
    border: 1px solid #6B7280;
}}
QDoubleSpinBox::up-button, QSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 15px;
    height: 12px;
    background-color: #F9FAFB;
    border-left: 1px solid #D1D5DB;
    border-bottom: 1px solid #D1D5DB;
    border-radius: 0px;
}}
QDoubleSpinBox::up-button:hover, QSpinBox::up-button:hover {{
    background-color: #E5E7EB;
}}
QDoubleSpinBox::up-arrow, QSpinBox::up-arrow {{
    image: url({SPIN_UP_LIGHT});
    width: 8px;
    height: 8px;
}}
QDoubleSpinBox::down-button, QSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 15px;
    height: 12px;
    background-color: #F9FAFB;
    border-left: 1px solid #D1D5DB;
    border-radius: 0px;
}}
QDoubleSpinBox::down-button:hover, QSpinBox::down-button:hover {{
    background-color: #E5E7EB;
}}
QDoubleSpinBox::down-arrow, QSpinBox::down-arrow {{
    image: url({SPIN_DOWN_LIGHT});
    width: 8px;
    height: 8px;
}}
QLineEdit {{
    background-color: #FFFFFF;
    color: #111827;
    border: 1px solid #D1D5DB;
    border-radius: 0px;
    padding: 3px 6px;
    font-size: 12px;
}}
QLineEdit:focus {{
    border: 1px solid #6B7280;
}}
QCheckBox {{
    color: #4B5563;
    spacing: 6px;
    font-size: 11px;
    font-weight: 500;
}}
QCheckBox::indicator {{
    width: 14px;
    height: 14px;
    border: 1px solid #D1D5DB;
    border-radius: 0px;
    background-color: #FFFFFF;
}}
QCheckBox::indicator:checked {{
    background-color: #4B5563;
    border-color: #374151;
}}
QTabWidget::pane {{
    border: 1px solid #D1D5DB;
    background-color: #FFFFFF;
    border-radius: 0px;
}}
QTabBar {{
    font-family: 'Inter', 'IBM Plex Sans', 'Ubuntu', sans-serif;
    font-weight: 600;
    font-size: 12px;
}}
QTabBar::tab {{
    background-color: #E5E7EB;
    color: #4B5563;
    border: 1px solid #D1D5DB;
    border-bottom: 2px solid transparent;
    padding: 6px 10px;
    font-weight: 600;
    font-size: 11px;
    border-radius: 0px;
    margin-right: 2px;
}}
QTabBar::tab:selected {{
    background-color: #FFFFFF;
    color: #111827;
    border: 1px solid #D1D5DB;
    border-bottom: 2px solid #111827;
}}
QTabBar::tab:hover:!selected {{
    background-color: #D1D5DB;
    color: #111827;
}}
QToolBar {{
    background-color: #FFFFFF;
    border: 1px solid #D1D5DB;
    border-radius: 0px;
    spacing: 3px;
    padding: 2px 4px;
}}
QToolBar > QToolButton {{
    background-color: #F9FAFB;
    border: 1px solid #D1D5DB;
    border-radius: 0px;
    padding: 3px;
    margin: 1px;
}}
QToolBar > QToolButton:hover {{
    background-color: #E5E7EB;
}}
QToolBar > QToolButton:checked {{
    background-color: #E5E7EB;
    border: 1px solid #9CA3AF;
}}
QToolBar > QLabel {{
    color: #111827;
    font-size: 11px;
    padding-left: 6px;
}}
"""


class PidTunerGui(QMainWindow):
    params_fetched_signal = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        register_application_fonts()
        # Judul Window Konsol Industri
        self.setWindowTitle("MANTRA ROV — Subsea Control System & Telemetry Console")
        
        # Pastikan Window memiliki flag lengkap dari OS (Minimize, Maximize, Close)
        self.setWindowFlags(
            Qt.Window
            | Qt.WindowTitleHint
            | Qt.WindowSystemMenuHint
            | Qt.WindowMinimizeButtonHint
            | Qt.WindowMaximizeButtonHint
            | Qt.WindowCloseButtonHint
        )
        
        # Geometri adaptif agar tidak terpotong oleh panel GNOME atas
        screen = QApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            target_w = min(1280, max(960, int(avail.width() * 0.72)))
            target_h = min(920, max(720, int(avail.height() * 0.88)))
            target_x = avail.x() + max(30, (avail.width() - target_w) // 2)
            target_y = avail.y() + max(35, (avail.height() - target_h) // 2)
            self.setGeometry(target_x, target_y, target_w, target_h)
        else:
            self.setGeometry(60, 60, 1100, 860)
        
        # Minimum window size allowing clean half-screen tiling on 1080p / laptop displays
        self.setMinimumSize(850, 480)
        
        # State
        self.is_armed = False
        # [NEW FEATURE: 3D DIVE-UNDER] Feature flag (default False = 2D Horizontal Avoidance standard)
        self.is_dive_under_enabled = False
        
        # Buffer Data Grafik (3600 titik = ~180 detik penuh misi 4-waypoint)
        self.max_points = 3600
        self.times = collections.deque(maxlen=self.max_points)
        
        # Buffer Navigasi (Tab 1)
        self.headings = collections.deque(maxlen=self.max_points)
        self.des_headings = collections.deque(maxlen=self.max_points)
        self.depths = collections.deque(maxlen=self.max_points)
        self.des_depths = collections.deque(maxlen=self.max_points)
        self.speeds = collections.deque(maxlen=self.max_points)
        self.des_speeds = collections.deque(maxlen=self.max_points)
        
        # Buffer Koordinat Mentah (Raw World)
        self.raw_x = collections.deque(maxlen=self.max_points)
        self.raw_y = collections.deque(maxlen=self.max_points)
        self.raw_depth = collections.deque(maxlen=self.max_points)
        
        # Buffer Deviasi Posisi 3D (Tab 2)
        self.dx_cm = collections.deque(maxlen=self.max_points)
        self.dy_cm = collections.deque(maxlen=self.max_points)
        self.dz_cm = collections.deque(maxlen=self.max_points)
        
        # Initial Reference Datum Coordinates
        self.ref_x = None
        self.ref_y = None
        self.ref_depth = None
        self.cur_x = 0.0
        self.cur_y = 0.0
        self.cur_depth = 0.0
        self.cur_heading = 0.0
        self.cur_speed = 0.0
        self.cur_cte = 0.0
        
        # Closed-Loop Transient Step & Disturbance Test Suite
        self.step_test_active = False
        self.step_test_type = None
        self.step_test_t0 = None
        self.step_test_duration = 10.0
        self.step_target_val = 0.0
        self.step_baseline_val = 0.0
        self.step_times = []
        self.step_actuals = []
        self.step_targets = []
        self.step_errors = []
        
        # System Health, Diagnostics & Alarm State
        self.audio_alarm_enabled = True
        self.last_audio_alarm_time = 0.0
        self.last_telemetry_rx_time = 0.0
        self.last_state_rx_time = 0.0
        self.last_pose_rx_time = 0.0
        self.last_pos_for_stall = (0.0, 0.0, 0.0)
        self.last_pos_move_time = time.time()
        self.last_moos_mail_rx_time = 0.0
        self.active_alert_level = 'STANDBY'
        self.active_alert_msg = 'STANDBY: Awaiting Simulation Telemetry Stream'
        self.moos_online = False
        self.current_control_mode = 'MANUAL PILOT'
        self.active_controller_type = 'PID'
        self._speed_debounce_timer = QTimer(self)
        self._speed_debounce_timer.setSingleShot(True)
        self._speed_debounce_timer.timeout.connect(self._flush_debounced_speed)
        self._pending_speed_val = None
        self.motors_armed = False
        ensure_alert_sound()
        
        self.current_theme = 'dark'
        self.init_ui()
        
        # Nilai default awal
        self.spin_max_yaw_rate.setValue(1.2)
        self.spin_kp_yaw.setValue(0.95)
        self.spin_kd_yaw.setValue(0.55)
        self.spin_ki_yaw.setValue(0.0)
        
        self.spin_max_depth_rate.setValue(0.3)
        self.spin_kp_depth.setValue(0.7)
        self.spin_kd_depth.setValue(0.25)
        self.spin_ki_depth.setValue(0.0)
        
        self.spin_max_speed.setValue(0.80)
        self.spin_kp_speed.setValue(0.85)
        self.spin_kd_speed.setValue(0.10)
        self.spin_ki_speed.setValue(0.45)

        # 3D Station-Keeping Defaults Calibrated for Pantai Sadeng Currents (Anti-Spinning & Rock-Solid Locking)
        self.spin_kp_surge.setValue(95.0)
        self.spin_kd_surge.setValue(85.0)
        self.spin_ki_surge.setValue(25.0)
        self.spin_kp_sway.setValue(115.0)
        self.spin_kd_sway.setValue(95.0)
        self.spin_ki_sway.setValue(30.0)
        self.spin_kp_heave.setValue(85.0)
        self.spin_kd_heave.setValue(55.0)
        self.spin_ki_heave.setValue(25.0)
        if hasattr(self, 'spin_kp_hold_yaw'):
            self.spin_kp_hold_yaw.setValue(450.0)
            self.spin_kd_hold_yaw.setValue(180.0)
            self.spin_ki_hold_yaw.setValue(35.0)
        
        # Ambil parameter aktual secara asynchronous
        self.params_fetched_signal.connect(self.on_params_fetched)
        threading.Thread(target=self.fetch_params_worker, daemon=True).start()
        
        self.cur_effort = {'surge': 0.0, 'sway': 0.0, 'heave': 0.0, 'yaw': 0.0}
        
        # ROS 2 Listener
        self.ros_thread = Ros2Listener()
        self.ros_thread.telemetry_signal.connect(self.update_telemetry)
        self.ros_thread.state_signal.connect(self.update_state)
        self.ros_thread.mode_signal.connect(self.update_control_mode)
        self.ros_thread.rc_signal.connect(self.update_rc_effort)
        self.ros_thread.command_signal.connect(self.handle_external_command)
        self.ros_thread.pose_signal.connect(self.update_gazebo_pose)
        self.ros_thread.sonar_signal.connect(self.update_sonar)
        self.ros_thread.camera_signal.connect(self.update_camera)
        self.ros_thread.thrusters_signal.connect(self.update_thruster_pwms)
        self.ros_thread.start()
        
        # Timer update plot (10Hz)
        self.plot_timer = QTimer()
        self.plot_timer.timeout.connect(self.update_plots)
        self.plot_timer.start(100)
        
        # System Watchdog & Diagnostics Timer (2 Hz / 500 ms)
        self.watchdog_timer = QTimer()
        self.watchdog_timer.timeout.connect(self.run_system_watchdog)
        self.watchdog_timer.start(500)
        
        # HUD Digital Clock Timer (1 Hz / 1000 ms)
        self.clock_timer = QTimer()
        self.clock_timer.timeout.connect(self.update_hud_clock)
        self.clock_timer.start(1000)
        
        self.t0 = None

    def restyle_cyber_toolbar(self, toolbar, mode="dark"):
        """Styles NavigationToolbar2QT to match the active industrial theme."""
        is_light = mode == "light"
        bg_bar = "#FFFFFF" if is_light else "#070E1B"
        border_bar = "#D1D5DB" if is_light else "#142A45"
        bg_btn = "#F9FAFB" if is_light else "#0F2038"
        bg_hover = "#E5E7EB" if is_light else "#16365C"
        text_col = "#111827" if is_light else "#00FFFF"
        active_col = "#E5E7EB" if is_light else "#00FFFF"

        toolbar.setStyleSheet(f"""
            QToolBar {{
                background-color: {bg_bar};
                border: 1px solid {border_bar};
                border-radius: 0px;
                spacing: 3px;
                padding: 2px 4px;
            }}
            QToolBar > QToolButton {{
                background-color: {bg_btn};
                border: 1px solid {border_bar};
                border-radius: 0px;
                padding: 3px;
                margin: 1px;
            }}
            QToolBar > QToolButton:hover {{
                background-color: {bg_hover};
            }}
            QToolBar > QToolButton:checked {{
                background-color: {active_col};
            }}
            QToolBar > QLabel {{
                color: {text_col};
                font-family: 'Share Tech Mono', monospace;
                font-size: 11px;
                font-weight: 500;
                padding-left: 6px;
                padding-right: 6px;
            }}
        """)
        icon_color = QColor(30, 41, 59) if is_light else QColor(241, 245, 249)
        for action in toolbar.actions():
            icon = action.icon()
            if not icon.isNull():
                pm = icon.pixmap(24, 24)
                img = pm.toImage().convertToFormat(QImage.Format_ARGB32)
                for y in range(img.height()):
                    for x in range(img.width()):
                        c = img.pixelColor(x, y)
                        if c.alpha() > 20:
                            c.setRed(icon_color.red())
                            c.setGreen(icon_color.green())
                            c.setBlue(icon_color.blue())
                            img.setPixelColor(x, y, c)
                action.setIcon(QIcon(QPixmap.fromImage(img)))

    def toggle_theme(self):
        """Toggle between Professional Industrial Dark and Light modes"""
        new_mode = "light" if getattr(self, 'current_theme', 'dark') == "dark" else "dark"
        self.apply_theme(new_mode)

    def apply_theme(self, mode: str):
        """Dynamically update UI stylesheet, cards, buttons, 3D viewport, and plots"""
        self.current_theme = mode.lower()
        is_light = self.current_theme == "light"

        # 1. Apply Central QSS
        if is_light:
            self.setStyleSheet(LIGHT_THEME_QSS)
            if hasattr(self, 'btn_theme_toggle'):
                self.btn_theme_toggle.setText("THEME: LIGHT")
                self.btn_theme_toggle.status_mode = "default"
        else:
            self.setStyleSheet(DARK_THEME_QSS)
            if hasattr(self, 'btn_theme_toggle'):
                self.btn_theme_toggle.setText("THEME: DARK")
                self.btn_theme_toggle.status_mode = "default"

        # 2. Update Header Bar styling
        if hasattr(self, 'hud_header'):
            if hasattr(self.hud_header, 'set_theme'):
                self.hud_header.set_theme(self.current_theme)
        if hasattr(self, 'lbl_brand_title'):
            t_col = "#0F172A" if is_light else "#F8FAFC"
            self.lbl_brand_title.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {t_col}; font-family: 'Inter', 'IBM Plex Sans', sans-serif; letter-spacing: 0.3px;")
        if hasattr(self, 'lbl_brand_sub'):
            s_col = "#475569" if is_light else "#94A3B8"
            self.lbl_brand_sub.setStyleSheet(f"font-size: 10px; font-weight: 500; color: {s_col}; font-family: 'Inter', 'IBM Plex Sans', sans-serif;")
        if hasattr(self, 'lbl_hud_clock'):
            c_bg = "#F8FAFC" if is_light else "#0F172A"
            c_border = "#CBD5E1" if is_light else "#283548"
            c_text = "#0F172A" if is_light else "#E2E8F0"
            self.lbl_hud_clock.setStyleSheet(f"""
                background-color: {c_bg};
                color: {c_text};
                border: 1px solid {c_border};
                border-radius: 3px;
                padding: 4px 8px;
                font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
                font-size: 11px;
                font-weight: 600;
            """)
        if hasattr(self, 'lbl_hud_heartbeat'):
            hb_bg = "#DCFCE7" if is_light else "#064E3B"
            hb_border = "#16A34A" if is_light else "#10B981"
            hb_text = "#15803D" if is_light else "#00FF66"
            self.lbl_hud_heartbeat.setStyleSheet(f"""
                background-color: {hb_bg};
                color: {hb_text};
                font-weight: bold;
                padding: 4px 8px;
                border-radius: 0px;
                font-size: 11px;
                border: 1px solid {hb_border};
                font-family: 'Share Tech Mono', monospace;
            """)
        if hasattr(self, 'btn_theme_toggle'):
            if hasattr(self.btn_theme_toggle, 'set_theme'):
                self.btn_theme_toggle.set_theme(self.current_theme)
            else:
                self.btn_theme_toggle.update()

        # 3. Update Audio Toggle
        if hasattr(self, 'btn_audio_toggle'):
            if getattr(self, 'audio_alarm_enabled', True):
                self.btn_audio_toggle.setText("ALARM AUDIO: ON")
                self.btn_audio_toggle.status_mode = "emerald"
            else:
                self.btn_audio_toggle.setText("ALARM AUDIO: MUTED")
                self.btn_audio_toggle.status_mode = "crimson"
            if hasattr(self.btn_audio_toggle, 'set_theme'):
                self.btn_audio_toggle.set_theme(self.current_theme)
            else:
                self.btn_audio_toggle.update()

        # 4. Propagate theme to cards and buttons
        for card in self.findChildren(IndustrialCard):
            card.set_theme(self.current_theme)
        for mcard in self.findChildren(ChamferedMetricCard):
            mcard.set_theme(self.current_theme)
        for btn in self.findChildren(IndustrialButton):
            btn.set_theme(self.current_theme)

        # 5. Notify Tactical Viewport
        if hasattr(self, 'mantra_3d_card'):
            self.mantra_3d_card.set_theme(self.current_theme)
        if hasattr(self, 'tactical_tab_viewport'):
            self.tactical_tab_viewport.set_theme(self.current_theme)

        # 6. Re-trigger status styling
        if hasattr(self, 'is_armed'):
            self.set_armed_ui(self.is_armed)
        if hasattr(self, 'current_control_mode'):
            self.update_mode_ui(self.current_control_mode)
        if hasattr(self, 'active_alert_level') and hasattr(self, 'active_alert_msg'):
            self.set_system_status(self.active_alert_level, self.active_alert_msg)

        # 7. Update Trajectory and Step Status Banners
        if hasattr(self, 'lbl_traj_status'):
            t_bg = "#FFFFFF" if is_light else "#070E1B"
            t_border = "#D1D5DB" if is_light else "#142A45"
            t_text = "#111827" if is_light else "#00FFFF"
            self.lbl_traj_status.setStyleSheet(f"""
                background-color: {t_bg};
                color: {t_text};
                font-weight: 500;
                padding: 6px 10px;
                border-radius: 0px;
                font-family: 'Share Tech Mono', monospace;
                font-size: 11px;
                border: 1px solid {t_border};
            """)

        if hasattr(self, 'lbl_test_status'):
            s_bg = "#FFFFFF" if is_light else "#070E1B"
            s_border = "#D1D5DB" if is_light else "#142A45"
            s_text = "#4B5563" if is_light else "#00FFFF"
            self.lbl_test_status.setStyleSheet(f"""
                background-color: {s_bg};
                color: {s_text};
                font-weight: 500;
                padding: 6px 10px;
                border-radius: 0px;
                font-size: 11px;
                border: 1px solid {s_border};
                font-family: 'Share Tech Mono', monospace;
            """)

        # 8. Update KPI Cards in Tab 3
        kpi_bg = "#FFFFFF" if is_light else "#070E1B"
        kpi_border = "#D1D5DB" if is_light else "#142A45"
        for card_widget in (getattr(self, 'card_tr', None), getattr(self, 'card_ts', None),
                            getattr(self, 'card_mp', None), getattr(self, 'card_ess', None)):
            if card_widget is not None and not isinstance(card_widget, ChamferedMetricCard):
                card_widget.setStyleSheet(f"""
                    QFrame {{
                        background-color: {kpi_bg};
                        border-radius: 0px;
                        border: 1px solid {kpi_border};
                        padding: 4px 8px;
                    }}
                """)

        # 8.5 Update Sidebar Tabs styling
        if hasattr(self, 'sidebar_tabs'):
            self.update_sidebar_tabs_style()

        # 9. Matplotlib Plots Dynamic Theme
        self.apply_theme_matplotlib(self.current_theme)

    def update_sidebar_tabs_style(self):
        """Update sidebar mission tabs with clean ISA-101 industrial styles."""
        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        bg_pane = "#FFFFFF" if is_light else "#0B0F17"
        border_col = "#CBD5E1" if is_light else "#283548"
        tab_bg = "#E2E8F0" if is_light else "#111827"
        tab_col = "#475569" if is_light else "#94A3B8"
        tab_sel_bg = "#FFFFFF" if is_light else "#1E293B"
        tab_sel_col = "#0F172A" if is_light else "#F8FAFC"
        tab_sel_border = "#94A3B8" if is_light else "#334155"
        tab_sel_bot = "#0284C7" if is_light else "#0EA5E9"
        tab_hov_bg = "#F1F5F9" if is_light else "#182232"
        tab_hov_col = "#0F172A" if is_light else "#E2E8F0"
        if hasattr(self, 'sidebar_tabs'):
            self.sidebar_tabs.setStyleSheet(f"""
                QTabWidget#sidebar_tabs::pane {{
                    border: 1px solid {border_col};
                    background-color: {bg_pane};
                    border-radius: 3px;
                    margin-top: -1px;
                }}
                QTabWidget#sidebar_tabs QTabBar::tab {{
                    background-color: {tab_bg};
                    color: {tab_col};
                    font-family: 'Inter', 'IBM Plex Sans', sans-serif;
                    border: 1px solid {border_col};
                    border-bottom: 2px solid transparent;
                    padding: 6px 9px;
                    font-weight: 600;
                    font-size: 10px;
                    border-top-left-radius: 3px;
                    border-top-right-radius: 3px;
                    margin-right: 2px;
                }}
                QTabWidget#sidebar_tabs QTabBar::tab:selected {{
                    background-color: {tab_sel_bg};
                    color: {tab_sel_col};
                    border: 1px solid {tab_sel_border};
                    border-bottom: 2px solid {tab_sel_bot};
                }}
                QTabWidget#sidebar_tabs QTabBar::tab:hover:!selected {{
                    background-color: {tab_hov_bg};
                    color: {tab_hov_col};
                }}
            """)

    def apply_theme_matplotlib(self, mode: str):
        """Update figure background, axes, grid, ticks, labels, and data colors across all plots to Modern Blue Sci-Fi palette"""
        is_light = mode == "light"
        bg_fig = "#FFFFFF" if is_light else "#0B0F17"
        bg_ax = "#F8FAFC" if is_light else "#111827"
        border_col = "#CBD5E1" if is_light else "#283548"
        grid_col = "#E2E8F0" if is_light else "#1E293B"
        text_pri = "#0F172A" if is_light else "#E2E8F0"
        text_sec = "#475569" if is_light else "#94A3B8"
        
        col_target_unified = "#475569" if is_light else "#94A3B8"
        
        col_yaw = "#0284C7" if is_light else "#0EA5E9"
        col_depth = "#059669" if is_light else "#10B981"
        col_speed = "#D97706" if is_light else "#F59E0B"
        col_des_yaw = col_target_unified
        col_des_depth = col_target_unified
        col_des_speed = col_target_unified
        
        # Trajectory & Error traces
        col_traj = "#0284C7" if is_light else "#00FFFF"      # Neon Cyan (Biru)
        datum_col = "#475569" if is_light else "#CBD5E1"     # Datum Reference (Unified Slate)
        robot_col = "#059669" if is_light else "#10B981"     # Current ROV (Ijo)
        robot_edge = "#0B0F19" if is_light else "#00FFFF"    # Edge (Biru)
        
        col_dx = "#0284C7" if is_light else "#00FFFF"        # Surge (X) Error: Neon Cyan (Biru)
        col_dy = "#D97706" if is_light else "#F59E0B"        # Sway (Y) Error: Amber (Oren)
        col_dz = "#059669" if is_light else "#10B981"        # Heave (Z) Error: Emerald (Ijo)
        
        # Step response traces
        col_step_act = "#0284C7" if is_light else "#00FFFF"  # Actual Step Response (Biru)
        col_step_tgt = col_target_unified                    # Target Step Reference (Unified Slate)

        # 1. Restyle Toolbars
        for tb in (getattr(self, 'toolbar_nav', None), getattr(self, 'toolbar_pos', None), getattr(self, 'toolbar_test', None)):
            if tb is not None:
                self.restyle_cyber_toolbar(tb, mode)

        # 2. Figure 1: Navigation Dynamics (Yaw, Depth, Speed)
        if hasattr(self, 'fig_nav'):
            self.fig_nav.patch.set_facecolor(bg_fig)
            for ax in (self.ax_yaw, self.ax_depth, self.ax_speed):
                ax.set_facecolor(bg_ax)
                ax.spines['left'].set_color(border_col)
                ax.spines['bottom'].set_color(border_col)
                ax.tick_params(colors=text_sec, labelsize=8.5)
                ax.grid(True, linestyle='--', color=grid_col, linewidth=0.7, alpha=0.55)

            self.ax_yaw.set_title("CH-01: HEADING DYNAMICS & SETPOINT TRACKING (0-360°)", fontsize=9.5, fontweight='bold', color=text_pri, loc='left')
            self.ax_yaw.set_ylabel("Heading (°)", fontsize=8.5, color=text_sec)
            self.ax_depth.set_title("CH-02: DEPTH REGULATION & HEAVE DYNAMICS (Z-AXIS)", fontsize=9.5, fontweight='bold', color=text_pri, loc='left')
            self.ax_depth.set_ylabel("Depth (m)", fontsize=8.5, color=text_sec)
            self.ax_speed.set_title("CH-03: SURGE VELOCITY & SPEED RESPONSE (m/s)", fontsize=9.5, fontweight='bold', color=text_pri, loc='left')
            self.ax_speed.set_ylabel("Velocity (m/s)", fontsize=8.5, color=text_sec)
            self.ax_speed.set_xlabel("Time (s)", fontsize=8.5, color=text_sec)

            if hasattr(self, 'line_yaw'): self.line_yaw.set_color(col_yaw)
            if hasattr(self, 'line_des_yaw'): 
                self.line_des_yaw.set_color(col_des_yaw)
                self.line_des_yaw.set_linestyle('--')
                self.line_des_yaw.set_linewidth(1.6)
            if hasattr(self, 'line_depth'): self.line_depth.set_color(col_depth)
            if hasattr(self, 'line_des_depth'): 
                self.line_des_depth.set_color(col_des_depth)
                self.line_des_depth.set_linestyle('--')
                self.line_des_depth.set_linewidth(1.6)
            if hasattr(self, 'line_speed'): self.line_speed.set_color(col_speed)
            if hasattr(self, 'line_des_speed'): 
                self.line_des_speed.set_color(col_des_speed)
                self.line_des_speed.set_linestyle('--')
                self.line_des_speed.set_linewidth(1.6)

            for ax in (self.ax_yaw, self.ax_depth, self.ax_speed):
                leg = ax.legend(loc='upper right', fontsize=8.0, facecolor=bg_ax, edgecolor=border_col)
                for t in leg.get_texts(): t.set_color(text_pri)

            self.canvas_nav.draw_idle()

        # 3. Figure 2: Trajectory & Position Deviation
        if hasattr(self, 'fig_pos'):
            self.fig_pos.patch.set_facecolor(bg_fig)
            for ax in (self.ax_traj, self.ax_dev):
                ax.set_facecolor(bg_ax)
                ax.spines['left'].set_color(border_col)
                ax.spines['bottom'].set_color(border_col)
                ax.tick_params(colors=text_sec, labelsize=8.5)
                ax.grid(True, linestyle='--', color=grid_col, linewidth=0.7, alpha=0.55)

            self.ax_traj.set_title("CH-02A: GEOREFERENCED 2D ENU TRAJECTORY (EAST X vs NORTH Y)", fontsize=9.5, fontweight='bold', color=text_pri, loc='left')
            self.ax_traj.set_xlabel("East X (m)", fontsize=8.5, color=text_sec)
            self.ax_traj.set_ylabel("North Y (m)", fontsize=8.5, color=text_sec)

            self.ax_dev.set_title("3D Station-Keeping Position Error (cm)", fontsize=9.5, fontweight='bold', color=text_pri, loc='left')
            self.ax_dev.set_xlabel("Time (s)", fontsize=8.5, color=text_sec)
            self.ax_dev.set_ylabel("Error (cm)", fontsize=8.5, color=text_sec)

            if hasattr(self, 'line_traj'): self.line_traj.set_color(col_traj)
            if hasattr(self, 'point_origin'): self.point_origin.set_color(datum_col)
            if hasattr(self, 'point_robot'):
                self.point_robot.set_color(robot_col)
                self.point_robot.set_markeredgecolor(robot_edge)
            if hasattr(self, 'line_dx'): self.line_dx.set_color(col_dx)
            if hasattr(self, 'line_dy'): self.line_dy.set_color(col_dy)
            if hasattr(self, 'line_dz'): self.line_dz.set_color(col_dz)

            for ax in (self.ax_traj, self.ax_dev):
                leg = ax.legend(loc='upper right', fontsize=8.0, facecolor=bg_ax, edgecolor=border_col)
                for t in leg.get_texts(): t.set_color(text_pri)

            self.canvas_pos.draw_idle()

        # 4. Figure 3: Transient Step Test
        if hasattr(self, 'fig_test'):
            self.fig_test.patch.set_facecolor(bg_fig)
            self.ax_test_step.set_facecolor(bg_ax)
            self.ax_test_step.spines['left'].set_color(border_col)
            self.ax_test_step.spines['bottom'].set_color(border_col)
            self.ax_test_step.tick_params(colors=text_sec, labelsize=8.5)
            self.ax_test_step.grid(True, linestyle='--', color=grid_col, linewidth=0.7, alpha=0.55)

            self.ax_test_step.set_title("Closed-Loop Transient Step Response Oscilloscope", fontsize=9.5, fontweight='bold', color=text_pri, loc='left')
            self.ax_test_step.set_xlabel("Duration (s)", fontsize=8.5, color=text_sec)
            self.ax_test_step.set_ylabel("Magnitude", fontsize=8.5, color=text_sec)

            if hasattr(self, 'line_test_actual'): self.line_test_actual.set_color(col_step_act)
            if hasattr(self, 'line_test_target'): 
                self.line_test_target.set_color(col_step_tgt)
                self.line_test_target.set_linestyle('--')
                self.line_test_target.set_linewidth(1.6)

            leg = self.ax_test_step.legend(loc='upper right', fontsize=8.0, facecolor=bg_ax, edgecolor=border_col)
            for t in leg.get_texts(): t.set_color(text_pri)

            self.canvas_test.draw_idle()
            self.ax_test_step.set_ylabel("Magnitude", fontsize=9.0, color=text_sec)

            if hasattr(self, 'line_test_actual'): self.line_test_actual.set_color(col_step_act)
            if hasattr(self, 'line_test_target'): self.line_test_target.set_color(col_step_tgt)

            leg = self.ax_test_step.legend(loc='upper right', fontsize=8.5, facecolor=bg_ax, edgecolor=border_col)
            for t in leg.get_texts(): t.set_color(text_pri)

            self.canvas_test.draw_idle()

    def update_hud_clock(self):
        """Update live digital clock and date in the top-right HUD banner"""
        now_str = datetime.now().strftime("%Y-%m-%d  |  %H:%M:%S")
        if hasattr(self, 'lbl_hud_clock'):
            self.lbl_hud_clock.setText(now_str)

    def toggle_audio_alarm(self):
        """Toggle acoustic buzzer alarm state between ON and MUTED"""
        self.audio_alarm_enabled = not self.audio_alarm_enabled
        if self.audio_alarm_enabled:
            self.btn_audio_toggle.setText("ALARM AUDIO: ON")
            self.btn_audio_toggle.status_mode = "emerald"
            self.btn_audio_toggle.update()
            self.play_alarm_sound(force=True)
        else:
            self.btn_audio_toggle.setText("ALARM AUDIO: MUTED")
            self.btn_audio_toggle.status_mode = "crimson"
            self.btn_audio_toggle.update()

    def play_alarm_sound(self, force=False):
        """Play non-blocking acoustic alert tone with rate-limiting and low-latency audio support"""
        if not self.audio_alarm_enabled:
            return
        now = time.time()
        if not force and (now - self.last_audio_alarm_time < 3.0):
            return
        self.last_audio_alarm_time = now
        def _play():
            try:
                sound_path = ensure_alert_sound()
                res = subprocess.run(['paplay', sound_path], timeout=1.5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if res.returncode != 0:
                    subprocess.run(['aplay', '-q', sound_path], timeout=1.5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                try:
                    ws_dir = os.path.dirname(os.path.abspath(__file__))
                    custom_mp3 = os.path.join(ws_dir, 'config', 'alarm_warning.mp3')
                    if os.path.exists(custom_mp3):
                        subprocess.run(['gst-play-1.0', '--no-interactive', '--quiet', custom_mp3], timeout=1.5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    else:
                        QApplication.beep()
                except Exception:
                    try:
                        QApplication.beep()
                    except Exception:
                        pass
        threading.Thread(target=_play, daemon=True).start()

    def update_gazebo_pose(self, pose_data):
        """Callback from /mavros/local_position/pose"""
        self.last_pose_rx_time = time.time()

    def run_system_watchdog(self):
        """Monitors communication heartbeats, simulation freeze, and discrepancies"""
        now = time.time()
        dt_telem = now - self.last_telemetry_rx_time if self.last_telemetry_rx_time > 0 else 999.0
        dt_mavros = now - self.last_state_rx_time if self.last_state_rx_time > 0 else 999.0
        
        # Position movement check for simulation stall
        cur_pos = (self.cur_x, self.cur_y, self.cur_depth)
        d_pos = math.sqrt((cur_pos[0] - self.last_pos_for_stall[0])**2 + 
                          (cur_pos[1] - self.last_pos_for_stall[1])**2 + 
                          (cur_pos[2] - self.last_pos_for_stall[2])**2)
        if d_pos > 0.005:
            self.last_pos_move_time = now
            self.last_pos_for_stall = cur_pos
        dt_motion = now - self.last_pos_move_time
        
        is_auto = any(k in self.current_control_mode.upper() for k in ('AUTO', 'PRESISI', 'PRECIS', 'FAST', 'WAYPOINT'))
        is_armed = getattr(self, 'motors_armed', False)
        
        if self.last_telemetry_rx_time <= 0.0:
            new_level = 'STANDBY'
            new_msg = 'STANDBY: Awaiting ROS 2 / Gazebo Simulation Stream'
        elif dt_telem > 3.0:
            new_level = 'CRITICAL'
            new_msg = 'CRITICAL: ROS 2 Telemetry Bridge Offline (> 3.0s Timeout)'
        elif self.last_state_rx_time > 0 and dt_mavros > 3.5:
            new_level = 'CRITICAL'
            new_msg = 'CRITICAL: MAVROS FCU Link Lost (> 3.5s Timeout)'
        elif is_armed and is_auto and dt_motion > 4.5:
            new_level = 'WARNING'
            new_msg = 'MOTION ALERT: Vehicle Pose Static While Armed in Autonomous Mode'
        elif is_auto and not getattr(self, 'moos_online', True):
            new_level = 'WARNING'
            new_msg = 'COMMS ALERT: MOOSDB / IvP Helm Disconnected'
        elif is_auto and abs(self.cur_cte) > 2.0:
            new_level = 'CAUTION'
            new_msg = f'CAUTION: Cross-Track Error High (CTE = {abs(self.cur_cte):.2f} m)'
        elif self.cur_depth > 12.0:
            new_level = 'CAUTION'
            new_msg = f'CAUTION: Maximum Operating Depth Exceeded ({self.cur_depth:.2f} m)'
        else:
            new_level = 'NOMINAL'
            moos_tag = 'ONLINE' if getattr(self, 'moos_online', False) else 'LOCAL'
            new_msg = f"NOMINAL: Law [{getattr(self, 'active_controller_type', 'PID')}] | MOOS [{moos_tag}] | FCU [{'ARMED' if is_armed else 'SAFE'}]"

        self.active_alert_level = new_level
        self.active_alert_msg = new_msg
        
        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        if hasattr(self, 'lbl_hud_heartbeat'):
            if self.last_telemetry_rx_time <= 0.0 or dt_telem > 2.5:
                self.lbl_hud_heartbeat.setText("○ STREAM OFFLINE")
                c_bg = "#FEE2E2" if is_light else "#3F1518"
                c_border = "#EF4444" if is_light else "#DC2626"
                c_text = "#991B1B" if is_light else "#FCA5A5"
            else:
                self.lbl_hud_heartbeat.setText("● TELEMETRY LIVE")
                c_bg = "#DCFCE7" if is_light else "#063E2E"
                c_border = "#16A34A" if is_light else "#10B981"
                c_text = "#15803D" if is_light else "#34D399"
            self.lbl_hud_heartbeat.setStyleSheet(f"""
                background-color: {c_bg};
                color: {c_text};
                font-weight: 600;
                padding: 4px 8px;
                border-radius: 3px;
                font-size: 10.5px;
                border: 1px solid {c_border};
                font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
            """)

        self.set_system_status(new_level, new_msg)

    def set_system_status(self, new_level, new_msg):
        self.active_alert_level = new_level
        self.active_alert_msg = new_msg
        if not hasattr(self, 'lbl_system_status'):
            return

        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        self.lbl_system_status.setText(new_msg)

        if new_level in ('CRITICAL', 'WARNING'):
            bg = "#FEE2E2" if is_light else "#3F1518"
            border = "#EF4444" if is_light else "#DC2626"
            text = "#991B1B" if is_light else "#FCA5A5"
            self.play_alarm_sound()
        elif new_level == 'CAUTION':
            bg = "#FEF3C7" if is_light else "#42280B"
            border = "#F59E0B" if is_light else "#D97706"
            text = "#92400E" if is_light else "#FCD34D"
        elif new_level == 'STANDBY':
            bg = "#F1F5F9" if is_light else "#1E293B"
            border = "#94A3B8" if is_light else "#334155"
            text = "#475569" if is_light else "#CBD5E1"
        else:
            bg = "#DCFCE7" if is_light else "#063E2E"
            border = "#16A34A" if is_light else "#10B981"
            text = "#15803D" if is_light else "#34D399"

        self.lbl_system_status.setStyleSheet(f"""
            background-color: {bg};
            color: {text};
            border: 1px solid {border};
            border-radius: 3px;
            padding: 4px 10px;
            font-size: 10.5px;
            font-weight: 600;
            font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
        """)

    def init_ui(self):
        # Apply Global Industrial Dark Theme
        self.setStyleSheet(DARK_THEME_QSS)

        main_widget = QWidget()
        main_widget.setObjectName("centralWidget")
        self.setCentralWidget(main_widget)
        root_layout = QVBoxLayout(main_widget)
        root_layout.setContentsMargins(8, 8, 8, 8)
        root_layout.setSpacing(8)
        
        # Keyboard Shortcuts: F11 for Fullscreen Toggle, Ctrl+Q for Exit
        QShortcut(QKeySequence("F11"), self, self.toggle_maximize)
        QShortcut(QKeySequence("Ctrl+Q"), self, self.close)
        
        # =====================================================================
        # TOP HEADER: INDUSTRIAL SUBSEA CONTROL SYSTEM & INTERLOCK COMMAND BAR
        # =====================================================================
        hud_header = ChamferedHeaderFrame(chamfer=3.0)
        self.hud_header = hud_header
        hud_layout = QHBoxLayout(hud_header)
        hud_layout.setContentsMargins(12, 6, 12, 6)
        hud_layout.setSpacing(8)

        # 1. Left System Identity Branding
        brand_layout = QVBoxLayout()
        brand_layout.setSpacing(1)
        self.lbl_brand_title = QLabel("MANTRA ROV — SUBSEA CONTROL SYSTEM")
        self.lbl_brand_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #F8FAFC; font-family: 'Inter', 'IBM Plex Sans', sans-serif; letter-spacing: 0.3px;")
        self.lbl_brand_sub = QLabel("Industrial Control Console | 6-DOF Cascaded PID • LQR-I (18-State) • Proposed FF + LQR-I")
        self.lbl_brand_sub.setStyleSheet("font-size: 10px; font-weight: 500; color: #94A3B8; font-family: 'Inter', 'IBM Plex Sans', sans-serif;")
        brand_layout.addWidget(self.lbl_brand_title)
        brand_layout.addWidget(self.lbl_brand_sub)
        hud_layout.addLayout(brand_layout)

        # 2. Live 6-DOF Controller Architecture Selector (PID | LQR-I | FF+LQR-I)
        arch_frame = QFrame()
        arch_frame.setStyleSheet("background-color: #0F172A; border: 1px solid #283548; border-radius: 3px;")
        arch_layout = QHBoxLayout(arch_frame)
        arch_layout.setContentsMargins(6, 3, 6, 3)
        arch_layout.setSpacing(4)
        lbl_arch = QLabel("LAW:")
        lbl_arch.setStyleSheet("color: #94A3B8; font-size: 10px; font-weight: 700; border: none; background: transparent;")
        arch_layout.addWidget(lbl_arch)

        self.btn_arch_pid = IndustrialButton("CASCADED PID", status_mode="active")
        self.btn_arch_pid.setToolTip("Cascaded Heading/Depth/Surge/Sway PID Controller")
        self.btn_arch_pid.clicked.connect(lambda: self.select_controller_architecture('PID'))
        arch_layout.addWidget(self.btn_arch_pid)

        self.btn_arch_lqri = IndustrialButton("LQR-I (18-ST)", status_mode="default")
        self.btn_arch_lqri.setToolTip("18-State MIMO LQR with Integral Action & Anti-Windup (CARE Optimal)")
        self.btn_arch_lqri.clicked.connect(lambda: self.select_controller_architecture('LQRI'))
        arch_layout.addWidget(self.btn_arch_lqri)

        self.btn_arch_ff_lqri = IndustrialButton("FF + LQR-I", status_mode="default")
        self.btn_arch_ff_lqri.setToolTip("Proposed Fossen 6-DOF Inverse Dynamics Feedforward + 18-State LQR-I")
        self.btn_arch_ff_lqri.clicked.connect(lambda: self.select_controller_architecture('FF_LQRI'))
        arch_layout.addWidget(self.btn_arch_ff_lqri)
        hud_layout.addWidget(arch_frame)

        # 3. Center Dynamic Comms & Health Status Banner
        self.lbl_system_status = QLabel("STANDBY: Awaiting ROS 2 / Gazebo Simulation Stream")
        self.lbl_system_status.setAlignment(Qt.AlignCenter)
        self.lbl_system_status.setStyleSheet("""
            background-color: #1E293B;
            color: #CBD5E1;
            border: 1px solid #334155;
            border-radius: 3px;
            padding: 4px 10px;
            font-size: 10.5px;
            font-weight: 600;
            font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
        """)
        hud_layout.addWidget(self.lbl_system_status, stretch=2)

        # 4. Live Telemetry Heartbeat Pill
        self.lbl_hud_heartbeat = QLabel("○ STREAM OFFLINE")
        self.lbl_hud_heartbeat.setAlignment(Qt.AlignCenter)
        self.lbl_hud_heartbeat.setStyleSheet("""
            background-color: #3F1518;
            color: #FCA5A5;
            font-weight: 600;
            padding: 4px 8px;
            border-radius: 3px;
            font-size: 10.5px;
            border: 1px solid #DC2626;
            font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
        """)
        hud_layout.addWidget(self.lbl_hud_heartbeat)

        # 5. Audio Alarm & Theme Toggles
        self.btn_audio_toggle = IndustrialButton("ALARM: ON", status_mode="emerald")
        self.btn_audio_toggle.clicked.connect(self.toggle_audio_alarm)
        hud_layout.addWidget(self.btn_audio_toggle)

        self.btn_theme_toggle = IndustrialButton("THEME: DARK", status_mode="default")
        self.btn_theme_toggle.setToolTip("Toggle between Industrial Dark and Light modes")
        self.btn_theme_toggle.clicked.connect(self.toggle_theme)
        hud_layout.addWidget(self.btn_theme_toggle)

        # 6. Top-Right Tabular Clock
        self.lbl_hud_clock = QLabel(datetime.now().strftime('%Y-%m-%d  |  %H:%M:%S'))
        self.lbl_hud_clock.setAlignment(Qt.AlignCenter)
        self.lbl_hud_clock.setStyleSheet("""
            background-color: #0F172A;
            color: #E2E8F0;
            border: 1px solid #283548;
            border-radius: 3px;
            padding: 4px 8px;
            font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
            font-size: 11px;
            font-weight: 600;
        """)
        hud_layout.addWidget(self.lbl_hud_clock)

        root_layout.addWidget(hud_header)

        # Proportional Resizable QSplitter Cockpit (Left Control Dock | Right Telemetry & 3D Workspace)
        self.main_splitter = QSplitter(Qt.Horizontal)
        self.main_splitter.setChildrenCollapsible(False)
        root_layout.addWidget(self.main_splitter, 1)
        
        # =====================================================================
        # LEFT DOCK (PROPULSION INTERLOCKS, MISSION & GAIN ENGINEERING)
        # =====================================================================
        left_container = QWidget()
        self.left_container = left_container
        self.scroll_area = left_container
        left_container.setMinimumWidth(340)
        left_container.setMaximumWidth(440)
        left_layout = QVBoxLayout(left_container)
        left_layout.setContentsMargins(2, 2, 4, 2)
        left_layout.setSpacing(6)
        self.main_splitter.addWidget(left_container)
        
        # --- 0. LIGHTWEIGHT 8-THRUSTER & VEHICLE TELEMETRY SUMMARY CARD (ZERO DUPLICATE OPENGL OVERHEAD) ---
        thr_summary_card = IndustrialCard("VEH-00", "8-THRUSTER T200 & ATTITUDE STATUS")
        thr_sum_l = QVBoxLayout(thr_summary_card)
        thr_sum_l.setContentsMargins(8, 6, 8, 6)
        thr_sum_l.setSpacing(5)
        self.lbl_quick_attitude = QLabel("ROL:  +0.0°   PIT:  +0.0°   HDG: 000.0°   DEP: 0.00 m")
        self.lbl_quick_attitude.setStyleSheet(
            "background-color: #0F172A; color: #E2E8F0; padding: 5px 7px; border-radius: 3px; "
            "font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace; font-size: 10.5px; border: 1px solid #283548;"
        )
        thr_sum_l.addWidget(self.lbl_quick_attitude)
        self.lbl_quick_thrusters = QLabel(
            "H-VECT [T1..T4]: 1500  1500  1500  1500 µs\n"
            "V-HEAV [T5..T8]: 1500  1500  1500  1500 µs"
        )
        self.lbl_quick_thrusters.setStyleSheet(
            "background-color: #0F172A; color: #94A3B8; padding: 5px 7px; border-radius: 3px; "
            "font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace; font-size: 10px; border: 1px solid #283548;"
        )
        thr_sum_l.addWidget(self.lbl_quick_thrusters)
        btn_open_3d = IndustrialButton("OPEN 3D DIGITAL TWIN & SONAR SUITE", status_mode="default")
        btn_open_3d.clicked.connect(lambda: self.tabs.setCurrentIndex(3))
        thr_sum_l.addWidget(btn_open_3d)
        left_layout.addWidget(thr_summary_card)

        # --- SUB-TABBED MISSION CONSOLE ---
        self.sidebar_tabs = QTabWidget()
        self.sidebar_tabs.setObjectName("sidebar_tabs")
        self.sidebar_tabs.tabBar().setUsesScrollButtons(False)
        self.update_sidebar_tabs_style()

        # ---------------------------------------------------------------------
        # TAB 1: FLIGHT MODES & NAVIGATION DATUM
        # ---------------------------------------------------------------------
        tab1_scroll = QScrollArea()
        tab1_scroll.setWidgetResizable(True)
        tab1_scroll.setFrameShape(QFrame.NoFrame)
        tab1_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tab1_scroll.horizontalScrollBar().setEnabled(False)
        tab1_scroll.setStyleSheet("background-color: transparent;")
        tab1_content = QWidget()
        tab1_layout = QVBoxLayout(tab1_content)
        tab1_layout.setContentsMargins(4, 4, 4, 4)
        tab1_layout.setSpacing(6)

        # --- 1. PROPULSION SYSTEM (ARM / DISARM & FLIGHT MODES) ---
        arm_group = IndustrialCard("SYS-01", "PROPULSION MATRIX")
        arm_layout = QVBoxLayout(arm_group)
        arm_layout.setContentsMargins(8, 8, 8, 8)
        arm_layout.setSpacing(6)
        
        self.lbl_motor_status = QLabel("Thrusters Disarmed (Safe)")
        self.lbl_motor_status.setAlignment(Qt.AlignCenter)
        self.lbl_motor_status.setStyleSheet(
            "background-color: #450A0A; color: #F87171; padding: 4px 8px; border-radius: 0px; font-weight: 600; font-size: 11px; border: 1px solid #B91C1C; font-family: 'Share Tech Mono', monospace;"
        )
        arm_layout.addWidget(self.lbl_motor_status)
        
        btn_arm_layout = QHBoxLayout()
        btn_arm_layout.setSpacing(6)
        self.btn_arm = IndustrialButton("ARM THRUSTERS", status_mode="emerald")
        self.btn_arm.clicked.connect(self.arm_motors)
        btn_arm_layout.addWidget(self.btn_arm)
        
        self.btn_disarm = IndustrialButton("DISARM", status_mode="crimson")
        self.btn_disarm.setEnabled(False)
        self.btn_disarm.clicked.connect(self.disarm_motors)
        btn_arm_layout.addWidget(self.btn_disarm)
        arm_layout.addLayout(btn_arm_layout)
        
        self.lbl_current_mode = QLabel("Active Mode: MANUAL PILOT")
        self.lbl_current_mode.setAlignment(Qt.AlignCenter)
        self.lbl_current_mode.setStyleSheet(
            "background-color: #070E1B; color: #00FFFF; padding: 4px 8px; border-radius: 0px; font-weight: 600; font-size: 11px; border: 1px solid #142A45; font-family: 'Share Tech Mono', monospace;"
        )
        arm_layout.addWidget(self.lbl_current_mode)

        # 4 Primary Control Modes (2 Columns)
        grid_mode = QGridLayout()
        grid_mode.setSpacing(6)
        
        self.btn_mode_hold = IndustrialButton("STATION KEEP (3D)", status_mode="default")
        self.btn_mode_hold.setToolTip("Station Keeping: 3D position & 6-DoF full lock against ocean current")
        self.btn_mode_hold.clicked.connect(lambda: self.set_rov_mode('HOLD'))
        grid_mode.addWidget(self.btn_mode_hold, 0, 0)

        self.btn_mode_prec = IndustrialButton("WAYPOINT PRECISION", status_mode="default")
        self.btn_mode_prec.setToolTip("Autonomous Waypoint Precision Tracking (0.60 m/s) + Obstacle Avoidance")
        self.btn_mode_prec.clicked.connect(lambda: self.set_rov_mode('AUTO_PRESISI'))
        grid_mode.addWidget(self.btn_mode_prec, 0, 1)

        self.btn_mode_fast = IndustrialButton("AUTO FAST CRUISE", status_mode="default")
        self.btn_mode_fast.setToolTip("Autonomous Fast Cruise (0.85 m/s) + Obstacle Avoidance")
        self.btn_mode_fast.clicked.connect(lambda: self.set_rov_mode('AUTO_FAST'))
        grid_mode.addWidget(self.btn_mode_fast, 1, 0)

        self.btn_mode_manual = IndustrialButton("MANUAL PILOT", status_mode="active")
        self.btn_mode_manual.setToolTip("Manual Joystick Pilot Stick Mode")
        self.btn_mode_manual.clicked.connect(lambda: self.set_rov_mode('MANUAL'))
        grid_mode.addWidget(self.btn_mode_manual, 1, 1)

        arm_layout.addLayout(grid_mode)
        tab1_layout.addWidget(arm_group)

        # --- 2. CRUISE VELOCITY REGULATOR ---
        spd_group = IndustrialCard("SPD-01", "CRUISE VELOCITY CONTROL")
        spd_layout = QVBoxLayout(spd_group)
        spd_layout.setContentsMargins(8, 8, 8, 8)
        spd_layout.setSpacing(6)

        row_spd_input = QHBoxLayout()
        row_spd_input.setSpacing(6)
        lbl_spd_input = QLabel("Cruise Speed (m/s):")
        lbl_spd_input.setStyleSheet("color: #94A3B8; font-weight: 500; font-family: 'Share Tech Mono', monospace; font-size: 11px;")
        self.spin_flight_speed = self.create_spinbox(0.15, 2.0, 0.05)
        self.spin_flight_speed.setValue(0.65)
        self.spin_flight_speed.valueChanged.connect(self.set_cruise_speed_val)
        row_spd_input.addWidget(lbl_spd_input)
        row_spd_input.addWidget(self.spin_flight_speed)
        spd_layout.addLayout(row_spd_input)

        grid_spd_presets = QGridLayout()
        grid_spd_presets.setSpacing(6)

        self.btn_spd_slow = IndustrialButton("0.40 M/S SLOW", status_mode="default")
        self.btn_spd_slow.setToolTip("Presisi Tinggi & Evasif Ketat (0.40 m/s)")
        self.btn_spd_slow.clicked.connect(lambda: self.set_cruise_speed_val(0.40))
        grid_spd_presets.addWidget(self.btn_spd_slow, 0, 0)

        self.btn_spd_std = IndustrialButton("0.65 M/S STD", status_mode="default")
        self.btn_spd_std.setToolTip("Kecepatan Survei Standar Optimal (0.65 m/s)")
        self.btn_spd_std.clicked.connect(lambda: self.set_cruise_speed_val(0.65))
        grid_spd_presets.addWidget(self.btn_spd_std, 0, 1)

        self.btn_spd_fast = IndustrialButton("0.85 M/S FAST", status_mode="default")
        self.btn_spd_fast.setToolTip("Kecepatan Jelajah Cepat (0.85 m/s)")
        self.btn_spd_fast.clicked.connect(lambda: self.set_cruise_speed_val(0.85))
        grid_spd_presets.addWidget(self.btn_spd_fast, 1, 0)

        self.btn_spd_max = IndustrialButton("1.20 M/S MAX", status_mode="default")
        self.btn_spd_max.setToolTip("Kecepatan Maksimum Melawan Arus Kencang (1.20 m/s)")
        self.btn_spd_max.clicked.connect(lambda: self.set_cruise_speed_val(1.20))
        grid_spd_presets.addWidget(self.btn_spd_max, 1, 1)

        spd_layout.addLayout(grid_spd_presets)
        tab1_layout.addWidget(spd_group)
        
        # --- 3. SUBSEA DATUM & NAVIGATION ---
        dev_group = IndustrialCard("NAV-02", "SUBSEA DATUM & INS")
        dev_layout = QVBoxLayout(dev_group)
        dev_layout.setContentsMargins(8, 8, 8, 8)
        dev_layout.setSpacing(6)
        
        btn_row_datum = QHBoxLayout()
        btn_row_datum.setSpacing(6)
        self.btn_reset_ref = IndustrialButton("ZERO DATUM", status_mode="default")
        self.btn_reset_ref.setToolTip("Set current ROV position as (0, 0, 0) relative origin")
        self.btn_reset_ref.clicked.connect(self.reset_reference_point)
        btn_row_datum.addWidget(self.btn_reset_ref)
        
        self.btn_return_origin = IndustrialButton("RESET SPAWN", status_mode="default")
        self.btn_return_origin.setToolTip("Instantly reset ROV pose back to initial spawn coordinates in Gazebo")
        self.btn_return_origin.clicked.connect(self.return_to_origin)
        btn_row_datum.addWidget(self.btn_return_origin)
        dev_layout.addLayout(btn_row_datum)
        
        self.lbl_pos_dev = QLabel("Calculating relative position datum...")
        self.lbl_pos_dev.setWordWrap(True)
        self.lbl_pos_dev.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_pos_dev.setStyleSheet("background-color: #070E1B; color: #00FFFF; padding: 6px; border-radius: 0px; font-family: 'Share Tech Mono', monospace; font-size: 11px; line-height: 1.25; border: 1px solid #142A45;")
        dev_layout.addWidget(self.lbl_pos_dev)
        tab1_layout.addWidget(dev_group)

        # --- [NEW FEATURE: 3D DIVE-UNDER] 3D ACOUSTIC DIVE-UNDER AVOIDANCE ---
        self.dive_under_card = IndustrialCard("AVD-01", "3D ACOUSTIC DIVE-UNDER AVOIDANCE")
        dive_layout = QVBoxLayout(self.dive_under_card)
        dive_layout.setContentsMargins(8, 8, 8, 8)
        dive_layout.setSpacing(6)

        self.btn_toggle_dive_under = IndustrialButton("AUTO 3D DIVE-UNDER OVERRIDE (ACTIVE)", status_mode="active")
        self.btn_toggle_dive_under.setToolTip("Toggle between legacy 2D lateral avoidance and autonomous 3D dive-under obstacle avoidance")
        self.btn_toggle_dive_under.clicked.connect(self.toggle_dive_under_mode)
        dive_layout.addWidget(self.btn_toggle_dive_under)

        self.lbl_dive_under_status = QLabel(
            "Status: CLEAR — Survey Depth 3.0m | Target: 3.00m\n"
            "MODE: 3D AVOIDANCE [IDLE] | 3D FLS: SCANNING CORRIDOR...\n"
            "MBES: 10.0m SEABED | CLR: Safe | TARGET DEPTH: 3.00m"
        )
        self.lbl_dive_under_status.setWordWrap(True)
        self.lbl_dive_under_status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_dive_under_status.setStyleSheet(
            "background-color: #070E1B; color: #10B981; padding: 6px; border-radius: 0px; "
            "font-family: 'Share Tech Mono', monospace; font-size: 10px; line-height: 1.25; border: 1px solid #059669;"
        )
        dive_layout.addWidget(self.lbl_dive_under_status)
        tab1_layout.addWidget(self.dive_under_card)

        # --- 4. SYSTEM TELEMETRY SUMMARY ---
        self.lbl_stats = QLabel("Awaiting live telemetry stream...")
        self.lbl_stats.setWordWrap(True)
        self.lbl_stats.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_stats.setStyleSheet("background-color: #070E1B; color: #64748B; padding: 6px; border-radius: 0px; font-family: 'Share Tech Mono', monospace; font-size: 11px; border: 1px solid #142A45; line-height: 1.25;")
        tab1_layout.addWidget(self.lbl_stats)
        tab1_layout.addStretch(1)
        tab1_scroll.setWidget(tab1_content)
        self.sidebar_tabs.addTab(tab1_scroll, "FLIGHT")

        # ---------------------------------------------------------------------
        # TAB 2: HYDRODYNAMIC DISTURBANCE & BMKG BENCHMARKS
        # ---------------------------------------------------------------------
        tab2_scroll = QScrollArea()
        tab2_scroll.setWidgetResizable(True)
        tab2_scroll.setFrameShape(QFrame.NoFrame)
        tab2_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tab2_scroll.horizontalScrollBar().setEnabled(False)
        tab2_scroll.setStyleSheet("background-color: transparent;")
        tab2_content = QWidget()
        tab2_layout = QVBoxLayout(tab2_content)
        tab2_layout.setContentsMargins(4, 4, 4, 4)
        tab2_layout.setSpacing(6)
        
        curr_group = IndustrialCard("ENV-01", "HYDRODYNAMIC DISTURBANCE")
        curr_layout = QVBoxLayout(curr_group)
        curr_layout.setContentsMargins(8, 8, 8, 8)
        curr_layout.setSpacing(6)

        curr_table = QGridLayout()
        curr_table.setSpacing(6)

        # Headers
        h_dir = QLabel("Axis")
        h_dir.setStyleSheet("color: #00FFFF; font-size: 11px; font-weight: 600; font-family: 'Share Tech Mono', monospace;")
        h_force = QLabel("Force (N)")
        h_force.setStyleSheet("color: #00FFFF; font-size: 11px; font-weight: 600; font-family: 'Share Tech Mono', monospace;")
        h_act = QLabel("Inject")
        h_act.setStyleSheet("color: #00FFFF; font-size: 11px; font-weight: 600; font-family: 'Share Tech Mono', monospace;")
        curr_table.addWidget(h_dir, 0, 0)
        curr_table.addWidget(h_force, 0, 1)
        curr_table.addWidget(h_act, 0, 2)

        # 1. Ahead / Fore (+X)
        l_fore = QLabel("+X Fore:")
        l_fore.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        self.spin_curr_fore = self.create_spinbox(0.0, 150.0, 1.0)
        self.spin_curr_fore.setValue(15.0)
        self.btn_inject_fore = IndustrialButton("+SURGE (+X)", status_mode="default")
        self.btn_inject_fore.clicked.connect(lambda: self.set_current_gui('forward'))
        curr_table.addWidget(l_fore, 1, 0)
        curr_table.addWidget(self.spin_curr_fore, 1, 1)
        curr_table.addWidget(self.btn_inject_fore, 1, 2)

        # 2. Astern / Aft (-X)
        l_aft = QLabel("-X Aft:")
        l_aft.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        self.spin_curr_aft = self.create_spinbox(0.0, 150.0, 1.0)
        self.spin_curr_aft.setValue(15.0)
        self.btn_inject_aft = IndustrialButton("-SURGE (-X)", status_mode="default")
        self.btn_inject_aft.clicked.connect(lambda: self.set_current_gui('backward'))
        curr_table.addWidget(l_aft, 2, 0)
        curr_table.addWidget(self.spin_curr_aft, 2, 1)
        curr_table.addWidget(self.btn_inject_aft, 2, 2)

        # 3. Port / Left (-Y)
        l_port = QLabel("-Y Port:")
        l_port.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        self.spin_curr_port = self.create_spinbox(0.0, 150.0, 1.0)
        self.spin_curr_port.setValue(15.0)
        self.btn_inject_port = IndustrialButton("-SWAY (-Y)", status_mode="default")
        self.btn_inject_port.clicked.connect(lambda: self.set_current_gui('left'))
        curr_table.addWidget(l_port, 3, 0)
        curr_table.addWidget(self.spin_curr_port, 3, 1)
        curr_table.addWidget(self.btn_inject_port, 3, 2)

        # 4. Starboard / Right (+Y)
        l_stbd = QLabel("+Y Stbd:")
        l_stbd.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        self.spin_curr_stbd = self.create_spinbox(0.0, 150.0, 1.0)
        self.spin_curr_stbd.setValue(15.0)
        self.btn_inject_stbd = IndustrialButton("+SWAY (+Y)", status_mode="default")
        self.btn_inject_stbd.clicked.connect(lambda: self.set_current_gui('right'))
        curr_table.addWidget(l_stbd, 4, 0)
        curr_table.addWidget(self.spin_curr_stbd, 4, 1)
        curr_table.addWidget(self.btn_inject_stbd, 4, 2)

        self.spin_curr_force = self.spin_curr_fore
        curr_layout.addLayout(curr_table)

        # Multi-Axis & Stop Actions
        row_actions = QHBoxLayout()
        row_actions.setSpacing(6)
        self.btn_curr_vector = IndustrialButton("INJECT 2D VECTOR", status_mode="default")
        self.btn_curr_vector.clicked.connect(lambda: self.set_current_gui('vector'))
        row_actions.addWidget(self.btn_curr_vector)

        self.btn_curr_stop = IndustrialButton("ZERO DISTURB (0N)", status_mode="default")
        self.btn_curr_stop.clicked.connect(lambda: self.set_current_gui('stop'))
        row_actions.addWidget(self.btn_curr_stop)
        curr_layout.addLayout(row_actions)

        # BMKG PPP Sadeng Maritime Benchmark
        bmkg_box = QVBoxLayout()
        bmkg_box.setSpacing(4)
        
        lbl_sadeng_head = QLabel("BMKG PPP Sadeng Oceanographic Benchmark")
        lbl_sadeng_head.setWordWrap(True)
        lbl_sadeng_head.setStyleSheet("color: #00FFFF; font-size: 11px; font-weight: 600; font-family: 'Share Tech Mono', monospace;")
        bmkg_box.addWidget(lbl_sadeng_head)

        lbl_sadeng_meta = QLabel("Forecast 21-24 Oct 2026 | Dominant Flow W/SW | Wave SWH 1.8-2.5m (Attenuated at Depth)")
        lbl_sadeng_meta.setWordWrap(True)
        lbl_sadeng_meta.setStyleSheet("color: #64748B; font-size: 10px; font-weight: 400; font-family: 'Share Tech Mono', monospace;")
        bmkg_box.addWidget(lbl_sadeng_meta)

        row_sadeng = QHBoxLayout()
        row_sadeng.setSpacing(6)

        self.btn_sadeng_normal = IndustrialButton("SADENG: NORMAL", status_mode="default")
        self.btn_sadeng_normal.setToolTip("BMKG Sadeng Depth 2-5m (20% Attenuation): Current 0.60 kt (0.30 m/s) W-SW | Force Fx=2.0N, Fy=6.0N")
        self.btn_sadeng_normal.clicked.connect(lambda: self.set_sadeng_condition('normal'))
        row_sadeng.addWidget(self.btn_sadeng_normal)

        self.btn_sadeng_rough = IndustrialButton("SADENG: WINDY", status_mode="default")
        self.btn_sadeng_rough.setToolTip("BMKG Sadeng Windy Depth 2-5m: Current 0.80 kt (0.41 m/s) W-SW | Force Fx=5.0N, Fy=13.0N")
        self.btn_sadeng_rough.clicked.connect(lambda: self.set_sadeng_condition('rough'))
        row_sadeng.addWidget(self.btn_sadeng_rough)

        bmkg_box.addLayout(row_sadeng)

        row_sadeng_2 = QHBoxLayout()
        row_sadeng_2.setSpacing(6)

        self.btn_sadeng_storm = IndustrialButton("SADENG: HUJAN", status_mode="default")
        self.btn_sadeng_storm.setToolTip("BMKG Sadeng Hujan & Badai (1.30 kt / 0.67 m/s W-SW | SWH 2.5-4.0m | Fx=9.0N, Fy=22.0N | Rain FX)")
        self.btn_sadeng_storm.clicked.connect(lambda: self.set_sadeng_condition('hujan'))
        row_sadeng_2.addWidget(self.btn_sadeng_storm)

        self.btn_rain_toggle = IndustrialButton("RAIN FX: OFF", status_mode="default")
        self.btn_rain_toggle.setToolTip("Toggle dynamic tropical sea rain particles and atmospheric lighting in Gazebo Sim")
        self.btn_rain_toggle.clicked.connect(self.toggle_rain_fx)
        row_sadeng_2.addWidget(self.btn_rain_toggle)

        bmkg_box.addLayout(row_sadeng_2)
        curr_layout.addLayout(bmkg_box)

        self.lbl_curr_status = QLabel("Current State: Inactive (0 N)")
        self.lbl_curr_status.setAlignment(Qt.AlignCenter)
        self.lbl_curr_status.setWordWrap(True)
        self.lbl_curr_status.setStyleSheet("background-color: #070E1B; padding: 4px; border-radius: 0px; font-weight: 500; color: #00FFFF; font-size: 11px; border: 1px solid #142A45; font-family: 'Share Tech Mono', monospace;")
        curr_layout.addWidget(self.lbl_curr_status)
        tab2_layout.addWidget(curr_group)
        tab2_layout.addStretch(1)
        tab2_scroll.setWidget(tab2_content)
        self.sidebar_tabs.addTab(tab2_scroll, "DISTURB")

        # ---------------------------------------------------------------------
        # TAB 3: 3D STATION-KEEPING PID
        # ---------------------------------------------------------------------
        tab3_scroll = QScrollArea()
        tab3_scroll.setWidgetResizable(True)
        tab3_scroll.setFrameShape(QFrame.NoFrame)
        tab3_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tab3_scroll.horizontalScrollBar().setEnabled(False)
        tab3_scroll.setStyleSheet("background-color: transparent;")
        tab3_content = QWidget()
        tab3_layout = QVBoxLayout(tab3_content)
        tab3_layout.setContentsMargins(4, 4, 4, 4)
        tab3_layout.setSpacing(6)
        
        hold_pid_group = IndustrialCard("PID-01", "3D STATION-KEEPING MATRIX")
        hold_pid_layout = QGridLayout(hold_pid_group)
        hold_pid_layout.setContentsMargins(8, 8, 8, 8)
        hold_pid_layout.setSpacing(6)
        
        # Headers: Axis, Kp, Kd, Ki
        for col_idx, col_title in enumerate(["Axis", "Kp", "Kd", "Ki"]):
            h_lbl = QLabel(f"<b>{col_title}</b>")
            h_lbl.setStyleSheet("color: #00FFFF; font-size: 11px; font-weight: 600; font-family: 'Share Tech Mono', monospace;")
            hold_pid_layout.addWidget(h_lbl, 0, col_idx)
        
        # Surge (Fore/Aft)
        self.spin_kp_surge = self.create_spinbox(0.0, 300.0, 5.0)
        self.spin_kd_surge = self.create_spinbox(0.0, 200.0, 5.0)
        self.spin_ki_surge = self.create_spinbox(0.0, 100.0, 1.0)
        self.spin_kp_surge.setValue(95.0)
        self.spin_kd_surge.setValue(85.0)
        self.spin_ki_surge.setValue(25.0)
        l_surge = QLabel("Surge:")
        l_surge.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        hold_pid_layout.addWidget(l_surge, 1, 0)
        hold_pid_layout.addWidget(self.spin_kp_surge, 1, 1)
        hold_pid_layout.addWidget(self.spin_kd_surge, 1, 2)
        hold_pid_layout.addWidget(self.spin_ki_surge, 1, 3)
        
        # Sway (Port/Starboard)
        self.spin_kp_sway = self.create_spinbox(0.0, 300.0, 5.0)
        self.spin_kd_sway = self.create_spinbox(0.0, 200.0, 5.0)
        self.spin_ki_sway = self.create_spinbox(0.0, 100.0, 1.0)
        self.spin_kp_sway.setValue(115.0)
        self.spin_kd_sway.setValue(95.0)
        self.spin_ki_sway.setValue(30.0)
        l_sway = QLabel("Sway:")
        l_sway.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        hold_pid_layout.addWidget(l_sway, 2, 0)
        hold_pid_layout.addWidget(self.spin_kp_sway, 2, 1)
        hold_pid_layout.addWidget(self.spin_kd_sway, 2, 2)
        hold_pid_layout.addWidget(self.spin_ki_sway, 2, 3)
        
        # Heave (Depth / Vertical)
        self.spin_kp_heave = self.create_spinbox(0.0, 300.0, 5.0)
        self.spin_kd_heave = self.create_spinbox(0.0, 200.0, 5.0)
        self.spin_ki_heave = self.create_spinbox(0.0, 100.0, 1.0)
        self.spin_kp_heave.setValue(85.0)
        self.spin_kd_heave.setValue(55.0)
        self.spin_ki_heave.setValue(25.0)
        l_heave = QLabel("Heave:")
        l_heave.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        hold_pid_layout.addWidget(l_heave, 3, 0)
        hold_pid_layout.addWidget(self.spin_kp_heave, 3, 1)
        hold_pid_layout.addWidget(self.spin_kd_heave, 3, 2)
        hold_pid_layout.addWidget(self.spin_ki_heave, 3, 3)

        # Yaw (Heading)
        self.spin_kp_hold_yaw = self.create_spinbox(0.0, 1500.0, 10.0)
        self.spin_kd_hold_yaw = self.create_spinbox(0.0, 500.0, 5.0)
        self.spin_ki_hold_yaw = self.create_spinbox(0.0, 200.0, 1.0)
        self.spin_kp_hold_yaw.setValue(450.0)
        self.spin_kd_hold_yaw.setValue(180.0)
        self.spin_ki_hold_yaw.setValue(35.0)
        l_hold_yaw = QLabel("Yaw:")
        l_hold_yaw.setStyleSheet("color: #00FFFF; font-weight: 600; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        hold_pid_layout.addWidget(l_hold_yaw, 4, 0)
        hold_pid_layout.addWidget(self.spin_kp_hold_yaw, 4, 1)
        hold_pid_layout.addWidget(self.spin_kd_hold_yaw, 4, 2)
        hold_pid_layout.addWidget(self.spin_ki_hold_yaw, 4, 3)
        
        btn_apply_hold_pid = IndustrialButton("APPLY HOLD GAINS", status_mode="default")
        btn_apply_hold_pid.clicked.connect(self.apply_hold_pid)
        hold_pid_layout.addWidget(btn_apply_hold_pid, 5, 0, 1, 4)

        self.btn_sadeng_hold_tune = IndustrialButton("LOAD SADENG GAINS", status_mode="default")
        self.btn_sadeng_hold_tune.setToolTip("Load reinforced 3D Station-Keeping gains calibrated for Pantai Sadeng swells & currents (Kp=95/115/85/450, Kd=85/95/55/180)")
        self.btn_sadeng_hold_tune.clicked.connect(self.load_sadeng_hold_gains)
        hold_pid_layout.addWidget(self.btn_sadeng_hold_tune, 6, 0, 1, 4)
        
        tab3_layout.addWidget(hold_pid_group)

        antispin_banner = QLabel("Anti-Spin Priority: Heading Lock & Anti-Windup Clamping Active")
        antispin_banner.setAlignment(Qt.AlignCenter)
        antispin_banner.setWordWrap(True)
        antispin_banner.setStyleSheet("background-color: #070E1B; color: #00FFFF; font-size: 11px; font-weight: 500; padding: 4px; border-radius: 0px; border: 1px solid #142A45; font-family: 'Share Tech Mono', monospace;")
        tab3_layout.addWidget(antispin_banner)
        tab3_layout.addStretch(1)
        tab3_scroll.setWidget(tab3_content)
        self.sidebar_tabs.addTab(tab3_scroll, "3D HOLD")

        # ---------------------------------------------------------------------
        # TAB 4: AUTONOMOUS CRUISE PID & PROFILES
        # ---------------------------------------------------------------------
        tab4_scroll = QScrollArea()
        tab4_scroll.setWidgetResizable(True)
        tab4_scroll.setFrameShape(QFrame.NoFrame)
        tab4_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tab4_scroll.horizontalScrollBar().setEnabled(False)
        tab4_scroll.setStyleSheet("background-color: transparent;")
        tab4_content = QWidget()
        tab4_layout = QVBoxLayout(tab4_content)
        tab4_layout.setContentsMargins(4, 4, 4, 4)
        tab4_layout.setSpacing(6)
        
        # --- Heading (Yaw) PID ---
        yaw_group = IndustrialCard("PID-02", "HEADING (YAW) PID")
        yaw_layout = QGridLayout(yaw_group)
        yaw_layout.setContentsMargins(8, 8, 8, 8)
        yaw_layout.setSpacing(6)
        
        self.spin_max_yaw_rate = self.create_spinbox(0.1, 5.0, 0.1)
        self.spin_kp_yaw = self.create_spinbox(0.0, 10.0, 0.1)
        self.spin_kd_yaw = self.create_spinbox(0.0, 10.0, 0.1)
        self.spin_ki_yaw = self.create_spinbox(0.0, 5.0, 0.01)
        
        l_yaw_target = QLabel("Max Rate (rad/s):")
        l_yaw_target.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        yaw_layout.addWidget(l_yaw_target, 0, 0)
        yaw_layout.addWidget(self.spin_max_yaw_rate, 0, 1)
        l_yaw_kp = QLabel("Prop Gain (Kp):")
        l_yaw_kp.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        yaw_layout.addWidget(l_yaw_kp, 1, 0)
        yaw_layout.addWidget(self.spin_kp_yaw, 1, 1)
        l_yaw_kd = QLabel("Deriv Gain (Kd):")
        l_yaw_kd.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        yaw_layout.addWidget(l_yaw_kd, 2, 0)
        yaw_layout.addWidget(self.spin_kd_yaw, 2, 1)
        l_yaw_ki = QLabel("Integ Gain (Ki):")
        l_yaw_ki.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        yaw_layout.addWidget(l_yaw_ki, 3, 0)
        yaw_layout.addWidget(self.spin_ki_yaw, 3, 1)
        
        btn_apply_yaw = IndustrialButton("APPLY HEADING GAINS", status_mode="default")
        btn_apply_yaw.clicked.connect(self.apply_yaw_pid)
        yaw_layout.addWidget(btn_apply_yaw, 4, 0, 1, 2)
        tab4_layout.addWidget(yaw_group)
        
        # --- Depth (Heave) PID ---
        depth_group = IndustrialCard("PID-03", "DEPTH (HEAVE) PID")
        depth_layout = QGridLayout(depth_group)
        depth_layout.setContentsMargins(8, 8, 8, 8)
        depth_layout.setSpacing(6)
        
        self.spin_max_depth_rate = self.create_spinbox(0.1, 2.0, 0.1)
        self.spin_kp_depth = self.create_spinbox(0.0, 10.0, 0.1)
        self.spin_kd_depth = self.create_spinbox(0.0, 10.0, 0.1)
        self.spin_ki_depth = self.create_spinbox(0.0, 5.0, 0.05)
        
        l_depth_target = QLabel("Max Rate (m/s):")
        l_depth_target.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        depth_layout.addWidget(l_depth_target, 0, 0)
        depth_layout.addWidget(self.spin_max_depth_rate, 0, 1)
        l_depth_kp = QLabel("Prop Gain (Kp):")
        l_depth_kp.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        depth_layout.addWidget(l_depth_kp, 1, 0)
        depth_layout.addWidget(self.spin_kp_depth, 1, 1)
        l_depth_kd = QLabel("Deriv Gain (Kd):")
        l_depth_kd.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        depth_layout.addWidget(l_depth_kd, 2, 0)
        depth_layout.addWidget(self.spin_kd_depth, 2, 1)
        l_depth_ki = QLabel("Integ Gain (Ki):")
        l_depth_ki.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        depth_layout.addWidget(l_depth_ki, 3, 0)
        depth_layout.addWidget(self.spin_ki_depth, 3, 1)
        
        btn_apply_depth = IndustrialButton("APPLY DEPTH GAINS", status_mode="default")
        btn_apply_depth.clicked.connect(self.apply_depth_pid)
        depth_layout.addWidget(btn_apply_depth, 4, 0, 1, 2)
        tab4_layout.addWidget(depth_group)
        
        # --- Surge Velocity PID ---
        speed_group = IndustrialCard("PID-04", "SURGE VELOCITY PID")
        speed_layout = QGridLayout(speed_group)
        speed_layout.setContentsMargins(8, 8, 8, 8)
        speed_layout.setSpacing(6)
        
        self.spin_max_speed = self.create_spinbox(0.1, 2.0, 0.05)
        self.spin_max_speed.valueChanged.connect(self.set_cruise_speed_val)
        self.spin_kp_speed = self.create_spinbox(0.0, 10.0, 0.1)
        self.spin_kd_speed = self.create_spinbox(0.0, 10.0, 0.1)
        self.spin_ki_speed = self.create_spinbox(0.0, 5.0, 0.05)
        
        l_spd_target = QLabel("Max Speed (m/s):")
        l_spd_target.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        speed_layout.addWidget(l_spd_target, 0, 0)
        speed_layout.addWidget(self.spin_max_speed, 0, 1)
        l_spd_kp = QLabel("Prop Gain (Kp):")
        l_spd_kp.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        speed_layout.addWidget(l_spd_kp, 1, 0)
        speed_layout.addWidget(self.spin_kp_speed, 1, 1)
        l_spd_kd = QLabel("Deriv Gain (Kd):")
        l_spd_kd.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        speed_layout.addWidget(l_spd_kd, 2, 0)
        speed_layout.addWidget(self.spin_kd_speed, 2, 1)
        l_spd_ki = QLabel("Integ Gain (Ki):")
        l_spd_ki.setStyleSheet("color: #94A3B8; font-weight: 500; font-size: 11px; font-family: 'Share Tech Mono', monospace;")
        speed_layout.addWidget(l_spd_ki, 3, 0)
        speed_layout.addWidget(self.spin_ki_speed, 3, 1)
        
        btn_apply_speed = IndustrialButton("APPLY SURGE GAINS", status_mode="default")
        btn_apply_speed.clicked.connect(self.apply_speed)
        speed_layout.addWidget(btn_apply_speed, 4, 0, 1, 2)
        tab4_layout.addWidget(speed_group)
        
        # --- Optimal PID Presets ---
        preset_group = IndustrialCard("CFG-01", "OPTIMAL PID PROFILES")
        preset_layout = QVBoxLayout(preset_group)
        preset_layout.setContentsMargins(8, 8, 8, 8)
        preset_layout.setSpacing(6)
        
        btn_reset_defaults = IndustrialButton("RESTORE DEFAULTS", status_mode="default")
        btn_reset_defaults.clicked.connect(self.reset_to_optimal_defaults)
        preset_layout.addWidget(btn_reset_defaults)
        
        row_preset_files = QHBoxLayout()
        row_preset_files.setSpacing(6)
        btn_save_preset = IndustrialButton("SAVE PROFILE (.JSON)", status_mode="default")
        btn_save_preset.clicked.connect(self.save_pid_preset_dialog)
        row_preset_files.addWidget(btn_save_preset)
        
        btn_load_preset = IndustrialButton("LOAD PROFILE (.JSON)", status_mode="default")
        btn_load_preset.clicked.connect(self.load_pid_preset_dialog)
        row_preset_files.addWidget(btn_load_preset)
        preset_layout.addLayout(row_preset_files)
        
        tab4_layout.addWidget(preset_group)
        tab4_layout.addStretch(1)
        tab4_scroll.setWidget(tab4_content)
        self.sidebar_tabs.addTab(tab4_scroll, "CRUISE PID")

        left_layout.addWidget(self.sidebar_tabs, 1)
        
        # =====================================================================
        # RIGHT WORKSPACE (REAL-TIME OSCILLOSCOPES & SINGLE 3D TACTICAL SUITE)
        # =====================================================================
        right_widget = QWidget()
        right_panel = QVBoxLayout(right_widget)
        right_panel.setContentsMargins(4, 2, 2, 2)
        right_panel.setSpacing(6)
        self.main_splitter.addWidget(right_widget)
        self.main_splitter.setStretchFactor(0, 0)
        self.main_splitter.setStretchFactor(1, 1)
        self.main_splitter.setSizes([375, 905])
        
        top_bar = QHBoxLayout()
        self.cb_autoscroll = QCheckBox("Auto-Scroll & Lock Horizon (Last 20s)")
        self.cb_autoscroll.setChecked(True)
        self.cb_autoscroll.setStyleSheet("font-size: 11px; font-weight: 600; color: #94A3B8;")
        top_bar.addWidget(self.cb_autoscroll)
        top_bar.addStretch(1)
        right_panel.addLayout(top_bar)
        
        self.tabs = QTabWidget()
        self.tabs.setFont(QFont(UI_FONT_FAMILY, 9, QFont.DemiBold))
        self.tabs.tabBar().setFont(QFont(UI_FONT_FAMILY, 9, QFont.DemiBold))
        right_panel.addWidget(self.tabs)
        
        # ---------------- TAB 1: ATTITUDE & VELOCITY DYNAMICS ----------------
        tab_nav = QWidget()
        layout_nav = QVBoxLayout(tab_nav)
        layout_nav.setContentsMargins(6, 6, 6, 6)
        layout_nav.setSpacing(6)
        
        self.fig_nav, (self.ax_yaw, self.ax_depth, self.ax_speed) = plt.subplots(3, 1, figsize=(7.2, 9.0))
        self.fig_nav.patch.set_facecolor('#0B0F19')
        self.fig_nav.tight_layout(pad=3.2)
        self.canvas_nav = FigureCanvas(self.fig_nav)
        nav_top_bar = QHBoxLayout()
        self.toolbar_nav = NavigationToolbar(self.canvas_nav, self)
        self.restyle_cyber_toolbar(self.toolbar_nav, mode="dark")
        nav_top_bar.addWidget(self.toolbar_nav)
        nav_top_bar.addStretch(1)
        self.btn_export_nav = IndustrialButton("EXPORT ATTITUDE (PNG 300 DPI)", status_mode="default")
        self.btn_export_nav.clicked.connect(self.export_nav_plot)
        nav_top_bar.addWidget(self.btn_export_nav)
        layout_nav.addLayout(nav_top_bar)
        layout_nav.addWidget(self.canvas_nav)
        
        for ax in (self.ax_yaw, self.ax_depth, self.ax_speed):
            ax.set_facecolor('#070E1B')
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.spines['left'].set_color('#142A45')
            ax.spines['left'].set_linewidth(1.0)
            ax.spines['bottom'].set_color('#142A45')
            ax.spines['bottom'].set_linewidth(1.0)
            ax.tick_params(colors='#94A3B8', labelsize=8.5)
            ax.grid(True, linestyle='--', color='#142A45', linewidth=0.7, alpha=0.55)

        # Curves Yaw (Heading) - Biru actual, Unified Light Slate target
        self.line_yaw, = self.ax_yaw.plot([], [], color='#00FFFF', linewidth=2.0, label='Actual Heading ψ(t)')
        self.line_des_yaw, = self.ax_yaw.plot([], [], color='#CBD5E1', linestyle='--', linewidth=1.6, label='Target Heading ψ_d(t)')
        self.ax_yaw.set_title("CH-01: HEADING DYNAMICS & SETPOINT TRACKING (0-360°)", fontsize=9.5, fontweight='bold', color='#00FFFF', loc='left')
        self.ax_yaw.set_ylabel("Heading (°)", fontsize=8.5, color='#94A3B8')
        leg_yaw = self.ax_yaw.legend(loc='upper right', fontsize=8.0, facecolor='#070E1B', edgecolor='#142A45')
        for t in leg_yaw.get_texts(): t.set_color('#00FFFF')
        self.ax_yaw.set_ylim(-10, 370)
        self.fill_yaw = None
        
        # Curves Depth (Heave) - Ijo actual, Unified Light Slate target
        self.line_depth, = self.ax_depth.plot([], [], color='#10B981', linewidth=2.0, label='Actual Depth z(t)')
        self.line_des_depth, = self.ax_depth.plot([], [], color='#CBD5E1', linestyle='--', linewidth=1.6, label='Target Depth z_d(t)')
        self.ax_depth.set_title("CH-02: DEPTH REGULATION & HEAVE DYNAMICS (Z-AXIS)", fontsize=9.5, fontweight='bold', color='#00FFFF', loc='left')
        self.ax_depth.set_ylabel("Depth (m)", fontsize=8.5, color='#94A3B8')
        leg_depth = self.ax_depth.legend(loc='upper right', fontsize=8.0, facecolor='#070E1B', edgecolor='#142A45')
        for t in leg_depth.get_texts(): t.set_color('#00FFFF')
        self.fill_depth = None
        
        # Curves Speed (Surge Velocity) - Oren actual, Unified Light Slate target
        self.line_speed, = self.ax_speed.plot([], [], color='#F59E0B', linewidth=2.0, label='Actual Velocity u(t)')
        self.line_des_speed, = self.ax_speed.plot([], [], color='#CBD5E1', linestyle='--', linewidth=1.6, label='Target Velocity u_d(t)')
        self.ax_speed.set_title("CH-03: SURGE VELOCITY & SPEED RESPONSE (m/s)", fontsize=9.5, fontweight='bold', color='#00FFFF', loc='left')
        self.ax_speed.set_ylabel("Velocity (m/s)", fontsize=8.5, color='#94A3B8')
        self.ax_speed.set_xlabel("Time (s)", fontsize=8.5, color='#94A3B8')
        leg_speed = self.ax_speed.legend(loc='upper right', fontsize=8.0, facecolor='#070E1B', edgecolor='#142A45')
        for t in leg_speed.get_texts(): t.set_color('#00FFFF')
        self.fill_speed = None
        
        self.tabs.addTab(tab_nav, "CH-01: ATTITUDE & VELOCITY")
        
        # ---------------- TAB 2: 2D TRAJECTORY & 3D POSITION DEVIATION ----------------
        tab_pos = QWidget()
        layout_pos = QVBoxLayout(tab_pos)
        layout_pos.setContentsMargins(6, 6, 6, 6)
        layout_pos.setSpacing(6)
        
        # Position & CTE Banner
        self.lbl_traj_status = QLabel("Current Pose: X=0.00m, Y=0.00m, Depth=0.00m | Cross-Track Error (CTE): 0.0 cm")
        self.lbl_traj_status.setStyleSheet("""
            background-color: #070E1B;
            color: #00FFFF;
            font-weight: 500;
            padding: 6px 10px;
            border-radius: 0px;
            font-family: 'Share Tech Mono', monospace;
            font-size: 11px;
            border: 1px solid #142A45;
        """)
        layout_pos.addWidget(self.lbl_traj_status)
        
        self.fig_pos, (self.ax_traj, self.ax_dev) = plt.subplots(2, 1, figsize=(7.2, 8.5))
        self.fig_pos.patch.set_facecolor('#0B0F19')
        self.fig_pos.tight_layout(pad=3.0)
        self.canvas_pos = FigureCanvas(self.fig_pos)
        pos_top_bar = QHBoxLayout()
        self.toolbar_pos = NavigationToolbar(self.canvas_pos, self)
        self.restyle_cyber_toolbar(self.toolbar_pos, mode="dark")
        pos_top_bar.addWidget(self.toolbar_pos)
        pos_top_bar.addStretch(1)
        self.btn_export_pos = IndustrialButton("EXPORT 2D TRACK (PNG 300 DPI)", status_mode="default")
        self.btn_export_pos.clicked.connect(self.export_pos_plot)
        pos_top_bar.addWidget(self.btn_export_pos)
        layout_pos.addLayout(pos_top_bar)
        layout_pos.addWidget(self.canvas_pos)
        
        for ax in (self.ax_traj, self.ax_dev):
            ax.set_facecolor('#070E1B')
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.spines['left'].set_color('#142A45')
            ax.spines['left'].set_linewidth(1.0)
            ax.spines['bottom'].set_color('#142A45')
            ax.spines['bottom'].set_linewidth(1.0)
            ax.tick_params(colors='#94A3B8', labelsize=8.5)
            ax.grid(True, linestyle='--', color='#142A45', linewidth=0.7, alpha=0.55)

        # 2D Trajectory - Biru Track, Ijo Robot, Slate Datum
        self.line_traj, = self.ax_traj.plot([], [], color='#00FFFF', linewidth=2.0, label='ROV Track History')
        self.point_origin, = self.ax_traj.plot([0], [0], color='#CBD5E1', marker='D', markersize=7, markeredgecolor='#94A3B8', markeredgewidth=1.2, label='Datum Reference (0, 0)')
        self.point_robot, = self.ax_traj.plot([], [], color='#10B981', marker='o', markersize=8, markeredgecolor='#00FFFF', markeredgewidth=1.5, label='Current ROV Pose')
        self.ax_traj.set_title("CH-02A: GEOREFERENCED 2D ENU TRAJECTORY (EAST X vs NORTH Y)", fontsize=9.5, fontweight='bold', color='#E2E8F0', loc='left')
        self.ax_traj.set_xlabel("East X (m)", fontsize=8.5, color='#94A3B8')
        self.ax_traj.set_ylabel("North Y (m)", fontsize=8.5, color='#94A3B8')
        leg_traj = self.ax_traj.legend(loc='upper right', fontsize=8.0, facecolor='#070E1B', edgecolor='#142A45')
        for t in leg_traj.get_texts(): t.set_color('#00FFFF')
        self.ax_traj.set_xlim(-5, 25)
        self.ax_traj.set_ylim(-15, 15)
        
        # Range Rings radiating from datum (0, 0)
        import matplotlib.patches as mpatches
        for r_m in [5.0, 10.0, 15.0, 20.0]:
            ring = mpatches.Circle((0, 0), r_m, color='#142A45', fill=False, linestyle=':', linewidth=0.8, alpha=0.5)
            self.ax_traj.add_patch(ring)
            self.ax_traj.text(r_m * 0.707, r_m * 0.707, f"{int(r_m)}m", color='#94A3B8', fontsize=7.5, alpha=0.8, ha='center', va='center')
        
        self.ax_traj.axhline(0, color='#142A45', linestyle=':', linewidth=0.8, alpha=0.5)
        self.ax_traj.axvline(0, color='#142A45', linestyle=':', linewidth=0.8, alpha=0.5)
        
        # Subplot 2: 3D Station-Keeping Error
        self.ax_dev.axhspan(-5.0, 5.0, color='#10B981', alpha=0.12, label='±5 cm Hold Envelope')
        self.line_dx, = self.ax_dev.plot([], [], color='#00FFFF', linewidth=1.8, label='ΔX Surge Error (Fore/Aft)')
        self.line_dy, = self.ax_dev.plot([], [], color='#F59E0B', linestyle='-', linewidth=1.8, label='ΔY Sway Error (Stbd/Port)')
        self.line_dz, = self.ax_dev.plot([], [], color='#10B981', linestyle='-', linewidth=1.8, label='ΔZ Heave Error (Down/Up)')
        self.ax_dev.axhline(0, color='#CBD5E1', linestyle='--', linewidth=1.2, label='Zero Error Reference')
        self.ax_dev.set_title("3D Station-Keeping Position Error (cm)", fontsize=9.5, fontweight='bold', color='#00FFFF', loc='left')
        self.ax_dev.set_xlabel("Time (s)", fontsize=8.5, color='#94A3B8')
        self.ax_dev.set_ylabel("Error (cm)", fontsize=8.5, color='#94A3B8')
        leg_dev = self.ax_dev.legend(loc='upper right', fontsize=8.0, facecolor='#070E1B', edgecolor='#142A45')
        for t in leg_dev.get_texts(): t.set_color('#00FFFF')
        self.ax_dev.set_ylim(-30, 30)
        
        self.tabs.addTab(tab_pos, "CH-02: ENU TRACK & 3D HOLD")

        # ---------------- TAB 3: STEP TEST TRANSIENT ANALYSIS ----------------
        tab_analysis = QWidget()
        layout_analysis = QVBoxLayout(tab_analysis)
        layout_analysis.setContentsMargins(6, 6, 6, 6)
        layout_analysis.setSpacing(6)
        
        test_box = IndustrialCard("TST-01", "TRANSIENT STEP & DISTURBANCE SUITE")
        test_layout = QVBoxLayout(test_box)
        test_layout.setContentsMargins(8, 8, 8, 8)
        test_layout.setSpacing(6)
        
        self.lbl_test_status = QLabel("Test Status: Idle (Ready for execution)")
        self.lbl_test_status.setAlignment(Qt.AlignCenter)
        self.lbl_test_status.setStyleSheet(
            "background-color: #070E1B; color: #00FFFF; font-weight: 500; padding: 6px; border-radius: 0px; font-size: 11px; border: 1px solid #142A45; font-family: 'Share Tech Mono', monospace;"
        )
        test_layout.addWidget(self.lbl_test_status)
        
        btn_test_row = QHBoxLayout()
        btn_test_row.setSpacing(6)
        
        self.btn_test_yaw = IndustrialButton("Step Heading (+45°)", status_mode="default")
        self.btn_test_yaw.clicked.connect(lambda: self.start_step_test('yaw'))
        btn_test_row.addWidget(self.btn_test_yaw)
        
        self.btn_test_depth = IndustrialButton("Step Depth (+1.0 m)", status_mode="default")
        self.btn_test_depth.clicked.connect(lambda: self.start_step_test('depth'))
        btn_test_row.addWidget(self.btn_test_depth)
        
        self.btn_test_dist = IndustrialButton("Current Pulse (+25 N)", status_mode="default")
        self.btn_test_dist.clicked.connect(lambda: self.start_step_test('disturbance'))
        btn_test_row.addWidget(self.btn_test_dist)
        
        self.btn_test_stop = IndustrialButton("Abort / Reset Test", status_mode="crimson")
        self.btn_test_stop.clicked.connect(self.stop_step_test)
        btn_test_row.addWidget(self.btn_test_stop)
        
        test_layout.addLayout(btn_test_row)
        layout_analysis.addWidget(test_box)
        
        # 2. 4 Core KPI Cards (Modern Blue Sci-Fi Metric Cards)
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(6)
        
        def make_kpi_card(title, initial_val):
            frame = ChamferedMetricCard(chamfer=6.0)
            is_light = getattr(self, 'current_theme', 'dark') == 'light'
            frame.set_theme(getattr(self, 'current_theme', 'dark'))
            title_col = "#4B5563" if is_light else "#94A3B8"
            text_color = "#111827" if is_light else "#00FFFF"
            l = QVBoxLayout(frame)
            l.setContentsMargins(6, 4, 6, 4)
            l.setSpacing(2)
            t_lbl = QLabel(title)
            t_lbl.setStyleSheet(f"font-size: 10px; font-weight: 600; color: {title_col}; font-family: 'Share Tech Mono', monospace;")
            t_lbl.setAlignment(Qt.AlignCenter)
            v_lbl = QLabel(initial_val)
            v_lbl.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {text_color}; font-family: 'Share Tech Mono', monospace;")
            v_lbl.setAlignment(Qt.AlignCenter)
            l.addWidget(t_lbl)
            l.addWidget(v_lbl)
            return frame, v_lbl
            
        self.card_tr, self.lbl_kpi_tr = make_kpi_card("Rise Time (tr 10-90%)", "-- s")
        self.card_ts, self.lbl_kpi_ts = make_kpi_card("Settling Time (ts ±2%)", "-- s")
        self.card_mp, self.lbl_kpi_mp = make_kpi_card("Max Overshoot (Mp)", "-- %")
        self.card_ess, self.lbl_kpi_ess = make_kpi_card("Steady-State Error (ess)", "--")
        
        kpi_grid.addWidget(self.card_tr, 0, 0)
        kpi_grid.addWidget(self.card_ts, 0, 1)
        kpi_grid.addWidget(self.card_mp, 0, 2)
        kpi_grid.addWidget(self.card_ess, 0, 3)
        layout_analysis.addLayout(kpi_grid)
        
        # 3. Canvas Plot Step Response (Single Clean Large Plot)
        self.fig_test, self.ax_test_step = plt.subplots(1, 1, figsize=(7.2, 5.2))
        self.fig_test.patch.set_facecolor('#0B0F19')
        self.fig_test.tight_layout(pad=2.8)
        self.canvas_test = FigureCanvas(self.fig_test)
        self.toolbar_test = NavigationToolbar(self.canvas_test, self)
        self.restyle_cyber_toolbar(self.toolbar_test, mode="dark")
        layout_analysis.addWidget(self.toolbar_test)
        layout_analysis.addWidget(self.canvas_test)
        
        self.ax_test_step.set_facecolor('#070E1B')
        self.ax_test_step.spines['top'].set_visible(False)
        self.ax_test_step.spines['right'].set_visible(False)
        self.ax_test_step.spines['left'].set_color('#142A45')
        self.ax_test_step.spines['left'].set_linewidth(1.0)
        self.ax_test_step.spines['bottom'].set_color('#142A45')
        self.ax_test_step.spines['bottom'].set_linewidth(1.0)
        self.ax_test_step.tick_params(colors='#94A3B8', labelsize=8.5)
        self.ax_test_step.grid(True, linestyle='--', color='#142A45', linewidth=0.7, alpha=0.55)
        
        self.line_test_actual, = self.ax_test_step.plot([], [], color='#00FFFF', linewidth=2.0, label='Closed-Loop Response y(t)')
        self.line_test_target, = self.ax_test_step.plot([], [], color='#CBD5E1', linestyle='--', linewidth=1.6, label='Step Setpoint Reference r(t)')
        self.ax_test_step.set_title("Closed-Loop Transient Step Response Oscilloscope", fontsize=9.5, fontweight='bold', color='#00FFFF', loc='left')
        self.ax_test_step.set_xlabel("Test Duration (s)", fontsize=8.5, color='#94A3B8')
        self.ax_test_step.set_ylabel("Magnitude", fontsize=8.5, color='#94A3B8')
        leg_test = self.ax_test_step.legend(loc='upper right', fontsize=8.0, facecolor='#070E1B', edgecolor='#142A45')
        for t in leg_test.get_texts(): t.set_color('#00FFFF')
        
        # 4. Export & Save Toolbar
        export_layout = QHBoxLayout()
        self.btn_export_csv = IndustrialButton("EXPORT MATLAB (.MAT / .CSV)", status_mode="default")
        self.btn_export_csv.clicked.connect(self.export_data_matlab_csv)
        export_layout.addWidget(self.btn_export_csv)
        
        self.btn_export_plot = IndustrialButton("EXPORT TRANSIENT PLOT (PNG 300 DPI)", status_mode="default")
        self.btn_export_plot.clicked.connect(self.export_test_plot)
        export_layout.addWidget(self.btn_export_plot)

        self.btn_export_all = IndustrialButton("EXPORT ALL PLOTS (BATCH)", status_mode="default")
        self.btn_export_all.clicked.connect(self.export_all_plots)
        export_layout.addWidget(self.btn_export_all)
        
        self.lbl_export_status = QLabel("Data logs saved to folder logs/control_tests/")
        self.lbl_export_status.setStyleSheet("font-size: 11px; color: #94A3B8; font-weight: 500; font-family: 'Share Tech Mono', monospace;")
        export_layout.addWidget(self.lbl_export_status)
        layout_analysis.addLayout(export_layout)
        
        self.tabs.addTab(tab_analysis, "CH-03: STEP & DISTURBANCE")

        # ---------------- TAB 4: MULTI-MODE TACTICAL SUITE (PMARINE / RVIZ SONAR / 3D TWIN) ----------------
        tab_tactical = QWidget()
        layout_tactical = QVBoxLayout(tab_tactical)
        layout_tactical.setContentsMargins(4, 4, 4, 4)
        layout_tactical.setSpacing(2)
        self.tactical_tab_viewport = TacticalViewportWidget(tab_tactical, is_compact=False)
        self.tactical_tab_viewport.pmarine_canvas.gotoRequested.connect(self._on_map_goto_requested)
        layout_tactical.addWidget(self.tactical_tab_viewport, 1)
        self.tabs.addTab(tab_tactical, "CH-04: TACTICAL & 3D TWIN")

        self.tabs.currentChanged.connect(lambda idx: self.update_plots())
        self.apply_theme("dark")


    def update_control_mode(self, mode_str):
        """Callback saat menerima notifikasi dari /control/mode"""
        self.update_mode_ui(mode_str)

    def update_mode_ui(self, raw_mode_str):
        """Displays active status across 4 primary control modes and highlights active button."""
        self.current_control_mode = raw_mode_str
        mode_upper = str(raw_mode_str).upper().strip()
        if 'HOLD' in mode_upper or '3D' in mode_upper:
            display_mode = "Station Keep (3D Hold)"
            active_btn = getattr(self, 'btn_mode_hold', None)
        elif 'FAST' in mode_upper:
            display_mode = "Waypoint Tracking (Fast)"
            active_btn = getattr(self, 'btn_mode_fast', None)
        elif any(k in mode_upper for k in ('PRESISI', 'PRECIS', 'AUTO')):
            display_mode = "Waypoint Tracking (Precision)"
            active_btn = getattr(self, 'btn_mode_prec', None)
        else:
            display_mode = "Manual Pilot"
            active_btn = getattr(self, 'btn_mode_manual', None)

        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        badge_bg = "#E5E7EB" if is_light else "#070E1B"
        badge_border = "#D1D5DB" if is_light else "#142A45"
        badge_color = "#111827" if is_light else "#00FFFF"

        self.lbl_current_mode.setText(f"Active Mode: {display_mode.upper()}")
        self.lbl_current_mode.setStyleSheet(
            f"background-color: {badge_bg}; color: {badge_color}; padding: 4px 8px; border-radius: 0px; "
            f"font-weight: 600; font-size: 11px; font-family: 'Share Tech Mono', monospace; border: 1px solid {badge_border};"
        )

        mode_buttons = [
            getattr(self, 'btn_mode_hold', None),
            getattr(self, 'btn_mode_prec', None),
            getattr(self, 'btn_mode_fast', None),
            getattr(self, 'btn_mode_manual', None),
        ]
        for btn in mode_buttons:
            if btn is not None:
                btn.status_mode = 'active' if btn == active_btn else 'default'
                if hasattr(btn, 'set_theme'):
                    btn.set_theme(getattr(self, 'current_theme', 'dark'))
                else:
                    btn.update()

        return display_mode

    def set_rov_mode(self, mode_name):
        """Publish control mode change to ROV via ROS 2"""
        print(f"\n[PID TUNER] >>> USER INPUT: Switch Mode -> {mode_name}\n")
        self.update_mode_ui(mode_name)
        if 'HOLD' in mode_name.upper():
            self.reset_reference_point()
        if hasattr(self, 'ros_thread'):
            self.ros_thread.set_mode(mode_name)

    def arm_motors(self):
        """Publish ARM command to ROV thrusters via ROS 2"""
        print("[PID TUNER] Sending ARM thrusters command...")
        self.ros_thread.set_arm(True)

    def disarm_motors(self):
        """Publish DISARM command to ROV thrusters via ROS 2"""
        print("[PID TUNER] Sending DISARM thrusters command...")
        self.ros_thread.set_arm(False)

    def select_controller_architecture(self, arch_name: str, broadcast: bool = True):
        """Switch active closed-loop control law between PID, LQRI (18-State), and FF_LQRI."""
        norm = str(arch_name).upper().strip()
        if norm not in ('PID', 'LQRI', 'FF_LQRI'):
            norm = 'PID'
        self.active_controller_type = norm
        mapping = [
            (getattr(self, 'btn_arch_pid', None), 'PID'),
            (getattr(self, 'btn_arch_lqri', None), 'LQRI'),
            (getattr(self, 'btn_arch_ff_lqri', None), 'FF_LQRI'),
        ]
        for btn, key in mapping:
            if btn is not None:
                btn.status_mode = 'active' if key == norm else 'default'
                btn.set_theme(getattr(self, 'current_theme', 'dark'))
        if broadcast and hasattr(self, 'ros_thread') and self.ros_thread:
            self.ros_thread.set_controller_type(norm)

    def _on_map_goto_requested(self, mx: float, my: float):
        """Handle interactive right-click GoTo Waypoint on PMarineCanvas."""
        if hasattr(self, 'ros_thread') and self.ros_thread:
            self.ros_thread.set_hold_setpoint(mx, my, -max(2.0, self.cur_depth))
            self.set_rov_mode('HOLD')

    def update_state(self, state_data):
        """Callback for mavros/state"""
        self.last_state_rx_time = time.time()
        is_armed = state_data.get('armed', False)
        self.set_armed_ui(is_armed)

    def set_armed_ui(self, is_armed):
        """Update arm/disarm status badge, Industrial buttons, and 3D thruster states"""
        self.is_armed = is_armed
        self.motors_armed = is_armed
        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        if is_armed:
            self.lbl_motor_status.setText("Thrusters Armed (Online)")
            bg = "#DCFCE7" if is_light else "#052E16"
            border = "#16A34A" if is_light else "#15803D"
            col = "#166534" if is_light else "#4ADE80"
            self.lbl_motor_status.setStyleSheet(
                f"background-color: {bg}; color: {col}; padding: 4px 8px; border-radius: 0px; font-weight: 600; font-size: 11px; font-family: 'Share Tech Mono', monospace; border: 1px solid {border};"
            )
            self.btn_arm.setEnabled(False)
            self.btn_arm.status_mode = "default"
            self.btn_disarm.setEnabled(True)
            self.btn_disarm.status_mode = "crimson"
        else:
            self.lbl_motor_status.setText("Thrusters Disarmed (Safe)")
            bg = "#FEE2E2" if is_light else "#450A0A"
            border = "#DC2626" if is_light else "#B91C1C"
            col = "#991B1B" if is_light else "#F87171"
            self.lbl_motor_status.setStyleSheet(
                f"background-color: {bg}; color: {col}; padding: 4px 8px; border-radius: 0px; font-weight: 600; font-size: 11px; font-family: 'Share Tech Mono', monospace; border: 1px solid {border};"
            )
            self.btn_arm.setEnabled(True)
            self.btn_arm.status_mode = "emerald"
            self.btn_disarm.setEnabled(False)
            self.btn_disarm.status_mode = "default"

        if hasattr(self.btn_arm, 'set_theme'):
            self.btn_arm.set_theme(getattr(self, 'current_theme', 'dark'))
        else:
            self.btn_arm.update()
        if hasattr(self.btn_disarm, 'set_theme'):
            self.btn_disarm.set_theme(getattr(self, 'current_theme', 'dark'))
        else:
            self.btn_disarm.update()

        # Update Tactical Viewport Visuals
        spd = getattr(self, 'cur_speed', 0.0)
        is_moving = abs(spd) > 0.05
        if hasattr(self, 'mantra_3d_card'):
            self.mantra_3d_card.set_thruster_state(self.is_armed, is_moving, spd)
        if hasattr(self, 'tactical_tab_viewport'):
            self.tactical_tab_viewport.set_thruster_state(self.is_armed, is_moving, spd)

    # [NEW FEATURE: 3D DIVE-UNDER] Modular Mode Toggle & Telemetry UI Updater
    def toggle_dive_under_mode(self):
        self.is_dive_under_enabled = not getattr(self, 'is_dive_under_enabled', True)
        if hasattr(self, 'ros_thread') and self.ros_thread:
            self.ros_thread.set_dive_under(self.is_dive_under_enabled)
        self.update_dive_under_ui(self.is_dive_under_enabled)

    def update_dive_under_ui(self, enabled: bool, status: str = "IDLE", clearance: float = 0.0, target_depth: float = 2.0, obs_name: str = ""):
        self.is_dive_under_enabled = enabled
        if hasattr(self, 'btn_toggle_dive_under'):
            if enabled:
                self.btn_toggle_dive_under.setText("AUTO 3D DIVE-UNDER OVERRIDE (ACTIVE)")
                self.btn_toggle_dive_under.status_mode = "active"
            else:
                self.btn_toggle_dive_under.setText("3D DIVE-UNDER: DISABLED (2D HORIZ)")
                self.btn_toggle_dive_under.status_mode = "default"
            if hasattr(self.btn_toggle_dive_under, 'set_theme'):
                self.btn_toggle_dive_under.set_theme(getattr(self, 'current_theme', 'dark'))
            else:
                self.btn_toggle_dive_under.update()

        if hasattr(self, 'lbl_dive_under_status'):
            if enabled:
                clr_str = f"{clearance:.1f}m" if clearance > 0 else "4.5m (Safe)"
                obs_str = f"DET: {obs_name}" if obs_name else "SCANNING CORRIDOR..."
                if status == 'OVER_PASS':
                    st_headline = f"Status: OVER-PASS ACTIVE — Safely cruising ABOVE {obs_name or 'obstacle'} (+{clearance:.2f}m)"
                    border_col = "#06B6D4"
                    text_col = "#38BDF8"
                elif status in ('DIVING', 'UNDER_PASS_DIVING', 'PASSING_UNDER', 'UNDER_PASS'):
                    st_headline = f"Status: DIVE-UNDER ENGAGED — Plunging below {obs_name or 'obstacle'}!"
                    border_col = "#22C55E"
                    text_col = "#4ADE80"
                elif status == 'RECOVERING':
                    st_headline = "Status: DIVE-UNDER CLEAR — Ascending to Survey Depth 3.0m"
                    border_col = "#06B6D4"
                    text_col = "#38BDF8"
                elif status == 'LATERAL_BYPASS':
                    st_headline = f"Status: LATERAL BYPASS ACTIVE — Swerving around {obs_name or 'obstacle'}"
                    border_col = "#F59E0B"
                    text_col = "#FBBF24"
                else:
                    st_headline = "Status: CLEAR — Survey Depth 3.0m | Target: 3.00m"
                    border_col = "#059669"
                    text_col = "#10B981"

                txt = (
                    f"{st_headline}\n"
                    f"MODE: 3D AVOIDANCE [{status}] | 3D FLS: {obs_str}\n"
                    f"MBES: 10.0m SEABED | CLR: {clr_str} | TARGET DEPTH: {target_depth:.2f}m"
                )
                self.lbl_dive_under_status.setStyleSheet(
                    f"background-color: #070E1B; color: {text_col}; padding: 6px; border-radius: 0px; "
                    f"font-family: 'Share Tech Mono', monospace; font-size: 10px; line-height: 1.25; border: 1px solid {border_col};"
                )
            else:
                txt = (
                    "Status: 2D HORIZONTAL SWERVE ACTIVE (Standard Mode)\n"
                    "3D FLS  : STANDBY (FOV 90°x40°, 16m Lookahead)\n"
                    "MBES    : 8.00m SEABED | CLEARANCE: --"
                )
                self.lbl_dive_under_status.setStyleSheet(
                    "background-color: #070E1B; color: #64748B; padding: 6px; border-radius: 0px; "
                    "font-family: 'Share Tech Mono', monospace; font-size: 10px; line-height: 1.25; border: 1px solid #142A45;"
                )
            self.lbl_dive_under_status.setText(txt)

    def create_spinbox(self, min_val, max_val, step):
        sb = QDoubleSpinBox()
        sb.setRange(min_val, max_val)
        sb.setSingleStep(step)
        sb.setDecimals(2)
        sb.setButtonSymbols(QDoubleSpinBox.UpDownArrows)
        return sb

    def set_current_gui(self, direction, force_override=None):
        """Inject hydrodynamic disturbance force into Gazebo Sim via subprocess"""
        base_dir = os.path.dirname(os.path.abspath(__file__))
        script_path = os.path.join(base_dir, "scripts", "set_current.py")
        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        
        if direction == 'stop':
            self.lbl_curr_status.setText("Current State: Inactive (0 N)")
            bg = "#F9FAFB" if is_light else "#070E1B"
            border = "#D1D5DB" if is_light else "#142A45"
            col = "#4B5563" if is_light else "#64748B"
            self.lbl_curr_status.setStyleSheet(f"background-color: {bg}; color: {col}; padding: 4px 8px; border-radius: 0px; font-weight: 500; font-size: 11px; border: 1px solid {border}; font-family: 'Share Tech Mono', monospace;")
            if hasattr(self, 'btn_rain_toggle'):
                self._rain_active = False
                self.btn_rain_toggle.setText("RAIN FX: OFF")
                self.btn_rain_toggle.set_status("default")
            _spawn_reaped([sys.executable, script_path, "--stop"])
            return

        if direction == 'forward':
            force = force_override if force_override is not None else (self.spin_curr_fore.value() if hasattr(self, 'spin_curr_fore') else 15.0)
            desc = f"Active: Ahead (+X = {force:.1f} N)"
            cmd = [sys.executable, script_path, "--direction", "forward", "--force", str(force)]
        elif direction == 'backward':
            force = force_override if force_override is not None else (self.spin_curr_aft.value() if hasattr(self, 'spin_curr_aft') else 15.0)
            desc = f"Active: Astern (-X = {force:.1f} N)"
            cmd = [sys.executable, script_path, "--direction", "backward", "--force", str(force)]
        elif direction == 'left':
            force = force_override if force_override is not None else (self.spin_curr_port.value() if hasattr(self, 'spin_curr_port') else 15.0)
            desc = f"Active: Port (-Y = {force:.1f} N)"
            cmd = [sys.executable, script_path, "--direction", "left", "--force", str(force)]
        elif direction == 'right':
            force = force_override if force_override is not None else (self.spin_curr_stbd.value() if hasattr(self, 'spin_curr_stbd') else 15.0)
            desc = f"Active: Starboard (+Y = {force:.1f} N)"
            cmd = [sys.executable, script_path, "--direction", "right", "--force", str(force)]
        elif direction == 'vector':
            fx = (self.spin_curr_fore.value() if hasattr(self, 'spin_curr_fore') else 0.0) - (self.spin_curr_aft.value() if hasattr(self, 'spin_curr_aft') else 0.0)
            fy = (self.spin_curr_stbd.value() if hasattr(self, 'spin_curr_stbd') else 0.0) - (self.spin_curr_port.value() if hasattr(self, 'spin_curr_port') else 0.0)
            desc = f"Active 2D Vector: Fx={fx:+.1f} N, Fy={fy:+.1f} N"
            cmd = [sys.executable, script_path, "--fx", str(fx), "--fy", str(fy)]
        else:
            return

        self.lbl_curr_status.setText(f"Current State: {desc}")
        bg = "#F3F4F6" if is_light else "#070E1B"
        border = "#D1D5DB" if is_light else "#142A45"
        col = "#111827" if is_light else "#00FFFF"
        self.lbl_curr_status.setStyleSheet(f"background-color: {bg}; color: {col}; padding: 4px 8px; border-radius: 0px; font-weight: 600; font-size: 11px; border: 1px solid {border}; font-family: 'Share Tech Mono', monospace;")
        _spawn_reaped(cmd)

    def set_sadeng_condition(self, condition):
        """
        Injects BMKG Maritim hydrodynamic parameters adjusted for subsea operating depth (2-5m)
        using oceanographic Airy wave and boundary layer attenuation formulas:
        Condition 'normal': Kedalaman 2-5m: Arus 0.60 kt (0.30 m/s) W-SW, SWH 1.1m -> Fx=2.0N, Fy=6.0N.
        Condition 'rough' : Kedalaman 2-5m: Arus 0.80 kt (0.41 m/s) W-SW, SWH 1.5m -> Fx=5.0N, Fy=13.0N.
        """
        base_dir = os.path.dirname(os.path.abspath(__file__))
        script_path = os.path.join(base_dir, "scripts", "set_current.py")
        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        bg = "#F3F4F6" if is_light else "#070E1B"
        border = "#D1D5DB" if is_light else "#142A45"
        col = "#111827" if is_light else "#00FFFF"
        if condition == 'normal':
            cmd = [sys.executable, script_path, "--sadeng-normal"]
            desc = "Sadeng Biasa (2-5m): Arus 0.60 kt W-SW | SWH 1.1m | Fx=2.0N, Fy=6.0N"
            self.lbl_curr_status.setText(f"Current State: {desc}")
            self.lbl_curr_status.setStyleSheet(f"background-color: {bg}; color: {col}; padding: 4px 8px; border-radius: 0px; font-weight: 600; font-size: 11px; border: 1px solid {border}; font-family: 'Share Tech Mono', monospace;")
            if hasattr(self, 'btn_rain_toggle'):
                self._rain_active = False
                self.btn_rain_toggle.setText("RAIN FX: OFF")
                self.btn_rain_toggle.set_status("default")
            _spawn_reaped(cmd)
            self.load_sadeng_hold_gains()
        elif condition in ('rough', 'berangin'):
            cmd = [sys.executable, script_path, "--sadeng-berangin"]
            desc = "Sadeng Berangin (2-5m): Arus 0.80 kt W-SW | SWH 1.5m | Fx=5.0N, Fy=13.0N"
            self.lbl_curr_status.setText(f"Current State: {desc}")
            self.lbl_curr_status.setStyleSheet(f"background-color: {bg}; color: {col}; padding: 4px 8px; border-radius: 0px; font-weight: 600; font-size: 11px; border: 1px solid {border}; font-family: 'Share Tech Mono', monospace;")
            if hasattr(self, 'btn_rain_toggle'):
                self._rain_active = False
                self.btn_rain_toggle.setText("RAIN FX: OFF")
                self.btn_rain_toggle.set_status("default")
            _spawn_reaped(cmd)
            self.play_alarm_sound()
            self.load_sadeng_hold_gains()
        elif condition in ('storm', 'hujan', 'badai'):
            cmd = [sys.executable, script_path, "--sadeng-hujan"]
            desc = "Sadeng Hujan & Badai (2-5m): Arus 1.30 kt W-SW | SWH 2.5-4.0m | Fx=9.0N, Fy=22.0N | Rain FX"
            self.lbl_curr_status.setText(f"Current State: {desc}")
            self.lbl_curr_status.setStyleSheet(f"background-color: {bg}; color: {col}; padding: 4px 8px; border-radius: 0px; font-weight: 600; font-size: 11px; border: 1px solid {border}; font-family: 'Share Tech Mono', monospace;")
            if hasattr(self, 'btn_rain_toggle'):
                self._rain_active = True
                self.btn_rain_toggle.setText("RAIN FX: ON")
                self.btn_rain_toggle.set_status("active")
            _spawn_reaped(cmd)
            self.play_alarm_sound()
            self.load_sadeng_hold_gains()

    def toggle_rain_fx(self):
        """Toggle dynamic tropical sea rain particles and atmospheric lighting in Gazebo Sim"""
        base_dir = os.path.dirname(os.path.abspath(__file__))
        script_path = os.path.join(base_dir, "scripts", "set_current.py")
        self._rain_active = not getattr(self, '_rain_active', False)
        flag = "--rain-on" if self._rain_active else "--rain-off"
        cmd = [sys.executable, script_path, flag]
        _spawn_reaped(cmd)
        if hasattr(self, 'btn_rain_toggle'):
            if self._rain_active:
                self.btn_rain_toggle.setText("RAIN FX: ON")
                self.btn_rain_toggle.set_status("active")
            else:
                self.btn_rain_toggle.setText("RAIN FX: OFF")
                self.btn_rain_toggle.set_status("default")

    def load_sadeng_hold_gains(self):
        """
        Loads reinforced 3D Station-Keeping PID gains calibrated specifically for Pantai Sadeng
        ocean currents and Indian Ocean swells to ensure zero steady-state drift and zero spinning in Mode HOLD.
        """
        self.spin_kp_surge.setValue(95.0)
        self.spin_kd_surge.setValue(85.0)
        self.spin_ki_surge.setValue(25.0)
        self.spin_kp_sway.setValue(115.0)
        self.spin_kd_sway.setValue(95.0)
        self.spin_ki_sway.setValue(30.0)
        self.spin_kp_heave.setValue(85.0)
        self.spin_kd_heave.setValue(55.0)
        self.spin_ki_heave.setValue(25.0)
        if hasattr(self, 'spin_kp_hold_yaw'):
            self.spin_kp_hold_yaw.setValue(450.0)
            self.spin_kd_hold_yaw.setValue(180.0)
            self.spin_ki_hold_yaw.setValue(35.0)
        self.apply_hold_pid()

        # Autonomous Navigation Robust Gains for Cross-Current / Wind / Rain Rejection
        if hasattr(self, 'spin_kp_speed'):
            self.spin_kp_speed.setValue(1.10)
            self.spin_ki_speed.setValue(0.55)
            self.spin_kd_speed.setValue(0.15)
            self.apply_speed()
        if hasattr(self, 'spin_kp_yaw'):
            self.spin_kp_yaw.setValue(1.65)
            self.spin_ki_yaw.setValue(0.12)
            self.spin_kd_yaw.setValue(0.35)
            self.apply_yaw_pid()
        if hasattr(self, 'spin_kp_depth'):
            self.spin_kp_depth.setValue(1.25)
            self.spin_ki_depth.setValue(0.20)
            self.spin_kd_depth.setValue(0.45)
            self.apply_depth_pid()

        # Reinforce active sway trimming parameters in ros2_moos_bridge natively (zero subprocesses)
        if hasattr(self, 'ros_thread') and self.ros_thread:
            self.ros_thread.set_remote_params('/ros2_moos_bridge', {
                'kp_sway': 0.75,
                'ki_sway': 0.35,
                'kd_sway': 0.25,
                'max_sway_speed': 0.75,
            })

        self.lbl_stats.setText("⚓ Pantai Sadeng Rugged Hold & Auto Gains Deployed")
        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        bg = "#F9FAFB" if is_light else "#070E1B"
        border = "#D1D5DB" if is_light else "#142A45"
        col = "#111827" if is_light else "#00FFFF"
        self.lbl_stats.setStyleSheet(f"background-color: {bg}; color: {col}; padding: 6px; border-radius: 0px; font-weight: 500; font-size: 11px; border: 1px solid {border}; font-family: 'Share Tech Mono', monospace;")

    def reset_reference_point(self):
        """Zero 3D position deviation reference immediately to current ROV coordinate"""
        self.ref_x = self.cur_x
        self.ref_y = self.cur_y
        self.ref_depth = self.cur_depth

        if hasattr(self, 'ros_thread'):
            self.ros_thread.set_hold_setpoint(self.cur_x, self.cur_y, -self.cur_depth)
        
        if hasattr(self, 'raw_x') and len(self.raw_x) > 0:
            self.dx_cm = collections.deque([(x - self.ref_x) * 100.0 for x in self.raw_x], maxlen=self.max_points)
            self.dy_cm = collections.deque([(y - self.ref_y) * 100.0 for y in self.raw_y], maxlen=self.max_points)
            self.dz_cm = collections.deque([(z - self.ref_depth) * 100.0 for z in self.raw_depth], maxlen=self.max_points)
        else:
            self.dx_cm.clear()
            self.dy_cm.clear()
            self.dz_cm.clear()
            
        self.lbl_pos_dev.setText(
            f"Datum (0,0,0) : ({self.ref_x:.2f}, {self.ref_y:.2f}, {self.ref_depth:.2f}) m\n"
            f"ΔX Surge (Fore/Aft) :   +0.0 cm [0.0]\n"
            f"ΔY Sway (Port/Stbd) :   +0.0 cm [0.0]\n"
            f"ΔZ Heave (Down/Up)  :   +0.0 cm [0.0]\n"
            f"Total 3D Deviation  :    0.0 cm"
        )
        
        self.btn_reset_ref.setText("CALIBRATED: 0 CM")
        self.btn_reset_ref.status_mode = 'active'
        self.btn_reset_ref.update()
        QTimer.singleShot(1500, self.restore_reset_btn)
        
        self.update_plots()
        self.canvas_pos.draw()

    def restore_reset_btn(self):
        self.btn_reset_ref.setText("Zero Relative Datum")
        self.btn_reset_ref.status_mode = 'default'
        self.btn_reset_ref.update()

    def return_to_origin(self):
        """Teleport ROV back to Gazebo spawn origin (0, 0, -2)"""
        print("[PID TUNER] Resetting ROV to initial spawn origin (0, 0, -2)...")
        base_dir = os.path.dirname(os.path.abspath(__file__))
        script_path = os.path.join(base_dir, "scripts", "reset_rov.py")
        
        def run_reset():
            subprocess.run([sys.executable, script_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
        threading.Thread(target=run_reset, daemon=True).start()
        
        if hasattr(self, 'ros_thread'):
            self.ros_thread.set_hold_setpoint(0.0, 0.0, -2.0)
            
        self.cur_x = 0.0
        self.cur_y = 0.0
        self.cur_depth = 2.0
        self.ref_x = 0.0
        self.ref_y = 0.0
        self.ref_depth = 2.0
        self.dx_cm.clear()
        self.dy_cm.clear()
        self.dz_cm.clear()
        self.raw_x.clear()
        self.raw_y.clear()
        self.raw_depth.clear()
        self.lbl_curr_status.setText("Current State: Inactive (0 N)")
        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        bg = "#F9FAFB" if is_light else "#070E1B"
        border = "#D1D5DB" if is_light else "#142A45"
        col = "#4B5563" if is_light else "#64748B"
        self.lbl_curr_status.setStyleSheet(f"background-color: {bg}; color: {col}; padding: 4px 8px; border-radius: 0px; font-weight: 500; font-size: 11px; border: 1px solid {border}; font-family: 'Share Tech Mono', monospace;")
        
        self.btn_return_origin.setText("RESET COMPLETE")
        self.btn_return_origin.status_mode = 'active'
        self.btn_return_origin.update()
        QTimer.singleShot(2000, self.restore_return_btn)

    def restore_return_btn(self):
        self.btn_return_origin.setText("Reset to Spawn")
        self.btn_return_origin.status_mode = 'default'
        self.btn_return_origin.update()

    def fetch_params_worker(self):
        """Fetch live ROS 2 parameters via native GetParameters RPC (zero shell subprocesses)."""
        time.sleep(0.4)
        if not hasattr(self, 'ros_thread') or self.ros_thread is None:
            return
        params = {}
        try:
            bridge_names = [
                "kp_yaw", "kd_yaw", "ki_yaw", "kp_depth", "kd_depth", "ki_depth",
                "max_speed", "max_yaw_rate", "max_depth_rate", "kp_speed", "kd_speed", "ki_speed",
            ]
            if self.ros_thread.bridge_get_param_client.wait_for_service(timeout_sec=1.5):
                req = GetParameters.Request()
                req.names = bridge_names
                fut = self.ros_thread.bridge_get_param_client.call_async(req)
                t0 = time.time()
                while not fut.done() and (time.time() - t0) < 1.5:
                    time.sleep(0.05)
                if fut.done() and fut.result() is not None:
                    for name, val in zip(bridge_names, fut.result().values):
                        if val.type == ParameterType.PARAMETER_DOUBLE:
                            params[name] = float(val.double_value)

            arb_names = [
                "kp_surge", "kd_surge", "ki_surge", "kp_sway", "kd_sway", "ki_sway",
                "kp_heave", "kd_heave", "ki_heave", "kp_yaw", "kd_yaw", "ki_yaw",
            ]
            if self.ros_thread.arbiter_get_param_client.wait_for_service(timeout_sec=1.5):
                req2 = GetParameters.Request()
                req2.names = arb_names
                fut2 = self.ros_thread.arbiter_get_param_client.call_async(req2)
                t0 = time.time()
                while not fut2.done() and (time.time() - t0) < 1.5:
                    time.sleep(0.05)
                if fut2.done() and fut2.result() is not None:
                    for name, val in zip(arb_names, fut2.result().values):
                        if val.type == ParameterType.PARAMETER_DOUBLE:
                            params["arb_" + name] = float(val.double_value)
        except Exception:
            pass
        if params:
            self.params_fetched_signal.emit(params)

    def on_params_fetched(self, p):
        if 'kp_yaw' in p and p['kp_yaw'] > 0: self.spin_kp_yaw.setValue(p['kp_yaw'])
        if 'kd_yaw' in p and p['kd_yaw'] > 0: self.spin_kd_yaw.setValue(p['kd_yaw'])
        if 'ki_yaw' in p and p['ki_yaw'] > 0: self.spin_ki_yaw.setValue(p['ki_yaw'])
        if 'kp_depth' in p and p['kp_depth'] > 0: self.spin_kp_depth.setValue(p['kp_depth'])
        if 'kd_depth' in p and p['kd_depth'] > 0: self.spin_kd_depth.setValue(p['kd_depth'])
        if 'ki_depth' in p and p['ki_depth'] > 0: self.spin_ki_depth.setValue(p['ki_depth'])
        if 'max_speed' in p and p['max_speed'] > 0:
            self.spin_max_speed.setValue(p['max_speed'])
            if hasattr(self, 'spin_flight_speed'):
                self.spin_flight_speed.setValue(p['max_speed'])
        if 'max_yaw_rate' in p and p['max_yaw_rate'] > 0: self.spin_max_yaw_rate.setValue(p['max_yaw_rate'])
        if 'max_depth_rate' in p and p['max_depth_rate'] > 0: self.spin_max_depth_rate.setValue(p['max_depth_rate'])
        if 'kp_speed' in p: self.spin_kp_speed.setValue(p['kp_speed'])
        if 'kd_speed' in p: self.spin_kd_speed.setValue(p['kd_speed'])
        if 'ki_speed' in p: self.spin_ki_speed.setValue(p['ki_speed'])
        
        # 3D Hold PID Params
        if 'arb_kp_surge' in p and p['arb_kp_surge'] > 0: self.spin_kp_surge.setValue(p['arb_kp_surge'])
        if 'arb_kd_surge' in p and p['arb_kd_surge'] > 0: self.spin_kd_surge.setValue(p['arb_kd_surge'])
        if 'arb_ki_surge' in p and p['arb_ki_surge'] > 0: self.spin_ki_surge.setValue(p['arb_ki_surge'])
        if 'arb_kp_sway' in p and p['arb_kp_sway'] > 0: self.spin_kp_sway.setValue(p['arb_kp_sway'])
        if 'arb_kd_sway' in p and p['arb_kd_sway'] > 0: self.spin_kd_sway.setValue(p['arb_kd_sway'])
        if 'arb_ki_sway' in p and p['arb_ki_sway'] > 0: self.spin_ki_sway.setValue(p['arb_ki_sway'])
        if 'arb_kp_heave' in p and p['arb_kp_heave'] > 0: self.spin_kp_heave.setValue(p['arb_kp_heave'])
        if 'arb_kd_heave' in p and p['arb_kd_heave'] > 0: self.spin_kd_heave.setValue(p['arb_kd_heave'])
        if 'arb_ki_heave' in p and p['arb_ki_heave'] > 0: self.spin_ki_heave.setValue(p['arb_ki_heave'])
        if hasattr(self, 'spin_kp_hold_yaw') and 'arb_kp_yaw' in p and p['arb_kp_yaw'] > 0:
            self.spin_kp_hold_yaw.setValue(p['arb_kp_yaw'])
        if hasattr(self, 'spin_kd_hold_yaw') and 'arb_kd_yaw' in p and p['arb_kd_yaw'] > 0:
            self.spin_kd_hold_yaw.setValue(p['arb_kd_yaw'])
        if hasattr(self, 'spin_ki_hold_yaw') and 'arb_ki_yaw' in p and p['arb_ki_yaw'] > 0:
            self.spin_ki_hold_yaw.setValue(p['arb_ki_yaw'])

    def apply_hold_pid(self):
        kp_s = self.spin_kp_surge.value()
        kd_s = self.spin_kd_surge.value()
        ki_s = self.spin_ki_surge.value()
        kp_sw = self.spin_kp_sway.value()
        kd_sw = self.spin_kd_sway.value()
        ki_sw = self.spin_ki_sway.value()
        kp_h = self.spin_kp_heave.value()
        kd_h = self.spin_kd_heave.value()
        ki_h = self.spin_ki_heave.value()
        kp_y = self.spin_kp_hold_yaw.value() if hasattr(self, 'spin_kp_hold_yaw') else 450.0
        kd_y = self.spin_kd_hold_yaw.value() if hasattr(self, 'spin_kd_hold_yaw') else 180.0
        ki_y = self.spin_ki_hold_yaw.value() if hasattr(self, 'spin_ki_hold_yaw') else 35.0
        if hasattr(self, 'ros_thread') and self.ros_thread:
            self.ros_thread.set_remote_params('/control_arbiter', {
                'kp_surge': kp_s, 'kd_surge': kd_s, 'ki_surge': ki_s,
                'kp_sway': kp_sw, 'kd_sway': kd_sw, 'ki_sway': ki_sw,
                'kp_heave': kp_h, 'kd_heave': kd_h, 'ki_heave': ki_h,
                'kp_yaw': kp_y, 'kd_yaw': kd_y, 'ki_yaw': ki_y,
            })
        print(f"[CONTROL SYSTEM] Updated 3D HOLD PID: Surge({kp_s}/{kd_s}/{ki_s}), Sway({kp_sw}/{kd_sw}/{ki_sw}), Heave({kp_h}/{kd_h}/{ki_h}), Yaw({kp_y}/{kd_y}/{ki_y})")

    def apply_yaw_pid(self):
        kp = self.spin_kp_yaw.value()
        kd = self.spin_kd_yaw.value()
        ki = self.spin_ki_yaw.value()
        max_rate = self.spin_max_yaw_rate.value()
        if hasattr(self, 'ros_thread') and self.ros_thread:
            self.ros_thread.set_remote_params('/ros2_moos_bridge', {
                'kp_yaw': kp, 'kd_yaw': kd, 'ki_yaw': ki, 'max_yaw_rate': max_rate,
            })
        print(f"[CONTROL SYSTEM] Updated YAW PID: Kp={kp}, Kd={kd}, Ki={ki}, MaxRate={max_rate}")
        
    def apply_depth_pid(self):
        kp = self.spin_kp_depth.value()
        kd = self.spin_kd_depth.value()
        ki = self.spin_ki_depth.value()
        max_depth = self.spin_max_depth_rate.value()
        if hasattr(self, 'ros_thread') and self.ros_thread:
            self.ros_thread.set_remote_params('/ros2_moos_bridge', {
                'kp_depth': kp, 'kd_depth': kd, 'ki_depth': ki, 'max_depth_rate': max_depth,
            })
        print(f"[CONTROL SYSTEM] Updated DEPTH PID: Kp={kp}, Kd={kd}, Ki={ki}, MaxRate={max_depth}")

    def _flush_debounced_speed(self):
        val = getattr(self, '_pending_speed_val', None)
        if val is not None and hasattr(self, 'ros_thread') and self.ros_thread:
            self.ros_thread.set_target_speed(val)
            self.ros_thread.set_remote_params('/ros2_moos_bridge', {'max_speed': val})

    def set_cruise_speed_val(self, val):
        val = max(0.15, min(2.0, float(val)))
        if hasattr(self, 'spin_flight_speed') and abs(self.spin_flight_speed.value() - val) > 0.005:
            self.spin_flight_speed.blockSignals(True)
            self.spin_flight_speed.setValue(val)
            self.spin_flight_speed.blockSignals(False)
        if hasattr(self, 'spin_max_speed') and abs(self.spin_max_speed.value() - val) > 0.005:
            self.spin_max_speed.blockSignals(True)
            self.spin_max_speed.setValue(val)
            self.spin_max_speed.blockSignals(False)
        self._pending_speed_val = val
        if hasattr(self, '_speed_debounce_timer'):
            self._speed_debounce_timer.start(180)

        spd_buttons = [
            (getattr(self, 'btn_spd_slow', None), 0.40),
            (getattr(self, 'btn_spd_std', None), 0.65),
            (getattr(self, 'btn_spd_fast', None), 0.85),
            (getattr(self, 'btn_spd_max', None), 1.20),
        ]
        for btn, preset in spd_buttons:
            if btn is not None:
                btn.status_mode = 'active' if abs(val - preset) < 0.01 else 'default'
                if hasattr(btn, 'set_theme'):
                    btn.set_theme(getattr(self, 'current_theme', 'dark'))
                else:
                    btn.update()

    def apply_speed(self):
        speed = self.spin_max_speed.value()
        self.set_cruise_speed_val(speed)
        kp_s = self.spin_kp_speed.value()
        kd_s = self.spin_kd_speed.value()
        ki_s = self.spin_ki_speed.value()
        if hasattr(self, 'ros_thread') and self.ros_thread:
            self.ros_thread.set_remote_params('/ros2_moos_bridge', {
                'max_speed': speed, 'kp_speed': kp_s, 'kd_speed': kd_s, 'ki_speed': ki_s,
            })
        print(f"[CONTROL SYSTEM] Updated SPEED PID: Max={speed:.2f} m/s, Kp={kp_s}, Kd={kd_s}, Ki={ki_s}")

    def reset_to_optimal_defaults(self):
        """Mengembalikan seluruh parameter kendali ke nilai baseline optimal yang teruji."""
        # Yaw PID
        self.spin_max_yaw_rate.setValue(1.2)
        self.spin_kp_yaw.setValue(0.95)
        self.spin_kd_yaw.setValue(0.55)
        self.spin_ki_yaw.setValue(0.0)
        self.apply_yaw_pid()
        
        # Depth PID
        self.spin_max_depth_rate.setValue(0.3)
        self.spin_kp_depth.setValue(0.7)
        self.spin_kd_depth.setValue(0.25)
        self.spin_ki_depth.setValue(0.0)
        self.apply_depth_pid()
        
        # Speed PID
        self.spin_max_speed.setValue(0.80)
        self.spin_kp_speed.setValue(0.85)
        self.spin_kd_speed.setValue(0.10)
        self.spin_ki_speed.setValue(0.45)
        self.apply_speed()

        # 3D Station-Keeping Defaults Calibrated for Pantai Sadeng Currents (Anti-Spinning Ready)
        self.spin_kp_surge.setValue(95.0)
        self.spin_kd_surge.setValue(85.0)
        self.spin_ki_surge.setValue(25.0)
        self.spin_kp_sway.setValue(115.0)
        self.spin_kd_sway.setValue(95.0)
        self.spin_ki_sway.setValue(30.0)
        self.spin_kp_heave.setValue(85.0)
        self.spin_kd_heave.setValue(55.0)
        self.spin_ki_heave.setValue(25.0)
        if hasattr(self, 'spin_kp_hold_yaw'):
            self.spin_kp_hold_yaw.setValue(450.0)
            self.spin_kd_hold_yaw.setValue(180.0)
            self.spin_ki_hold_yaw.setValue(35.0)
        self.apply_hold_pid()
        
        self.lbl_stats.setText("Parameters Restored to Optimal Baseline Defaults (Pantai Sadeng Ready)")
        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        bg = "#F9FAFB" if is_light else "#070E1B"
        border = "#D1D5DB" if is_light else "#142A45"
        col = "#111827" if is_light else "#00FFFF"
        self.lbl_stats.setStyleSheet(f"background-color: {bg}; color: {col}; padding: 6px; border-radius: 0px; font-weight: 500; font-size: 11px; border: 1px solid {border}; font-family: 'Share Tech Mono', monospace;")
        print("[PID TUNER] Successfully reset all PID gains to optimal defaults.")

    def save_pid_preset_dialog(self):
        """Save full active PID controller configuration to JSON profile file."""
        preset = {
            'timestamp': datetime.now().isoformat(),
            'yaw': {
                'kp': self.spin_kp_yaw.value(),
                'kd': self.spin_kd_yaw.value(),
                'ki': self.spin_ki_yaw.value(),
                'max_rate': self.spin_max_yaw_rate.value(),
            },
            'depth': {
                'kp': self.spin_kp_depth.value(),
                'kd': self.spin_kd_depth.value(),
                'ki': self.spin_ki_depth.value(),
                'max_rate': self.spin_max_depth_rate.value(),
            },
            'speed': {
                'kp': self.spin_kp_speed.value(),
                'kd': self.spin_kd_speed.value(),
                'ki': self.spin_ki_speed.value(),
                'max_speed': self.spin_max_speed.value(),
            },
            'hold_3d': {
                'kp_surge': self.spin_kp_surge.value(),
                'kd_surge': self.spin_kd_surge.value(),
                'ki_surge': self.spin_ki_surge.value(),
                'kp_sway': self.spin_kp_sway.value(),
                'kd_sway': self.spin_kd_sway.value(),
                'ki_sway': self.spin_ki_sway.value(),
                'kp_heave': self.spin_kp_heave.value(),
                'kd_heave': self.spin_kd_heave.value(),
                'ki_heave': self.spin_ki_heave.value(),
                'kp_yaw': self.spin_kp_hold_yaw.value() if hasattr(self, 'spin_kp_hold_yaw') else 450.0,
                'kd_yaw': self.spin_kd_hold_yaw.value() if hasattr(self, 'spin_kd_hold_yaw') else 180.0,
                'ki_yaw': self.spin_ki_hold_yaw.value() if hasattr(self, 'spin_ki_hold_yaw') else 35.0,
            }
        }
        default_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config', 'pid_preset_optimal.json')
        os.makedirs(os.path.dirname(default_path), exist_ok=True)
        try:
            with open(default_path, 'w') as f:
                json.dump(preset, f, indent=2)
            self.lbl_stats.setText(f"Preset Profile Saved to {os.path.basename(default_path)}")
            is_light = getattr(self, 'current_theme', 'dark') == 'light'
            bg = "#F9FAFB" if is_light else "#070E1B"
            border = "#D1D5DB" if is_light else "#142A45"
            col = "#111827" if is_light else "#00FFFF"
            self.lbl_stats.setStyleSheet(f"background-color: {bg}; color: {col}; padding: 6px; border-radius: 0px; font-weight: 500; font-size: 11px; border: 1px solid {border}; font-family: 'Share Tech Mono', monospace;")
            print(f"[PID TUNER] Saved PID preset to {default_path}")
        except Exception as e:
            self.lbl_stats.setText(f"Failed to Save Preset: {e}")

    def load_pid_preset_dialog(self):
        """Load and apply PID controller configuration from JSON profile file."""
        default_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config', 'pid_preset_optimal.json')
        if not os.path.exists(default_path):
            self.lbl_stats.setText("Preset Profile File Not Found.")
            return
        try:
            with open(default_path, 'r') as f:
                p = json.load(f)
            if 'yaw' in p:
                self.spin_kp_yaw.setValue(p['yaw'].get('kp', 0.95))
                self.spin_kd_yaw.setValue(p['yaw'].get('kd', 0.55))
                self.spin_ki_yaw.setValue(p['yaw'].get('ki', 0.0))
                self.spin_max_yaw_rate.setValue(p['yaw'].get('max_rate', 1.2))
                self.apply_yaw_pid()
            if 'depth' in p:
                self.spin_kp_depth.setValue(p['depth'].get('kp', 0.7))
                self.spin_kd_depth.setValue(p['depth'].get('kd', 0.25))
                self.spin_ki_depth.setValue(p['depth'].get('ki', 0.0))
                self.spin_max_depth_rate.setValue(p['depth'].get('max_rate', 0.3))
                self.apply_depth_pid()
            if 'speed' in p:
                self.spin_kp_speed.setValue(p['speed'].get('kp', 0.85))
                self.spin_kd_speed.setValue(p['speed'].get('kd', 0.10))
                self.spin_ki_speed.setValue(p['speed'].get('ki', 0.45))
                self.spin_max_speed.setValue(p['speed'].get('max_speed', 0.80))
                self.apply_speed()
            if 'hold_3d' in p:
                self.spin_kp_surge.setValue(p['hold_3d'].get('kp_surge', 95.0))
                self.spin_kd_surge.setValue(p['hold_3d'].get('kd_surge', 85.0))
                self.spin_ki_surge.setValue(p['hold_3d'].get('ki_surge', 25.0))
                self.spin_kp_sway.setValue(p['hold_3d'].get('kp_sway', 115.0))
                self.spin_kd_sway.setValue(p['hold_3d'].get('kd_sway', 95.0))
                self.spin_ki_sway.setValue(p['hold_3d'].get('ki_sway', 30.0))
                self.spin_kp_heave.setValue(p['hold_3d'].get('kp_heave', 85.0))
                self.spin_kd_heave.setValue(p['hold_3d'].get('kd_heave', 55.0))
                self.spin_ki_heave.setValue(p['hold_3d'].get('ki_heave', 25.0))
                if hasattr(self, 'spin_kp_hold_yaw'):
                    self.spin_kp_hold_yaw.setValue(p['hold_3d'].get('kp_yaw', 450.0))
                    self.spin_kd_hold_yaw.setValue(p['hold_3d'].get('kd_yaw', 180.0))
                    self.spin_ki_hold_yaw.setValue(p['hold_3d'].get('ki_yaw', 35.0))
                self.apply_hold_pid()
            self.lbl_stats.setText("PID Preset Successfully Loaded & Applied")
            is_light = getattr(self, 'current_theme', 'dark') == 'light'
            bg = "#F9FAFB" if is_light else "#070E1B"
            border = "#D1D5DB" if is_light else "#142A45"
            col = "#111827" if is_light else "#00FFFF"
            self.lbl_stats.setStyleSheet(f"background-color: {bg}; color: {col}; padding: 6px; border-radius: 0px; font-weight: 500; font-size: 11px; border: 1px solid {border}; font-family: 'Share Tech Mono', monospace;")
            print("[PID TUNER] Loaded and applied PID preset.")
        except Exception as e:
            self.lbl_stats.setText(f"Failed to Load Preset: {e}")

    def start_step_test(self, test_type):
        """Memicu pengujian respon langkah (Step Response) otomatis untuk analisis kendali."""
        self.step_test_active = True
        self.step_test_type = test_type
        self.step_test_t0 = None
        self.step_times.clear()
        self.step_actuals.clear()
        self.step_targets.clear()
        self.step_errors.clear()
        
        if hasattr(self, 'step_fill') and self.step_fill is not None:
            try:
                self.step_fill.remove()
            except Exception:
                pass
            self.step_fill = None

        if hasattr(self, 'settling_band') and self.settling_band is not None:
            try:
                self.settling_band.remove()
            except Exception:
                pass
            self.settling_band = None
        
        # Pindah tab langsung ke Tab 3 agar pengguna langsung melihat respons transien
        self.tabs.setCurrentIndex(2)
        
        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        status_bg = "#F3F4F6" if is_light else "#070E1B"
        status_border = "#D1D5DB" if is_light else "#142A45"
        status_col = "#111827" if is_light else "#00FFFF"

        if test_type == 'yaw':
            self.step_test_duration = 15.0
            self.step_baseline_val = self.cur_heading
            target_deg = (self.cur_heading + 45.0) % 360.0
            self.step_target_val = target_deg
            self.ros_thread.set_target_heading(target_deg)
            self.lbl_test_status.setText(f"Step Test Yaw (+45°): Setpoint={target_deg:.1f}° | Logging Dynamics...")
            self.lbl_test_status.setStyleSheet(f"background-color: {status_bg}; color: {status_col}; font-weight: 600; padding: 6px 10px; border-radius: 0px; font-size: 11px; border: 1px solid {status_border}; font-family: 'Share Tech Mono', monospace;")
            
        elif test_type == 'depth':
            self.step_test_duration = 15.0
            self.step_baseline_val = self.cur_depth
            target_d = max(0.5, self.cur_depth + 1.0)
            self.step_target_val = target_d
            self.ros_thread.set_target_depth(target_d)
            self.lbl_test_status.setText(f"Step Test Depth (+1.0m): Setpoint={target_d:.2f}m | Logging Dynamics...")
            self.lbl_test_status.setStyleSheet(f"background-color: {status_bg}; color: {status_col}; font-weight: 600; padding: 6px 10px; border-radius: 0px; font-size: 11px; border: 1px solid {status_border}; font-family: 'Share Tech Mono', monospace;")
            
        elif test_type == 'disturbance':
            self.step_test_duration = 12.0
            self.step_baseline_val = 0.0
            self.step_target_val = 0.0
            def pulse_current():
                script = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts', 'set_current.py')
                subprocess.run([sys.executable, script, '--fy', '25.0'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(3.0)
                subprocess.run([sys.executable, script, '--stop'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            threading.Thread(target=pulse_current, daemon=True).start()
            self.lbl_test_status.setText("Disturbance Rejection Test: Lateral Pulse +25N (3.0s) | Measuring Recovery...")
            self.lbl_test_status.setStyleSheet(f"background-color: {status_bg}; color: {status_col}; font-weight: 600; padding: 6px 10px; border-radius: 0px; font-size: 11px; border: 1px solid {status_border}; font-family: 'Share Tech Mono', monospace;")
            
        self.lbl_kpi_tr.setText("Acquiring...")
        self.lbl_kpi_ts.setText("Acquiring...")
        self.lbl_kpi_mp.setText("Acquiring...")
        self.lbl_kpi_ess.setText("Acquiring...")

    def stop_step_test(self):
        """Immediately abort step test and clear current forces asynchronously."""
        self.step_test_active = False
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts', 'set_current.py')
        threading.Thread(
            target=lambda: subprocess.run([sys.executable, script, '--stop'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL),
            daemon=True,
        ).start()
        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        bg = "#F8FAFC" if is_light else "#111827"
        border = "#CBD5E1" if is_light else "#283548"
        col = "#475569" if is_light else "#94A3B8"
        self.lbl_test_status.setText("Test Execution: Idle (Aborted / Inactive)")
        self.lbl_test_status.setStyleSheet(f"background-color: {bg}; color: {col}; font-weight: 500; padding: 6px 10px; border-radius: 3px; font-size: 11px; border: 1px solid {border}; font-family: 'JetBrains Mono', monospace;")

    def finish_step_test(self):
        """Calculates complete transient metrics: Rise Time, Settling Time, Overshoot, Steady-State Error."""
        self.step_test_active = False
        if len(self.step_times) < 5:
            self.lbl_test_status.setText("Test Completed (Insufficient Sample Data)")
            return
            
        times = np.array(self.step_times)
        actuals = np.array(self.step_actuals)
        targets = np.array(self.step_targets)
        errors = np.array(self.step_errors)
        
        y0 = self.step_baseline_val
        r = targets[-1]
        delta_step = abs(r - y0)
        if delta_step < 1e-4:
            delta_step = 1.0
            
        # 1. Steady-State Error (ess) pada 15% durasi terakhir
        n_tail = max(2, int(len(errors) * 0.15))
        ess = float(np.mean(np.abs(errors[-n_tail:])))
        
        # 2. Maximum Overshoot (Mp), Rise Time (tr), Settling Time (ts)
        if self.step_test_type == 'disturbance':
            max_dev = float(np.max(np.abs(actuals)))
            mp = (max_dev / 25.0) * 100.0
            tr_str = f"Max {max_dev:.1f} cm"
            ts_str = "--"
            recov_idx = np.where((times > 3.0) & (np.abs(actuals) < 2.0))[0]
            if len(recov_idx) > 0:
                t_recov = times[recov_idx[0]] - 3.0
                ts_str = f"{t_recov:.2f} s"
            ts_2_str = ts_str
            ts_5_str = "--"
        else:
            if r >= y0:
                peak_val = float(np.max(actuals))
                overshoot = peak_val - r
            else:
                peak_val = float(np.min(actuals))
                overshoot = r - peak_val
                
            mp = max(0.0, (overshoot / delta_step) * 100.0) if delta_step > 0.01 else 0.0
            
            # Rise Time (tr): 10% -> 90%
            val_10 = y0 + 0.10 * (r - y0)
            val_90 = y0 + 0.90 * (r - y0)
            idx_10 = None
            idx_90 = None
            for i, val in enumerate(actuals):
                if idx_10 is None and ((r >= y0 and val >= val_10) or (r < y0 and val <= val_10)):
                    idx_10 = i
                if idx_90 is None and ((r >= y0 and val >= val_90) or (r < y0 and val <= val_90)):
                    idx_90 = i
                    break
                    
            if idx_10 is not None and idx_90 is not None and idx_90 >= idx_10:
                tr = times[idx_90] - times[idx_10]
                tr_str = f"{tr:.2f} s"
            else:
                tr_str = "> 15 s"
                
            # Settling Time (ts): Toleransi ±2% & ±5%
            band_2 = 0.02 * delta_step if delta_step > 0.1 else 0.05
            band_5 = 0.05 * delta_step if delta_step > 0.1 else 0.08
            
            outside_2 = np.where(np.abs(actuals - r) > band_2)[0]
            if len(outside_2) == 0:
                ts_2 = times[0]
                ts_2_str = f"{ts_2:.2f} s"
            elif outside_2[-1] < len(times) - 1:
                ts_2 = times[outside_2[-1] + 1]
                ts_2_str = f"{ts_2:.2f} s"
            else:
                ts_2 = 15.0
                ts_2_str = "> 15 s"
                
            outside_5 = np.where(np.abs(actuals - r) > band_5)[0]
            if len(outside_5) == 0:
                ts_5 = times[0]
                ts_5_str = f"{ts_5:.2f} s"
            elif outside_5[-1] < len(times) - 1:
                ts_5 = times[outside_5[-1] + 1]
                ts_5_str = f"{ts_5:.2f} s"
            else:
                ts_5 = 15.0
                ts_5_str = "> 15 s"
                
            ts_str = f"{ts_2_str} (5%: {ts_5_str})"
            self.latest_tr = float(tr) if (idx_10 is not None and idx_90 is not None) else 15.0
            self.latest_ts_2 = float(ts_2)
            self.latest_ts_5 = float(ts_5)
            self.latest_mp = float(mp)
            self.latest_ess = float(ess)
                
        self.lbl_kpi_tr.setText(tr_str)
        self.lbl_kpi_ts.setText(ts_str if self.step_test_type != 'disturbance' else f"Recov: {ts_str}")
        self.lbl_kpi_mp.setText(f"{mp:.1f} %")
        unit = "°" if self.step_test_type == 'yaw' else ("m" if self.step_test_type == 'depth' else "cm")
        self.lbl_kpi_ess.setText(f"{ess:.2f} {unit}")
        
        if hasattr(self, 'settling_band') and self.settling_band is not None:
            try:
                self.settling_band.remove()
            except Exception:
                pass
            self.settling_band = None
            
        if self.step_test_type != 'disturbance':
            band_tol = 0.02 * delta_step if delta_step > 0.1 else 0.05
            is_light = getattr(self, 'current_theme', 'dark') == 'light'
            band_color = '#3B82F6' if is_light else '#1D4ED8'
            self.settling_band = self.ax_test_step.axhspan(r - band_tol, r + band_tol, color=band_color, alpha=0.14, label='±2% Settling Envelope')
            bg_ax = "#F9FAFB" if is_light else "#232326"
            border_col = "#D1D5DB" if is_light else "#3E3E44"
            text_pri = "#111827" if is_light else "#F3F4F6"
            leg_test = self.ax_test_step.legend(loc='upper right', fontsize=8.0, facecolor=bg_ax, edgecolor=border_col)
            for t in leg_test.get_texts(): t.set_color(text_pri)
            self.canvas_test.draw()

        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        bg = "#F3F4F6" if is_light else "#070E1B"
        border = "#D1D5DB" if is_light else "#142A45"
        col = "#111827" if is_light else "#00FFFF"
        self.lbl_test_status.setText(f"Test Completed ({self.step_test_type.upper()}): tr={tr_str}, ts(2%)={ts_2_str}, ts(5%)={ts_5_str}, Mp={mp:.1f}%, ess={ess:.2f}{unit}")
        self.lbl_test_status.setStyleSheet(f"background-color: {bg}; color: {col}; font-weight: 600; padding: 6px 10px; border-radius: 0px; font-size: 11px; border: 1px solid {border}; font-family: 'Share Tech Mono', monospace;")

    def export_data_matlab_csv(self):
        """Menyimpan data uji / telemetri lengkap ke file MATLAB .mat, CSV, dan skrip plot MATLAB otomatis."""
        export_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs', 'control_tests')
        os.makedirs(export_dir, exist_ok=True)
        ts_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        test_label = self.step_test_type if (self.step_test_type and self.step_times) else "telemetry"
        base_name = f"control_data_{test_label}_{ts_str}"
        csv_path = os.path.join(export_dir, f"{base_name}.csv")
        mat_path = os.path.join(export_dir, f"{base_name}.mat")
        m_script_path = os.path.join(export_dir, f"plot_{base_name}.m")
        
        try:
            # 1. Export CSV
            with open(csv_path, 'w', newline='') as f:
                writer = csv.writer(f)
                if self.step_times:
                    writer.writerow(["time_sec", "actual_output", "setpoint", "error"])
                    for i in range(len(self.step_times)):
                        writer.writerow([
                            f"{self.step_times[i]:.3f}",
                            f"{self.step_actuals[i]:.4f}",
                            f"{self.step_targets[i]:.4f}",
                            f"{self.step_errors[i]:.4f}"
                        ])
                else:
                    writer.writerow(["time_sec", "heading_deg", "des_heading_deg", "depth_m", "des_depth_m", "speed_mps", "dx_cm", "dy_cm", "dz_cm", "cte_m"])
                    t_list = list(self.times)
                    for i in range(len(t_list)):
                        writer.writerow([
                            f"{t_list[i]:.2f}",
                            f"{self.headings[i] if i < len(self.headings) else 0:.2f}",
                            f"{self.des_headings[i] if i < len(self.des_headings) else 0:.2f}",
                            f"{self.depths[i] if i < len(self.depths) else 0:.3f}",
                            f"{self.des_depths[i] if i < len(self.des_depths) else 0:.3f}",
                            f"{self.speeds[i] if i < len(self.speeds) else 0:.3f}",
                            f"{self.dx_cm[i] if i < len(self.dx_cm) else 0:.1f}",
                            f"{self.dy_cm[i] if i < len(self.dy_cm) else 0:.1f}",
                            f"{self.dz_cm[i] if i < len(self.dz_cm) else 0:.1f}",
                            f"{self.cur_cte:.3f}"
                        ])

            # 2. Export Native MATLAB Binary (.mat)
            mat_dict = {
                'test_type': test_label,
                'timestamp': ts_str,
            }
            if self.step_times:
                mat_dict['time_sec'] = np.array(self.step_times, dtype=np.float64)
                mat_dict['actual_output'] = np.array(self.step_actuals, dtype=np.float64)
                mat_dict['setpoint'] = np.array(self.step_targets, dtype=np.float64)
                mat_dict['error'] = np.array(self.step_errors, dtype=np.float64)
                if hasattr(self, 'latest_tr'): mat_dict['rise_time_s'] = float(self.latest_tr)
                if hasattr(self, 'latest_ts_2'):
                    mat_dict['settling_time_2pct_s'] = float(self.latest_ts_2)
                    mat_dict['settling_time_s'] = float(self.latest_ts_2)
                if hasattr(self, 'latest_ts_5'): mat_dict['settling_time_5pct_s'] = float(self.latest_ts_5)
                if hasattr(self, 'latest_mp'): mat_dict['max_overshoot_pct'] = float(self.latest_mp)
                if hasattr(self, 'latest_ess'): mat_dict['steady_state_error'] = float(self.latest_ess)
                if self.times:
                    mat_dict['full_time_sec'] = np.array(list(self.times), dtype=np.float64)
                    mat_dict['full_heading_deg'] = np.array(list(self.headings), dtype=np.float64)
                    mat_dict['full_depth_m'] = np.array(list(self.depths), dtype=np.float64)
                    mat_dict['full_speed_mps'] = np.array(list(self.speeds), dtype=np.float64)
                    mat_dict['full_dx_cm'] = np.array(list(self.dx_cm), dtype=np.float64)
                    mat_dict['full_dy_cm'] = np.array(list(self.dy_cm), dtype=np.float64)
                    mat_dict['full_dz_cm'] = np.array(list(self.dz_cm), dtype=np.float64)
            else:
                mat_dict['time_sec'] = np.array(list(self.times), dtype=np.float64)
                mat_dict['heading_deg'] = np.array(list(self.headings), dtype=np.float64)
                mat_dict['des_heading_deg'] = np.array(list(self.des_headings), dtype=np.float64)
                mat_dict['depth_m'] = np.array(list(self.depths), dtype=np.float64)
                mat_dict['des_depth_m'] = np.array(list(self.des_depths), dtype=np.float64)
                mat_dict['speed_mps'] = np.array(list(self.speeds), dtype=np.float64)
                mat_dict['des_speed_mps'] = np.array(list(self.des_speeds), dtype=np.float64)
                mat_dict['dx_cm'] = np.array(list(self.dx_cm), dtype=np.float64)
                mat_dict['dy_cm'] = np.array(list(self.dy_cm), dtype=np.float64)
                mat_dict['dz_cm'] = np.array(list(self.dz_cm), dtype=np.float64)
                mat_dict['cte_m'] = float(self.cur_cte)
            
            if scipy is not None and hasattr(scipy, 'io'):
                try:
                    scipy.io.savemat(mat_path, mat_dict)
                except Exception as mat_err:
                    print(f"[PID TUNER] Notice: .mat save skipped ({mat_err}), CSV and .m scripts saved.")

            # 3. Buat skrip plot MATLAB otomatis (.m)
            mat_filename = os.path.basename(mat_path)
            with open(m_script_path, 'w') as mf:
                mf.write(f"% MATLAB Automatic Plotter for {base_name}\n")
                mf.write("% Run this script directly in MATLAB to generate publication-quality figures\n")
                mf.write("clear; clc; close all;\n\n")
                mf.write(f"data = load('{mat_filename}');\n")
                mf.write("figure('Color', 'w', 'Position', [150 150 850 520], 'Name', 'BlueROV2 Control Analysis');\n")
                if self.step_times:
                    mf.write("plot(data.time_sec, data.actual_output, 'b-', 'LineWidth', 2.0); hold on;\n")
                    mf.write("plot(data.time_sec, data.setpoint, 'r--', 'LineWidth', 1.8); grid on;\n")
                    mf.write("yline(data.setpoint(end)*1.02, 'g:', 'LineWidth', 1.2, 'DisplayName', '+2% Band');\n")
                    mf.write("yline(data.setpoint(end)*0.98, 'g:', 'LineWidth', 1.2, 'DisplayName', '-2% Band');\n")
                    mf.write("xlabel('Time (seconds)', 'FontSize', 12, 'FontWeight', 'bold');\n")
                    mf.write("ylabel('Output Response y(t)', 'FontSize', 12, 'FontWeight', 'bold');\n")
                    mf.write(f"title('Closed-Loop Step Response ({test_label.upper()})', 'FontSize', 14, 'FontWeight', 'bold');\n")
                    mf.write("legend({'Actual Output y(t)', 'Setpoint r(t)', '+2% Settling Band', '-2% Settling Band'}, 'Location', 'best', 'FontSize', 10);\n")
                else:
                    mf.write("subplot(2,1,1);\n")
                    mf.write("plot(data.time_sec, data.heading_deg, 'b-', 'LineWidth', 1.8); hold on;\n")
                    mf.write("plot(data.time_sec, data.des_heading_deg, 'r--', 'LineWidth', 1.5); grid on;\n")
                    mf.write("ylabel('Heading \\psi (deg)'); title('BlueROV2 Heading Dynamics'); legend({'Actual \\psi', 'Target \\psi_{des}'});\n")
                    mf.write("subplot(2,1,2);\n")
                    mf.write("plot(data.time_sec, data.depth_m, 'b-', 'LineWidth', 1.8); hold on;\n")
                    mf.write("plot(data.time_sec, data.des_depth_m, 'r--', 'LineWidth', 1.5); grid on;\n")
                    mf.write("xlabel('Time (seconds)'); ylabel('Depth z (m)'); legend({'Actual z', 'Target z_{des}'});\n")

            self.lbl_export_status.setText(f"MATLAB (.mat & .m) & CSV Saved: {base_name}")
            is_light = getattr(self, 'current_theme', 'dark') == 'light'
            self.lbl_export_status.setStyleSheet(f"font-size: 11px; color: {'#111827' if is_light else '#F3F4F6'}; font-weight: 500; font-family: 'Share Tech Mono', monospace;")
            print(f"[PID TUNER] Exported MATLAB .mat, .m, and CSV to {export_dir}")
            return mat_path
        except Exception as e:
            self.lbl_export_status.setText(f"Failed to Export MATLAB/CSV: {e}")
            self.lbl_export_status.setStyleSheet("font-size: 11px; color: #f87171; font-weight: 600; font-family: 'Share Tech Mono', monospace;")
            return None

    def export_test_csv(self):
        """Backward compatibility alias."""
        return self.export_data_matlab_csv()

    def export_test_plot(self):
        """Export high-resolution transient response figure (300 DPI) for publication."""
        export_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs', 'control_tests')
        os.makedirs(export_dir, exist_ok=True)
        ts_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        test_label = self.step_test_type if self.step_test_type else "manual"
        filename = f"transient_response_{test_label}_{ts_str}.png"
        filepath = os.path.join(export_dir, filename)
        
        try:
            self.fig_test.savefig(filepath, dpi=300, bbox_inches='tight', facecolor=self.fig_test.get_facecolor(), edgecolor='none')
            self.lbl_export_status.setText(f"Transient Plot PNG (300 DPI) Saved: {filename}")
            is_light = getattr(self, 'current_theme', 'dark') == 'light'
            self.lbl_export_status.setStyleSheet(f"font-size: 11px; color: {'#111827' if is_light else '#F3F4F6'}; font-weight: 500; font-family: 'Share Tech Mono', monospace;")
            print(f"[PID TUNER] Exported Plot to {filepath}")
            return filepath
        except Exception as e:
            self.lbl_export_status.setText(f"Failed to Export Transient Plot: {e}")
            self.lbl_export_status.setStyleSheet("font-size: 11px; color: #f87171; font-weight: 600; font-family: 'Share Tech Mono', monospace;")
            return None

    def export_nav_plot(self):
        """Export high-resolution Attitude & Velocity Dynamics figure (300 DPI)."""
        export_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs', 'control_tests')
        os.makedirs(export_dir, exist_ok=True)
        ts_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"navigation_speed_{ts_str}.png"
        filepath = os.path.join(export_dir, filename)
        try:
            self.fig_nav.savefig(filepath, dpi=300, bbox_inches='tight', facecolor=self.fig_nav.get_facecolor(), edgecolor='none')
            self.lbl_export_status.setText(f"Attitude & Velocity Plot PNG (300 DPI) Saved: {filename}")
            is_light = getattr(self, 'current_theme', 'dark') == 'light'
            self.lbl_export_status.setStyleSheet(f"font-size: 11px; color: {'#111827' if is_light else '#F3F4F6'}; font-weight: 500; font-family: 'Share Tech Mono', monospace;")
            print(f"[PID TUNER] Exported Nav Plot to {filepath}")
            return filepath
        except Exception as e:
            self.lbl_export_status.setText(f"Failed to Export Dynamics Plot: {e}")
            self.lbl_export_status.setStyleSheet("font-size: 11px; color: #f87171; font-weight: 600; font-family: 'Share Tech Mono', monospace;")
            return None

    def export_pos_plot(self):
        """Export high-resolution 2D Trajectory & 3D Deviation figure (300 DPI)."""
        export_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs', 'control_tests')
        os.makedirs(export_dir, exist_ok=True)
        ts_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"trajectory_2d_deviation_{ts_str}.png"
        filepath = os.path.join(export_dir, filename)
        try:
            self.fig_pos.savefig(filepath, dpi=300, bbox_inches='tight', facecolor=self.fig_pos.get_facecolor(), edgecolor='none')
            self.lbl_export_status.setText(f"Trajectory & Deviation Plot PNG (300 DPI) Saved: {filename}")
            is_light = getattr(self, 'current_theme', 'dark') == 'light'
            self.lbl_export_status.setStyleSheet(f"font-size: 11px; color: {'#111827' if is_light else '#F3F4F6'}; font-weight: 500; font-family: 'Share Tech Mono', monospace;")
            print(f"[PID TUNER] Exported Pos Plot to {filepath}")
            return filepath
        except Exception as e:
            self.lbl_export_status.setText(f"Failed to Export Trajectory Plot: {e}")
            self.lbl_export_status.setStyleSheet("font-size: 11px; color: #f87171; font-weight: 600; font-family: 'Share Tech Mono', monospace;")
            return None

    def export_all_plots(self):
        """Export all 3 figures (Tab 1, Tab 2, Tab 3) simultaneously in 300 DPI."""
        p1 = self.export_nav_plot()
        p2 = self.export_pos_plot()
        p3 = self.export_test_plot()
        self.lbl_export_status.setText("All 3 Figures (Ch-01, Ch-02, Ch-03) Exported Successfully (PNG 300 DPI)")
        is_light = getattr(self, 'current_theme', 'dark') == 'light'
        self.lbl_export_status.setStyleSheet(f"font-size: 11px; color: {'#111827' if is_light else '#F3F4F6'}; font-weight: 500; font-family: 'Share Tech Mono', monospace;")
        return [p1, p2, p3]

    def handle_external_command(self, cmd_str):
        cmd = str(cmd_str).upper()
        if cmd == 'EXPORT':
            self.export_all_plots()
            self.export_data_matlab_csv()
        elif cmd == 'TEST_YAW':
            self.tabs.setCurrentIndex(2)
            self.start_step_test('yaw')
        elif cmd == 'TEST_DEPTH':
            self.tabs.setCurrentIndex(2)
            self.start_step_test('depth')
        elif cmd == 'TEST_DISTURBANCE':
            self.tabs.setCurrentIndex(2)
            self.start_step_test('disturbance')
        elif cmd == 'STOP_TEST':
            self.stop_step_test()
        elif cmd in ('TAB_0', 'TAB_NAV'):
            self.tabs.setCurrentIndex(0)
        elif cmd in ('TAB_1', 'TAB_POS'):
            self.tabs.setCurrentIndex(1)
        elif cmd in ('TAB_2', 'TAB_TEST'):
            self.tabs.setCurrentIndex(2)
        elif cmd in ('MINIMIZE', 'HIDE'):
            self.hide()
        elif cmd in ('RESTORE', 'SHOW'):
            self.show()
            self.raise_()

    def update_rc_effort(self, effort_dict):
        self.cur_effort = effort_dict

    def update_telemetry(self, data):
        self.last_telemetry_rx_time = time.time()
        t = data.get('time', 0)
        if t <= 0:
            return
            
        if self.t0 is None:
            self.t0 = t
        
        t_rel = t - self.t0
        self.times.append(t_rel)
        
        hdg = safe_float(data.get('heading', 0))
        des_hdg = safe_float(data.get('des_heading', 0))
        self.cur_heading = hdg
        self.headings.append(hdg)
        self.des_headings.append(des_hdg)
        
        depth_val = safe_float(data.get('depth', 0))
        des_d = safe_float(data.get('des_depth', 0))
        self.depths.append(depth_val)
        self.des_depths.append(des_d)
        
        spd = safe_float(data.get('speed', 0))
        self.cur_speed = spd
        self.speeds.append(spd)
        self.des_speeds.append(safe_float(data.get('kinematic_target', 0)))
        
        # Koordinat Posisi Aktual
        self.cur_x = safe_float(data.get('x', 0))
        self.cur_y = safe_float(data.get('y', 0))
        self.cur_depth = depth_val
        
        self.raw_x.append(self.cur_x)
        self.raw_y.append(self.cur_y)
        self.raw_depth.append(self.cur_depth)
        
        if self.ref_x is None:
            self.ref_x = self.cur_x
            self.ref_y = self.cur_y
            self.ref_depth = self.cur_depth
            
        # Compute Position Deviations in Centimeters (1 m = 100 cm)
        # SNAME Body Axes: Surge (+X Fore, -X Aft), Sway (+Y Stbd, -Y Port), Heave (+Z Down, -Z Up)
        dx = (self.cur_x - self.ref_x) * 100.0
        dy = (self.cur_y - self.ref_y) * 100.0
        dz = (self.cur_depth - self.ref_depth) * 100.0
        
        self.dx_cm.append(dx)
        self.dy_cm.append(dy)
        self.dz_cm.append(dz)
        
        # Cross-Track Error (CTE) & Status Posisi 2D
        raw_cte = safe_float(data.get('cte', 0.0))
        self.cur_cte = raw_cte
        cte_cm = raw_cte * 100.0

        # Real-time Closed-Loop Step Response Logging (un-throttled for telemetry accuracy)
        if self.step_test_active:
            if self.step_test_t0 is None:
                self.step_test_t0 = t_rel
                
            t_test = t_rel - self.step_test_t0
            
            if self.step_test_type == 'yaw':
                actual_val = self.cur_heading
                target_val = self.step_target_val
                err_val = (target_val - actual_val + 180.0) % 360.0 - 180.0
            elif self.step_test_type == 'depth':
                actual_val = self.cur_depth
                target_val = self.step_target_val
                err_val = target_val - actual_val
            else: # disturbance
                actual_val = dy
                target_val = 0.0
                err_val = target_val - actual_val
            
            self.step_times.append(t_test)
            self.step_actuals.append(actual_val)
            self.step_targets.append(target_val)
            self.step_errors.append(err_val)
            
            if t_test >= self.step_test_duration:
                self.finish_step_test()
        
        now = time.time()
        # Throttled GUI label and 3D update at 10 Hz (anti-lag during multi-sim)
        if now - getattr(self, '_last_gui_telemetry_time', 0.0) >= 0.1:
            self._last_gui_telemetry_time = now
            if hasattr(self, 'lbl_traj_status'):
                self.lbl_traj_status.setText(
                    f"Pose: X={self.cur_x:+.2f} m, Y={self.cur_y:+.2f} m, Depth={self.cur_depth:.2f} m | Cross-Track Error (CTE): {abs(cte_cm):.1f} cm"
                )

            # Update Mode Statistics & Deviation Display
            mode_str = data.get('mode', 'MANUAL')
            display_mode = self.update_mode_ui(mode_str)
            
            stats = (
                f"Active Mode  : {display_mode}\n"
                f"Thrusters    : {'ARMED (ONLINE)' if self.is_armed else 'DISARMED (SAFE)'}\n"
                f"Yaw Error    : {data.get('heading_err', 0):.2f}°\n"
                f"Surge Speed  : {spd:.2f} m/s"
            )
            self.lbl_stats.setText(stats)
            
            # 3D Position Deviation (SNAME Marine Terminology)
            dir_x = "FORE" if dx >= 0 else "AFT"
            dir_y = "STBD" if dy >= 0 else "PORT"
            dir_z = "DOWN" if dz >= 0 else "UP"
            total_dist_cm = math.hypot(dx, dy, dz)
            
            dev_text = (
                f"Datum (0,0,0) : ({self.ref_x:.2f}, {self.ref_y:.2f}, {self.ref_depth:.2f}) m\n"
                f"ΔX Surge (Fore/Aft) : {dx:+5.1f} cm [{dir_x}]\n"
                f"ΔY Sway (Port/Stbd) : {dy:+5.1f} cm [{dir_y}]\n"
                f"ΔZ Heave (Down/Up)  : {dz:+5.1f} cm [{dir_z}]\n"
                f"Total 3D Deviation  : {total_dist_cm:5.1f} cm"
            )
            self.lbl_pos_dev.setText(dev_text)

            # Update Quick Attitude & Controller Architecture Sync
            if hasattr(self, 'lbl_quick_attitude'):
                rol_v = safe_float(data.get('roll', 0.0))
                pit_v = safe_float(data.get('pitch', 0.0))
                self.lbl_quick_attitude.setText(
                    f"ROL:{rol_v:+5.1f}°  PIT:{pit_v:+5.1f}°  HDG:{hdg:05.1f}°  DEP:{self.cur_depth:4.2f}m"
                )
            if 'moos_connected' in data:
                self.moos_online = bool(data.get('moos_connected', False))
            if data.get('last_moos_mail_time', 0.0):
                self.last_moos_mail_rx_time = float(data.get('last_moos_mail_time', 0.0))
            if 'controller_type' in data:
                rx_arch = str(data.get('controller_type', 'PID')).upper().strip()
                if rx_arch != getattr(self, 'active_controller_type', 'PID'):
                    self.select_controller_architecture(rx_arch, broadcast=False)

            # Update Tactical Viewports
            if hasattr(self, 'mantra_3d_card'):
                self.mantra_3d_card.update_telemetry(data)
            if hasattr(self, 'tactical_tab_viewport'):
                self.tactical_tab_viewport.update_telemetry(data)

            # [NEW FEATURE: 3D DIVE-UNDER] Update 3D Dive-Under Avoidance UI
            if 'enable_dive_under' in data:
                du_en = bool(data.get('enable_dive_under', False))
                du_st = str(data.get('dive_under_status', 'IDLE'))
                du_clr = float(data.get('dive_under_clearance', 0.0))
                du_tgt = float(data.get('dive_under_target_depth', 2.0))
                du_obs = str(data.get('dive_under_obs_name', ''))
                self.update_dive_under_ui(du_en, du_st, du_clr, du_tgt, du_obs)
        
        if 'armed' in data:
            self.set_armed_ui(bool(data['armed']))

    def update_sonar(self, scan_data):
        if hasattr(self, 'mantra_3d_card'):
            self.mantra_3d_card.update_sonar(scan_data)
        if hasattr(self, 'tactical_tab_viewport'):
            self.tactical_tab_viewport.update_sonar(scan_data)

    def update_camera(self, qimg):
        if hasattr(self, 'mantra_3d_card'):
            self.mantra_3d_card.update_camera(qimg)
        if hasattr(self, 'tactical_tab_viewport'):
            self.tactical_tab_viewport.update_camera(qimg)

    def update_thruster_pwms(self, pwms):
        if hasattr(self, 'lbl_quick_thrusters') and len(pwms) >= 8:
            p = [int(v) for v in pwms[:8]]
            self.lbl_quick_thrusters.setText(
                f"H-VECT [T1..T4]: {p[0]:4d}  {p[1]:4d}  {p[2]:4d}  {p[3]:4d} µs\n"
                f"V-HEAV [T5..T8]: {p[4]:4d}  {p[5]:4d}  {p[6]:4d}  {p[7]:4d} µs"
            )
        if hasattr(self, 'mantra_3d_card'):
            self.mantra_3d_card.update_thrusters(pwms)
        if hasattr(self, 'tactical_tab_viewport'):
            self.tactical_tab_viewport.update_thrusters(pwms)

    def update_plots(self):
        if not self.times: 
            return
            
        t_list = list(self.times)
        n = len(t_list)
        curr_tab = self.tabs.currentIndex()
        
        # 1. Update Tab 1 (Attitude & Velocity Dynamics) - zero PolyCollection churn
        if curr_tab == 0:
            if len(self.headings) == n:
                self.line_yaw.set_data(t_list, list(self.headings))
            if len(self.des_headings) == n:
                self.line_des_yaw.set_data(t_list, list(self.des_headings))
            if len(self.depths) == n:
                self.line_depth.set_data(t_list, list(self.depths))
            if len(self.des_depths) == n:
                self.line_des_depth.set_data(t_list, list(self.des_depths))
            if len(self.speeds) == n:
                self.line_speed.set_data(t_list, list(self.speeds))
            if len(self.des_speeds) == n:
                self.line_des_speed.set_data(t_list, list(self.des_speeds))

            # Auto-scroll logic untuk sumbu waktu (Tab 1)
            if self.cb_autoscroll.isChecked():
                x_min = max(0, t_list[-1] - 20)
                x_max = max(20, t_list[-1] + 1)
                
                self.ax_yaw.set_xlim(x_min, x_max)
                self.ax_depth.set_xlim(x_min, x_max)
                self.ax_speed.set_xlim(x_min, x_max)
                
                if self.depths and self.des_depths:
                    all_d = list(self.depths) + list(self.des_depths)
                    self.ax_depth.set_ylim(min(all_d) - 0.5, max(all_d) + 0.5)
                    
                if self.speeds and self.des_speeds:
                    all_s = list(self.speeds) + list(self.des_speeds)
                    self.ax_speed.set_ylim(min(0, min(all_s) - 0.2), max(1.0, max(all_s) + 0.2))

            self.canvas_nav.draw_idle()
            return
            
        # 2. Update Tab 2 (Peta Lintasan 2D & Deviasi Posisi 3D cm) - only if Tab 2 is active
        if curr_tab == 1:
            if len(self.raw_x) > 0 and len(self.raw_y) > 0:
                rx = list(self.raw_x)
                ry = list(self.raw_y)
                self.line_traj.set_data(rx, ry)
                self.point_robot.set_data([self.cur_x], [self.cur_y])
                
                # Autoscale Peta Lintasan 2D
                min_x, max_x = min(rx + [0.0]), max(rx + [0.0])
                min_y, max_y = min(ry + [0.0]), max(ry + [0.0])
                pad_x = max(2.0, (max_x - min_x) * 0.15)
                pad_y = max(2.0, (max_y - min_y) * 0.15)
                self.ax_traj.set_xlim(min_x - pad_x, max_x + pad_x)
                self.ax_traj.set_ylim(min_y - pad_y, max_y + pad_y)
                
            if len(self.dx_cm) == n:
                self.line_dx.set_data(t_list, list(self.dx_cm))
            if len(self.dy_cm) == n:
                self.line_dy.set_data(t_list, list(self.dy_cm))
            if len(self.dz_cm) == n:
                self.line_dz.set_data(t_list, list(self.dz_cm))

            # Auto-scroll limits Tab 2: Deviasi Centimeter
            if self.cb_autoscroll.isChecked():
                x_min = max(0, t_list[-1] - 20)
                x_max = max(20, t_list[-1] + 1)
                self.ax_dev.set_xlim(x_min, x_max)
                if self.dx_cm or self.dy_cm or self.dz_cm:
                    all_cm = list(self.dx_cm) + list(self.dy_cm) + list(self.dz_cm)
                    max_abs_cm = max(20.0, max(abs(v) for v in all_cm) + 10.0)
                    self.ax_dev.set_ylim(-max_abs_cm, max_abs_cm)

            self.canvas_pos.draw_idle()
            return
            
        # 3. Update Tab 3 (Analisis Respon Langkah) - only if Tab 3 is active
        if curr_tab == 2:
            if self.step_times:
                st_list = list(self.step_times)
                act_list = list(self.step_actuals)
                self.line_test_actual.set_data(st_list, act_list)
                self.line_test_target.set_data(st_list, list(self.step_targets))
                
                # Area glow translusen di bawah kurva respon langkah
                if hasattr(self, 'step_fill') and self.step_fill is not None:
                    try:
                        self.step_fill.remove()
                    except Exception:
                        pass
                    self.step_fill = None
                if len(st_list) > 1:
                    step_dec = max(1, len(st_list) // 50)
                    st_sub = st_list[::step_dec]
                    act_sub = act_list[::step_dec]
                    is_light = getattr(self, 'current_theme', 'dark') == 'light'
                    fill_col = '#0284C7' if is_light else '#38BDF8'
                    self.step_fill = self.ax_test_step.fill_between(st_sub, 0, act_sub, color=fill_col, alpha=0.10)
                
                t_max = max(10.0, st_list[-1] + 1.0)
                self.ax_test_step.set_xlim(0, t_max)
                
                all_y = act_list + list(self.step_targets)
                if all_y:
                    y_min = min(all_y)
                    y_max = max(all_y)
                    pad = max(1.0, (y_max - y_min) * 0.15)
                    self.ax_test_step.set_ylim(y_min - pad, y_max + pad)
                    
            self.canvas_test.draw_idle()
            return


        
    def toggle_maximize(self):
        """Toggle antara maximize (ukuran penuh) dan restore (ukuran normal) via F11."""
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def closeEvent(self, event):
        self.plot_timer.stop()
        self.ros_thread.stop()
        self.ros_thread.wait()
        super().closeEvent(event)


# Industrial Control System aliases
DashboardControlGui = PidTunerGui
RovControlSystemGui = PidTunerGui


def main():
    app = QApplication(sys.argv)
    app.setStyle(QStyleFactory.create('Fusion'))
    gui = RovControlSystemGui()
    gui.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
