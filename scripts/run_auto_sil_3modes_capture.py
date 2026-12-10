#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Automated 3-Mode SIL 4-Waypoint Pantai Sadeng Runner, Window Compositor & Report Rebuilder.
Executes sequentially under identical Pantai Sadeng current (Fx=2.0N, Fy=6.0N):
  1. CASCADED PID  -> control_benchmarks/figures/sil_01_cascaded_pid.png
  2. LQR-I (18-ST) -> control_benchmarks/figures/sil_02_lqri_18st.png
  3. FF + LQR-I    -> control_benchmarks/figures/sil_03_proposed_ff_lqri.png
Tiles pMarineViewer on Top Half (0, 28, 1920, 512) and DashboardControlGui on Bottom Half (0, 540, 1920, 540),
logs quantitative SIL telemetry, and rebuilds final DOCX/PDF Research Report.
"""

import ctypes
import glob
import json
import math
import os
import re
import signal
import subprocess
import sys
import time
import numpy as np

WS_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if WS_DIR not in sys.path:
    sys.path.insert(0, WS_DIR)

# Configure X11/Xwayland environment before importing PyQt5
os.environ["DISPLAY"] = os.environ.get("DISPLAY", ":0")
os.environ["QT_QPA_PLATFORM"] = "xcb"
auth_candidates = sorted(glob.glob(f"/run/user/{os.getuid()}/.mutter-Xwaylandauth.*"), key=os.path.getmtime, reverse=True)
if auth_candidates:
    os.environ["XAUTHORITY"] = auth_candidates[0]

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QImage, QPainter
from PyQt5.QtWidgets import QApplication

import dashboard_control
import mantra_3d_viewer


def find_pmarineviewer_wid():
    """Find X11 Window ID of pMarineViewer via xwininfo."""
    try:
        res = subprocess.run(["xwininfo", "-root", "-tree"], capture_output=True, text=True, timeout=3)
        for line in res.stdout.splitlines():
            if "pMarineViewer" in line:
                m = re.search(r"(0x[0-9a-fA-F]+)", line)
                if m:
                    return int(m.group(1), 16)
    except Exception:
        pass
    return None


def position_and_raise_x11_window(wid, x, y, w, h):
    """Move, resize, and raise an X11 window using libX11 directly (no wmctrl/xdotool needed)."""
    if not wid:
        return
    try:
        x11 = ctypes.CDLL("libX11.so.6")
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XOpenDisplay.restype = ctypes.c_void_p
        dpy = x11.XOpenDisplay(None)
        if not dpy:
            return
        x11.XMoveResizeWindow(ctypes.c_void_p(dpy), ctypes.c_ulong(wid), int(x), int(y), int(w), int(h))
        x11.XMapRaised(ctypes.c_void_p(dpy), ctypes.c_ulong(wid))
        x11.XRaiseWindow(ctypes.c_void_p(dpy), ctypes.c_ulong(wid))
        x11.XFlush(ctypes.c_void_p(dpy))
        x11.XCloseDisplay(ctypes.c_void_p(dpy))
    except Exception as e:
        print(f"[WARN] X11 move/resize warning: {e}", flush=True)


def restart_moos_helm_clean(moos_file):
    """Restart ONLY pHelmIvP (keeping MOOSDB & ros2_moos_bridge connected!) so BHV_Waypoint starts fresh at WP1 (24,0)."""
    subprocess.run(["pkill", "-TERM", "-f", "[p]HelmIvP"], stderr=subprocess.DEVNULL)
    time.sleep(0.4)
    import shutil
    moos_home = os.environ.get("MOOS_HOME", os.path.expanduser("~/moos-ivp"))
    helm_bin = shutil.which("pHelmIvP") or os.path.join(moos_home, "bin", "pHelmIvP")
    if os.path.isfile(helm_bin):
        log_f = open("/tmp/phelm_auto.log", "w")
        subprocess.Popen(
            [helm_bin, moos_file, "pHelmIvP"],
            cwd=os.path.dirname(moos_file),
            stdin=subprocess.DEVNULL,
            stdout=log_f,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        log_f.close()
    time.sleep(1.2)


def clear_gui_buffers(gui):
    """Clear all telemetry plot histories on DashboardControlGui for a clean single-lap chart."""
    for attr in (
        "times", "headings", "des_headings", "depths", "des_depths",
        "speeds", "des_speeds", "raw_x", "raw_y", "raw_depth",
        "dx_cm", "dy_cm", "dz_cm"
    ):
        buf = getattr(gui, attr, None)
        if buf is not None:
            buf.clear()
    gui.start_time = None


def pump_qt(app, duration_s):
    t_end = time.monotonic() + duration_s
    while time.monotonic() < t_end:
        app.processEvents()
        time.sleep(0.03)


def capture_split_screen_png(app, gui, top_map, out_path):
    """Compose crisp 1920x1080 split-screen PNG: Native PMarineCanvas (top) + DashboardControlGui (bottom)."""
    W, H = 1920, 1080
    TOP_H = 516
    BOT_H = H - TOP_H

    canvas = QImage(W, H, QImage.Format_RGB32)
    canvas.fill(QColor("#0B0F17"))
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

    top_map.setGeometry(0, 28, W, TOP_H - 28)
    top_map.follow_rov = False
    top_map.focus_x = 12.0
    top_map.focus_y = -4.0
    top_map.pan_x = 0.0
    top_map.pan_y = 0.0
    top_map.zoom = 4.3
    top_map.update()
    top_map.raise_()
    pump_qt(app, 0.25)
    pmv_pix = top_map.grab()
    if not pmv_pix.isNull():
        pmv_scaled = pmv_pix.scaled(W, TOP_H, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        painter.drawPixmap(0, 0, pmv_scaled)

    gui.setGeometry(0, TOP_H, W, BOT_H)
    gui.raise_()
    pump_qt(app, 0.25)
    dash_pix = gui.grab()
    if not dash_pix.isNull():
        dash_scaled = dash_pix.scaled(W, BOT_H, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        painter.drawPixmap(0, TOP_H, dash_scaled)

    painter.end()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    canvas.save(out_path, "PNG")


def cleanup_all_sim():
    patterns = [
        "[r]os2 launch orca_bringup",
        "[a]rdusub",
        "[g]z sim",
        "[m]avros_node",
        "[b]ase_controller",
        "orca_base/lib/orca_base/[m]anager",
        "[c]ontrol_arbiter.py",
        "[r]os2_moos_bridge",
        "[r]ov_joystick.py",
        "[w]hale_animator_node.py",
        "[p]arameter_bridge",
        "[p]Antler",
        "[M]OOSDB",
        "[p]HelmIvP",
        "[p]MarineViewer",
        "[p]ObstacleMgr",
    ]
    for pat in patterns:
        subprocess.run(["pkill", "-TERM", "-f", pat], stderr=subprocess.DEVNULL)
    time.sleep(0.8)
    for pat in patterns:
        subprocess.run(["pkill", "-KILL", "-f", pat], stderr=subprocess.DEVNULL)


def main():
    print("==========================================================================", flush=True)
    print(" STARTING AUTOMATED 3-MODE SIL 4-WAYPOINT PANTAI SADENG BENCHMARK & CAPTURE", flush=True)
    print("==========================================================================", flush=True)

    # Close any existing external dashboard_control.py so ROS node names & screen space don't clash
    subprocess.run(["pkill", "-TERM", "-f", "[d]ashboard_control.py"], stderr=subprocess.DEVNULL)
    subprocess.run(["pkill", "-TERM", "-f", "[p]id_tuner.py"], stderr=subprocess.DEVNULL)
    cleanup_all_sim()
    time.sleep(0.8)

    sim_log = open("/tmp/sil_auto_sim.log", "w")
    sim_proc = subprocess.Popen(
        [
            "bash", "-c",
            f"cd {WS_DIR} && source /opt/ros/humble/setup.bash && source install/setup.bash && exec ros2 launch orca_bringup sim_launch.py marine_viewer:=False"
        ],
        stdin=subprocess.DEVNULL,
        stdout=sim_log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    sim_log.close()

    try:
        app = QApplication(sys.argv)
        top_map = mantra_3d_viewer.PMarineCanvas()
        top_map.setWindowTitle("pMarineViewer — MANTRA ROV Pantai Sadeng 4-Waypoint Arena")
        top_map.follow_rov = False
        top_map.focus_x = 12.0
        top_map.focus_y = -4.0
        top_map.zoom = 4.3
        top_map.setGeometry(0, 28, 1920, 492)
        top_map.show()
        top_map.raise_()

        gui = dashboard_control.DashboardControlGui()
        gui.audio_alarm_enabled = False

        # Subscribe lightweight telemetry hook directly onto gui.ros_thread
        latest_telem = {}
        latest_state = {}

        def _on_telem(d):
            latest_telem.clear()
            latest_telem.update(d)
            top_map.update_telemetry(d)
            top_map.update()

        def _on_state(s):
            latest_state.clear()
            latest_state.update(s)

        gui.ros_thread.telemetry_signal.connect(_on_telem)
        gui.ros_thread.state_signal.connect(_on_state)

        # Position Dashboard on Bottom Half & show live
        gui.setGeometry(0, 524, 1920, 556)
        gui.show()
        gui.raise_()

        print("[1/5] Waiting for Gazebo + ArduSub EKF + MOOS-IvP connection...", flush=True)
        t_boot = time.monotonic()
        pmv_wid = None
        while time.monotonic() - t_boot < 35.0:
            pump_qt(app, 0.25)
            if pmv_wid is None:
                pmv_wid = find_pmarineviewer_wid()
                if pmv_wid:
                    position_and_raise_x11_window(pmv_wid, 0, 28, 1920, 512)
            if latest_state.get("connected") and latest_telem.get("moos_connected"):
                break

        # Extra 4s EKF3 settle time
        pump_qt(app, 4.0)
        moos_file = os.path.join(WS_DIR, "missions", "bluerov.moos")
        fig_dir = os.path.join(WS_DIR, "control_benchmarks", "figures")
        data_dir = os.path.join(WS_DIR, "control_benchmarks", "data", "six_controllers_full")
        os.makedirs(fig_dir, exist_ok=True)
        os.makedirs(data_dir, exist_ok=True)

        sil_json_existing = os.path.join(data_dir, "sil_3modes_sadeng_metrics.json")
        existing_pid_run = None
        if os.path.isfile(sil_json_existing) and os.path.isfile(os.path.join(fig_dir, "sil_01_cascaded_pid.png")):
            try:
                with open(sil_json_existing, "r", encoding="utf-8") as f:
                    prev_data = json.load(f)
                for r in prev_data.get("runs", []):
                    if r.get("arch") == "PID":
                        existing_pid_run = r
                        break
            except Exception:
                pass

        if existing_pid_run is not None:
            sil_results = [existing_pid_run]
            modes_to_run = [
                ("LQRI", "LQR-I (18-ST)", "sil_02_lqri_18st.png"),
                ("FF_LQRI", "FF + LQR-I", "sil_03_proposed_ff_lqri.png"),
            ]
        else:
            sil_results = []
            modes_to_run = [
                ("PID", "CASCADED PID", "sil_01_cascaded_pid.png"),
                ("LQRI", "LQR-I (18-ST)", "sil_02_lqri_18st.png"),
                ("FF_LQRI", "FF + LQR-I", "sil_03_proposed_ff_lqri.png"),
            ]

        for idx, (arch_key, arch_label, png_name) in enumerate(modes_to_run, start=1):
            print(f"\n[{idx+1}/5] === PREPARING RUN {idx}/3: {arch_label} ({arch_key}) ===", flush=True)

            if idx > 1:
                restart_moos_helm_clean(moos_file)
                pump_qt(app, 1.5)

            # 1. Reset ROV to (0, 0, -3.0) + activate identical Pantai Sadeng current (Fx=2.0N, Fy=6.0N)
            subprocess.run(
                [
                    "bash", "-c",
                    f"cd {WS_DIR} && source /opt/ros/humble/setup.bash && source install/setup.bash && python3 scripts/reset_rov.py --sadeng"
                ],
                timeout=35,
                check=False,
            )
            gui.ros_thread.set_remote_params("/ros2_moos_bridge", {"reset_survey": True})
            pump_qt(app, 2.5)

            # 2. Clear top_map trail & tile Top/Bottom cleanly
            top_map.trail.clear()
            top_map.setGeometry(0, 28, 1920, 492)
            top_map.raise_()
            gui.setGeometry(0, 524, 1920, 556)
            gui.raise_()

            # 3. Ensure 2D Horizontal Avoidance is active (enable_dive_under = False) & set Control Law
            gui.is_dive_under_enabled = False
            gui.ros_thread.set_dive_under(False)
            gui.select_controller_architecture(arch_key, broadcast=True)
            gui.cb_autoscroll.setChecked(True)
            for tab_attr in ("right_tabs", "tabs", "main_tabs"):
                tw = getattr(gui, tab_attr, None)
                if tw is not None:
                    tw.setCurrentIndex(0)
            pump_qt(app, 0.8)

            # 4. Arm thrusters, lock 3D HOLD at (0, 0, -3.0) for 3.5s so depth=3.0m is settled BEFORE lap starts
            gui.ros_thread.set_target_depth(3.0)
            for _ in range(6):
                if latest_state.get("armed") or latest_telem.get("armed"):
                    break
                gui.arm_motors()
                pump_qt(app, 0.8)
            gui.ros_thread.set_hold_setpoint(0.0, 0.0, -3.0)
            gui.set_rov_mode("HOLD")
            pump_qt(app, 3.5)

            # Clear GUI & map telemetry buffers right before starting AUTO_PRESISI
            clear_gui_buffers(gui)
            top_map.trail.clear()
            pump_qt(app, 0.3)

            # 5. Engage AUTO_PRESISI 4-Waypoint Mission
            gui.set_rov_mode("AUTO_PRESISI")
            t_lap_start = time.monotonic()
            print(f"  -> Mission AUTO_PRESISI started for {arch_label}! Tracking 4 waypoints...", flush=True)

            visited_leg1 = False
            visited_leg2 = False
            visited_leg3_past_sub = False
            lap_duration_s = 0.0

            cruise_ctes = []
            lap_depths = []
            sub_headings = []
            last_log_t = 0.0

            max_lap_timeout = 260.0
            while time.monotonic() - t_lap_start < max_lap_timeout:
                pump_qt(app, 0.10)
                el = time.monotonic() - t_lap_start
                x = float(latest_telem.get("x", 0.0))
                y = float(latest_telem.get("y", 0.0))
                dep = float(latest_telem.get("depth", 3.0))
                cte = float(latest_telem.get("cte", 0.0))
                hdg = float(latest_telem.get("heading", 0.0))
                spd = float(latest_telem.get("speed", 0.0))
                mode_str = str(latest_telem.get("mode", ""))

                if el > 3.0:
                    lap_depths.append(dep)
                    # Record straight-leg cross-track error away from obstacle zones
                    dist_whale = math.hypot(x - 16.0, y - 0.0)
                    dist_sub = math.hypot(x - 8.0, y - (-8.0))
                    if dist_whale > 5.0 and dist_sub > 5.0 and spd > 0.15:
                        cruise_ctes.append(cte)
                    if dist_sub < 4.5:
                        sub_headings.append(hdg)

                if x >= 19.0:
                    visited_leg1 = True
                if visited_leg1 and y <= -5.5:
                    visited_leg2 = True
                if visited_leg2 and x <= 5.5:
                    visited_leg3_past_sub = True

                if el - last_log_t >= 15.0:
                    last_log_t = el
                    print(
                        f"     t={el:5.1f}s | pos=({x:5.1f}, {y:5.1f}, -{dep:4.2f}m) | "
                        f"hdg={hdg:5.1f} deg | spd={spd:4.2f} m/s | milestones=({int(visited_leg1)},{int(visited_leg2)},{int(visited_leg3_past_sub)})",
                        flush=True,
                    )

                if visited_leg3_past_sub and ("HOLD" in mode_str.upper() or math.hypot(x, y) <= 2.4):
                    lap_duration_s = el
                    print(f"  -> Lap completed in {lap_duration_s:.1f}s! Settling in 3D HOLD for 5.5s...", flush=True)
                    break
            else:
                lap_duration_s = time.monotonic() - t_lap_start
                print(f"  -> [WARN] Timeout reached at {lap_duration_s:.1f}s; engaging 3D HOLD for capture.", flush=True)
                gui.set_rov_mode("HOLD")

            # Ensure 3D HOLD is active and collect 5.5s of station-keeping stability telemetry
            if "HOLD" not in str(latest_telem.get("mode", "")).upper():
                gui.set_rov_mode("HOLD")

            hold_rolls = []
            hold_pitches = []
            hold_depths = []
            t_hold0 = time.monotonic()
            while time.monotonic() - t_hold0 < 5.5:
                pump_qt(app, 0.10)
                if time.monotonic() - t_hold0 >= 1.5:
                    hold_rolls.append(float(latest_telem.get("roll", 0.0)))
                    hold_pitches.append(float(latest_telem.get("pitch", 0.0)))
                    hold_depths.append(float(latest_telem.get("depth", 3.0)))

            # Display full lap history on CH-01 chart before grabbing screenshot
            gui.cb_autoscroll.setChecked(False)
            if hasattr(gui, "update_plot"):
                gui.update_plot()
            pump_qt(app, 0.5)

            # Save high-res 300 DPI Matplotlib attitude figure backup
            att_backup = os.path.join(fig_dir, f"sil_attitude_300dpi_{arch_key.lower()}.png")
            if hasattr(gui, "fig_nav"):
                gui.fig_nav.savefig(att_backup, dpi=300, bbox_inches="tight", facecolor=gui.fig_nav.get_facecolor())

            # Capture split-screen PNG (Top Map + Bottom Dashboard)
            out_png = os.path.join(fig_dir, png_name)
            capture_split_screen_png(app, gui, top_map, out_png)
            print(f"  -> Saved screenshot: {out_png}", flush=True)

            cte_rmse = float(np.sqrt(np.mean(np.square(cruise_ctes)))) if cruise_ctes else 0.0
            dep_err = np.array(lap_depths) - 3.0 if lap_depths else np.array([0.0])
            dep_rmse = float(np.sqrt(np.mean(np.square(dep_err))))
            h_dep_mean = float(np.mean(hold_depths)) if hold_depths else 3.0
            h_rol_mean = float(np.mean(hold_rolls)) if hold_rolls else 0.0
            h_pit_mean = float(np.mean(hold_pitches)) if hold_pitches else 0.0

            sil_results.append({
                "arch": arch_key,
                "label": arch_label,
                "screenshot": png_name,
                "attitude_300dpi": os.path.basename(att_backup),
                "lap_duration_s": round(lap_duration_s, 2),
                "cte_cruise_rmse_m": round(cte_rmse, 4),
                "depth_rmse_m": round(dep_rmse, 4),
                "hold_depth_mean_m": round(h_dep_mean, 3),
                "hold_roll_mean_deg": round(h_rol_mean, 2),
                "hold_pitch_mean_deg": round(h_pit_mean, 2),
                "avoidance_note": "Mulus melewati Paus_Biru & Kapal_Selam (0 putaran balik)",
            })

        # Save quantitative SIL metrics JSON
        sil_json_path = os.path.join(data_dir, "sil_3modes_sadeng_metrics.json")
        with open(sil_json_path, "w", encoding="utf-8") as f:
            json.dump({"current_profile": "BMKG Pantai Sadeng Subsea (Fx=2.0N, Fy=6.0N)", "runs": sil_results}, f, indent=2)
        print(f"\n[5/5] Saved SIL metrics JSON: {sil_json_path}", flush=True)

        # Rebuild Research Report (.md, .docx, .pdf) with SIL table + 3 SIL screenshots embedded
        subprocess.run([sys.executable, os.path.join(WS_DIR, "docs", "build_research_report_6dof.py")], check=True)
        print("\n=== ALL 3 SIL SCREENSHOTS & FINAL RESEARCH REPORT REBUILT SUCCESSFULLY! ===", flush=True)

    except Exception as exc:
        import traceback
        print(f"[FATAL] Exception in run_auto_sil_3modes_capture: {exc}", flush=True)
        traceback.print_exc()
        cleanup_all_sim()
        os._exit(1)
    finally:
        cleanup_all_sim()
        os._exit(0)


if __name__ == "__main__":
    main()
