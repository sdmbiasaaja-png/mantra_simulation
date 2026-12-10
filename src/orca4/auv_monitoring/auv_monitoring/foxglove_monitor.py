#!/usr/bin/env python3

import math

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy

from geometry_msgs.msg import PoseStamped, Quaternion, Point, Vector3
from nav_msgs.msg import Path
from std_msgs.msg import Header
from visualization_msgs.msg import Marker
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue


class FoxgloveMonitor(Node):
    def __init__(self):
        super().__init__('foxglove_monitor')

        self.declare_parameter('pose_topic', '/mavros/local_position/pose')
        self.declare_parameter('path_topic', '/path/actual')
        self.declare_parameter('waypoint_topic', '/path/waypoints')
        self.declare_parameter('diag_topic', '/diagnostics/auv')
        self.declare_parameter('frame_id', 'map')
        self.declare_parameter('max_path_points', 500)
        self.declare_parameter('max_waypoint_points', 100)

        pose_topic = self.get_parameter('pose_topic').value
        path_topic = self.get_parameter('path_topic').value
        waypoint_topic = self.get_parameter('waypoint_topic').value
        diag_topic = self.get_parameter('diag_topic').value
        self.frame_id = self.get_parameter('frame_id').value
        self.max_path_points = int(self.get_parameter('max_path_points').value)
        self.max_waypoint_points = int(self.get_parameter('max_waypoint_points').value)

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.BEST_EFFORT,
        )

        self.path_publisher = self.create_publisher(Path, path_topic, 10)
        self.waypoint_publisher = self.create_publisher(Path, waypoint_topic, 10)
        self.diag_publisher = self.create_publisher(DiagnosticArray, diag_topic, 10)
        self.pose_marker_pub = self.create_publisher(Marker, '/visualization/auv_pose', 10)
        self.track_marker_pub = self.create_publisher(Marker, '/visualization/auv_track', 10)

        self.pose_sub = self.create_subscription(PoseStamped, pose_topic, self.pose_callback, qos)

        self.current_path = Path()
        self.current_path.header.frame_id = self.frame_id
        self.current_path.poses = []

        self.waypoints = Path()
        self.waypoints.header.frame_id = self.frame_id
        self.waypoints.poses = []

        # A simple waypoint pattern for a default route when no mission exists.
        # This is only a visualization fallback and does not invent sensor data.
        self.default_waypoints = [
            (0.0, 0.0, 0.0),
            (4.0, 0.0, 0.0),
            (8.0, 2.0, 0.0),
            (12.0, -2.0, 0.0),
            (16.0, 0.0, 0.0),
        ]
        self._populate_default_waypoints()

        self.timer = self.create_timer(0.2, self.publish_monitoring)

        self.get_logger().info('Foxglove monitoring node ready.')
        self.get_logger().info(f'Pose source: {pose_topic}')
        self.get_logger().info(f'Path topic: {path_topic}')
        self.get_logger().info(f'Waypoint topic: {waypoint_topic}')

    def _populate_default_waypoints(self):
        self.waypoints.poses = []
        for x, y, z in self.default_waypoints:
            p = PoseStamped()
            p.header.frame_id = self.frame_id
            p.pose.position.x = x
            p.pose.position.y = y
            p.pose.position.z = z
            p.pose.orientation.w = 1.0
            self.waypoints.poses.append(p)

        if len(self.waypoints.poses) > self.max_waypoint_points:
            self.waypoints.poses = self.waypoints.poses[-self.max_waypoint_points:]
        self.waypoints.header.stamp = self.get_clock().now().to_msg()
        self.waypoint_publisher.publish(self.waypoints)

    def pose_callback(self, msg: PoseStamped):
        pose = PoseStamped()
        pose.header = msg.header
        pose.header.frame_id = self.frame_id
        pose.pose = msg.pose

        self.current_path.poses.append(pose)
        if len(self.current_path.poses) > self.max_path_points:
            self.current_path.poses = self.current_path.poses[-self.max_path_points:]

        self.current_path.header.stamp = self.get_clock().now().to_msg()

        self.publish_pose_marker(pose)
        self.publish_track_marker()

    def publish_path(self):
        self.current_path.header.stamp = self.get_clock().now().to_msg()
        self.path_publisher.publish(self.current_path)

    def publish_monitoring(self):
        self.publish_path()
        self.waypoint_publisher.publish(self.waypoints)
        self.publish_diagnostics()

    def publish_pose_marker(self, pose: PoseStamped):
        marker = Marker()
        marker.header.frame_id = self.frame_id
        marker.header.stamp = self.get_clock().now().to_msg()
        marker.ns = 'auv_pose'
        marker.id = 0
        marker.type = Marker.SPHERE
        marker.action = Marker.ADD
        marker.pose = pose.pose
        marker.scale.x = 0.8
        marker.scale.y = 0.8
        marker.scale.z = 0.8
        marker.color.r = 0.0
        marker.color.g = 1.0
        marker.color.b = 0.0
        marker.color.a = 1.0
        self.pose_marker_pub.publish(marker)

    def publish_track_marker(self):
        if len(self.current_path.poses) < 2:
            return

        marker = Marker()
        marker.header.frame_id = self.frame_id
        marker.header.stamp = self.get_clock().now().to_msg()
        marker.ns = 'auv_track'
        marker.id = 1
        marker.type = Marker.LINE_STRIP
        marker.action = Marker.ADD
        marker.scale.x = 0.15
        marker.color.r = 1.0
        marker.color.g = 0.0
        marker.color.b = 0.0
        marker.color.a = 1.0

        points = []
        for p in self.current_path.poses:
            pt = Point()
            pt.x = p.pose.position.x
            pt.y = p.pose.position.y
            pt.z = p.pose.position.z
            points.append(pt)
        marker.points = points
        self.track_marker_pub.publish(marker)

    def publish_diagnostics(self):
        last_pose = None
        if self.current_path.poses:
            last_pose = self.current_path.poses[-1]

        diag = DiagnosticArray()
        status = DiagnosticStatus()
        status.name = 'auv_monitoring'
        status.level = DiagnosticStatus.OK
        status.message = 'Foxglove monitoring active'

        values = [
            KeyValue(key='frame_id', value=self.frame_id),
            KeyValue(key='path_points', value=str(len(self.current_path.poses))),
            KeyValue(key='waypoints', value=str(len(self.waypoints.poses))),
        ]

        if last_pose is not None:
            values.extend([
                KeyValue(key='x', value=f'{last_pose.pose.position.x:.3f}'),
                KeyValue(key='y', value=f'{last_pose.pose.position.y:.3f}'),
                KeyValue(key='z', value=f'{last_pose.pose.position.z:.3f}'),
            ])

            q = last_pose.pose.orientation
            yaw = self._yaw_from_quaternion(q.w, q.x, q.y, q.z)
            values.append(KeyValue(key='yaw_deg', value=f'{math.degrees(yaw):.2f}'))

        status.values = values
        diag.status = [status]
        self.diag_publisher.publish(diag)

    @staticmethod
    def _yaw_from_quaternion(w, x, y, z):
        siny_cosp = 2.0 * (w * z + x * y)
        cosy_cosp = 1.0 - 2.0 * (y * y + z * z)
        return math.atan2(siny_cosp, cosy_cosp)


def main(args=None):
    rclpy.init(args=args)
    node = FoxgloveMonitor()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
