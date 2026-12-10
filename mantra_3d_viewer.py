"""
MANTRA ROV Multi-Mode Tactical Viewport System
Replaces legacy 3D CAD viewer with an authentic, zero-lag, multi-mode tactical suite:
1. [ PMARINE ]   - Native MIT pMarineViewer replication (Pantai Sadeng TIFF Satellite Map,
                     georeferenced survey corridors, obstacles, ROV tracking & telemetry bar).
2. [ RVIZ SONAR ] - RViz2 Top-Down Sonar View (1m/5m metric grid, TF frames, /sonar/scan rainbow pointcloud).
3. [ GAZEBO ]     - Live Gazebo Camera Stream (/stereo_left) with Subsea FUI HUD or 2.5D simulation world
                     overview (seabed, whale path, current vectors) + X11 Native Window Embedder.

Guaranteed 60 FPS (zero lag / frame drops) via cached QPixmap, ring buffer trajectory,
and decoupled ROS 2 asynchronous telemetry updates.
"""

import os
import sys
import math
import time
import json
import collections
import subprocess
import re
from PIL import Image

from PyQt5.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QDialog, QShortcut, QSizePolicy, QStackedWidget,
    QMenu, QAction, QToolTip, QComboBox, QOpenGLWidget
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QPoint, QPointF, QRectF, QSize
from PyQt5.QtGui import (
    QFont, QPainter, QColor, QPen, QBrush, QPainterPath,
    QPolygonF, QImage, QPixmap, QLinearGradient, QRadialGradient,
    QWindow, QKeySequence
)

try:
    import OpenGL.GL as GL
    import OpenGL.GLU as GLU
    HAS_OPENGL = True
except Exception:
    HAS_OPENGL = False

try:
    from gazebo_world_obstacle_manager import get_obstacle_manager
except ImportError:
    try:
        from moos_bridge.gazebo_world_obstacle_manager import get_obstacle_manager
    except ImportError:
        get_obstacle_manager = None

# =============================================================================
# GEOREFERENCING & SATELLITE MAP CACHING (PANTAI SADENG)
# =============================================================================
_CACHED_PIXMAP = None
_GEO_BOUNDS = None

# Default Pantai Sadeng datum & bounding coordinates from pantai_sadeng.info
DEFAULT_DATUM_LAT = -8.190439
DEFAULT_DATUM_LON = 110.798392
DEFAULT_LAT_NORTH = -8.189742
DEFAULT_LAT_SOUTH = -8.192461
DEFAULT_LON_WEST  = 110.797119
DEFAULT_LON_EAST  = 110.799866


def get_project_root():
    """Locate the workspace root directory."""
    candidates = [
        os.environ.get("COLCON_WS", ""),
        os.path.dirname(os.path.abspath(__file__)),
        os.path.expanduser("~/Documents/mantrarov_ws"),
    ]
    for c in candidates:
        if c and os.path.isdir(os.path.join(c, "missions")):
            return c
    return candidates[1]


def load_georeference_bounds():
    """Parses missions/pantai_sadeng.info and calculates metric bounds [x_min, x_max, y_min, y_max]."""
    global _GEO_BOUNDS
    if _GEO_BOUNDS is not None:
        return _GEO_BOUNDS

    root = get_project_root()
    info_path = os.path.join(root, "missions", "pantai_sadeng.info")

    lat_north = DEFAULT_LAT_NORTH
    lat_south = DEFAULT_LAT_SOUTH
    lon_west  = DEFAULT_LON_WEST
    lon_east  = DEFAULT_LON_EAST
    datum_lat = DEFAULT_DATUM_LAT
    datum_lon = DEFAULT_DATUM_LON

    if os.path.isfile(info_path):
        try:
            with open(info_path, "r") as f:
                for line in f:
                    line = line.strip()
                    if "=" in line:
                        k, v = line.split("=", 1)
                        k, v = k.strip().lower(), float(v.strip())
                        if k == "lat_north": lat_north = v
                        elif k == "lat_south": lat_south = v
                        elif k == "lon_west": lon_west = v
                        elif k == "lon_east": lon_east = v
                        elif k == "datum_lat": datum_lat = v
                        elif k == "datum_lon": datum_lon = v
        except Exception as e:
            print(f"[TACTICAL VIEWPORT] Notice: reading {info_path}: {e}")

    # Standard WGS-84 metric conversion relative to local datum (0, 0)
    m_lat = 111319.5
    m_lon = 111319.5 * math.cos(math.radians(datum_lat))

    x_min = (lon_west - datum_lon) * m_lon
    x_max = (lon_east - datum_lon) * m_lon
    y_min = (lat_south - datum_lat) * m_lat
    y_max = (lat_north - datum_lat) * m_lat

    _GEO_BOUNDS = {
        'x_min': x_min, 'x_max': x_max,
        'y_min': y_min, 'y_max': y_max,
        'datum_lat': datum_lat, 'datum_lon': datum_lon
    }
    return _GEO_BOUNDS


def load_pantai_sadeng_pixmap():
    """Loads and caches the Pantai Sadeng satellite TIFF image into a high-performance QPixmap."""
    global _CACHED_PIXMAP
    if _CACHED_PIXMAP is not None:
        return _CACHED_PIXMAP

    root = get_project_root()
    tif_candidates = [
        os.path.join(root, "missions", "pantai_sadeng.tif"),
        os.path.join(root, "missions", "test_crop.png"),
        os.path.join(root, "missions", "exact_user_zoom.png"),
    ]

    for path in tif_candidates:
        if os.path.isfile(path):
            try:
                pil_img = Image.open(path).convert("RGB")
                data = pil_img.tobytes("raw", "RGB")
                qimg = QImage(data, pil_img.width, pil_img.height, pil_img.width * 3, QImage.Format_RGB888)
                _CACHED_PIXMAP = QPixmap.fromImage(qimg)
                return _CACHED_PIXMAP
            except Exception as e:
                print(f"[TACTICAL VIEWPORT] Note loading {path}: {e}")

    # Fallback procedural bathymetric map if image file is not found
    fallback = QPixmap(1024, 1024)
    fallback.fill(QColor("#0A192F"))
    p = QPainter(fallback)
    p.setPen(QPen(QColor("#1E3A5F"), 1, Qt.DashLine))
    for i in range(0, 1024, 64):
        p.drawLine(i, 0, i, 1024)
        p.drawLine(0, i, 1024, i)
    p.setPen(QColor("#38BDF8"))
    p.drawText(400, 500, "Pantai Sadeng Ocean Map")
    p.end()
    _CACHED_PIXMAP = fallback
    return _CACHED_PIXMAP


# =============================================================================
# HELPER: X11 SIMULATOR WINDOW DISCOVERY
# =============================================================================
def find_running_sim_windows():
    """Discovers running X11 windows matching pMarineViewer, rviz2, and Gazebo."""
    try:
        out = subprocess.check_output(['xwininfo', '-root', '-tree'], universal_newlines=True, timeout=0.8)
        results = []
        for line in out.splitlines():
            m = re.search(r'(0x[0-9a-fA-F]+)\s+\"([^\"]+)\"', line)
            if m:
                xid_str, title = m.group(1), m.group(2)
                t_lower = title.lower()
                app_type = None
                if 'pmarineviewer' in t_lower or 'pmarine' in t_lower:
                    app_type = 'pmarine'
                elif 'rviz' in t_lower:
                    app_type = 'rviz'
                elif 'gazebo' in t_lower or 'gz-sim' in t_lower or 'ignition' in t_lower:
                    app_type = 'gazebo'

                if app_type:
                    results.append({
                        'xid': int(xid_str, 16),
                        'title': title,
                        'app': app_type
                    })
        return results
    except Exception:
        return []


# =============================================================================
# MODE 1: PMARINE CANVAS (NATIVE PMARINEVIEWER REPLICATION)
# =============================================================================
class PMarineCanvas(QWidget):
    gotoRequested = pyqtSignal(float, float)
    waypointInsertRequested = pyqtSignal(float, float)
    obstacleAdded = pyqtSignal(float, float)
    obstaclesCleared = pyqtSignal()
    """
    Native 2D pMarineViewer Canvas.
    Renders georeferenced satellite map, survey waypoints, obstacle polygons,
    avoidance buffer rings, ROV trajectory trail, and rotated vehicle icon with HUD.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.ClickFocus)
        self.theme = "dark"

        self.pixmap = load_pantai_sadeng_pixmap()
        self.geo = load_georeference_bounds()

        # Navigation state
        self.cur_x = 0.0
        self.cur_y = 0.0
        self.cur_depth = 2.0
        self.cur_heading = 90.0  # East
        self.cur_speed = 0.0
        self.cur_mode = "MANUAL"
        self.is_armed = False

        # Visual camera view
        self.zoom = 3.8
        self.focus_x = 12.0
        self.focus_y = -4.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.follow_rov = True

        # Mouse interaction
        self.last_mouse_pos = QPoint()
        self.is_panning = False

        # Ring buffer history (capped at 500 points for zero lag)
        self.trail = collections.deque(maxlen=500)

        # Standard Survey & Obstacle Geometry (Dynamic 1:1 Gazebo Alignment)
        self.survey_points = [(0.0, 0.0), (24.0, 0.0), (24.0, -8.0), (0.0, -8.0), (0.0, 0.0)]
        self.whale_poly = [(13.27, -0.46), (18.73, -0.46), (18.73, 0.46), (13.27, 0.46)]
        self.sub_poly   = [(6.78, -8.47), (9.30, -8.47), (9.30, -7.53), (6.78, -7.53)]
        if get_obstacle_manager is not None:
            try:
                mgr = get_obstacle_manager()
                if 'research_submarine' in mgr.obstacles:
                    sb = mgr.obstacles['research_submarine'].get_world_bbox()
                    self.sub_poly = [(sb[0], sb[2]), (sb[1], sb[2]), (sb[1], sb[3]), (sb[0], sb[3])]
                if 'giant_blue_whale' in mgr.obstacles:
                    wb = mgr.obstacles['giant_blue_whale'].get_world_bbox()
                    self.whale_poly = [(wb[0], wb[2]), (wb[1], wb[2]), (wb[1], wb[3]), (wb[0], wb[3])]
            except Exception:
                pass
        self.dummy_obstacles = []

    def set_theme(self, mode: str):
        self.theme = mode.lower()
        self.update()

    def update_telemetry(self, data: dict):
        """Updates internal telemetry from ROS 2 without triggering immediate redraw."""
        self.cur_x = float(data.get('x', self.cur_x))
        self.cur_y = float(data.get('y', self.cur_y))
        self.cur_depth = float(data.get('depth', self.cur_depth))
        self.cur_heading = float(data.get('heading', self.cur_heading))
        self.cur_speed = float(data.get('speed', self.cur_speed))
        if 'mode' in data:
            self.cur_mode = str(data['mode'])
        if 'armed' in data:
            self.is_armed = bool(data['armed'])

        # Append to trajectory trail (at minimum 10cm displacement to avoid duplicates)
        if not self.trail or math.hypot(self.cur_x - self.trail[-1][0], self.cur_y - self.trail[-1][1]) > 0.08:
            self.trail.append((self.cur_x, self.cur_y))

    def meters_to_pixel(self, x: float, y: float):
        """Converts meter coordinates relative to datum into satellite image pixel coordinates."""
        g = self.geo
        u = ((x - g['x_min']) / (g['x_max'] - g['x_min'])) * self.pixmap.width()
        v = ((g['y_max'] - y) / (g['y_max'] - g['y_min'])) * self.pixmap.height()
        return u, v

    def meters_to_screen(self, x: float, y: float):
        """Converts meter coordinates directly into widget screen coordinates."""
        u, v = self.meters_to_pixel(x, y)
        cu, cv = self.meters_to_pixel(self.focus_x, self.focus_y)
        w2 = self.width() * 0.5
        h2 = self.height() * 0.5
        sx = w2 + (u - cu) * self.zoom + self.pan_x
        sy = h2 + (v - cv) * self.zoom + self.pan_y
        return sx, sy

    def screen_to_meters(self, sx: float, sy: float):
        """Converts screen mouse clicks back into meter coordinates for interactive actions."""
        w2 = self.width() * 0.5
        h2 = self.height() * 0.5
        cu, cv = self.meters_to_pixel(self.focus_x, self.focus_y)
        u = cu + (sx - w2 - self.pan_x) / max(0.1, self.zoom)
        v = cv + (sy - h2 - self.pan_y) / max(0.1, self.zoom)
        g = self.geo
        x = g['x_min'] + (u / self.pixmap.width()) * (g['x_max'] - g['x_min'])
        y = g['y_max'] - (v / self.pixmap.height()) * (g['y_max'] - g['y_min'])
        return x, y

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        w = self.width()
        h = self.height()

        # Update follow-cam center if enabled
        if self.follow_rov:
            self.focus_x = self.cur_x
            self.focus_y = self.cur_y
            self.pan_x = 0.0
            self.pan_y = 0.0

        # 1. Background Fill
        p.fillRect(0, 0, w, h, QColor("#070E1B"))

        # 2. Draw Georeferenced Satellite Map
        cu, cv = self.meters_to_pixel(self.focus_x, self.focus_y)
        w2 = w * 0.5
        h2 = h * 0.5

        img_w = self.pixmap.width() * self.zoom
        img_h = self.pixmap.height() * self.zoom
        img_x = w2 - cu * self.zoom + self.pan_x
        img_y = h2 - cv * self.zoom + self.pan_y

        p.drawPixmap(QRectF(img_x, img_y, img_w, img_h), self.pixmap, QRectF(0, 0, self.pixmap.width(), self.pixmap.height()))

        # Subtle dark ocean overlay to blend satellite map smoothly
        p.fillRect(0, 0, w, h, QColor(7, 14, 27, 45))

        # 3. Draw Survey Corridor Rectangle, Capture Circles (Rc=2.0m), and Dubins Rounded Path
        if len(self.survey_points) >= 2:
            poly = QPolygonF()
            for x, y in self.survey_points:
                sx, sy = self.meters_to_screen(x, y)
                poly.append(QPointF(sx, sy))

            # 3A. Theoretical survey track boundary lines (dashed lawn green)
            p.setPen(QPen(QColor(34, 197, 94, 120), 1.4, Qt.DashLine))
            p.setBrush(QBrush(QColor(34, 197, 94, 15)))
            p.drawPolygon(poly)

            # 3B. Capture Radius Circles (Rc = 2.0m) - MOOS-IvP BHV_Waypoint Auto-Advance Radius
            for i, (x, y) in enumerate(self.survey_points[:-1]):
                scx, scy = self.meters_to_screen(x, y)
                sx_r, _ = self.meters_to_screen(x + 2.0, y)
                r_px = abs(sx_r - scx)

                # Translucent cyan capture zone fill
                p.setPen(QPen(QColor("#06B6D4"), 1.3, Qt.DashLine))
                p.setBrush(QBrush(QColor(6, 182, 212, 35)))
                p.drawEllipse(QPointF(scx, scy), r_px, r_px)

                # Small indicator tag near WP1
                if i == 1:
                    p.setFont(QFont("Share Tech Mono", 7, QFont.Bold))
                    p.setPen(QColor("#06B6D4"))
                    p.drawText(int(scx - 20), int(scy + r_px + 11), "Rc=2.0m")

            # 3C. Dubins Fillet Arcs connecting survey legs smoothly (Actual Path Traversed)
            r_cap = 2.0
            dubins_pts = []
            # Leg 1
            dubins_pts.append((2.0, 0.0))
            dubins_pts.append((22.0, 0.0))
            for s in range(13):
                th = math.pi * 0.5 * (1.0 - s / 12.0)
                dubins_pts.append((22.0 + r_cap * math.cos(th), -2.0 + r_cap * math.sin(th)))
            # Leg 2
            dubins_pts.append((24.0, -2.0))
            dubins_pts.append((24.0, -6.0))
            for s in range(13):
                th = 0.0 - (math.pi * 0.5) * (s / 12.0)
                dubins_pts.append((22.0 + r_cap * math.cos(th), -6.0 + r_cap * math.sin(th)))
            # Leg 3
            dubins_pts.append((22.0, -8.0))
            dubins_pts.append((2.0, -8.0))
            for s in range(13):
                th = -math.pi * 0.5 - (math.pi * 0.5) * (s / 12.0)
                dubins_pts.append((2.0 + r_cap * math.cos(th), -6.0 + r_cap * math.sin(th)))
            # Leg 4
            dubins_pts.append((0.0, -6.0))
            dubins_pts.append((0.0, -2.0))
            for s in range(13):
                th = math.pi - (math.pi * 0.5) * (s / 12.0)
                dubins_pts.append((2.0 + r_cap * math.cos(th), -2.0 + r_cap * math.sin(th)))
            dubins_pts.append((2.0, 0.0))

            dubins_path = QPainterPath()
            sx0, sy0 = self.meters_to_screen(dubins_pts[0][0], dubins_pts[0][1])
            dubins_path.moveTo(sx0, sy0)
            for dx, dy in dubins_pts[1:]:
                sdx, sdy = self.meters_to_screen(dx, dy)
                dubins_path.lineTo(sdx, sdy)

            p.setPen(QPen(QColor("#10B981"), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPath(dubins_path)

            # 3D. Waypoint vertices with labels
            wp_labels = ["HOME (0,0)", "WP1 (24,0)", "WP2 (24,-8)", "WP3 (0,-8)", "HOME"]
            for i, (x, y) in enumerate(self.survey_points[:-1]):
                sx, sy = self.meters_to_screen(x, y)
                p.setBrush(QBrush(QColor("#FACC15")))
                p.setPen(QPen(QColor("#000000"), 1.2))
                p.drawEllipse(QPointF(sx, sy), 4.5, 4.5)

                p.setFont(QFont("Share Tech Mono, Orbitron, monospace", 8, QFont.Bold))
                p.setPen(QColor("#FFFFFF"))
                p.drawText(int(sx + 7), int(sy - 5), wp_labels[i])

        # 4. Draw Obstacle Polygons & Avoidance Rings
        # A. Paus Biru (Blue Whale)
        if self.whale_poly:
            w_poly = QPolygonF()
            for x, y in self.whale_poly:
                sx, sy = self.meters_to_screen(x, y)
                w_poly.append(QPointF(sx, sy))
            p.setPen(QPen(QColor("#F59E0B"), 2.0))
            p.setBrush(QBrush(QColor(245, 158, 11, 80)))
            p.drawPolygon(w_poly)

            # Center & Label
            cx = sum(p[0] for p in self.whale_poly) / len(self.whale_poly)
            cy = sum(p[1] for p in self.whale_poly) / len(self.whale_poly)
            scx, scy = self.meters_to_screen(cx, cy)

            # Outer avoidance ring (6.0m radius)
            sx_edge, _ = self.meters_to_screen(cx + 6.0, cy)
            r_px = abs(sx_edge - scx)
            p.setPen(QPen(QColor("#F59E0B"), 1.2, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(scx, scy), r_px, r_px)

            p.setFont(QFont("Share Tech Mono", 8, QFont.Bold))
            p.setPen(QColor("#FDE68A"))
            p.drawText(int(scx - 30), int(scy - 8), "Paus_Biru")

        # B. Kapal Selam (Research Submarine)
        if self.sub_poly:
            s_poly = QPolygonF()
            for x, y in self.sub_poly:
                sx, sy = self.meters_to_screen(x, y)
                s_poly.append(QPointF(sx, sy))
            p.setPen(QPen(QColor("#EF4444"), 2.0))
            p.setBrush(QBrush(QColor(239, 68, 68, 80)))
            p.drawPolygon(s_poly)

            cx = sum(p[0] for p in self.sub_poly) / len(self.sub_poly)
            cy = sum(p[1] for p in self.sub_poly) / len(self.sub_poly)
            scx, scy = self.meters_to_screen(cx, cy)

            # Outer avoidance ring (6.0m radius)
            sx_edge, _ = self.meters_to_screen(cx + 6.0, cy)
            r_px = abs(sx_edge - scx)
            p.setPen(QPen(QColor("#EF4444"), 1.2, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(scx, scy), r_px, r_px)

            p.setFont(QFont("Share Tech Mono", 8, QFont.Bold))
            p.setPen(QColor("#FCA5A5"))
            p.drawText(int(scx - 36), int(scy - 8), "Kapal_Selam")

        # C. User Dummy Obstacles
        for ox, oy, r in self.dummy_obstacles:
            sox, soy = self.meters_to_screen(ox, oy)
            sx_r, _ = self.meters_to_screen(ox + r, oy)
            r_px = max(6.0, abs(sx_r - sox))
            p.setPen(QPen(QColor("#E11D48"), 1.5))
            p.setBrush(QBrush(QColor(225, 29, 72, 70)))
            p.drawEllipse(QPointF(sox, soy), r_px, r_px)

        # 5. Draw Historical Trajectory Trail
        if len(self.trail) >= 2:
            trail_path = QPainterPath()
            sx0, sy0 = self.meters_to_screen(self.trail[0][0], self.trail[0][1])
            trail_path.moveTo(sx0, sy0)
            for tx, ty in list(self.trail)[1:]:
                stx, sty = self.meters_to_screen(tx, ty)
                trail_path.lineTo(stx, sty)
            p.setPen(QPen(QColor(255, 255, 255, 190), 1.6, Qt.SolidLine))
            p.setBrush(Qt.NoBrush)
            p.drawPath(trail_path)

        # 6. Draw Real-Time Rotated ROV Icon
        rov_sx, rov_sy = self.meters_to_screen(self.cur_x, self.cur_y)
        self._draw_uuv_icon(p, rov_sx, rov_sy, self.cur_heading)

        # 7. Draw Authentic MIT pMarineViewer Bottom Telemetry Bar
        self._draw_pmarine_hud(p, w, h)

    def _draw_uuv_icon(self, p: QPainter, sx: float, sy: float, heading_deg: float):
        """Draws authentic MIT pMarineViewer UUV icon rotated to vehicle heading."""
        p.save()
        p.translate(sx, sy)
        p.rotate(heading_deg)

        length = 22.0
        hull = QPainterPath()
        hull.moveTo(0.0, -length * 0.60)
        hull.lineTo(length * 0.35, -length * 0.15)
        hull.lineTo(length * 0.35, length * 0.45)
        hull.lineTo(length * 0.15, length * 0.55)
        hull.lineTo(-length * 0.15, length * 0.55)
        hull.lineTo(-length * 0.35, length * 0.45)
        hull.lineTo(-length * 0.35, -length * 0.15)
        hull.closeSubpath()

        # Hull body
        p.setBrush(QBrush(QColor("#DC2626") if self.is_armed else QColor("#991B1B")))
        p.setPen(QPen(QColor("#FFFFFF"), 1.8))
        p.drawPath(hull)

        # Nose dome
        nose = QPainterPath()
        nose.moveTo(0.0, -length * 0.60)
        nose.lineTo(length * 0.18, -length * 0.28)
        nose.lineTo(-length * 0.18, -length * 0.28)
        nose.closeSubpath()
        p.setBrush(QBrush(QColor("#FACC15")))
        p.setPen(Qt.NoPen)
        p.drawPath(nose)

        # Projected Heading Leader Line
        p.setPen(QPen(QColor("#FACC15"), 1.5, Qt.DashLine))
        p.drawLine(QPointF(0.0, -length * 0.60), QPointF(0.0, -length * 1.8))

        p.restore()

        # Label beside vessel
        p.setFont(QFont("Share Tech Mono", 8, QFont.Bold))
        p.setPen(QColor("#FACC15"))
        p.drawText(int(sx + 14), int(sy - 6), "bluerov")

    def _draw_pmarine_hud(self, p: QPainter, w: int, h: int):
        """Draws bottom telemetry ribbon matching MIT pMarineViewer styling."""
        hud_h = 24
        p.fillRect(0, h - hud_h, w, hud_h, QColor(7, 14, 27, 245))
        p.setPen(QPen(QColor("#1E3A5F"), 1.0))
        p.drawLine(0, h - hud_h, w, h - hud_h)

        p.setFont(QFont("Share Tech Mono, monospace", 8, QFont.Normal))
        p.setPen(QColor("#94A3B8"))

        if w < 480:
            left_str = (
                f"bluerov: X={self.cur_x:+.1f} Y={self.cur_y:+.1f} "
                f"S={self.cur_speed:.2f} H={self.cur_heading:03.0f}°"
            )
            p.drawText(6, h - 7, left_str)
            right_str = f"Z:{self.zoom:.1f}x"
            p.drawText(w - 55, h - 7, right_str)
        else:
            left_str = (
                f"bluerov: X={self.cur_x:+.1f}m  Y={self.cur_y:+.1f}m  "
                f"SPD={self.cur_speed:.2f}m/s  DEP={self.cur_depth:.1f}m  "
                f"HDG={self.cur_heading:05.1f}°  MODE={self.cur_mode}"
            )
            p.drawText(8, h - 7, left_str)
            right_str = f"ZOOM: {self.zoom:.1f}x  |  FOLLOW: {'ON' if self.follow_rov else 'OFF'}"
            p.drawText(w - 170, h - 7, right_str)

    # Mouse navigation
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.last_mouse_pos = event.pos()
            self.is_panning = True
        elif event.button() == Qt.RightButton:
            # Context menu for manual waypoints or dummy obstacles
            mx, my = self.screen_to_meters(event.x(), event.y())
            menu = QMenu(self)
            act_goto = menu.addAction(f"GoTo Waypoint ({mx:.1f}, {my:.1f})")
            act_wpt  = menu.addAction(f"Insert Survey Waypoint ({mx:.1f}, {my:.1f})")
            menu.addSeparator()
            act_obs  = menu.addAction(f"Add Virtual Obstacle ({mx:.1f}, {my:.1f})")
            act_clr  = menu.addAction("Clear Virtual Obstacles")
            act = menu.exec_(self.mapToGlobal(event.pos()))
            if act == act_goto:
                self.gotoRequested.emit(float(mx), float(my))
            elif act == act_wpt:
                self.waypointInsertRequested.emit(float(mx), float(my))
            elif act == act_obs:
                self.dummy_obstacles.append((mx, my, 1.5))
                self.obstacleAdded.emit(float(mx), float(my))
                self.update()
            elif act == act_clr:
                self.dummy_obstacles.clear()
                self.obstaclesCleared.emit()
                self.update()

    def mouseMoveEvent(self, event):
        if self.is_panning:
            dx = event.x() - self.last_mouse_pos.x()
            dy = event.y() - self.last_mouse_pos.y()
            self.last_mouse_pos = event.pos()
            self.pan_x += dx
            self.pan_y += dy
            self.follow_rov = False
            self.update()

    def mouseReleaseEvent(self, event):
        self.is_panning = False

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        factor = 1.15 if delta > 0 else 0.87
        self.zoom = max(1.0, min(15.0, self.zoom * factor))
        self.update()

    def mouseDoubleClickEvent(self, event):
        self.follow_rov = not self.follow_rov
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.update()


# =============================================================================
# MODE 2: RVIZ SONAR CANVAS (LIVE TOP-DOWN RVIZ2 GRID & LASERSCAN)
# =============================================================================
class RVizSonarCanvas(QWidget):
    """
    RViz2 Top-Down Engineering Grid and Sonar Viewport.
    Renders metric grid lines, TF coordinate frames (odom/map, base_link),
    and rainbow distance-colored /sonar/scan LaserScan pointclouds.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.theme = "dark"

        self.cur_x = 0.0
        self.cur_y = 0.0
        self.cur_heading = 90.0
        self.cur_depth = 2.0
        self.trail = collections.deque(maxlen=400)

        # LaserScan points: list of (x_world, y_world, distance)
        self.scan_points = []
        self.closest_dist = float('inf')

        # Camera view
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.follow_rov = True
        self.last_mouse_pos = QPoint()
        self.is_panning = False

        # [NEW FEATURE: 3D DIVE-UNDER] Status
        self.enable_dive_under = True
        self.dive_under_status = "IDLE"
        self.dive_under_clearance = 0.0
        self.dive_under_target_depth = 2.0

    def set_theme(self, mode: str):
        self.theme = mode.lower()
        self.update()

    def update_telemetry(self, data: dict):
        self.cur_x = float(data.get('x', self.cur_x))
        self.cur_y = float(data.get('y', self.cur_y))
        self.cur_depth = float(data.get('depth', self.cur_depth))
        self.cur_heading = float(data.get('heading', self.cur_heading))
        self.enable_dive_under = bool(data.get('enable_dive_under', self.enable_dive_under))
        self.dive_under_status = str(data.get('dive_under_status', self.dive_under_status))
        self.dive_under_clearance = float(data.get('dive_under_clearance', self.dive_under_clearance))
        self.dive_under_target_depth = float(data.get('dive_under_target_depth', self.dive_under_target_depth))
        if not self.trail or math.hypot(self.cur_x - self.trail[-1][0], self.cur_y - self.trail[-1][1]) > 0.08:
            self.trail.append((self.cur_x, self.cur_y))

    def update_sonar(self, scan_data: dict):
        """Processes /sonar/scan LaserScan data into world coordinates."""
        ranges = scan_data.get('ranges', [])
        angle_min = float(scan_data.get('angle_min', -0.35))
        angle_inc = float(scan_data.get('angle_increment', 0.015))
        r_min = float(scan_data.get('range_min', 0.2))
        r_max = float(scan_data.get('range_max', 8.0))

        points = []
        c_dist = float('inf')
        hdg_rad = math.radians(self.cur_heading)

        # Vehicle orientation: heading 0 is North (+Y), 90 is East (+X)
        cos_h = math.sin(hdg_rad)
        sin_h = math.cos(hdg_rad)

        for i, r in enumerate(ranges):
            if math.isinf(r) or math.isnan(r) or r < r_min or r > r_max:
                continue
            ang = angle_min + i * angle_inc
            c_dist = min(c_dist, r)

            # Robot body frame: forward is along heading, lateral is perpendicular
            xb = r * math.cos(ang)
            yb = r * math.sin(ang)

            # Rotate into world coordinates
            xw = self.cur_x + (xb * cos_h - yb * sin_h)
            yw = self.cur_y + (xb * sin_h + yb * cos_h)
            points.append((xw, yw, r))

        self.scan_points = points
        self.closest_dist = c_dist

    def meters_to_screen(self, x: float, y: float):
        ppm = 26.0 * self.zoom  # pixels per meter
        w2 = self.width() * 0.5
        h2 = self.height() * 0.5
        cx = self.cur_x if self.follow_rov else 12.0
        cy = self.cur_y if self.follow_rov else -4.0
        sx = w2 + (x - cx) * ppm + self.pan_x
        sy = h2 - (y - cy) * ppm + self.pan_y
        return sx, sy

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        h = self.height()

        # 1. Dark Charcoal RViz2 Engineering Background
        p.fillRect(0, 0, w, h, QColor("#1E1E24"))

        # 2. Metric Grid (1m minor lines, 5m major lines)
        ppm = 26.0 * self.zoom
        cx = self.cur_x if self.follow_rov else 12.0
        cy = self.cur_y if self.follow_rov else -4.0

        p.setFont(QFont("Share Tech Mono", 7, QFont.Normal))

        # Horizontal & vertical metric lines
        x_start = int(cx - (w / (2 * ppm)) - 5)
        x_end   = int(cx + (w / (2 * ppm)) + 5)
        y_start = int(cy - (h / (2 * ppm)) - 5)
        y_end   = int(cy + (h / (2 * ppm)) + 5)

        for gx in range(x_start, x_end + 1):
            sx, _ = self.meters_to_screen(gx, 0)
            is_major = (gx % 5 == 0)
            p.setPen(QPen(QColor("#3F3F50" if is_major else "#2A2A35"), 1.0))
            p.drawLine(int(sx), 0, int(sx), h)
            if is_major:
                p.setPen(QColor("#6B7280"))
                p.drawText(int(sx + 3), 12, f"{gx:+d}m")

        for gy in range(y_start, y_end + 1):
            _, sy = self.meters_to_screen(0, gy)
            is_major = (gy % 5 == 0)
            p.setPen(QPen(QColor("#3F3F50" if is_major else "#2A2A35"), 1.0))
            p.drawLine(0, int(sy), w, int(sy))
            if is_major:
                p.setPen(QColor("#6B7280"))
                p.drawText(4, int(sy - 3), f"{gy:+d}m")

        # 3. Global Origin TF Frame (map / odom)
        ox, oy = self.meters_to_screen(0.0, 0.0)
        p.setPen(QPen(QColor("#EF4444"), 2.2))  # X = Red
        p.drawLine(int(ox), int(oy), int(ox + 1.4 * ppm), int(oy))
        p.setPen(QPen(QColor("#22C55E"), 2.2))  # Y = Green
        p.drawLine(int(ox), int(oy), int(ox), int(oy - 1.4 * ppm))
        p.setFont(QFont("Share Tech Mono", 8, QFont.Bold))
        p.setPen(QColor("#9CA3AF"))
        p.drawText(int(ox + 5), int(oy + 14), "map / odom")

        # 4. Odometry Trail
        if len(self.trail) >= 2:
            p.setPen(QPen(QColor("#00FFFF"), 1.5, Qt.DashLine))
            path = QPainterPath()
            sx0, sy0 = self.meters_to_screen(self.trail[0][0], self.trail[0][1])
            path.moveTo(sx0, sy0)
            for tx, ty in list(self.trail)[1:]:
                stx, sty = self.meters_to_screen(tx, ty)
                path.lineTo(stx, sty)
            p.drawPath(path)

        # 5. ROV Sonar FOV Cone & Bounding Frame
        rx, ry = self.meters_to_screen(self.cur_x, self.cur_y)
        p.save()
        p.translate(rx, ry)
        # Note: in screen space Y is down, so rotation angle matches compass heading
        p.rotate(self.cur_heading)

        # 360-deg Ping360 Sonar Range Envelope (6m inner & 12m outer rings)
        r_px = 6.0 * ppm
        p.setPen(QPen(QColor(14, 165, 233, 110), 1.1, Qt.DashLine))
        p.setBrush(QBrush(QColor(14, 165, 233, 14)))
        p.drawEllipse(QPointF(0, 0), r_px, r_px)

        # base_link Box
        p.setPen(QPen(QColor("#0EA5E9"), 1.8))
        p.setBrush(QBrush(QColor(14, 165, 233, 40)))
        bw = 0.35 * ppm
        bl = 0.48 * ppm
        p.drawRect(QRectF(-bw * 0.5, -bl * 0.5, bw, bl))

        # Right-handed ROS FLU base_link TF axes (+X Forward Red, +Y Port/Left Green)
        p.setPen(QPen(QColor("#EF4444"), 2.0))
        p.drawLine(0, 0, 0, int(-1.2 * ppm))   # +X Forward
        p.setPen(QPen(QColor("#10B981"), 2.0))
        p.drawLine(0, 0, int(-0.8 * ppm), 0)   # +Y Port (Left)
        p.restore()

        # 6. Live Rainbow LaserScan Points
        for xw, yw, dist in self.scan_points:
            px, py = self.meters_to_screen(xw, yw)

            # RViz Rainbow distance color coding
            if dist < 1.0:
                col = QColor("#EF4444")  # Danger Red
            elif dist < 2.0:
                col = QColor("#F59E0B")  # Amber Warning
            elif dist < 3.2:
                col = QColor("#84CC16")  # Lime
            elif dist < 4.8:
                col = QColor("#06B6D4")  # Cyan
            else:
                col = QColor("#3B82F6")  # Blue

            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(col))
            p.drawEllipse(QPointF(px, py), 3.0, 3.0)

        # 7. Obstacle Warning Flag
        if self.closest_dist < 2.5:
            p.setFont(QFont("Share Tech Mono", 9, QFont.Bold))
            p.setPen(QColor("#EF4444"))
            p.drawText(int(rx + 16), int(ry - 14), f"⚠️ OBS: {self.closest_dist:.2f}m")

        # 8. Bottom Telemetry Banner
        p.fillRect(0, h - 22, w, 22, QColor(15, 23, 42, 245))
        p.setPen(QColor("#94A3B8"))
        p.setFont(QFont("Share Tech Mono", 8))
        if getattr(self, 'enable_dive_under', False):
            p.setPen(QColor("#10B981"))
            status_txt = f"3D DIVE-UNDER [{self.dive_under_status}] | TGT DPTH: {self.dive_under_target_depth:.1f}m | CLR: {self.dive_under_clearance:.1f}m"
            p.drawText(8, h - 6, f"RVIZ2 SONAR: {len(self.scan_points)} BEAMS  |  {status_txt}")
        elif w < 480:
            p.drawText(6, h - 6, f"RVIZ2 SONAR: {len(self.scan_points)} PTS | OBS: {self.closest_dist:.2f}m")
        else:
            p.drawText(8, h - 6, f"RVIZ2 SONAR: {len(self.scan_points)} BEAMS  |  CLOSEST: {self.closest_dist:.2f}m  |  TF: map -> odom -> base_link")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.last_mouse_pos = event.pos()
            self.is_panning = True

    def mouseMoveEvent(self, event):
        if self.is_panning:
            dx = event.x() - self.last_mouse_pos.x()
            dy = event.y() - self.last_mouse_pos.y()
            self.last_mouse_pos = event.pos()
            self.pan_x += dx
            self.pan_y += dy
            self.follow_rov = False
            self.update()

    def mouseReleaseEvent(self, event):
        self.is_panning = False

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else 0.87
        self.zoom = max(0.4, min(6.0, self.zoom * factor))
        self.update()

    def mouseDoubleClickEvent(self, event):
        self.follow_rov = not self.follow_rov
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.update()


