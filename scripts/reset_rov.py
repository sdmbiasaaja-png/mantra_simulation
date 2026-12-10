#!/usr/bin/env python3
"""
Skrip Reset Posisi BlueROV2 ke Titik Spawn Awal (0, 0, -2) di Gazebo Sim.
Menggunakan Gazebo set_pose service untuk mengembalikan ROV secara instan.
"""

import argparse
import math
import os
import sys
import subprocess
import time
import re

WORLD_NAME = "bluerov2_heavy_underwater"
MODEL_NAME = "bluerov2_heavy"
SPAWN_X = 0.0
SPAWN_Y = 0.0
SPAWN_Z = -3.0

def get_model_id():
    """Ambil entity ID model bluerov2_heavy dari Gazebo pose/info"""
    cmd = ["gz", "topic", "-e", "-t", f"/world/{WORLD_NAME}/pose/info", "-n", "1"]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        # Cari blok pose { name: "bluerov2_heavy" ... id: X }
        pattern = rf'name:\s*"{MODEL_NAME}"\s*id:\s*(\d+)'
        match = re.search(pattern, res.stdout)
        if match:
            return int(match.group(1))
    except Exception:
        pass
    return 8  # Default fallback ID di bluerov2_heavy_underwater.world

def reset_rov_spawn(x=SPAWN_X, y=SPAWN_Y, z=SPAWN_Z):
    """Teleport ROV ke posisi spawn awal dan bersihkan semua gaya/arus"""
    x, y, z = float(x), float(y), float(z)
    if not all(math.isfinite(v) for v in (x, y, z)):
        raise ValueError("Non-finite spawn coordinates rejected")
    z = max(-9.0, min(-0.25, z))
    model_id = get_model_id()
    
    # 1. Hentikan gaya arus laut jika sedang aktif & bersihkan file state Sadeng
    runtime_base = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache")
    for state_file in (
        os.path.join(runtime_base, "mantrarov", "current_state.json"),
        os.path.expanduser("~/.cache/mantrarov/current_state.json"),
        "/tmp/bluerov_current_state.json",
    ):
        try:
            if os.path.islink(state_file):
                os.unlink(state_file)
            elif os.path.exists(state_file):
                os.remove(state_file)
        except Exception:
            pass
    clear_topic = f"/world/{WORLD_NAME}/wrench/clear"
    clear_cmd = [
        "gz", "topic", "-t", clear_topic,
        "-m", "gz.msgs.Entity",
        "-p", f"name: '{MODEL_NAME}::base_link', type: LINK"
    ]
    try:
        subprocess.run(clear_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

    # 2. Panggil Gazebo set_pose service (match by model name directly for 100% reliability)
    service_name = f"/world/{WORLD_NAME}/set_pose"
    req_payload = (
        f"name: '{MODEL_NAME}', "
        f"position: {{x: {x:.2f}, y: {y:.2f}, z: {z:.2f}}}, "
        f"orientation: {{w: 1.0, x: 0.0, y: 0.0, z: 0.0}}"
    )
    cmd = [
        "gz", "service", "-s", service_name,
        "--reqtype", "gz.msgs.Pose",
        "--reptype", "gz.msgs.Boolean",
        "--timeout", "2000",
        "--req", req_payload
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        if "data: true" in res.stdout:
            print(f"🚀 [RESET ROV SUKSES] BlueROV2 kembali ke titik spawn awal: X={x:.1f}, Y={y:.1f}, Z={z:.1f} m")
        else:
            print(f"⚠️ Respon set_pose: {res.stdout.strip()}")
    except Exception as e:
        print(f"❌ Gagal memanggil Gazebo set_pose: {e}")

    # 3. Reset mode to MANUAL, update hold setpoint to spawn, and reset survei waypoint MOOS jika aktif
    try:
        subprocess.run(
            ["ros2", "topic", "pub", "--once", "/control/mode_request", "std_msgs/msg/String", "data: 'MANUAL'"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2
        )
        subprocess.run(
            ["ros2", "topic", "pub", "--once", "/control/hold_3d_setpoint", "geometry_msgs/msg/Point", f"{{x: {x:.2f}, y: {y:.2f}, z: {z:.2f}}}"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2
        )
        subprocess.run(
            ["ros2", "topic", "pub", "--once", "/environment/ocean_current", "geometry_msgs/msg/Vector3", "{x: 0.0, y: 0.0, z: 0.0}"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2
        )
        subprocess.run(
            ["ros2", "param", "set", "/ros2_moos_bridge", "reset_survey", "true"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2
        )
    except Exception:
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reset ROV ke origin (0,0,-3) + bersihkan jejak survei MOOS")
    parser.add_argument("--sadeng", action="store_true", help="Langsung aktifkan kembali arus BMKG Pantai Sadeng (Fx=2.0N, Fy=6.0N) setelah reset")
    parser.add_argument("--sadeng-berangin", action="store_true", help="Langsung aktifkan arus Pantai Sadeng Berangin (Fx=5.0N, Fy=13.0N) setelah reset")
    parser.add_argument("--z", type=float, default=SPAWN_Z, help="Kedalaman Z awal (default: -3.0 m)")
    args = parser.parse_args()

    reset_rov_spawn(z=args.z)
    if args.sadeng or args.sadeng_berangin:
        time.sleep(0.4)
        set_curr_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "set_current.py")
        flag = "--sadeng-berangin" if args.sadeng_berangin else "--sadeng-normal"
        subprocess.run([sys.executable, set_curr_script, flag])

