import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from std_srvs.srv import SetBool
import json
import time
import threading
import subprocess
import os

class AutoTuner(Node):
    def __init__(self):
        super().__init__('auto_tuner')
        self.sub = self.create_subscription(String, '/rov_control/telemetry', self.telemetry_cb, 10)
        self.cli = self.create_client(SetBool, '/control/set_autonomous')
        self.param_cmd = "ros2 param set /ros2_moos_bridge"
        
        self.state = 'INIT'
        self.current_kp = 0.5
        self.current_kd = 0.5
        
        self.y_history = []
        self.x = 0.0
        self.y = 0.0
        
        self.best_kp = 0.0
        self.best_kd = 0.0
        self.min_std_dev = 999.0
        
        self.grid = [(kp, kd) for kp in [0.4, 0.6, 0.8, 1.0, 1.2, 1.5] for kd in [0.2, 0.5, 0.8, 1.2, 1.5, 2.0]]
        self.grid_idx = 0
        
        self.create_timer(1.0, self.loop)
        self.sim_proc = None

    def start_sim(self):
        if self.sim_proc:
            subprocess.run("killall -9 MOOSDB pNodeReporter pHelmIvP ros2_moos_bridge pAntler ardusub; pkill -9 -f gz; pkill -9 -f sim_launch", shell=True)
            time.sleep(2)
        env = os.environ.copy()
        env['HEADLESS'] = '1'
        self.sim_proc = subprocess.Popen(["./scripts/run_sim.sh"], env=env, preexec_fn=os.setsid)
        self.get_logger().info("Started simulation")
        self.state = 'WAIT_SIM'
        self.wait_start = time.time()

    def telemetry_cb(self, msg):
        try:
            data = json.loads(msg.data)
            self.x = data['x']
            self.y = data['y']
            if self.state == 'MEASURING' and 10.0 < self.x < 22.0:
                self.y_history.append(self.y)
            elif self.state == 'MEASURING' and self.x >= 22.0:
                self.evaluate()
        except: pass

    def loop(self):
        if self.state == 'INIT':
            self.start_sim()
            
        elif self.state == 'WAIT_SIM':
            if time.time() - self.wait_start > 25.0:
                self.get_logger().info("Arming and switching to autonomous")
                req = SetBool.Request()
                req.data = True
                self.cli.call_async(req)
                self.state = 'WAIT_ROV'
                
        elif self.state == 'WAIT_ROV':
            if self.x > 2.0:
                self.state = 'APPLY_PARAMS'
                
        elif self.state == 'APPLY_PARAMS':
            if self.grid_idx >= len(self.grid):
                self.get_logger().info(f"DONE! Best Kp={self.best_kp}, Kd={self.best_kd}, StdDev={self.min_std_dev}")
                subprocess.run("killall -9 MOOSDB pNodeReporter pHelmIvP ros2_moos_bridge pAntler ardusub; pkill -9 -f gz; pkill -9 -f sim_launch", shell=True)
                raise SystemExit
                
            self.current_kp, self.current_kd = self.grid[self.grid_idx]
            os.system(f"ros2 param set /ros2_moos_bridge kp_yaw {self.current_kp}")
            os.system(f"ros2 param set /ros2_moos_bridge kd_yaw {self.current_kd}")
            self.get_logger().info(f"Testing Kp={self.current_kp}, Kd={self.current_kd}")
            
            self.y_history = []
            self.state = 'WAIT_MEASURE'
            
        elif self.state == 'WAIT_MEASURE':
            if self.x < 8.0:
                # Wait until it enters the horizontal segment
                pass
            elif self.x >= 8.0:
                self.state = 'MEASURING'
                
        elif self.state == 'MEASURING':
            # Evaluated in cb
            # Failsafe if it gets stuck or goes wrong way
            if self.y < -10.0 or self.y > 0.0:
                self.get_logger().info("Went out of bounds, penalizing.")
                self.y_history = [99.0]
                self.evaluate()

    def evaluate(self):
        if not self.y_history:
            std_dev = 99.0
        else:
            mean_y = sum(self.y_history) / len(self.y_history)
            variance = sum((y - mean_y) ** 2 for y in self.y_history) / len(self.y_history)
            std_dev = variance ** 0.5
            
        self.get_logger().info(f"Result: Kp={self.current_kp}, Kd={self.current_kd} -> StdDev={std_dev:.4f}")
        
        if std_dev < self.min_std_dev:
            self.min_std_dev = std_dev
            self.best_kp = self.current_kp
            self.best_kd = self.current_kd
            
        self.grid_idx += 1
        self.start_sim() # Restart for next params to ensure clean state

def main():
    rclpy.init()
    node = AutoTuner()
    try:
        rclpy.spin(node)
    except SystemExit:
        pass

if __name__ == '__main__':
    main()