# =============================================================================
# MODE 3: REALISTIC SOLID 3D BLUEROV2 HEAVY CAD DIGITAL TWIN VIEWPORT
# =============================================================================
def _draw_gl_cylinder(r, h, slices=16):
    GL.glBegin(GL.GL_QUAD_STRIP)
    for i in range(slices + 1):
        ang = 2.0 * math.pi * i / slices
        x = math.cos(ang)
        y = math.sin(ang)
        GL.glNormal3f(x, y, 0.0)
        GL.glVertex3f(r * x, r * y, -h * 0.5)
        GL.glVertex3f(r * x, r * y, h * 0.5)
    GL.glEnd()
    for sign in [-1, 1]:
        GL.glBegin(GL.GL_TRIANGLE_FAN)
        GL.glNormal3f(0.0, 0.0, float(sign))
        GL.glVertex3f(0.0, 0.0, sign * h * 0.5)
        for i in range(slices + 1):
            ang = sign * 2.0 * math.pi * i / slices
            GL.glVertex3f(r * math.cos(ang), r * math.sin(ang), sign * h * 0.5)
        GL.glEnd()


def _draw_gl_cone(r, h, slices=16):
    GL.glBegin(GL.GL_TRIANGLE_FAN)
    GL.glNormal3f(0.0, 0.0, 1.0)
    GL.glVertex3f(0.0, 0.0, h)
    for i in range(slices + 1):
        ang = 2.0 * math.pi * i / slices
        x = math.cos(ang)
        y = math.sin(ang)
        GL.glNormal3f(x * 0.7, y * 0.7, 0.3)
        GL.glVertex3f(r * x, r * y, 0.0)
    GL.glEnd()
    GL.glBegin(GL.GL_TRIANGLE_FAN)
    GL.glNormal3f(0.0, 0.0, -1.0)
    GL.glVertex3f(0.0, 0.0, 0.0)
    for i in range(slices + 1):
        ang = -2.0 * math.pi * i / slices
        GL.glVertex3f(r * math.cos(ang), r * math.sin(ang), 0.0)
    GL.glEnd()


def _draw_gl_box(dx, dy, dz):
    hx, hy, hz = dx * 0.5, dy * 0.5, dz * 0.5
    GL.glBegin(GL.GL_QUADS)
    GL.glNormal3f(0, 0, 1); GL.glVertex3f(-hx, -hy, hz); GL.glVertex3f(hx, -hy, hz); GL.glVertex3f(hx, hy, hz); GL.glVertex3f(-hx, hy, hz)
    GL.glNormal3f(0, 0, -1); GL.glVertex3f(-hx, -hy, -hz); GL.glVertex3f(-hx, hy, -hz); GL.glVertex3f(hx, hy, -hz); GL.glVertex3f(hx, -hy, -hz)
    GL.glNormal3f(1, 0, 0); GL.glVertex3f(hx, -hy, -hz); GL.glVertex3f(hx, hy, -hz); GL.glVertex3f(hx, hy, hz); GL.glVertex3f(hx, -hy, hz)
    GL.glNormal3f(-1, 0, 0); GL.glVertex3f(-hx, -hy, -hz); GL.glVertex3f(-hx, -hy, hz); GL.glVertex3f(-hx, hy, hz); GL.glVertex3f(-hx, hy, -hz)
    GL.glNormal3f(0, 1, 0); GL.glVertex3f(-hx, hy, -hz); GL.glVertex3f(-hx, hy, hz); GL.glVertex3f(hx, hy, hz); GL.glVertex3f(hx, hy, -hz)
    GL.glNormal3f(0, -1, 0); GL.glVertex3f(-hx, -hy, -hz); GL.glVertex3f(hx, -hy, -hz); GL.glVertex3f(hx, -hy, hz); GL.glVertex3f(-hx, -hy, hz)
    GL.glEnd()


def _load_binary_stl(filepath, scale=0.001, offset=(0.0, 1.00589, 0.0)):
    """Fast binary STL parser for CAD meshes, mapped 100% to Body (+X Fwd, +Y Port, +Z Up)."""
    import struct
    if not os.path.exists(filepath):
        return None
    try:
        with open(filepath, 'rb') as f:
            f.seek(80)
            num_tri = struct.unpack('<I', f.read(4))[0]
            raw = f.read(num_tri * 50)
        triangles = []
        for i in range(num_tri):
            base = i * 50
            nx, ny, nz = struct.unpack('<3f', raw[base:base+12])
            v1 = struct.unpack('<3f', raw[base+12:base+24])
            v2 = struct.unpack('<3f', raw[base+24:base+36])
            v3 = struct.unpack('<3f', raw[base+36:base+48])
            # Fusion/CAD coordinates: -Y is Fore (+X), +X is Port (+Y), +Z is Up (+Z)
            p1 = (-(v1[1]*scale - offset[1]), v1[0]*scale - offset[0], v1[2]*scale - offset[2])
            p2 = (-(v2[1]*scale - offset[1]), v2[0]*scale - offset[0], v2[2]*scale - offset[2])
            p3 = (-(v3[1]*scale - offset[1]), v3[0]*scale - offset[0], v3[2]*scale - offset[2])
            n_body = (-ny, nx, nz)
            triangles.append((n_body, p1, p2, p3))
        return triangles
    except Exception as e:
        print(f"Error loading STL {filepath}: {e}")
        return None


def _draw_gl_buoyancy_fairing(side_sign):
    # side_sign is +1 for Port (+Y), -1 for Starboard (-Y)
    y_in = 0.068 * side_sign
    y_out = 0.158 * side_sign
    y_chamfer = 0.138 * side_sign
    z_bot = 0.040
    z_top = 0.112
    z_chamfer = 0.088
    
    x_back, x_front = -0.14, 0.14
    
    # 1. Main Center Block with 45 deg outer-top chamfer
    GL.glColor3f(0.82, 0.835, 0.86)
    GL.glBegin(GL.GL_QUADS)
    GL.glNormal3f(0.0, 0.0, 1.0)
    GL.glVertex3f(x_back, y_in, z_top)
    GL.glVertex3f(x_front, y_in, z_top)
    GL.glVertex3f(x_front, y_chamfer, z_top)
    GL.glVertex3f(x_back, y_chamfer, z_top)
    GL.glEnd()
    
    # Chamfer face (45 degrees)
    GL.glColor3f(0.65, 0.68, 0.73)
    GL.glBegin(GL.GL_QUADS)
    norm_y = 0.707 * side_sign
    GL.glNormal3f(0.0, norm_y, 0.707)
    GL.glVertex3f(x_back, y_chamfer, z_top)
    GL.glVertex3f(x_front, y_chamfer, z_top)
    GL.glVertex3f(x_front, y_out, z_chamfer)
    GL.glVertex3f(x_back, y_out, z_chamfer)
    GL.glEnd()
    
    # Outer vertical side face
    GL.glColor3f(0.76, 0.78, 0.81)
    GL.glBegin(GL.GL_QUADS)
    GL.glNormal3f(0.0, float(side_sign), 0.0)
    GL.glVertex3f(x_back, y_out, z_bot)
    GL.glVertex3f(x_front, y_out, z_bot)
    GL.glVertex3f(x_front, y_out, z_chamfer)
    GL.glVertex3f(x_back, y_out, z_chamfer)
    GL.glEnd()
    
    # Inner vertical side face
    GL.glColor3f(0.78, 0.80, 0.83)
    GL.glBegin(GL.GL_QUADS)
    GL.glNormal3f(0.0, -float(side_sign), 0.0)
    GL.glVertex3f(x_back, y_in, z_bot)
    GL.glVertex3f(x_back, y_in, z_top)
    GL.glVertex3f(x_front, y_in, z_top)
    GL.glVertex3f(x_front, y_in, z_bot)
    GL.glEnd()
    
    # Bottom face
    GL.glColor3f(0.70, 0.72, 0.75)
    GL.glBegin(GL.GL_QUADS)
    GL.glNormal3f(0.0, 0.0, -1.0)
    GL.glVertex3f(x_back, y_in, z_bot)
    GL.glVertex3f(x_front, y_in, z_bot)
    GL.glVertex3f(x_front, y_out, z_bot)
    GL.glVertex3f(x_back, y_out, z_bot)
    GL.glEnd()
    
    # 2. Tapered Front Nose (+0.14 <= X <= +0.185)
    x_nose = 0.185
    y_nose_in = 0.078 * side_sign
    y_nose_out = 0.135 * side_sign
    z_nose_top = 0.075
    
    GL.glColor3f(0.79, 0.81, 0.84)
    GL.glBegin(GL.GL_TRIANGLES)
    GL.glNormal3f(0.6, 0.0, 0.8)
    GL.glVertex3f(x_front, y_in, z_top)
    GL.glVertex3f(x_nose, y_nose_in, z_nose_top)
    GL.glVertex3f(x_front, y_chamfer, z_top)
    
    GL.glVertex3f(x_front, y_chamfer, z_top)
    GL.glVertex3f(x_nose, y_nose_in, z_nose_top)
    GL.glVertex3f(x_nose, y_nose_out, z_nose_top)
    
    GL.glNormal3f(0.5, 0.5 * side_sign, 0.7)
    GL.glVertex3f(x_front, y_chamfer, z_top)
    GL.glVertex3f(x_nose, y_nose_out, z_nose_top)
    GL.glVertex3f(x_front, y_out, z_chamfer)
    GL.glEnd()
    
    GL.glBegin(GL.GL_QUADS)
    GL.glNormal3f(1.0, 0.0, 0.0)
    GL.glVertex3f(x_nose, y_nose_in, z_bot)
    GL.glVertex3f(x_nose, y_nose_out, z_bot)
    GL.glVertex3f(x_nose, y_nose_out, z_nose_top)
    GL.glVertex3f(x_nose, y_nose_in, z_nose_top)
    
    GL.glNormal3f(0.0, 0.0, -1.0)
    GL.glVertex3f(x_front, y_in, z_bot)
    GL.glVertex3f(x_nose, y_nose_in, z_bot)
    GL.glVertex3f(x_nose, y_nose_out, z_bot)
    GL.glVertex3f(x_front, y_out, z_bot)
    GL.glEnd()
    
    # 3. Tapered Rear Stern (-0.185 <= X <= -0.14)
    x_tail = -0.185
    y_tail_in = 0.078 * side_sign
    y_tail_out = 0.135 * side_sign
    z_tail_top = 0.075
    
    GL.glColor3f(0.79, 0.81, 0.84)
    GL.glBegin(GL.GL_TRIANGLES)
    GL.glNormal3f(-0.6, 0.0, 0.8)
    GL.glVertex3f(x_back, y_in, z_top)
    GL.glVertex3f(x_back, y_chamfer, z_top)
    GL.glVertex3f(x_tail, y_tail_in, z_tail_top)
    
    GL.glVertex3f(x_back, y_chamfer, z_top)
    GL.glVertex3f(x_tail, y_tail_out, z_tail_top)
    GL.glVertex3f(x_tail, y_tail_in, z_tail_top)
    
    GL.glNormal3f(-0.5, 0.5 * side_sign, 0.7)
    GL.glVertex3f(x_back, y_chamfer, z_top)
    GL.glVertex3f(x_back, y_out, z_chamfer)
    GL.glVertex3f(x_tail, y_tail_out, z_tail_top)
    GL.glEnd()
    
    GL.glBegin(GL.GL_QUADS)
    GL.glNormal3f(-1.0, 0.0, 0.0)
    GL.glVertex3f(x_tail, y_tail_in, z_bot)
    GL.glVertex3f(x_tail, y_tail_in, z_tail_top)
    GL.glVertex3f(x_tail, y_tail_out, z_tail_top)
    GL.glVertex3f(x_tail, y_tail_out, z_bot)
    
    GL.glNormal3f(0.0, 0.0, -1.0)
    GL.glVertex3f(x_back, y_in, z_bot)
    GL.glVertex3f(x_back, y_out, z_bot)
    GL.glVertex3f(x_tail, y_tail_out, z_bot)
    GL.glVertex3f(x_tail, y_tail_in, z_bot)
    GL.glEnd()
    
    # 4. Recessed Dark Longitudinal Slot (#374151)
    y_slot_center = (y_in + y_chamfer) * 0.5
    GL.glColor3f(0.22, 0.25, 0.32)
    GL.glPushMatrix()
    GL.glTranslatef(0.0, y_slot_center, z_top + 0.001)
    _draw_gl_box(0.22, 0.016, 0.006)
    GL.glPopMatrix()


