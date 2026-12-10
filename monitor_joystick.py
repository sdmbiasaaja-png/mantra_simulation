#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Joy
from mavros_msgs.msg import State, RCOut, OverrideRCIn
from rcl_interfaces.msg import ParameterEvent
from std_msgs.msg import String, Bool
import sys
import argparse
import subprocess
import threading

class JoyMonitor(Node):
    def __init__(self, mode_type):
        super().__init__('joy_monitor')
        self.mode_type = mode_type
        self.subscription_joy = self.create_subscription(Joy, '/joy', self.joy_callback, 10)
        self.subscription_state = self.create_subscription(State, '/mavros/state', self.state_callback, 10)
        self.subscription_rcout = self.create_subscription(RCOut, '/mavros/rc/out', self.rcout_callback, 10)
        self.subscription_override = self.create_subscription(OverrideRCIn, '/control/manual/rc_override', self.override_callback, 10)
        self.subscription_params = self.create_subscription(ParameterEvent, '/parameter_events', self.param_callback, 10)
        self.subscription_control_mode = self.create_subscription(String, '/control/mode', self.control_mode_callback, 10)
        self.avoidance_enabled = True
        self.subscription_avoidance = self.create_subscription(Bool, '/control/avoidance_enabled', self.avoidance_cb, 10)
        
        self.axes = [0.0] * 8
        self.control_mode_str = "MANUAL"
        self.fast_auto_mode = False
        self.buttons = [0] * 15
        self.mode = "UNKNOWN"
        self.armed = False
        self.thrusters_pwms = [1500] * 8
        self.override_pwms = [65535] * 18
        
        self.pid_kp = 0.70
        self.pid_kd = 0.40
        self.pid_ki = 0.00
        self.pid_kp_depth = 0.70
        self.pid_kd_depth = 0.25
        
        # Ambil parameter aktual di background thread agar tidak nge-hang
        threading.Thread(target=self.fetch_initial_params).start()
        
        self.last_axes = []
        self.last_buttons = []
        
        if self.mode_type == 1:
            self.create_timer(0.1, self.render_dashboard)

    def fetch_initial_params(self):
        try:
            kp_str = subprocess.getoutput("ros2 param get /ros2_moos_bridge kp_yaw")
            kd_str = subprocess.getoutput("ros2 param get /ros2_moos_bridge kd_yaw")
            ki_str = subprocess.getoutput("ros2 param get /ros2_moos_bridge ki_yaw")
            kp_depth_str = subprocess.getoutput("ros2 param get /ros2_moos_bridge kp_depth")
            kd_depth_str = subprocess.getoutput("ros2 param get /ros2_moos_bridge kd_depth")
            
            if "Double value is:" in kp_str:
                self.pid_kp = float(kp_str.split(":")[-1].strip())
            if "Double value is:" in kd_str:
                self.pid_kd = float(kd_str.split(":")[-1].strip())
            if "Double value is:" in ki_str:
                self.pid_ki = float(ki_str.split(":")[-1].strip())
            if "Double value is:" in kp_depth_str:
                self.pid_kp_depth = float(kp_depth_str.split(":")[-1].strip())
            if "Double value is:" in kd_depth_str:
                self.pid_kd_depth = float(kd_depth_str.split(":")[-1].strip())
            
            fast_auto_str = subprocess.getoutput("ros2 param get /ros2_moos_bridge fast_auto_mode")
            if "Boolean value is: True" in fast_auto_str:
                self.fast_auto_mode = True
            elif "Boolean value is: False" in fast_auto_str:
                self.fast_auto_mode = False
        except:
            pass

    def param_callback(self, msg):
        if msg.node == '/ros2_moos_bridge':
            for p in msg.new_parameters + msg.changed_parameters:
                if p.name == 'kp_yaw':
                    self.pid_kp = p.value.double_value
                elif p.name == 'kd_yaw':
                    self.pid_kd = p.value.double_value
                elif p.name == 'ki_yaw':
                    self.pid_ki = p.value.double_value
                elif p.name == 'kp_depth':
                    self.pid_kp_depth = p.value.double_value
                elif p.name == 'kd_depth':
                    self.pid_kd_depth = p.value.double_value
                elif p.name == 'fast_auto_mode':
                    self.fast_auto_mode = p.value.bool_value

    def avoidance_cb(self, msg):
        self.avoidance_enabled = msg.data

    def control_mode_callback(self, msg):
        self.control_mode_str = msg.data

    def state_callback(self, msg):
        self.mode = msg.mode
        self.armed = msg.armed

    def rcout_callback(self, msg):
        if len(msg.channels) >= 8:
            self.thrusters_pwms = msg.channels[:8]
        else:
            self.thrusters_pwms = [1500] * 8

    def override_callback(self, msg):
        self.override_pwms = msg.channels

    def joy_callback(self, msg):
        self.axes = [round(a, 6) for a in msg.axes]
        self.buttons = msg.buttons
        
        if self.mode_type == 2:
            changed = False
            if not self.last_axes or not self.last_buttons:
                changed = True
            elif self.axes != self.last_axes or self.buttons != self.last_buttons:
                changed = True
                
            if changed:
                self.print_raw()
                self.last_axes = list(self.axes)
                self.last_buttons = list(self.buttons)

    def print_raw(self):
        output = "---\naxes:\n"
        for ax in self.axes:
            output += f"- {ax}\n"
        output += "buttons:\n"
        for btn in self.buttons:
            output += f"- {btn}\n"
        print(output, end="")
        sys.stdout.flush()

    def get_thruster_info(self, idx):
        try:
            pwm = self.thrusters_pwms[idx]
        except AttributeError:
            pwm = 1500
            
        thrust = (pwm - 1500) / 400.0
        thrust = max(-1.0, min(1.0, thrust))
        
        if thrust > 0.02:
            direction = "CW "
        elif thrust < -0.02:
            direction = "CCW"
        else:
            direction = "STP"
            thrust = 0.0
            
        return f"{thrust: 5.2f} | {direction}"

    def get_override_val(self, idx):
        try:
            pwm = self.override_pwms[idx]
            if pwm == 65535 or pwm == 0:
                return 0.0
            return (pwm - 1500) / 400.0
        except:
            return 0.0

    def render_dashboard(self):
        sys.stdout.write("\033[2J\033[H")
        
        arm_state = "ARMED" if self.armed else "DISARMED"
        
        display_mode = self.mode
        m = getattr(self, 'control_mode_str', '').upper()
        if 'HOLD' in m:
            display_mode = "3D POSITION HOLD"
        elif 'FAST' in m:
            display_mode = "AUTONOMOUS (FAST)"
        elif 'AUTO' in m or 'PRECIS' in m:
            display_mode = "AUTONOMOUS (PRECISION)"
        elif 'AVOID' in m:
            display_mode = "OBSTACLE AVOIDANCE"
        elif m == 'MANUAL':
            display_mode = "MANUAL"
        elif m == 'AUTONOMOUS':
            if getattr(self, 'fast_auto_mode', False):
                display_mode = "AUTONOMOUS (FAST)"
            else:
                display_mode = "AUTONOMOUS (PRECISION)" 
        
        avoid_str = "[ACTIVE]" if getattr(self, 'avoidance_enabled', True) else "[STANDBY]"

        dashboard = f"""==================================================================
                   ARDUSUB JOYSTICK MONITOR
==================================================================

[ SYSTEM STATUS ]
• Motor Status       : {arm_state}
• Current Mode       : {display_mode}
• Obstacle Avoidance : {avoid_str} (D-Pad Left/Right to Toggle)

[ AUTONOMOUS PID SETTINGS ]
• Yaw Kp (Proportional)   : {self.pid_kp: 5.2f} (Line tracking strength)
• Yaw Kd (Derivative)     : {self.pid_kd: 5.2f} (Turn oscillation dampening)
• Yaw Ki (Integral)       : {self.pid_ki: 5.2f} (Constant current correction)
• Depth Kp (Proportional) : {self.pid_kp_depth: 5.2f} (Depth holding strength)
• Depth Kd (Derivative)   : {self.pid_kd_depth: 5.2f} (Vertical oscillation dampening)

[ FLIGHT CONTROLLER COMMANDS (PROCESSED) ]
• Pitch    : {self.get_override_val(0): 5.2f}
• Roll     : {self.get_override_val(1): 5.2f}
• Throttle : {self.get_override_val(2): 5.2f}
• Yaw      : {self.get_override_val(3): 5.2f}
• Forward  : {self.get_override_val(4): 5.2f}
• Lateral  : {self.get_override_val(5): 5.2f}

[ THRUSTER PWM OUTPUT ]
• T1 (Front Right Horz) : {self.get_thruster_info(0)}
• T2 (Front Left Horz)  : {self.get_thruster_info(1)}
• T3 (Rear Right Horz)  : {self.get_thruster_info(2)}
• T4 (Rear Left Horz)   : {self.get_thruster_info(3)}
• T5 (Front Right Vert) : {self.get_thruster_info(4)}
• T6 (Front Left Vert)  : {self.get_thruster_info(5)}
• T7 (Rear Right Vert)  : {self.get_thruster_info(6)}
• T8 (Rear Left Vert)   : {self.get_thruster_info(7)}

[ RAW HARDWARE INPUT ]
• L1 / R1 Buttons : {self.get_btn(4)} / {self.get_btn(5)}
• Options Button  : {self.get_btn(9)} (ARM)
• Share Button    : {self.get_btn(8)} (DISARM)
• D-Pad Left/Right: Axis 6 (Toggle Obstacle Avoidance)

Press Ctrl+C to exit.
"""
        sys.stdout.write(dashboard)
        sys.stdout.flush()
        
    def get_btn(self, idx):
        if idx < len(self.buttons):
            return "[ON] " if self.buttons[idx] == 1 else "[OFF]"
        return "[OFF]"

def main(args=None):
    parser = argparse.ArgumentParser(description="Joystick Monitor")
    parser.add_argument('--raw', action='store_true', help="Show raw output like ros2 topic echo")
    parsed_args, ros_args = parser.parse_known_args()
    
    mode_type = 2 if parsed_args.raw else 1
    
    rclpy.init(args=ros_args)
    node = JoyMonitor(mode_type)
    
    if mode_type == 2:
        print("Starting RAW Mode (Like ros2 topic echo /joy)... Press Ctrl+C to exit.")
        
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        if mode_type == 1:
            sys.stdout.write("\033[2J\033[H\nMonitor stopped.\n")
        else:
            print("\nMonitor stopped.")
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
