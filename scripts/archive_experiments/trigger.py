import rclpy
from rclpy.node import Node
from std_msgs.msg import String

rclpy.init()
node = rclpy.create_node('trigger_node')
pub = node.create_publisher(String, '/control/mode', 10)

import time
time.sleep(1)

msg = String()
msg.data = 'MANUAL'
pub.publish(msg)
node.get_logger().info('Sent MANUAL')

time.sleep(2)

msg.data = 'AUTONOMOUS'
pub.publish(msg)
node.get_logger().info('Sent AUTONOMOUS')

time.sleep(1)