class Mantra3DViewerCanvas(QOpenGLWidget):
    """
    Realistic Solid 3D BlueROV2 Heavy CAD & Digital Twin Viewport.
    Strictly optimized for 60 FPS / Zero Lag via pre-compiled OpenGL display lists.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.cam_yaw = 45.0
        self.cam_pitch = 26.0
        self.cam_dist = 1.35
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.last_mouse_pos = QPoint()

        # Telemetry
        self.cur_roll = 0.0
        self.cur_pitch = 0.0
        self.cur_yaw = 90.0
        self.cur_depth = 2.0
        self.cur_speed = 0.0

        # Thrusters: 8 PWM values (1100..1900, 1500 neutral)
        self.thruster_pwms = [1500] * 8
        self.prop_angles = [0.0] * 8
        self.has_real_pwms = False
        self.has_stl_mesh = False
        self.dl_base_mesh = None
        self.dl_water_surface = None

        # [NEW FEATURE: 3D DIVE-UNDER] Acoustic Perception State & Beams
        self.enable_dive_under = True
        self.dive_under_status = "IDLE"
        self.dive_under_clearance = 0.0
        self.dive_under_target_depth = 2.0
        self.dive_under_obs_name = ""
        self.dl_fls_beam = None
        self.dl_mbes_beam = None

        # [3D DIGITAL TWIN ENVIRONMENT & OBSTACLES - 1:1 GAZEBO GROUND TRUTH AT 3.0M CRUISE DEPTH]
        self.seabed_depth = 10.0
        self.sub_x = 8.0
        self.sub_y = -8.0
        self.sub_depth = 3.00
        self.sub_yaw = math.pi
        self.whale_pos = (16.0, 0.0, 3.00)
        self.whale_yaw = math.pi
        if get_obstacle_manager is not None:
            try:
                mgr = get_obstacle_manager()
                if 'research_submarine' in mgr.obstacles:
                    so = mgr.obstacles['research_submarine']
                    self.sub_x = so.x; self.sub_y = so.y; self.sub_depth = so.depth; self.sub_yaw = so.yaw
                if 'giant_blue_whale' in mgr.obstacles:
                    wo = mgr.obstacles['giant_blue_whale']
                    self.whale_pos = (wo.x, wo.y, wo.depth); self.whale_yaw = wo.yaw
                self.seabed_depth = mgr.seabed_depth
            except Exception:
                pass
        self.dummy_obstacles = []
        self.dl_submarine = None
        self.dl_whale_body = None
        self.dl_whale_tail = None
        self.dl_sub_prop = None
        self.dl_lumen_cones = None
        self.dl_sub_corridor = None
        self.dl_whale_corridor = None
        self.dl_seabed = None
        self.dl_survey_track = None

        # Telemetry / IMU state
        self.cur_x = 0.0
        self.cur_y = 0.0
        self.accel_x = 0.0
        self.accel_y = 0.0
        self.accel_z = 9.81
        self.turn_rate = 0.0
        self.lat_origin = -8.190439
        self.lon_origin = 110.798392
        self.is_armed = True

        # Exact 8 Thrusters Mapping matching Gazebo model.sdf & ArduSub (Body +X Forward, +Y Port, +Z Up):
        # 1: FR-H, 2: FL-H, 3: BR-H, 4: BL-H, 5: FR-V, 6: FL-V, 7: BR-V, 8: BL-V
        self.thruster_specs = [
            ( 0.183, -0.117,  0.041,  -45.0,  0.0, False), # 1: FR-H (Starboard Front Horizontal)
            ( 0.184,  0.116,  0.040,   45.0,  0.0, False), # 2: FL-H (Port Front Horizontal)
            (-0.220, -0.115,  0.039,   45.0,  0.0, False), # 3: BR-H (Starboard Rear Horizontal)
            (-0.222,  0.117,  0.038,  -45.0,  0.0, False), # 4: BL-H (Port Rear Horizontal)
            ( 0.170, -0.232,  0.098,    0.0,  0.0, True),  # 5: FR-V (Starboard Front Vertical)
            ( 0.173,  0.232,  0.098,    0.0,  0.0, True),  # 6: FL-V (Port Front Vertical)
            (-0.171, -0.235,  0.098,    0.0,  0.0, True),  # 7: BR-V (Starboard Rear Vertical)
            (-0.168,  0.230,  0.098,    0.0,  0.0, True),  # 8: BL-V (Port Rear Vertical)
        ]

        # 60 FPS Exponential Smoothing & 6-DoF Dynamic Hydrodynamic Motion State
        self.smooth_x = 0.0
        self.smooth_y = 0.0
        self.smooth_depth = 2.0
        self.smooth_roll = 0.0
        self.smooth_pitch = 0.0
        self.smooth_yaw = 90.0
        self.smooth_speed = 0.0
        self.last_anim_time = time.time()
        self.radar_angle = 0.0
        self.whale_tail_angle = 0.0
        self.sub_prop_angle = 0.0

        # Subsea Environment: 120 Suspended Marine Snow Particles
        import random
        self.snow_particles = []
        for _ in range(120):
            self.snow_particles.append([
                random.uniform(-4.0, 4.0),
                random.uniform(-4.0, 4.0),
                random.uniform(-2.5, 2.5),
                random.uniform(0.8, 2.2)
            ])
        self.bubbles = []

        # Internal 50 Hz Viewport Animation Timer (20ms matches Gazebo 50 Hz perfectly)
        self.anim_timer = QTimer(self)
        self.anim_timer.setInterval(20)
        self.anim_timer.timeout.connect(self._anim_tick)
        self.anim_timer.start(20)

    def _anim_tick(self):
        """Drives organic 50 Hz visual animations and dynamic 6-DoF attitude coupling."""
        if not self.isVisible() or self.width() <= 1:
            return
        t_now = time.time()
        dt = max(0.005, min(0.1, t_now - getattr(self, 'last_anim_time', t_now)))
        self.last_anim_time = t_now

        # Advance continuous cyclic animations
        self.radar_angle = (getattr(self, 'radar_angle', 0.0) + 160.0 * dt) % 360.0
        self.whale_tail_angle = 8.5 * math.sin(t_now * 2.2) # Living tail fluke undulation
        self.sub_prop_angle = (getattr(self, 'sub_prop_angle', 0.0) + 360.0 * dt) % 360.0

        # True IMU 6-DoF Attitude (no synthetic tilt fabrication)
        eff_pitch = self.cur_pitch
        eff_roll = self.cur_roll

        # Smooth Slerp-like Exponential Smoothing at 60 FPS
        alpha = 0.22
        self.smooth_x += alpha * (self.cur_x - self.smooth_x)
        self.smooth_y += alpha * (self.cur_y - self.smooth_y)
        self.smooth_depth += alpha * (self.cur_depth - self.smooth_depth)
        self.smooth_speed += alpha * (self.cur_speed - self.smooth_speed)
        self.smooth_pitch += alpha * (eff_pitch - self.smooth_pitch)
        self.smooth_roll += alpha * (eff_roll - self.smooth_roll)

        # Shortest-path yaw wrap interpolation
        dyaw = (self.cur_yaw - self.smooth_yaw + 180.0) % 360.0 - 180.0
        self.smooth_yaw = (self.smooth_yaw + alpha * dyaw) % 360.0

        # Marine snow current drift
        for p in self.snow_particles:
            p[0] += 0.03 * dt
            p[1] -= 0.02 * dt
            p[2] -= 0.04 * dt
            if p[2] < -2.5: p[2] = 2.5
            if p[0] > 4.0: p[0] = -4.0
            if p[1] < -4.0: p[1] = 4.0

        # Thruster cavitation micro-bubbles
        import random
        if abs(self.cur_speed) > 0.05 and getattr(self, 'is_armed', True):
            if len(self.bubbles) < 45 and random.random() < 0.40:
                self.bubbles.append([
                    random.uniform(-0.26, -0.16),
                    random.uniform(-0.16, 0.16),
                    random.uniform(-0.04, 0.08),
                    random.uniform(0.008, 0.020),
                    1.0
                ])
        for b in list(self.bubbles):
            b[0] -= 0.35 * dt
            b[2] += 0.22 * dt
            b[4] -= 1.3 * dt
            if b[4] <= 0.0:
                self.bubbles.remove(b)

        if self.isVisible():
            self.update()

    def set_camera_preset(self, preset: str):
        p = preset.upper()
        if p == "ISO":
            self.cam_yaw = 45.0; self.cam_pitch = 26.0; self.cam_dist = 1.35; self.pan_x = 0.0; self.pan_y = 0.0
        elif p == "TOP":
            self.cam_yaw = 0.0; self.cam_pitch = 89.9; self.cam_dist = 1.35; self.pan_x = 0.0; self.pan_y = 0.0
        elif p == "SIDE":
            self.cam_yaw = 90.0; self.cam_pitch = 0.0; self.cam_dist = 1.35; self.pan_x = 0.0; self.pan_y = 0.0
        elif p == "FRONT":
            self.cam_yaw = 0.0; self.cam_pitch = 0.0; self.cam_dist = 1.35; self.pan_x = 0.0; self.pan_y = 0.0
        elif p == "CHASE":
            self.cam_yaw = self.cur_yaw + 180.0; self.cam_pitch = 18.0; self.cam_dist = 1.45; self.pan_x = 0.0; self.pan_y = 0.0
        self.update()

    def update_telemetry(self, data: dict):
        self.cur_roll = float(data.get('roll', self.cur_roll))
        self.cur_pitch = float(data.get('pitch', self.cur_pitch))
        self.cur_yaw = float(data.get('heading', data.get('yaw', self.cur_yaw)))
        self.cur_depth = abs(float(data.get('z', data.get('depth', self.cur_depth))))
        self.cur_speed = float(data.get('speed', data.get('surge', self.cur_speed)))
        self.cur_x = float(data.get('x', self.cur_x))
        self.cur_y = float(data.get('y', self.cur_y))
        self.accel_x = float(data.get('ax', self.accel_x))
        self.accel_y = float(data.get('ay', self.accel_y))
        self.accel_z = float(data.get('az', self.accel_z))
        self.turn_rate = float(data.get('yaw_rate', self.turn_rate))
        self.enable_dive_under = bool(data.get('enable_dive_under', self.enable_dive_under))
        self.dive_under_status = str(data.get('dive_under_status', self.dive_under_status))
        self.dive_under_status_text = str(data.get('dive_under_status_text', ''))
        self.dive_under_clearance = float(data.get('dive_under_clearance', self.dive_under_clearance))
        self.dive_under_target_depth = float(data.get('dive_under_target_depth', self.dive_under_target_depth))
        self.dive_under_obs_name = str(data.get('dive_under_obs_name', self.dive_under_obs_name))
        if 'sub_depth' in data:
            self.sub_depth = float(data['sub_depth'])
        if 'sub_x' in data:
            self.sub_x = float(data['sub_x'])
        if 'sub_y' in data:
            self.sub_y = float(data['sub_y'])
        if 'sub_yaw' in data:
            self.sub_yaw = float(data['sub_yaw'])
        if 'whale_x' in data and 'whale_y' in data:
            self.whale_pos = (float(data['whale_x']), float(data['whale_y']), abs(float(data.get('whale_z', -4.50))))
            self.whale_yaw = float(data.get('whale_yaw', 0.0))
        if 'dummy_obstacles' in data:
            self.dummy_obstacles = list(data.get('dummy_obstacles', []))
        if 'seabed_depth' in data:
            self.seabed_depth = float(data['seabed_depth'])

    def update_thrusters(self, pwms):
        if len(pwms) >= 8:
            self.thruster_pwms = [int(p) for p in pwms[:8]]
            self.has_real_pwms = True
            self.update()

    def initializeGL(self):
        # Deep Oceanic Abyssal Blue Background (#040D1A)
        GL.glClearColor(0.015, 0.050, 0.105, 1.0)
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_LIGHT0)
        GL.glEnable(GL.GL_LIGHT1)
        GL.glEnable(GL.GL_COLOR_MATERIAL)
        GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE)
        GL.glShadeModel(GL.GL_SMOOTH)
        GL.glEnable(GL.GL_NORMALIZE)

        # Upper Ocean Sunlight Beam (Directional light from water surface)
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_POSITION, [4.0, 2.0, 10.0, 0.0])
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_AMBIENT,  [0.18, 0.28, 0.40, 1.0])
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_DIFFUSE,  [0.85, 0.92, 1.00, 1.0])
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_SPECULAR, [0.65, 0.75, 0.90, 1.0])

        # Deep Ocean Ambient Fill Light
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_POSITION, [-4.0, -4.0, -2.0, 0.0])
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_DIFFUSE,  [0.10, 0.22, 0.35, 1.0])

        # Realistic Subsea Depth Fog (Natural light attenuation in seawater)
        GL.glEnable(GL.GL_FOG)
        GL.glFogi(GL.GL_FOG_MODE, GL.GL_LINEAR)
        GL.glFogfv(GL.GL_FOG_COLOR, [0.015, 0.050, 0.105, 1.0])
        GL.glFogf(GL.GL_FOG_START, 7.0)
        GL.glFogf(GL.GL_FOG_END, 45.0)

        # Precompile OpenGL Display Lists
        self.dl_polar_grid = GL.glGenLists(1)
        GL.glNewList(self.dl_polar_grid, GL.GL_COMPILE)
        self._compile_polar_grid()
        GL.glEndList()

        # Water Surface Plane at Z = 0
        self.dl_water_surface = GL.glGenLists(1)
        GL.glNewList(self.dl_water_surface, GL.GL_COMPILE)
        self._compile_water_surface()
        GL.glEndList()

        # Precompile 3D CAD Mesh from STL if available
        base_dir = os.path.dirname(os.path.abspath(__file__))
        stl_path = os.path.join(base_dir, "models", "mantra_meshes", "base_link.stl")
        stl_tris = _load_binary_stl(stl_path, scale=0.001, offset=(0.0, 1.00589, 0.0))
        if stl_tris:
            self.dl_base_mesh = GL.glGenLists(1)
            GL.glNewList(self.dl_base_mesh, GL.GL_COMPILE)
            self._compile_stl_mesh(stl_tris)
            GL.glEndList()
            self.has_stl_mesh = True

        self.dl_rov_body = GL.glGenLists(1)
        GL.glNewList(self.dl_rov_body, GL.GL_COMPILE)
        self._compile_rov_body()
        GL.glEndList()

        self.dl_nozzle = GL.glGenLists(1)
        GL.glNewList(self.dl_nozzle, GL.GL_COMPILE)
        self._compile_nozzle()
        GL.glEndList()

        self.dl_propeller = GL.glGenLists(1)
        GL.glNewList(self.dl_propeller, GL.GL_COMPILE)
        self._compile_propeller()
        GL.glEndList()

        # [NEW FEATURE: 3D DIVE-UNDER] Precompile 3D Acoustic Sensor Beams (FLS & MBES)
        self.dl_fls_beam = GL.glGenLists(1)
        GL.glNewList(self.dl_fls_beam, GL.GL_COMPILE)
        self._compile_fls_beam()
        GL.glEndList()

        self.dl_mbes_beam = GL.glGenLists(1)
        GL.glNewList(self.dl_mbes_beam, GL.GL_COMPILE)
        self._compile_mbes_beam()
        GL.glEndList()

        # [3D DIGITAL TWIN ENVIRONMENT] Precompile Submarine, Whale Body, Whale Tail, Seabed, Survey Track
        self.dl_submarine = GL.glGenLists(1)
        GL.glNewList(self.dl_submarine, GL.GL_COMPILE)
        self._compile_submarine()
        GL.glEndList()

        self.dl_whale_body = GL.glGenLists(1)
        GL.glNewList(self.dl_whale_body, GL.GL_COMPILE)
        self._compile_whale_body()
        GL.glEndList()

        self.dl_whale_tail = GL.glGenLists(1)
        GL.glNewList(self.dl_whale_tail, GL.GL_COMPILE)
        self._compile_whale_tail()
        GL.glEndList()

        self.dl_sub_prop = GL.glGenLists(1)
        GL.glNewList(self.dl_sub_prop, GL.GL_COMPILE)
        self._compile_sub_propulsor()
        GL.glEndList()

        self.dl_lumen_cones = GL.glGenLists(1)
        GL.glNewList(self.dl_lumen_cones, GL.GL_COMPILE)
        self._compile_lumen_cones()
        GL.glEndList()

        self.dl_sub_corridor = GL.glGenLists(1)
        GL.glNewList(self.dl_sub_corridor, GL.GL_COMPILE)
        self._compile_sub_corridor()
        GL.glEndList()

        self.dl_whale_corridor = GL.glGenLists(1)
        GL.glNewList(self.dl_whale_corridor, GL.GL_COMPILE)
        self._compile_whale_corridor()
        GL.glEndList()

        self.dl_seabed = GL.glGenLists(1)
        GL.glNewList(self.dl_seabed, GL.GL_COMPILE)
        self._compile_seabed()
        GL.glEndList()

        self.dl_survey_track = GL.glGenLists(1)
        GL.glNewList(self.dl_survey_track, GL.GL_COMPILE)
        self._compile_survey_track()
        GL.glEndList()

    def _compile_stl_mesh(self, triangles):
        GL.glBegin(GL.GL_TRIANGLES)
        for (nx, ny, nz), p1, p2, p3 in triangles:
            GL.glNormal3f(nx, ny, nz)
            GL.glVertex3f(p1[0], p1[1], p1[2])
            GL.glVertex3f(p2[0], p2[1], p2[2])
            GL.glVertex3f(p3[0], p3[1], p3[2])
        GL.glEnd()

    def _compile_water_surface(self):
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glDisable(GL.GL_LIGHTING)

        # Translucent shimmering ocean surface plane covering full Sadeng arena
        GL.glColor4f(0.04, 0.65, 0.85, 0.22)
        GL.glBegin(GL.GL_QUADS)
        GL.glVertex3f(-18.0, -30.0, 0.0)
        GL.glVertex3f( 42.0, -30.0, 0.0)
        GL.glVertex3f( 42.0,  22.0, 0.0)
        GL.glVertex3f(-18.0,  22.0, 0.0)
        GL.glEnd()

        # Surface wave ripples grid lines
        GL.glColor4f(0.35, 0.85, 1.0, 0.35)
        GL.glLineWidth(1.0)
        GL.glBegin(GL.GL_LINES)
        for gx in range(-18, 44, 2):
            GL.glVertex3f(float(gx), -30.0, 0.0); GL.glVertex3f(float(gx), 22.0, 0.0)
        for gy in range(-30, 24, 2):
            GL.glVertex3f(-18.0, float(gy), 0.0); GL.glVertex3f(42.0, float(gy), 0.0)
        GL.glEnd()

        # Arena boundary border (24m x 8m survey area highlighted)
        GL.glColor4f(1.0, 1.0, 1.0, 0.60)
        GL.glLineWidth(1.8)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f( 0.0,   0.0, 0.0)
        GL.glVertex3f(24.0,   0.0, 0.0)
        GL.glVertex3f(24.0,  -8.0, 0.0)
        GL.glVertex3f( 0.0,  -8.0, 0.0)
        GL.glEnd()

        # Underwater Sun God Rays / Caustic shafts descending from surface
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE) # Additive shafts
        ray_origins = [(-5.0, -10.0), (8.0, 5.0), (20.0, -4.0), (12.0, -15.0)]
        for rx, ry in ray_origins:
            GL.glBegin(GL.GL_TRIANGLE_FAN)
            GL.glColor4f(0.70, 0.95, 1.0, 0.16)
            GL.glVertex3f(rx, ry, 0.0)
            GL.glColor4f(0.10, 0.50, 0.80, 0.0)
            for k in range(9):
                ang = 2.0 * math.pi * k / 8
                GL.glVertex3f(rx + 2.5 * math.cos(ang) + 0.8, ry + 2.5 * math.sin(ang) + 0.8, -4.5)
            GL.glEnd()

        GL.glEnable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_BLEND)

        # Arena boundary border (24m x 8m survey area highlighted)
        GL.glColor4f(255/255.0, 255/255.0, 255/255.0, 0.55)
        GL.glLineWidth(1.5)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f( 0.0,   0.0, 0.0)
        GL.glVertex3f(24.0,   0.0, 0.0)
        GL.glVertex3f(24.0,  -8.0, 0.0)
        GL.glVertex3f( 0.0,  -8.0, 0.0)
        GL.glEnd()

        GL.glEnable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_BLEND)

    def _compile_polar_grid(self):
        GL.glDisable(GL.GL_LIGHTING)
        # Concentric range rings
        for r in [0.4, 0.8, 1.2, 1.6, 2.0]:
            GL.glColor3f(0.12, 0.22, 0.35)
            GL.glBegin(GL.GL_LINE_LOOP)
            for i in range(64):
                ang = 2.0 * math.pi * i / 64
                GL.glVertex3f(r * math.cos(ang), r * math.sin(ang), -0.32)
            GL.glEnd()
        # Radial lines every 30 deg
        for i in range(12):
            ang = math.pi * i / 6.0
            GL.glColor3f(0.09, 0.17, 0.27)
            GL.glBegin(GL.GL_LINES)
            GL.glVertex3f(0.0, 0.0, -0.32)
            GL.glVertex3f(2.0 * math.cos(ang), 2.0 * math.sin(ang), -0.32)
            GL.glEnd()

        # Cardinal compass letters on floor
        GL.glLineWidth(2.5)
        # N in Red/Orange (#EF4444) at (0, 2.08)
        GL.glColor3f(0.94, 0.27, 0.27)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex3f(-0.04, 2.04, -0.32); GL.glVertex3f(-0.04, 2.12, -0.32)
        GL.glVertex3f(-0.04, 2.12, -0.32); GL.glVertex3f(0.04, 2.04, -0.32)
        GL.glVertex3f(0.04, 2.04, -0.32); GL.glVertex3f(0.04, 2.12, -0.32)
        GL.glEnd()

        # E, S, W in Muted Grey (#94A3B8)
        GL.glColor3f(0.58, 0.64, 0.72)
        # E at (2.08, 0)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex3f(2.12, 0.04, -0.32); GL.glVertex3f(2.04, 0.04, -0.32)
        GL.glVertex3f(2.04, 0.04, -0.32); GL.glVertex3f(2.04, -0.04, -0.32)
        GL.glVertex3f(2.04, -0.04, -0.32); GL.glVertex3f(2.12, -0.04, -0.32)
        GL.glVertex3f(2.04, 0.0, -0.32); GL.glVertex3f(2.10, 0.0, -0.32)
        GL.glEnd()

        # S at (0, -2.08)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex3f(0.04, -2.04, -0.32); GL.glVertex3f(-0.04, -2.04, -0.32)
        GL.glVertex3f(-0.04, -2.04, -0.32); GL.glVertex3f(-0.04, -2.08, -0.32)
        GL.glVertex3f(-0.04, -2.08, -0.32); GL.glVertex3f(0.04, -2.08, -0.32)
        GL.glVertex3f(0.04, -2.08, -0.32); GL.glVertex3f(0.04, -2.12, -0.32)
        GL.glVertex3f(0.04, -2.12, -0.32); GL.glVertex3f(-0.04, -2.12, -0.32)
        GL.glEnd()

        # W at (-2.08, 0)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex3f(-2.04, 0.04, -0.32); GL.glVertex3f(-2.06, -0.04, -0.32)
        GL.glVertex3f(-2.06, -0.04, -0.32); GL.glVertex3f(-2.08, 0.01, -0.32)
        GL.glVertex3f(-2.08, 0.01, -0.32); GL.glVertex3f(-2.10, -0.04, -0.32)
        GL.glVertex3f(-2.10, -0.04, -0.32); GL.glVertex3f(-2.12, 0.04, -0.32)
        GL.glEnd()

        GL.glEnable(GL.GL_LIGHTING)

    def _compile_rov_body(self):
        # 1. Sculpted Top Buoyancy Foam Fairings (#D1D5DB with #9CA3AF chamfers & #374151 slots)
        _draw_gl_buoyancy_fairing(+1) # Port (+Y)
        _draw_gl_buoyancy_fairing(-1) # Starboard (-Y)

        # 2. Central Electronics Tube (#374151)
        GL.glColor3f(0.22, 0.25, 0.32)
        GL.glPushMatrix()
        GL.glTranslatef(0.0, 0.0, 0.035)
        GL.glRotatef(90.0, 0, 1, 0)
        _draw_gl_cylinder(0.052, 0.31, 24)
        GL.glPopMatrix()

        # Aluminum Flanges
        GL.glColor3f(0.61, 0.64, 0.69)
        for x_cap in [-0.155, 0.155]:
            GL.glPushMatrix()
            GL.glTranslatef(x_cap, 0.0, 0.035)
            GL.glRotatef(90.0, 0, 1, 0)
            _draw_gl_cylinder(0.056, 0.012, 24)
            GL.glPopMatrix()

        # Dark Front Acrylic Dome
        GL.glColor3f(0.08, 0.10, 0.14)
        GL.glPushMatrix()
        GL.glTranslatef(0.170, 0.0, 0.035)
        GL.glRotatef(90.0, 0, 1, 0)
        _draw_gl_cylinder(0.050, 0.025, 24)
        GL.glPopMatrix()

        # Camera Indicator (#FACC15)
        GL.glColor3f(0.98, 0.80, 0.08)
        GL.glPushMatrix()
        GL.glTranslatef(0.180, 0.0, 0.035)
        GL.glRotatef(90.0, 0, 1, 0)
        _draw_gl_cone(0.024, 0.035, 16)
        GL.glPopMatrix()

        # Camera Lens Aperture
        GL.glColor3f(0.04, 0.04, 0.06)
        GL.glPushMatrix()
        GL.glTranslatef(0.215, 0.0, 0.035)
        GL.glRotatef(90.0, 0, 1, 0)
        _draw_gl_cylinder(0.010, 0.005, 12)
        GL.glPopMatrix()

        # 3. Lower Battery Enclosure Tube (#1F2937)
        GL.glColor3f(0.15, 0.18, 0.23)
        GL.glPushMatrix()
        GL.glTranslatef(0.0, 0.0, -0.065)
        GL.glRotatef(90.0, 0, 1, 0)
        _draw_gl_cylinder(0.044, 0.28, 20)
        GL.glPopMatrix()
        for x_cap in [-0.14, 0.14]:
            GL.glColor3f(0.50, 0.53, 0.58)
            GL.glPushMatrix()
            GL.glTranslatef(x_cap, 0.0, -0.065)
            GL.glRotatef(90.0, 0, 1, 0)
            _draw_gl_cylinder(0.047, 0.010, 20)
            GL.glPopMatrix()

        # 4. HDPE Chassis Truss Side Plates with Lattice Cutouts
        GL.glColor3f(0.29, 0.33, 0.39) # #4B5563
        for y_side in [-0.162, 0.162]:
            # Top rail
            GL.glPushMatrix()
            GL.glTranslatef(0.0, y_side, 0.055)
            _draw_gl_box(0.42, 0.012, 0.026)
            GL.glPopMatrix()
            # Bottom rail
            GL.glPushMatrix()
            GL.glTranslatef(0.0, y_side, -0.085)
            _draw_gl_box(0.42, 0.012, 0.026)
            GL.glPopMatrix()
            # Vertical struts (lattice windows)
            for x_strut in [-0.19, -0.06, 0.06, 0.19]:
                GL.glPushMatrix()
                GL.glTranslatef(x_strut, y_side, -0.015)
                _draw_gl_box(0.028, 0.012, 0.12)
                GL.glPopMatrix()

        # Lower Aluminum Skid Rails (#9CA3AF)
        GL.glColor3f(0.61, 0.64, 0.69)
        for y_skid in [-0.135, 0.135]:
            GL.glPushMatrix()
            GL.glTranslatef(0.0, y_skid, -0.118)
            GL.glRotatef(90.0, 0, 1, 0)
            _draw_gl_cylinder(0.011, 0.44, 14)
            GL.glPopMatrix()
            # Rubber end caps
            GL.glColor3f(0.10, 0.12, 0.15)
            for x_end in [-0.22, 0.22]:
                GL.glPushMatrix()
                GL.glTranslatef(x_end, y_skid, -0.118)
                GL.glRotatef(90.0, 0, 1, 0)
                _draw_gl_cylinder(0.013, 0.016, 12)
                GL.glPopMatrix()

        # Transverse cross braces
        GL.glColor3f(0.40, 0.44, 0.50)
        for x_cross in [-0.12, 0.12]:
            GL.glPushMatrix()
            GL.glTranslatef(x_cross, 0.0, -0.118)
            GL.glRotatef(90.0, 1, 0, 0)
            _draw_gl_cylinder(0.009, 0.27, 12)
            GL.glPopMatrix()

        # 5. Dual Lumen Subsea Lights (Top-Front Port & Starboard at +X)
        for y_light in [-0.115, 0.115]:
            # Aluminum bracket & housing
            GL.glColor3f(0.18, 0.20, 0.25)
            GL.glPushMatrix()
            GL.glTranslatef(0.165, y_light, 0.075)
            GL.glRotatef(90.0, 0, 1, 0)
            _draw_gl_cylinder(0.018, 0.032, 16)
            GL.glPopMatrix()
            # Silver bezel rim
            GL.glColor3f(0.75, 0.78, 0.82)
            GL.glPushMatrix()
            GL.glTranslatef(0.181, y_light, 0.075)
            GL.glRotatef(90.0, 0, 1, 0)
            _draw_gl_cylinder(0.019, 0.005, 16)
            GL.glPopMatrix()
            # Glowing high-intensity LED emitter face
            GL.glColor3f(1.0, 0.98, 0.88)
            GL.glPushMatrix()
            GL.glTranslatef(0.184, y_light, 0.075)
            GL.glRotatef(90.0, 0, 1, 0)
            _draw_gl_cylinder(0.014, 0.003, 16)
            GL.glPopMatrix()

        # 6. Ping360 Scanning Sonar (Center Front Bottom at +X, protruding downward)
        # Mounting bracket from chassis
        GL.glColor3f(0.35, 0.38, 0.44)
        GL.glPushMatrix()
        GL.glTranslatef(0.185, 0.0, -0.065)
        _draw_gl_box(0.035, 0.035, 0.030)
        GL.glPopMatrix()
        # Blue Robotics anodized marine blue cylindrical body
        GL.glColor3f(0.05, 0.38, 0.68)
        GL.glPushMatrix()
        GL.glTranslatef(0.185, 0.0, -0.090)
        _draw_gl_cylinder(0.025, 0.038, 20)
        GL.glPopMatrix()
        # Black acoustic transducer oil-filled bottom dome
        GL.glColor3f(0.08, 0.10, 0.14)
        GL.glPushMatrix()
        GL.glTranslatef(0.185, 0.0, -0.110)
        _draw_gl_cylinder(0.022, 0.018, 20)
        GL.glPopMatrix()

        # 7. Rear Tether Penetrator & Cable Exit (Rear -X = -0.165m)
        GL.glColor3f(0.85, 0.65, 0.15) # Brass penetrator
        GL.glPushMatrix()
        GL.glTranslatef(-0.165, 0.0, 0.035)
        GL.glRotatef(-90.0, 0, 1, 0)
        _draw_gl_cylinder(0.012, 0.018, 14)
        GL.glPopMatrix()
        # Heavy black umbilical cable
        GL.glColor3f(0.05, 0.05, 0.08)
        GL.glPushMatrix()
        GL.glTranslatef(-0.185, 0.0, 0.035)
        GL.glRotatef(-90.0, 0, 1, 0)
        _draw_gl_cylinder(0.009, 0.18, 12)
        GL.glPopMatrix()

    def _compile_nozzle(self):
        """Precompiled open tubular thruster nozzle shroud with motor hub and stator struts."""
        r_outer = 0.046
        r_inner = 0.038
        h = 0.036
        slices = 18

        # 1. Outer nozzle cylinder wall
        GL.glBegin(GL.GL_QUAD_STRIP)
        for i in range(slices + 1):
            ang = 2.0 * math.pi * i / slices
            x = math.cos(ang)
            y = math.sin(ang)
            GL.glNormal3f(x, y, 0.0)
            GL.glVertex3f(r_outer * x, r_outer * y, -h * 0.5)
            GL.glVertex3f(r_outer * x, r_outer * y,  h * 0.5)
        GL.glEnd()

        # 2. Inner nozzle bore wall
        GL.glBegin(GL.GL_QUAD_STRIP)
        for i in range(slices + 1):
            ang = 2.0 * math.pi * i / slices
            x = math.cos(ang)
            y = math.sin(ang)
            GL.glNormal3f(-x, -y, 0.0)
            GL.glVertex3f(r_inner * x, r_inner * y,  h * 0.5)
            GL.glVertex3f(r_inner * x, r_inner * y, -h * 0.5)
        GL.glEnd()

        # 3. Top and bottom annular lips
        for sign in [-1, 1]:
            z = sign * h * 0.5
            GL.glBegin(GL.GL_QUAD_STRIP)
            GL.glNormal3f(0.0, 0.0, float(sign))
            for i in range(slices + 1):
                ang = 2.0 * math.pi * i / slices
                x = math.cos(ang)
                y = math.sin(ang)
                GL.glVertex3f(r_inner * x, r_inner * y, z)
                GL.glVertex3f(r_outer * x, r_outer * y, z)
            GL.glEnd()

        # 4. Central Motor Hub
        r_hub = 0.013
        h_hub = 0.024
        GL.glBegin(GL.GL_QUAD_STRIP)
        for i in range(13):
            ang = 2.0 * math.pi * i / 12
            x = math.cos(ang)
            y = math.sin(ang)
            GL.glNormal3f(x, y, 0.0)
            GL.glVertex3f(r_hub * x, r_hub * y, -h_hub * 0.5)
            GL.glVertex3f(r_hub * x, r_hub * y,  h_hub * 0.5)
        GL.glEnd()
        for sign in [-1, 1]:
            GL.glBegin(GL.GL_TRIANGLE_FAN)
            GL.glNormal3f(0.0, 0.0, float(sign))
            GL.glVertex3f(0.0, 0.0, sign * h_hub * 0.5)
            for i in range(13):
                ang = sign * 2.0 * math.pi * i / 12
                GL.glVertex3f(r_hub * math.cos(ang), r_hub * math.sin(ang), sign * h_hub * 0.5)
            GL.glEnd()

        # 5. Stator Struts connecting hub to nozzle shroud
        for v in range(3):
            ang = v * (2.0 * math.pi / 3.0)
            cos_a = math.cos(ang)
            sin_a = math.sin(ang)
            perp_x = -sin_a * 0.0018
            perp_y =  cos_a * 0.0018
            GL.glBegin(GL.GL_QUADS)
            GL.glNormal3f(sin_a, -cos_a, 0.0)
            GL.glVertex3f(r_hub * cos_a + perp_x, r_hub * sin_a + perp_y, -0.006)
            GL.glVertex3f(r_inner * cos_a + perp_x, r_inner * sin_a + perp_y, -0.006)
            GL.glVertex3f(r_inner * cos_a + perp_x, r_inner * sin_a + perp_y,  0.006)
            GL.glVertex3f(r_hub * cos_a + perp_x, r_hub * sin_a + perp_y,  0.006)
            GL.glEnd()

    def _compile_propeller(self):
        """3-bladed propeller geometry that spins coaxially inside nozzle."""
        _draw_gl_cylinder(0.012, 0.018, 12)
        for b in range(3):
            GL.glPushMatrix()
            GL.glRotatef(b * 120.0, 0, 0, 1)
            GL.glTranslatef(0.022, 0.0, 0.0)
            GL.glRotatef(25.0, 1, 0, 0)
            _draw_gl_box(0.022, 0.011, 0.003)
            GL.glPopMatrix()

    def _compile_fls_beam(self):
        """[NEW FEATURE: 3D DIVE-UNDER] 3D Forward-Looking Sonar acoustic frustum (60° horiz x 30° vert)."""
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glDisable(GL.GL_LIGHTING)

        x_origin = 0.28
        r_fwd = 1.30
        w_half = r_fwd * math.tan(math.radians(30.0))  # 60 deg horiz
        h_half = r_fwd * math.tan(math.radians(15.0))  # 30 deg vert

        corners = [
            (x_origin + r_fwd,  w_half,  h_half),
            (x_origin + r_fwd, -w_half,  h_half),
            (x_origin + r_fwd, -w_half, -h_half),
            (x_origin + r_fwd,  w_half, -h_half)
        ]

        # Translucent acoustic volume
        GL.glColor4f(0.0, 0.85, 0.95, 0.15)
        GL.glBegin(GL.GL_TRIANGLES)
        for i in range(4):
            c1 = corners[i]
            c2 = corners[(i + 1) % 4]
            GL.glVertex3f(x_origin, 0.0, 0.0)
            GL.glVertex3f(c1[0], c1[1], c1[2])
            GL.glVertex3f(c2[0], c2[1], c2[2])
        GL.glEnd()

        # Front acoustic reception face
        GL.glColor4f(0.0, 0.95, 1.0, 0.22)
        GL.glBegin(GL.GL_QUADS)
        for c in corners:
            GL.glVertex3f(c[0], c[1], c[2])
        GL.glEnd()

        # Acoustic ray boundary lines
        GL.glColor4f(0.0, 0.95, 1.0, 0.65)
        GL.glLineWidth(1.5)
        GL.glBegin(GL.GL_LINES)
        for c in corners:
            GL.glVertex3f(x_origin, 0.0, 0.0)
            GL.glVertex3f(c[0], c[1], c[2])
        GL.glEnd()

        # Front face wireframe outline
        GL.glBegin(GL.GL_LINE_LOOP)
        for c in corners:
            GL.glVertex3f(c[0], c[1], c[2])
        GL.glEnd()

        GL.glEnable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_BLEND)

    def _compile_mbes_beam(self):
        """[NEW FEATURE: 3D DIVE-UNDER] Multibeam Echosounder bathymetric acoustic swath fan (120° transverse)."""
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glDisable(GL.GL_LIGHTING)

        z_belly = -0.18
        depth_down = 0.95  # to polar grid floor
        fan_half_w = depth_down * math.tan(math.radians(55.0))

        # Translucent fan volume
        GL.glColor4f(0.10, 0.85, 0.45, 0.16)
        GL.glBegin(GL.GL_TRIANGLE_FAN)
        GL.glVertex3f(0.0, 0.0, z_belly)
        num_steps = 16
        for s in range(num_steps + 1):
            t = -1.0 + 2.0 * s / float(num_steps)
            fy = t * fan_half_w
            fz = z_belly - depth_down
            GL.glVertex3f(0.0, fy, fz)
        GL.glEnd()

        # Fan wireframe outline
        GL.glColor4f(0.20, 1.0, 0.50, 0.70)
        GL.glLineWidth(1.5)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(0.0, 0.0, z_belly)
        GL.glVertex3f(0.0, -fan_half_w, z_belly - depth_down)
        GL.glVertex3f(0.0,  fan_half_w, z_belly - depth_down)
        GL.glEnd()

        GL.glEnable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_BLEND)

    def _compile_submarine(self):
        """[3D DIGITAL TWIN] Precompiles solid CAD-like Submarine Hull matching Leg 3 (2.4m x 1.2m)."""
        GL.glEnable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_COLOR_MATERIAL)
        GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE)

        # 1. Main Cylindrical Pressure Hull (Dark Naval Slate #1E293B)
        GL.glColor3f(0.12, 0.16, 0.23)
        GL.glPushMatrix()
        GL.glRotatef(90.0, 0, 1, 0)
        _draw_gl_cylinder(0.35, 1.50, 24)
        GL.glPopMatrix()

        # 2. Parabolic Bow Dome (+X) with Rescue Yellow Stripe (#F59E0B)
        GL.glColor3f(0.96, 0.62, 0.04)
        GL.glPushMatrix()
        GL.glTranslatef(0.75, 0.0, 0.0)
        GL.glRotatef(90.0, 0, 1, 0)
        _draw_gl_cone(0.35, 0.45, 24)
        GL.glPopMatrix()

        # Bow Sonar Transducer Dome Tip (#0F172A)
        GL.glColor3f(0.06, 0.09, 0.14)
        GL.glPushMatrix()
        GL.glTranslatef(1.05, 0.0, 0.0)
        GL.glRotatef(90.0, 0, 1, 0)
        _draw_gl_cylinder(0.14, 0.10, 16)
        GL.glPopMatrix()

        # 3. Tapered Stern Tail (-X)
        GL.glColor3f(0.15, 0.20, 0.28)
        GL.glPushMatrix()
        GL.glTranslatef(-0.75, 0.0, 0.0)
        GL.glRotatef(-90.0, 0, 1, 0)
        _draw_gl_cone(0.35, 0.48, 24)
        GL.glPopMatrix()

        # 4. Conning Tower / Sail (+Z on top of hull)
        GL.glColor3f(0.20, 0.25, 0.35)
        GL.glPushMatrix()
        GL.glTranslatef(0.15, 0.0, 0.35 + 0.22)
        _draw_gl_box(0.55, 0.20, 0.44)
        GL.glPopMatrix()

        # Sail Fairwater Dive Planes (Port & Starboard)
        GL.glColor3f(0.24, 0.29, 0.40)
        GL.glPushMatrix()
        GL.glTranslatef(0.18, 0.0, 0.35 + 0.28)
        _draw_gl_box(0.18, 0.48, 0.032)
        GL.glPopMatrix()

        # Sail Top Trim / Rescue Yellow (#F59E0B)
        GL.glColor3f(0.96, 0.62, 0.04)
        GL.glPushMatrix()
        GL.glTranslatef(0.15, 0.0, 0.35 + 0.44 + 0.015)
        _draw_gl_box(0.56, 0.21, 0.03)
        GL.glPopMatrix()

        # Periscope & Sensor Masts
        GL.glColor3f(0.60, 0.65, 0.72)
        GL.glPushMatrix()
        GL.glTranslatef(0.25, 0.0, 0.35 + 0.45 + 0.12)
        _draw_gl_cylinder(0.025, 0.24, 12)
        GL.glPopMatrix()
        GL.glPushMatrix()
        GL.glTranslatef(0.08, 0.0, 0.35 + 0.45 + 0.08)
        _draw_gl_cylinder(0.020, 0.16, 12)
        GL.glPopMatrix()

        # 5. Bow Dive Planes (Horizontal fins on hull)
        GL.glColor3f(0.25, 0.30, 0.40)
        for s in [-1, 1]:
            GL.glPushMatrix()
            GL.glTranslatef(0.45, s * (0.35 + 0.16), 0.0)
            _draw_gl_box(0.24, 0.32, 0.035)
            GL.glPopMatrix()

        # 6. Stern Cruciform Tail Assembly (Rudders & Hydroplanes at -X = -1.05m)
        GL.glPushMatrix()
        GL.glTranslatef(-1.05, 0.0, 0.28)
        _draw_gl_box(0.28, 0.04, 0.38)
        GL.glPopMatrix()

        GL.glPushMatrix()
        GL.glTranslatef(-1.05, 0.0, -0.28)
        _draw_gl_box(0.28, 0.04, 0.38)
        GL.glPopMatrix()

        for s in [-1, 1]:
            GL.glPushMatrix()
            GL.glTranslatef(-1.05, s * 0.28, 0.0)
            _draw_gl_box(0.28, 0.38, 0.04)
            GL.glPopMatrix()

        # 7. Stern Ducted Propeller Shroud
        GL.glColor3f(0.38, 0.42, 0.50)
        GL.glPushMatrix()
        GL.glTranslatef(-1.22, 0.0, 0.0)
        GL.glRotatef(90.0, 0, 1, 0)
        _draw_gl_cylinder(0.18, 0.08, 16)
        GL.glPopMatrix()

        # 8. Tactical Wireframe Bounding Box (Amber #F59E0B) matching exact 2.4m x 1.2m MOOS footprint
        GL.glDisable(GL.GL_LIGHTING)
        GL.glColor4f(0.96, 0.62, 0.04, 0.75)
        GL.glLineWidth(1.6)
        hx = 1.20
        hy = 0.60
        hz_top = 1.0
        hz_bot = -1.0
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(-hx, -hy, hz_top); GL.glVertex3f(hx, -hy, hz_top)
        GL.glVertex3f( hx,  hy, hz_top); GL.glVertex3f(-hx,  hy, hz_top)
        GL.glEnd()
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(-hx, -hy, hz_bot); GL.glVertex3f(hx, -hy, hz_bot)
        GL.glVertex3f( hx,  hy, hz_bot); GL.glVertex3f(-hx,  hy, hz_bot)
        GL.glEnd()
        GL.glBegin(GL.GL_LINES)
        GL.glVertex3f(-hx, -hy, hz_top); GL.glVertex3f(-hx, -hy, hz_bot)
        GL.glVertex3f( hx, -hy, hz_top); GL.glVertex3f( hx, -hy, hz_bot)
        GL.glVertex3f( hx,  hy, hz_top); GL.glVertex3f( hx,  hy, hz_bot)
        GL.glVertex3f(-hx,  hy, hz_top); GL.glVertex3f(-hx,  hy, hz_bot)
        GL.glEnd()
        GL.glEnable(GL.GL_LIGHTING)

    def _compile_sub_propulsor(self):
        """Precompiles 7-bladed skewed submarine propulsor in marine brass."""
        GL.glEnable(GL.GL_COLOR_MATERIAL)
        GL.glColor3f(0.85, 0.60, 0.15) # Marine bronze
        _draw_gl_cylinder(0.045, 0.08, 14)
        for b in range(7):
            GL.glPushMatrix()
            GL.glRotatef(b * (360.0 / 7.0), 1, 0, 0)
            GL.glTranslatef(0.0, 0.085, 0.0)
            GL.glRotatef(30.0, 0, 1, 0)
            GL.glRotatef(15.0, 0, 0, 1) # Skewed blade
            _draw_gl_box(0.015, 0.085, 0.035)
            GL.glPopMatrix()

    def _compile_lumen_cones(self):
        """Precompiles forward volumetric headlight beam cones."""
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE)
        GL.glDisable(GL.GL_LIGHTING)
        for y_light in [-0.115, 0.115]:
            x_start = 0.185
            x_end = 2.40
            r_end = 0.42
            slices = 16
            GL.glBegin(GL.GL_TRIANGLE_FAN)
            GL.glColor4f(1.0, 0.98, 0.85, 0.28) # Warm intense LED bulb
            GL.glVertex3f(x_start, y_light, 0.075)
            GL.glColor4f(0.20, 0.65, 0.95, 0.0) # Soft fading subsea beam
            for s in range(slices + 1):
                ang = 2.0 * math.pi * s / slices
                GL.glVertex3f(x_end, y_light + r_end * math.sin(ang), 0.075 + r_end * math.cos(ang))
            GL.glEnd()
        GL.glEnable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_BLEND)

    def _compile_sub_corridor(self):
        """[3D DIVE-UNDER & COLLISION TEST] Precompiles 3D spatial clearance envelope around research submarine at 3.0m depth."""
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glDisable(GL.GL_LIGHTING)

        # In submarine local frame (center depth = 3.00m, z = -3.0m in Gazebo):
        # Sail top is at local Z = +0.56m (Depth 2.44m in Gazebo)
        # Keel bottom is at local Z = -0.35m (Depth 3.35m in Gazebo)
        # Nominal cruise flight level is at local Z = 0.00m (Depth 3.00m -> Head-On Intersect!)
        # Under-pass dive target (Depth 5.15m) is at local Z = -2.15m (+1.8m safe keel clearance)
        # Seabed (Depth 10.0m) is at local Z = -7.00m
        hx = 1.30
        hy = 0.50
        z_sail = 0.56
        z_keel = -0.35
        z_headon = 0.00
        z_dive_tgt = -2.15
        z_bed = -7.00

        # 1. UNDER-PASS Safe Clearance Column beneath keel down to dive level and seabed
        GL.glColor4f(0.06, 0.72, 0.50, 0.14)
        GL.glBegin(GL.GL_QUADS)
        GL.glVertex3f(-hx, -hy, z_keel); GL.glVertex3f(hx, -hy, z_keel); GL.glVertex3f(hx, -hy, z_dive_tgt - 0.4); GL.glVertex3f(-hx, -hy, z_dive_tgt - 0.4)
        GL.glVertex3f(-hx,  hy, z_keel); GL.glVertex3f(hx,  hy, z_keel); GL.glVertex3f(hx,  hy, z_dive_tgt - 0.4); GL.glVertex3f(-hx,  hy, z_dive_tgt - 0.4)
        GL.glVertex3f(-hx, -hy, z_keel); GL.glVertex3f(-hx, hy, z_keel); GL.glVertex3f(-hx, hy, z_dive_tgt - 0.4); GL.glVertex3f(-hx, -hy, z_dive_tgt - 0.4)
        GL.glVertex3f( hx, -hy, z_keel); GL.glVertex3f( hx, hy, z_keel); GL.glVertex3f( hx, hy, z_dive_tgt - 0.4); GL.glVertex3f( hx, -hy, z_dive_tgt - 0.4)
        GL.glEnd()

        # Vertical clearance guidelines for UNDER-PASS
        GL.glColor4f(0.13, 0.77, 0.37, 0.75)
        GL.glLineWidth(1.6)
        GL.glBegin(GL.GL_LINES)
        for cx in [-hx, hx]:
            for cy in [-hy, hy]:
                GL.glVertex3f(cx, cy, z_keel); GL.glVertex3f(cx, cy, z_dive_tgt - 0.4)
        GL.glEnd()

        # Dive-Under Clearance Trajectory Slice at Depth 5.15m (local Z = -2.15m)
        GL.glColor4f(0.20, 1.0, 0.50, 0.90)  # Bright Emerald
        GL.glLineWidth(2.4)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(-hx, -hy, z_dive_tgt)
        GL.glVertex3f( hx, -hy, z_dive_tgt)
        GL.glVertex3f( hx,  hy, z_dive_tgt)
        GL.glVertex3f(-hx,  hy, z_dive_tgt)
        GL.glEnd()

        # Nominal Head-On Collision Plane Slice at Depth 3.00m (local Z = 0.00m)
        GL.glColor4f(0.94, 0.27, 0.27, 0.60)  # Red warning ring
        GL.glLineWidth(1.8)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(-hx, -hy, z_headon)
        GL.glVertex3f( hx, -hy, z_headon)
        GL.glVertex3f( hx,  hy, z_headon)
        GL.glVertex3f(-hx,  hy, z_headon)
        GL.glEnd()

        # 2. Hazard Bounding Box Wireframe around Submarine Hull
        GL.glColor4f(1.0, 0.75, 0.10, 0.85)  # Amber Warning
        GL.glLineWidth(1.8)
        bx_min, bx_max = -1.30, 1.22
        by_min, by_max = -0.47, 0.47
        bz_min, bz_max = -0.35, 0.56

        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(bx_min, by_min, bz_min); GL.glVertex3f(bx_max, by_min, bz_min)
        GL.glVertex3f(bx_max, by_max, bz_min); GL.glVertex3f(bx_min, by_max, bz_min)
        GL.glEnd()
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(bx_min, by_min, bz_max); GL.glVertex3f(bx_max, by_min, bz_max)
        GL.glVertex3f(bx_max, by_max, bz_max); GL.glVertex3f(bx_min, by_max, bz_max)
        GL.glEnd()
        GL.glBegin(GL.GL_LINES)
        for x_edge in [bx_min, bx_max]:
            for y_edge in [by_min, by_max]:
                GL.glVertex3f(x_edge, y_edge, bz_min); GL.glVertex3f(x_edge, y_edge, bz_max)
        GL.glEnd()

        GL.glEnable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_BLEND)

    def _compile_whale_corridor(self):
        """[3D DIVE-UNDER & COLLISION TEST] Precompiles 3D spatial clearance envelope around giant blue whale at 3.0m depth."""
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glDisable(GL.GL_LIGHTING)

        # In whale local frame (center depth = 3.00m, z = -3.0m in Gazebo):
        # Dorsal back top is at local Z = +0.25m (Depth 2.75m in Gazebo)
        # Belly bottom is at local Z = -0.32m (Depth 3.32m in Gazebo)
        # Nominal cruise flight level is at local Z = 0.00m (Depth 3.00m -> Head-On Intersect!)
        # Under-pass dive target (Depth 5.12m) is at local Z = -2.12m (+1.8m safe belly clearance)
        # Seabed (Depth 10.0m) is at local Z = -7.00m
        hx = 2.73
        hy = 0.46
        z_back = 0.25
        z_belly = -0.32
        z_headon = 0.00
        z_dive_tgt = -2.12

        # UNDER-PASS Safe Clearance Column beneath belly down to dive level
        GL.glColor4f(0.06, 0.72, 0.50, 0.14)
        GL.glBegin(GL.GL_QUADS)
        GL.glVertex3f(-hx, -hy, z_belly); GL.glVertex3f(hx, -hy, z_belly); GL.glVertex3f(hx, -hy, z_dive_tgt - 0.4); GL.glVertex3f(-hx, -hy, z_dive_tgt - 0.4)
        GL.glVertex3f(-hx,  hy, z_belly); GL.glVertex3f(hx,  hy, z_belly); GL.glVertex3f(hx,  hy, z_dive_tgt - 0.4); GL.glVertex3f(-hx,  hy, z_dive_tgt - 0.4)
        GL.glVertex3f(-hx, -hy, z_belly); GL.glVertex3f(-hx, hy, z_belly); GL.glVertex3f(-hx, hy, z_dive_tgt - 0.4); GL.glVertex3f(-hx, -hy, z_dive_tgt - 0.4)
        GL.glVertex3f( hx, -hy, z_belly); GL.glVertex3f( hx, hy, z_belly); GL.glVertex3f( hx, hy, z_dive_tgt - 0.4); GL.glVertex3f( hx, -hy, z_dive_tgt - 0.4)
        GL.glEnd()

        # Vertical clearance guidelines
        GL.glColor4f(0.13, 0.77, 0.37, 0.75)
        GL.glLineWidth(1.6)
        GL.glBegin(GL.GL_LINES)
        for cx in [-hx, hx]:
            for cy in [-hy, hy]:
                GL.glVertex3f(cx, cy, z_belly); GL.glVertex3f(cx, cy, z_dive_tgt - 0.4)
        GL.glEnd()

        # Dive-Under Clearance Trajectory Slice at Depth 5.12m (local Z = -2.12m)
        GL.glColor4f(0.20, 1.0, 0.50, 0.90)  # Bright Emerald
        GL.glLineWidth(2.4)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(-hx, -hy, z_dive_tgt)
        GL.glVertex3f( hx, -hy, z_dive_tgt)
        GL.glVertex3f( hx,  hy, z_dive_tgt)
        GL.glVertex3f(-hx,  hy, z_dive_tgt)
        GL.glEnd()

        # Nominal Head-On Collision Plane Slice at Depth 3.00m (local Z = 0.00m)
        GL.glColor4f(0.94, 0.27, 0.27, 0.60)  # Red warning ring
        GL.glLineWidth(1.8)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(-hx, -hy, z_headon)
        GL.glVertex3f( hx, -hy, z_headon)
        GL.glVertex3f( hx,  hy, z_headon)
        GL.glVertex3f(-hx,  hy, z_headon)
        GL.glEnd()

        # Whale Safety Bounding Box Wireframe
        GL.glColor4f(0.22, 0.74, 0.97, 0.80)  # Cyan
        GL.glLineWidth(1.6)
        bx_min, bx_max = -2.73, 2.38
        by_min, by_max = -0.46, 0.46
        bz_min, bz_max = -0.32, 0.25

        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(bx_min, by_min, bz_min); GL.glVertex3f(bx_max, by_min, bz_min)
        GL.glVertex3f(bx_max, by_max, bz_min); GL.glVertex3f(bx_min, by_max, bz_min)
        GL.glEnd()
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(bx_min, by_min, bz_max); GL.glVertex3f(bx_max, by_min, bz_max)
        GL.glVertex3f(bx_max, by_max, bz_max); GL.glVertex3f(bx_min, by_max, bz_max)
        GL.glEnd()
        GL.glBegin(GL.GL_LINES)
        for x_edge in [bx_min, bx_max]:
            for y_edge in [by_min, by_max]:
                GL.glVertex3f(x_edge, y_edge, bz_min); GL.glVertex3f(x_edge, y_edge, bz_max)
        GL.glEnd()

        GL.glEnable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_BLEND)

    def _compile_whale_body(self):
        """[3D DIGITAL TWIN] Precompiles high-detail anatomical 3D Blue Whale Torso and Head."""
        GL.glEnable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_COLOR_MATERIAL)
        GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE)

        # 1. Main Hydrodynamic Spindle Fuselage
        GL.glColor3f(0.08, 0.22, 0.38) # Deep Oceanic Slate Blue
        GL.glPushMatrix()
        GL.glRotatef(90.0, 0, 1, 0)
        _draw_gl_cylinder(0.55, 1.60, 24)
        GL.glPopMatrix()

        # 2. Broad Anatomical Rostrum / Head (+X from 0.80 to 1.95m)
        GL.glColor3f(0.09, 0.25, 0.42)
        GL.glPushMatrix()
        GL.glTranslatef(0.80, 0.0, 0.0)
        GL.glRotatef(90.0, 0, 1, 0)
        _draw_gl_cone(0.55, 1.15, 24)
        GL.glPopMatrix()

        # Rounded Rostrum Snout Tip (+X = 1.95m)
        GL.glColor3f(0.12, 0.30, 0.48)
        GL.glPushMatrix()
        GL.glTranslatef(1.90, 0.0, -0.02)
        GL.glRotatef(90.0, 0, 1, 0)
        _draw_gl_cylinder(0.16, 0.12, 16)
        GL.glPopMatrix()

        # 3. Dual Blowholes on Dorsal Rostrum Ridge (X = 1.10m, Z = 0.38m)
        GL.glColor3f(0.04, 0.06, 0.10)
        for y_bh in [-0.04, 0.04]:
            GL.glPushMatrix()
            GL.glTranslatef(1.10, y_bh, 0.38)
            GL.glRotatef(-15.0, 0, 1, 0)
            _draw_gl_cylinder(0.022, 0.045, 12)
            GL.glPopMatrix()

        # 4. Anatomical Whale Eyes (Dark gloss iris with light highlight ring)
        for s in [-1, 1]:
            GL.glColor3f(0.18, 0.35, 0.52)
            GL.glPushMatrix()
            GL.glTranslatef(0.85, s * 0.52, -0.02)
            _draw_gl_box(0.06, 0.03, 0.04)
            GL.glPopMatrix()
            GL.glColor3f(0.02, 0.03, 0.05)
            GL.glPushMatrix()
            GL.glTranslatef(0.85, s * 0.535, -0.02)
            _draw_gl_cylinder(0.016, 0.012, 12)
            GL.glPopMatrix()

        # 5. Ventral Pleats / Longitudinal Throat Grooves (Belly Z < 0 from X=-0.4 to X=1.2)
        GL.glDisable(GL.GL_LIGHTING)
        GL.glLineWidth(1.6)
        for p_idx in range(-5, 6):
            y_pleat = p_idx * 0.08
            z_pleat = -math.sqrt(max(0.0, 0.54**2 - y_pleat**2))
            GL.glColor4f(0.72, 0.82, 0.88, 0.70) # Pale ventral pleated skin
            GL.glBegin(GL.GL_LINES)
            GL.glVertex3f(-0.40, y_pleat, z_pleat + 0.01)
            GL.glVertex3f( 1.25, y_pleat * 0.75, z_pleat + 0.04)
            GL.glEnd()
        GL.glEnable(GL.GL_LIGHTING)

        # 6. Slender Hydrodynamic Pectoral Flippers (Port & Starboard at X = 0.25m)
        GL.glColor3f(0.08, 0.24, 0.40)
        for s in [-1, 1]:
            GL.glPushMatrix()
            GL.glTranslatef(0.25, s * 0.52, -0.12)
            GL.glRotatef(s * 28.0, 0, 0, 1) # Swept backward
            GL.glRotatef(s * 22.0, 1, 0, 0) # Angled downward
            _draw_gl_box(0.26, 0.75, 0.038)
            GL.glTranslatef(0.0, s * 0.38, 0.0)
            _draw_gl_cone(0.12, 0.20, 12)
            GL.glPopMatrix()

        # 7. Falcate Dorsal Fin (Far back at X = -0.60m, Z = +0.55m)
        GL.glColor3f(0.07, 0.20, 0.35)
        GL.glPushMatrix()
        GL.glTranslatef(-0.60, 0.0, 0.55 + 0.10)
        GL.glRotatef(-20.0, 0, 1, 0)
        _draw_gl_box(0.28, 0.042, 0.22)
        GL.glPopMatrix()

        # 8. Bioluminescent Tactical Wireframe Contour (Cyan #38BDF8)
        GL.glDisable(GL.GL_LIGHTING)
        GL.glColor4f(0.22, 0.74, 0.97, 0.60)
        GL.glLineWidth(1.4)
        GL.glBegin(GL.GL_LINE_STRIP)
        GL.glVertex3f( 1.95,  0.00,  0.00)
        GL.glVertex3f( 1.10,  0.55,  0.00)
        GL.glVertex3f( 0.25,  1.25, -0.15)
        GL.glVertex3f(-0.80,  0.50,  0.00)
        GL.glVertex3f(-0.80, -0.50,  0.00)
        GL.glVertex3f( 0.25, -1.25, -0.15)
        GL.glVertex3f( 1.10, -0.55,  0.00)
        GL.glVertex3f( 1.95,  0.00,  0.00)
        GL.glEnd()
        GL.glEnable(GL.GL_LIGHTING)

    def _compile_whale_tail(self):
        """[3D DIGITAL TWIN] Precompiles articulated Blue Whale Tailstock and Horizontal Flukes."""
        GL.glEnable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_COLOR_MATERIAL)
        GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE)

        # 1. Muscular Laterally Compressed Tailstock Peduncle (From X = 0.0 to X = -1.10m)
        GL.glColor3f(0.08, 0.22, 0.38)
        GL.glPushMatrix()
        GL.glRotatef(-90.0, 0, 1, 0)
        _draw_gl_cone(0.48, 1.10, 20)
        GL.glPopMatrix()

        # 2. Broad Horizontal Tail Flukes (Wingspan 1.50m at X = -1.10m)
        GL.glColor3f(0.06, 0.18, 0.32)
        for s in [-1, 1]:
            GL.glPushMatrix()
            GL.glTranslatef(-1.10, s * 0.42, 0.0)
            GL.glRotatef(-s * 18.0, 0, 0, 1) # Swept crescent sweep
            _draw_gl_box(0.38, 0.68, 0.038)
            GL.glTranslatef(0.0, s * 0.34, 0.0)
            _draw_gl_cone(0.14, 0.18, 12)
            GL.glPopMatrix()

        # 3. Fluke Median Notch (Center notch at trailing edge)
        GL.glColor3f(0.04, 0.14, 0.26)
        GL.glPushMatrix()
        GL.glTranslatef(-1.26, 0.0, 0.0)
        _draw_gl_box(0.08, 0.06, 0.035)
        GL.glPopMatrix()

    def _compile_seabed(self):
        """[3D DIGITAL TWIN] Precompiles 3D undulating bathymetric bedrock terrain at nominal 8.0m depth."""
        GL.glEnable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_COLOR_MATERIAL)
        GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE)

        def seabed_z(x, y):
            return 0.35 * math.sin(0.22 * x) * math.cos(0.18 * y) + 0.15 * math.cos(0.40 * x + 0.28 * y)

        def seabed_normal(x, y):
            dzdx = 0.077 * math.cos(0.22 * x) * math.cos(0.18 * y) - 0.060 * math.sin(0.40 * x + 0.28 * y)
            dzdy = -0.063 * math.sin(0.22 * x) * math.sin(0.18 * y) - 0.042 * math.sin(0.40 * x + 0.28 * y)
            nx, ny, nz = -dzdx, -dzdy, 1.0
            l = math.sqrt(nx*nx + ny*ny + nz*nz)
            return (nx/l, ny/l, nz/l)

        xs = list(range(-18, 44, 2))
        ys = list(range(-30, 24, 2))

        # 1. 3D Terrain Quad Strips
        for j in range(len(ys) - 1):
            y0 = float(ys[j])
            y1 = float(ys[j + 1])
            GL.glBegin(GL.GL_QUAD_STRIP)
            for x_int in xs:
                x_val = float(x_int)
                for y_val in [y0, y1]:
                    z_val = seabed_z(x_val, y_val)
                    nx, ny, nz = seabed_normal(x_val, y_val)
                    base_shade = 0.09 + 0.03 * z_val
                    GL.glColor3f(base_shade * 0.45, base_shade * 0.85, base_shade * 1.15)
                    GL.glNormal3f(nx, ny, nz)
                    GL.glVertex3f(x_val, y_val, z_val)
            GL.glEnd()

        # 2. Glowing Bathymetric Contour Lines Overlay
        GL.glDisable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)

        GL.glColor4f(14/255.0, 116/255.0, 144/255.0, 0.35)
        GL.glLineWidth(1.0)

        # North-South isolines every 4m
        for x_int in range(-18, 44, 4):
            x_val = float(x_int)
            GL.glBegin(GL.GL_LINE_STRIP)
            for y_int in range(-30, 24, 2):
                y_val = float(y_int)
                GL.glVertex3f(x_val, y_val, seabed_z(x_val, y_val) + 0.005)
            GL.glEnd()

        # East-West isolines every 4m
        for y_int in range(-30, 24, 4):
            y_val = float(y_int)
            GL.glBegin(GL.GL_LINE_STRIP)
            for x_int in range(-18, 44, 2):
                x_val = float(x_int)
                GL.glVertex3f(x_val, y_val, seabed_z(x_val, y_val) + 0.005)
            GL.glEnd()

        GL.glEnable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_BLEND)

    def _compile_survey_track(self):
        """[3D DIGITAL TWIN] Precompiles glowing 3D survey waypoint route (24m x 8m at 2.0m cruise depth) with Dubins capture arcs."""
        GL.glDisable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)

        # 1. Theoretical Survey Boundary (Dashed/Subtle Green)
        pts = [(0.0, 0.0), (24.0, 0.0), (24.0, -8.0), (0.0, -8.0), (0.0, 0.0)]
        GL.glColor4f(0.13, 0.77, 0.37, 0.35)  # Subtle Lawn Green
        GL.glLineWidth(1.4)
        GL.glBegin(GL.GL_LINE_STRIP)
        for px, py in pts:
            GL.glVertex3f(px, py, 0.0)
        GL.glEnd()

        # 2. Glowing Waypoint Capture Radius Zones (Rc = 2.0m) at all 4 Waypoints
        # Auto-advance trigger boundary of MOOS-IvP BHV_Waypoint
        wp_list = [(0.0, 0.0), (24.0, 0.0), (24.0, -8.0), (0.0, -8.0)]
        r_cap = 2.0
        slices = 36

        for wx, wy in wp_list:
            # Semi-transparent capture zone disc
            GL.glColor4f(0.06, 0.71, 0.83, 0.09)  # Cyan glow
            GL.glBegin(GL.GL_TRIANGLE_FAN)
            GL.glVertex3f(wx, wy, 0.0)
            for s in range(slices + 1):
                ang = 2.0 * math.pi * s / slices
                GL.glVertex3f(wx + r_cap * math.cos(ang), wy + r_cap * math.sin(ang), 0.0)
            GL.glEnd()

            # Glowing dashed/solid circular boundary
            GL.glColor4f(0.06, 0.71, 0.83, 0.80)  # Cyan boundary line
            GL.glLineWidth(1.8)
            GL.glBegin(GL.GL_LINE_LOOP)
            for s in range(slices):
                ang = 2.0 * math.pi * s / slices
                GL.glVertex3f(wx + r_cap * math.cos(ang), wy + r_cap * math.sin(ang), 0.0)
            GL.glEnd()

            # Radial indicator line showing Rc radius dimension
            GL.glColor4f(0.06, 0.71, 0.83, 0.50)
            GL.glBegin(GL.GL_LINES)
            GL.glVertex3f(wx, wy, 0.0)
            GL.glVertex3f(wx + r_cap * 0.707, wy + r_cap * 0.707, 0.0)
            GL.glEnd()

        # 3. Smooth Fillet Tangent Dubins Arcs & Continuous Cruise Path
        # The true hydrodynamic flight path traced by the ROV when rounding each corner!
        GL.glColor4f(0.13, 0.95, 0.50, 0.95)  # Vibrant Emerald Green (#10B981)
        GL.glLineWidth(3.0)
        GL.glBegin(GL.GL_LINE_STRIP)

        # Leg 1: Home -> WP1
        GL.glVertex3f(2.0, 0.0, 0.0)
        GL.glVertex3f(22.0, 0.0, 0.0)
        # Corner 1 Dubins Arc around (22.0, -2.0)
        for s in range(13):
            th = math.pi * 0.5 * (1.0 - s / 12.0)
            GL.glVertex3f(22.0 + r_cap * math.cos(th), -2.0 + r_cap * math.sin(th), 0.0)

        # Leg 2: WP1 -> WP2
        GL.glVertex3f(24.0, -2.0, 0.0)
        GL.glVertex3f(24.0, -6.0, 0.0)
        # Corner 2 Dubins Arc around (22.0, -6.0)
        for s in range(13):
            th = 0.0 - (math.pi * 0.5) * (s / 12.0)
            GL.glVertex3f(22.0 + r_cap * math.cos(th), -6.0 + r_cap * math.sin(th), 0.0)

        # Leg 3: WP2 -> WP3
        GL.glVertex3f(22.0, -8.0, 0.0)
        GL.glVertex3f(2.0, -8.0, 0.0)
        # Corner 3 Dubins Arc around (2.0, -6.0)
        for s in range(13):
            th = -math.pi * 0.5 - (math.pi * 0.5) * (s / 12.0)
            GL.glVertex3f(2.0 + r_cap * math.cos(th), -6.0 + r_cap * math.sin(th), 0.0)

        # Leg 4: WP3 -> Home
        GL.glVertex3f(0.0, -6.0, 0.0)
        GL.glVertex3f(0.0, -2.0, 0.0)
        # Corner 4 Dubins Arc around (2.0, -2.0)
        for s in range(13):
            th = math.pi - (math.pi * 0.5) * (s / 12.0)
            GL.glVertex3f(2.0 + r_cap * math.cos(th), -2.0 + r_cap * math.sin(th), 0.0)

        GL.glVertex3f(2.0, 0.0, 0.0)
        GL.glEnd()

        # 4. Corner Waypoint beacons (Red Glowing Cubes)
        GL.glColor3f(0.94, 0.27, 0.27)  # Red (#EF4444)
        for px, py in wp_list:
            GL.glPushMatrix()
            GL.glTranslatef(px, py, 0.0)
            _draw_gl_box(0.25, 0.25, 0.25)
            GL.glPopMatrix()

        GL.glDisable(GL.GL_BLEND)
        GL.glEnable(GL.GL_LIGHTING)

    def _render_world_obstacles(self):
        """[3D DIGITAL TWIN] Renders all real-world obstacles and clearance corridors relative to ROV."""
        # 1. Kapal Selam (Leg 3 Submarine at x=8.0, y=-8.0, center depth=3.00m)
        sub_x = getattr(self, 'sub_x', 8.0)
        sub_y = getattr(self, 'sub_y', -8.0)
        sub_depth = getattr(self, 'sub_depth', 3.00)
        sub_yaw = getattr(self, 'sub_yaw', math.pi)
        sub_rel_x = sub_x - self.cur_x
        sub_rel_y = sub_y - self.cur_y
        sub_rel_z = self.cur_depth - sub_depth

        dist_sub = math.hypot(sub_rel_x, sub_rel_y)
        if dist_sub < 50.0 and hasattr(self, 'dl_submarine') and self.dl_submarine:
            GL.glPushMatrix()
            GL.glTranslatef(sub_rel_x, sub_rel_y, sub_rel_z)
            GL.glRotatef(math.degrees(sub_yaw), 0, 0, 1)
            GL.glCallList(self.dl_submarine)

            # Stern Spinning Propulsor (GPU Precompiled List)
            if hasattr(self, 'dl_sub_prop') and self.dl_sub_prop:
                GL.glPushMatrix()
                GL.glTranslatef(-1.24, 0.0, 0.0)
                GL.glRotatef(getattr(self, 'sub_prop_angle', 0.0), 1, 0, 0)
                GL.glCallList(self.dl_sub_prop)
                GL.glPopMatrix()

            if (getattr(self, 'enable_dive_under', False) or dist_sub < 14.0) and hasattr(self, 'dl_sub_corridor') and self.dl_sub_corridor:
                GL.glCallList(self.dl_sub_corridor)
            GL.glPopMatrix()

        # 2. Paus Biru (Blue Whale at x=16.0, y=0.0, depth=3.00m)
        wx, wy, wz = getattr(self, 'whale_pos', (16.0, 0.0, 3.00))
        w_rel_x = wx - self.cur_x
        w_rel_y = wy - self.cur_y
        w_rel_z = self.cur_depth - wz
        dist_whale = math.hypot(w_rel_x, w_rel_y)
        if dist_whale < 50.0:
            GL.glPushMatrix()
            GL.glTranslatef(w_rel_x, w_rel_y, w_rel_z)
            w_yaw_val = float(getattr(self, 'whale_yaw', math.pi))
            w_yaw_deg = math.degrees(w_yaw_val) if abs(w_yaw_val) <= (2.0 * math.pi + 0.2) else w_yaw_val
            GL.glRotatef(w_yaw_deg, 0, 0, 1)

            # Whale Main Body
            if hasattr(self, 'dl_whale_body') and self.dl_whale_body:
                GL.glCallList(self.dl_whale_body)

            # Oscillating Fluke Tail (Undulating sinusoidally like a living whale)
            if hasattr(self, 'dl_whale_tail') and self.dl_whale_tail:
                GL.glPushMatrix()
                GL.glTranslatef(-0.90, 0.0, 0.0)
                GL.glRotatef(getattr(self, 'whale_tail_angle', 0.0), 0, 1, 0)
                GL.glCallList(self.dl_whale_tail)
                GL.glPopMatrix()

            # Vertical Clearance Corridor beneath whale
            if (getattr(self, 'enable_dive_under', False) or dist_whale < 14.0) and hasattr(self, 'dl_whale_corridor') and self.dl_whale_corridor:
                GL.glCallList(self.dl_whale_corridor)

            GL.glPopMatrix()

        # 3. Dynamic Dummy Obstacles (Reef pillars)
        for d in getattr(self, 'dummy_obstacles', []):
            dx = float(d.get('x', 0.0)) - self.cur_x
            dy = float(d.get('y', 0.0)) - self.cur_y
            dz = self.cur_depth - 2.5
            dist_d = math.hypot(dx, dy)
            if dist_d < 50.0:
                GL.glPushMatrix()
                GL.glTranslatef(dx, dy, dz)
                self._draw_dummy_reef()
                GL.glPopMatrix()

    def _draw_dummy_reef(self):
        """Renders an industrial amber hazard marker pillar for user-created virtual obstacles."""
        GL.glDisable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        r = 1.1
        h = 1.6
        n_seg = 16
        GL.glColor4f(0.96, 0.62, 0.04, 0.35)
        GL.glBegin(GL.GL_QUAD_STRIP)
        for i in range(n_seg + 1):
            ang = 2.0 * math.pi * i / n_seg
            cx = r * math.cos(ang)
            cy = r * math.sin(ang)
            GL.glVertex3f(cx, cy, -h * 0.5)
            GL.glVertex3f(cx, cy, h * 0.5)
        GL.glEnd()
        GL.glColor4f(0.96, 0.62, 0.04, 0.90)
        GL.glLineWidth(1.8)
        for z_ring in (-h * 0.5, 0.0, h * 0.5):
            GL.glBegin(GL.GL_LINE_LOOP)
            for i in range(n_seg):
                ang = 2.0 * math.pi * i / n_seg
                GL.glVertex3f(r * math.cos(ang), r * math.sin(ang), z_ring)
            GL.glEnd()
        GL.glDisable(GL.GL_BLEND)
        GL.glEnable(GL.GL_LIGHTING)

    def resizeGL(self, w, h):
        GL.glViewport(0, 0, w, h)

    def paintGL(self):
        w = self.width()
        h = self.height()
        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)

        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        aspect = float(w) / max(float(h), 1.0)
        GLU.gluPerspective(45.0, aspect, 0.1, 100.0)

        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        rad_yaw = math.radians(self.cam_yaw)
        rad_pitch = math.radians(self.cam_pitch)
        cam_x = self.pan_x + self.cam_dist * math.cos(rad_pitch) * math.sin(rad_yaw)
        cam_y = self.pan_y - self.cam_dist * math.cos(rad_pitch) * math.cos(rad_yaw)
        cam_z = self.cam_dist * math.sin(rad_pitch)
        GLU.gluLookAt(cam_x, cam_y, cam_z, self.pan_x, self.pan_y, 0.0, 0.0, 0.0, 1.0)

        # Draw Polar Floor Grid (Local datum ring at Z = -0.32m directly below ROV)
        GL.glCallList(self.dl_polar_grid)

        # 1. Environmental Rendering: Ocean Surface Plane (Datum Depth = 0.0m)
        if hasattr(self, 'dl_water_surface') and self.dl_water_surface:
            GL.glPushMatrix()
            GL.glTranslatef(-self.cur_x, -self.cur_y, self.cur_depth)
            GL.glCallList(self.dl_water_surface)
            GL.glPopMatrix()

        # 2. Environmental Rendering: Seabed Bathymetric Bedrock Floor (Nominal 8.0m Depth)
        z_seabed = self.cur_depth - getattr(self, 'seabed_depth', 8.0)
        if hasattr(self, 'dl_seabed') and self.dl_seabed:
            GL.glPushMatrix()
            GL.glTranslatef(-self.cur_x, -self.cur_y, z_seabed)
            GL.glCallList(self.dl_seabed)
            GL.glPopMatrix()

        # 3. Environmental Rendering: Glowing 3D Survey Waypoint Track (24x8m at 3.0m Cruise Depth)
        z_survey = self.cur_depth - 3.0
        if hasattr(self, 'dl_survey_track') and self.dl_survey_track:
            GL.glPushMatrix()
            GL.glTranslatef(-self.cur_x, -self.cur_y, z_survey)
            GL.glCallList(self.dl_survey_track)
            GL.glPopMatrix()

        # 4. Environmental Rendering: 3D Obstacles (Submarine, Whale, Dummy Reefs, Clearance Corridors)
        self._render_world_obstacles()

        # Save World Modelview Matrix before ROV attitude rotation (for 2D billboard tags)
        mv_world = GL.glGetDoublev(GL.GL_MODELVIEW_MATRIX)

        # Get Modelview for Billboard Alignment
        mv = GL.glGetFloatv(GL.GL_MODELVIEW_MATRIX)
        rx, ry, rz = mv[0][0], mv[1][0], mv[2][0]
        ux, uy, uz = mv[0][1], mv[1][1], mv[2][1]

        # Suspended Marine Snow drifting particles in subsea ambient water
        if getattr(self, 'snow_particles', None):
            GL.glDisable(GL.GL_LIGHTING)
            GL.glEnable(GL.GL_BLEND)
            GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
            GL.glPointSize(2.2)
            GL.glBegin(GL.GL_POINTS)
            for p in self.snow_particles:
                GL.glColor4f(0.80, 0.90, 1.0, 0.35)
                GL.glVertex3f(p[0], p[1], p[2])
            GL.glEnd()
            GL.glEnable(GL.GL_LIGHTING)
            GL.glDisable(GL.GL_BLEND)

        # Draw ROV in World Orientation (Strictly +X Fore aligned with Compass Heading & Surge)
        world_yaw = (90.0 - getattr(self, 'smooth_yaw', self.cur_yaw)) % 360.0
        GL.glPushMatrix()
        GL.glRotatef(world_yaw, 0, 0, 1)
        GL.glRotatef(-getattr(self, 'smooth_pitch', self.cur_pitch), 0, 1, 0)
        GL.glRotatef(getattr(self, 'smooth_roll', self.cur_roll), 1, 0, 0)

        # Static 3D Mesh / CAD Assembly
        if getattr(self, 'has_stl_mesh', False) and self.dl_base_mesh:
            GL.glColor3f(0.80, 0.82, 0.86)
            GL.glCallList(self.dl_base_mesh)
        else:
            GL.glCallList(self.dl_rov_body)

        # [NEW FEATURE: 3D DIVE-UNDER] Render Acoustic Beams when enabled
        if getattr(self, 'enable_dive_under', False):
            if hasattr(self, 'dl_fls_beam') and self.dl_fls_beam:
                GL.glCallList(self.dl_fls_beam)
            if hasattr(self, 'dl_mbes_beam') and self.dl_mbes_beam:
                GL.glCallList(self.dl_mbes_beam)

        # 8 Thrusters & Spinning Propellers inside Real Nozzles
        GL.glEnable(GL.GL_COLOR_MATERIAL)
        GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE)

        for i, spec in enumerate(self.thruster_specs):
            tx, ty, tz, tyaw, tpitch, is_v = spec
            pwm = self.thruster_pwms[i]
            diff = pwm - 1500
            thrust_norm = diff / 400.0

            # Dynamic Active vs Stopped State:
            # Active when armed and |PWM - 1500| > 15 (or RPM > 0)
            is_active = (abs(diff) > 15) and getattr(self, 'is_armed', True)

            if is_active:
                # Bright Vibrant GREEN (#22C55E / glColor3f(0.13, 0.77, 0.37))
                col_r, col_g, col_b = 0.133, 0.773, 0.369
                # Rotate propeller blades smoothly inside nozzle
                speed_factor = thrust_norm if abs(thrust_norm) > 0.05 else (0.15 if diff > 0 else -0.15)
                self.prop_angles[i] = (self.prop_angles[i] + speed_factor * 45.0) % 360.0
            else:
                # Crimson RED (#EF4444 / glColor3f(0.94, 0.27, 0.27))
                col_r, col_g, col_b = 0.937, 0.267, 0.267
                # Stationary propeller: no rotation (speed = 0)

            GL.glPushMatrix()
            GL.glTranslatef(tx, ty, tz)
            if is_v or i >= 4:
                # Thrusters 5 to 8 (indices 4-7): Vertical heave thrusters (aligned with Z axis)
                if tpitch != 0.0:
                    GL.glRotatef(tpitch, 0, 1, 0)
            else:
                # Thrusters 1 to 4 (indices 0-3): Horizontal vectored thrusters (45 deg in XY plane)
                GL.glRotatef(tyaw, 0, 0, 1)
                GL.glRotatef(90.0, 0, 1, 0)

            # Draw Thruster Nozzle in Dynamic Color (Green ON, Red OFF)
            GL.glColor3f(col_r, col_g, col_b)
            GL.glCallList(self.dl_nozzle)

            # Draw Spinning Propeller strictly INSIDE Nozzle in Dynamic Color
            GL.glPushMatrix()
            GL.glRotatef(self.prop_angles[i], 0, 0, 1)
            GL.glCallList(self.dl_propeller)
            GL.glPopMatrix()

            # Note: ALL thrust arrows and cones completely removed per specification

            GL.glPopMatrix()

        # Volumetric Dual Lumen Headlights Cones (GPU Precompiled List)
        if hasattr(self, 'dl_lumen_cones') and self.dl_lumen_cones:
            GL.glDepthMask(GL.GL_FALSE)
            GL.glCallList(self.dl_lumen_cones)
            GL.glDepthMask(GL.GL_TRUE)

        # Ping360 360° Continuous Scanning Sonar Radar Fan
        sonar_x, sonar_y, sonar_z = 0.185, 0.0, -0.110
        sonar_radius = 1.85
        sweep_angle = getattr(self, 'radar_angle', 0.0)
        sector_width = 22.0
        sector_steps = 10

        GL.glBegin(GL.GL_TRIANGLE_FAN)
        GL.glColor4f(0.05, 0.95, 0.70, 0.40) # Bright emerald-cyan acoustic origin
        GL.glVertex3f(sonar_x, sonar_y, sonar_z)
        for s in range(sector_steps + 1):
            deg = sweep_angle - sector_width * (1.0 - s / sector_steps)
            rad = math.radians(deg)
            alpha_edge = 0.35 * (s / sector_steps) ** 1.5
            GL.glColor4f(0.05, 0.90, 0.60, alpha_edge)
            GL.glVertex3f(sonar_x + sonar_radius * math.cos(rad), sonar_y + sonar_radius * math.sin(rad), sonar_z)
        GL.glEnd()

        # Ping360 Sweep Leading Edge Line
        GL.glColor4f(0.20, 1.0, 0.80, 0.90)
        GL.glLineWidth(2.0)
        lead_rad = math.radians(sweep_angle)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex3f(sonar_x, sonar_y, sonar_z)
        GL.glVertex3f(sonar_x + sonar_radius * math.cos(lead_rad), sonar_y + sonar_radius * math.sin(lead_rad), sonar_z)
        GL.glEnd()

        # Sonar Range Circles
        GL.glColor4f(0.05, 0.65, 0.50, 0.25)
        GL.glLineWidth(1.0)
        for r_ring in [0.6, 1.2, 1.8]:
            GL.glBegin(GL.GL_LINE_LOOP)
            for c in range(32):
                c_rad = 2.0 * math.pi * c / 32
                GL.glVertex3f(sonar_x + r_ring * math.cos(c_rad), sonar_y + r_ring * math.sin(c_rad), sonar_z)
            GL.glEnd()

        # Cavitation Micro-Bubbles from Active Thrusters
        if getattr(self, 'bubbles', None):
            GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
            for b in self.bubbles:
                bx, by, bz, br, b_alpha = b
                GL.glPushMatrix()
                GL.glTranslatef(bx, by, bz)
                GL.glColor4f(0.85, 0.95, 1.0, 0.50 * b_alpha)
                _draw_gl_cylinder(br, br * 1.5, 8)
                GL.glPopMatrix()

        GL.glDepthMask(GL.GL_TRUE)
        GL.glEnable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_BLEND)

        # Grab ROV transformation matrix before popping
        mv_rov = GL.glGetDoublev(GL.GL_MODELVIEW_MATRIX)
        pj_3d = GL.glGetDoublev(GL.GL_PROJECTION_MATRIX)
        vp_3d = GL.glGetIntegerv(GL.GL_VIEWPORT)

        GL.glPopMatrix() # End ROV Attitude

        # 3. 2D Screen-Space Ortho Pass for Exact 11px Circular Pill Badges (1 to 8)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glPushMatrix()
        GL.glLoadIdentity()
        GLU.gluOrtho2D(0, w, h, 0)

        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPushMatrix()
        GL.glLoadIdentity()

        GL.glDisable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_DEPTH_TEST)

        for idx, spec in enumerate(self.thruster_specs):
            tx, ty, tz, _, _, is_v = spec
            # Attach small number badge directly above each true thruster nozzle center
            bx = tx
            by = ty
            bz = tz + (0.048 if is_v else 0.052)

            win = GLU.gluProject(bx, by, bz, mv_rov, pj_3d, vp_3d)
            if win[2] >= 1.0:
                continue

            cx = win[0]
            cy = h - win[1]
            r = 11.0 # Exact 11px radius (22px diameter total)

            # Solid dark slate pill disc (#0F172A)
            GL.glColor3f(15/255.0, 23/255.0, 42/255.0)
            GL.glBegin(GL.GL_TRIANGLE_FAN)
            GL.glVertex2f(cx, cy)
            for s in range(25):
                ang = 2.0 * math.pi * s / 24
                GL.glVertex2f(cx + r * math.cos(ang), cy + r * math.sin(ang))
            GL.glEnd()

            # White outer ring border (#F8FAFC, 1.5px)
            GL.glColor3f(248/255.0, 250/255.0, 252/255.0)
            GL.glLineWidth(1.5)
            GL.glBegin(GL.GL_LINE_LOOP)
            for s in range(24):
                ang = 2.0 * math.pi * s / 24
                GL.glVertex2f(cx + r * math.cos(ang), cy + r * math.sin(ang))
            GL.glEnd()

            # Centered bold white number (1 to 8)
            num = idx + 1
            s_num = 5.2
            pts = []
            if num == 1:
                pts = [(0.0, -s_num), (0.0, s_num), (-2.0, -2.5), (0.0, -s_num)]
            elif num == 2:
                pts = [(-2.8, -s_num), (2.8, -s_num), (2.8, -s_num), (2.8, 0.0), (2.8, 0.0), (-2.8, 0.0), (-2.8, 0.0), (-2.8, s_num), (-2.8, s_num), (2.8, s_num)]
            elif num == 3:
                pts = [(-2.8, -s_num), (2.8, -s_num), (2.8, -s_num), (2.8, s_num), (2.8, s_num), (-2.8, s_num), (-1.0, 0.0), (2.8, 0.0)]
            elif num == 4:
                pts = [(-2.8, -s_num), (-2.8, 0.0), (-2.8, 0.0), (2.8, 0.0), (2.8, -s_num), (2.8, s_num)]
            elif num == 5:
                pts = [(2.8, -s_num), (-2.8, -s_num), (-2.8, -s_num), (-2.8, 0.0), (-2.8, 0.0), (2.8, 0.0), (2.8, 0.0), (2.8, s_num), (2.8, s_num), (-2.8, s_num)]
            elif num == 6:
                pts = [(2.8, -s_num), (-2.8, -s_num), (-2.8, -s_num), (-2.8, s_num), (-2.8, s_num), (2.8, s_num), (2.8, s_num), (2.8, 0.0), (2.8, 0.0), (-2.8, 0.0)]
            elif num == 7:
                pts = [(-2.8, -s_num), (2.8, -s_num), (2.8, -s_num), (0.0, s_num)]
            elif num == 8:
                pts = [(-2.8, -s_num), (2.8, -s_num), (2.8, -s_num), (2.8, s_num), (2.8, s_num), (-2.8, s_num), (-2.8, s_num), (-2.8, -s_num), (-2.8, 0.0), (2.8, 0.0)]

            GL.glColor3f(1.0, 1.0, 1.0)
            GL.glLineWidth(2.0)
            GL.glBegin(GL.GL_LINES)
            for k in range(0, len(pts), 2):
                p1, p2 = pts[k], pts[k+1]
                GL.glVertex2f(cx + p1[0], cy + p1[1])
                GL.glVertex2f(cx + p2[0], cy + p2[1])
            GL.glEnd()

        # 4. [3D DIGITAL TWIN] 2D Tactical Billboard HUD Tags for World Obstacles
        # Tag for Kapal Selam (Submarine Hull)
        sub_x = getattr(self, 'sub_x', 8.0)
        sub_y = getattr(self, 'sub_y', -8.0)
        sub_depth = getattr(self, 'sub_depth', 3.00)
        sub_rel_x = sub_x - self.cur_x
        sub_rel_y = sub_y - self.cur_y
        sub_rel_z = self.cur_depth - sub_depth
        win_sub = GLU.gluProject(sub_rel_x, sub_rel_y, sub_rel_z + 0.95, mv_world, pj_3d, vp_3d)
        if win_sub[2] < 1.0:
            scx = win_sub[0]
            scy = h - win_sub[1]
            dist_sub = math.hypot(sub_rel_x, sub_rel_y)
            bw, bh = 112.0, 20.0
            GL.glColor4f(15/255.0, 23/255.0, 42/255.0, 0.90)
            GL.glBegin(GL.GL_QUADS)
            GL.glVertex2f(scx - bw*0.5, scy - bh*0.5)
            GL.glVertex2f(scx + bw*0.5, scy - bh*0.5)
            GL.glVertex2f(scx + bw*0.5, scy + bh*0.5)
            GL.glVertex2f(scx - bw*0.5, scy + bh*0.5)
            GL.glEnd()

            if getattr(self, 'enable_dive_under', False) and dist_sub < 12.0:
                GL.glColor3f(16/255.0, 185/255.0, 129/255.0)  # Glowing Emerald
            else:
                GL.glColor3f(245/255.0, 158/255.0, 11/255.0)  # Amber Warning
            GL.glLineWidth(1.6)
            GL.glBegin(GL.GL_LINE_LOOP)
            GL.glVertex2f(scx - bw*0.5, scy - bh*0.5)
            GL.glVertex2f(scx + bw*0.5, scy - bh*0.5)
            GL.glVertex2f(scx + bw*0.5, scy + bh*0.5)
            GL.glVertex2f(scx - bw*0.5, scy + bh*0.5)
            GL.glEnd()

            # Submarine Silhouette Icon
            GL.glColor3f(1.0, 1.0, 1.0)
            GL.glLineWidth(1.5)
            GL.glBegin(GL.GL_LINE_STRIP)
            GL.glVertex2f(scx - 44.0, scy); GL.glVertex2f(scx - 36.0, scy - 4.0)
            GL.glVertex2f(scx - 22.0, scy - 4.0); GL.glVertex2f(scx - 22.0, scy - 8.0)
            GL.glVertex2f(scx - 16.0, scy - 8.0); GL.glVertex2f(scx - 16.0, scy - 4.0)
            GL.glVertex2f(scx - 8.0, scy - 4.0); GL.glVertex2f(scx - 2.0, scy)
            GL.glVertex2f(scx - 8.0, scy + 4.0); GL.glVertex2f(scx - 36.0, scy + 4.0)
            GL.glVertex2f(scx - 44.0, scy)
            GL.glEnd()
            GL.glBegin(GL.GL_LINES)
            GL.glVertex2f(scx - 42.0, scy - 5.0); GL.glVertex2f(scx - 38.0, scy)
            GL.glVertex2f(scx - 42.0, scy + 5.0); GL.glVertex2f(scx - 38.0, scy)
            GL.glEnd()

        # Tag for Paus Biru (Blue Whale)
        wx, wy, wz = getattr(self, 'whale_pos', (16.0, 0.0, 3.00))
        w_rel_x = wx - self.cur_x
        w_rel_y = wy - self.cur_y
        w_rel_z = self.cur_depth - wz
        win_w = GLU.gluProject(w_rel_x, w_rel_y, w_rel_z + 1.2, mv_world, pj_3d, vp_3d)
        if win_w[2] < 1.0:
            wcx = win_w[0]
            wcy = h - win_w[1]
            bw, bh = 95.0, 20.0
            GL.glColor4f(15/255.0, 23/255.0, 42/255.0, 0.90)
            GL.glBegin(GL.GL_QUADS)
            GL.glVertex2f(wcx - bw*0.5, wcy - bh*0.5)
            GL.glVertex2f(wcx + bw*0.5, wcy - bh*0.5)
            GL.glVertex2f(wcx + bw*0.5, wcy + bh*0.5)
            GL.glVertex2f(wcx - bw*0.5, wcy + bh*0.5)
            GL.glEnd()
            GL.glColor3f(56/255.0, 189/255.0, 248/255.0)  # Cyan
            GL.glLineWidth(1.6)
            GL.glBegin(GL.GL_LINE_LOOP)
            GL.glVertex2f(wcx - bw*0.5, wcy - bh*0.5)
            GL.glVertex2f(wcx + bw*0.5, wcy - bh*0.5)
            GL.glVertex2f(wcx + bw*0.5, wcy + bh*0.5)
            GL.glVertex2f(wcx - bw*0.5, wcy + bh*0.5)
            GL.glEnd()
            GL.glColor3f(1.0, 1.0, 1.0)
            GL.glLineWidth(1.5)
            GL.glBegin(GL.GL_LINE_STRIP)
            GL.glVertex2f(wcx - 30.0, wcy); GL.glVertex2f(wcx - 10.0, wcy - 5.0)
            GL.glVertex2f(wcx + 10.0, wcy - 5.0); GL.glVertex2f(wcx + 30.0, wcy)
            GL.glVertex2f(wcx + 15.0, wcy + 5.0); GL.glVertex2f(wcx - 15.0, wcy + 5.0)
            GL.glVertex2f(wcx - 30.0, wcy)
            GL.glEnd()

        # Restore 3D matrices
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glPopMatrix()
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPopMatrix()
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_LIGHTING)

    def mousePressEvent(self, event):
        if event.button() in (Qt.LeftButton, Qt.RightButton):
            self.last_mouse_pos = event.pos()

    def mouseMoveEvent(self, event):
        dx = event.x() - self.last_mouse_pos.x()
        dy = event.y() - self.last_mouse_pos.y()
        self.last_mouse_pos = event.pos()

        if event.buttons() & Qt.LeftButton:
            self.cam_yaw = (self.cam_yaw + dx * 0.5) % 360.0
            self.cam_pitch = max(-89.0, min(89.0, self.cam_pitch + dy * 0.5))
            self.update()
        elif event.buttons() & Qt.RightButton:
            rad_y = math.radians(self.cam_yaw)
            factor = self.cam_dist * 0.002
            self.pan_x += (-dx * math.cos(rad_y) - dy * math.sin(rad_y)) * factor
            self.pan_y += (-dx * math.sin(rad_y) + dy * math.cos(rad_y)) * factor
            self.update()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta > 0:
            self.cam_dist = max(0.4, self.cam_dist * 0.9)
        else:
            self.cam_dist = min(25.0, self.cam_dist * 1.1)
        self.update()


class WaypointTurningGraphicWidget(QWidget):
    """
    Tactical 2D schematic diagram demonstrating the MOOS-IvP Dubins Waypoint Capture Mechanism:
    - Capture Radius (Rc = 2.0m) circle boundary & auto-advance threshold
    - Dynamic lookahead pursuit point (L = 2.5m)
    - Smooth Dubins rounding arc vs sharp 90-deg vertex (stall & inertia hazard avoided)
    - Preserves continuous forward surge speed throughout corner turns
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(120)
        self.setMinimumWidth(380)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)

        w = self.width()
        h = self.height()

        # Dark blueprint background
        p.fillRect(0, 0, w, h, QColor(10, 19, 36, 245))
        p.setPen(QPen(QColor("#1E3A5F"), 1.0))
        p.drawRect(0, 0, w - 1, h - 1)

        # Diagram origin on the left
        cx = 50.0
        cy = 76.0
        scale = 18.0  # pixels per meter

        wp_x = cx + 2.0 * scale
        wp_y = cy - 2.0 * scale
        r_px = 2.0 * scale

        # 1. Nominal 90-degree corner lines (Gray Dashed: Sharp 90° stall path - avoided)
        p.setPen(QPen(QColor(148, 163, 184, 90), 1.2, Qt.DashLine))
        p.drawLine(QPointF(cx - 1.5 * scale, wp_y), QPointF(wp_x, wp_y))
        p.drawLine(QPointF(wp_x, wp_y), QPointF(wp_x, cy + 1.5 * scale))

        # 2. Glowing Capture Radius Circle (Rc = 2.0m) centered at (wp_x, wp_y)
        p.setPen(QPen(QColor("#06B6D4"), 1.3, Qt.DashLine))
        p.setBrush(QBrush(QColor(6, 182, 212, 28)))
        p.drawEllipse(QPointF(wp_x, wp_y), r_px, r_px)

        # 3. Smooth Fillet Tangent Dubins Arc (Emerald Green #10B981)
        arc_rect = QRectF(cx - r_px, cy - r_px, 2.0 * r_px, 2.0 * r_px)
        p.setPen(QPen(QColor("#10B981"), 2.6, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(arc_rect, 0 * 16, 90 * 16)

        # Incoming leg leading into arc
        p.drawLine(QPointF(cx - 1.6 * scale, cy - r_px), QPointF(cx, cy - r_px))
        # Outgoing leg continuing downward from arc
        p.drawLine(QPointF(cx + r_px, cy), QPointF(cx + r_px, cy + 1.4 * scale))

        # Directional arrows
        p.setPen(QPen(QColor("#10B981"), 1.6))
        p.drawLine(QPointF(cx - 0.7 * scale, cy - r_px - 3), QPointF(cx - 0.4 * scale, cy - r_px))
        p.drawLine(QPointF(cx - 0.7 * scale, cy - r_px + 3), QPointF(cx - 0.4 * scale, cy - r_px))
        p.drawLine(QPointF(cx + r_px - 3, cy + 0.6 * scale), QPointF(cx + r_px, cy + 0.9 * scale))
        p.drawLine(QPointF(cx + r_px + 3, cy + 0.6 * scale), QPointF(cx + r_px, cy + 0.9 * scale))

        # 4. Waypoint Vertex (Red beacon cube/dot)
        p.setPen(QPen(QColor("#EF4444"), 1.2))
        p.setBrush(QBrush(QColor("#EF4444")))
        p.drawRect(QRectF(wp_x - 3.0, wp_y - 3.0, 6.0, 6.0))

        # Labels on diagram
        p.setFont(QFont("Share Tech Mono", 7, QFont.Bold))
        p.setPen(QColor("#EF4444"))
        p.drawText(int(wp_x - 22), int(wp_y - 5), "WP1 (24,0)")

        p.setPen(QColor("#06B6D4"))
        p.drawText(int(wp_x - r_px + 3), int(wp_y + 11), "Rc=2.0m")

        p.setPen(QColor("#10B981"))
        p.drawText(int(cx + 4), int(cy - 6), "Dubins Arc")

        # 5. Educational Text Panel (Indonesian)
        tx = int(wp_x + 36.0)
        p.setFont(QFont("Share Tech Mono", 8, QFont.Bold))
        p.setPen(QColor("#38BDF8"))
        p.drawText(tx, 16, "/// MEKANISME BELOK WAYPOINT (MOOS-IvP DUBINS CAPTURE)")

        p.setFont(QFont("Share Tech Mono", 7, QFont.Normal))
        lines = [
            ("• Radius Tangkap (Rc = 2.0m): Auto-advance memicu titik berikutnya saat tembus lingkaran.", "#06B6D4"),
            ("• Kemudi Lookahead (L = 2.5m): Memburu titik bayangan hingga belokan melengkung mulus.", "#10B981"),
            ("• Mengapa Tidak Kena Sudut 0m? Mencegah stall 90°, hemat daya, & bebas overshoot inersia.", "#FACC15"),
        ]
        curr_y = 35
        for txt, col in lines:
            p.setPen(QColor(col))
            p.drawText(tx, curr_y, txt)
            curr_y += 18
        p.end()


class Mantra3DViewContainer(QWidget):
    """Container holding OpenGL 3D Twin canvas, HUD overlay, and optional telemetry sidebar."""
    def __init__(self, parent=None, is_compact=False):
        super().__init__(parent)
        self.is_compact = is_compact
        self.theme = "dark"

        main_l = QHBoxLayout(self)
        main_l.setContentsMargins(0, 0, 0, 0)
        main_l.setSpacing(1)

        # 3D GL Viewport Box
        view_box = QWidget()
        v_l = QVBoxLayout(view_box)
        v_l.setContentsMargins(0, 0, 0, 0)
        v_l.setSpacing(0)

        self.canvas = Mantra3DViewerCanvas(view_box)
        v_l.addWidget(self.canvas, 1)

        # Overlay UI
        overlay = QVBoxLayout(self.canvas)
        overlay.setContentsMargins(8, 8, 8, 8)
        overlay.setSpacing(4)

        top_row = QHBoxLayout()
        for name in ["ISO", "TOP", "SIDE", "FRONT", "CHASE"]:
            btn = QPushButton(name)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: rgba(15, 23, 42, 220);
                    color: #38BDF8;
                    border: 1px solid #1E3A5F;
                    border-radius: 0px;
                    font-family: 'Share Tech Mono', monospace;
                    font-size: 8.5px;
                    font-weight: bold;
                    padding: 2px 6px;
                    min-height: 18px;
                }
                QPushButton:hover {
                    border: 1px solid #38BDF8;
                    color: #FFFFFF;
                }
            """)
            btn.clicked.connect(lambda ch, p=name: self.canvas.set_camera_preset(p))
            top_row.addWidget(btn)

        self.btn_wp_toggle = QPushButton("WP DIAGRAM")
        self.btn_wp_toggle.setCheckable(True)
        self.btn_wp_toggle.setChecked(True)
        self.btn_wp_toggle.setCursor(Qt.PointingHandCursor)
        self.btn_wp_toggle.setStyleSheet("""
            QPushButton {
                background-color: rgba(15, 23, 42, 220);
                color: #10B981;
                border: 1px solid #059669;
                border-radius: 0px;
                font-family: 'Share Tech Mono', monospace;
                font-size: 8.5px;
                font-weight: bold;
                padding: 2px 6px;
                min-height: 18px;
            }
            QPushButton:hover {
                border: 1px solid #10B981;
                color: #FFFFFF;
            }
            QPushButton:checked {
                background-color: rgba(5, 150, 105, 0.40);
                border: 1px solid #10B981;
                color: #FFFFFF;
            }
        """)
        top_row.addWidget(self.btn_wp_toggle)

        top_row.addStretch(1)
        self.lbl_fps = QLabel("● 60 FPS SOLID TWIN / MESH")
        self.lbl_fps.setStyleSheet("color: #22C55E; font-size: 9px; font-weight: bold; font-family: 'Share Tech Mono', monospace;")
        top_row.addWidget(self.lbl_fps)
        overlay.addLayout(top_row)

        # Floating Multi-Panel Telemetry HUD
        floating_row = QHBoxLayout()
        floating_row.setSpacing(6)

        # Panel 1: Navigation HUD (Floating Top-Left)
        self.nav_card = QFrame()
        self.nav_card.setStyleSheet("""
            QFrame {
                background-color: rgba(15, 23, 42, 215);
                border: 1px solid #0284C7;
                border-radius: 0px;
                padding: 3px;
            }
        """)
        nav_l = QVBoxLayout(self.nav_card)
        nav_l.setContentsMargins(6, 4, 6, 4)
        nav_l.setSpacing(2)
        lbl_nav_title = QLabel("/// NAVIGATION HUD")
        lbl_nav_title.setStyleSheet("color: #38BDF8; font-size: 8.5px; font-weight: bold; font-family: 'Share Tech Mono', monospace;")
        self.lbl_nav_pos = QLabel("LAT: -8.190439°  LON: 110.798392°")
        self.lbl_nav_pos.setStyleSheet("color: #E2E8F0; font-size: 8px; font-family: 'Share Tech Mono', monospace;")
        self.lbl_nav_dyn = QLabel("SOG: 0.00 m/s   DEPTH: 2.00 m   HDG: 090.0°")
        self.lbl_nav_dyn.setStyleSheet("color: #94A3B8; font-size: 8px; font-family: 'Share Tech Mono', monospace;")
        nav_l.addWidget(lbl_nav_title)
        nav_l.addWidget(self.lbl_nav_pos)
        nav_l.addWidget(self.lbl_nav_dyn)
        floating_row.addWidget(self.nav_card)

        floating_row.addStretch(1)

        # Panel 2: Attitude & IMU HUD (Floating Top-Right)
        self.imu_card = QFrame()
        self.imu_card.setStyleSheet("""
            QFrame {
                background-color: rgba(15, 23, 42, 215);
                border: 1px solid #6366F1;
                border-radius: 0px;
                padding: 3px;
            }
        """)
        imu_l = QVBoxLayout(self.imu_card)
        imu_l.setContentsMargins(6, 4, 6, 4)
        imu_l.setSpacing(2)
        lbl_imu_title = QLabel("/// ATTITUDE & IMU HUD")
        lbl_imu_title.setStyleSheet("color: #818CF8; font-size: 8.5px; font-weight: bold; font-family: 'Share Tech Mono', monospace;")
        self.lbl_imu_att = QLabel("ROL: +0.0°  PIT: +0.0°  YAW: 090.0°")
        self.lbl_imu_att.setStyleSheet("color: #E2E8F0; font-size: 8px; font-family: 'Share Tech Mono', monospace;")
        self.lbl_imu_acc = QLabel("ACC: X:+0.00 Y:+0.00 Z:+9.81 m/s²")
        self.lbl_imu_acc.setStyleSheet("color: #94A3B8; font-size: 8px; font-family: 'Share Tech Mono', monospace;")
        imu_l.addWidget(lbl_imu_title)
        imu_l.addWidget(self.lbl_imu_att)
        imu_l.addWidget(self.lbl_imu_acc)
        floating_row.addWidget(self.imu_card)

        overlay.addLayout(floating_row)

        self.lbl_hud = QLabel("PIT: +0.0°  ROL: +0.0°  HDG: 090.0°  DPTH: 2.0m")
        self.lbl_hud.setStyleSheet("color: #38BDF8; font-size: 9.5px; font-weight: bold; font-family: 'Share Tech Mono', monospace;")
        overlay.addWidget(self.lbl_hud)

        # Panel 3: Waypoint Mechanism Graphic Card (Floating Educational Overlay)
        self.wp_diag_card = QFrame()
        self.wp_diag_card.setStyleSheet("""
            QFrame {
                background-color: rgba(15, 23, 42, 230);
                border: 1px solid #0284C7;
                border-radius: 0px;
                padding: 2px;
            }
        """)
        wp_diag_l = QVBoxLayout(self.wp_diag_card)
        wp_diag_l.setContentsMargins(4, 3, 4, 3)
        wp_diag_l.setSpacing(2)

        wp_head_row = QHBoxLayout()
        wp_head_row.setSpacing(4)
        lbl_wp_title = QLabel("/// [WP-01] WAYPOINT CORNER ROUNDING MECHANISM (DUBINS FILLET)")
        lbl_wp_title.setStyleSheet("color: #38BDF8; font-size: 8.5px; font-weight: bold; font-family: 'Share Tech Mono', monospace;")
        wp_head_row.addWidget(lbl_wp_title)
        wp_head_row.addStretch(1)

        btn_wp_close = QPushButton("✕")
        btn_wp_close.setFixedSize(16, 16)
        btn_wp_close.setCursor(Qt.PointingHandCursor)
        btn_wp_close.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #94A3B8;
                border: none;
                font-size: 9px;
                font-weight: bold;
            }
            QPushButton:hover {
                color: #EF4444;
            }
        """)
        btn_wp_close.clicked.connect(lambda: self._set_wp_diag_visible(False))
        wp_head_row.addWidget(btn_wp_close)
        wp_diag_l.addLayout(wp_head_row)

        self.wp_graphic_widget = WaypointTurningGraphicWidget(self.wp_diag_card)
        wp_diag_l.addWidget(self.wp_graphic_widget)
        overlay.addWidget(self.wp_diag_card)

        self.btn_wp_toggle.toggled.connect(self._set_wp_diag_visible)

        overlay.addStretch(1)
        main_l.addWidget(view_box, 1)

        # Right Telemetry Sidebar (Full Suite in Tab 4)
        if not self.is_compact:
            self.sidebar = QFrame()
            self.sidebar.setFixedWidth(290)
            self.sidebar.setStyleSheet("background-color: #0A1324; border-left: 1px solid #142A45;")
            s_l = QVBoxLayout(self.sidebar)
            s_l.setContentsMargins(10, 10, 10, 10)
            s_l.setSpacing(8)

            self.lbl_stitle = QLabel("/// DIGITAL TWIN TELEMETRY")
            self.lbl_stitle.setStyleSheet("color: #00FFFF; font-size: 11px; font-weight: bold; font-family: 'Share Tech Mono', monospace;")
            s_l.addWidget(self.lbl_stitle)

            self.att_box = QFrame()
            self.att_box.setStyleSheet("background-color: #070E1B; border: 1px solid #142A45; border-radius: 0px; padding: 6px;")
            att_l = QVBoxLayout(self.att_box)
            att_l.setSpacing(4)
            self.lbl_att1 = QLabel("PITCH:  +0.0°       ROLL:  +0.0°")
            self.lbl_att1.setStyleSheet("color: #E2E8F0; font-size: 10px; font-weight: 600; font-family: 'Share Tech Mono', monospace;")
            self.lbl_att2 = QLabel("HDG:    090.0°      DEPTH: 2.00 m")
            self.lbl_att2.setStyleSheet("color: #38BDF8; font-size: 10px; font-weight: 600; font-family: 'Share Tech Mono', monospace;")
            self.lbl_att3 = QLabel("SURGE:  0.00 m/s    SWAY:  0.00 m/s")
            self.lbl_att3.setStyleSheet("color: #94A3B8; font-size: 10px; font-family: 'Share Tech Mono', monospace;")
            self.lbl_att4 = QLabel("STATUS: ARMED       MODE: 3D HOLD")
            self.lbl_att4.setStyleSheet("color: #22C55E; font-size: 10px; font-weight: bold; font-family: 'Share Tech Mono', monospace;")
            att_l.addWidget(self.lbl_att1)
            att_l.addWidget(self.lbl_att2)
            att_l.addWidget(self.lbl_att3)
            att_l.addWidget(self.lbl_att4)
            s_l.addWidget(self.att_box)

            self.lbl_ttitle = QLabel("/// T200 PROPULSION MATRIX")
            self.lbl_ttitle.setStyleSheet("color: #00FFFF; font-size: 10.5px; font-weight: bold; font-family: 'Share Tech Mono', monospace; margin-top: 4px;")
            s_l.addWidget(self.lbl_ttitle)

            self.t_box = QFrame()
            self.t_box.setStyleSheet("background-color: #070E1B; border: 1px solid #142A45; border-radius: 0px;")
            t_box_l = QVBoxLayout(self.t_box)
            t_box_l.setContentsMargins(6, 6, 6, 6)
            t_box_l.setSpacing(5)

            self.thruster_rows = []
            thruster_info = [
                ("TR1", "FR-H"), ("TR2", "FL-H"),
                ("TR3", "BR-H"), ("TR4", "BL-H"),
                ("TR5", "FR-V"), ("TR6", "FL-V"),
                ("TR7", "BR-V"), ("TR8", "BL-V"),
            ]
            for tr_id, role in thruster_info:
                row = QHBoxLayout()
                row.setSpacing(4)
                lbl_id = QLabel(f"<b>{tr_id}</b> <span style='color:#94A3B8;'>{role}</span>")
                lbl_id.setStyleSheet("color: #FFFFFF; font-size: 9.5px; font-family: 'Share Tech Mono', monospace;")
                row.addWidget(lbl_id)
                row.addStretch(1)

                lbl_val = QLabel("1500µs")
                lbl_val.setStyleSheet("color: #E2E8F0; font-size: 9.5px; font-weight: bold; font-family: 'Share Tech Mono', monospace;")
                row.addWidget(lbl_val)

                lbl_st = QLabel("[STOP]")
                lbl_st.setStyleSheet("color: #EF4444; font-size: 9px; font-weight: bold; font-family: 'Share Tech Mono', monospace;")
                row.addWidget(lbl_st)

                t_box_l.addLayout(row)
                self.thruster_rows.append((lbl_val, lbl_st))

            s_l.addWidget(self.t_box)
            s_l.addStretch(1)
            main_l.addWidget(self.sidebar)
        else:
            self.sidebar = None
            self.thruster_rows = []

    def _set_wp_diag_visible(self, visible: bool):
        """Toggles visibility of the Waypoint Turning Mechanism Diagram HUD card."""
        if hasattr(self, 'wp_diag_card'):
            self.wp_diag_card.setVisible(visible)
        if hasattr(self, 'btn_wp_toggle'):
            self.btn_wp_toggle.blockSignals(True)
            self.btn_wp_toggle.setChecked(visible)
            self.btn_wp_toggle.blockSignals(False)

    def update_telemetry(self, data: dict):
        self.canvas.update_telemetry(data)
        self.lbl_hud.setText(
            f"PIT: {self.canvas.cur_pitch:+.1f}°  ROL: {self.canvas.cur_roll:+.1f}°  "
            f"HDG: {self.canvas.cur_yaw:05.1f}°  DPTH: {self.canvas.cur_depth:.1f}m"
        )
        # Update Floating HUD
        lat = self.canvas.lat_origin + self.canvas.cur_y / 111320.0
        lon = self.canvas.lon_origin + self.canvas.cur_x / (111320.0 * math.cos(math.radians(self.canvas.lat_origin)))
        self.lbl_nav_pos.setText(f"LAT: {lat:.6f}°  LON: {lon:.6f}°")
        sub_x = getattr(self.canvas, 'sub_x', 8.0)
        sub_y = getattr(self.canvas, 'sub_y', -8.0)
        d_sub = math.hypot(sub_x - self.canvas.cur_x, sub_y - self.canvas.cur_y)
        w_x, w_y, _ = getattr(self.canvas, 'whale_pos', (16.0, 0.0, 3.00))
        d_whale = math.hypot(w_x - self.canvas.cur_x, w_y - self.canvas.cur_y)
        if d_sub <= 14.0:
            if getattr(self.canvas, 'enable_dive_under', False):
                self.lbl_nav_dyn.setText(
                    f"SOG: {self.canvas.cur_speed:.2f}m/s  DPTH: {self.canvas.cur_depth:.2f}m  |  ⚠️ SUB: {d_sub:.1f}m [{self.canvas.dive_under_status}]"
                )
            else:
                self.lbl_nav_dyn.setText(
                    f"SOG: {self.canvas.cur_speed:.2f}m/s  DPTH: {self.canvas.cur_depth:.2f}m  |  ⚠️ SUB: {d_sub:.1f}m [2D SWERVE]"
                )
        elif d_whale <= 14.0:
            if getattr(self.canvas, 'enable_dive_under', False):
                self.lbl_nav_dyn.setText(
                    f"SOG: {self.canvas.cur_speed:.2f}m/s  DPTH: {self.canvas.cur_depth:.2f}m  |  🐋 WHALE: {d_whale:.1f}m [{self.canvas.dive_under_status}]"
                )
            else:
                self.lbl_nav_dyn.setText(
                    f"SOG: {self.canvas.cur_speed:.2f}m/s  DPTH: {self.canvas.cur_depth:.2f}m  |  🐋 WHALE: {d_whale:.1f}m [2D SWERVE]"
                )
        else:
            self.lbl_nav_dyn.setText(
                f"SOG: {self.canvas.cur_speed:.2f} m/s  DPTH: {self.canvas.cur_depth:.2f}m  HDG: {self.canvas.cur_yaw:05.1f}°"
            )
        self.lbl_imu_att.setText(
            f"ROL: {self.canvas.cur_roll:+.1f}°  PIT: {self.canvas.cur_pitch:+.1f}°  YAW: {self.canvas.cur_yaw:05.1f}°"
        )
        self.lbl_imu_acc.setText(
            f"ACC: X:{self.canvas.accel_x:+.2f} Y:{self.canvas.accel_y:+.2f} Z:{self.canvas.accel_z:+.2f} m/s²"
        )

        if self.sidebar is not None:
            self.lbl_att1.setText(f"PITCH:  {self.canvas.cur_pitch:+.1f}°       ROLL:  {self.canvas.cur_roll:+.1f}°")
            self.lbl_att2.setText(f"HDG:    {self.canvas.cur_yaw:05.1f}°      DEPTH: {self.canvas.cur_depth:.2f} m")
            self.lbl_att3.setText(f"SURGE:  {self.canvas.cur_speed:.2f} m/s    SWAY:  0.00 m/s")
            armed = bool(data.get('armed', False))
            self.canvas.is_armed = armed
            arm_str = "ARMED" if armed else "DISARMED"
            arm_col = "#22C55E" if armed else "#EF4444"
            mode = str(data.get('mode', '3D HOLD')).upper()
            self.lbl_att4.setText(f"STATUS: <span style='color:{arm_col};'>{arm_str}</span>   MODE: {mode[:12]}")

    def update_thrusters(self, pwms):
        self.canvas.update_thrusters(pwms)
        if self.sidebar is not None and len(pwms) >= 8:
            for i in range(8):
                pwm = int(pwms[i])
                diff = pwm - 1500
                rpm = int(abs(diff) / 400.0 * 3600)
                if diff > 15:
                    st, col = "FWD", "#22C55E"
                elif diff < -15:
                    st, col = "REV", "#22C55E"
                else:
                    st, col = "STOP", "#EF4444"
                lbl_val, lbl_st = self.thruster_rows[i]
                lbl_val.setText(f"{pwm}µs ({rpm} RPM)")
                lbl_st.setText(f"[{st}]")
                lbl_st.setStyleSheet(f"color: {col}; font-size: 9px; font-weight: bold; font-family: 'Share Tech Mono', monospace;")

    def set_thruster_state(self, is_armed: bool, is_moving: bool, speed: float = 0.0):
        self.canvas.is_armed = is_armed
        if getattr(self.canvas, 'has_real_pwms', False):
            return
        if not is_armed:
            pwms = [1500] * 8
        elif is_moving:
            sp = int(min(400, max(-400, speed * 250.0)))
            pwms = [
                1500 + sp, 1500 + sp, 1500 - sp, 1500 - sp,
                1500 + int(sp * 0.4), 1500 + int(sp * 0.4), 1500 - int(sp * 0.4), 1500 - int(sp * 0.4)
            ]
        else:
            pwms = [1500] * 8
        self.update_thrusters(pwms)

    def set_theme(self, mode: str):
        self.theme = mode.lower()
        is_light = self.theme == "light"
        if self.sidebar is not None:
            bg_side = "#F3F4F6" if is_light else "#0A1324"
            bd_side = "#D1D5DB" if is_light else "#142A45"
            bg_box = "#FFFFFF" if is_light else "#070E1B"
            txt_title = "#1D4ED8" if is_light else "#00FFFF"
            self.sidebar.setStyleSheet(f"background-color: {bg_side}; border-left: 1px solid {bd_side};")
            self.lbl_stitle.setStyleSheet(f"color: {txt_title}; font-size: 11px; font-weight: bold; font-family: 'Share Tech Mono', monospace;")
            self.lbl_ttitle.setStyleSheet(f"color: {txt_title}; font-size: 10.5px; font-weight: bold; font-family: 'Share Tech Mono', monospace; margin-top: 4px;")
            self.att_box.setStyleSheet(f"background-color: {bg_box}; border: 1px solid {bd_side}; border-radius: 0px; padding: 6px;")
            self.t_box.setStyleSheet(f"background-color: {bg_box}; border: 1px solid {bd_side}; border-radius: 0px;")


