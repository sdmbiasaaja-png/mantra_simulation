#!/usr/bin/env python3
"""
MANTRA ROV - 3D Forward-Looking Sonar (FLS) & Multibeam Echosounder (MBES) Sensor Emulator
File: scripts/fls_mbes_3d_sensor.py

Simulates high-resolution 3D acoustic perception for underwater obstacle avoidance:
1. 3D Forward-Looking Sonar (FLS):
   - FOV: 60° horizontal x 30° vertical, range 12m.
   - Detects suspended underwater obstacles (e.g., submarine hull, marine life, floating hazards).
   - Computes 3D bounding geometry: horizontal distance, top depth, bottom keel depth, and vertical clearance.
   - Publishes /mantra/fls_3d/obstacle (JSON) and /mantra/fls_3d/points (sensor_msgs/PointCloud2).
2. Multibeam Echosounder (MBES):
   - Wide downward bathymetric swath (120° fan).
   - Measures true seabed depth (nominal 8.0m in Sadeng harbor) and bottom altitude.
   - Publishes /mantra/mbes/seabed_depth (Float64), /mantra/mbes/altitude (Float64), and /mantra/mbes/points (PointCloud2).
"""

import sys
import os
import math
import time
import json
import numpy as np

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from std_msgs.msg import String, Float64, Bool
from geometry_msgs.msg import PoseStamped
from sensor_msgs.msg import PointCloud2, PointField
import sensor_msgs_py.point_cloud2 as pc2
from std_msgs.msg import Header


