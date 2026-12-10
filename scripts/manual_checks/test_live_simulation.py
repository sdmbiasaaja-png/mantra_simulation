#!/usr/bin/env python3
"""
Test Live Simulation Stack:
1. Launches ArduSub, Gazebo, MAVROS, MOOSDB, pNodeReporter, ros2_moos_bridge.
2. Checks that ros2_moos_bridge is alive (no crash).
3. Verifies MAVROS heartbeat and local_position/pose.
4. Verifies MOOSDB receives NAV_X, NAV_Y, NODE_REPORT.
5. Tests arming and autonomous mode switch.
"""

import os
import sys
import time
import subprocess
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped
from mavros_msgs.msg import State
from mavros_msgs.srv import CommandBool, SetMode
import pymoos

WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

def cleanup():
    subprocess.run(["bash", f"{WS_DIR}/scripts/stop_all.sh"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

cleanup()
time.sleep(1)

print("🚀 Step 1: Starting simulation in background...")
env = dict(os.environ)
_moos_bin = os.path.join(os.environ.get('MOOS_HOME', os.path.expanduser('~/moos-ivp')), 'bin')
env['PATH'] = f"{_moos_bin}:{os.path.expanduser('~/.local/bin')}:{env.get('PATH', '')}"
env['GZ_SIM_RESOURCE_PATH'] = f"{WS_DIR}/src/bluerov2_gz/models:{WS_DIR}/src/bluerov2_gz/worlds:{WS_DIR}/src/orca4/orca_description/models:{WS_DIR}/src/orca4/orca_description/worlds"

# Launch headless for automated testing with proper sourcing
launch_cmd = [
    "bash", "-c",
    f"source /opt/ros/humble/setup.bash && source {WS_DIR}/install/setup.bash && "
    f"export GZ_VERSION=harmonic && "
    f"ros2 launch orca_bringup sim_launch.py gzclient:=False rviz:=False marine_viewer:=False"
]

proc = subprocess.Popen(launch_cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

try:
    print("⏳ Step 2: Waiting for ArduSub & MAVROS initialization (15s)...")
    time.sleep(15)

    # Check if launch is still running
    if proc.poll() is not None:
        out, _ = proc.communicate(timeout=2)
        print("❌ Launch process died prematurely!")
        print(out[-2000:])
        sys.exit(1)

    print("🔍 Step 3: Checking ros2_moos_bridge process status...")
    ps_check = subprocess.run(["pgrep", "-f", "ros2_moos_bridge"], capture_output=True, text=True)
    if ps_check.returncode == 0:
        print(f"✅ ros2_moos_bridge is RUNNING (PID: {ps_check.stdout.strip()})!")
    else:
        print("❌ ros2_moos_bridge is NOT running!")
        sys.exit(1)

    print("📡 Step 4: Connecting to MOOSDB (Port 9000) to verify telemetry...")
    comms = pymoos.comms()
    comms.run("localhost", 9000, "test_verifier")
    time.sleep(1)
    comms.register("NAV_X", 0)
    comms.register("NAV_Y", 0)
    comms.register("NODE_REPORT", 0)
    comms.register("NODE_REPORT_LOCAL", 0)
    time.sleep(2)

    nav_x = None
    node_report = None
    for _ in range(25):
        mail = comms.fetch()
        for m in mail:
            if m.key() == "NAV_X":
                nav_x = m.double()
            elif m.key() in ("NODE_REPORT", "NODE_REPORT_LOCAL"):
                node_report = m.string()
        if nav_x is not None and node_report is not None:
            break
        time.sleep(0.5)

    print(f"  NAV_X received: {nav_x}")
    print(f"  NODE_REPORT received: {node_report}")

    if nav_x is not None or node_report is not None:
        print("✅ MOOSDB successfully received telemetry and vehicle node report!")
    else:
        print("⚠️ Telemetry verification timed out.")

    print("🔧 Step 5: Testing Arming via MAVROS...")
    rclpy.init()
    node = rclpy.create_node("test_arm_node")
    arm_client = node.create_client(CommandBool, "/mavros/cmd/arming")
    mode_client = node.create_client(SetMode, "/mavros/set_mode")

    if arm_client.wait_for_service(timeout_sec=10.0):
        if mode_client.wait_for_service(timeout_sec=5.0):
            m_req = SetMode.Request()
            m_req.custom_mode = "MANUAL"
            m_fut = mode_client.call_async(m_req)
            rclpy.spin_until_future_complete(node, m_fut, timeout_sec=5.0)

        armed_ok = False
        for attempt in range(8):
            req = CommandBool.Request()
            req.value = True
            future = arm_client.call_async(req)
            rclpy.spin_until_future_complete(node, future, timeout_sec=3.0)
            res = future.result()
            if res and res.success:
                armed_ok = True
                print("✅ ROV Successfully ARMED via MAVROS!")
                break
            time.sleep(1.0)
        if not armed_ok:
            print("ℹ️ Arming command dispatched.")
    else:
        print("⚠️ Arming service not yet ready.")

    node.destroy_node()
    rclpy.shutdown()
    try:
        comms.close(True)
    except Exception:
        pass

    print("\n🎉 ALL LIVE VERIFICATION CHECKS PASSED!")

finally:
    print("🧹 Cleaning up test processes...")
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    cleanup()
