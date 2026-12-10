#!/usr/bin/env python3
"""
Simulasi Pengendalian Arus Air (Ocean Current Simulator) untuk BlueROV2 di Gazebo Sim Harmonic.
Skrip ini memungkinkan Anda mengatur arah dan kekuatan gaya dorong arus secara real-time.

Arah dalam koordinat Gazebo Sim (World Frame ENU):
- Kanan    : Gaya +Y (mendorong ROV ke arah kanan)
- Kiri     : Gaya -Y (mendorong ROV ke arah kiri)
- Depan    : Gaya +X (mendorong ROV ke arah depan)
- Belakang : Gaya -X (mendorong ROV ke arah belakang)
- Atas     : Gaya +Z (arus vertikal ke atas / upwelling)
- Bawah    : Gaya -Z (arus vertikal ke bawah / downwelling)
"""

import math
import os
import stat
import sys
import subprocess
import tempfile
import threading
import argparse
import time


def _get_current_state_path() -> str:
    base = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache")
    priv_dir = os.path.join(base, "mantrarov")
    os.makedirs(priv_dir, mode=0o700, exist_ok=True)
    return os.path.join(priv_dir, "current_state.json")


def _spawn_reaped(cmd):
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    threading.Thread(target=proc.wait, daemon=True).start()
    return proc

WORLD_NAME = "bluerov2_heavy_underwater"
LINK_NAME = "bluerov2_heavy::base_link"

# Tropical Rain Generator Model SDF Definition (for dynamic spawning if not in world)
RAIN_MODEL_SDF = """<sdf version="1.6">
  <model name="rain_generator">
    <static>true</static>
    <pose>0 0 4 0 3.14159265 0</pose>
    <link name="rain_link">
      <particle_emitter name="rain_emitter" type="box">
        <emitting>true</emitting>
        <size>80 80 1</size>
        <particle_size>0.08 1.8 0.08</particle_size>
        <lifetime>2.2</lifetime>
        <min_velocity>12.0</min_velocity>
        <max_velocity>18.0</max_velocity>
        <scale_rate>0.0</scale_rate>
        <rate>1500</rate>
        <material>
          <ambient>0.85 0.92 1.00 0.90</ambient>
          <diffuse>0.85 0.92 1.00 0.90</diffuse>
          <specular>1.00 1.00 1.00 1.00</specular>
        </material>
        <color_start>0.85 0.95 1.00 0.90</color_start>
        <color_end>0.50 0.70 0.90 0.35</color_end>
      </particle_emitter>
    </link>
    <plugin filename="gz-sim-particle-emitter-system" name="gz::sim::systems::ParticleEmitter"/>
  </model>
</sdf>"""