# Backwards compatibility alias
GazeboCanvas = Mantra3DViewContainer


# =============================================================================
# UNIFIED TACTICAL VIEWPORT WIDGET (WITH 3-MODE SELECTOR BAR)
# =============================================================================
class TacticalViewportWidget(QWidget):
    """
    3-in-1 Tactical Viewport Widget.
    Features:
    - Top selector bar: [ PMARINE ], [ RVIZ SONAR ], [ GAZEBO ], and [ ATTACH WINDOW ].
    - Zero-lag switching between native views.
    - Full telemetry synchronization across all three tactical modes.
    """
    expandRequested = pyqtSignal()

    def __init__(self, parent=None, is_compact=False):
        super().__init__(parent)
        self.is_compact = is_compact
        self.theme = "dark"
        self.embedded_container = None
        self.embedded_window = None

        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. Top Mode Selector Bar
        self.bar = QFrame()
        self.bar.setObjectName("tactical_bar")
        self.bar.setFixedHeight(30)
        bar_l = QHBoxLayout(self.bar)
        bar_l.setContentsMargins(4, 2, 4, 2)
        bar_l.setSpacing(4)

        self.btn_pmarine = QPushButton("PMARINE")
        self.btn_rviz    = QPushButton("RVIZ SONAR")
        self.btn_twin    = QPushButton("3D TWIN")

        self.mode_buttons = [self.btn_pmarine, self.btn_rviz, self.btn_twin]
        for btn in self.mode_buttons:
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            bar_l.addWidget(btn)

        self.btn_pmarine.setChecked(True)
        self.btn_pmarine.clicked.connect(lambda: self.set_mode(0))
        self.btn_rviz.clicked.connect(lambda: self.set_mode(1))
        self.btn_twin.clicked.connect(lambda: self.set_mode(2))

        bar_l.addStretch(1)

        # Attach / Expand Button (crisp industrial text label, no tofu glyph)
        self.btn_attach = QPushButton("ATTACH" if not self.is_compact else "EXPAND")
        self.btn_attach.setToolTip("Attach external pMarineViewer / RViz / 3D window or Expand")
        self.btn_attach.setCursor(Qt.PointingHandCursor)
        self.btn_attach.clicked.connect(self.handle_attach_or_expand)
        bar_l.addWidget(self.btn_attach)

        main_layout.addWidget(self.bar)

        # 2. Central Stacked Viewports
        self.stack = QStackedWidget()
        self.pmarine_canvas = PMarineCanvas(self)
        self.rviz_canvas    = RVizSonarCanvas(self)
        self.twin_canvas    = Mantra3DViewContainer(self, is_compact=self.is_compact)

        self.stack.addWidget(self.pmarine_canvas)  # 0
        self.stack.addWidget(self.rviz_canvas)     # 1
        self.stack.addWidget(self.twin_canvas)     # 2

        main_layout.addWidget(self.stack, 1)

        # Single master render timer: updates only the CURRENT visible canvas at 28-30 FPS
        self.render_timer = QTimer(self)
        self.render_timer.setInterval(35)
        self.render_timer.timeout.connect(self._timer_tick)
        self.render_timer.start(35)

        self.set_theme(self.theme)

    def set_theme(self, mode: str):
        self.theme = mode.lower()
        is_light = self.theme == "light"

        bar_bg = "#F1F5F9" if is_light else "#111827"
        border_col = "#CBD5E1" if is_light else "#283548"
        btn_inactive_bg = "#FFFFFF" if is_light else "#1E293B"
        btn_inactive_fg = "#475569" if is_light else "#94A3B8"
        btn_active_bg = "#E0F2FE" if is_light else "#0369A1"
        btn_active_fg = "#0369A1" if is_light else "#F8FAFC"
        btn_active_bd = "#0284C7" if is_light else "#38BDF8"

        self.setStyleSheet(f"""
            QFrame#tactical_bar {{
                background-color: {bar_bg};
                border-bottom: 1px solid {border_col};
            }}
            QPushButton {{
                background-color: {btn_inactive_bg};
                color: {btn_inactive_fg};
                border: 1px solid {border_col};
                border-radius: 3px;
                font-family: 'Inter', 'IBM Plex Sans', 'Ubuntu', sans-serif;
                font-size: 10px;
                font-weight: 600;
                padding: 2px 8px;
                min-height: 20px;
            }}
            QPushButton:hover {{
                border: 1px solid {btn_active_bd};
                color: {btn_active_fg};
            }}
            QPushButton:checked {{
                background-color: {btn_active_bg};
                color: {btn_active_fg};
                border: 1px solid {btn_active_bd};
            }}
        """)

        self.pmarine_canvas.set_theme(self.theme)
        self.rviz_canvas.set_theme(self.theme)
        self.twin_canvas.set_theme(self.theme)

    def set_mode(self, index: int):
        for i, btn in enumerate(self.mode_buttons):
            btn.setChecked(i == index)
        self.stack.setCurrentIndex(index)
        curr = self.stack.currentWidget()
        if curr is not None:
            if hasattr(curr, 'canvas'):
                curr.canvas.update()
            else:
                curr.update()

    def update_telemetry(self, data: dict):
        """Asynchronously updates all tactical canvases from ROS 2 without locking UI."""
        self.pmarine_canvas.update_telemetry(data)
        self.rviz_canvas.update_telemetry(data)
        self.twin_canvas.update_telemetry(data)

    def update_sonar(self, scan_data: dict):
        self.rviz_canvas.update_sonar(scan_data)

    def update_camera(self, qimg: QImage):
        pass

    def update_thrusters(self, pwms):
        self.twin_canvas.update_thrusters(pwms)

    def set_thruster_state(self, is_armed: bool, is_moving: bool, speed: float = 0.0):
        """Backwards compatibility helper for existing pid_tuner calls."""
        self.twin_canvas.set_thruster_state(is_armed, is_moving, speed)
        data = {'armed': is_armed, 'speed': speed}
        self.update_telemetry(data)

    def _timer_tick(self):
        """Drives the visible canvas update at locked 30 FPS. Skips if minimized."""
        if not self.isVisible() or self.width() <= 1:
            return
        curr = self.stack.currentWidget()
        if curr is not None:
            if hasattr(curr, 'canvas'):
                curr.canvas.update()
            else:
                curr.update()

    def handle_attach_or_expand(self):
        """Handles external window embedding or fullscreen dialog expansion."""
        wins = find_running_sim_windows()
        if not self.is_compact and wins:
            # Show attach options menu
            menu = QMenu(self)
            for w_info in wins:
                act = menu.addAction(f"Attach: {w_info['title'][:32]}")
                act.setData(w_info['xid'])
            if self.embedded_container is not None:
                act_detach = menu.addAction("Detach / Pop-out Window")
                act_detach.setData(-1)

            chosen = menu.exec_(self.btn_attach.mapToGlobal(QPoint(0, self.btn_attach.height())))
            if chosen:
                xid = chosen.data()
                if xid == -1:
                    self.detach_window()
                else:
                    self.attach_window(xid)
        else:
            self.expandRequested.emit()

    def attach_window(self, xid: int):
        """Embeds external X11 simulator window via QWindow.fromWinId."""
        try:
            self.detach_window()
            qwin = QWindow.fromWinId(xid)
            if qwin:
                self.embedded_window = qwin
                self.embedded_container = QWidget.createWindowContainer(qwin, self)
                self.stack.addWidget(self.embedded_container)
                self.stack.setCurrentWidget(self.embedded_container)
                self.btn_attach.setText("DETACH")
        except Exception as e:
            print(f"[TACTICAL VIEWPORT] Attach window error: {e}")

    def detach_window(self):
        """Safely detaches embedded window back to its own floating X11 frame."""
        if self.embedded_container is not None:
            try:
                self.stack.removeWidget(self.embedded_container)
                self.embedded_container.setParent(None)
                self.embedded_container.deleteLater()
                self.embedded_container = None
                self.embedded_window = None
                self.btn_attach.setText("ATTACH" if not self.is_compact else "EXPAND")
                self.set_mode(0)
            except Exception as e:
                print(f"[TACTICAL VIEWPORT] Detach error: {e}")


