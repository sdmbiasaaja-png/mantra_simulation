#!/usr/bin/env python3
"""
MANTRA ROV - Dynamic 3D Gazebo World & Obstacle Perception Manager
File: gazebo_world_obstacle_manager.py

Single Source of Truth:
1. Dynamically parses 'bluerov2_heavy_underwater.world' and child SDF models
   ('research_submarine', 'giant_blue_whale', 'sand_heightmap') to extract centimeter-exact
   poses and 3D collision bounding boxes.
2. Unifies coordinate frames:
   - Gazebo ENU: Z=0 is water surface, Z < 0 is underwater.
   - Subsea Depth: Depth = -Z (positive meters downward).
3. Tracks dynamic obstacles (e.g. moving Giant Blue Whale from '/whale/pose' and '/whale/odom')
   and user-injected dummy obstacles, predicting future positions (3-5s lookahead).
4. Evaluates smart 3D clearance:
   - OVER-PASS / CRUISE-OVER: If obstacle is deeper than ROV, safely cruises ABOVE the obstacle.
   - UNDER-PASS: If obstacle is shallow and vertical gap to seabed >= 2.95m, safely dives BELOW.
   - LATERAL BYPASS: If vertical clearance is constrained, steers smoothly around obstacle perimeter.
5. 3D Artificial Potential Field (APF) + Tangential Sliding:
   Injects continuous repulsive velocity vectors so the ROV can NEVER touch, clip, or get wedged
   on top of an obstacle.
"""

import math
import os
import threading
import xml.etree.ElementTree as ET
from typing import Dict, Optional, Tuple

MAX_XML_BYTES = 5 * 1024 * 1024


def _safe_parse_xml(xml_path: str) -> ET.ElementTree:
    """Parse local XML safely after verifying file size and rejecting DTD/ENTITY declarations."""
    if os.path.getsize(xml_path) > MAX_XML_BYTES:
        raise ValueError(f"XML file exceeds {MAX_XML_BYTES} bytes: {xml_path}")
    with open(xml_path, "r", encoding="utf-8") as f:
        raw = f.read(MAX_XML_BYTES + 1)
    if len(raw) > MAX_XML_BYTES:
        raise ValueError(f"XML content exceeds {MAX_XML_BYTES} bytes")
    upper = raw[:4096].upper()
    if "<!DOCTYPE" in upper or "<!ENTITY" in upper:
        raise ValueError("Unsafe DTD/ENTITY declaration rejected in XML")
    return ET.ElementTree(ET.fromstring(raw))


