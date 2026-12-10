import rclpy
from rclpy.node import Node
from mavros_msgs.msg import OverrideRCIn

if __name__ == '__main__':
    rclpy.init()
    node = Node('override_tester')
    pub = node.create_publisher(OverrideRCIn, '/mavros/rc/override', 10)

    msg = OverrideRCIn()
    msg.channels = [OverrideRCIn.CHAN_NOCHANGE] * 18
    msg.channels[2] = 1500 # Throttle
    msg.channels[3] = 1500 # Yaw
    msg.channels[4] = 1750 # Forward
    msg.channels[5] = 1500 # Lateral

    for _ in range(40): # 2 seconds at 20Hz
        pub.publish(msg)
        rclpy.spin_once(node, timeout_sec=0.05)

    node.destroy_node()
    rclpy.shutdown()
