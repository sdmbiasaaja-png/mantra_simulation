#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
FASE 1 — EVALUASI KHUSUS HOVERING (STATION KEEPING) 6 KONTROLER 6-DOF
===============================================================================
Fokus Eksklusif pada Skenario Hovering (Tanpa S5 Step 6-DOF, Tanpa S6 Heliks,
Tanpa SIL 4-Waypoint), dengan Parameter Gain Terkunci (frozen: true) & Blind Current:

1. Konfirmasi Protokol S1, S2, S3, S4, S7, S8:
   Pada protokol standar, wahana mulai dari eta_0 = [0, 0, 0, 0, 0, 0] menuju
   titik hover eta_d = [2.0, 1.5, 2.5 m, 0, 0, 30 deg] selama t = 0.5..6.5 s
   (dive-to-hover).
2. Penambahan Skenario Baru H0_pure_hover (30 s, eta_0 = eta_d tepat di titik hover):
   - H0a_Calm   : Pure Hovering di Air Tenang (Vc = 0.0 m/s)
   - H0b_Sadeng : Pure Hovering di Arus Pantai Sadeng (Vc = 0.25 m/s, 45 deg NED)
3. Pemisahan Metrik Dua Jendela Waktu untuk Seluruh Variasi Hovering
   (H0a, H0b, S1, S2, S3, S4, S7, S8, dan S9 360-Run Monte Carlo):
   - Jendela 1 : Fase Transien (0 - 10 s)
   - Jendela 2 : Fase Steady-State Hovering (10 - 30 s)
