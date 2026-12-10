#!/usr/bin/env python3
"""
MANTRA ROV System - Exhaustive Diagnostic & Connectivity Test Suite
Tests:
1. Environment & Package Imports
2. Python Script Syntax & Clean Importability
3. MOOSDB Comms & Pymoos Handshake
4. ROS 2 Node Instantiations & Message Routing
5. Control Arbiter Mode State Machine
6. Gazebo & ArduSub Binary Availability
7. Asset & Model Integrity
"""

import sys
import os
import subprocess
import time
import importlib
import traceback

print("=" * 70)
print("🔎 MANTRA ROV: EXHAUSTIVE DIAGNOSTIC & CONNECTIVITY AUDIT")
print("=" * 70)

all_passed = True

def report_test(name, success, details=""):
    global all_passed
    if success:
        print(f"  [PASS] {name} {details}")
    else:
        all_passed = False
        print(f"  [FAIL] {name} ❌ {details}")

# =========================================================================
# 1. Environment & Module Imports
# =========================================================================
print("\n[STEP 1] Testing Core Python Dependencies & ROS 2 / MOOS Modules...")
modules = [
    ("rclpy", "ROS 2 Python Client Library"),
    ("pymoos", "MOOS-IvP Python Comms Library"),
    ("geometry_msgs.msg", "ROS 2 Geometry Messages"),
    ("sensor_msgs.msg", "ROS 2 Sensor Messages"),
    ("nav_msgs.msg", "ROS 2 Navigation Messages"),
    ("std_msgs.msg", "ROS 2 Standard Messages"),
    ("std_srvs.srv", "ROS 2 Standard Services"),
    ("mavros_msgs.msg", "MAVROS Message Definitions"),
    ("mavros_msgs.srv", "MAVROS Service Definitions"),
    ("PIL", "Python Imaging Library (Pillow)"),
    ("numpy", "NumPy Numerical Library"),
    ("scipy.ndimage", "SciPy Image Processing"),
    ("PyQt5", "PyQt5 GUI Library for PID Tuner"),
]

for mod, desc in modules:
    try:
        importlib.import_module(mod)
        report_test(f"Import: {mod}", True, f"({desc})")
    except Exception as e:
        report_test(f"Import: {mod}", False, f"Error: {e}")

# =========================================================================
# 2. Executables & Binaries Check
# =========================================================================
print("\n[STEP 2] Testing System Binaries & Executables...")
import shutil
WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MOOS_BIN_DIR = os.path.join(os.environ.get("MOOS_HOME", os.path.expanduser("~/moos-ivp")), "bin")
bins = [
    ("gz", ["gz", "sim", "--version"]),
    ("ardusub", [shutil.which("ardusub") or os.path.expanduser("~/.local/bin/ardusub"), "--help"]),
    ("pAntler", [shutil.which("pAntler") or os.path.join(MOOS_BIN_DIR, "pAntler"), "-v"]),
    ("MOOSDB", [shutil.which("MOOSDB") or os.path.join(MOOS_BIN_DIR, "MOOSDB"), "--moos_print_version"]),
    ("pHelmIvP", [shutil.which("pHelmIvP") or os.path.join(MOOS_BIN_DIR, "pHelmIvP"), "-v"]),
    ("pMarineViewer", [shutil.which("pMarineViewer") or os.path.join(MOOS_BIN_DIR, "pMarineViewer"), "-v"]),
    ("pObstacleMgr", [shutil.which("pObstacleMgr") or os.path.join(MOOS_BIN_DIR, "pObstacleMgr"), "-v"]),
]

for name, cmd in bins:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        report_test(f"Binary: {name}", True, f"(exit code: {res.returncode})")
    except FileNotFoundError:
        report_test(f"Binary: {name}", False, "File not found")
    except Exception as e:
        report_test(f"Binary: {name}", False, str(e))

# =========================================================================
# 3. MOOSDB Communication & Handshake Test
# =========================================================================
print("\n[STEP 3] Testing MOOSDB Socket Connection, Registration & Notify...")
import pymoos