class Obstacle3D:
    """Represents a 3D obstacle with real-time pose, velocity, and bounding geometry."""
    def __init__(
        self,
        name: str,
        x: float = 0.0,
        y: float = 0.0,
        z: float = -4.5,
        roll: float = 0.0,
        pitch: float = 0.0,
        yaw: float = 0.0,
        local_min_x: float = -1.0,
        local_max_x: float = 1.0,
        local_min_y: float = -0.5,
        local_max_y: float = 0.5,
        local_min_z: float = -0.5,
        local_max_z: float = 0.5,
        is_dynamic: bool = False,
        is_dummy: bool = False,
    ):
        self.name = name
        self.x = float(x) if math.isfinite(float(x)) else 0.0
        self.y = float(y) if math.isfinite(float(y)) else 0.0
        self.z = float(z) if math.isfinite(float(z)) else -4.5  # Gazebo ENU: z < 0 underwater
        self.roll = float(roll) if math.isfinite(float(roll)) else 0.0
        self.pitch = float(pitch) if math.isfinite(float(pitch)) else 0.0
        self.yaw = float(yaw) if math.isfinite(float(yaw)) else 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.vz = 0.0
        self.is_dynamic = is_dynamic
        self.is_dummy = is_dummy

        # Local bounding box relative to model origin
        self.local_min_x = float(local_min_x)
        self.local_max_x = float(local_max_x)
        self.local_min_y = float(local_min_y)
        self.local_max_y = float(local_max_y)
        self.local_min_z = float(local_min_z)
        self.local_max_z = float(local_max_z)

    @property
    def depth(self) -> float:
        """Subsea depth in meters (positive down)."""
        return abs(self.z)

    @property
    def z_top(self) -> float:
        """Highest point in Gazebo world ENU (closest to surface)."""
        return self.z + self.local_max_z

    @property
    def z_bottom(self) -> float:
        """Lowest point in Gazebo world ENU (closest to seabed)."""
        return self.z + self.local_min_z

    @property
    def depth_top(self) -> float:
        """Shallowest depth in subsea frame (e.g. 2.44m for submarine sail)."""
        return abs(self.z_top)

    @property
    def depth_bottom(self) -> float:
        """Deepest depth in subsea frame (e.g. 3.35m for submarine keel)."""
        return abs(self.z_bottom)

    def get_world_bbox(self, margin_xy: float = 0.0, margin_z: float = 0.0) -> Tuple[float, float, float, float, float, float]:
        """
        Returns (x_min, x_max, y_min, y_max, z_min, z_max) in Gazebo world ENU coordinates,
        accounting for planar yaw rotation and optional safety margins.
        """
        cos_y = math.cos(self.yaw)
        sin_y = math.sin(self.yaw)

        corners_x = [self.local_min_x, self.local_max_x]
        corners_y = [self.local_min_y, self.local_max_y]

        world_xs = []
        world_ys = []
        for lx in corners_x:
            for ly in corners_y:
                wx = self.x + lx * cos_y - ly * sin_y
                wy = self.y + lx * sin_y + ly * cos_y
                world_xs.append(wx)
                world_ys.append(wy)

        x_min = min(world_xs) - margin_xy
        x_max = max(world_xs) + margin_xy
        y_min = min(world_ys) - margin_xy
        y_max = max(world_ys) + margin_xy
        z_min = self.z + self.local_min_z - margin_z
        z_max = self.z + self.local_max_z + margin_z

        return x_min, x_max, y_min, y_max, z_min, z_max

    def get_predicted_bbox(self, lookahead_sec: float = 3.5, margin_xy: float = 0.0, margin_z: float = 0.0) -> Tuple[float, float, float, float, float, float]:
        """Projects future bounding box for dynamic obstacles."""
        cur_bbox = self.get_world_bbox(margin_xy, margin_z)
        if not self.is_dynamic or (abs(self.vx) < 0.02 and abs(self.vy) < 0.02 and abs(self.vz) < 0.02):
            return cur_bbox

        dx = self.vx * lookahead_sec
        dy = self.vy * lookahead_sec
        dz = self.vz * lookahead_sec

        x_min = min(cur_bbox[0], cur_bbox[0] + dx)
        x_max = max(cur_bbox[1], cur_bbox[1] + dx)
        y_min = min(cur_bbox[2], cur_bbox[2] + dy)
        y_max = max(cur_bbox[3], cur_bbox[3] + dy)
        z_min = min(cur_bbox[4], cur_bbox[4] + dz)
        z_max = max(cur_bbox[5], cur_bbox[5] + dz)

        return x_min, x_max, y_min, y_max, z_min, z_max

    def get_closest_point(self, rov_pos: Tuple[float, float, float]) -> Tuple[float, float, float]:
        """Calculates the closest point on the obstacle bounding volume to the ROV."""
        xr, yr, zr = rov_pos
        x_min, x_max, y_min, y_max, z_min, z_max = self.get_world_bbox(margin_xy=0.0, margin_z=0.0)

        cx = max(x_min, min(x_max, xr))
        cy = max(y_min, min(y_max, yr))
        cz = max(z_min, min(z_max, zr))
        return cx, cy, cz

    def compute_surface_distance(self, rov_pos: Tuple[float, float, float]) -> Tuple[float, Tuple[float, float, float]]:
        """
        Returns (distance, normal_vector) from obstacle surface to ROV position.
        Normal vector points outward from the obstacle towards the ROV.
        """
        xr, yr, zr = rov_pos
        cx, cy, cz = self.get_closest_point(rov_pos)
        dx = xr - cx
        dy = yr - cy
        dz = zr - cz
        dist = math.hypot(dx, math.hypot(dy, dz))

        if dist < 1e-4:
            x_min, x_max, y_min, y_max, z_min, z_max = self.get_world_bbox(margin_xy=0.0, margin_z=0.0)
            d_left = abs(xr - x_min)
            d_right = abs(x_max - xr)
            d_bottom = abs(yr - y_min)
            d_top = abs(y_max - yr)
            d_down = abs(zr - z_min)
            d_up = abs(z_max - zr)
            min_side = min(d_left, d_right, d_bottom, d_top, d_down, d_up)

            if min_side == d_up:
                return 0.0, (0.0, 0.0, 1.0)
            elif min_side == d_down:
                return 0.0, (0.0, 0.0, -1.0)
            elif min_side == d_left:
                return 0.0, (-1.0, 0.0, 0.0)
            elif min_side == d_right:
                return 0.0, (1.0, 0.0, 0.0)
            elif min_side == d_bottom:
                return 0.0, (0.0, -1.0, 0.0)
            else:
                return 0.0, (0.0, 1.0, 0.0)

        nx = dx / dist
        ny = dy / dist
        nz = dz / dist
        return dist, (nx, ny, nz)