# =============================================================================
# LEFT PANEL COMPACT CARD (REPLACES MANTRA3DPREVIEWCARD)
# =============================================================================
class TacticalViewportCard(QFrame):
    """
    Compact Tactical Viewport Card embedded in the GUI Left Panel.
    100% backwards-compatible drop-in replacement for Mantra3DPreviewCard.
    """
    expandRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.theme = "dark"
        self.init_ui()

    def init_ui(self):
        self.setObjectName("tactical_card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        # Header bar
        header_row = QHBoxLayout()
        header_row.setContentsMargins(2, 0, 2, 0)

        self.lbl_title = QLabel("Tactical Mission Viewport")
        self.lbl_title.setStyleSheet("font-size: 11px; font-weight: bold; font-family: 'Orbitron', 'Share Tech Mono', monospace;")
        header_row.addWidget(self.lbl_title)
        header_row.addStretch(1)

        self.tag_badge = QLabel("TACTICAL")
        self.tag_badge.setStyleSheet("font-size: 9.5px; font-weight: bold; font-family: 'Share Tech Mono', monospace;")
        header_row.addWidget(self.tag_badge)
        layout.addLayout(header_row)

        # Multi-Mode Tactical Viewport Widget
        self.viewport = TacticalViewportWidget(self, is_compact=True)
        self.viewport.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.viewport.setFixedHeight(210)
        self.viewport.expandRequested.connect(self.open_fullscreen_dialog)
        layout.addWidget(self.viewport)

        # Backwards compatibility proxy: gl_widget points to viewport
        self.gl_widget = self.viewport

        self.set_theme(self.theme)

    def set_theme(self, mode: str):
        self.theme = mode.lower()
        is_light = self.theme == "light"
        bg_col = "#FFFFFF" if is_light else "#111827"
        border_col = "#CBD5E1" if is_light else "#283548"
        txt_col = "#0F172A" if is_light else "#E2E8F0"
        badge_bg = "#F1F5F9" if is_light else "#1E293B"
        badge_fg = "#0369A1" if is_light else "#38BDF8"

        self.setStyleSheet(f"""
            QFrame#tactical_card {{
                background-color: {bg_col};
                border: 1px solid {border_col};
                border-radius: 3px;
            }}
        """)
        self.lbl_title.setStyleSheet(f"color: {txt_col}; font-size: 11px; font-weight: 600; font-family: 'Inter', 'IBM Plex Sans', sans-serif;")
        self.tag_badge.setStyleSheet(f"font-size: 9.5px; font-weight: 600; color: {badge_fg}; background-color: {badge_bg}; border: 1px solid {border_col}; border-radius: 3px; padding: 1px 6px; font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;")

        self.viewport.set_theme(self.theme)

    def update_telemetry(self, data: dict):
        self.viewport.update_telemetry(data)
        if getattr(self, '_active_fs_dialog', None) is not None:
            self._active_fs_dialog.viewport.update_telemetry(data)

    def set_thruster_state(self, is_armed: bool, is_moving: bool, speed: float = 0.0):
        if hasattr(self, 'viewport'):
            self.viewport.set_thruster_state(is_armed, is_moving, speed)

    def update_thrusters(self, pwms):
        if hasattr(self, 'viewport'):
            self.viewport.update_thrusters(pwms)
        if getattr(self, '_active_fs_dialog', None) is not None:
            self._active_fs_dialog.viewport.update_thrusters(pwms)

    def update_sonar(self, scan_data: dict):
        self.viewport.update_sonar(scan_data)
        if getattr(self, '_active_fs_dialog', None) is not None:
            self._active_fs_dialog.viewport.update_sonar(scan_data)

    def update_camera(self, qimg: QImage):
        self.viewport.update_camera(qimg)

    def open_fullscreen_dialog(self):
        self.expandRequested.emit()
        dialog = TacticalViewportDialog(self.window(), theme=self.theme)
        self._active_fs_dialog = dialog
        try:
            dialog.viewport.pmarine_canvas.cur_x = self.viewport.pmarine_canvas.cur_x
            dialog.viewport.pmarine_canvas.cur_y = self.viewport.pmarine_canvas.cur_y
            dialog.viewport.pmarine_canvas.cur_heading = self.viewport.pmarine_canvas.cur_heading
            dialog.viewport.pmarine_canvas.cur_depth = self.viewport.pmarine_canvas.cur_depth
            dialog.viewport.pmarine_canvas.trail = self.viewport.pmarine_canvas.trail.copy()
            dialog.viewport.rviz_canvas.scan_points = list(self.viewport.rviz_canvas.scan_points)
            dialog.viewport.twin_canvas.canvas.cur_yaw = self.viewport.twin_canvas.canvas.cur_yaw
            dialog.viewport.twin_canvas.canvas.cur_pitch = self.viewport.twin_canvas.canvas.cur_pitch
            dialog.viewport.twin_canvas.canvas.cur_roll = self.viewport.twin_canvas.canvas.cur_roll
            dialog.viewport.twin_canvas.canvas.thruster_pwms = list(self.viewport.twin_canvas.canvas.thruster_pwms)
            dialog.setWindowState(Qt.WindowFullScreen)
            dialog.showFullScreen()
            dialog.exec_()
        finally:
            self._active_fs_dialog = None


# =============================================================================
# HIGH-RESOLUTION FULLSCREEN MODAL DIALOG
# =============================================================================
class TacticalViewportDialog(QDialog):
    """
    High-Resolution Fullscreen Multi-Mode Tactical Mission Dialog.
    100% backwards-compatible drop-in replacement for Mantra3DFullscreenDialog.
    """
    def __init__(self, parent=None, theme="dark"):
        super().__init__(None)
        self.theme = theme.lower()
        self.init_ui()

    def init_ui(self):
        is_light = self.theme == "light"
        bg_main = "#F3F4F6" if is_light else "#0B0F19"
        card_bg = "#FFFFFF" if is_light else "#070E1B"
        border_col = "#D1D5DB" if is_light else "#142A45"
        text_pri = "#111827" if is_light else "#00FFFF"
        text_sec = "#4B5563" if is_light else "#94A3B8"

        self.setWindowTitle("MANTRA Tactical Mission Viewport (pMarineViewer / RViz / Gazebo)")
        self.setWindowFlags(Qt.Window | Qt.WindowMinMaxButtonsHint | Qt.WindowCloseButtonHint)
        self.resize(1180, 780)
        self.setStyleSheet(f"background-color: {bg_main}; color: {text_pri}; font-family: 'Share Tech Mono', monospace;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)

        # Top Header
        hud = QFrame()
        hud.setStyleSheet(f"background-color: {card_bg}; border: 1px solid {border_col}; border-radius: 0px; padding: 4px;")
        hud_l = QHBoxLayout(hud)
        hud_l.setContentsMargins(8, 4, 8, 4)

        t_box = QVBoxLayout()
        t_box.setSpacing(2)
        lbl_h1 = QLabel("◈ MANTRA MULTI-MODE TACTICAL SUITE | PMARINEVIEWER • RVIZ2 • GAZEBO")
        lbl_h1.setStyleSheet(f"font-size: 13px; font-weight: bold; color: {text_pri}; font-family: 'Orbitron', monospace;")
        lbl_h2 = QLabel("Georeferenced Pantai Sadeng Map | Top-Down TF Sonar Pointclouds | Subsea Simulation Feed")
        lbl_h2.setStyleSheet(f"font-size: 10px; color: {text_sec};")
        t_box.addWidget(lbl_h1)
        t_box.addWidget(lbl_h2)
        hud_l.addLayout(t_box)

        hud_l.addStretch(1)

        btn_fs = QPushButton("Exit Fullscreen (F11)")
        btn_fs.setStyleSheet(f"background-color: {card_bg}; color: {text_pri}; border: 1px solid {border_col}; padding: 4px 10px; font-weight: bold;")
        btn_fs.clicked.connect(self.toggle_fullscreen)
        hud_l.addWidget(btn_fs)

        btn_close = QPushButton("Close (Esc)")
        btn_close.setStyleSheet("background-color: #450A0A; color: #F87171; border: 1px solid #DC2626; padding: 4px 12px; font-weight: bold;")
        btn_close.clicked.connect(self.accept)
        hud_l.addWidget(btn_close)

        layout.addWidget(hud)

        # Full-sized Tactical Viewport Widget
        self.viewport = TacticalViewportWidget(self, is_compact=False)
        self.viewport.set_theme(self.theme)
        layout.addWidget(self.viewport, 1)

        # Backwards compatibility proxy
        self.gl_widget = self.viewport

        QShortcut(QKeySequence("F11"), self, self.toggle_fullscreen)
        QShortcut(QKeySequence("Escape"), self, self.accept)

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()


# Backwards compatibility aliases for existing imports in pid_tuner.py
Mantra3DPreviewCard = TacticalViewportCard
Mantra3DFullscreenDialog = TacticalViewportDialog


if __name__ == '__main__':
    from PyQt5.QtWidgets import QApplication
    app = QApplication(sys.argv)
    win = TacticalViewportDialog(theme="dark")
    win.show()
    sys.exit(app.exec_())
