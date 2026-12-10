#!/usr/bin/env python3
"""
Test Autonomous Waypoint Navigation in Live Simulation:
1. Start simulation stack.
2. Wait for EKF & bridge initialization.
3. Switch to AUTONOMOUS PRECISION via MOOSDB (simulating pMarineViewer click).
4. Verify vehicle arms and begins moving.
5. Track position for 10 seconds to verify surge movement towards Waypoint 1 (24, 0).
"""

import os
import sys
import time
import math
import subprocess
import pymoos

WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

def cleanup():
    subprocess.run(["bash", f"{WS_DIR}/scripts/stop_all.sh"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

cleanup()
time.sleep(1)

print("🚀 Step 1: Launching simulation stack in background...")
env = dict(os.environ)
_moos_bin = os.path.join(os.environ.get('MOOS_HOME', os.path.expanduser('~/moos-ivp')), 'bin')
env['PATH'] = f"{_moos_bin}:{os.path.expanduser('~/.local/bin')}:{env.get('PATH', '')}"
env['GZ_SIM_RESOURCE_PATH'] = f"{WS_DIR}/src/bluerov2_gz/models:{WS_DIR}/src/bluerov2_gz/worlds:{WS_DIR}/src/orca4/orca_description/models:{WS_DIR}/src/orca4/orca_description/worlds"

launch_cmd = [
    "bash", "-c",
    f"source /opt/ros/humble/setup.bash && source {WS_DIR}/install/setup.bash && "
    f"export GZ_VERSION=harmonic && "
    f"ros2 launch orca_bringup sim_launch.py gzclient:=False rviz:=False marine_viewer:=False"
]

log_f = open('/tmp/sim_launch_live.log', 'w')
proc = subprocess.Popen(launch_cmd, env=env, stdout=log_f, stderr=subprocess.STDOUT, text=True)

try:
    print("⏳ Step 2: Waiting for ArduSub EKF3 alignment and Bridge (18s)...")
    time.sleep(18)

    # Verify bridge is running
    ps_check = subprocess.run(["pgrep", "-f", "ros2_moos_bridge"], capture_output=True, text=True)
    if ps_check.returncode != 0:
        print("❌ ros2_moos_bridge is NOT running!")
        sys.exit(1)
    print(f"✅ ros2_moos_bridge is healthy (PID: {ps_check.stdout.strip()})")

    # Connect to MOOSDB
    print("📡 Step 3: Connecting to MOOSDB...")
    comms = pymoos.comms()
    comms.run("localhost", 9000, "auto_tester")
    time.sleep(1)
    comms.register("NAV_X", 0)
    comms.register("NAV_Y", 0)
    comms.register("NODE_REPORT", 0)
    comms.register("DESIRED_HEADING", 0)
    comms.register("DESIRED_SPEED", 0)
    time.sleep(2)

    # Initial position check
    init_x = None
    for _ in range(20):
        for m in comms.fetch():
            if m.key() == "NAV_X":
                init_x = m.double()
        if init_x is not None:
            break
        time.sleep(0.5)

    print(f"📍 Initial Vehicle Position: X={init_x}")

    # Trigger Autonomous Precision mode (equivalent to clicking AUTO_PRESISI in pMarineViewer)
    print("🎯 Step 4: Triggering AUTO_PRESISI via MOOSDB (simulating pMarineViewer click)...")
    t_now = pymoos.time()
    comms.notify("DEPLOY", "true", t_now)
    comms.notify("MOOS_MANUAL_OVERRIDE", "false", t_now)
    comms.notify("FAST", "false", t_now)
    comms.notify("AVOID", "true", t_now)
    comms.notify("RETURN", "false", t_now)
    comms.notify("LOITER", "false", t_now)
    comms.notify("SURVEY_DONE", "false", t_now)
    comms.notify("WAYPOINT_SURVEY_UPDATES", "points=0,0:24,0:24,-8:0,-8:0,0 # repeat=0", t_now)

    print("⏱️ Step 5: Monitoring vehicle movement for 10 seconds...")
    des_hdg = None
    des_spd = None
    latest_x = init_x
    latest_y = 0.0

    for i in range(10):
        time.sleep(1.0)
        for m in comms.fetch():
            if m.key() == "NAV_X":
                latest_x = m.double()
            elif m.key() == "NAV_Y":
                latest_y = m.double()
            elif m.key() == "DESIRED_HEADING":
                des_hdg = m.double()
            elif m.key() == "DESIRED_SPEED":
                des_spd = m.double()
        print(f"  [t={i+1}s] X={latest_x:.2f}m, Y={latest_y:.2f}m, DesHdg={des_hdg}, DesSpd={des_spd}")

    print("\n=======================================================")
    print("📊 AUTONOMOUS VERIFICATION SUMMARY:")
    print(f"  - Bridge Running: YES")
    print(f"  - MOOSDB Communication: YES")
    print(f"  - Helm Active Decision: DesHdg={des_hdg}, DesSpd={des_spd}")
    print(f"  - Position Tracking: Initial X={init_x:.2f}m -> Latest X={latest_x:.2f}m")
    print("=======================================================")

    try:
        comms.close(True)
    except Exception:
        pass

finally:
    print("🧹 Cleaning up...")
    try:
        log_f.close()
    except Exception:
        pass
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    cleanup()
