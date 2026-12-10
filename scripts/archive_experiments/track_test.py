import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from std_srvs.srv import SetBool
from mavros_msgs.srv import CommandBool
import json
import time

class Tester(Node):
    def __init__(self):
        super().__init__('tester')
        self.sub = self.create_subscription(String, '/rov_control/telemetry', self.cb, 10)
        self.cli_auto = self.create_client(SetBool, '/control/set_autonomous')
        self.cli_arm = self.create_client(CommandBool, '/mavros/cmd/arming')
        self.armed = False
        self.auto = False
        self.start_t = time.time()
        self.y_hist = []

    def cb(self, msg):
        try:
            if not self.armed and time.time() - self.start_t > 2.0:
                req = CommandBool.Request()
                req.value = True
                self.cli_arm.call_async(req)
                self.armed = True
                print("ARMED COMMAND SENT", flush=True)

            if self.armed and not self.auto and time.time() - self.start_t > 15.0:
                req = SetBool.Request()
                req.data = True
                self.cli_auto.call_async(req)
                self.auto = True
                print("SET AUTONOMOUS", flush=True)
                
            data = json.loads(msg.data)
            x = data.get('x', 0)
            y = data.get('y', 0)
            hdg = data.get('heading', 0)
            if self.auto and x > 2.0:
                if 10.0 < x < 22.0:
                    self.y_hist.append(y)
                    print(f"Tracking X: {x:.2f}, Y: {y:.2f}, Hdg: {hdg:.1f}", flush=True)
                if x > 22.5:
                    mean = sum(self.y_hist)/len(self.y_hist)
                    var = sum((y - mean)**2 for y in self.y_hist) / len(self.y_hist)
                    print(f"DONE. Mean Y: {mean:.4f}, StdDev Y: {var**0.5:.4f}", flush=True)
                    raise SystemExit
        except SystemExit:
            raise
        except Exception as e: 
            pass

def main():
    rclpy.init()
    node = Tester()
    try:
        rclpy.spin(node)
    except SystemExit:
        pass

if __name__ == '__main__':
    main()