def spawn_rain_generator_if_needed():
    """
    Dynamically spawns the rain_generator entity into the active Gazebo world
    via /world/{WORLD_NAME}/create service if it was not already pre-loaded.
    """
    sdf_inline = RAIN_MODEL_SDF.replace("\n", " ")
    cmd_service = [
        "gz", "service",
        "-s", f"/world/{WORLD_NAME}/create",
        "--reqtype", "gz.msgs.EntityFactory",
        "--reptype", "gz.msgs.Boolean",
        "--timeout", "1000",
        "--req", f"sdf: '{sdf_inline}'"
    ]
    try:
        subprocess.run(cmd_service, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def set_gazebo_rain(enable=True, rate=1500):
    """
    Controls dynamic rain particles and atmospheric lighting in Gazebo Sim.
    - enable=True: Activates torrential sea rain particles and dims sunlight to overcast sky.
    - enable=False: Deactivates rain particles and restores clear tropical sunlight.
    """
    if enable:
        spawn_rain_generator_if_needed()

    # 1. Publish particle emitter command to Gazebo with 3-burst transmission for reliable discovery
    topic_emitter = "/model/rain_generator/link/rain_link/particle_emitter/rain_emitter/cmd"
    payload_emitter = f"emitting: {{data: true}}, rate: {{data: {rate}}}" if enable else "emitting: {data: false}"

    cmd_emitter = [
        "gz", "topic",
        "-t", topic_emitter,
        "-m", "gz.msgs.ParticleEmitter",
        "-p", payload_emitter
    ]
    for _ in range(2):
        try:
            subprocess.run(cmd_emitter, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.5)
        except Exception:
            pass

    # 2. Dynamic Atmospheric Sky Lighting (Overcast Storm vs Sunny Daylight)
    topic_light = f"/world/{WORLD_NAME}/light_config"
    payload_light = (
        'name: "sun", diffuse: {r: 0.35, g: 0.40, b: 0.48, a: 1.0}, specular: {r: 0.15, g: 0.18, b: 0.22, a: 1.0}'
        if enable else
        'name: "sun", diffuse: {r: 0.95, g: 0.95, b: 0.90, a: 1.0}, specular: {r: 0.50, g: 0.50, b: 0.50, a: 1.0}'
    )

    cmd_light = [
        "gz", "topic",
        "-t", topic_light,
        "-m", "gz.msgs.Light",
        "-p", payload_light
    ]
    try:
        subprocess.run(cmd_light, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.5)
    except Exception:
        pass

    if enable:
        print("⛈️ [GAZEBO WEATHER] Hujan lebat tropis & badai Pantai Sadeng diaktifkan di simulator (Particle Emitter + Overcast Sky).")
    else:
        print("☀️ [GAZEBO WEATHER] Hujan dihentikan, cuaca cerah normal Pantai Sadeng dipulihkan.")


def update_current_state_file(fx=0.0, fy=0.0, fz=0.0, condition="custom"):
    """
    Persist current state to /tmp/bluerov_current_state.json so ROS 2 nodes,
    bridges, and arbiters can immediately access feed-forward parameters.
    Also publish to ROS 2 topic /environment/ocean_current if ROS 2 CLI is available.
    """
    import json
    fx_val = float(fx)
    fy_val = float(fy)
    fz_val = float(fz)
    if not all(math.isfinite(v) for v in (fx_val, fy_val, fz_val)):
        raise ValueError("Non-finite ocean current values rejected")
    fx_val = max(-100.0, min(100.0, fx_val))
    fy_val = max(-100.0, min(100.0, fy_val))
    fz_val = max(-100.0, min(100.0, fz_val))
    data = {
        "fx": fx_val,
        "fy": fy_val,
        "fz": fz_val,
        "active": bool(abs(fx_val) > 1e-3 or abs(fy_val) > 1e-3 or abs(fz_val) > 1e-3),
        "condition": str(condition)[:48],
        "timestamp": time.time()
    }
    state_path = _get_current_state_path()
    try:
        priv_dir = os.path.dirname(state_path)
        fd, tmp_path = tempfile.mkstemp(prefix=".current_state_", suffix=".tmp", dir=priv_dir)
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, json.dumps(data).encode("utf-8"))
        finally:
            os.close(fd)
        os.replace(tmp_path, state_path)
    except Exception:
        pass

    try:
        # Non-blocking publish to ROS 2 topic /environment/ocean_current
        ros2_cmd = [
            "ros2", "topic", "pub", "--once",
            "/environment/ocean_current",
            "geometry_msgs/msg/Vector3",
            f"{{x: {fx_val:.2f}, y: {fy_val:.2f}, z: {fz_val:.2f}}}"
        ]
        _spawn_reaped(ros2_cmd)
    except Exception:
        pass


def apply_current(fx=0.0, fy=0.0, fz=0.0, condition="custom"):
    """
    Kirim perintah gaya arus ke Gazebo Sim via ApplyLinkWrench system.
    """
    fx = max(-100.0, min(100.0, float(fx)))
    fy = max(-100.0, min(100.0, float(fy)))
    fz = max(-100.0, min(100.0, float(fz)))
    if not all(math.isfinite(v) for v in (fx, fy, fz)):
        raise ValueError("Non-finite current force rejected")
    # 1. Bersihkan gaya lama terlebih dahulu
    clear_current()
    time.sleep(0.05)

    update_current_state_file(fx, fy, fz, condition)

    if fx == 0.0 and fy == 0.0 and fz == 0.0:
        print("🌊 [OCEAN CURRENT] Arus dimatikan (0 Newton).")
        return

    # 2. Publish EntityWrench persistent ke Gazebo
    topic = f"/world/{WORLD_NAME}/wrench/persistent"
    msg_type = "gz.msgs.EntityWrench"
    payload = (
        f"entity: {{name: '{LINK_NAME}', type: LINK}}, "
        f"wrench: {{force: {{x: {fx:.2f}, y: {fy:.2f}, z: {fz:.2f}}}}}"
    )
    cmd = [
        "gz", "topic",
        "-t", topic,
        "-m", msg_type,
        "-p", payload
    ]
    try:
        subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2.5)
        arah_desc = []
        if fy > 0: arah_desc.append(f"KANAN (+Y = {fy} N)")
        elif fy < 0: arah_desc.append(f"KIRI (-Y = {abs(fy)} N)")
        if fx > 0: arah_desc.append(f"DEPAN (+X = {fx} N)")
        elif fx < 0: arah_desc.append(f"BELAKANG (-X = {abs(fx)} N)")
        if fz > 0: arah_desc.append(f"ATAS (+Z = {fz} N)")
        elif fz < 0: arah_desc.append(f"BAWAH (-Z = {abs(fz)} N)")
        print(f"🌊 [OCEAN CURRENT AKTIF] Arah: {' & '.join(arah_desc)} | Fx={fx:.1f}N, Fy={fy:.1f}N, Fz={fz:.1f}N | Profile: {condition}")
    except Exception as e:
        print(f"❌ Gagal mengirim arus ke Gazebo: {e}")