class ClearanceDecision:
    """Output decision structure of the 3D Clearance Evaluator."""
    def __init__(
        self,
        mode: str = "CLEAR",  # CLEAR, OVER_PASS, UNDER_PASS, UNDER_PASS_DIVING, LATERAL_BYPASS
        target_depth: float = 3.0,
        repulsive_vel: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        status_text: str = "CLEAR — Survey Datum",
        active_obstacle: str = "",
        min_distance: float = 99.0,
        is_wedging_hazard: bool = False,
    ):
        self.mode = mode
        self.target_depth = float(target_depth)
        self.repulsive_vel = repulsive_vel
        self.status_text = status_text
        self.active_obstacle = active_obstacle
        self.min_distance = float(min_distance)
        self.is_wedging_hazard = is_wedging_hazard


class GazeboWorldObstacleManager:
    """
    Parses and manages live 3D obstacle perception directly from Gazebo.
    Provides single source of truth for ros2_moos_bridge, mantra_3d_viewer, and pid_tuner.
    """
    def __init__(self, world_path: Optional[str] = None):
        self._lock = threading.RLock()
        self.obstacles: Dict[str, Obstacle3D] = {}
        self.seabed_elevation: float = -10.0  # Gazebo ENU: z = -10.0m
        self.water_surface_elevation: float = 0.0  # Gazebo ENU: z = 0.0m
        self.world_path = world_path or self._find_default_world_path()
        self.load_world(self.world_path)

    @property
    def seabed_depth(self) -> float:
        return abs(self.seabed_elevation)

    def _workspace_roots(self):
        here = os.path.abspath(os.path.dirname(__file__))
        ws_from_pkg = os.path.abspath(os.path.join(here, '..', '..', '..'))
        return [
            os.environ.get('COLCON_WS', ''),
            ws_from_pkg,
            os.path.expanduser('~/Documents/mantrarov_ws'),
        ]

    def _find_default_world_path(self) -> str:
        here = os.path.abspath(os.path.dirname(__file__))
        ws_from_pkg = os.path.abspath(os.path.join(here, '..', '..', '..'))
        for root in self._workspace_roots():
            if not root:
                continue
            c = os.path.join(root, 'src', 'bluerov2_gz', 'worlds', 'bluerov2_heavy_underwater.world')
            if os.path.isfile(c):
                return c
        return os.path.join(ws_from_pkg, 'src', 'bluerov2_gz', 'worlds', 'bluerov2_heavy_underwater.world')

    def _find_model_sdf_path(self, model_name: str) -> Optional[str]:
        for root in self._workspace_roots():
            if not root:
                continue
            c = os.path.join(root, 'src', 'bluerov2_gz', 'models', model_name, 'model.sdf')
            if os.path.isfile(c):
                return c
        return None

    def _parse_model_sdf_bounds(self, sdf_path: str) -> Tuple[float, float, float, float, float, float]:
        """Parses model.sdf to compute accurate local bounding box [min_x..max_x, min_y..max_y, min_z..max_z]."""
        min_x, max_x = float('inf'), float('-inf')
        min_y, max_y = float('inf'), float('-inf')
        min_z, max_z = float('inf'), float('-inf')

        try:
            tree = _safe_parse_xml(sdf_path)
            root = tree.getroot()
            link = root.find('model/link')
            if link is None:
                return -1.0, 1.0, -0.5, 0.5, -0.5, 0.5

            elements = link.findall('collision') + link.findall('visual')
            for elem in elements:
                pose_elem = elem.find('pose')
                pose_str = pose_elem.text if pose_elem is not None and pose_elem.text else '0 0 0 0 0 0'
                vals = [float(v) for v in pose_str.split()]
                px = vals[0] if len(vals) > 0 else 0.0
                py = vals[1] if len(vals) > 1 else 0.0
                pz = vals[2] if len(vals) > 2 else 0.0

                geom = elem.find('geometry')
                if geom is None:
                    continue

                rx, ry, rz = 0.2, 0.2, 0.2
                if geom.find('cylinder') is not None:
                    r = float(geom.find('cylinder/radius').text)
                    length = float(geom.find('cylinder/length').text)
                    rx, ry, rz = length * 0.5, r, r
                elif geom.find('sphere') is not None:
                    r = float(geom.find('sphere/radius').text)
                    rx, ry, rz = r, r, r
                elif geom.find('box') is not None:
                    size_vals = [float(v) for v in geom.find('box/size').text.split()]
                    rx = size_vals[0] * 0.5
                    ry = size_vals[1] * 0.5
                    rz = size_vals[2] * 0.5

                min_x = min(min_x, px - rx); max_x = max(max_x, px + rx)
                min_y = min(min_y, py - ry); max_y = max(max_y, py + ry)
                min_z = min(min_z, pz - rz); max_z = max(max_z, pz + rz)

            if math.isinf(min_x):
                return -1.0, 1.0, -0.5, 0.5, -0.5, 0.5
            return min_x, max_x, min_y, max_y, min_z, max_z
        except Exception:
            return -1.0, 1.0, -0.5, 0.5, -0.5, 0.5

    def load_world(self, world_path: str):
        """Loads and parses the Gazebo simulation world."""
        if not os.path.isfile(world_path):
            self._load_fallback_defaults()
            return

        try:
            tree = _safe_parse_xml(world_path)
            root = tree.getroot()
            world = root.find('world')
            if world is None:
                self._load_fallback_defaults()
                return

            # 1. Parse sand_heightmap elevation
            for inc in world.findall('include'):
                uri = inc.find('uri').text if inc.find('uri') is not None and inc.find('uri').text else ''
                if 'sand_heightmap' in uri:
                    pose_elem = inc.find('pose')
                    if pose_elem is not None and pose_elem.text:
                        p_vals = [float(v) for v in pose_elem.text.split()]
                        if len(p_vals) >= 3:
                            self.seabed_elevation = p_vals[2]

            # 2. Parse stationary models (e.g. research_submarine)
            for inc in world.findall('include'):
                uri = inc.find('uri').text if inc.find('uri') is not None and inc.find('uri').text else ''
                name = inc.find('name').text if inc.find('name') is not None and inc.find('name').text else uri.split('//')[-1]
                if 'research_submarine' in uri or 'research_submarine' in name:
                    pose_elem = inc.find('pose')
                    p_vals = [float(v) for v in pose_elem.text.split()] if pose_elem is not None and pose_elem.text else [8.0, -8.0, -3.0, 0, 0, 3.14159]
                    x = p_vals[0] if len(p_vals) > 0 else 8.0
                    y = p_vals[1] if len(p_vals) > 1 else -8.0
                    z = p_vals[2] if len(p_vals) > 2 else -3.0
                    yaw = p_vals[5] if len(p_vals) > 5 else 3.14159

                    sdf_file = self._find_model_sdf_path('research_submarine')
                    if sdf_file:
                        mx, xx, my, xy, mz, xz = self._parse_model_sdf_bounds(sdf_file)
                    else:
                        mx, xx, my, xy, mz, xz = -1.30, 1.22, -0.47, 0.47, -0.35, 0.56

                    self.obstacles['research_submarine'] = Obstacle3D(
                        name='research_submarine',
                        x=x, y=y, z=z, yaw=yaw,
                        local_min_x=mx, local_max_x=xx,
                        local_min_y=my, local_max_y=xy,
                        local_min_z=mz, local_max_z=xz,
                        is_dynamic=False,
                    )

            # 3. Parse actor models (e.g. giant_blue_whale)
            for act in world.findall('actor'):
                name = act.get('name', 'giant_blue_whale')
                if 'whale' in name:
                    scale_elem = act.find('skin/scale')
                    s_vals = [float(v) for v in scale_elem.text.split()] if scale_elem is not None and scale_elem.text else [0.35, 0.35, 0.35]
                    sx, sy, sz = s_vals[0], s_vals[1], s_vals[2]

                    wp0_elem = act.find('script/trajectory/waypoint/pose')
                    p_vals = [float(v) for v in wp0_elem.text.split()] if wp0_elem is not None and wp0_elem.text else [16.0, 0.10, -3.00, 0, 0, 3.14159]
                    x = p_vals[0] if len(p_vals) > 0 else 16.0
                    y = p_vals[1] if len(p_vals) > 1 else 0.10
                    z = p_vals[2] if len(p_vals) > 2 else -3.00
                    yaw = p_vals[5] if len(p_vals) > 5 else 3.14159

                    mx = -7.80 * sx
                    xx = 6.80 * sx
                    my = -1.32 * sy
                    xy = 1.32 * sy
                    mz = -0.90 * sz
                    xz = 0.70 * sz

                    self.obstacles['giant_blue_whale'] = Obstacle3D(
                        name='giant_blue_whale',
                        x=x, y=y, z=z, yaw=yaw,
                        local_min_x=mx, local_max_x=xx,
                        local_min_y=my, local_max_y=xy,
                        local_min_z=mz, local_max_z=xz,
                        is_dynamic=True,
                    )
        except Exception:
            self._load_fallback_defaults()

    def _load_fallback_defaults(self):
        """Loads canonical Gazebo dimensions if world XML cannot be parsed."""
        self.seabed_elevation = -10.0
        self.obstacles['research_submarine'] = Obstacle3D(
            name='research_submarine',
            x=8.0, y=-8.0, z=-3.00, yaw=math.pi,
            local_min_x=-1.30, local_max_x=1.22,
            local_min_y=-0.47, local_max_y=0.47,
            local_min_z=-0.35, local_max_z=0.56,
            is_dynamic=False,
        )
        self.obstacles['giant_blue_whale'] = Obstacle3D(
            name='giant_blue_whale',
            x=16.0, y=0.0, z=-3.00, yaw=math.pi,
            local_min_x=-2.73, local_max_x=2.38,
            local_min_y=-0.46, local_max_y=0.46,
            local_min_z=-0.32, local_max_z=0.25,
            is_dynamic=True,
        )

    def update_dynamic_pose(
        self,
        name: str,
        x: float,
        y: float,
        z: float,
        yaw: float,
        vx: float = 0.0,
        vy: float = 0.0,
        vz: float = 0.0,
    ):
        """Updates live position and velocity from ROS 2 dynamic topics."""
        vals = (float(x), float(y), float(z), float(yaw), float(vx), float(vy), float(vz))
        if not all(math.isfinite(v) for v in vals):
            return
        with self._lock:
            if name in self.obstacles:
                obs = self.obstacles[name]
                obs.x, obs.y, obs.z, obs.yaw, obs.vx, obs.vy, obs.vz = vals

    def add_or_update_dummy_obstacle(
        self,
        label: str,
        x: float,
        y: float,
        radius: float = 1.1,
        z: float = -3.0,
        half_height: float = 0.55,
    ):
        """Registers or updates a virtual/dummy obstacle so 3D Dive-Under & APF also respect it."""
        vals = (float(x), float(y), float(radius), float(z), float(half_height))
        if not all(math.isfinite(v) for v in vals):
            return
        radius_c = max(0.1, min(20.0, float(radius)))
        hh_c = max(0.1, min(10.0, float(half_height)))
        with self._lock:
            self.obstacles[str(label)[:64]] = Obstacle3D(
                name=str(label)[:64],
                x=float(x),
                y=float(y),
                z=float(z),
                yaw=0.0,
                local_min_x=-radius_c,
                local_max_x=radius_c,
                local_min_y=-radius_c,
                local_max_y=radius_c,
                local_min_z=-hh_c,
                local_max_z=hh_c,
                is_dynamic=False,
                is_dummy=True,
            )

    def clear_dummy_obstacles(self):
        """Removes all user-created dummy obstacles while preserving physical Gazebo world obstacles."""
        with self._lock:
            for key in [k for k, v in self.obstacles.items() if getattr(v, 'is_dummy', False)]:
                del self.obstacles[key]

    def evaluate_3d_clearance(
        self,
        rov_pos: Tuple[float, float, float],
        cruise_depth: float = 3.00,
        enable_dive_under: bool = True,
        lookahead_distance: float = 14.0,
    ) -> ClearanceDecision:
        """
        Dynamically evaluates 3D spatial clearance between ROV and all Gazebo obstacles.
        """
        xr, yr, zr = float(rov_pos[0]), float(rov_pos[1]), float(rov_pos[2])
        if not all(math.isfinite(v) for v in (xr, yr, zr, float(cruise_depth))):
            return ClearanceDecision(mode="CLEAR", target_depth=3.00)
        cur_depth = abs(zr)
        margin_xy = 2.50
        margin_z = 1.80
        rov_height = 0.45

        closest_obs = None
        closest_dist = 999.0
        closest_normal = (0.0, 0.0, 0.0)

        with self._lock:
            obs_snapshot = list(self.obstacles.items())

        for name, obs in obs_snapshot:
            dist, normal = obs.compute_surface_distance((xr, yr, zr))
            if dist < closest_dist:
                closest_dist = dist
                closest_obs = obs
                closest_normal = normal

        rep_vx, rep_vy, rep_vz = 0.0, 0.0, 0.0
        is_wedging = False
        d_safe = 2.20
        d_crit = 0.80

        if closest_obs is not None and closest_dist < d_safe:
            eff_d = max(0.20, closest_dist)
            rep_mag = min(0.35, 0.20 * ((1.0 / eff_d) - (1.0 / d_safe)) / (eff_d * eff_d))
            rep_vx = rep_mag * closest_normal[0]
            rep_vy = rep_mag * closest_normal[1]
            rep_vz = rep_mag * closest_normal[2]

            if closest_dist < d_crit:
                is_wedging = True
                rep_vx += 0.25 * closest_normal[0]
                rep_vy += 0.25 * closest_normal[1]
                rep_vz += 0.35 * closest_normal[2]

        if closest_obs is None:
            return ClearanceDecision(
                mode="CLEAR",
                target_depth=cruise_depth,
                repulsive_vel=(0.0, 0.0, 0.0),
                status_text=f"CLEAR — Survey Depth {cruise_depth:.2f}m",
                min_distance=closest_dist,
                is_wedging_hazard=False,
            )

        obs = closest_obs
        name = obs.name
        obs_depth_top = obs.depth_top
        obs_depth_bottom = obs.depth_bottom
        seabed_d = self.seabed_depth

        x_min, x_max, y_min, y_max, z_min, z_max = obs.get_world_bbox(margin_xy=0.0, margin_z=0.0)

        if obs.name == 'giant_blue_whale':
            in_horizontal_zone = ((x_min - 7.50) <= xr <= (x_max + 1.80)) and ((y_min - 2.50) <= yr <= (y_max + 2.50))
        elif obs.name == 'research_submarine':
            in_horizontal_zone = ((x_min - 1.80) <= xr <= (x_max + 7.50)) and ((y_min - 2.50) <= yr <= (y_max + 2.50))
        else:
            dx_center = abs(xr - obs.x)
            dy_center = abs(yr - obs.y)
            in_horizontal_zone = (dx_center <= (obs.local_max_x - obs.local_min_x) * 0.5 + 7.50) and \
                                 (dy_center <= (obs.local_max_y - obs.local_min_y) * 0.5 + margin_xy)

        if not in_horizontal_zone:
            return ClearanceDecision(
                mode="CLEAR",
                target_depth=cruise_depth,
                repulsive_vel=(rep_vx, rep_vy, rep_vz),
                status_text=f"CLEAR — Survey Depth {cruise_depth:.2f}m",
                min_distance=closest_dist,
                is_wedging_hazard=is_wedging,
            )

        if obs_depth_top >= (cruise_depth + margin_z):
            target_depth = cruise_depth
            status_text = f"OVER-PASS ACTIVE — Safely cruising ABOVE {name} (+{obs_depth_top - cruise_depth:.2f}m Clearance)"
            return ClearanceDecision(
                mode="OVER_PASS",
                target_depth=target_depth,
                repulsive_vel=(rep_vx, rep_vy, rep_vz),
                status_text=status_text,
                active_obstacle=name,
                min_distance=closest_dist,
                is_wedging_hazard=is_wedging,
            )

        under_gap = seabed_d - obs_depth_bottom
        can_dive_under = (under_gap >= (rov_height + 2.50)) and enable_dive_under

        if can_dive_under:
            target_under = round(obs_depth_bottom + margin_z, 2)
            target_under = min(seabed_d - 1.20, target_under)

            if cur_depth < (target_under - 0.40):
                status_text = f"DIVE-UNDER ENGAGED — Plunging below {name} to {target_under:.2f}m (Gap={under_gap:.1f}m)"
                mode_str = "UNDER_PASS_DIVING"
            else:
                status_text = f"DIVE-UNDER PASSING — Gliding below {name} at {target_under:.2f}m"
                mode_str = "UNDER_PASS"

            return ClearanceDecision(
                mode=mode_str,
                target_depth=target_under,
                repulsive_vel=(rep_vx, rep_vy, rep_vz),
                status_text=status_text,
                active_obstacle=name,
                min_distance=closest_dist,
                is_wedging_hazard=is_wedging,
            )

        status_text = f"LATERAL BYPASS ACTIVE — Swerving around {name} perimeter"
        tan_vx, tan_vy = 0.0, 0.0
        if closest_dist < 2.50:
            flank_dir = 1.0 if yr >= (obs.y - 0.05) else -1.0
            tan_mag = min(0.18, 0.15 * (2.50 - closest_dist) / 2.50)
            tan_vy = flank_dir * tan_mag
            rep_vx = max(-0.10, rep_vx)

        rep_vx_lat = rep_vx + tan_vx
        rep_vy_lat = rep_vy + tan_vy
        return ClearanceDecision(
            mode="LATERAL_BYPASS",
            target_depth=cruise_depth,
            repulsive_vel=(rep_vx_lat, rep_vy_lat, rep_vz),
            status_text=status_text,
            active_obstacle=name,
            min_distance=closest_dist,
            is_wedging_hazard=is_wedging,
        )


_GLOBAL_MANAGER: Optional[GazeboWorldObstacleManager] = None


def get_obstacle_manager() -> GazeboWorldObstacleManager:
    global _GLOBAL_MANAGER
    if _GLOBAL_MANAGER is None:
        _GLOBAL_MANAGER = GazeboWorldObstacleManager()
    return _GLOBAL_MANAGER
