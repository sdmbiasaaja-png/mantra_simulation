#!/usr/bin/env python3
"""
MANTRA ROV - Photorealistic Blue Whale Dynamic Animator & Physical Synchronizer
Node: whale_animator_node.py

Features:
- Continuously calculates high-definition biological cetacean swimming kinematics (roll, pitch, yaw, heave).
- Synchronizes physical solid collider model in Gazebo Sim ('giant_blue_whale_solid') via Gazebo Transport service.
- Publishes ROS 2 PoseStamped on '/whale/pose' and Odometry on '/whale/odom'.
- Enables obstacle avoidance nodes to track and avoid the moving whale dynamically.
"""

import math
import time
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped, Quaternion
from nav_msgs.msg import Odometry

# Gazebo Transport bindings
try:
    from gz.transport13 import Node as GzNode
    from gz.msgs10.pose_pb2 import Pose as GzPose
    from gz.msgs10.boolean_pb2 import Boolean as GzBoolean
    GZ_AVAILABLE = True
except ImportError:
    try:
        from gz.transport8 import Node as GzNode
        from gz.msgs8.pose_pb2 import Pose as GzPose
        from gz.msgs8.boolean_pb2 import Boolean as GzBoolean
        GZ_AVAILABLE = True
    except ImportError:
        GZ_AVAILABLE = False


def euler_to_quaternion(roll: float, pitch: float, yaw: float):
    cy = math.cos(yaw * 0.5)
    sy = math.sin(yaw * 0.5)
    cp = math.cos(pitch * 0.5)
    sp = math.sin(pitch * 0.5)
    cr = math.cos(roll * 0.5)
    sr = math.sin(roll * 0.5)

    qw = cr * cp * cy + sr * sp * sy
    qx = sr * cp * cy - cr * sp * sy
    qy = cr * sp * cy + sr * cp * sy
    qz = cr * cp * sy - sr * sp * cy
    return qx, qy, qz, qw


class WhaleAnimatorNode(Node):
    def __init__(self):
        super().__init__('whale_animator_node')

        self.declare_parameter('total_circuit_time', 80.0)
        self.declare_parameter('sync_rate_hz', 20.0)
        self.declare_parameter('model_name', '')
        self.declare_parameter('world_name', 'bluerov2_heavy_underwater')

        self.total_time = float(self.get_parameter('total_circuit_time').value)
        self.sync_rate = float(self.get_parameter('sync_rate_hz').value)
        self.model_name = self.get_parameter('model_name').value
        self.world_name = self.get_parameter('world_name').value

        self.pub_pose = self.create_publisher(PoseStamped, '/whale/pose', 10)
        self.pub_odom = self.create_publisher(Odometry, '/whale/odom', 10)

        # Initialize Gazebo transport node
        self.gz_node = None
        self.gz_service = f'/world/{self.world_name}/set_pose'
        if GZ_AVAILABLE:
            try:
                self.gz_node = GzNode()
                self.get_logger().info(f'Gazebo transport initialized for service: {self.gz_service}')
            except Exception as e:
                self.get_logger().warn(f'Failed to init GzNode: {e}')
        else:
            self.get_logger().warn('Gazebo python bindings not available; falling back to ROS 2 topic publishing only.')

        self.start_monotonic = time.monotonic()
        timer_period = 1.0 / max(1.0, self.sync_rate)
        self.timer = self.create_timer(timer_period, self.update_kinematics)

        self.get_logger().info(f'Whale Animator active at {self.sync_rate:.1f} Hz (Circuit: {self.total_time:.1f}s)')

    def compute_trajectory(self, t: float):
        duration = 80.0
        tau_drift = 2.0 * math.pi * (t / duration)
        
        # 1. Gentle station-keeping drift (centered at x=16.0, y=0.0, z=-3.0 directly on survey line at depth 3.0m)
        x = 16.0 + 0.15 * math.sin(tau_drift)
        y = 0.0 + 0.10 * math.cos(2.0 * tau_drift)
        z = -3.00
        
        # 2. Strictly 100% horizontal orientation: ZERO roll and ZERO pitch
        roll = 0.000
        pitch = 0.000

        # Gentle yaw heading facing West along corridor with subtle biological undulation (<= 3 deg)
        base_yaw = math.pi  # Facing West along corridor
        yaw = base_yaw + 0.052 * math.sin(tau_drift)
        
        dx = 0.15 * (2.0 * math.pi / duration) * math.cos(tau_drift)
        dy = -0.20 * (2.0 * math.pi / duration) * math.sin(2.0 * tau_drift)
        dz = 0.0
        speed_2d = math.hypot(dx, dy)

        return x, y, z, roll, pitch, yaw, dx, dy, dz, speed_2d

    def update_kinematics(self):
        sim_elapsed = (time.monotonic() - self.start_monotonic) % self.total_time
        x, y, z, roll, pitch, yaw, vx, vy, vz, speed = self.compute_trajectory(sim_elapsed)

        qx, qy, qz, qw = euler_to_quaternion(roll, pitch, yaw)
        now_msg = self.get_clock().now().to_msg()

        # 1. Publish ROS 2 PoseStamped
        ps = PoseStamped()
        ps.header.stamp = now_msg
        ps.header.frame_id = 'map'
        ps.pose.position.x = x
        ps.pose.position.y = y
        ps.pose.position.z = z
        ps.pose.orientation.x = qx
        ps.pose.orientation.y = qy
        ps.pose.orientation.z = qz
        ps.pose.orientation.w = qw
        self.pub_pose.publish(ps)

        # 2. Publish ROS 2 Odometry
        odom = Odometry()
        odom.header.stamp = now_msg
        odom.header.frame_id = 'map'
        odom.child_frame_id = 'whale_body'
        odom.pose.pose = ps.pose
        odom.twist.twist.linear.x = vx
        odom.twist.twist.linear.y = vy
        odom.twist.twist.linear.z = vz
        self.pub_odom.publish(odom)

        # 3. Synchronize Solid Model Pose in Gazebo Sim (if model_name is configured)
        if self.gz_node is not None and GZ_AVAILABLE and self.model_name:
            try:
                gz_p = GzPose()
                gz_p.name = self.model_name
                gz_p.position.x = x
                gz_p.position.y = y
                gz_p.position.z = z
                gz_p.orientation.x = qx
                gz_p.orientation.y = qy
                gz_p.orientation.z = qz
                gz_p.orientation.w = qw
                # Non-blocking async request with short 50ms timeout
                self.gz_node.request(self.gz_service, gz_p, GzPose, GzBoolean, 50)
            except Exception:
                pass


def main(args=None):
    rclpy.init(args=args)
    node = WhaleAnimatorNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