class FlsMbes3DSensorNode(Node):
    def __init__(self):
        super().__init__('fls_mbes_3d_sensor')

        # Parameters
        self.declare_parameter('seabed_nominal_depth', 8.0)
        self.declare_parameter('fls_range_max', 16.0)
        self.declare_parameter('fls_fov_horiz_deg', 90.0)
        self.declare_parameter('fls_fov_vert_deg', 40.0)
        self.declare_parameter('publish_rate_hz', 10.0)

        self.seabed_nominal = float(self.get_parameter('seabed_nominal_depth').value)
        self.fls_range_max = float(self.get_parameter('fls_range_max').value)
        self.fov_h = math.radians(float(self.get_parameter('fls_fov_horiz_deg').value))
        self.fov_v = math.radians(float(self.get_parameter('fls_fov_vert_deg').value))
        rate_hz = float(self.get_parameter('publish_rate_hz').value)

        # Vehicle state
        self.cur_x = 0.0
        self.cur_y = 0.0
        self.cur_depth = 2.0  # depth > 0 is underwater
        self.cur_heading = 90.0  # degrees, 0 = North (+Y), 90 = East (+X)
        self.cur_yaw = 0.0
        self.dive_under_enabled = False

        # Known simulated underwater obstacles in Sadeng Harbor arena
        # 1. Kapal Selam (Submarine Hull): Suspended on Leg 3 (y=-8.0, x=6.8 to 9.2)
        #    Depth span: 1.5m to 3.5m (clearance to 8.0m seabed is 4.5m)
        self.obstacles = [
            {
                'name': 'Kapal_Selam',
                'type': 'submarine_hull',
                'x_min': 6.8, 'x_max': 9.2,
                'y_min': -8.6, 'y_max': -7.4,
                'z_top': 1.5,
                'z_bottom': 3.5,  # keel bottom depth in meters
                'safety_margin': 1.8
            },
            {
                'name': 'Paus_Biru',
                'type': 'cetacean',
                'x_min': 13.5, 'x_max': 18.5,
                'y_min': 0.45, 'y_max': 2.1,
                'z_top': 1.5,
                'z_bottom': 3.7,
                'safety_margin': 1.8
            }
        ]

        # QoS profile for high-rate telemetry
        qos_sensor = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=5
        )

        # Publishers
        self.pub_fls_obs = self.create_publisher(String, '/mantra/fls_3d/obstacle', 10)
        self.pub_fls_points = self.create_publisher(PointCloud2, '/mantra/fls_3d/points', qos_sensor)
        self.pub_mbes_depth = self.create_publisher(Float64, '/mantra/mbes/seabed_depth', 10)
        self.pub_mbes_altitude = self.create_publisher(Float64, '/mantra/mbes/altitude', 10)
        self.pub_mbes_points = self.create_publisher(PointCloud2, '/mantra/mbes/points', qos_sensor)

        # Subscribers
        self.create_subscription(PoseStamped, '/mavros/local_position/pose', self.pose_cb, qos_sensor)
        self.create_subscription(Bool, '/control/enable_dive_under', self.toggle_cb, 10)
        self.create_subscription(PoseStamped, '/whale/pose', self.whale_pose_cb, qos_sensor)

        # Main sensor publishing loop
        self.timer = self.create_timer(1.0 / rate_hz, self.sensor_cycle)
        self.get_logger().info('✅ [3D SENSOR] FLS & MBES Acoustic Perception Node Initialized (Ready for 3D Dive-Under).')

    def toggle_cb(self, msg: Bool):
        self.dive_under_enabled = msg.data

    def whale_pose_cb(self, msg: PoseStamped):
        # Dynamically track whale bounding box if active
        wx = msg.pose.position.x
        wy = msg.pose.position.y
        wz = abs(msg.pose.position.z)
        for obs in self.obstacles:
            if obs['name'] == 'Paus_Biru':
                obs['x_min'] = wx - 1.8
                obs['x_max'] = wx + 1.8
                obs['y_min'] = wy - 0.7
                obs['y_max'] = wy + 0.7
                obs['z_top'] = max(0.5, wz - 1.0)
                obs['z_bottom'] = wz + 1.0
                break

    def pose_cb(self, msg: PoseStamped):
        self.cur_x = msg.pose.position.x
        self.cur_y = msg.pose.position.y
        self.cur_depth = abs(msg.pose.position.z)

        # Extract yaw from quaternion
        q = msg.pose.orientation
        siny_cosp = 2.0 * (q.w * q.z + q.x * q.y)
        cosy_cosp = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
        yaw_rad = math.atan2(siny_cosp, cosy_cosp)
        self.cur_yaw = yaw_rad
        # Heading: 0 = North (+Y), 90 = East (+X)
        self.cur_heading = (90.0 - math.degrees(yaw_rad)) % 360.0

    def sensor_cycle(self):
        t_now = self.get_clock().now()

        # -------------------------------------------------------------
        # 1. MBES Bathymetry Simulation
        # -------------------------------------------------------------
        # Seabed profile: nominal 8.0m with natural bathymetric variance
        seabed_depth = self.seabed_nominal + 0.08 * math.sin(self.cur_x * 0.25) * math.cos(self.cur_y * 0.25)
        altitude = max(0.0, seabed_depth - self.cur_depth)

        msg_depth = Float64()
        msg_depth.data = round(seabed_depth, 3)
        self.pub_mbes_depth.publish(msg_depth)

        msg_alt = Float64()
        msg_alt.data = round(altitude, 3)
        self.pub_mbes_altitude.publish(msg_alt)

        # Generate MBES swath pointcloud (transverse acoustic fan below ROV)
        mbes_pts = []
        fan_angles = np.linspace(-math.radians(60), math.radians(60), 25)
        for ang in fan_angles:
            dist_down = altitude / max(0.05, math.cos(ang))
            swath_y = dist_down * math.sin(ang)
            # Local body frame: x forward, y starboard, z down
            mbes_pts.append([0.0, swath_y, altitude])

        header_mbes = Header()
        header_mbes.stamp = t_now.to_msg()
        header_mbes.frame_id = 'mbes_link'
        pc_mbes = pc2.create_cloud_xyz32(header_mbes, mbes_pts)
        self.pub_mbes_points.publish(pc_mbes)

        # -------------------------------------------------------------
        # 2. 3D Forward-Looking Sonar (FLS) Obstacle Detection
        # -------------------------------------------------------------
        closest_obs = None
        min_dist = float('inf')

        # Check each obstacle in environment
        for obs in self.obstacles:
            cx = (obs['x_min'] + obs['x_max']) * 0.5
            cy = (obs['y_min'] + obs['y_max']) * 0.5

            # Vector from ROV to obstacle center in world frame
            dx = cx - self.cur_x
            dy = cy - self.cur_y
            dist_horiz = math.hypot(dx, dy)

            # Check if within max range
            if dist_horiz > self.fls_range_max:
                continue

            # Angle to obstacle in world frame
            bearing_world = math.atan2(dy, dx)
            # Relative bearing in ROV body frame
            rel_bearing = (bearing_world - self.cur_yaw + math.pi) % (2.0 * math.pi) - math.pi

            # Check if within horizontal FOV
            if abs(rel_bearing) <= (self.fov_h * 0.5 + 0.15):  # with margin
                if dist_horiz < min_dist:
                    min_dist = dist_horiz
                    closest_obs = obs
                    closest_obs_bearing = rel_bearing
                    closest_obs_dist = dist_horiz

        # Synthesize FLS Detection Message
        obs_report = {
            'timestamp': time.time(),
            'detected': False,
            'name': '',
            'distance': 0.0,
            'bearing_deg': 0.0,
            'z_top': 0.0,
            'z_bottom': 0.0,
            'seabed_depth': round(seabed_depth, 2),
            'clearance': 0.0,
            'target_dive_depth': 2.0,
            'feasible': False
        }

        fls_pts = []

        if closest_obs is not None:
            z_bottom = closest_obs['z_bottom']
            z_top = closest_obs['z_top']
            clearance = max(0.0, seabed_depth - z_bottom)
            margin = closest_obs.get('safety_margin', 1.2)
            target_dive = z_bottom + margin

            # Feasible if clearance gap >= 1.8m and target depth leaves at least 1.0m to seabed
            feasible = (clearance >= 1.8) and (seabed_depth - target_dive >= 1.0)

            obs_report['detected'] = True
            obs_report['name'] = closest_obs['name']
            obs_report['distance'] = round(closest_obs_dist, 2)
            obs_report['bearing_deg'] = round(math.degrees(closest_obs_bearing), 1)
            obs_report['z_top'] = round(z_top, 2)
            obs_report['z_bottom'] = round(z_bottom, 2)
            obs_report['clearance'] = round(clearance, 2)
            obs_report['target_dive_depth'] = round(target_dive, 2)
            obs_report['feasible'] = feasible

            # Generate simulated 3D acoustic pointcloud returns on obstacle surface
            num_pts_x = 8
            num_pts_z = 8
            for ix in range(num_pts_x):
                for iz in range(num_pts_z):
                    px = closest_obs_dist + (ix - num_pts_x / 2.0) * 0.25
                    py = (ix - num_pts_x / 2.0) * 0.18
                    pz = (z_top + (iz / float(num_pts_z)) * (z_bottom - z_top)) - self.cur_depth
                    fls_pts.append([px, py, pz])

        # Publish FLS Detection Status JSON
        msg_obs = String()
        msg_obs.data = json.dumps(obs_report)
        self.pub_fls_obs.publish(msg_obs)

        # Publish FLS PointCloud2
        header_fls = Header()
        header_fls.stamp = t_now.to_msg()
        header_fls.frame_id = 'fls_3d_link'
        if not fls_pts:
            # Ambient water column returns
            fls_pts = [[closest_obs_dist if closest_obs else 6.0, 0.0, 0.0]]
        pc_fls = pc2.create_cloud_xyz32(header_fls, fls_pts)
        self.pub_fls_points.publish(pc_fls)


def main(args=None):
    rclpy.init(args=args)
    node = FlsMbes3DSensorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()