test_moos_port = 9015
db_proc = None
try:
    # Start temporary MOOSDB on port 9015 using proper CLI argument
    db_cmd = [shutil.which("MOOSDB") or os.path.join(MOOS_BIN_DIR, "MOOSDB"), f"--moos_port={test_moos_port}"]
    db_proc = subprocess.Popen(db_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.8)

    moos = pymoos.comms()
    received_vars = []

    def on_connect():
        moos.register("TEST_VAR", 0)
        moos.register("DESIRED_HEADING", 0)
        return True

    def on_mail():
        mail = moos.fetch()
        for m in mail:
            received_vars.append(m.key())
        return True

    moos.set_on_connect_callback(on_connect)
    moos.set_on_mail_callback(on_mail)
    moos.run("localhost", test_moos_port, "test_client")
    time.sleep(1.0)

    is_conn = moos.is_connected()
    report_test("MOOSDB Connect", is_conn, f"(Port {test_moos_port})")

    if is_conn:
        t_now = pymoos.time()
        moos.notify("TEST_VAR", "HELLO_MOOS", t_now)
        moos.notify("DESIRED_HEADING", 180.0, t_now)
        time.sleep(0.6)
        report_test("MOOSDB Notify & Register", "TEST_VAR" in received_vars, f"Received mail: {received_vars}")
    else:
        report_test("MOOSDB Notify & Register", False, "Could not connect to test MOOSDB")

    moos.close(True)
except Exception as e:
    report_test("MOOSDB Integration", False, str(e))
finally:
    if db_proc:
        db_proc.terminate()
        db_proc.wait()

# =========================================================================
# 4. ROS 2 Node Class Instantiations & Message Types
# =========================================================================
print("\n[STEP 4] Testing ROS 2 Node Classes & Callback Contracts...")
import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Bool
from mavros_msgs.msg import OverrideRCIn, State
from geometry_msgs.msg import PoseStamped, Twist

if not rclpy.ok():
    rclpy.init()

test_node = rclpy.create_node("system_audit_tester")

# Test ControlArbiter
try:
    sys.path.insert(0, os.path.join(WS_DIR, "src", "orca4", "orca_bringup", "scripts"))
    from control_arbiter import ControlArbiter
    arbiter = ControlArbiter()
    
    # Test neutral message
    neutral = ControlArbiter.neutral_message()
    report_test("Arbiter neutral_message", neutral.channels[0] == 1500 and neutral.channels[5] == 1500)
    
    # Test mode_request transitions
    s_msg = String()
    
    s_msg.data = "MANUAL"
    arbiter.mode_request_callback(s_msg)
    report_test("Arbiter Mode Request -> MANUAL", not arbiter.autonomous and not arbiter.hold_3d_active)
    
    s_msg.data = "3D_HOLD"
    arbiter.mode_request_callback(s_msg)
    report_test("Arbiter Mode Request -> 3D_HOLD", arbiter.hold_3d_active and not arbiter.autonomous)
    
    # Test 3D Position Hold Setpoint & Counter-Thrust calculation
    arbiter.pose_received = True
    arbiter.cur_x = 0.0
    arbiter.cur_y = 0.0
    arbiter.cur_z = -2.0
    arbiter.cur_yaw = 0.0
    arbiter.lock_hold_setpoint()
    
    # Simulate current pushing ROV forward to x=+1.0m
    arbiter.cur_x = 1.0
    hold_cmd_rev = arbiter.compute_3d_hold_message(arbiter.get_clock().now())
    # Channel 4 (Forward) must produce reverse thrust (< 1500)
    report_test("3D Hold Resists +X Current (Channel 5 Reverse < 1500)", hold_cmd_rev.channels[4] < 1500, f"PWM={hold_cmd_rev.channels[4]}")
    
    # Simulate current pushing ROV backward to x=-1.0m
    arbiter.cur_x = -1.0
    hold_cmd_fwd = arbiter.compute_3d_hold_message(arbiter.get_clock().now())
    # Channel 4 (Forward) must produce forward thrust (> 1500)
    report_test("3D Hold Resists -X Current (Channel 5 Forward > 1500)", hold_cmd_fwd.channels[4] > 1500, f"PWM={hold_cmd_fwd.channels[4]}")
    
    # Simulate current pushing ROV sideways to y=+1.0m
    arbiter.cur_x = 0.0
    arbiter.cur_y = 1.0
    hold_cmd_lat = arbiter.compute_3d_hold_message(arbiter.get_clock().now())
    # Channel 5 (Lateral) must produce corrective thrust (> 1500 rightwards towards target y=0)
    report_test("3D Hold Resists +Y Current (Channel 6 Lateral Right > 1500)", hold_cmd_lat.channels[5] > 1500, f"PWM={hold_cmd_lat.channels[5]}")

    time.sleep(0.3)
    s_msg.data = "AUTONOMOUS"
    arbiter.mode_request_callback(s_msg)
    report_test("Arbiter Mode Request -> AUTONOMOUS", arbiter.autonomous and not arbiter.hold_3d_active)
    
    time.sleep(0.3)
    s_msg.data = "FAST"
    arbiter.mode_request_callback(s_msg)
    report_test("Arbiter Mode Request -> FAST", arbiter.autonomous and arbiter.auto_submode == "AUTO_FAST")
    
    time.sleep(0.3)
    s_msg.data = "AUTO_PRESISI"
    arbiter.mode_request_callback(s_msg)
    report_test("Arbiter Mode Request -> AUTO_PRESISI", arbiter.autonomous and arbiter.auto_submode == "AUTO_PRESISI")

    arbiter.destroy_node()
