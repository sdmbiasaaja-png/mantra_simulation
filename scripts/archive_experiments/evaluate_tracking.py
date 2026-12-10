import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import Twist
import json
import time

class TrackingEvaluator(Node):
    def __init__(self):
        super().__init__('tracking_eval')
        self.sub = self.create_subscription(String, '/rov_control/telemetry', self.cb, 10)
        self.samples = 0
        self.total_err = 0
        self.start_time = time.time()
        
    def cb(self, msg):
        try:
            data = json.loads(msg.data)
            mode = data.get('mode', '')
            if mode != 'AUTONOMOUS': return
            err = abs(data['des_heading'] - data['heading'])
            if err > 180: err = 360 - err
            self.total_err += err
            self.samples += 1
            if time.time() - self.start_time > 15.0:
                print(f"Avg Error: {self.total_err/self.samples:.2f} degrees over {self.samples} samples.")
                raise SystemExit
        except SystemExit:
            raise
        except: pass

def main():
    rclpy.init()
    node = TrackingEvaluator()
    try:
        rclpy.spin(node)
    except SystemExit:
        pass

if __name__ == '__main__':
    main()