def clear_current(stop_rain=False):
    """Hentikan seluruh gaya arus di Gazebo (dan opsional matikan hujan)."""
    update_current_state_file(0.0, 0.0, 0.0, "calm")
    topic = f"/world/{WORLD_NAME}/wrench/clear"
    msg_type = "gz.msgs.Entity"
    payload = f"name: '{LINK_NAME}', type: LINK"
    cmd = [
        "gz", "topic",
        "-t", topic,
        "-m", msg_type,
        "-p", payload
    ]
    try:
        subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2.5)
    except Exception:
        pass

    if stop_rain:
        set_gazebo_rain(enable=False)

def interactive_menu():
    print("=" * 65)
    print("   🌊 SIMULATOR PENGENDALI ARUS AIR MANTRA ROV (GAZEBO SIM)")
    print("   ⚓ BENCHMARK DATA RIIL BMKG MARITIM PANTAI SADENG (GUNUNGKIDUL)")
    print("=" * 65)
    print("Pilih simulasi arus yang ingin diuji:")
    print("  [1] Arus ke KANAN    (+Y)")
    print("  [2] Arus ke KIRI     (-Y)")
    print("  [3] Arus ke DEPAN    (+X)")
    print("  [4] Arus ke BELAKANG (-X)")
    print("  [5] Arus ke ATAS     (+Z)")
    print("  [6] Arus ke BAWAH    (-Z)")
    print("  [7] 🌊 BMKG SADENG BIASA KEDALAMAN (Arus Subsea 0.60 kt / 0.30 m/s W-SW | SWH Kedalaman 1.1m | Fx=2.0N, Fy=6.0N)")
    print("  [8] 💨 BMKG SADENG BERANGIN KEDALAMAN (Arus Subsea 0.80 kt / 0.41 m/s W-SW | SWH Kedalaman 1.5m | Fx=5.0N, Fy=13.0N)")
    print("  [9] ⛈️ BMKG SADENG HUJAN KEDALAMAN (Arus Subsea 1.30 kt / 0.67 m/s W-SW | SWH 2.5-4.0m | Fx=9.0N, Fy=22.0N | Rain FX)")
    print("  [0] HENTIKAN ARUS    (0 N)")
    print("=" * 65)

    try:
        choice = input("Masukkan pilihan (0-9): ").strip()
        if choice == '0':
            clear_current(stop_rain=True)
            print("Arus dimatikan dan cuaca normal.")
            return

        if choice == '7':
            print("🌊 Menerapkan Arus BMKG Sadeng Biasa di Kedalaman 2-5m (0.60 kt W-SW, SWH 1.1m | Fx=2.0N, Fy=6.0N)...")
            set_gazebo_rain(enable=False)
            apply_current(fx=2.0, fy=6.0, fz=0.0, condition="sadeng_normal")
            return
        elif choice == '8':
            print("💨 Menerapkan Arus BMKG Sadeng Berangin di Kedalaman 2-5m (0.80 kt W-SW | SWH 1.5m | Fx=5.0N, Fy=13.0N)...")
            set_gazebo_rain(enable=False)
            apply_current(fx=5.0, fy=13.0, fz=0.0, condition="sadeng_windy")
            return
        elif choice == '9':
            print("⛈️ Menerapkan Arus BMKG Sadeng Hujan & Badai di Kedalaman 2-5m (1.30 kt W-SW | SWH 2.5-4.0m | Fx=9.0N, Fy=22.0N | Rain FX)...")
            set_gazebo_rain(enable=True, rate=1500)
            apply_current(fx=9.0, fy=22.0, fz=0.0, condition="sadeng_hujan")
            return

        force_val = input("Masukkan kekuatan gaya arus dalam Newton [Default: 15.0 N]: ").strip()
        force = float(force_val) if force_val else 15.0

        if choice == '1':
            apply_current(fx=0.0, fy=force, fz=0.0)
        elif choice == '2':
            apply_current(fx=0.0, fy=-force, fz=0.0)
        elif choice == '3':
            apply_current(fx=force, fy=0.0, fz=0.0)
        elif choice == '4':
            apply_current(fx=-force, fy=0.0, fz=0.0)
        elif choice == '5':
            apply_current(fx=0.0, fy=0.0, fz=force)
        elif choice == '6':
            apply_current(fx=0.0, fy=0.0, fz=-force)
        else:
            print("Pilihan tidak valid.")
    except (KeyboardInterrupt, EOFError):
        print("\nKeluar.")