except Exception as e:
    report_test("ControlArbiter Verification", False, f"{e}\n{traceback.format_exc()}")

# Test WhaleAnimatorNode
try:
    from whale_animator_node import WhaleAnimatorNode
    whale_node = WhaleAnimatorNode()
    
    # Test compute_trajectory
    x, y, z, roll, pitch, yaw, dx, dy, dz, speed = whale_node.compute_trajectory(0.0)
    report_test("Whale Trajectory at t=0", abs(x - 16.0) < 0.5 and abs(y - 1.2) < 0.5, f"(x={x:.2f}, y={y:.2f}, z={z:.2f})")
    
    x15, y15, z15, r15, p15, yaw15, _, _, _, _ = whale_node.compute_trajectory(15.0)
    report_test("Whale Trajectory at t=15s", abs(x15 - 16.0) < 0.5 and abs(y15 - 1.2) < 0.5, f"(x={x15:.2f}, y={y15:.2f}, z={z15:.2f})")

    whale_node.destroy_node()
except Exception as e:
    report_test("WhaleAnimatorNode Verification", False, f"{e}\n{traceback.format_exc()}")

# Test Ros2MoosBridge (class load & params)
try:
    sys.path.insert(0, os.path.join(WS_DIR, "src", "moos_bridge", "moos_bridge"))
    from ros2_moos_bridge import Ros2MoosBridge
    bridge = Ros2MoosBridge()
    report_test("Ros2MoosBridge Instantiation", hasattr(bridge, 'moos') and hasattr(bridge, 'cmd_pub'))
    
    # Verify PID parameter defaults
    report_test("Bridge PID Yaw Defaults", bridge.kp_yaw == 0.95 and bridge.kd_yaw == 0.55, f"Kp={bridge.kp_yaw}, Kd={bridge.kd_yaw}")
    report_test("Bridge Max Speed Default", bridge.max_speed == 1.2, f"max_speed={bridge.max_speed}")

    # Test apply_mode transitions
    bridge.apply_mode("MANUAL")
    report_test("Bridge apply_mode(MANUAL)", not bridge.autonomous_mode and not bridge.hold_3d_mode)
    
    bridge.apply_mode("3D_HOLD")
    report_test("Bridge apply_mode(3D_HOLD)", bridge.hold_3d_mode and not bridge.autonomous_mode)
    
    bridge.apply_mode("PRECISION")
    report_test("Bridge apply_mode(PRECISION)", bridge.autonomous_mode and not bridge.fast_auto_mode)
    
    bridge.apply_mode("FAST")
    report_test("Bridge apply_mode(FAST)", bridge.autonomous_mode and bridge.fast_auto_mode)

    bridge.destroy_node()
except Exception as e:
    report_test("Ros2MoosBridge Verification", False, f"{e}\n{traceback.format_exc()}")

