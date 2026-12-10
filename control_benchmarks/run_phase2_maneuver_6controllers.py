#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
FASE 2 — EVALUASI GERAKAN DASAR PER SUMBU & MANUVER LINTASAN 6-DOF (MIL ONLY)
===============================================================================
Protokol Ketat:
1. Non-Destruktif: TIDAK mengubah berkas Fase 1 (`hovering_phase1/` & Excel Fase 1)
   maupun berkas benchmark utama (`Rekap_Uji_6_Kontroler_MANTRA.xlsx`).
2. Konsistensi Gain & Keadilan: Menggunakan `controller_config.yaml` yang sama
   persis (`frozen: true`, `current_ned = None` / blind current).
3. Murni MIL 6 Kontroler (`pid`, `lqr`, `lqri`, `smc`, `mb_pid`, `proposed_ff_lqri`):
   - Kelompok A (Gerakan Dasar Terisolasi & Terpadu dari Hover Stabil):
       * M1a (Surge Air Tenang) & M1b (Surge Arus Sadeng): x 0->3m (t=1..7s, T=20s)
       * M2a (Heave Air Tenang) & M2b (Heave Arus Sadeng): z 1->3m (t=1..6s, T=20s)
       * M3a (Yaw Air Tenang)   & M3b (Yaw Arus Sadeng)  : psi 0->90deg (t=1..6s, T=20s)
       * M4_Combined (4-DOF Terpadu Arus Sadeng): dx=+3m, dy=+1.5m, dz=+1.5m (1->2.5m),
         dpsi=+60deg (t=1..9s, T=25s)
   - Kelompok B (Penghubung Protokol Standar + Verifikasi Silang 0.0000 m):
       * S5 (6-DOF Simultaneous Step, T=30s)
       * S6 (3D Helical Trajectory, T=40s)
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
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401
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
    HelicalTrajectoryGenerator,
    execute_single_scenario_run,
)


OUT_DATA_DIR = os.path.join(BASE_DIR, "data", "maneuver_phase2")
OUT_XLSX = os.path.join(BASE_DIR, "data", "Rekap_Khusus_Manuver_6_Kontroler_MANTRA.xlsx")
REF_XLSX = os.path.join(BASE_DIR, "data", "Rekap_Uji_6_Kontroler_MANTRA.xlsx")
OUT_FIG_DIR = os.path.join(BASE_DIR, "figures")