4. Output Non-Destruktif (Tidak menimpa file benchmark lama):
   - ./control_benchmarks/data/hovering_phase1/*.csv
   - ./control_benchmarks/data/Rekap_Khusus_Hovering_6_Kontroler_MANTRA.xlsx
   - ./control_benchmarks/figures/hover_01..07_*.png (300 DPI, #FFFFFF)
===============================================================================
"""

import csv
import os
import sys
import time
import numpy as np
import yaml

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WS_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
if WS_DIR not in sys.path:
    sys.path.insert(0, WS_DIR)
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from control_benchmarks.benchmark_runner import BenchmarkRunner
from control_benchmarks.fossen_benchmark_plant import wrap_to_pi
from control_benchmarks.trajectory_generator import TrajectoryGenerator
from control_benchmarks.current_model import OceanCurrentModel
from control_benchmarks.run_s1_to_s9_full_6controllers import (
    CTRL_ORDER,
    CTRL_COLORS,
    CTRL_SHORT,
    CustomCurrentModel,
    build_perturbed_plant,
    execute_single_scenario_run,
)


OUT_DATA_DIR = os.path.join(BASE_DIR, "data", "hovering_phase1")
EXISTING_FULL_DIR = os.path.join(BASE_DIR, "data", "six_controllers_full")
OUT_XLSX = os.path.join(BASE_DIR, "data", "Rekap_Khusus_Hovering_6_Kontroler_MANTRA.xlsx")
OUT_FIG_DIR = os.path.join(BASE_DIR, "figures")


def load_logged_csv(csv_path: str) -> dict:
    """Load an existing BenchmarkLoggerCSV file into numpy arrays."""
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    t = np.array([float(r["timestamp"]) for r in rows], dtype=float)
    eta = np.array(
        [[float(r[k]) for k in ("eta_x", "eta_y", "eta_z", "eta_phi", "eta_theta", "eta_psi")] for r in rows],
        dtype=float,
    )
    ref_eta = np.array(
        [[float(r[k]) for k in ("ref_x", "ref_y", "ref_z", "ref_phi", "ref_theta", "ref_psi")] for r in rows],
        dtype=float,
    )
    thrusters = np.array(
        [[float(r[f"f{i}"]) for i in range(1, 9)] for r in rows],
        dtype=float,
    )
    sat_ratio = np.array([float(r["saturation_ratio"]) for r in rows], dtype=float)
    return {
        "time": t,
        "eta": eta,
        "ref_eta": ref_eta,
        "thrusters": thrusters,
        "saturation_ratio": sat_ratio,
    }


def compute_windowed_hover_metrics(log_data: dict, t_split: float = 10.0, t_hover_end: float = 30.0) -> dict:
    """
    Compute full, transient (0..t_split), and steady-state hovering (t_split..t_hover_end) metrics.
    """
    t = log_data["time"]
    eta = log_data["eta"]
    ref = log_data["ref_eta"]
    thr = log_data["thrusters"]
    sat = log_data["saturation_ratio"]
    dt = float(t[1] - t[0]) if len(t) > 1 else 0.02

    err_pos = ref[:, 0:3] - eta[:, 0:3]
    pos_err_3d = np.linalg.norm(err_pos, axis=1)

    err_roll_deg = np.rad2deg(wrap_to_pi(ref[:, 3] - eta[:, 3]))
    err_pitch_deg = np.rad2deg(wrap_to_pi(ref[:, 4] - eta[:, 4]))
    err_yaw_deg = np.rad2deg(wrap_to_pi(ref[:, 5] - eta[:, 5]))

    # Slew rate per timestep [N/s] across 8 thrusters
    d_thr = np.diff(thr, axis=0) / dt
    t_mid = t[1:]

    mask_trans = (t >= 0.0) & (t <= t_split + 1e-9)
    mask_hover = (t >= t_split - 1e-9) & (t <= t_hover_end + 1e-9)

    mask_slew_trans = (t_mid >= 0.0) & (t_mid <= t_split + 1e-9)
    mask_slew_hover = (t_mid >= t_split - 1e-9) & (t_mid <= t_hover_end + 1e-9)

    def _rmse(arr):
        return float(np.sqrt(np.mean(arr ** 2))) if len(arr) > 0 else 0.0

    # Final steady-state error (last 5 s of the 10-30 s hover window, i.e., 25-30 s)
    mask_final5 = (t >= max(t_split, t_hover_end - 5.0) - 1e-9) & (t <= t_hover_end + 1e-9)

    return {
        "rmse_full_3d_m": _rmse(pos_err_3d),
        "rmse_trans_0_10s_m": _rmse(pos_err_3d[mask_trans]),
        "rmse_hover_10_30s_m": _rmse(pos_err_3d[mask_hover]),
        "max_err_trans_0_10s_m": float(np.max(pos_err_3d[mask_trans])),
        "max_err_hover_10_30s_m": float(np.max(pos_err_3d[mask_hover])),
        "sse_final_25_30s_m": float(np.mean(pos_err_3d[mask_final5])),
        # Per-DOF steady-state hovering RMSE (10-30 s)
        "hover_rmse_x_m": _rmse(err_pos[mask_hover, 0]),
        "hover_rmse_y_m": _rmse(err_pos[mask_hover, 1]),
        "hover_rmse_z_m": _rmse(err_pos[mask_hover, 2]),
        "hover_rmse_roll_deg": _rmse(err_roll_deg[mask_hover]),
        "hover_rmse_pitch_deg": _rmse(err_pitch_deg[mask_hover]),
        "hover_rmse_yaw_deg": _rmse(err_yaw_deg[mask_hover]),
        # Per-DOF transient RMSE (0-10 s)
        "trans_rmse_z_m": _rmse(err_pos[mask_trans, 2]),
        "trans_rmse_yaw_deg": _rmse(err_yaw_deg[mask_trans]),
        # Actuator effort & smoothness split
        "rms_thrust_trans_N": _rmse(thr[mask_trans]),
        "rms_thrust_hover_N": _rmse(thr[mask_hover]),
        "peak_thrust_full_N": float(np.max(np.abs(thr))),
        "slew_rms_trans_0_10s_Ns": _rmse(d_thr[mask_slew_trans]),
        "slew_rms_hover_10_30s_Ns": _rmse(d_thr[mask_slew_hover]),
        "sat_pct_full": float(np.mean(sat) * 100.0),
    }


def plot_6dof_axes_comparison(
    log_by_ctrl: dict,
    title: str,
    subtitle: str,
    out_path: str,
    show_ref: bool = True,
    mark_10s_split: bool = True,
):
    """Plot clean 2x3 per-axis (x, y, z, roll, pitch, yaw) comparison on #FFFFFF."""
    fig, axes = plt.subplots(2, 3, figsize=(16.2, 8.6), dpi=300, sharex=True)
    fig.patch.set_facecolor("#FFFFFF")

    dof_specs = [
        (0, "Surge Position $x$ (m)", 1.0, "m"),
        (1, "Sway Position $y$ (m)", 1.0, "m"),
        (2, "Heave Depth $z$ (m) [NED Down+]", 1.0, "m"),
        (3, "Roll Angle $\\phi$ (deg)", 180.0 / np.pi, "deg"),
        (4, "Pitch Angle $\\theta$ (deg)", 180.0 / np.pi, "deg"),
        (5, "Yaw Heading $\\psi$ (deg)", 180.0 / np.pi, "deg"),
    ]

    sample_log = next(iter(log_by_ctrl.values()))
    t_ref = sample_log["time"]
    ref_eta = sample_log["ref_eta"]
    t_end = float(min(30.0, t_ref[-1]))

    for idx, (dof_i, label_txt, scale, _unit) in enumerate(dof_specs):
        ax = axes[idx // 3, idx % 3]
        ax.set_facecolor("#FFFFFF")
        mask_t = t_ref <= t_end + 1e-9

        if mark_10s_split:
            ax.axvspan(10.0, t_end, color="#F0FDF4", alpha=0.65, zorder=0)
            ax.axvline(10.0, color="#64748B", linestyle="--", linewidth=1.1, zorder=2)

        if show_ref:
            ax.plot(
                t_ref[mask_t],
                ref_eta[mask_t, dof_i] * scale,
                color="#0F172A",
                linestyle=":",
                linewidth=1.8,
                label="Target Ref" if idx == 0 else None,
                zorder=3,
            )

        for ck in CTRL_ORDER:
            lg = log_by_ctrl[ck]
            t_c = lg["time"]
            m_c = t_c <= t_end + 1e-9
            lw = 2.25 if ck == "proposed_ff_lqri" else 1.45
            zord = 6 if ck == "proposed_ff_lqri" else 4
            ax.plot(
                t_c[m_c],
                lg["eta"][m_c, dof_i] * scale,
                color=CTRL_COLORS[ck],
                linewidth=lw,
                label=CTRL_SHORT[ck] if idx == 0 else None,
                zorder=zord,
            )

        ax.set_title(label_txt, fontsize=10.2, fontweight="bold", color="#0F172A", pad=6)
        ax.grid(True, linestyle=":", linewidth=0.7, color="#CBD5E1")
        ax.set_xlim(0.0, t_end)

        # Prevent floating-point machine-epsilon (1e-15) auto-zoom artifacts on flat axes
        ymin, ymax = ax.get_ylim()
        min_span = 0.06 if _unit == "m" else 0.6
        if (ymax - ymin) < min_span:
            ymid = 0.5 * (ymin + ymax)
            ymin, ymax = ymid - 0.5 * min_span, ymid + 0.5 * min_span
            ax.set_ylim(ymin, ymax)

        if idx // 3 == 1:
            ax.set_xlabel("Time $t$ (s)", fontsize=9.5, color="#1E293B")
        if mark_10s_split and idx == 0:
            dy = max(1e-4, ymax - ymin)
            ax.set_ylim(ymin, ymax + 0.20 * dy)
            y_badge = ymax + 0.15 * dy
            ax.text(
                5.0, y_badge, "Transien (0–10 s)",
                ha="center", va="top", fontsize=7.8, color="#334155", fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.18", facecolor="#FFFFFF", edgecolor="#CBD5E1", alpha=0.94),
                zorder=8,
            )
            ax.text(
                20.0, y_badge, "Steady-State Hovering (10–30 s)",
                ha="center", va="top", fontsize=7.8, color="#166534", fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.18", facecolor="#FFFFFF", edgecolor="#86EFAC", alpha=0.94),
                zorder=8,
            )

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.suptitle(title, fontsize=13.5, fontweight="bold", color="#0F172A", y=0.985)
    fig.text(0.5, 0.945, subtitle, ha="center", va="center", fontsize=9.5, color="#475569")
    fig.legend(
        handles, labels,
        loc="upper center", bbox_to_anchor=(0.5, 0.918),
        ncol=7, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.8,
    )
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.875])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def plot_thrusters_t1_t8_comparison(
    log_by_ctrl: dict,
    title: str,
    subtitle: str,
    out_path: str,
    mark_10s_split: bool = True,
):
    """Plot clean 2x4 thruster forces T1-T8 (N) comparison across all 6 controllers on #FFFFFF."""
    fig, axes = plt.subplots(2, 4, figsize=(17.5, 7.8), dpi=300, sharex=True)
    fig.patch.set_facecolor("#FFFFFF")

    thr_labels = [
        "T1 — Front-Right Horiz (N)",
        "T2 — Front-Left Horiz (N)",
        "T3 — Rear-Right Horiz (N)",
        "T4 — Rear-Left Horiz (N)",
        "T5 — Front-Right Vert (N)",
        "T6 — Front-Left Vert (N)",
        "T7 — Rear-Right Vert (N)",
        "T8 — Rear-Left Vert (N)",
    ]

    sample_log = next(iter(log_by_ctrl.values()))
    t_end = float(min(30.0, sample_log["time"][-1]))

    for ti in range(8):
        ax = axes[ti // 4, ti % 4]
        ax.set_facecolor("#FFFFFF")

        if mark_10s_split:
            ax.axvspan(10.0, t_end, color="#F0FDF4", alpha=0.60, zorder=0)
            ax.axvline(10.0, color="#64748B", linestyle="--", linewidth=1.0, zorder=2)

        ax.axhline(0.0, color="#94A3B8", linestyle="-", linewidth=0.8, zorder=1)

        for ck in CTRL_ORDER:
            lg = log_by_ctrl[ck]
            t_c = lg["time"]
            m_c = t_c <= t_end + 1e-9
            lw = 2.05 if ck == "proposed_ff_lqri" else 1.25
            alpha = 0.98 if ck == "proposed_ff_lqri" else 0.85
            zord = 6 if ck == "proposed_ff_lqri" else 4
            ax.plot(
                t_c[m_c],
                lg["thrusters"][m_c, ti],
                color=CTRL_COLORS[ck],
                linewidth=lw,
                alpha=alpha,
                label=CTRL_SHORT[ck] if ti == 0 else None,
                zorder=zord,
            )

        ax.set_title(thr_labels[ti], fontsize=9.5, fontweight="bold", color="#0F172A", pad=5)
        ax.grid(True, linestyle=":", linewidth=0.65, color="#CBD5E1")
        ax.set_xlim(0.0, t_end)

        # Prevent floating-point 1e-15 N auto-zoom on idle horizontal thrusters in calm water
        ymin, ymax = ax.get_ylim()
        if (ymax - ymin) < 0.40:
            ymid = 0.5 * (ymin + ymax)
            ax.set_ylim(ymid - 0.25, ymid + 0.25)

        if ti // 4 == 1:
            ax.set_xlabel("Time $t$ (s)", fontsize=9.0, color="#1E293B")
        if ti % 4 == 0:
            ax.set_ylabel("Thrust Force (N)", fontsize=9.0, color="#1E293B")

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.suptitle(title, fontsize=13.2, fontweight="bold", color="#0F172A", y=0.985)
    fig.text(0.5, 0.944, subtitle, ha="center", va="center", fontsize=9.3, color="#475569")
    fig.legend(
        handles, labels,
        loc="upper center", bbox_to_anchor=(0.5, 0.916),
        ncol=6, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.8,
    )
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.875])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def plot_window_split_summary(detail_map: dict, out_path: str):
    """Plot side-by-side grouped bar chart comparing Transient (0-10s) vs Steady-State Hovering (10-30s)."""
    fig, axes = plt.subplots(1, 3, figsize=(16.8, 5.6), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")

    sc_keys = ["H0a", "H0b", "S1", "S2", "S3", "S4", "S7", "S8"]
    x = np.arange(len(sc_keys))
    width = 0.13

    # Panel 1: Transient 0-10s RMSE
    ax0 = axes[0]
    ax0.set_facecolor("#FFFFFF")
    for idx, ck in enumerate(CTRL_ORDER):
        vals = [detail_map[(sc, ck)]["rmse_trans_0_10s_m"] for sc in sc_keys]
        ax0.bar(x + (idx - 2.5) * width, vals, width, color=CTRL_COLORS[ck], label=CTRL_SHORT[ck], zorder=3)
    ax0.set_title("Fase Transien (0–10 s): 3D Position RMSE", fontsize=10.3, fontweight="bold", color="#0F172A")
    ax0.set_xticks(x)
    ax0.set_xticklabels(sc_keys, fontsize=8.8, fontweight="bold")
    ax0.set_ylabel("RMSE 3D (m)", fontsize=9.2)
    ax0.grid(True, axis="y", linestyle=":", color="#CBD5E1", zorder=0)

    # Panel 2: Steady-State Hovering 10-30s RMSE (log or capped linear for clarity)
    ax1 = axes[1]
    ax1.set_facecolor("#FFFFFF")
    for idx, ck in enumerate(CTRL_ORDER):
        vals = [detail_map[(sc, ck)]["rmse_hover_10_30s_m"] for sc in sc_keys]
        ax1.bar(x + (idx - 2.5) * width, vals, width, color=CTRL_COLORS[ck], label=CTRL_SHORT[ck], zorder=3)
    ax1.set_title("Fase Steady-State Hovering (10–30 s): 3D RMSE", fontsize=10.3, fontweight="bold", color="#166534")
    ax1.set_xticks(x)
    ax1.set_xticklabels(sc_keys, fontsize=8.8, fontweight="bold")
    ax1.set_ylabel("RMSE 3D (m) — Zoom <= 0.35 m", fontsize=9.2)
    ax1.set_ylim(0.0, 0.35)
    ax1.text(
        0.98, 0.95,
        "Catatan: Std LQR (12-St) tembus skala\npada S2 (1.89 m) & S7 (1.87 m)",
        transform=ax1.transAxes, ha="right", va="top",
        fontsize=7.6, color="#B91C1C",
        bbox=dict(boxstyle="round,pad=0.22", facecolor="#FEF2F2", edgecolor="#FECACA"),
    )
    ax1.grid(True, axis="y", linestyle=":", color="#CBD5E1", zorder=0)

    # Panel 3: Steady-State Hovering Slew Rate (10-30 s) on H0b, S3, S8
    ax2 = axes[2]
    ax2.set_facecolor("#FFFFFF")
    sc_slew = ["H0b", "S3", "S8"]
    x2 = np.arange(len(sc_slew))
    for idx, ck in enumerate(CTRL_ORDER):
        vals = [detail_map[(sc, ck)]["slew_rms_hover_10_30s_Ns"] for sc in sc_slew]
        ax2.bar(x2 + (idx - 2.5) * width, vals, width, color=CTRL_COLORS[ck], label=CTRL_SHORT[ck], zorder=3)
    ax2.set_title("Kehalusan Motor Saat Hover (10–30 s): RMS Slew Rate", fontsize=10.3, fontweight="bold", color="#0F172A")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(["H0b (Pure Sadeng)", "S3 (Dive Sadeng)", "S8 (Sadeng + Noise)"], fontsize=8.6, fontweight="bold")
    ax2.set_ylabel("RMS Thruster Slew Rate (N/s)", fontsize=9.2)
    ax2.grid(True, axis="y", linestyle=":", color="#CBD5E1", zorder=0)

    handles, labels = ax0.get_legend_handles_labels()
    fig.suptitle(
        "Pemisahan Performa Fase Transien (0–10 s) vs Fase Steady-State Hovering (10–30 s) — 6 Kontroler",
        fontsize=12.8, fontweight="bold", color="#0F172A", y=0.98,
    )
    fig.legend(
        handles, labels,
        loc="upper center", bbox_to_anchor=(0.5, 0.915),
        ncol=6, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.8,
    )
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.855])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def style_worksheet(ws, highlight_ctrl_col=None):
    """Apply clean engineering formatting to an openpyxl worksheet."""
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    champ_fill = PatternFill(start_color="E0F2FE", end_color="E0F2FE", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    ws.row_dimensions[1].height = 28

    for r_idx in range(2, ws.max_row + 1):
        row_cells = ws[r_idx]
        is_champ = False
        if highlight_ctrl_col is not None:
            val = str(row_cells[highlight_ctrl_col - 1].value or "")
            if "proposed_ff_lqri" in val or "Proposed Fossen FF" in val:
                is_champ = True

        for c_idx, cell in enumerate(row_cells, start=1):
            cell.border = border
            cell.font = Font(name="Calibri", size=9.5, bold=is_champ, color="0F172A")
            if is_champ:
                cell.fill = champ_fill
            elif r_idx % 2 == 1:
                cell.fill = zebra_fill
            if isinstance(cell.value, (int, float)):
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left" if c_idx <= 3 else "center", vertical="center")

    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max(len(str(c.value or "")) for c in col[: min(80, len(col))])
        ws.column_dimensions[col_letter].width = min(36, max(12, max_len + 3))
    ws.freeze_panes = "A2"


def main():
    t0_wall = time.time()
    os.makedirs(OUT_DATA_DIR, exist_ok=True)
    os.makedirs(OUT_FIG_DIR, exist_ok=True)

    protocol_path = os.path.join(BASE_DIR, "config", "experiment_protocol_s1_s9.yaml")
    with open(protocol_path, "r", encoding="utf-8") as f:
        protocol = yaml.safe_load(f)

    runner = BenchmarkRunner()
    assert runner.config["benchmark_metadata"]["frozen"] is True, "Controller config MUST remain frozen!"

    # =========================================================================
    # 1. CONFIRM S1, S2, S3, S4, S7, S8 INITIAL CONDITIONS & RUN H0_PURE_HOVER
    # =========================================================================
    hover_target = np.array([2.0, 1.5, 2.5, 0.0, 0.0, np.deg2rad(30.0)], dtype=float)
    pure_hover_traj = TrajectoryGenerator(
        mode="hover", t_start=0.0, duration=30.0, eta_init=hover_target, eta_target=hover_target
    )

    h0_scenarios = [
        ("H0a", "Pure Hovering in Calm Water (Start at Hover Target z=2.5m, Vc=0)", "C0"),
        ("H0b", "Pure Hovering under Arus Pantai Sadeng (Start at Hover Target z=2.5m, Vc=0.25m/s 45deg)", "C1"),
    ]

    logs_by_scenario = {}
    detail_rows = []
    detail_map = {}

    print("=" * 86)
    print("FASE 1 — MENJALANKAN SKENARIO BARU H0_PURE_HOVER (eta_0 = eta_d, z = 2.5 m, 30 s)")
    print("=" * 86)

    for sc_id, sc_desc, curr_code in h0_scenarios:
        logs_by_scenario[sc_id] = {}
        curr_model = OceanCurrentModel(scenario=curr_code)
        print(f"\n[{sc_id}] {sc_desc}")
        for ck in CTRL_ORDER:
            res = execute_single_scenario_run(
                runner=runner,
                ctrl_key=ck,
                scenario_id=sc_id,
                duration_s=30.0,
                eta_init=hover_target.copy(),
                traj_gen=pure_hover_traj,
                current_model=curr_model,
                save_csv_dir=OUT_DATA_DIR,
            )
            csv_p = os.path.join(OUT_DATA_DIR, f"{sc_id}_{ck}.csv")
            lg = load_logged_csv(csv_p)
            logs_by_scenario[sc_id][ck] = lg
            wm = compute_windowed_hover_metrics(lg, t_split=10.0, t_hover_end=30.0)
            detail_map[(sc_id, ck)] = wm
            print(
                f"  - {ck:16s} | Trans(0-10s)={wm['rmse_trans_0_10s_m']:.4f} m | "
                f"Hover(10-30s)={wm['rmse_hover_10_30s_m']:.4f} m | "
                f"SSE(25-30s)={wm['sse_final_25_30s_m']:.4f} m | "
                f"Slew_Hover={wm['slew_rms_hover_10_30s_Ns']:.3f} N/s"
            )
            detail_rows.append({
                "Skenario": sc_id,
                "Tipe_Awal": "Pure Hover (eta_0 = eta_d)",
                "Deskripsi_Skenario": sc_desc,
                "Kontroler_ID": ck,
                "Nama_Kontroler": runner.CONTROLLER_NAMES[ck],
                "RMSE_Full_3D_m": round(wm["rmse_full_3d_m"], 4),
                "RMSE_Transien_0_10s_m": round(wm["rmse_trans_0_10s_m"], 4),
                "RMSE_SteadyHover_10_30s_m": round(wm["rmse_hover_10_30s_m"], 4),
                "SSE_Akhir_25_30s_m": round(wm["sse_final_25_30s_m"], 4),
                "Max_Drift_Hover_10_30s_m": round(wm["max_err_hover_10_30s_m"], 4),
                "Hover_RMSE_x_m": round(wm["hover_rmse_x_m"], 4),
                "Hover_RMSE_y_m": round(wm["hover_rmse_y_m"], 4),
                "Hover_RMSE_z_m": round(wm["hover_rmse_z_m"], 4),
                "Hover_RMSE_Roll_deg": round(wm["hover_rmse_roll_deg"], 3),
                "Hover_RMSE_Pitch_deg": round(wm["hover_rmse_pitch_deg"], 3),
                "Hover_RMSE_Yaw_deg": round(wm["hover_rmse_yaw_deg"], 3),
                "RMS_Thrust_Hover_10_30s_N": round(wm["rms_thrust_hover_N"], 3),
                "Peak_Thrust_Full_N": round(wm["peak_thrust_full_N"], 3),
                "Slew_Transien_0_10s_Ns": round(wm["slew_rms_trans_0_10s_Ns"], 3),
                "Slew_SteadyHover_10_30s_Ns": round(wm["slew_rms_hover_10_30s_Ns"], 3),
                "Saturasi_pct": round(wm["sat_pct_full"], 2),
            })

    # =========================================================================
    # 2. EVALUATE EXISTING HOVERING SCENARIOS (S1, S2, S3, S4, S7, S8) SPLIT 0-10s & 10-30s
    # =========================================================================
    existing_hover_ids = ["S1", "S2", "S3", "S4", "S7", "S8"]
    print("\n" + "=" * 86)
    print("MEMISAHKAN JENDELA TRANSIEN (0-10 s) VS STEADY-STATE HOVERING (10-30 s) PADA S1..S8")
    print("=" * 86)

    for sc_id in existing_hover_ids:
        sc_cfg = protocol["scenarios"][sc_id]
        sc_desc = sc_cfg["title"]
        eta0_cfg = sc_cfg["initial_condition"]["eta_0"]
        logs_by_scenario[sc_id] = {}
        print(f"\n[{sc_id}] {sc_desc} (eta_0={eta0_cfg} -> Dive-to-Hover)")
        for ck in CTRL_ORDER:
            csv_p = os.path.join(EXISTING_FULL_DIR, f"{sc_id}_{ck}.csv")
            lg = load_logged_csv(csv_p)
            logs_by_scenario[sc_id][ck] = lg
            wm = compute_windowed_hover_metrics(lg, t_split=10.0, t_hover_end=30.0)
            detail_map[(sc_id, ck)] = wm
            print(
                f"  - {ck:16s} | Full={wm['rmse_full_3d_m']:.4f} m | "
                f"Trans(0-10s)={wm['rmse_trans_0_10s_m']:.4f} m | "
                f"Hover(10-30s)={wm['rmse_hover_10_30s_m']:.4f} m | "
                f"SSE={wm['sse_final_25_30s_m']:.4f} m | "
                f"Slew_Hover={wm['slew_rms_hover_10_30s_Ns']:.3f} N/s"
            )
            detail_rows.append({
                "Skenario": sc_id,
                "Tipe_Awal": "Dive-to-Hover (z: 0 -> 2.5m)",
                "Deskripsi_Skenario": sc_desc,
                "Kontroler_ID": ck,
                "Nama_Kontroler": runner.CONTROLLER_NAMES[ck],
                "RMSE_Full_3D_m": round(wm["rmse_full_3d_m"], 4),
                "RMSE_Transien_0_10s_m": round(wm["rmse_trans_0_10s_m"], 4),
                "RMSE_SteadyHover_10_30s_m": round(wm["rmse_hover_10_30s_m"], 4),
                "SSE_Akhir_25_30s_m": round(wm["sse_final_25_30s_m"], 4),
                "Max_Drift_Hover_10_30s_m": round(wm["max_err_hover_10_30s_m"], 4),
                "Hover_RMSE_x_m": round(wm["hover_rmse_x_m"], 4),
                "Hover_RMSE_y_m": round(wm["hover_rmse_y_m"], 4),
                "Hover_RMSE_z_m": round(wm["hover_rmse_z_m"], 4),
                "Hover_RMSE_Roll_deg": round(wm["hover_rmse_roll_deg"], 3),
                "Hover_RMSE_Pitch_deg": round(wm["hover_rmse_pitch_deg"], 3),
                "Hover_RMSE_Yaw_deg": round(wm["hover_rmse_yaw_deg"], 3),
                "RMS_Thrust_Hover_10_30s_N": round(wm["rms_thrust_hover_N"], 3),
                "Peak_Thrust_Full_N": round(wm["peak_thrust_full_N"], 3),
                "Slew_Transien_0_10s_Ns": round(wm["slew_rms_trans_0_10s_Ns"], 3),
                "Slew_SteadyHover_10_30s_Ns": round(wm["slew_rms_hover_10_30s_Ns"], 3),
                "Saturasi_pct": round(wm["sat_pct_full"], 2),
            })

    # =========================================================================
    # 3. S9 PAIRED MONTE CARLO (360 RUNS = 60 x 6) EXTENDED TO 30s FOR EXACT 0-10s & 10-30s WINDOWS
    #    (Because ODE integration is causal, 0-20s slice remains 100% identical to S9 protocol!)
    # =========================================================================
    sc9 = protocol["scenarios"]["S9"]
    n_runs = int(sc9["runs_per_controller"])
    rr = sc9["randomization_ranges"]
    seed_base = int(rr["random_seed_base"])

    print("\n" + "=" * 86)
    print(f"[S9 HOVER SPLIT] MENJALANKAN {n_runs}x6 = 360 RUN MONTE CARLO (0-10 s vs 10-30 s)")
    print("=" * 86)

    mc_split_rows = []
    mc_agg = {
        ck: {
            "rmse_0_20": [],
            "trans_0_10": [],
            "hover_10_30": [],
            "sse_25_30": [],
            "slew_hover_10_30": [],
            "pass_hover": 0,
        }
        for ck in CTRL_ORDER
    }

    eta0_mc = np.zeros(6, dtype=float)
    for run_idx in range(n_runs):
        rng_case = np.random.default_rng(seed_base + run_idx)
        vc_mag = float(rng_case.uniform(rr["current_velocity_m_s"][0], rr["current_velocity_m_s"][1]))
        vc_dir = float(rng_case.uniform(rr["current_direction_deg"][0], rr["current_direction_deg"][1]))
        m_var = float(rng_case.uniform(rr["mass_variation_pct"][0], rr["mass_variation_pct"][1]))
        d_var = float(rng_case.uniform(rr["damping_variation_pct"][0], rr["damping_variation_pct"][1]))
        jitter = rng_case.uniform(rr["target_jitter_m"][0], rr["target_jitter_m"][1], 3)

        target_mc = hover_target.copy()
        target_mc[0:3] += jitter

        mc_plant = build_perturbed_plant(
            dt=runner.dt, mass_pct=m_var, added_mass_pct=m_var, lin_damp_pct=d_var, nl_damp_pct=d_var
        )
        mc_curr = CustomCurrentModel(scenario="CUSTOM", v_mag=vc_mag, dir_deg=vc_dir)
        mc_traj = TrajectoryGenerator(
            mode="smooth_step", t_start=0.5, duration=6.0, eta_init=eta0_mc, eta_target=target_mc
        )
        mc_noise = {
            "position_sigma_m": 0.005,
            "attitude_sigma_rad": 0.002,
            "velocity_sigma_m_s": 0.003,
            "angular_velocity_sigma_rad_s": 0.0005,
            "random_seed": seed_base + 5000 + run_idx,
        }

        for ck in CTRL_ORDER:
            # Run for 30.0 s; capture logger arrays directly via temporary run
            dt = runner.dt
            n_int = int(round(30.0 / dt))
            t_arr = np.linspace(0.0, 30.0, n_int + 1)

            ctrl = runner.instantiate_controller(ck)
            ctrl.reset()
            runner.actuator.reset()
            rng = np.random.default_rng(mc_noise["random_seed"])

            eta = eta0_mc.copy()
            nu = np.zeros(6, dtype=float)
            eta_hist = np.zeros((n_int + 1, 6), dtype=float)
            ref_hist = np.zeros((n_int + 1, 6), dtype=float)
            thr_hist = np.zeros((n_int + 1, 8), dtype=float)
            sat_hist = np.zeros(n_int + 1, dtype=float)

            for si in range(n_int + 1):
                tc = t_arr[si]
                eta_d, nu_d, nu_dot_d = mc_traj.get_reference(tc, runner.plant)
                eta_m = eta.copy()
                nu_m = nu.copy()
                eta_m[0:3] += rng.normal(0.0, mc_noise["position_sigma_m"], 3)
                eta_m[3:6] += rng.normal(0.0, mc_noise["attitude_sigma_rad"], 3)
                eta_m[5] = wrap_to_pi(eta_m[5])
                nu_m[0:3] += rng.normal(0.0, mc_noise["velocity_sigma_m_s"], 3)
                nu_m[3:6] += rng.normal(0.0, mc_noise["angular_velocity_sigma_rad_s"], 3)

                tau_cmd, _, _ = ctrl.compute(eta_d, nu_d, nu_dot_d, eta_m, nu_m, runner.plant, current_ned=None)
                f_cmd = runner.allocator.allocate(tau_cmd)
                f_act, _, is_sat = runner.actuator.step(f_cmd)
                tau_act = runner.allocator.reconstruct_wrench(f_act)
                ctrl.update_anti_windup(tau_act, tau_cmd)

                eta_hist[si] = eta
                ref_hist[si] = eta_d
                thr_hist[si] = f_act
                sat_hist[si] = float(np.mean(is_sat))

                if si < n_int:
                    eta, nu = mc_plant.step_rk4(eta=eta, nu=nu, tau=tau_act, dt=dt, ocean_current_model=mc_curr, t=tc)

            lg_mc = {
                "time": t_arr,
                "eta": eta_hist,
                "ref_eta": ref_hist,
                "thrusters": thr_hist,
                "saturation_ratio": sat_hist,
            }
            wm_mc = compute_windowed_hover_metrics(lg_mc, t_split=10.0, t_hover_end=30.0)
            pos_err_20s = np.linalg.norm(ref_hist[:1001, 0:3] - eta_hist[:1001, 0:3], axis=1)
            rmse_0_20s = float(np.sqrt(np.mean(pos_err_20s ** 2)))

            passed = int((wm_mc["sse_final_25_30s_m"] < 0.35) and (wm_mc["slew_rms_hover_10_30s_Ns"] < 100.0))

            mc_agg[ck]["rmse_0_20"].append(rmse_0_20s)
            mc_agg[ck]["trans_0_10"].append(wm_mc["rmse_trans_0_10s_m"])
            mc_agg[ck]["hover_10_30"].append(wm_mc["rmse_hover_10_30s_m"])
            mc_agg[ck]["sse_25_30"].append(wm_mc["sse_final_25_30s_m"])
            mc_agg[ck]["slew_hover_10_30"].append(wm_mc["slew_rms_hover_10_30s_Ns"])
            mc_agg[ck]["pass_hover"] += passed

            mc_split_rows.append({
                "run_id": run_idx + 1,
                "Kontroler_ID": ck,
                "Nama_Kontroler": runner.CONTROLLER_NAMES[ck],
                "Vc_m_s": round(vc_mag, 4),
                "Vc_Arah_deg": round(vc_dir, 2),
                "Variasi_Massa_pct": round(m_var, 2),
                "Variasi_Redaman_pct": round(d_var, 2),
                "RMSE_Protokol_0_20s_m": round(rmse_0_20s, 5),
                "RMSE_Transien_0_10s_m": round(wm_mc["rmse_trans_0_10s_m"], 5),
                "RMSE_SteadyHover_10_30s_m": round(wm_mc["rmse_hover_10_30s_m"], 5),
                "SSE_Akhir_25_30s_m": round(wm_mc["sse_final_25_30s_m"], 5),
                "Slew_SteadyHover_10_30s_Ns": round(wm_mc["slew_rms_hover_10_30s_Ns"], 3),
                "Lulus_Hover_Aman": passed,
            })

    mc_summary_rows = []
    for ck in CTRL_ORDER:
        a = mc_agg[ck]
        t_arr = np.array(a["trans_0_10"])
        h_arr = np.array(a["hover_10_30"])
        s_arr = np.array(a["sse_25_30"])
        sl_arr = np.array(a["slew_hover_10_30"])
        r20_arr = np.array(a["rmse_0_20"])
        row_mc = {
            "Kontroler_ID": ck,
            "Nama_Kontroler": runner.CONTROLLER_NAMES[ck],
            "MC_Mean_Transien_0_10s_m": round(float(np.mean(t_arr)), 4),
            "MC_Mean_SteadyHover_10_30s_m": round(float(np.mean(h_arr)), 4),
            "MC_Std_SteadyHover_10_30s_m": round(float(np.std(h_arr)), 4),
            "MC_P95_SteadyHover_10_30s_m": round(float(np.percentile(h_arr, 95)), 4),
            "MC_Mean_SSE_25_30s_m": round(float(np.mean(s_arr)), 4),
            "MC_Mean_Protokol_0_20s_m": round(float(np.mean(r20_arr)), 4),
            "MC_Mean_Slew_Hover_10_30s_Ns": round(float(np.mean(sl_arr)), 3),
            "MC_Lulus_Hover_Aman_pct": round(a["pass_hover"] / float(n_runs) * 100.0, 1),
        }
        mc_summary_rows.append(row_mc)
        print(
            f"  - {ck:16s} | Trans(0-10s)={row_mc['MC_Mean_Transien_0_10s_m']:.4f} m | "
            f"SteadyHover(10-30s)={row_mc['MC_Mean_SteadyHover_10_30s_m']:.4f} +- {row_mc['MC_Std_SteadyHover_10_30s_m']:.4f} m "
            f"(P95={row_mc['MC_P95_SteadyHover_10_30s_m']:.4f} m) | Lulus={row_mc['MC_Lulus_Hover_Aman_pct']:.1f}%"
        )

    # =========================================================================
    # 4. BUILD EXECUTIVE HOVERING SUMMARY TABLE (6 CONTROLLERS)
    # =========================================================================
    exec_rows = []
    mc_by_ck = {r["Kontroler_ID"]: r for r in mc_summary_rows}
    for ck in CTRL_ORDER:
        m_mc = mc_by_ck[ck]
        exec_rows.append({
            "Kontroler_ID": ck,
            "Nama_Kontroler": runner.CONTROLLER_NAMES[ck],
            "H0a_PureCalm_Hover_10_30s_m": round(detail_map[("H0a", ck)]["rmse_hover_10_30s_m"], 4),
            "H0b_PureSadeng_Trans_0_10s_m": round(detail_map[("H0b", ck)]["rmse_trans_0_10s_m"], 4),
            "H0b_PureSadeng_Hover_10_30s_m": round(detail_map[("H0b", ck)]["rmse_hover_10_30s_m"], 4),
            "S1_Calm_Trans_0_10s_m": round(detail_map[("S1", ck)]["rmse_trans_0_10s_m"], 4),
            "S1_Calm_Hover_10_30s_m": round(detail_map[("S1", ck)]["rmse_hover_10_30s_m"], 4),
            "S2_Tether_Hover_10_30s_m": round(detail_map[("S2", ck)]["rmse_hover_10_30s_m"], 4),
            "S3_Sadeng_Trans_0_10s_m": round(detail_map[("S3", ck)]["rmse_trans_0_10s_m"], 4),
            "S3_Sadeng_Hover_10_30s_m": round(detail_map[("S3", ck)]["rmse_hover_10_30s_m"], 4),
            "S3_Sadeng_SSE_m": round(detail_map[("S3", ck)]["sse_final_25_30s_m"], 4),
            "S4_Gelombang_Hover_10_30s_m": round(detail_map[("S4", ck)]["rmse_hover_10_30s_m"], 4),
            "S7_Mismatch_Hover_10_30s_m": round(detail_map[("S7", ck)]["rmse_hover_10_30s_m"], 4),
            "S8_Noise_Hover_10_30s_m": round(detail_map[("S8", ck)]["rmse_hover_10_30s_m"], 4),
            "S8_Noise_Slew_Hover_10_30s_Ns": round(detail_map[("S8", ck)]["slew_rms_hover_10_30s_Ns"], 3),
            "S9_MC_Hover_10_30s_Mean_m": m_mc["MC_Mean_SteadyHover_10_30s_m"],
            "S9_MC_Hover_10_30s_P95_m": m_mc["MC_P95_SteadyHover_10_30s_m"],
            "S9_MC_Lulus_pct": m_mc["MC_Lulus_Hover_Aman_pct"],
        })

    # =========================================================================
    # 5. SAVE DEDICATED HOVERING CSVs & FORMATTED EXCEL WORKBOOK
    # =========================================================================
    def _write_csv(path, rows):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    csv_exec = os.path.join(OUT_DATA_DIR, "Rekap_Utama_Hovering_6Kontroler.csv")
    csv_detail = os.path.join(OUT_DATA_DIR, "Log_Detail_Variasi_Hovering_H0_S8.csv")
    csv_mc_sum = os.path.join(OUT_DATA_DIR, "Rekap_MonteCarlo_S9_Hovering_6Kontroler.csv")
    csv_mc_all = os.path.join(OUT_DATA_DIR, "MonteCarlo_S9_360Run_Hovering_Split.csv")

    _write_csv(csv_exec, exec_rows)
    _write_csv(csv_detail, detail_rows)
    _write_csv(csv_mc_sum, mc_summary_rows)
    _write_csv(csv_mc_all, mc_split_rows)

    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "1_Ringkasan_Hovering_6Ctrl"
    ws2 = wb.create_sheet("2_Detail_H0_S1_S2_S3_S4_S7_S8")
    ws3 = wb.create_sheet("3_Rekap_MonteCarlo_S9_Hover")
    ws4 = wb.create_sheet("4_Log_360Run_MC_Split")

    for ws, rows, hl_col in [
        (ws1, exec_rows, 1),
        (ws2, detail_rows, 4),
        (ws3, mc_summary_rows, 1),
        (ws4, mc_split_rows, 2),
    ]:
        headers = list(rows[0].keys())
        ws.append(headers)
        for r in rows:
            ws.append([r[h] for h in headers])
        style_worksheet(ws, highlight_ctrl_col=hl_col)

    wb.save(OUT_XLSX)

    # =========================================================================
    # 6. GENERATE 300-DPI PER-AXIS (x, y, z, roll, pitch, yaw) & T1-T8 FIGURES
    # =========================================================================
    fig_paths = {
        "h0a_axes": os.path.join(OUT_FIG_DIR, "hover_01_H0a_pure_calm_6dof_axes.png"),
        "h0a_thr":  os.path.join(OUT_FIG_DIR, "hover_02_H0a_pure_calm_thrusters_T1_T8.png"),
        "h0b_axes": os.path.join(OUT_FIG_DIR, "hover_03_H0b_pure_sadeng_6dof_axes.png"),
        "h0b_thr":  os.path.join(OUT_FIG_DIR, "hover_04_H0b_pure_sadeng_thrusters_T1_T8.png"),
        "s3_axes":  os.path.join(OUT_FIG_DIR, "hover_05_S3_dive_hover_sadeng_6dof_axes.png"),
        "s3_thr":   os.path.join(OUT_FIG_DIR, "hover_06_S3_dive_hover_sadeng_thrusters_T1_T8.png"),
        "split":    os.path.join(OUT_FIG_DIR, "hover_07_transient_vs_steadystate_summary.png"),
    }

    plot_6dof_axes_comparison(
        logs_by_scenario["H0a"],
        title="H0a — Pure Hovering di Air Tenang (Start Tepat di Titik Hover z = 2.5 m, Vc = 0.0 m/s)",
        subtitle="Murni Respons Menahan Gaya Apung +2.0 N dari t = 0 Tanpa Transien Menyelam  •  Gain Frozen & Blind Current",
        out_path=fig_paths["h0a_axes"],
    )
    plot_thrusters_t1_t8_comparison(
        logs_by_scenario["H0a"],
        title="H0a — Gaya 8 Thruster T1–T8 pada Pure Hovering Air Tenang (Vc = 0.0 m/s)",
        subtitle="T1–T4: Vectored Horizontal (Surge/Sway/Yaw)  •  T5–T8: Vertikal (Menahan Gaya Apung +2.0 N -> ±0.5 N/motor)",
        out_path=fig_paths["h0a_thr"],
    )
    plot_6dof_axes_comparison(
        logs_by_scenario["H0b"],
        title="H0b — Pure Hovering di Arus Pantai Sadeng (Start di Titik Hover z = 2.5 m, Vc = 0.25 m/s 45° NED)",
        subtitle="Murni Hanyutan Awal & Pemulihan Posisi Melawan Arus Sadeng Tanpa Tercampur Fase Menyelam",
        out_path=fig_paths["h0b_axes"],
    )
    plot_thrusters_t1_t8_comparison(
        logs_by_scenario["H0b"],
        title="H0b — Gaya 8 Thruster T1–T8 pada Pure Hovering Arus Pantai Sadeng (Vc = 0.25 m/s 45° NED)",
        subtitle="Perbandingan Distribusi Gaya T1–T4 (Lawan Arus Horizontal) & T5–T8 (Kunci Kedalaman & Roll/Pitch)",
        out_path=fig_paths["h0b_thr"],
    )
    plot_6dof_axes_comparison(
        logs_by_scenario["S3"],
        title="S3 — Dive-to-Hover di Arus Pantai Sadeng (z: 0 -> 2.5 m, Vc = 0.25 m/s 45° NED)",
        subtitle="Pemisahan Tegas Fase Transien Menyelam (0–10 s) vs Fase Steady-State Hovering (10–30 s)",
        out_path=fig_paths["s3_axes"],
    )
    plot_thrusters_t1_t8_comparison(
        logs_by_scenario["S3"],
        title="S3 — Gaya 8 Thruster T1–T8 pada Dive-to-Hover Arus Pantai Sadeng (0–10 s Transien vs 10–30 s Hover)",
        subtitle="Amati Puncak Akselerasi Quintic (0.5–6.5 s) dan Ketenangan Gaya Tunak Thruster pada Jendela 10–30 s",
        out_path=fig_paths["s3_thr"],
    )
    plot_window_split_summary(detail_map, fig_paths["split"])

    elapsed = time.time() - t0_wall
    print("\n" + "=" * 86)
    print(f"[SELESAI {elapsed:.1f} s] SELURUH OUTPUT KHUSUS FASE 1 HOVERING TERSIMPAN:")
    print(f"  - Excel Utama : {OUT_XLSX}")
    print(f"  - CSV Rekap   : {csv_exec}")
    print(f"  - CSV Detail  : {csv_detail}")
    print(f"  - CSV MC Sum  : {csv_mc_sum}")
    for k, fp in fig_paths.items():
        print(f"  - Figure [{k:8s}]: {fp}")
    print("=" * 86)


if __name__ == "__main__":
    main()
