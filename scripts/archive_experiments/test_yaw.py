import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from geometry_msgs.msg import PoseStamped
from mavros_msgs.srv import CommandBool
import time
import math
import subprocess

def euler_from_quaternion(x, y, z, w):
    t3 = +2.0 * (w * z + x * y)
    t4 = +1.0 - 2.0 * (y * y + z * z)
    return math.degrees(math.atan2(t3, t4))

class Tester(Node):
    def __init__(self):
        super().__init__('tester')
        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.sub = self.create_subscription(PoseStamped, '/mavros/local_position/pose', self.cb, 10)
        self.cli_arm = self.create_client(CommandBool, '/mavros/cmd/arming')
        self.start_t = time.time()
        self.armed = False
        self.initial_yaw = None

    def cb(self, msg):
        try:
            if not self.armed and time.time() - self.start_t > 5.0:
                req = CommandBool.Request()
                req.value = True
                self.cli_arm.call_async(req)
                self.armed = True
                print("ARMED")
                # Need to also call set_autonomous so base_controller accepts cmd_vel!
                subprocess.run("ros2 service call /control/set_autonomous std_srvs/srv/SetBool '{data: True}'", shell=True)
                
            q = msg.pose.orientation
            yaw = euler_from_quaternion(q.x, q.y, q.z, q.w)
            
            if self.armed and time.time() - self.start_t > 8.0:
                if self.initial_yaw is None:
                    self.initial_yaw = yaw
                    print(f"Initial yaw: {yaw:.2f}")
                
                t = Twist()
                t.angular.z = 1.0 # Request CCW
                self.pub.publish(t)
                
                print(f"Yaw: {yaw:.2f}, Diff: {yaw - self.initial_yaw:.2f}")
                
                if time.time() - self.start_t > 12.0:
                    raise SystemExit
        except SystemExit:
            raise
        except: pass

def main():
    rclpy.init()
    node = Tester()
    try:
        rclpy.spin(node)
    except SystemExit:
        pass

if __name__ == '__main__':
    main()