def load_logged_csv_full(csv_path: str) -> dict:
    """Load full time-series arrays including tau_act from BenchmarkLoggerCSV."""
    with open(csv_path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    t = np.array([float(r["timestamp"]) for r in rows], dtype=float)
    eta = np.array(
        [[float(r[k]) for k in ("eta_x", "eta_y", "eta_z", "eta_phi", "eta_theta", "eta_psi")] for r in rows],
        dtype=float,
    )
    ref_eta = np.array(
        [[float(r[k]) for k in ("ref_x", "ref_y", "ref_z", "ref_phi", "ref_theta", "ref_psi")] for r in rows],
        dtype=float,
    )
    nu = np.array(
        [[float(r[k]) for k in ("nu_u", "nu_v", "nu_w", "nu_p", "nu_q", "nu_r")] for r in rows],
        dtype=float,
    )
    tau_act = np.array(
        [[float(r[k]) for k in ("tau_act_X", "tau_act_Y", "tau_act_Z", "tau_act_K", "tau_act_M", "tau_act_N")] for r in rows],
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
        "nu": nu,
        "tau_act": tau_act,
        "thrusters": thrusters,
        "saturation_ratio": sat_ratio,
    }


def _rmse(arr: np.ndarray) -> float:
    return float(np.sqrt(np.mean(arr ** 2))) if len(arr) > 0 else 0.0


def evaluate_basic_maneuver_metrics(
    lg: dict,
    maneuver_type: str,
    t_track_start: float,
    t_track_end: float,
) -> dict:
    """
    Compute standardized metrics for M1 (surge), M2 (heave), M3 (yaw), and M4 (combined 4-DOF).
    """
    t = lg["time"]
    eta = lg["eta"]
    ref = lg["ref_eta"]
    thr = lg["thrusters"]
    tau_act = lg["tau_act"]
    sat = lg["saturation_ratio"]
    dt = float(t[1] - t[0]) if len(t) > 1 else 0.02
    t_end = float(t[-1])

    err_pos = ref[:, 0:3] - eta[:, 0:3]
    err_3d = np.linalg.norm(err_pos, axis=1)
    err_roll_deg = np.rad2deg(wrap_to_pi(ref[:, 3] - eta[:, 3]))
    err_pitch_deg = np.rad2deg(wrap_to_pi(ref[:, 4] - eta[:, 4]))
    err_yaw_deg = np.rad2deg(wrap_to_pi(ref[:, 5] - eta[:, 5]))

    pitch_actual_deg = np.rad2deg(eta[:, 4])
    roll_actual_deg = np.rad2deg(eta[:, 3])

    mask_track = (t >= t_track_start - 1e-9) & (t <= t_track_end + 1e-9)
    mask_hold = (t >= t_track_end - 1e-9) & (t <= t_end + 1e-9)
    mask_final3 = (t >= t_end - 3.0 - 1e-9) & (t <= t_end + 1e-9)

    if maneuver_type == "M1_SURGE":
        unit = "m"
        err_target = np.abs(err_pos[:, 0])
        act_1d = eta[:, 0]
        init_v, final_v = float(ref[0, 0]), float(ref[-1, 0])
        step_amp = abs(final_v - init_v)
        peak_v = float(np.max(act_1d))
        overshoot_pct = max(0.0, (peak_v - final_v) / step_amp * 100.0)
        tol_band = max(0.05, 0.02 * step_amp)  # 2% of 3m = 0.06m (or >=5cm)
        # Note: use standard 5% tolerance consistent with BenchmarkMetrics (0.05 * 3.0 = 0.15 m)
        tol_band = max(0.05, 0.05 * step_amp)
        outside = np.where(np.abs(act_1d - final_v) > tol_band)[0]
        cc_pos_arr = np.sqrt(err_pos[:, 1] ** 2 + err_pos[:, 2] ** 2)

    elif maneuver_type == "M2_HEAVE":
        unit = "m"
        err_target = np.abs(err_pos[:, 2])
        act_1d = eta[:, 2]
        init_v, final_v = float(ref[0, 2]), float(ref[-1, 2])
        step_amp = abs(final_v - init_v)
        peak_v = float(np.max(act_1d))
        overshoot_pct = max(0.0, (peak_v - final_v) / step_amp * 100.0)
        tol_band = max(0.05, 0.05 * step_amp)
        outside = np.where(np.abs(act_1d - final_v) > tol_band)[0]
        cc_pos_arr = np.sqrt(err_pos[:, 0] ** 2 + err_pos[:, 1] ** 2)

    elif maneuver_type == "M3_YAW":
        unit = "deg"
        err_target = np.abs(err_yaw_deg)
        act_yaw_deg = np.rad2deg(np.unwrap(eta[:, 5]))
        init_v = float(np.rad2deg(ref[0, 5]))
        final_v = float(np.rad2deg(np.unwrap(ref[:, 5])[-1]))
        step_amp = abs(final_v - init_v)
        peak_v = float(np.max(act_yaw_deg))
        overshoot_pct = max(0.0, (peak_v - final_v) / step_amp * 100.0)
        tol_band = 0.05 * step_amp  # 5% of 90 deg = 4.5 deg
        outside = np.where(np.abs(act_yaw_deg - final_v) > tol_band)[0]
        cc_pos_arr = err_3d

    elif maneuver_type == "M4_COMBINED":
        unit = "m (3D)"
        err_target = err_3d
        init_p = ref[0, 0:3]
        final_p = ref[-1, 0:3]
        step_amp = float(np.linalg.norm(final_p - init_p))
        # Radial projection overshoot beyond target along step vector
        u_dir = (final_p - init_p) / max(1e-9, step_amp)
        proj = (eta[:, 0:3] - init_p) @ u_dir
        overshoot_pct = max(0.0, (float(np.max(proj)) - step_amp) / step_amp * 100.0)
        tol_band = max(0.05, 0.05 * step_amp)
        dist_to_final = np.linalg.norm(eta[:, 0:3] - final_p, axis=1)
        outside = np.where(dist_to_final > tol_band)[0]
        # All 3 translational axes are active targets in M4; report lateral cross-track deviation to line
        vec_from_init = eta[:, 0:3] - init_p
        perp_vec = vec_from_init - np.outer(proj, u_dir)
        cc_pos_arr = np.linalg.norm(perp_vec, axis=1)
    else:
        raise ValueError(f"Unknown maneuver_type: {maneuver_type}")

    if len(outside) == 0:
        settling_time = 0.0
    elif outside[-1] == len(t) - 1:
        settling_time = t_end
    else:
        settling_time = float(t[outside[-1] + 1])

    slew = np.diff(thr, axis=0) / dt

    return {
        "satuan_target": unit,
        "rmse_target_full": _rmse(err_target),
        "rmse_target_tracking": _rmse(err_target[mask_track]),
        "rmse_target_hold": _rmse(err_target[mask_hold]),
        "overshoot_target_pct": float(overshoot_pct),
        "settling_time_s": float(settling_time),
        "sse_akhir": float(np.mean(err_target[mask_final3])),
        "rmse_3d_pos_full_m": _rmse(err_3d),
        "rmse_yaw_full_deg": _rmse(err_yaw_deg),
        "cc_pos_rmse_m": _rmse(cc_pos_arr),
        "cc_max_pos_m": float(np.max(cc_pos_arr)),
        "cc_peak_pitch_deg": float(np.max(np.abs(pitch_actual_deg))),
        "cc_rmse_pitch_deg": _rmse(err_pitch_deg),
        "cc_peak_roll_deg": float(np.max(np.abs(roll_actual_deg))),
        "cc_rmse_roll_deg": _rmse(err_roll_deg),
        "peak_tau_z_N": float(np.max(np.abs(tau_act[:, 2]))),
        "peak_thrust_N": float(np.max(np.abs(thr))),
        "rms_thrust_N": _rmse(thr),
        "rms_slew_rate_Ns": _rmse(slew),
        "saturasi_pct": float(np.mean(sat) * 100.0),
    }


def evaluate_s5_s6_detail(lg: dict, ref_rmse_dict: dict, sc_id: str, ck: str) -> dict:
    """Compute 6-DOF per-axis breakdown for S5 & S6 and cross-check against legacy Excel."""
    t = lg["time"]
    eta = lg["eta"]
    ref = lg["ref_eta"]
    thr = lg["thrusters"]
    sat = lg["saturation_ratio"]
    dt = float(t[1] - t[0])

    err_pos = ref[:, 0:3] - eta[:, 0:3]
    err_3d = np.linalg.norm(err_pos, axis=1)
    err_roll_deg = np.rad2deg(wrap_to_pi(ref[:, 3] - eta[:, 3]))
    err_pitch_deg = np.rad2deg(wrap_to_pi(ref[:, 4] - eta[:, 4]))
    err_yaw_deg = np.rad2deg(wrap_to_pi(ref[:, 5] - eta[:, 5]))
    pitch_actual_deg = np.rad2deg(eta[:, 4])

    rmse_3d = _rmse(err_3d)
    ref_val = ref_rmse_dict[(sc_id, ck)]
    diff_val = round(rmse_3d, 4) - round(ref_val, 4)

    last_n = max(5, int(0.15 * len(err_3d)))
    sse_3d = float(np.mean(err_3d[-last_n:]))
    slew = np.diff(thr, axis=0) / dt

    return {
        "rmse_3d_m": round(rmse_3d, 4),
        "rekap_lama_rmse_3d_m": round(ref_val, 4),
        "selisih_verifikasi_m": round(abs(diff_val), 4),
        "max_error_3d_m": round(float(np.max(err_3d)), 4),
        "sse_3d_m": round(sse_3d, 4),
        "rmse_x_m": round(_rmse(err_pos[:, 0]), 4),
        "rmse_y_m": round(_rmse(err_pos[:, 1]), 4),
        "rmse_z_m": round(_rmse(err_pos[:, 2]), 4),
        "rmse_roll_deg": round(_rmse(err_roll_deg), 3),
        "rmse_pitch_deg": round(_rmse(err_pitch_deg), 3),
        "peak_pitch_deg": round(float(np.max(np.abs(pitch_actual_deg))), 3),
        "rmse_yaw_deg": round(_rmse(err_yaw_deg), 3),
        "peak_thrust_N": round(float(np.max(np.abs(thr))), 3),
        "rms_thrust_N": round(_rmse(thr), 3),
        "rms_slew_rate_Ns": round(_rmse(slew), 3),
        "saturasi_pct": round(float(np.mean(sat) * 100.0), 2),
    }


def load_reference_s5_s6_rmse(xlsx_path: str) -> dict:
    """Read S5 & S6 RMSE_Posisi_3D_m from Rekap_Uji_6_Kontroler_MANTRA.xlsx for cross-verification."""
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb["Log_Skenario_S1_S8"]
    headers = [c.value for c in ws[1]]
    idx_sc = headers.index("Skenario")
    idx_ck = headers.index("Kontroler_ID")
    idx_rm = headers.index("RMSE_Posisi_3D_m")
    out = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        sc = str(row[idx_sc])
        if sc in ("S5", "S6"):
            out[(sc, str(row[idx_ck]))] = float(row[idx_rm])
    return out


# =============================================================================
# PLOTTING FUNCTIONS (300 DPI, PURE WHITE #FFFFFF, ZERO TEXT OVERLAP)
# =============================================================================
def _apply_min_span(ax, min_span: float):
    ymin, ymax = ax.get_ylim()
    if (ymax - ymin) < min_span:
        ymid = 0.5 * (ymin + ymax)
        ax.set_ylim(ymid - 0.5 * min_span, ymid + 0.5 * min_span)


def _add_phase_header_badges(ax, t_split: float, t_end: float, left_label: str, right_label: str):
    ymin, ymax = ax.get_ylim()
    dy = max(1e-4, ymax - ymin)
    ax.set_ylim(ymin, ymax + 0.22 * dy)
    yb = ymax + 0.16 * dy
    ax.text(
        0.5 * t_split, yb, left_label,
        ha="center", va="top", fontsize=7.6, color="#334155", fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.18", facecolor="#FFFFFF", edgecolor="#CBD5E1", alpha=0.95),
        zorder=9,
    )
    ax.text(
        0.5 * (t_split + t_end), yb, right_label,
        ha="center", va="top", fontsize=7.6, color="#166534", fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.18", facecolor="#FFFFFF", edgecolor="#86EFAC", alpha=0.95),
        zorder=9,
    )


def plot_6dof_grid(
    logs_ctrl: dict,
    title: str,
    subtitle: str,
    out_path: str,
    t_split: float = None,
    left_badge: str = "Fase Gerak Aktif",
    right_badge: str = "Fase Tahan Diam (Hold)",
):
    """Render clean 2x3 6-DOF axes figure on #FFFFFF."""
    fig, axes = plt.subplots(2, 3, figsize=(16.2, 8.6), dpi=300, sharex=True)
    fig.patch.set_facecolor("#FFFFFF")

    dof_specs = [
        (0, "Surge Position $x$ (m)", 1.0, 0.08),
        (1, "Sway Position $y$ (m)", 1.0, 0.08),
        (2, "Heave Depth $z$ (m) [NED Down+]", 1.0, 0.08),
        (3, "Roll Angle $\\phi$ (deg)", 180.0 / np.pi, 0.6),
        (4, "Pitch Angle $\\theta$ (deg)", 180.0 / np.pi, 0.6),
        (5, "Yaw Heading $\\psi$ (deg)", 180.0 / np.pi, 0.8),
    ]

    sample = next(iter(logs_ctrl.values()))
    t_arr = sample["time"]
    ref_eta = sample["ref_eta"]
    t_end = float(t_arr[-1])

    for idx, (di, lbl, sc_f, min_sp) in enumerate(dof_specs):
        ax = axes[idx // 3, idx % 3]
        ax.set_facecolor("#FFFFFF")

        if t_split is not None:
            ax.axvspan(t_split, t_end, color="#F0FDF4", alpha=0.60, zorder=0)
            ax.axvline(t_split, color="#64748B", linestyle="--", linewidth=1.1, zorder=2)

        ref_curve = np.rad2deg(np.unwrap(ref_eta[:, di])) if di == 5 else ref_eta[:, di] * sc_f
        ax.plot(t_arr, ref_curve, color="#0F172A", linestyle=":", linewidth=1.8,
                label="Quintic Ref" if idx == 0 else None, zorder=3)

        for ck in CTRL_ORDER:
            lg = logs_ctrl[ck]
            y_curve = np.rad2deg(np.unwrap(lg["eta"][:, di])) if di == 5 else lg["eta"][:, di] * sc_f
            lw = 2.25 if ck == "proposed_ff_lqri" else 1.45
            zord = 6 if ck == "proposed_ff_lqri" else 4
            ax.plot(lg["time"], y_curve, color=CTRL_COLORS[ck], linewidth=lw,
                    label=CTRL_SHORT[ck] if idx == 0 else None, zorder=zord)

        ax.set_title(lbl, fontsize=10.2, fontweight="bold", color="#0F172A", pad=6)
        ax.grid(True, linestyle=":", linewidth=0.7, color="#CBD5E1")
        ax.set_xlim(0.0, t_end)
        _apply_min_span(ax, min_sp)
        if idx // 3 == 1:
            ax.set_xlabel("Time $t$ (s)", fontsize=9.5, color="#1E293B")
        if t_split is not None and idx == 0:
            _add_phase_header_badges(ax, t_split, t_end, left_badge, right_badge)

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.suptitle(title, fontsize=13.4, fontweight="bold", color="#0F172A", y=0.985)
    fig.text(0.5, 0.945, subtitle, ha="center", va="center", fontsize=9.4, color="#475569")
    fig.legend(
        handles, labels,
        loc="upper center", bbox_to_anchor=(0.5, 0.917),
        ncol=7, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.8,
    )
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.875])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def plot_fig2_m2b_heave_and_thrusters(logs_m2a: dict, logs_m2b: dict, runner: BenchmarkRunner, out_path: str):
    """
    Fig 2: M2b Heave (z: 1.0 -> 3.0 m in 5.0 s under Sadeng Current) + Quintic ref + T5-T8 + ~29.33 N check.
    """
    fig, axes = plt.subplots(2, 4, figsize=(17.6, 8.4), dpi=300, sharex=True)
    fig.patch.set_facecolor("#FFFFFF")

    sample = logs_m2b["proposed_ff_lqri"]
    t_arr = sample["time"]
    t_end = float(t_arr[-1])
    t_split = 7.0

    # Compute exact theoretical calm-water Quintic vertical wrench tau_Z_theo(t) for z: 1->3m in 5s
    # Note: Z_wdot = -14.57 kg (hydrodynamic derivative convention), so total heave inertia M[2, 2] = m - Z_wdot = 26.07 kg
    mz = float(runner.plant.M[2, 2])
    zw_lin = runner.plant.D_L_diag[2]
    zw_nl = runner.plant.D_NL_diag[2]
    g_heave = -(runner.plant.W - runner.plant.B)  # +2.0 N

    tau_z_theo = np.zeros_like(t_arr)
    w_ref_arr = np.zeros_like(t_arr)
    for i, tc in enumerate(t_arr):
        if 1.0 <= tc <= 6.0:
            u = (tc - 1.0) / 5.0
            sd = (30.0 * u ** 2 - 60.0 * u ** 3 + 30.0 * u ** 4) / 5.0
            sdd = (60.0 * u - 180.0 * u ** 2 + 120.0 * u ** 3) / 25.0
            wd = 2.0 * sd
            wdd = 2.0 * sdd
        else:
            wd, wdd = 0.0, 0.0
        w_ref_arr[i] = wd
        tau_z_theo[i] = mz * wdd + zw_lin * wd + zw_nl * abs(wd) * wd + g_heave
    peak_theo_tau_z = float(np.max(tau_z_theo))

    # Top-Left (0,0): Heave z(t) on M2b
    ax = axes[0, 0]
    ax.set_facecolor("#FFFFFF")
    ax.axvspan(t_split, t_end, color="#F0FDF4", alpha=0.60, zorder=0)
    ax.axvline(t_split, color="#64748B", linestyle="--", linewidth=1.0, zorder=2)
    ax.plot(t_arr, sample["ref_eta"][:, 2], color="#0F172A", linestyle=":", linewidth=1.9, label="Quintic Ref", zorder=3)
    for ck in CTRL_ORDER:
        lw = 2.2 if ck == "proposed_ff_lqri" else 1.4
        ax.plot(t_arr, logs_m2b[ck]["eta"][:, 2], color=CTRL_COLORS[ck], linewidth=lw, label=CTRL_SHORT[ck], zorder=5 if ck == "proposed_ff_lqri" else 4)
    ax.set_title("Heave Depth $z(t)$ (m) [1.0 → 3.0 m]", fontsize=9.8, fontweight="bold", color="#0F172A")
    ax.set_ylabel("Depth $z$ (m)", fontsize=9.0)
    ax.grid(True, linestyle=":", linewidth=0.65, color="#CBD5E1")
    _add_phase_header_badges(ax, t_split, t_end, "Dive (1–7 s)", "Hold (7–20 s)")

    # Top-2 (0,1): Heave Velocity w(t) on M2b + Quintic Velocity Profile
    ax = axes[0, 1]
    ax.set_facecolor("#FFFFFF")
    ax.axvspan(t_split, t_end, color="#F0FDF4", alpha=0.60, zorder=0)
    ax.axvline(t_split, color="#64748B", linestyle="--", linewidth=1.0, zorder=2)
    ax.plot(t_arr, w_ref_arr, color="#0F172A", linestyle=":", linewidth=1.8, zorder=3)
    for ck in CTRL_ORDER:
        lw = 2.1 if ck == "proposed_ff_lqri" else 1.35
        ax.plot(t_arr, logs_m2b[ck]["nu"][:, 2], color=CTRL_COLORS[ck], linewidth=lw, zorder=5 if ck == "proposed_ff_lqri" else 4)
    ax.set_title("Body Heave Velocity $w(t)$ (m/s)", fontsize=9.8, fontweight="bold", color="#0F172A")
    ax.set_ylabel("Velocity (m/s)", fontsize=9.0)
    ax.grid(True, linestyle=":", linewidth=0.65, color="#CBD5E1")

    # Top-3 (0,2): Total Applied Vertical Wrench tau_Z(t) (verifying ~29.33 N theoretical peak)
    ax = axes[0, 2]
    ax.set_facecolor("#FFFFFF")
    ax.axvspan(t_split, t_end, color="#F0FDF4", alpha=0.60, zorder=0)
    ax.axvline(t_split, color="#64748B", linestyle="--", linewidth=1.0, zorder=2)
    ax.plot(t_arr, tau_z_theo, color="#0F172A", linestyle=":", linewidth=1.8, zorder=3)
    for ck in CTRL_ORDER:
        lw = 2.1 if ck == "proposed_ff_lqri" else 1.3
        ax.plot(t_arr, logs_m2b[ck]["tau_act"][:, 2], color=CTRL_COLORS[ck], linewidth=lw, zorder=5 if ck == "proposed_ff_lqri" else 4)
    ax.axhline(peak_theo_tau_z, color="#B91C1C", linestyle="-.", linewidth=1.0, zorder=2)
    ymin, ymax = ax.get_ylim()
    ax.set_ylim(ymin, max(ymax, peak_theo_tau_z + 6.5))
    ax.text(
        19.4, peak_theo_tau_z + 1.2,
        f"Teoritis Quintic: {peak_theo_tau_z:.2f} N",
        ha="right", va="bottom", fontsize=7.6, fontweight="bold", color="#991B1B",
        bbox=dict(boxstyle="round,pad=0.16", facecolor="#FEF2F2", edgecolor="#FECACA", alpha=0.95),
    )
    ax.set_title("Total Vertical Wrench $\\tau_Z(t)$ (N)", fontsize=9.8, fontweight="bold", color="#0F172A")
    ax.set_ylabel("Force $\\tau_Z$ (N)", fontsize=9.0)
    ax.grid(True, linestyle=":", linewidth=0.65, color="#CBD5E1")

    # Top-4 (0,3): Horizontal Drift Norm sqrt(e_x^2 + e_y^2) under Sadeng Current
    ax = axes[0, 3]
    ax.set_facecolor("#FFFFFF")
    ax.axvspan(t_split, t_end, color="#F0FDF4", alpha=0.60, zorder=0)
    ax.axvline(t_split, color="#64748B", linestyle="--", linewidth=1.0, zorder=2)
    for ck in CTRL_ORDER:
        lg = logs_m2b[ck]
        xy_err = np.hypot(lg["ref_eta"][:, 0] - lg["eta"][:, 0], lg["ref_eta"][:, 1] - lg["eta"][:, 1])
        lw = 2.1 if ck == "proposed_ff_lqri" else 1.35
        ax.plot(t_arr, xy_err, color=CTRL_COLORS[ck], linewidth=lw, zorder=5 if ck == "proposed_ff_lqri" else 4)
    ax.set_title("Horizontal Drift $\\sqrt{e_x^2 + e_y^2}$ (m)", fontsize=9.8, fontweight="bold", color="#0F172A")
    ax.set_ylabel("XY Drift (m)", fontsize=9.0)
    ax.grid(True, linestyle=":", linewidth=0.65, color="#CBD5E1")

    # Bottom Row: Vertical Thrusters T5, T6, T7, T8 on M2b
    v_titles = [
        "T5 — Front-Right Vert (N)",
        "T6 — Front-Left Vert (N)",
        "T7 — Rear-Right Vert (N)",
        "T8 — Rear-Left Vert (N)",
    ]
    for j in range(4):
        ax = axes[1, j]
        ax.set_facecolor("#FFFFFF")
        ax.axvspan(t_split, t_end, color="#F0FDF4", alpha=0.60, zorder=0)
        ax.axvline(t_split, color="#64748B", linestyle="--", linewidth=1.0, zorder=2)
        ax.axhline(0.0, color="#94A3B8", linewidth=0.8, zorder=1)
        for ck in CTRL_ORDER:
            lw = 2.05 if ck == "proposed_ff_lqri" else 1.3
            ax.plot(t_arr, logs_m2b[ck]["thrusters"][:, 4 + j], color=CTRL_COLORS[ck], linewidth=lw,
                    zorder=5 if ck == "proposed_ff_lqri" else 4)
        ax.set_title(v_titles[j], fontsize=9.6, fontweight="bold", color="#0F172A")
        ax.set_xlabel("Time $t$ (s)", fontsize=9.2, color="#1E293B")
        if j == 0:
            ax.set_ylabel("Thrust Force (N)", fontsize=9.0, color="#1E293B")
        ax.set_xlim(0.0, t_end)
        ax.grid(True, linestyle=":", linewidth=0.65, color="#CBD5E1")

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.suptitle(
        "M2b — Gerak Menyelam Murni (Heave z: 1.0 → 3.0 m dalam 5.0 s) di Arus Pantai Sadeng (Vc = 0.25 m/s 45° NED)",
        fontsize=13.0, fontweight="bold", color="#0F172A", y=0.985,
    )
    fig.text(
        0.5, 0.945,
        f"Verifikasi Profil Quintic Tahap 5A (Puncak Teoritis Air Tenang = {peak_theo_tau_z:.2f} N, Apung +2.0 N) & Distribusi Thruster Vertikal T5–T8",
        ha="center", va="center", fontsize=9.3, color="#475569",
    )
    fig.legend(
        handles, labels,
        loc="upper center", bbox_to_anchor=(0.5, 0.917),
        ncol=7, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.8,
    )
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.875])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def plot_fig3_m3b_yaw_drift_and_t1t4(logs_m3b: dict, out_path: str):
    """
    Fig 3: M3b Yaw (0 -> +90 deg in 5.0 s under Sadeng Current): Yaw, x(t), y(t), 3D pos drift, and T1-T4.
    """
    fig, axes = plt.subplots(2, 4, figsize=(17.6, 8.4), dpi=300, sharex=True)
    fig.patch.set_facecolor("#FFFFFF")

    sample = logs_m3b["proposed_ff_lqri"]
    t_arr = sample["time"]
    t_end = float(t_arr[-1])
    t_split = 7.0

    # (0,0) Yaw Heading
    ax = axes[0, 0]
    ax.set_facecolor("#FFFFFF")
    ax.axvspan(t_split, t_end, color="#F0FDF4", alpha=0.60, zorder=0)
    ax.axvline(t_split, color="#64748B", linestyle="--", linewidth=1.0, zorder=2)
    ax.plot(t_arr, np.rad2deg(np.unwrap(sample["ref_eta"][:, 5])), color="#0F172A", linestyle=":", linewidth=1.9, label="Quintic Ref", zorder=3)
    for ck in CTRL_ORDER:
        lw = 2.2 if ck == "proposed_ff_lqri" else 1.4
        ax.plot(t_arr, np.rad2deg(np.unwrap(logs_m3b[ck]["eta"][:, 5])), color=CTRL_COLORS[ck], linewidth=lw,
                label=CTRL_SHORT[ck], zorder=5 if ck == "proposed_ff_lqri" else 4)
    ax.set_title("Yaw Heading $\\psi(t)$ (deg) [0° → +90°]", fontsize=9.8, fontweight="bold", color="#0F172A")
    ax.set_ylabel("Heading (deg)", fontsize=9.0)
    ax.grid(True, linestyle=":", linewidth=0.65, color="#CBD5E1")
    _add_phase_header_badges(ax, t_split, t_end, "Turn (1–7 s)", "Hold (7–20 s)")

    # (0,1) Surge Drift x(t)
    ax = axes[0, 1]
    ax.set_facecolor("#FFFFFF")
    ax.axvspan(t_split, t_end, color="#F0FDF4", alpha=0.60, zorder=0)
    ax.axvline(t_split, color="#64748B", linestyle="--", linewidth=1.0, zorder=2)
    ax.axhline(0.0, color="#0F172A", linestyle=":", linewidth=1.5, zorder=2)
    for ck in CTRL_ORDER:
        lw = 2.1 if ck == "proposed_ff_lqri" else 1.35
        ax.plot(t_arr, logs_m3b[ck]["eta"][:, 0], color=CTRL_COLORS[ck], linewidth=lw, zorder=5 if ck == "proposed_ff_lqri" else 4)
    ax.set_title("Pergeseran Surge $x(t)$ (m) [Ref = 0 m]", fontsize=9.8, fontweight="bold", color="#0F172A")
    ax.set_ylabel("$x$ (m)", fontsize=9.0)
    ax.grid(True, linestyle=":", linewidth=0.65, color="#CBD5E1")

    # (0,2) Sway Drift y(t)
    ax = axes[0, 2]
    ax.set_facecolor("#FFFFFF")
    ax.axvspan(t_split, t_end, color="#F0FDF4", alpha=0.60, zorder=0)
    ax.axvline(t_split, color="#64748B", linestyle="--", linewidth=1.0, zorder=2)
    ax.axhline(0.0, color="#0F172A", linestyle=":", linewidth=1.5, zorder=2)
    for ck in CTRL_ORDER:
        lw = 2.1 if ck == "proposed_ff_lqri" else 1.35
        ax.plot(t_arr, logs_m3b[ck]["eta"][:, 1], color=CTRL_COLORS[ck], linewidth=lw, zorder=5 if ck == "proposed_ff_lqri" else 4)
    ax.set_title("Pergeseran Sway $y(t)$ (m) [Ref = 0 m]", fontsize=9.8, fontweight="bold", color="#0F172A")
    ax.set_ylabel("$y$ (m)", fontsize=9.0)
    ax.grid(True, linestyle=":", linewidth=0.65, color="#CBD5E1")

    # (0,3) Total 3D Position Drift ||e_pos(t)||
    ax = axes[0, 3]
    ax.set_facecolor("#FFFFFF")
    ax.axvspan(t_split, t_end, color="#F0FDF4", alpha=0.60, zorder=0)
    ax.axvline(t_split, color="#64748B", linestyle="--", linewidth=1.0, zorder=2)
    for ck in CTRL_ORDER:
        lg = logs_m3b[ck]
        e3d = np.linalg.norm(lg["ref_eta"][:, 0:3] - lg["eta"][:, 0:3], axis=1)
        lw = 2.1 if ck == "proposed_ff_lqri" else 1.35
        ax.plot(t_arr, e3d, color=CTRL_COLORS[ck], linewidth=lw, zorder=5 if ck == "proposed_ff_lqri" else 4)
    ax.set_title("Total Pergeseran Posisi $\\|e_{\\mathrm{pos}}(t)\\|$ (m)", fontsize=9.8, fontweight="bold", color="#0F172A")
    ax.set_ylabel("3D Drift (m)", fontsize=9.0)
    ax.grid(True, linestyle=":", linewidth=0.65, color="#CBD5E1")

    # Bottom Row: Horizontal Vectored Thrusters T1, T2, T3, T4
    h_titles = [
        "T1 — Front-Right Horiz (N)",
        "T2 — Front-Left Horiz (N)",
        "T3 — Rear-Right Horiz (N)",
        "T4 — Rear-Left Horiz (N)",
    ]
    for j in range(4):
        ax = axes[1, j]
        ax.set_facecolor("#FFFFFF")
        ax.axvspan(t_split, t_end, color="#F0FDF4", alpha=0.60, zorder=0)
        ax.axvline(t_split, color="#64748B", linestyle="--", linewidth=1.0, zorder=2)
        ax.axhline(0.0, color="#94A3B8", linewidth=0.8, zorder=1)
        for ck in CTRL_ORDER:
            lw = 2.05 if ck == "proposed_ff_lqri" else 1.3
            ax.plot(t_arr, logs_m3b[ck]["thrusters"][:, j], color=CTRL_COLORS[ck], linewidth=lw,
                    zorder=5 if ck == "proposed_ff_lqri" else 4)
        ax.set_title(h_titles[j], fontsize=9.6, fontweight="bold", color="#0F172A")
        ax.set_xlabel("Time $t$ (s)", fontsize=9.2, color="#1E293B")
        if j == 0:
            ax.set_ylabel("Thrust Force (N)", fontsize=9.0, color="#1E293B")
        ax.set_xlim(0.0, t_end)
        ax.grid(True, linestyle=":", linewidth=0.65, color="#CBD5E1")

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.suptitle(
        "M3b — Putar Haluan Murni (Yaw 0° → +90° dalam 5.0 s) di Arus Pantai Sadeng (Vc = 0.25 m/s 45° NED)",
        fontsize=13.0, fontweight="bold", color="#0F172A", y=0.985,
    )
    fig.text(
        0.5, 0.945,
        "Audit Akurasi Heading, Pergeseran Posisi (x, y, z) Saat Berputar Melawan Arus & Pembagian Gaya 4 Thruster Horizontal T1–T4",
        ha="center", va="center", fontsize=9.3, color="#475569",
    )
    fig.legend(
        handles, labels,
        loc="upper center", bbox_to_anchor=(0.5, 0.917),
        ncol=7, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.8,
    )
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.875])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def plot_fig6_s6_helix_3d_and_errors(logs_s6: dict, out_path: str):
    """
    Fig 6: S6 3D Helical Trajectory + XY Projection + Depth z(t) + 3D Position Error over time.
    """
    fig = plt.figure(figsize=(16.6, 9.2), dpi=300, facecolor="#FFFFFF")

    sample = logs_s6["proposed_ff_lqri"]
    t_arr = sample["time"]
    ref = sample["ref_eta"]

    # Panel 1: 3D Trajectory
    ax3d = fig.add_subplot(2, 2, 1, projection="3d")
    ax3d.set_facecolor("#FFFFFF")
    ax3d.plot(ref[:, 0], ref[:, 1], ref[:, 2], color="#0F172A", linestyle=":", linewidth=2.0, label="Helix Ref")
    for ck in CTRL_ORDER:
        et = logs_s6[ck]["eta"]
        lw = 2.15 if ck == "proposed_ff_lqri" else 1.25
        ax3d.plot(et[:, 0], et[:, 1], et[:, 2], color=CTRL_COLORS[ck], linewidth=lw, label=CTRL_SHORT[ck])
    ax3d.invert_zaxis()
    ax3d.set_xlabel("North $x$ (m)", fontsize=8.8, labelpad=4)
    ax3d.set_ylabel("East $y$ (m)", fontsize=8.8, labelpad=4)
    ax3d.set_zlabel("Depth $z$ (m)", fontsize=8.8, labelpad=4)
    ax3d.set_title("1. Lintasan Spiral Heliks 3D (NED, z Positif Bawah)", fontsize=10.2, fontweight="bold", color="#0F172A", pad=8)
    ax3d.view_init(elev=24, azim=-52)

    # Panel 2: Horizontal XY Projection
    ax_xy = fig.add_subplot(2, 2, 2)
    ax_xy.set_facecolor("#FFFFFF")
    ax_xy.plot(ref[:, 1], ref[:, 0], color="#0F172A", linestyle=":", linewidth=2.0, zorder=3)
    for ck in CTRL_ORDER:
        et = logs_s6[ck]["eta"]
        lw = 2.2 if ck == "proposed_ff_lqri" else 1.35
        ax_xy.plot(et[:, 1], et[:, 0], color=CTRL_COLORS[ck], linewidth=lw, zorder=5 if ck == "proposed_ff_lqri" else 4)
    ax_xy.set_aspect("equal", adjustable="datalim")
    ax_xy.set_xlabel("East $y$ (m)", fontsize=9.2)
    ax_xy.set_ylabel("North $x$ (m)", fontsize=9.2)
    ax_xy.set_title("2. Proyeksi Horizontal XY (Radius 2.0 m vs Arus 45°)", fontsize=10.2, fontweight="bold", color="#0F172A")
    ax_xy.grid(True, linestyle=":", linewidth=0.7, color="#CBD5E1")

    # Panel 3: Depth z(t) Tracking
    ax_z = fig.add_subplot(2, 2, 3)
    ax_z.set_facecolor("#FFFFFF")
    ax_z.plot(t_arr, ref[:, 2], color="#0F172A", linestyle=":", linewidth=1.9, zorder=3)
    for ck in CTRL_ORDER:
        et = logs_s6[ck]["eta"]
        lw = 2.2 if ck == "proposed_ff_lqri" else 1.35
        ax_z.plot(t_arr, et[:, 2], color=CTRL_COLORS[ck], linewidth=lw, zorder=5 if ck == "proposed_ff_lqri" else 4)
    ax_z.set_xlabel("Time $t$ (s)", fontsize=9.2)
    ax_z.set_ylabel("Depth $z$ (m) [NED Down+]", fontsize=9.2)
    ax_z.set_xlim(0.0, float(t_arr[-1]))
    ax_z.set_title("3. Pelacakan Kedalaman Kontinu $z(t)$ (1.0 → 3.0 m)", fontsize=10.2, fontweight="bold", color="#0F172A")
    ax_z.grid(True, linestyle=":", linewidth=0.7, color="#CBD5E1")

    # Panel 4: 3D Position Error ||e_pos(t)||
    ax_e = fig.add_subplot(2, 2, 4)
    ax_e.set_facecolor("#FFFFFF")
    for ck in CTRL_ORDER:
        lg = logs_s6[ck]
        e3d = np.linalg.norm(lg["ref_eta"][:, 0:3] - lg["eta"][:, 0:3], axis=1)
        lw = 2.2 if ck == "proposed_ff_lqri" else 1.35
        ax_e.plot(t_arr, e3d, color=CTRL_COLORS[ck], linewidth=lw, zorder=5 if ck == "proposed_ff_lqri" else 4)
    ax_e.set_xlabel("Time $t$ (s)", fontsize=9.2)
    ax_e.set_ylabel("3D Position Error $\\|e_{\\mathrm{pos}}(t)\\|$ (m)", fontsize=9.2)
    ax_e.set_xlim(0.0, float(t_arr[-1]))
    ax_e.set_title("4. Kurva Error Posisi 3D Terhadap Waktu pada S6", fontsize=10.2, fontweight="bold", color="#0F172A")
    ax_e.grid(True, linestyle=":", linewidth=0.7, color="#CBD5E1")

    handles, labels = ax3d.get_legend_handles_labels()
    fig.suptitle(
        "S6 — Pelacakan Lintasan Heliks 3D Kontinu (R = 2.0 m, vz = 0.05 m/s, T = 40 s) di Arus Pantai Sadeng",
        fontsize=13.2, fontweight="bold", color="#0F172A", y=0.985,
    )
    fig.text(
        0.5, 0.946,
        "Evaluasi Kesetiaan Pelacakan Kecepatan/Percepatan Feedforward & Kopling Tangensial Melawan Arus 0.25 m/s",
        ha="center", va="center", fontsize=9.3, color="#475569",
    )
    fig.legend(
        handles, labels,
        loc="upper center", bbox_to_anchor=(0.5, 0.918),
        ncol=7, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.8,
    )
    fig.tight_layout(rect=[0.01, 0.01, 0.99, 0.878])
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def plot_fig7_phase2_summary_bars(m_map: dict, s_map: dict, out_path: str):
    """
    Fig 7: 3-Panel Bar Chart across M1b, M2b, M3b, M4, S5, S6.
    All numeric callouts are dynamically formatted from exact dictionary values (zero manual hardcoding).
    """
    fig, axes = plt.subplots(1, 3, figsize=(17.4, 5.9), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")
    width = 0.13

    # Panel 1: Tracking Error across M1b, M2b, M3b (3D Pos Drift / Normalized or Position Scenarios), M4, S5, S6
    # Note: M1b, M2b, M4 report active tracking RMSE (m), M3b reports 3D position drift RMSE (m), S5 & S6 report 3D RMSE (m) -> 100% consistent unit [m]!
    ax0 = axes[0]
    ax0.set_facecolor("#FFFFFF")
    p1_labels = ["M1b\n(Surge)", "M2b\n(Heave)", "M3b\n(Pos Drift)", "M4\n(4-DOF)", "S5\n(6-DOF)", "S6\n(Helix)"]
    x0 = np.arange(len(p1_labels))

    def _get_p1_val(ck, sc):
        if sc in ("M1b", "M2b", "M4"):
            return m_map[(sc, ck)]["rmse_target_tracking"]
        elif sc == "M3b":
            return m_map[("M3b", ck)]["cc_pos_rmse_m"]
        else:
            return s_map[(sc, ck)]["rmse_3d_m"]

    sc_list = ["M1b", "M2b", "M3b", "M4", "S5", "S6"]
    for idx, ck in enumerate(CTRL_ORDER):
        vals = [_get_p1_val(ck, sc) for sc in sc_list]
        ax0.bar(x0 + (idx - 2.5) * width, vals, width, color=CTRL_COLORS[ck], label=CTRL_SHORT[ck], zorder=3)
    ax0.set_title("1. Akurasi Manuver & Stabilitas Posisi (m)", fontsize=10.2, fontweight="bold", color="#0F172A")
    ax0.set_xticks(x0)
    ax0.set_xticklabels(p1_labels, fontsize=8.4, fontweight="bold")
    ax0.set_ylabel("RMSE Posisi / Target Aktif (m)", fontsize=9.0)
    ax0.grid(True, axis="y", linestyle=":", color="#CBD5E1", zorder=0)

    # Panel 2: Peak Pitch Cross-Coupling (deg) on M1b, M4, S5, S6 (focusing on M1b & S6 as requested)
    ax1 = axes[1]
    ax1.set_facecolor("#FFFFFF")
    p2_scs = ["M1b", "M4", "S6"]
    p2_labels = ["M1b (Surge 3m)", "M4 (Terpadu 4-DOF)", "S6 (Heliks 3D)"]
    x1 = np.arange(len(p2_scs))
    for idx, ck in enumerate(CTRL_ORDER):
        vals = [
            m_map[("M1b", ck)]["cc_peak_pitch_deg"],
            m_map[("M4", ck)]["cc_peak_pitch_deg"],
            s_map[("S6", ck)]["peak_pitch_deg"],
        ]
        ax1.bar(x1 + (idx - 2.5) * width, vals, width, color=CTRL_COLORS[ck], label=CTRL_SHORT[ck], zorder=3)
    ax1.set_title("2. Puncak Kopling Pitch $|\\theta|_{\\max}$ (deg) [$z_g=+2$ cm]", fontsize=10.2, fontweight="bold", color="#0F172A")
    ax1.set_xticks(x1)
    ax1.set_xticklabels(p2_labels, fontsize=8.6, fontweight="bold")
    ax1.set_ylabel("Peak Pitch Angle (deg)", fontsize=9.0)
    ax1.grid(True, axis="y", linestyle=":", color="#CBD5E1", zorder=0)

    # Panel 3: Actuator Smoothness (RMS Slew Rate, N/s) across M1b, M2b, M3b, M4, S5, S6
    ax2 = axes[2]
    ax2.set_facecolor("#FFFFFF")
    x2 = np.arange(len(sc_list))
    for idx, ck in enumerate(CTRL_ORDER):
        vals = [
            m_map[(sc, ck)]["rms_slew_rate_Ns"] if sc in ("M1b", "M2b", "M3b", "M4") else s_map[(sc, ck)]["rms_slew_rate_Ns"]
            for sc in sc_list
        ]
        ax2.bar(x2 + (idx - 2.5) * width, vals, width, color=CTRL_COLORS[ck], label=CTRL_SHORT[ck], zorder=3)
    ax2.set_title("3. Kehalusan Aktuator: RMS Slew Rate (N/s)", fontsize=10.2, fontweight="bold", color="#0F172A")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(["M1b", "M2b", "M3b", "M4", "S5", "S6"], fontsize=8.8, fontweight="bold")
    ax2.set_ylabel("RMS Thruster Slew Rate (N/s)", fontsize=9.0)
    ax2.grid(True, axis="y", linestyle=":", color="#CBD5E1", zorder=0)

    handles, labels = ax0.get_legend_handles_labels()
    fig.suptitle(
        "Komparasi Lintas Manuver Fase 2 (M1b Surge, M2b Heave, M3b Yaw, M4 Terpadu, S5 Step 6-DOF & S6 Heliks)",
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
    assert runner.config["benchmark_metadata"]["frozen"] is True, "Controller config MUST be frozen!"

    # =========================================================================
    # GROUP A: BASIC ISOLATED & COMBINED MANEUVERS (M1a, M1b, M2a, M2b, M3a, M3b, M4)
    # =========================================================================
    basic_specs = [
        {
            "id": "M1a",
            "mtype": "M1_SURGE",
            "desc": "M1a — Surge Murni Air Tenang (x: 0 -> +3.0 m dalam 6s, z=2.5 m, Vc=0)",
            "curr": "C0",
            "dur": 20.0,
            "eta0": [0.0, 0.0, 2.5, 0.0, 0.0, 0.0],
            "etat": [3.0, 0.0, 2.5, 0.0, 0.0, 0.0],
            "t_start": 1.0,
            "t_ramp": 6.0,
            "t_track_end": 8.0,
        },
        {
            "id": "M1b",
            "mtype": "M1_SURGE",
            "desc": "M1b — Surge Murni Arus Pantai Sadeng (x: 0 -> +3.0 m dalam 6s, z=2.5 m, Vc=0.25 m/s 45°)",
            "curr": "C1",
            "dur": 20.0,
            "eta0": [0.0, 0.0, 2.5, 0.0, 0.0, 0.0],
            "etat": [3.0, 0.0, 2.5, 0.0, 0.0, 0.0],
            "t_start": 1.0,
            "t_ramp": 6.0,
            "t_track_end": 8.0,
        },
        {
            "id": "M2a",
            "mtype": "M2_HEAVE",
            "desc": "M2a — Heave Murni Air Tenang (z: 1.0 -> 3.0 m dalam 5s, Quintic Tahap 5A, Vc=0)",
            "curr": "C0",
            "dur": 20.0,
            "eta0": [0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
            "etat": [0.0, 0.0, 3.0, 0.0, 0.0, 0.0],
            "t_start": 1.0,
            "t_ramp": 5.0,
            "t_track_end": 7.0,
        },
        {
            "id": "M2b",
            "mtype": "M2_HEAVE",
            "desc": "M2b — Heave Murni Arus Pantai Sadeng (z: 1.0 -> 3.0 m dalam 5s, Vc=0.25 m/s 45°)",
            "curr": "C1",
            "dur": 20.0,
            "eta0": [0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
            "etat": [0.0, 0.0, 3.0, 0.0, 0.0, 0.0],
            "t_start": 1.0,
            "t_ramp": 5.0,
            "t_track_end": 7.0,
        },
        {
            "id": "M3a",
            "mtype": "M3_YAW",
            "desc": "M3a — Yaw Murni Air Tenang (yaw: 0° -> +90° dalam 5s, z=2.5 m, Vc=0)",
            "curr": "C0",
            "dur": 20.0,
            "eta0": [0.0, 0.0, 2.5, 0.0, 0.0, 0.0],
            "etat": [0.0, 0.0, 2.5, 0.0, 0.0, np.deg2rad(90.0)],
            "t_start": 1.0,
            "t_ramp": 5.0,
            "t_track_end": 7.0,
        },
        {
            "id": "M3b",
            "mtype": "M3_YAW",
            "desc": "M3b — Yaw Murni Arus Pantai Sadeng (yaw: 0° -> +90° dalam 5s, z=2.5 m, Vc=0.25 m/s 45°)",
            "curr": "C1",
            "dur": 20.0,
            "eta0": [0.0, 0.0, 2.5, 0.0, 0.0, 0.0],
            "etat": [0.0, 0.0, 2.5, 0.0, 0.0, np.deg2rad(90.0)],
            "t_start": 1.0,
            "t_ramp": 5.0,
            "t_track_end": 7.0,
        },
        {
            "id": "M4",
            "mtype": "M4_COMBINED",
            "desc": "M4_Combined — Gerak Terpadu 4-DOF di Arus Sadeng (dx=+3m, dy=+1.5m, z:1->2.5m, dyaw=+60° dalam 8s)",
            "curr": "C1",
            "dur": 25.0,
            "eta0": [0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
            "etat": [3.0, 1.5, 2.5, 0.0, 0.0, np.deg2rad(60.0)],
            "t_start": 1.0,
            "t_ramp": 8.0,
            "t_track_end": 10.0,
        },
    ]

    logs_all = {}
    m_detail_rows = []
    m_map = {}

    print("=" * 90)
    print("FASE 2 KELOMPOK A — MENJALANKAN GERAKAN DASAR M1a, M1b, M2a, M2b, M3a, M3b & M4_COMBINED")
    print("=" * 90)

    for sp in basic_specs:
        sc_id = sp["id"]
        logs_all[sc_id] = {}
        eta0 = np.array(sp["eta0"], dtype=float)
        etat = np.array(sp["etat"], dtype=float)
        traj = TrajectoryGenerator(
            mode="smooth_step",
            t_start=sp["t_start"],
            duration=sp["t_ramp"],
            eta_init=eta0,
            eta_target=etat,
        )
        curr_model = OceanCurrentModel(scenario=sp["curr"])
        print(f"\n[{sc_id}] {sp['desc']}")

        for ck in CTRL_ORDER:
            execute_single_scenario_run(
                runner=runner,
                ctrl_key=ck,
                scenario_id=sc_id,
                duration_s=sp["dur"],
                eta_init=eta0.copy(),
                traj_gen=traj,
                current_model=curr_model,
                save_csv_dir=OUT_DATA_DIR,
            )
            csv_p = os.path.join(OUT_DATA_DIR, f"{sc_id}_{ck}.csv")
            lg = load_logged_csv_full(csv_p)
            logs_all[sc_id][ck] = lg

            ev = evaluate_basic_maneuver_metrics(
                lg,
                maneuver_type=sp["mtype"],
                t_track_start=sp["t_start"],
                t_track_end=sp["t_track_end"],
            )
            m_map[(sc_id, ck)] = ev

            extra_tau = f" | Peak_tauZ={ev['peak_tau_z_N']:.2f}N" if sp["mtype"] == "M2_HEAVE" else ""
            print(
                f"  - {ck:16s} | Track={ev['rmse_target_tracking']:.4f} {ev['satuan_target']} | "
                f"Hold={ev['rmse_target_hold']:.4f} | OS={ev['overshoot_target_pct']:.2f}% | "
                f"Ts={ev['settling_time_s']:.2f}s | CC_Pos={ev['cc_pos_rmse_m']:.4f}m | "
                f"PeakPitch={ev['cc_peak_pitch_deg']:.2f}° | Slew={ev['rms_slew_rate_Ns']:.3f}N/s{extra_tau}"
            )

            m_detail_rows.append({
                "Skenario": sc_id,
                "Deskripsi_Skenario": sp["desc"],
                "Kontroler_ID": ck,
                "Nama_Kontroler": runner.CONTROLLER_NAMES[ck],
                "Satuan_Target": ev["satuan_target"],
                "RMSE_Target_Tracking": round(ev["rmse_target_tracking"], 4),
                "RMSE_Target_Hold": round(ev["rmse_target_hold"], 4),
                "RMSE_Target_Full": round(ev["rmse_target_full"], 4),
                "Overshoot_Target_pct": round(ev["overshoot_target_pct"], 2),
                "Settling_Time_s": round(ev["settling_time_s"], 2),
                "SSE_Akhir": round(ev["sse_akhir"], 4),
                "CrossCoupling_Pos_RMSE_m": round(ev["cc_pos_rmse_m"], 4),
                "CrossCoupling_Max_Pos_m": round(ev["cc_max_pos_m"], 4),
                "CrossCoupling_Peak_Pitch_deg": round(ev["cc_peak_pitch_deg"], 3),
                "CrossCoupling_RMSE_Pitch_deg": round(ev["cc_rmse_pitch_deg"], 3),
                "CrossCoupling_RMSE_Roll_deg": round(ev["cc_rmse_roll_deg"], 3),
                "Peak_Vertical_Wrench_tauZ_N": round(ev["peak_tau_z_N"], 3),
                "Peak_Thrust_N": round(ev["peak_thrust_N"], 3),
                "RMS_Thrust_N": round(ev["rms_thrust_N"], 3),
                "RMS_Slew_Rate_Ns": round(ev["rms_slew_rate_Ns"], 3),
                "Saturasi_pct": round(ev["saturasi_pct"], 2),
            })

    # =========================================================================
    # GROUP B: PROTOCOL CONNECTORS S5 & S6 + 0.0000 m CROSS-VERIFICATION
    # =========================================================================
    print("\n" + "=" * 90)
    print("FASE 2 KELOMPOK B — MENJALANKAN ULANG & VERIFIKASI SILANG S5 DAN S6 (DIFF = 0.0000 m)")
    print("=" * 90)

    ref_s5_s6 = load_reference_s5_s6_rmse(REF_XLSX)
    s_detail_rows = []
    s_map = {}

    for sc_id in ("S5", "S6"):
        sc_cfg = protocol["scenarios"][sc_id]
        dur = float(sc_cfg["duration_s"])
        eta0 = np.array(sc_cfg["initial_condition"]["eta_0"], dtype=float)
        t_ref = sc_cfg["target_reference"]

        if t_ref["mode"] == "circular":
            traj = HelicalTrajectoryGenerator(
                radius_m=t_ref.get("radius_m", 2.0),
                depth_start_m=t_ref.get("depth_start_m", 1.0),
                depth_vel_m_s=t_ref.get("depth_velocity_m_s", 0.05),
                period_s=t_ref.get("period_s", 20.0),
            )
        else:
            traj = TrajectoryGenerator(
                mode=t_ref["mode"],
                t_start=float(t_ref.get("t_start", 1.0)),
                duration=float(t_ref.get("duration", 6.0)),
                eta_init=eta0,
                eta_target=np.array(t_ref["eta_target"], dtype=float),
            )

        curr_model = OceanCurrentModel(scenario=sc_cfg["environmental_current"]["scenario_id"])
        logs_all[sc_id] = {}
        print(f"\n[{sc_id}] {sc_cfg['title']} (T={dur:.0f}s)")

        for ck in CTRL_ORDER:
            execute_single_scenario_run(
                runner=runner,
                ctrl_key=ck,
                scenario_id=sc_id,
                duration_s=dur,
                eta_init=eta0.copy(),
                traj_gen=traj,
                current_model=curr_model,
                save_csv_dir=OUT_DATA_DIR,
            )
            csv_p = os.path.join(OUT_DATA_DIR, f"{sc_id}_{ck}.csv")
            lg = load_logged_csv_full(csv_p)
            logs_all[sc_id][ck] = lg

            sv = evaluate_s5_s6_detail(lg, ref_s5_s6, sc_id, ck)
            assert sv["selisih_verifikasi_m"] == 0.0, f"Cross-check mismatch on {sc_id} {ck}: {sv}"
            s_map[(sc_id, ck)] = sv

            print(
                f"  - {ck:16s} | RMSE_3D={sv['rmse_3d_m']:.4f} m (Rekap_Lama={sv['rekap_lama_rmse_3d_m']:.4f} m, "
                f"Diff={sv['selisih_verifikasi_m']:.4f} m) | Yaw={sv['rmse_yaw_deg']:.2f}° | "
                f"PeakPitch={sv['peak_pitch_deg']:.2f}° | PeakThrust={sv['peak_thrust_N']:.2f}N"
            )

            s_detail_rows.append({
                "Skenario": sc_id,
                "Deskripsi_Skenario": sc_cfg["title"],
                "Kontroler_ID": ck,
                "Nama_Kontroler": runner.CONTROLLER_NAMES[ck],
                "RMSE_3D_m": sv["rmse_3d_m"],
                "Rekap_Lama_RMSE_3D_m": sv["rekap_lama_rmse_3d_m"],
                "Verifikasi_Selisih_m": sv["selisih_verifikasi_m"],
                "RMSE_x_m": sv["rmse_x_m"],
                "RMSE_y_m": sv["rmse_y_m"],
                "RMSE_z_m": sv["rmse_z_m"],
                "RMSE_Roll_deg": sv["rmse_roll_deg"],
                "RMSE_Pitch_deg": sv["rmse_pitch_deg"],
                "Peak_Pitch_deg": sv["peak_pitch_deg"],
                "RMSE_Yaw_deg": sv["rmse_yaw_deg"],
                "Max_Error_3D_m": sv["max_error_3d_m"],
                "SSE_3D_m": sv["sse_3d_m"],
                "Peak_Thrust_N": sv["peak_thrust_N"],
                "RMS_Thrust_N": sv["rms_thrust_N"],
                "RMS_Slew_Rate_Ns": sv["rms_slew_rate_Ns"],
                "Saturasi_pct": sv["saturasi_pct"],
            })

    # =========================================================================
    # SHEET 1: EXECUTIVE SUMMARY ACROSS M1a, M1b, M2a, M2b, M3a, M3b, M4, S5, S6
    # =========================================================================
    summary_rows = []
    for ck in CTRL_ORDER:
        mean_pos_maneuver = float(np.mean([
            m_map[("M1a", ck)]["rmse_target_tracking"],
            m_map[("M1b", ck)]["rmse_target_tracking"],
            m_map[("M2a", ck)]["rmse_target_tracking"],
            m_map[("M2b", ck)]["rmse_target_tracking"],
            m_map[("M4", ck)]["rmse_target_tracking"],
            s_map[("S5", ck)]["rmse_3d_m"],
            s_map[("S6", ck)]["rmse_3d_m"],
        ]))
        mean_slew_sadeng = float(np.mean([
            m_map[("M1b", ck)]["rms_slew_rate_Ns"],
            m_map[("M2b", ck)]["rms_slew_rate_Ns"],
            m_map[("M3b", ck)]["rms_slew_rate_Ns"],
            m_map[("M4", ck)]["rms_slew_rate_Ns"],
            s_map[("S5", ck)]["rms_slew_rate_Ns"],
            s_map[("S6", ck)]["rms_slew_rate_Ns"],
        ]))
        summary_rows.append({
            "Kontroler_ID": ck,
            "Nama_Kontroler": runner.CONTROLLER_NAMES[ck],
            "M1a_SurgeCalm_Track_m": round(m_map[("M1a", ck)]["rmse_target_tracking"], 4),
            "M1b_SurgeSadeng_Track_m": round(m_map[("M1b", ck)]["rmse_target_tracking"], 4),
            "M1b_SurgeSadeng_Hold_m": round(m_map[("M1b", ck)]["rmse_target_hold"], 4),
            "M1b_PeakPitch_deg": round(m_map[("M1b", ck)]["cc_peak_pitch_deg"], 2),
            "M2a_HeaveCalm_Track_m": round(m_map[("M2a", ck)]["rmse_target_tracking"], 4),
            "M2a_Peak_tauZ_N": round(m_map[("M2a", ck)]["peak_tau_z_N"], 2),
            "M2b_HeaveSadeng_Track_m": round(m_map[("M2b", ck)]["rmse_target_tracking"], 4),
            "M2b_HeaveSadeng_OS_pct": round(m_map[("M2b", ck)]["overshoot_target_pct"], 2),
            "M3a_YawCalm_Track_deg": round(m_map[("M3a", ck)]["rmse_target_tracking"], 3),
            "M3b_YawSadeng_Track_deg": round(m_map[("M3b", ck)]["rmse_target_tracking"], 3),
            "M3b_PosDrift_RMSE_m": round(m_map[("M3b", ck)]["cc_pos_rmse_m"], 4),
            "M4_Combined_Track_m": round(m_map[("M4", ck)]["rmse_target_tracking"], 4),
            "M4_Combined_Hold_m": round(m_map[("M4", ck)]["rmse_target_hold"], 4),
            "S5_6DOF_Step_RMSE_m": s_map[("S5", ck)]["rmse_3d_m"],
            "S6_Helix_3D_RMSE_m": s_map[("S6", ck)]["rmse_3d_m"],
            "S6_Helix_Yaw_RMSE_deg": s_map[("S6", ck)]["rmse_yaw_deg"],
            "Rerata_RMSE_Manuver_Posisi_m": round(mean_pos_maneuver, 4),
            "Rerata_Slew_Manuver_Sadeng_Ns": round(mean_slew_sadeng, 3),
        })

    # =========================================================================
    # EXPORT CSVs & 3-SHEET EXCEL WORKBOOK
    # =========================================================================
    def _write_csv(path, rows):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    csv_s1 = os.path.join(OUT_DATA_DIR, "1_Ringkasan_Manuver_6Ctrl.csv")
    csv_s2 = os.path.join(OUT_DATA_DIR, "2_Detail_Gerak_Dasar_M1_M4.csv")
    csv_s3 = os.path.join(OUT_DATA_DIR, "3_Detail_S5_S6_6DOF.csv")

    _write_csv(csv_s1, summary_rows)
    _write_csv(csv_s2, m_detail_rows)
    _write_csv(csv_s3, s_detail_rows)

    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "1_Ringkasan_Manuver_6Ctrl"
    ws2 = wb.create_sheet("2_Detail_Gerak_Dasar_M1_M4")
    ws3 = wb.create_sheet("3_Detail_S5_S6_6DOF")

    for ws, rows, hl_col in [
        (ws1, summary_rows, 1),
        (ws2, m_detail_rows, 3),
        (ws3, s_detail_rows, 3),
    ]:
        headers = list(rows[0].keys())
        ws.append(headers)
        for r in rows:
            ws.append([r[h] for h in headers])
        style_worksheet(ws, highlight_ctrl_col=hl_col)

    wb.save(OUT_XLSX)

    # =========================================================================
    # RENDER ALL 7 300-DPI #FFFFFF FIGURES
    # =========================================================================
    f_paths = {
        "f1": os.path.join(OUT_FIG_DIR, "maneuver_01_M1b_surge_sadeng_axes_coupling.png"),
        "f2": os.path.join(OUT_FIG_DIR, "maneuver_02_M2b_heave_sadeng_axes_thrusters.png"),
        "f3": os.path.join(OUT_FIG_DIR, "maneuver_03_M3b_yaw_sadeng_heading_drift_T1T4.png"),
        "f4": os.path.join(OUT_FIG_DIR, "maneuver_04_M4_combined_sadeng_6dof_axes.png"),
        "f5": os.path.join(OUT_FIG_DIR, "maneuver_05_S5_6dof_step_axes.png"),
        "f6": os.path.join(OUT_FIG_DIR, "maneuver_06_S6_helix_3d_trajectory_and_errors.png"),
        "f7": os.path.join(OUT_FIG_DIR, "maneuver_07_phase2_summary_comparison.png"),
    }

    plot_6dof_grid(
        logs_all["M1b"],
        title="M1b — Gerak Maju Murni (Surge x: 0 → +3.0 m dalam 6.0 s) di Arus Pantai Sadeng (Vc = 0.25 m/s 45°)",
        subtitle="Audit Akurasi Tracking Sumbu x (1–8 s), Tahan Diam (8–20 s), Kopling Pitch (zg = +0.02 m) & Pergeseran Sumbu Non-Target",
        out_path=f_paths["f1"],
        t_split=8.0,
        left_badge="Fase Gerak (1–8 s)",
        right_badge="Fase Tahan Diam (8–20 s)",
    )
    plot_fig2_m2b_heave_and_thrusters(logs_all["M2a"], logs_all["M2b"], runner, f_paths["f2"])
    plot_fig3_m3b_yaw_drift_and_t1t4(logs_all["M3b"], f_paths["f3"])
    plot_6dof_grid(
        logs_all["M4"],
        title="M4_Combined — Gerak Terpadu 4-DOF (dx=+3m, dy=+1.5m, z:1→2.5m, dyaw=+60° dalam 8s) di Arus Sadeng",
        subtitle="Respons Serentak Multi-Sumbu dari Titik Hover Stabil z = 1.0 m Melawan Arus 0.25 m/s 45° NED",
        out_path=f_paths["f4"],
        t_split=10.0,
        left_badge="Manuver Aktif (1–10 s)",
        right_badge="Fase Tahan Diam (10–25 s)",
    )
    plot_6dof_grid(
        logs_all["S5"],
        title="S5 — Protokol Standar 6-DOF Simultaneous Step ([3m, 2m, 4m, 10°, 5°, 45°]) di Arus Pantai Sadeng",
        subtitle="Uji Kopling Silang Penuh Enam Sumbu & Pencegahan Saturasi/Windup pada Transisi Besar 6-DOF",
        out_path=f_paths["f5"],
        t_split=8.0,
        left_badge="Step 6-DOF (1–8 s)",
        right_badge="Regulasi Tunak (8–30 s)",
    )
    plot_fig6_s6_helix_3d_and_errors(logs_all["S6"], f_paths["f6"])
    plot_fig7_phase2_summary_bars(m_map, s_map, f_paths["f7"])

    elapsed = time.time() - t0_wall
    print("\n" + "=" * 90)
    print(f"[SELESAI {elapsed:.1f} s] SELURUH ARTEFAK FASE 2 MANUVER BERHASIL DISIMPAN & DIVERIFIKASI:")
    print(f"  - Workbook Excel : {OUT_XLSX}")
    print(f"  - CSV Sheet 1    : {csv_s1}")
    print(f"  - CSV Sheet 2    : {csv_s2}")
    print(f"  - CSV Sheet 3    : {csv_s3}")
    for k, fp in f_paths.items():
        print(f"  - Figure [{k}]    : {fp}")
    print("=" * 90)


if __name__ == "__main__":
    main()
