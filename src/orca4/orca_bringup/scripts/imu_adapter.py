#!/usr/bin/env python3

from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
import rclpy
from sensor_msgs.msg import Imu


class ImuAdapter(Node):
    def __init__(self):
        super().__init__('imu_adapter')
        self.declare_parameter('input_topic', '/mavros/imu/data')
        self.declare_parameter('output_topic', '/imu/data')
        self.declare_parameter('frame_id', 'base_link')

        input_topic = self.get_parameter('input_topic').value
        output_topic = self.get_parameter('output_topic').value
        self.frame_id = self.get_parameter('frame_id').value

        self.publisher = self.create_publisher(Imu, output_topic, 10)
        self.subscription = self.create_subscription(
            Imu, input_topic, self._publish_imu, qos_profile_sensor_data)
        self.get_logger().info(
            f'Forwarding {input_topic} to {output_topic} '
            f'with frame_id={self.frame_id}')

    def _publish_imu(self, message: Imu) -> None:
        output = Imu()
        output.header = message.header
        output.header.frame_id = self.frame_id
        output.orientation = message.orientation
        output.orientation_covariance = message.orientation_covariance
        output.angular_velocity = message.angular_velocity
        output.angular_velocity_covariance = message.angular_velocity_covariance
        output.linear_acceleration = message.linear_acceleration
        output.linear_acceleration_covariance = message.linear_acceleration_covariance
        self.publisher.publish(output)


def main(args=None):
    rclpy.init(args=args)
    node = ImuAdapter()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