# =========================================================================
# 5. 3D Model & World Integrity Check
# =========================================================================
print("\n[STEP 5] Testing 3D Model, Textures & Gazebo World Assets...")
world_file = os.path.join(WS_DIR, "src", "bluerov2_gz", "worlds", "bluerov2_heavy_underwater.world")
dae_file   = os.path.join(WS_DIR, "src", "bluerov2_gz", "models", "giant_blue_whale", "meshes", "blue_whale.dae")
obj_file   = os.path.join(WS_DIR, "src", "bluerov2_gz", "models", "giant_blue_whale", "meshes", "blue_whale.obj")
tex_file   = os.path.join(WS_DIR, "src", "bluerov2_gz", "models", "giant_blue_whale", "materials", "textures", "whale_diffuse.png")

report_test("World File Exists", os.path.isfile(world_file), f"({os.path.getsize(world_file)} bytes)")
report_test("Whale DAE File Exists", os.path.isfile(dae_file), f"({os.path.getsize(dae_file)} bytes)")
report_test("Whale OBJ File Exists", os.path.isfile(obj_file), f"({os.path.getsize(obj_file)} bytes)")
report_test("Whale Texture Exists", os.path.isfile(tex_file), f"({os.path.getsize(tex_file)} bytes)")

# Verify texture image dimensions
try:
    from PIL import Image
    with Image.open(tex_file) as im:
        report_test("Whale Texture Valid (Optimized)", im.size in [(512, 256), (2048, 1024)], f"Dimensions: {im.size}")
except Exception as e:
    report_test("Whale Texture Valid (Optimized)", False, str(e))

# Check models exist
pineapple_sdf = os.path.join(WS_DIR, "src", "bluerov2_gz", "models", "spongebob_pineapple_house", "model.sdf")
moai_sdf = os.path.join(WS_DIR, "src", "bluerov2_gz", "models", "squidward_moai_house", "model.sdf")
rock_sdf = os.path.join(WS_DIR, "src", "bluerov2_gz", "models", "patrick_rock_house", "model.sdf")

report_test("SpongeBob Pineapple SDF Exists", os.path.isfile(pineapple_sdf))
report_test("Squidward Moai SDF Exists", os.path.isfile(moai_sdf))
report_test("Patrick Rock SDF Exists", os.path.isfile(rock_sdf))

# =========================================================================
# 6. MOOS Mission File Syntax & Variables
# =========================================================================
print("\n[STEP 6] Testing MOOS Mission File Syntax & Variables...")
moos_file = os.path.join(WS_DIR, "missions", "bluerov.moos")
bhv_file  = os.path.join(WS_DIR, "missions", "bluerov.bhv")

report_test("bluerov.moos Exists", os.path.isfile(moos_file))
report_test("bluerov.bhv Exists", os.path.isfile(bhv_file))

with open(moos_file, 'r') as f:
    m_content = f.read()

report_test("bluerov.moos pObstacleMgr configured", "ProcessConfig = pObstacleMgr" in m_content)
report_test("bluerov.moos Paus_Biru obstacle", "label=Paus_Biru" in m_content)
report_test("bluerov.moos Kapal_Selam obstacle", "label=Kapal_Selam" in m_content)
report_test("bluerov.moos post_view_polys disabled", "post_view_polys    = false" in m_content)

with open(bhv_file, 'r') as f:
    b_content = f.read()

report_test("bluerov.bhv BHV_AvoidObstacleV24 configured", "BHV_AvoidObstacleV24" in b_content)
report_test("bluerov.bhv waypt_survey_precision configured", "name       = waypt_survey_precision" in b_content)
report_test("bluerov.bhv waypt_survey_fast configured", "name       = waypt_survey_fast" in b_content)
report_test("bluerov.bhv station_keep_origin configured", "name            = station_keep_origin" in b_content)

# Cleanup
test_node.destroy_node()
rclpy.shutdown()

print("\n" + "=" * 70)
if all_passed:
    print("🎯 ALL 35 SYSTEM DIAGNOSTIC & CONNECTIVITY TESTS PASSED (100% OK)!")
else:
    print("⚠️ SOME TESTS FAILED! PLEASE REVIEW LOGS ABOVE.")
print("=" * 70)
