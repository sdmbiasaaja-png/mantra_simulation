#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
FASE 3 (FINAL) — ANALISIS LOG RIIL SIL 4-WAYPOINT & SINTESIS LINTAS FASE (1–3)
===============================================================================
Membaca LANGSUNG data resmi tanpa hardcoding manual:
  - Fase 1 (Hovering MIL) : Rekap_Khusus_Hovering_6_Kontroler_MANTRA.xlsx
  - Fase 2 (Manuver MIL)  : Rekap_Khusus_Manuver_6_Kontroler_MANTRA.xlsx
  - Fase 3 (Validasi SIL) : data/sil_phase3/SIL_4WP_<PID|LQRI|FF_LQRI>_timeseries.csv
                            + controller_config.yaml

Mengekspor secara non-destruktif:
  - CSV di ./control_benchmarks/data/sil_phase3/
  - Workbook Master: ./control_benchmarks/data/Rekap_Final_Fase3_SIL_dan_Sintesis_MANTRA.xlsx
    (4 Sheet; tabel komparasi mentah TANPA pewarnaan hijau subjektif)
  - 6 Grafik 300 DPI berlatar putih (#FFFFFF) di ./control_benchmarks/figures/:
      1. sil_01_4waypoint_xy_trajectory_sadeng.png
      2. sil_02_depth_and_cte_timeseries.png
      3. sil_03_attitude_and_control_sil.png
      4. sil_04_mil_vs_sil_consistency.png
      5. sil_05_pareto_front_accuracy_vs_smoothness.png
      6. sil_06_final_synthesis_5pillars_6ctrl.png
===============================================================================
"""

import csv
import json
import math
import os
import sys
import numpy as np
import yaml

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, Rectangle
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WS_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
DATA_DIR = os.path.join(BASE_DIR, "data")
SIL_DIR = os.path.join(DATA_DIR, "sil_phase3")
FIG_DIR = os.path.join(BASE_DIR, "figures")

P1_XLSX = os.path.join(DATA_DIR, "Rekap_Khusus_Hovering_6_Kontroler_MANTRA.xlsx")
P2_XLSX = os.path.join(DATA_DIR, "Rekap_Khusus_Manuver_6_Kontroler_MANTRA.xlsx")
OUT_XLSX = os.path.join(DATA_DIR, "Rekap_Final_Fase3_SIL_dan_Sintesis_MANTRA.xlsx")
CTRL_CFG_YAML = os.path.join(BASE_DIR, "config", "controller_config.yaml")

CTRL_ORDER = ["pid", "lqr", "lqri", "smc", "mb_pid", "proposed_ff_lqri"]
CTRL_COLORS = {
    "pid": "#64748B",
    "lqr": "#EF4444",
    "lqri": "#F59E0B",
    "smc": "#8B5CF6",
    "mb_pid": "#10B981",
    "proposed_ff_lqri": "#0284C7",
}
CTRL_SHORT = {
    "pid": "Conv. PID",
    "lqr": "Std LQR (12-St)",
    "lqri": "LQR-I (18-St)",
    "smc": "SMC (Boundary)",
    "mb_pid": "MB-PID (Wu 2018)",
    "proposed_ff_lqri": "Proposed FF+LQR-I",
}
SIL_COLORS = {
    "PID": "#64748B",
    "LQRI": "#F59E0B",
    "FF_LQRI": "#0284C7",
}
SIL_LABELS = {
    "PID": "CASCADED PID",
    "LQRI": "LQR-I (18-ST)",
    "FF_LQRI": "Proposed FF + LQR-I",
}


def read_excel_sheet_as_dicts(xlsx_path: str, sheet_name: str) -> list:
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb[sheet_name]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h) for h in rows[0]]
    out = []
    for r in rows[1:]:
        if all(v is None for v in r):
            continue
        out.append({headers[i]: r[i] for i in range(len(headers))})
    return out


def _format_reduction(v: float) -> str:
    if round(v, 1) == 0:
        return "tidak berubah (0.0%)"
    return ("turun -" if v > 0 else "naik +") + f"{abs(v):.1f}%"


def _rmse(arr: np.ndarray) -> float:
    return float(np.sqrt(np.mean(arr ** 2))) if len(arr) > 0 else 0.0


def load_sil_timeseries(arch_key: str) -> dict:
    csv_path = os.path.join(SIL_DIR, f"SIL_4WP_{arch_key}_timeseries.csv")
    if not os.path.isfile(csv_path):
        raise FileNotFoundError(f"Log time-series SIL belum tersedia: {csv_path}")

    with open(csv_path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    def _fcol(col_name, default=0.0):
        vals = []
        for r in rows:
            s = str(r.get(col_name, "")).strip()
            vals.append(float(s) if s != "" else default)
        return np.array(vals, dtype=float)

    t = _fcol("t_sec")
    phases = [str(r["phase"]) for r in rows]
    is_lap = np.array([p == "LAP" for p in phases], dtype=bool)
    is_cruise = np.array([int(r["is_cruise_straight"]) == 1 for r in rows], dtype=bool) & is_lap

    gt_x = _fcol("gt_x_m")
    gt_y = _fcol("gt_y_m")
    gt_dep = _fcol("gt_depth_m")
    gt_rol = _fcol("gt_roll_deg")
    gt_pit = _fcol("gt_pitch_deg")
    gt_yaw = _fcol("gt_yaw_deg")

    ekf_valid = np.array([str(r.get("ekf_pos_err_3d_m", "")).strip() != "" for r in rows], dtype=bool)
    ekf_err = _fcol("ekf_pos_err_3d_m", default=np.nan)
    ekf_x = _fcol("ekf_x_m", default=np.nan)
    ekf_y = _fcol("ekf_y_m", default=np.nan)
    ekf_dep = _fcol("ekf_depth_m", default=np.nan)

    tgt_dep = _fcol("target_depth_m", default=3.0)
    dep_err = _fcol("depth_err_m")
    hdg_err = _fcol("heading_err_deg")
    cte_br = _fcol("cte_bridge_m")
    cte_gm = _fcol("cte_geom_m")
    rc_eff = _fcol("rc_effort_rms_pct")
    cmd_sat = _fcol("cmd_saturated")
    dt_ms = _fcol("bridge_dt_ms", default=50.0)

    rc_surge = _fcol("rc_surge_pwm", default=1500.0)
    rc_sway = _fcol("rc_sway_pwm", default=1500.0)
    rc_heave = _fcol("rc_heave_pwm", default=1500.0)
    rc_yaw = _fcol("rc_yaw_pwm", default=1500.0)

    # Active lap slice (t > 3.0 s within LAP)
    mask_eval = is_lap & (t > 3.0)
    if not np.any(mask_eval):
        mask_eval = is_lap

    mask_cte = is_cruise if np.sum(is_cruise) >= 10 else mask_eval

    # Slew rate of normalized RC channels [%/s] across 4 active DOF channels
    rc_mat_pct = (np.column_stack([rc_surge, rc_sway, rc_heave, rc_yaw]) - 1500.0) / 4.0  # [-100, +100]%
    dt_vec = np.diff(t)
    dt_vec = np.where(dt_vec < 1e-3, 0.05, dt_vec)
    d_rc = np.diff(rc_mat_pct, axis=0) / dt_vec[:, None]
    slew_pct_s = _rmse(d_rc[mask_eval[1:]]) if len(d_rc) > 2 else 0.0

    # Use the recorder's measured completion status; never assume missing runs finished.
    sum_json_p = os.path.join(SIL_DIR, "sil_phase3_recorded_summary.json")
    with open(sum_json_p, "r", encoding="utf-8") as jf:
        sdata = json.load(jf)
    run = next((rr for rr in sdata["runs"] if rr["arch"] == arch_key), None)
    if run is None or int(run["samples_count"]) != len(rows):
        raise ValueError(f"Ringkasan tidak cocok dengan time-series {arch_key}")
    wp_reached = int(run["waypoint_reached_count"])
    lap_dur = float(run["mission_completion_time_s"])

    ekf_mask = ekf_valid & mask_eval
    ekf_pos_rmse = _rmse(ekf_err[ekf_mask]) if np.any(ekf_mask) else float("nan")

    mean_dt_ms = float(np.mean(dt_ms[mask_eval]))
    loop_hz = 1000.0 / max(1.0, mean_dt_ms)

    # Hold end slice
    mask_hold = ~is_lap
    hold_rol = float(np.mean(gt_rol[mask_hold])) if np.any(mask_hold) else float(gt_rol[-1])
    hold_pit = float(np.mean(gt_pit[mask_hold])) if np.any(mask_hold) else float(gt_pit[-1])

    metrics = {
        "Mode_ID": arch_key,
        "Nama_Mode_SIL": SIL_LABELS[arch_key],
        "Waypoint_Reached_count": wp_reached,
        "Mission_Completion_Time_s": round(lap_dur, 2),
        "Mission_Status": "SELESAI" if wp_reached == 4 else "TIMEOUT",
        "Cross_Track_Error_RMSE_m": round(_rmse(cte_br[mask_cte]), 4),
        "Cross_Track_Error_Geom_Full_m": round(_rmse(cte_gm[mask_eval]), 4),
        "Cross_Track_Error_Max_m": round(float(np.max(cte_gm[mask_eval])), 4),
        "Depth_RMSE_m": round(_rmse(dep_err[mask_eval]), 4),
        "Depth_Max_Error_m": round(float(np.max(np.abs(dep_err[mask_eval]))), 4),
        "Heading_Yaw_RMSE_deg": round(_rmse(hdg_err[mask_eval]), 3),
        "Roll_RMSE_deg": round(_rmse(gt_rol[mask_eval]), 3),
        "Pitch_RMSE_deg": round(_rmse(gt_pit[mask_eval]), 3),
        "Peak_Pitch_deg": round(float(np.max(np.abs(gt_pit[mask_eval]))), 3),
        "Hold_Akhir_Roll_deg": round(hold_rol, 2),
        "Hold_Akhir_Pitch_deg": round(hold_pit, 2),
        "Estimator_EKF_Pos_RMSE_m": round(ekf_pos_rmse, 4) if not math.isnan(ekf_pos_rmse) else "N/A",
        "Initial_Depth_GT_m": round(float(gt_dep[0]), 4),
        "Depth_Transient_0_3s_RMSE_m": round(_rmse(dep_err[is_lap & (t <= 3.0)]), 4),
        "Bridge_Loop_Rate_Hz": round(loop_hz, 2),
        "Bridge_Mean_Latency_dt_ms": round(mean_dt_ms, 2),
        "Control_Effort_RMS_pct": round(_rmse(rc_eff[mask_eval]), 3),
        "Slew_Rate_Smoothness_pct_s": round(slew_pct_s, 3),
        "Command_Saturation_pct": round(float(np.mean(cmd_sat[mask_eval]) * 100.0), 2),
    }

    return {
        "t": t,
        "is_lap": is_lap,
        "gt_x": gt_x,
        "gt_y": gt_y,
        "gt_dep": gt_dep,
        "gt_rol": gt_rol,
        "gt_pit": gt_pit,
        "gt_yaw": gt_yaw,
        "ekf_valid": ekf_valid,
        "ekf_x": ekf_x,
        "ekf_y": ekf_y,
        "ekf_dep": ekf_dep,
        "ekf_err": ekf_err,
        "tgt_dep": tgt_dep,
        "dep_err": dep_err,
        "cte_br": cte_br,
        "cte_gm": cte_gm,
        "rc_eff": rc_eff,
        "metrics": metrics,
    }


def compute_pareto_2d(points_xy: dict) -> dict:
    """
    Determine exact Pareto optimality (minimization of both X and Y) across controllers.
    points_xy: {ck: (x_val, y_val)}
    """
    pareto = {}
    for ck, (xi, yi) in points_xy.items():
        dominated = False
        for ck2, (xj, yj) in points_xy.items():
            if ck2 == ck:
                continue
            if (xj <= xi and yj <= yi) and (xj < xi or yj < yi):
                dominated = True
                break
        pareto[ck] = not dominated
    return pareto


def style_neutral_sheet(ws, highlight_final_col=None, highlight_target_val=None):
    """
    Neutral professional styling WITHOUT subjective green row highlighting on raw comparison tables.
    """
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    soft_blue = PatternFill(start_color="E0F2FE", end_color="E0F2FE", fill_type="solid")
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    ws.row_dimensions[1].height = 30

    for r_idx in range(2, ws.max_row + 1):
        row_cells = ws[r_idx]
        is_hl = False
        if highlight_final_col is not None and highlight_target_val is not None:
            v = str(row_cells[highlight_final_col - 1].value or "")
            if highlight_target_val in v:
                is_hl = True

        for c_idx, cell in enumerate(row_cells, start=1):
            cell.border = border
            cell.font = Font(name="Calibri", size=9.5, bold=is_hl, color="0F172A")
            if is_hl:
                cell.fill = soft_blue
            elif r_idx % 2 == 1:
                cell.fill = zebra_fill
            if isinstance(cell.value, (int, float)):
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left" if c_idx <= 2 else "center", vertical="center", wrap_text=True)

    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max(len(str(c.value or "")) for c in col[: min(80, len(col))])
        ws.column_dimensions[col_letter].width = min(44, max(13, max_len + 3))
    ws.freeze_panes = "A2"


# =============================================================================
# 6 PUBLICATION-GRADE 300-DPI FIGURES (#FFFFFF)
# =============================================================================
def plot_sil_01_xy_trajectory(sil_data: dict, out_path: str):
    fig, ax = plt.subplots(figsize=(14.2, 7.6), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    wps = [(0.0, 0.0), (24.0, 0.0), (24.0, -8.0), (0.0, -8.0), (0.0, 0.0)]
    wx = [p[0] for p in wps]
    wy = [p[1] for p in wps]

    # Current vector field arrows in background (Fx=+2N East, Fy=+6N North in ENU)
    for gx in np.linspace(-2.0, 26.0, 8):
        for gy in np.linspace(-10.5, 2.5, 4):
            ax.annotate(
                "",
                xy=(gx + 0.55, gy + 1.15),
                xytext=(gx, gy),
                arrowprops=dict(arrowstyle="->", color="#BAE6FD", lw=1.1),
                zorder=1,
            )

    # Ideal survey rectangle
    ax.plot(wx, wy, color="#0F172A", linestyle=":", linewidth=2.1, label="Rute Target 4-Waypoint", zorder=4)

    # Waypoint markers & capture circles
    wp_labels = [
        (0.0, 0.0, "Start / WP4 (0, 0)", (-1.6, 1.35)),
        (24.0, 0.0, "WP1 (24, 0)", (1.2, 1.35)),
        (24.0, -8.0, "WP2 (24, -8)", (1.2, -1.55)),
        (0.0, -8.0, "WP3 (0, -8)", (-1.6, -1.55)),
    ]
    for px, py, lbl, (dx, dy) in wp_labels:
        cap_c = Circle((px, py), 1.5, facecolor="none", edgecolor="#94A3B8", linestyle=":", lw=1.0, zorder=3)
        ax.add_patch(cap_c)
        ax.scatter([px], [py], s=65, color="#DC2626", edgecolor="#FFFFFF", linewidth=1.2, zorder=9)
        ax.text(
            px + dx, py + dy, lbl,
            ha="center", va="center", fontsize=8.4, fontweight="bold", color="#0F172A",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="#FFFFFF", edgecolor="#CBD5E1", alpha=0.94),
            zorder=9,
        )

    # Trajectories for the 3 SIL modes
    for arch in ("PID", "LQRI", "FF_LQRI"):
        d = sil_data[arch]
        m = d["metrics"]
        lap_m = d["is_lap"]
        lw = 2.6 if arch == "FF_LQRI" else 1.75
        zord = 7 if arch == "FF_LQRI" else 5
        status = "T" if m["Waypoint_Reached_count"] == 4 else "Timeout"
        lbl = (f"{SIL_LABELS[arch]}  ({m['Waypoint_Reached_count']}/4 WP, "
               f"{status}={m['Mission_Completion_Time_s']:.1f}s, CTE={m['Cross_Track_Error_RMSE_m']:.3f}m)")
        ax.plot(d["gt_x"][lap_m], d["gt_y"][lap_m], color=SIL_COLORS[arch], linewidth=lw, label=lbl, zorder=zord)

    # Prominent current badge
    ax.text(
        0.985, 0.05,
        "Koridor 4-Waypoint Bersih — Uji Penolakan Arus Pantai Sadeng\n"
        "Injeksi Gazebo ENU: Fx = +2.0 N (Timur), Fy = +6.0 N (Utara)\n"
        "Kedalaman awal 1.50 m → target 3.00 m",
        transform=ax.transAxes, ha="right", va="bottom", fontsize=8.3, color="#0369A1", fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#F0F9FF", edgecolor="#7DD3FC", alpha=0.96),
        zorder=10,
    )

    x_all = np.concatenate([np.asarray(wx)] + [d["gt_x"][d["is_lap"]] for d in sil_data.values()])
    y_all = np.concatenate([np.asarray(wy)] + [d["gt_y"][d["is_lap"]] for d in sil_data.values()])
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlim(min(-4.5, float(x_all.min()) - 1.0), max(28.5, float(x_all.max()) + 1.0))
    ax.set_ylim(min(-12.5, float(y_all.min()) - 1.0), max(4.8, float(y_all.max()) + 1.0))
    ax.set_xlabel("Gazebo Local East $x$ (m)", fontsize=10.2, fontweight="bold", color="#0F172A")
    ax.set_ylabel("Gazebo Local North $y$ (m)", fontsize=10.2, fontweight="bold", color="#0F172A")
    ax.grid(True, linestyle=":", linewidth=0.7, color="#CBD5E1")

    fig.suptitle(
        "Validasi SIL 4-Waypoint Pantai Sadeng — Jejak Lintasan Horizontal XY (Gazebo + ArduSub + MOOS-IvP)",
        fontsize=13.2, fontweight="bold", color="#0F172A", y=0.975,
    )
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.11), ncol=2, frameon=True,
              facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.9)
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.92])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def plot_sil_02_depth_and_cte(sil_data: dict, out_path: str):
    fig, axes = plt.subplots(2, 1, figsize=(15.2, 7.8), dpi=300, sharex=False)
    fig.patch.set_facecolor("#FFFFFF")

    # Panel 1: Depth z(t) vs Target 3.00 m
    ax0 = axes[0]
    ax0.set_facecolor("#FFFFFF")
    ax0.axhline(3.0, color="#0F172A", linestyle=":", linewidth=1.9, label="Target Depth (3.00 m)", zorder=2)
    for arch in ("PID", "LQRI", "FF_LQRI"):
        d = sil_data[arch]
        m = d["metrics"]
        lw = 2.3 if arch == "FF_LQRI" else 1.55
        lbl = f"{SIL_LABELS[arch]} (Depth RMSE = {m['Depth_RMSE_m']:.3f} m)"
        ax0.plot(d["t"], d["gt_dep"], color=SIL_COLORS[arch], linewidth=lw, label=lbl, zorder=5 if arch == "FF_LQRI" else 4)
    ax0.invert_yaxis()
    ax0.set_ylabel("Depth $z$ (m) [Down+]", fontsize=9.8, fontweight="bold", color="#0F172A")
    ax0.set_xlabel("Mission Time $t$ (s)", fontsize=9.2, color="#1E293B")
    ax0.axvspan(0, 3, color="#BAE6FD", alpha=0.28, zorder=1, label="Transien awal (0–3 s)")
    ax0.set_title("1. Respons Kedalaman $z(t)$: Langkah dari 1.50 m ke 3.00 m", fontsize=10.5, fontweight="bold", color="#0F172A")
    ax0.legend(loc="upper right", frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.8)
    ax0.grid(True, linestyle=":", linewidth=0.7, color="#CBD5E1")

    # Panel 2: Geometric Cross-Track Error & Cruise CTE over Normalized Mission Progress (%) or Time (s)
    ax1 = axes[1]
    ax1.set_facecolor("#FFFFFF")
    for arch in ("PID", "LQRI", "FF_LQRI"):
        d = sil_data[arch]
        m = d["metrics"]
        lap_m = d["is_lap"]
        lw = 2.3 if arch == "FF_LQRI" else 1.55
        lbl = f"{SIL_LABELS[arch]} (Cruise CTE RMSE = {m['Cross_Track_Error_RMSE_m']:.3f} m, Max = {m['Cross_Track_Error_Max_m']:.2f} m)"
        ax1.plot(d["t"][lap_m], d["cte_gm"][lap_m], color=SIL_COLORS[arch], linewidth=lw, label=lbl, zorder=5 if arch == "FF_LQRI" else 4)
    ax1.set_ylabel("Geometric Cross-Track Error (m)", fontsize=9.8, fontweight="bold", color="#0F172A")
    ax1.set_xlabel("Mission Time $t$ (s)", fontsize=9.5, color="#1E293B")
    ax1.set_title("2. Kurva Simpangan Lintas Jalur (Cross-Track Error) Terhadap Waktu", fontsize=10.5, fontweight="bold", color="#0F172A")
    ax1.legend(loc="upper right", frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.8)
    ax1.grid(True, linestyle=":", linewidth=0.7, color="#CBD5E1")

    fig.suptitle(
        "Validasi SIL 4-Waypoint Pantai Sadeng — Kestabilan Kedalaman & Cross-Track Error (20 Hz ROS 2 Log)",
        fontsize=13.0, fontweight="bold", color="#0F172A", y=0.98,
    )
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.94])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def plot_sil_03_attitude_and_control(sil_data: dict, out_path: str):
    fig, axes = plt.subplots(2, 2, figsize=(16.0, 8.2), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")

    # (0,0) Roll Angle
    ax = axes[0, 0]
    ax.set_facecolor("#FFFFFF")
    ax.axhline(0.0, color="#94A3B8", linestyle=":", lw=1.0)
    for arch in ("PID", "LQRI", "FF_LQRI"):
        d = sil_data[arch]
        m = d["metrics"]
        lw = 2.1 if arch == "FF_LQRI" else 1.35
        ax.plot(d["t"], d["gt_rol"], color=SIL_COLORS[arch], lw=lw,
                label=f"{SIL_LABELS[arch]} (RMSE={m['Roll_RMSE_deg']:.2f}°)")
    ax.set_title("1. Sudut Roll $\\phi(t)$ di SIL (ArduSub STABILIZE 400 Hz)", fontsize=10.0, fontweight="bold", color="#0F172A")
    ax.set_ylabel("Roll (deg)", fontsize=9.2)
    ax.set_xlabel("Time $t$ (s)", fontsize=9.0)
    ax.legend(loc="upper right", fontsize=8.2, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")
    ax.grid(True, linestyle=":", lw=0.65, color="#CBD5E1")

    # (0,1) Pitch Angle
    ax = axes[0, 1]
    ax.set_facecolor("#FFFFFF")
    ax.axhline(0.0, color="#94A3B8", linestyle=":", lw=1.0)
    for arch in ("PID", "LQRI", "FF_LQRI"):
        d = sil_data[arch]
        m = d["metrics"]
        lw = 2.1 if arch == "FF_LQRI" else 1.35
        ax.plot(d["t"], d["gt_pit"], color=SIL_COLORS[arch], lw=lw,
                label=f"{SIL_LABELS[arch]} (RMSE={m['Pitch_RMSE_deg']:.2f}°, Peak={m['Peak_Pitch_deg']:.1f}°)")
    ax.set_title("2. Sudut Pitch $\\theta(t)$ Selama Manuver & Menghindar Rintangan", fontsize=10.0, fontweight="bold", color="#0F172A")
    ax.set_ylabel("Pitch (deg)", fontsize=9.2)
    ax.set_xlabel("Time $t$ (s)", fontsize=9.0)
    ax.legend(loc="upper right", fontsize=8.2, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")
    ax.grid(True, linestyle=":", lw=0.65, color="#CBD5E1")

    # (1,0) NavEKF3 vs Gazebo Ground Truth 3D Position Error
    ax = axes[1, 0]
    ax.set_facecolor("#FFFFFF")
    any_ekf = False
    for arch in ("PID", "LQRI", "FF_LQRI"):
        d = sil_data[arch]
        m = d["metrics"]
        vm = d["ekf_valid"]
        if np.any(vm):
            any_ekf = True
            lw = 2.1 if arch == "FF_LQRI" else 1.35
            ax.plot(d["t"][vm], d["ekf_err"][vm], color=SIL_COLORS[arch], lw=lw,
                    label=f"{SIL_LABELS[arch]} (EKF RMSE={m['Estimator_EKF_Pos_RMSE_m']} m)")
    if not any_ekf:
        ax.text(0.5, 0.5, "Topik /mavros/local_position/pose tidak aktif", ha="center", va="center", transform=ax.transAxes)
    ax.set_title("3. Akurasi Estimator ArduSub NavEKF3 vs Ground-Truth Gazebo", fontsize=10.0, fontweight="bold", color="#0F172A")
    ax.set_ylabel("$\\|p_{\\mathrm{GT}} - \\hat{p}_{\\mathrm{EKF}}\\|_2$ (m)", fontsize=9.2)
    ax.set_xlabel("Time $t$ (s)", fontsize=9.0)
    if any_ekf:
        ax.legend(loc="upper right", fontsize=8.2, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")
    ax.grid(True, linestyle=":", lw=0.65, color="#CBD5E1")

    # (1,1) Normalized MAVLink RC Effort (%)
    ax = axes[1, 1]
    ax.set_facecolor("#FFFFFF")
    for arch in ("PID", "LQRI", "FF_LQRI"):
        d = sil_data[arch]
        m = d["metrics"]
        lw = 2.0 if arch == "FF_LQRI" else 1.3
        ax.plot(d["t"], d["rc_eff"], color=SIL_COLORS[arch], lw=lw,
                label=f"{SIL_LABELS[arch]} (Effort RMS={m['Control_Effort_RMS_pct']:.1f}%, Sat={m['Command_Saturation_pct']:.1f}%)")
    ax.set_title("4. Usaha Kendali Kanal MAVLink RC Override (% Skala Penuh)", fontsize=10.0, fontweight="bold", color="#0F172A")
    ax.set_ylabel("RC Control Effort (%)", fontsize=9.2)
    ax.set_xlabel("Time $t$ (s)", fontsize=9.0)
    ax.legend(loc="upper right", fontsize=8.2, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")
    ax.grid(True, linestyle=":", lw=0.65, color="#CBD5E1")

    fig.suptitle(
        "Profil Attitude (Roll/Pitch), Estimator NavEKF3 & Usaha Aktuator RC pada Lingkungan SIL",
        fontsize=13.0, fontweight="bold", color="#0F172A", y=0.98,
    )
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.94])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def plot_sil_04_mil_vs_sil_consistency(p1_by_ck: dict, p2_by_ck: dict, sil_data: dict, out_path: str):
    """
    Compare percentage error reduction of Proposed FF + LQR-I relative to 18-State LQR-I across MIL & SIL.
    """
    items = [
        ("MIL Fase 1\nS3 Transien (0–10s)", float(p1_by_ck["lqri"]["S3_Sadeng_Trans_0_10s_m"]), float(p1_by_ck["proposed_ff_lqri"]["S3_Sadeng_Trans_0_10s_m"]), "m"),
        ("MIL Fase 1\nS3 Hover (10–30s)", float(p1_by_ck["lqri"]["S3_Sadeng_Hover_10_30s_m"]), float(p1_by_ck["proposed_ff_lqri"]["S3_Sadeng_Hover_10_30s_m"]), "m"),
        ("MIL Fase 1\nS9 MC Hover Mean", float(p1_by_ck["lqri"]["S9_MC_Hover_10_30s_Mean_m"]), float(p1_by_ck["proposed_ff_lqri"]["S9_MC_Hover_10_30s_Mean_m"]), "m"),
        ("MIL Fase 2\nM1b Surge Track", float(p2_by_ck["lqri"]["M1b_SurgeSadeng_Track_m"]), float(p2_by_ck["proposed_ff_lqri"]["M1b_SurgeSadeng_Track_m"]), "m"),
        ("MIL Fase 2\nM2b Heave Track", float(p2_by_ck["lqri"]["M2b_HeaveSadeng_Track_m"]), float(p2_by_ck["proposed_ff_lqri"]["M2b_HeaveSadeng_Track_m"]), "m"),
        ("SIL Fase 3\n4-WP Cruise CTE", float(sil_data["LQRI"]["metrics"]["Cross_Track_Error_RMSE_m"]), float(sil_data["FF_LQRI"]["metrics"]["Cross_Track_Error_RMSE_m"]), "m"),
        ("SIL Fase 3\n4-WP Depth RMSE", float(sil_data["LQRI"]["metrics"]["Depth_RMSE_m"]), float(sil_data["FF_LQRI"]["metrics"]["Depth_RMSE_m"]), "m"),
    ]

    labels = [it[0] for it in items]
    lqri_vals = [it[1] for it in items]
    ff_vals = [it[2] for it in items]
    red_pcts = [(1.0 - f / max(1e-9, l)) * 100.0 for _, l, f, _ in items]

    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(16.4, 6.2), dpi=300, gridspec_kw={"width_ratios": [1.25, 1.0]})
    fig.patch.set_facecolor("#FFFFFF")

    # Left: Normalized Relative Error (LQR-I = 100% baseline vs FF+LQR-I residual %) + raw meter annotations
    ax0.set_facecolor("#FFFFFF")
    x = np.arange(len(labels))
    w = 0.36
    rel_ff = [(f / max(1e-9, l)) * 100.0 for _, l, f, _ in items]
    ax0.bar(x - w / 2, [100.0] * len(labels), w, color="#F59E0B", label="18-State LQR-I (Baseline 100%)", zorder=3)
    bars_ff = ax0.bar(x + w / 2, rel_ff, w, color="#0284C7", label="Proposed FF + LQR-I (% Sisa Galat)", zorder=3)

    for i, b in enumerate(bars_ff):
        ax0.text(
            x[i] - w / 2, 102.5, f"{lqri_vals[i]:.3f}m",
            ha="center", va="bottom", fontsize=7.3, fontweight="bold", color="#92400E",
        )
        ax0.text(
            x[i] + w / 2, b.get_height() + 2.2, f"{ff_vals[i]:.3f}m",
            ha="center", va="bottom", fontsize=7.3, fontweight="bold", color="#0369A1",
        )

    ax0.axvspan(4.5, 6.6, color="#F0FDF4", alpha=0.75, zorder=0)
    ax0.axvline(4.5, color="#15803D", linestyle="--", lw=1.2, zorder=2)
    ax0.set_ylim(0.0, max(122.0, max(rel_ff) * 1.12))
    ax0.set_xticks(x)
    ax0.set_xticklabels(labels, fontsize=8.0, fontweight="bold")
    ax0.set_ylabel("Galat Relatif Terhadap LQR-I (%)", fontsize=9.5, fontweight="bold")
    ax0.set_title("1. Perbandingan Galat: LQR-I vs Proposed FF + LQR-I", fontsize=10.3, fontweight="bold", color="#0F172A")
    ax0.legend(loc="upper right", fontsize=8.5, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")
    ax0.grid(True, axis="y", linestyle=":", color="#CBD5E1", zorder=0)

    # Right: Percentage Error Reduction (%) horizontal bar chart
    ax1.set_facecolor("#FFFFFF")
    y_pos = np.arange(len(labels))
    bar_cols = ["#0284C7"] * 5 + ["#059669", "#059669"]
    hbars = ax1.barh(y_pos, red_pcts, height=0.58, color=bar_cols, zorder=3)
    ax1.invert_yaxis()
    min_r = min(0.0, min(red_pcts) - 18.0)
    max_r = max(114.0, max(red_pcts) + 18.0)
    ax1.set_xlim(min_r, max_r)
    ax1.axvline(0.0, color="#64748B", lw=0.9, zorder=2)
    for yi, hb in enumerate(hbars):
        val = red_pcts[yi]
        if val >= 0:
            ax1.text(
                val + 1.8, yi, f"−{val:.1f}%",
                ha="left", va="center", fontsize=8.8, fontweight="bold",
                color="#065F46" if yi >= 5 else "#0369A1",
            )
        else:
            ax1.text(
                val - 1.8, yi, f"+{abs(val):.1f}%",
                ha="right", va="center", fontsize=8.8, fontweight="bold",
                color="#B45309",
            )
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels([lbl.replace("\n", " — ") for lbl in labels], fontsize=8.3, fontweight="bold")
    ax1.set_xlabel("Reduksi Galat vs LQR-I (%; bar ke kiri = galat naik)", fontsize=9.3, fontweight="bold")
    ax1.set_title("2. Perubahan Galat Lintas MIL (Biru) & SIL (Hijau)", fontsize=10.3, fontweight="bold", color="#0F172A")
    ax1.grid(True, axis="x", linestyle=":", color="#CBD5E1", zorder=0)

    fig.suptitle(
        "Audit Korelasi MIL-ke-SIL: Konsistensi Pengurangan Galat oleh Fossen Nonlinear Feedforward",
        fontsize=13.0, fontweight="bold", color="#0F172A", y=0.98,
    )
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.93])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def plot_sil_05_pareto_front(p1_by_ck: dict, p2_by_ck: dict, out_path: str):
    """
    2-Panel Pareto Front across all 6 controllers using symlog X-axis so both 1..4 N/s and SMC 28.78 N/s are crystal clear.
    """
    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(16.4, 6.6), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")

    slew_x = {ck: float(p1_by_ck[ck]["S8_Noise_Slew_Hover_10_30s_Ns"]) for ck in CTRL_ORDER}
    mc_p95_y = {ck: float(p1_by_ck[ck]["S9_MC_Hover_10_30s_P95_m"]) for ck in CTRL_ORDER}
    man_rmse_y = {ck: float(p2_by_ck[ck]["Rerata_RMSE_Manuver_Posisi_m"]) for ck in CTRL_ORDER}
    mc_pass = {ck: float(p1_by_ck[ck]["S9_MC_Lulus_pct"]) for ck in CTRL_ORDER}

    for panel_idx, (ax, y_dict, y_title, p_title, y_max_lim) in enumerate([
        (ax0, mc_p95_y, "S9 Monte Carlo Steady-State Hover P95 (m)", "1. Pareto Front Hovering: S8 Noise Slew vs S9 MC Hover P95", 1.58),
        (ax1, man_rmse_y, "Fase 2 Rerata RMSE Manuver Posisi (m)", "2. Pareto Front Manuver: S8 Noise Slew vs Rerata RMSE Manuver", 0.66),
    ]):
        ax.set_facecolor("#FFFFFF")
        ax.set_xscale("symlog", linthresh=5.0, linscale=1.6)

        # Panduan visual saja: 5 N/s BELUM divalidasi sebagai batas aman aktuator.
        ax.axvspan(0.8, 5.0, color="#F0FDF4", alpha=0.65, zorder=0, label="Slew < 5 N/s (panduan grafik)")
        ax.axvspan(5.0, 42.0, color="#FEF2F2", alpha=0.65, zorder=0, label="Slew > 5 N/s (perlu uji aktuator)")
        ax.axvline(5.0, color="#DC2626", linestyle="--", lw=1.1, zorder=2)

        pts = {ck: (slew_x[ck], y_dict[ck]) for ck in CTRL_ORDER}
        par_flags = compute_pareto_2d(pts)
        par_pts = sorted([pts[ck] for ck in CTRL_ORDER if par_flags[ck]], key=lambda p: p[0])
        if len(par_pts) >= 2:
            pxs = [p[0] for p in par_pts]
            pys = [p[1] for p in par_pts]
            ax.plot(pxs, pys, color="#0284C7", linestyle="-.", lw=1.6, label="Kurva Pareto Frontier", zorder=3)

        # Custom label offsets to guarantee zero overlap
        offsets = {
            "lqr": (10, -14),
            "lqri": (-8, 11),
            "proposed_ff_lqri": (10, -14),
            "mb_pid": (10, 8),
            "pid": (10, 9),
            "smc": (-12, 12),
        }

        for ck in CTRL_ORDER:
            xv, yv = pts[ck]
            marker = "*" if par_flags[ck] else "o"
            ms = 190 if ck == "proposed_ff_lqri" else (135 if par_flags[ck] else 95)
            ax.scatter([xv], [yv], s=ms, marker=marker, color=CTRL_COLORS[ck],
                       edgecolor="#0F172A", linewidth=1.1, zorder=6)
            dx, dy = offsets[ck]
            ha_str = "right" if dx < 0 else "left"
            extra = f" [MC {mc_pass[ck]:.1f}%]" if mc_pass[ck] < 99.0 else ""
            ax.annotate(
                f"{CTRL_SHORT[ck]}{extra}\n({xv:.2f} N/s, {yv:.3f} m)",
                xy=(xv, yv),
                xytext=(dx, dy),
                textcoords="offset points",
                ha=ha_str, va="center",
                fontsize=7.9, fontweight="bold" if ck == "proposed_ff_lqri" else "normal",
                color="#0F172A",
                bbox=dict(boxstyle="round,pad=0.18", facecolor="#FFFFFF", edgecolor=CTRL_COLORS[ck], alpha=0.94),
                zorder=8,
            )

        ax.set_xlim(0.85, 40.0)
        ax.set_ylim(-0.02, y_max_lim)
        ax.set_xticks([1, 2, 3, 4, 5, 10, 20, 30])
        ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
        ax.set_xlabel("S8 Steady-State Hover Thruster Slew Rate (N/s) [Skala Symlog]", fontsize=9.3, fontweight="bold")
        ax.set_ylabel(y_title, fontsize=9.3, fontweight="bold")
        ax.set_title(p_title, fontsize=10.2, fontweight="bold", color="#0F172A")
        ax.legend(loc="upper right", fontsize=8.1, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")
        ax.grid(True, linestyle=":", color="#CBD5E1", zorder=1)

    fig.suptitle(
        "Analisis Pareto Frontier 2D Lintas 6 Kontroler: Ketelitian Pelacakan vs Kehalusan Aktuator Fisik",
        fontsize=13.0, fontweight="bold", color="#0F172A", y=0.98,
    )
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.93])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def plot_sil_06_final_synthesis_5pillars(pillar_rows: list, out_path: str):
    """
    Clean, objective 5-Pillar + Composite Score grouped horizontal/vertical chart across all 6 controllers.
    """
    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(16.8, 6.5), dpi=300, gridspec_kw={"width_ratios": [1.65, 1.0]})
    fig.patch.set_facecolor("#FFFFFF")

    p_cols = [
        ("Skor_Pilar1_Hovering", "Pilar 1\nHovering & Offset"),
        ("Skor_Pilar2_Robustness_MC", "Pilar 2\nRobustness & MC"),
        ("Skor_Pilar3_Manuver_6DOF", "Pilar 3\nManuver 6-DOF"),
        ("Skor_Pilar4_Attitude_Pitch", "Pilar 4\nStabilitas Pitch"),
        ("Skor_Pilar5_Aktuator_Aman", "Pilar 5\nKeamanan Motor"),
    ]
    by_ck = {r["Kontroler_ID"]: r for r in pillar_rows}

    # Left: Grouped bar chart across the 5 pillars
    ax0.set_facecolor("#FFFFFF")
    x = np.arange(len(p_cols))
    w = 0.13
    for idx, ck in enumerate(CTRL_ORDER):
        vals = [float(by_ck[ck][col]) for col, _ in p_cols]
        ax0.bar(x + (idx - 2.5) * w, vals, w, color=CTRL_COLORS[ck], label=CTRL_SHORT[ck], zorder=3)
    ax0.set_ylim(0.0, 109.0)
    ax0.set_xticks(x)
    ax0.set_xticklabels([lbl for _, lbl in p_cols], fontsize=8.6, fontweight="bold")
    ax0.set_ylabel("Skor Utilitas Rekayasa Ternormalisasi (0 – 100)", fontsize=9.4, fontweight="bold")
    ax0.set_title("1. Profil Kinerja Objektif 6 Kontroler pada 5 Pilar Rekayasa", fontsize=10.4, fontweight="bold", color="#0F172A")
    ax0.grid(True, axis="y", linestyle=":", color="#CBD5E1", zorder=0)

    # Right: Ranked Overall 5-Pillar Balanced Score
    ax1.set_facecolor("#FFFFFF")
    ranked = sorted(pillar_rows, key=lambda r: float(r["Skor_Rata2_5Pilar"]), reverse=True)
    y = np.arange(len(ranked))
    scores = [float(r["Skor_Rata2_5Pilar"]) for r in ranked]
    cks = [r["Kontroler_ID"] for r in ranked]
    hbars = ax1.barh(y, scores, height=0.58, color=[CTRL_COLORS[c] for c in cks], zorder=3)
    ax1.invert_yaxis()
    ax1.set_xlim(0.0, 114.0)
    for i, hb in enumerate(hbars):
        sc_v = scores[i]
        par_str = "Pareto: YA" if ranked[i]["Pareto_Optimal"] == "YA" else "Pareto: TIDAK"
        ax1.text(
            sc_v + 1.5, i, f"{sc_v:.1f} / 100  ({par_str})",
            ha="left", va="center", fontsize=8.4, fontweight="bold", color="#0F172A",
        )
    ax1.set_yticks(y)
    ax1.set_yticklabels([CTRL_SHORT[c] for c in cks], fontsize=9.0, fontweight="bold")
    ax1.set_xlabel("Skor Rata-Rata 5 Pilar (0 – 100)", fontsize=9.4, fontweight="bold")
    ax1.set_title("2. Peringkat Keseimbangan Lintas 5 Pilar & Status Pareto", fontsize=10.4, fontweight="bold", color="#0F172A")
    ax1.grid(True, axis="x", linestyle=":", color="#CBD5E1", zorder=0)

    handles, labels = ax0.get_legend_handles_labels()
    fig.suptitle(
        "Sintesis Akhir Pemilihan Sistem Kendali 6-DOF MANTRA BlueROV2 Heavy (Fase 1 + Fase 2 + Fase 3)",
        fontsize=13.0, fontweight="bold", color="#0F172A", y=0.98,
    )
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.918),
               ncol=6, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.8)
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.865])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def main():
    os.makedirs(SIL_DIR, exist_ok=True)
    os.makedirs(FIG_DIR, exist_ok=True)

    # 1. Load Fase 1 & Fase 2 Official Workbooks Directly
    p1_sum = read_excel_sheet_as_dicts(P1_XLSX, "1_Ringkasan_Hovering_6Ctrl")
    p1_det = read_excel_sheet_as_dicts(P1_XLSX, "2_Detail_H0_S1_S2_S3_S4_S7_S8")
    p2_sum = read_excel_sheet_as_dicts(P2_XLSX, "1_Ringkasan_Manuver_6Ctrl")
    p2_s56 = read_excel_sheet_as_dicts(P2_XLSX, "3_Detail_S5_S6_6DOF")

    p1_by_ck = {r["Kontroler_ID"]: r for r in p1_sum}
    p1_det_map = {(r["Skenario"], r["Kontroler_ID"]): r for r in p1_det}
    p2_by_ck = {r["Kontroler_ID"]: r for r in p2_sum}
    p2_s56_map = {(r["Skenario"], r["Kontroler_ID"]): r for r in p2_s56}

    with open(CTRL_CFG_YAML, "r", encoding="utf-8") as yf:
        ctrl_cfg = yaml.safe_load(yf)

    # 2. Load Authentic Recorded SIL 4-Waypoint Time-Series Logs
    sil_data = {arch: load_sil_timeseries(arch) for arch in ("PID", "LQRI", "FF_LQRI")}

    m_pid = sil_data["PID"]["metrics"]
    m_lqri = sil_data["LQRI"]["metrics"]
    m_ff = sil_data["FF_LQRI"]["metrics"]

    red_cte_vs_lqri = (1.0 - m_ff["Cross_Track_Error_RMSE_m"] / max(1e-9, m_lqri["Cross_Track_Error_RMSE_m"])) * 100.0
    red_cte_vs_pid = (1.0 - m_ff["Cross_Track_Error_RMSE_m"] / max(1e-9, m_pid["Cross_Track_Error_RMSE_m"])) * 100.0
    red_dep_vs_lqri = (1.0 - m_ff["Depth_RMSE_m"] / max(1e-9, m_lqri["Depth_RMSE_m"])) * 100.0
    red_dep_vs_pid = (1.0 - m_ff["Depth_RMSE_m"] / max(1e-9, m_pid["Depth_RMSE_m"])) * 100.0

    # =========================================================================
    # SHEET 1: 1_Validasi_SIL_4Waypoint
    # =========================================================================
    sheet1_rows = [m_pid.copy(), m_lqri.copy(), m_ff.copy()]
    for r in sheet1_rows:
        r["Reduksi_CTE_oleh_FF_LQRI_pct"] = (
            round(red_cte_vs_pid, 2) if r["Mode_ID"] == "PID"
            else (round(red_cte_vs_lqri, 2) if r["Mode_ID"] == "LQRI" else 0.0)
        )
        r["Reduksi_Depth_oleh_FF_LQRI_pct"] = (
            round(red_dep_vs_pid, 2) if r["Mode_ID"] == "PID"
            else (round(red_dep_vs_lqri, 2) if r["Mode_ID"] == "LQRI" else 0.0)
        )
        r["Audit_Paritas_Gain_MIL_SIL"] = (
            "Outer-loop ROS 2 Velocity PID (20 Hz) + Inner-loop ArduSub STABILIZE (400 Hz)"
            if r["Mode_ID"] == "PID"
            else (
                f"Identik controller_config.yaml: Q={ctrl_cfg['controller_3_lqri']['q_diag'][:3]}.., R=diag(1), Tt=1.0s, Blind Current"
                if r["Mode_ID"] == "LQRI"
                else f"Identik controller_config.yaml: tau_FF Fossen + Q={ctrl_cfg['controller_6_proposed_ff_lqri']['q_diag'][:3]}.., R=diag(1), Tt=1.0s, Blind Current"
            )
        )

    # =========================================================================
    # SHEET 2: 2_Matriks_Lintas_Fase_6Ctrl
    # =========================================================================
    sil_map_ck = {"pid": m_pid, "lqri": m_lqri, "proposed_ff_lqri": m_ff}
    sheet2_rows = []
    for ck in CTRL_ORDER:
        r1 = p1_by_ck[ck]
        r2 = p2_by_ck[ck]
        s7_sse = float(p1_det_map[("S7", ck)]["SSE_Akhir_25_30s_m"])
        s3_pit = float(p1_det_map[("S3", ck)]["Hover_RMSE_Pitch_deg"])
        s5_pit = float(p2_s56_map[("S5", ck)]["Peak_Pitch_deg"])
        s6_slew = float(p2_s56_map[("S6", ck)]["RMS_Slew_Rate_Ns"])
        sm = sil_map_ck.get(ck)

        sheet2_rows.append({
            "Kontroler_ID": ck,
            "Nama_Kontroler": r1["Nama_Kontroler"],
            "F1_H0a_CalmHover_m": float(r1["H0a_PureCalm_Hover_10_30s_m"]),
            "F1_H0b_SadengHover_m": float(r1["H0b_PureSadeng_Hover_10_30s_m"]),
            "F1_S2_TetherHover_m": float(r1["S2_Tether_Hover_10_30s_m"]),
            "F1_S3_SadengHover_m": float(r1["S3_Sadeng_Hover_10_30s_m"]),
            "F1_S3_SadengSSE_m": float(r1["S3_Sadeng_SSE_m"]),
            "F1_S7_MismatchSSE_m": s7_sse,
            "F1_S8_HoverSlew_Ns": float(r1["S8_Noise_Slew_Hover_10_30s_Ns"]),
            "F1_S9_MC_HoverMean_m": float(r1["S9_MC_Hover_10_30s_Mean_m"]),
            "F1_S9_MC_HoverP95_m": float(r1["S9_MC_Hover_10_30s_P95_m"]),
            "F1_S9_MC_Lulus_pct": float(r1["S9_MC_Lulus_pct"]),
            "F2_M1b_SurgeTrack_m": float(r2["M1b_SurgeSadeng_Track_m"]),
            "F2_M2b_HeaveTrack_m": float(r2["M2b_HeaveSadeng_Track_m"]),
            "F2_M3b_YawTrack_deg": float(r2["M3b_YawSadeng_Track_deg"]),
            "F2_M4_CombinedTrack_m": float(r2["M4_Combined_Track_m"]),
            "F2_S5_Step6DOF_RMSE_m": float(r2["S5_6DOF_Step_RMSE_m"]),
            "F2_S6_Helix_RMSE_m": float(r2["S6_Helix_3D_RMSE_m"]),
            "F2_M1b_PeakPitch_deg": float(r2["M1b_PeakPitch_deg"]),
            "F2_S5_PeakPitch_deg": s5_pit,
            "F2_S6_Helix_Slew_Ns": s6_slew,
            "F2_Rerata_Manuver_RMSE_m": float(r2["Rerata_RMSE_Manuver_Posisi_m"]),
            "F3_Status_Validasi_SIL": "Teruji SIL 4-WP" if sm else "Dievaluasi di MIL (Eliminasi/Redundan)",
            "F3_SIL_CTE_RMSE_m": sm["Cross_Track_Error_RMSE_m"] if sm else "—",
            "F3_SIL_Depth_RMSE_m": sm["Depth_RMSE_m"] if sm else "—",
            "F3_SIL_Durasi_Misi_s": sm["Mission_Completion_Time_s"] if sm else "—",
            "F3_SIL_Status_Misi": sm["Mission_Status"] if sm else "—",
        })

    # =========================================================================
    # SHEET 3: 3_Analisis_Pareto_dan_Skoring (5 Engineering Pillars, 0-100 scale)
    # =========================================================================
    # Objective bounded utility mapping u(e; e_ref) = 100 / (1 + (e / e_ref))
    def _util(val, ref_scale):
        return 100.0 / (1.0 + (float(val) / float(ref_scale)))

    pts_pareto = {
        ck: (
            float(p1_by_ck[ck]["S8_Noise_Slew_Hover_10_30s_Ns"]),
            float(p1_by_ck[ck]["S9_MC_Hover_10_30s_P95_m"]),
        )
        for ck in CTRL_ORDER
    }
    pareto_flags = compute_pareto_2d(pts_pareto)

    def _sil_run_status(metrics):
        return (f"{metrics['Waypoint_Reached_count']}/4 WP, {metrics['Mission_Status']}, "
                f"{metrics['Mission_Completion_Time_s']:.1f} s")

    reasons = {
        "proposed_ff_lqri": (
            f"KANDIDAT UTAMA BERDASARKAN MIL: Unggul pada akurasi hovering arus/tether "
            f"(S3 SSE {float(p1_by_ck['proposed_ff_lqri']['S3_Sadeng_SSE_m'])*1000:.1f} mm, "
            f"S2 {float(p1_by_ck['proposed_ff_lqri']['S2_Tether_Hover_10_30s_m'])*100:.2f} cm, "
            f"MC Hover Mean {float(p1_by_ck['proposed_ff_lqri']['S9_MC_Hover_10_30s_Mean_m'])*100:.2f} cm), "
            f"meredam kopling pitch ekstrem S5 ({float(p2_s56_map[('S5', 'proposed_ff_lqri')]['Peak_Pitch_deg']):.2f}°), "
            f"halus terhadap derau sensor S8 ({float(p1_by_ck['proposed_ff_lqri']['S8_Noise_Slew_Hover_10_30s_Ns']):.2f} N/s), "
            f"dengan hasil uji SIL ({_sil_run_status(m_ff)}, "
            f"CTE={m_ff['Cross_Track_Error_RMSE_m']:.3f} m, Depth RMSE={m_ff['Depth_RMSE_m']:.3f} m)."
        ),
        "mb_pid": (
            f"CADANGAN UTAMA (Trade-Off Ketat): Sedikit lebih rapat pada lintasan kurva S6 "
            f"({float(p2_by_ck['mb_pid']['S6_Helix_3D_RMSE_m']):.3f} m vs {float(p2_by_ck['proposed_ff_lqri']['S6_Helix_3D_RMSE_m']):.3f} m) "
            f"& M1b ({float(p2_by_ck['mb_pid']['M1b_SurgeSadeng_Track_m']):.3f} m vs {float(p2_by_ck['proposed_ff_lqri']['M1b_SurgeSadeng_Track_m']):.3f} m), "
            f"tetapi terdominasi secara Pareto oleh Proposed FF+LQR-I karena galat hovering/tether S2 "
            f"{float(p1_by_ck['mb_pid']['S2_Tether_Hover_10_30s_m'])/float(p1_by_ck['proposed_ff_lqri']['S2_Tether_Hover_10_30s_m']):.1f}x lebih besar "
            f"({float(p1_by_ck['mb_pid']['S2_Tether_Hover_10_30s_m'])*100:.1f} cm vs {float(p1_by_ck['proposed_ff_lqri']['S2_Tether_Hover_10_30s_m'])*100:.2f} cm), "
            f"MC Hover P95 lebih lebar ({float(p1_by_ck['mb_pid']['S9_MC_Hover_10_30s_P95_m'])*100:.1f} cm vs "
            f"{float(p1_by_ck['proposed_ff_lqri']['S9_MC_Hover_10_30s_P95_m'])*100:.1f} cm), dan slew rate derau S8 "
            f"lebih kasar ({float(p1_by_ck['mb_pid']['S8_Noise_Slew_Hover_10_30s_Ns']):.2f} N/s vs "
            f"{float(p1_by_ck['proposed_ff_lqri']['S8_Noise_Slew_Hover_10_30s_Ns']):.2f} N/s)."
        ),
        "pid": (
            f"PEMBANDING DASAR (Baseline): Stabil dan bebas chattering ({float(p1_by_ck['pid']['S8_Noise_Slew_Hover_10_30s_Ns']):.2f} N/s), "
            f"namun tanpa kompensasi apung/model mengalami apung naik di air tenang, galat manuver ~3x lebih besar, "
            f"pitch S5 {float(p2_s56_map[('S5', 'pid')]['Peak_Pitch_deg']):.1f}°, dan di SIL 4-waypoint mencatat "
            f"{_sil_run_status(m_pid)}, CTE={m_pid['Cross_Track_Error_RMSE_m']:.3f} m."
        ),
        "lqri": (
            f"FONDASI UMPAN BALIK: Aksi integral MIMO menghapus SSE tunak ke ~0 mm dan sangat halus di S8 "
            f"({float(p1_by_ck['lqri']['S8_Noise_Slew_Hover_10_30s_Ns']):.2f} N/s), namun tanpa feedforward memiliki "
            f"transien MIL lebih lambat (OS Heave 15–16%; SIL {_sil_run_status(m_lqri)}, "
            f"CTE={m_lqri['Cross_Track_Error_RMSE_m']:.3f} m, Depth RMSE={m_lqri['Depth_RMSE_m']:.3f} m)."
        ),
        "smc": (
            f"DIELIMINASI UNTUK OPERASI RUTIN (Risiko Perangkat Keras): Akurasi matematis tertinggi di kondisi bersih, "
            f"tetapi mengamplifikasi derau sensor S8 menjadi chattering thruster ekstrem "
            f"{float(p1_by_ck['smc']['S8_Noise_Slew_Hover_10_30s_Ns']):.2f} N/s "
            f"({float(p1_by_ck['smc']['S8_Noise_Slew_Hover_10_30s_Ns'])/float(p1_by_ck['proposed_ff_lqri']['S8_Noise_Slew_Hover_10_30s_Ns']):.1f}x lebih kasar dari FF+LQR-I)."
        ),
        "lqr": (
            f"DIELIMINASI (Gagal Spesifikasi Arus): Sangat hemat gaya dan halus ({float(p1_by_ck['lqr']['S8_Noise_Slew_Hover_10_30s_Ns']):.2f} N/s), "
            f"tetapi tanpa aksi integral hanyut parah di arus Sadeng ({float(p1_by_ck['lqr']['H0b_PureSadeng_Hover_10_30s_m'])*100:.1f} cm), "
            f"tether S2 ({float(p1_by_ck['lqr']['S2_Tether_Hover_10_30s_m']):.2f} m), dan gagal Monte Carlo "
            f"(lulus hanya {float(p1_by_ck['lqr']['S9_MC_Lulus_pct']):.1f}%)."
        ),
    }

    sheet3_rows = []
    for r2 in sheet2_rows:
        ck = r2["Kontroler_ID"]
        s3_pit_hover = float(p1_det_map[("S3", ck)]["Hover_RMSE_Pitch_deg"])

        # Pilar 1: Hovering & Zero-Offset (H0b, S3 Hover, S3 SSE, S2 Tether)
        p1_score = float(np.mean([
            _util(r2["F1_H0b_SadengHover_m"], 0.025),
            _util(r2["F1_S3_SadengHover_m"], 0.040),
            _util(r2["F1_S3_SadengSSE_m"], 0.010),
            _util(r2["F1_S2_TetherHover_m"], 0.100),
        ]))

        # Pilar 2: Disturbance & Parameter Uncertainty Robustness (S7 SSE, MC Mean, MC P95, scaled by MC Pass %)
        p2_raw = float(np.mean([
            _util(r2["F1_S7_MismatchSSE_m"], 0.040),
            _util(r2["F1_S9_MC_HoverMean_m"], 0.060),
            _util(r2["F1_S9_MC_HoverP95_m"], 0.120),
        ]))
        p2_score = p2_raw * (r2["F1_S9_MC_Lulus_pct"] / 100.0)

        # Pilar 3: 6-DOF Maneuver Tracking (M1b, M2b, M3b, M4, S5, S6)
        p3_score = float(np.mean([
            _util(r2["F2_M1b_SurgeTrack_m"], 0.150),
            _util(r2["F2_M2b_HeaveTrack_m"], 0.120),
            _util(r2["F2_M3b_YawTrack_deg"], 1.200),
            _util(r2["F2_M4_CombinedTrack_m"], 0.180),
            _util(r2["F2_S5_Step6DOF_RMSE_m"], 0.200),
            _util(r2["F2_S6_Helix_RMSE_m"], 0.220),
        ]))

        # Pilar 4: Attitude Stability & Pitch Coupling Attenuation (S3 Pitch, M1b Peak Pitch, S5 Peak Pitch)
        p4_score = float(np.mean([
            _util(s3_pit_hover, 1.0),
            _util(r2["F2_M1b_PeakPitch_deg"], 5.0),
            _util(r2["F2_S5_PeakPitch_deg"], 12.0),
        ]))

        # Pilar 5: Actuator Smoothness & Hardware Safety (S8 Hover Slew quadratic penalty above 4 N/s + S6 Slew)
        s8_slew = r2["F1_S8_HoverSlew_Ns"]
        u_s8 = 100.0 / (1.0 + (s8_slew / 3.0) ** 2)
        u_s6 = _util(r2["F2_S6_Helix_Slew_Ns"], 3.0)
        p5_score = 0.70 * u_s8 + 0.30 * u_s6

        avg_5p = float(np.mean([p1_score, p2_score, p3_score, p4_score, p5_score]))

        sheet3_rows.append({
            "Kontroler_ID": ck,
            "Nama_Kontroler": r2["Nama_Kontroler"],
            "Skor_Pilar1_Hovering": round(p1_score, 2),
            "Skor_Pilar2_Robustness_MC": round(p2_score, 2),
            "Skor_Pilar3_Manuver_6DOF": round(p3_score, 2),
            "Skor_Pilar4_Attitude_Pitch": round(p4_score, 2),
            "Skor_Pilar5_Aktuator_Aman": round(p5_score, 2),
            "Skor_Rata2_5Pilar": round(avg_5p, 2),
            "Pareto_Optimal": "YA" if pareto_flags[ck] else "TIDAK",
            "Status_Kelayakan_Hardware": (
                "KANDIDAT UTAMA — PERLU UJI FISIK" if ck == "proposed_ff_lqri"
                else ("KANDIDAT CADANGAN" if ck in ("mb_pid", "lqri", "pid") else "TIDAK DIREKOMENDASIKAN")
            ),
            "Evaluasi_Objektif_dan_TradeOff": reasons[ck].strip(),
        })

    sheet3_rows.sort(key=lambda x: x["Skor_Rata2_5Pilar"], reverse=True)
    for rank_i, r in enumerate(sheet3_rows, start=1):
        r["Peringkat_5Pilar"] = rank_i
    # Reorder keys so Peringkat_5Pilar is first
    s3_ordered = []
    for r in sheet3_rows:
        d = {"Peringkat_5Pilar": r["Peringkat_5Pilar"]}
        for k, v in r.items():
            if k != "Peringkat_5Pilar":
                d[k] = v
        s3_ordered.append(d)
    sheet3_rows = s3_ordered

    # =========================================================================
    # SHEET 4: 4_Audit_Korelasi_MIL_vs_SIL
    # =========================================================================
    mil_s3_red = (
        1.0 - float(p1_by_ck["proposed_ff_lqri"]["S3_Sadeng_Hover_10_30s_m"]) /
        float(p1_by_ck["lqri"]["S3_Sadeng_Hover_10_30s_m"])
    ) * 100.0
    mil_m2b_red = (
        1.0 - float(p2_by_ck["proposed_ff_lqri"]["M2b_HeaveSadeng_Track_m"]) /
        float(p2_by_ck["lqri"]["M2b_HeaveSadeng_Track_m"])
    ) * 100.0

    sheet4_rows = [
        {
            "Aspek_Evaluasi": "1. Perbandingan LQR-I dan FF+LQR-I (Q/R spesifik per arsitektur)",
            " Lingkungan_MIL_Python_50Hz": (
                f"S3 Hover (10-30s) {_format_reduction(mil_s3_red)} ({p1_by_ck['lqri']['S3_Sadeng_Hover_10_30s_m']} -> "
                f"{p1_by_ck['proposed_ff_lqri']['S3_Sadeng_Hover_10_30s_m']} m); M2b Heave {_format_reduction(mil_m2b_red)}."
            ),
            "Lingkungan_SIL_ROS2_Gazebo_ArduSub": (
                f"4-Waypoint Cruise CTE {_format_reduction(red_cte_vs_lqri)} ({m_lqri['Cross_Track_Error_RMSE_m']} -> "
                f"{m_ff['Cross_Track_Error_RMSE_m']} m); Depth RMSE {_format_reduction(red_dep_vs_lqri)} ({m_lqri['Depth_RMSE_m']} -> {m_ff['Depth_RMSE_m']} m). "
                f"LQR-I: {_sil_run_status(m_lqri)}; FF+LQR-I: {_sil_run_status(m_ff)}. "
                "Jika misi tidak selesai, metrik hanya mewakili lintasan yang sempat ditempuh."
            ),
            "Rekomendasi_Implementasi_Fisik_Pixhawk": "Aktifkan suku g(eta_d) + M*nu_dot_d + D(nu_d)*nu_d di companion computer sebelum mengirim setpoint ke FCU.",
        },
        {
            "Aspek_Evaluasi": "2. Paritas Matriks Bobot Gain (Q, R) & Anti-Windup",
            " Lingkungan_MIL_Python_50Hz": "controller_config.yaml (frozen: true, Bryson's Rule + CARE, Tt = 1.0 s, Blind Current).",
            "Lingkungan_SIL_ROS2_Gazebo_ArduSub": "Kelas LQRIController dan ProposedFFLQRIController memakai konfigurasi MIL yang dibekukan. Admitansi, slew limit, dan jalur aktuasi SIL tetap berbeda dari MIL. Arus tidak dimasukkan ke feedforward.",
            "Rekomendasi_Implementasi_Fisik_Pixhawk": "Pertahankan gain CARE sebagai nilai awal kolam uji; siapkan faktor skala global 0.7–0.8x jika muncul latensi sensor nyata.",
        },
        {
            "Aspek_Evaluasi": "3. Frekuensi Loop & Latensi Komunikasi",
            " Lingkungan_MIL_Python_50Hz": "Deterministik sinkron 50.0 Hz (dt = 0.020 s tetap, integrasi RK4 tanpa jitter IPC).",
            "Lingkungan_SIL_ROS2_Gazebo_ArduSub": (
                f"Outer-loop ROS 2–MOOS bridge berjalan ~{m_ff['Bridge_Loop_Rate_Hz']:.1f} Hz (dt rata-rata {m_ff['Bridge_Mean_Latency_dt_ms']:.1f} ms); "
                "Inner-loop attitude ArduSub STABILIZE berjalan 400 Hz."
            ),
            "Rekomendasi_Implementasi_Fisik_Pixhawk": "Jalankan node kendali C++/Python di Raspberry Pi 4 / Jetson minimal 20–50 Hz via MAVLink2 Ethernet/UART baud 921600.",
        },
        {
            "Aspek_Evaluasi": "4. Konvensi Kerangka Koordinat",
            " Lingkungan_MIL_Python_50Hz": "Murni Fossen standar maritim: Inersia NED (North-East-Down) & Bodi FRD (Forward-Right-Down).",
            "Lingkungan_SIL_ROS2_Gazebo_ArduSub": "Gazebo/ROS 2 memakai ENU/FLU; ros2_moos_bridge.py melakukan transformasi eksak ENU/FLU <-> NED/FRD sebelum memanggil ctrl.compute().",
            "Rekomendasi_Implementasi_Fisik_Pixhawk": "Wajib verifikasi tanda roll, pitch, yaw, dan heave pada langkah komisioning darat sebelum arming di air.",
        },
        {
            "Aspek_Evaluasi": "5. Pemetaan Alokasi Propulsi 8 Thruster",
            " Lingkungan_MIL_Python_50Hz": "Moore-Penrose pseudoinverse langsung f = T^+ tau_cmd (8x T200, batas +-40 N, lag 0.05 s).",
            "Lingkungan_SIL_ROS2_Gazebo_ArduSub": "Wrench dipetakan lewat admitansi ke /cmd_vel dan dikonversi oleh base_controller. Control arbiter menimpa kanal heave dengan PID kedalaman bersama sebelum mixer ArduSub Vectored_6DOF. Depth RMSE mengukur stack gabungan, bukan efek langsung heave Fossen.",
            "Rekomendasi_Implementasi_Fisik_Pixhawk": "Gunakan frame ArduSub FRAME_CONFIG = 2 (Vectored_6DOF) pada Pixhawk/Navigator agar alokasi 8 motor identik dengan T^+.",
        },
        {
            "Aspek_Evaluasi": "6. Estimator State & Keterbatasan Observabilitas Sensor",
            " Lingkungan_MIL_Python_50Hz": "Audit SVD membuktikan tanpa USBL (hanya IMU+Bar30+DVL) observability turun ke Rank 10/12 (posisi x,y unobservable); dengan USBL pulih ke 12/12.",
            "Lingkungan_SIL_ROS2_Gazebo_ArduSub": (
                f"Posisi NavEKF3 dibandingkan dengan ground-truth Gazebo setelah satu translasi ENU tetap "
                f"berdasarkan sampel awal. RMSE 3D FF+LQR-I: {m_ff['Estimator_EKF_Pos_RMSE_m']} m; "
                "drift setelah titik awal tetap dihitung."
            ),
            "Rekomendasi_Implementasi_Fisik_Pixhawk": "Untuk misi waypoint Pantai Sadeng, DVL wajib dipasangkan dengan posisi absolut USBL (mis. WaterLinked UGPS) ke input EXTERNAL_VISION_POSITION_ESTIMATE.",
        },
    ]

    # =========================================================================
    # WRITE CSVs & 4-SHEET MASTER EXCEL WORKBOOK
    # =========================================================================
    def _save_csv(path, rows):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    _save_csv(os.path.join(SIL_DIR, "1_Validasi_SIL_4Waypoint.csv"), sheet1_rows)
    _save_csv(os.path.join(SIL_DIR, "2_Matriks_Lintas_Fase_6Ctrl.csv"), sheet2_rows)
    _save_csv(os.path.join(SIL_DIR, "3_Analisis_Pareto_dan_Skoring.csv"), sheet3_rows)
    _save_csv(os.path.join(SIL_DIR, "4_Audit_Korelasi_MIL_vs_SIL.csv"), sheet4_rows)

    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "1_Validasi_SIL_4Waypoint"
    ws2 = wb.create_sheet("2_Matriks_Lintas_Fase_6Ctrl")
    ws3 = wb.create_sheet("3_Analisis_Pareto_dan_Skoring")
    ws4 = wb.create_sheet("4_Audit_Korelasi_MIL_vs_SIL")

    for ws, rows, hl_col, hl_val in [
        (ws1, sheet1_rows, None, None),          # Strictly neutral — no row highlighting
        (ws2, sheet2_rows, None, None),          # Strictly neutral — no row highlighting
        (ws3, sheet3_rows, 2, "proposed_ff_lqri"),  # Soft sky-blue only on final synthesis sheet
        (ws4, sheet4_rows, None, None),          # Strictly neutral
    ]:
        headers = list(rows[0].keys())
        ws.append(headers)
        for r in rows:
            ws.append([r[h] for h in headers])
        style_neutral_sheet(ws, highlight_final_col=hl_col, highlight_target_val=hl_val)

    wb.save(OUT_XLSX)

    # =========================================================================
    # RENDER ALL 6 FINAL 300-DPI FIGURES (#FFFFFF)
    # =========================================================================
    figs = {
        "sil_01": os.path.join(FIG_DIR, "sil_01_4waypoint_xy_trajectory_sadeng.png"),
        "sil_02": os.path.join(FIG_DIR, "sil_02_depth_and_cte_timeseries.png"),
        "sil_03": os.path.join(FIG_DIR, "sil_03_attitude_and_control_sil.png"),
        "sil_04": os.path.join(FIG_DIR, "sil_04_mil_vs_sil_consistency.png"),
        "sil_05": os.path.join(FIG_DIR, "sil_05_pareto_front_accuracy_vs_smoothness.png"),
        "sil_06": os.path.join(FIG_DIR, "sil_06_final_synthesis_5pillars_6ctrl.png"),
    }

    plot_sil_01_xy_trajectory(sil_data, figs["sil_01"])
    plot_sil_02_depth_and_cte(sil_data, figs["sil_02"])
    plot_sil_03_attitude_and_control(sil_data, figs["sil_03"])
    plot_sil_04_mil_vs_sil_consistency(p1_by_ck, p2_by_ck, sil_data, figs["sil_04"])
    plot_sil_05_pareto_front(p1_by_ck, p2_by_ck, figs["sil_05"])
    plot_sil_06_final_synthesis_5pillars(sheet3_rows, figs["sil_06"])

    print("=" * 88)
    print("[OK] FASE 3 SINTESIS AKHIR & 6 GRAFIK 300 DPI BERHASIL DIBANGUN:")
    print(f"  - Master Workbook : {OUT_XLSX}")
    for k, fp in figs.items():
        print(f"  - Figure [{k}]  : {fp}")
    print("=" * 88)


if __name__ == "__main__":
    main()