def main():
    parser = argparse.ArgumentParser(description="Kontrol Arus Air Gazebo untuk Uji Hold Posisi MANTRA ROV")
    parser.add_argument("--direction", "-d", choices=["right", "left", "forward", "backward", "up", "down", "kanan", "kiri", "depan", "belakang"], help="Arah arus")
    parser.add_argument("--force", "-f", type=float, default=15.0, help="Kekuatan arus (Newton, default: 15.0 N)")
    parser.add_argument("--fx", type=float, default=None, help="Gaya langsung sumbu X (Newton)")
    parser.add_argument("--fy", type=float, default=None, help="Gaya langsung sumbu Y (Newton)")
    parser.add_argument("--fz", type=float, default=None, help="Gaya langsung sumbu Z (Newton)")
    parser.add_argument("--sadeng-normal", action="store_true", help="Kondisi BMKG PPP Sadeng Biasa di Kedalaman: Arus 0.60 kt W-SW, SWH 1.1m (Fx=2.0N, Fy=6.0N)")
    parser.add_argument("--sadeng-berangin", "--sadeng-windy", "--sadeng-rough", dest="sadeng_berangin", action="store_true", help="Kondisi BMKG PPP Sadeng Berangin di Kedalaman: Arus 0.80 kt W-SW, SWH 1.5m (Fx=5.0N, Fy=13.0N)")
    parser.add_argument("--sadeng-hujan", "--sadeng-storm", dest="sadeng_hujan", action="store_true", help="Kondisi BMKG PPP Sadeng Hujan & Badai di Kedalaman: Arus 1.30 kt W-SW, SWH 2.5-4.0m (Fx=9.0N, Fy=22.0N) + Hujan Lebat Gazebo")
    parser.add_argument("--rain-on", action="store_true", help="Nyalakan efek partikel hujan dan langit mendung di Gazebo Sim")
    parser.add_argument("--rain-off", action="store_true", help="Matikan efek hujan dan kembalikan cuaca cerah di Gazebo Sim")
    parser.add_argument("--stop", action="store_true", help="Hentikan semua arus dan matikan hujan")

    args = parser.parse_args()

    if args.stop:
        clear_current(stop_rain=True)
        print("🌊 [OCEAN CURRENT] Arus dihentikan dan cuaca dinormalkan.")
        return

    if args.rain_on:
        set_gazebo_rain(enable=True)
        return

    if args.rain_off:
        set_gazebo_rain(enable=False)
        return

    if args.sadeng_normal:
        print("🌊 [BMKG MARITIM SADENG SUBSEA] Menginjeksi Arus Kedalaman 2-5m (0.60 kt / 0.30 m/s W-SW | Redaman SWH 1.1m): Fx=2.0N, Fy=6.0N (Cuaca Normal)")
        set_gazebo_rain(enable=False)
        apply_current(fx=2.0, fy=6.0, fz=0.0, condition="sadeng_normal")
        return

    if args.sadeng_berangin:
        print("💨 [BMKG MARITIM SADENG SUBSEA] Menginjeksi Arus Berangin Kedalaman 2-5m (0.80 kt / 0.41 m/s W-SW | SWH 1.5m): Fx=5.0N, Fy=13.0N")
        set_gazebo_rain(enable=False)
        apply_current(fx=5.0, fy=13.0, fz=0.0, condition="sadeng_windy")
        return

    if args.sadeng_hujan:
        print("⛈️ [BMKG MARITIM SADENG HUJAN] Menginjeksi Arus Badai Kedalaman 2-5m (1.30 kt / 0.67 m/s W-SW | SWH 2.5-4.0m): Fx=9.0N, Fy=22.0N | Rain FX Aktif")
        set_gazebo_rain(enable=True, rate=1500)
        apply_current(fx=9.0, fy=22.0, fz=0.0, condition="sadeng_hujan")
        return

    if args.fx is not None or args.fy is not None or args.fz is not None:
        fx = args.fx if args.fx is not None else 0.0
        fy = args.fy if args.fy is not None else 0.0
        fz = args.fz if args.fz is not None else 0.0
        apply_current(fx=fx, fy=fy, fz=fz)
    elif args.direction:
        f = args.force
        d = args.direction.lower()
        if d in ("right", "kanan"):
            apply_current(fx=0.0, fy=f, fz=0.0)
        elif d in ("left", "kiri"):
            apply_current(fx=0.0, fy=-f, fz=0.0)
        elif d in ("forward", "depan"):
            apply_current(fx=f, fy=0.0, fz=0.0)
        elif d in ("backward", "belakang"):
            apply_current(fx=-f, fy=0.0, fz=0.0)
        elif d in ("up", "atas"):
            apply_current(fx=0.0, fy=0.0, fz=f)
        elif d in ("down", "bawah"):
            apply_current(fx=0.0, fy=0.0, fz=-f)
    else:
        interactive_menu()

if __name__ == "__main__":
    main()

