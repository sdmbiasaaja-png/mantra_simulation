#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
FULL S1-S9 BENCHMARK SUITE FOR ALL 6 CONTROLLERS (NON-DESTRUCTIVE ORCHESTRATOR)
===============================================================================
Executes the frozen S1-S9 protocol from experiment_protocol_s1_s9.yaml across
all 6 controllers defined in controller_config.yaml:
  1. pid              : Conventional 6-DOF PID (Decoupled SISO)
  2. lqr              : Standard 12-State LQR (Equilibrium Linearized)
  3. lqri             : 18-State MIMO LQR with Integral Action (LQR-I)
  4. smc              : Model-Based 6-DOF Sliding Mode Control (Boundary Layer)
  5. mb_pid           : Nonlinear Model-Based PID (Wu 2018 Virtual Reference)
  6. proposed_ff_lqri : Proposed Fossen Feedforward + LQR-I Feedback

Outputs (without overwriting any legacy data or figures):
  - ./control_benchmarks/data/six_controllers_full/*.csv
  - ./control_benchmarks/data/Rekap_Uji_6_Kontroler_MANTRA.xlsx
  - ./control_benchmarks/figures/six_ctrl_01..05_*.png
===============================================================================
"""

import copy
import csv
import json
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
from control_benchmarks.fossen_benchmark_plant import FossenBenchmarkPlant, wrap_to_pi
from control_benchmarks.trajectory_generator import TrajectoryGenerator
from control_benchmarks.current_model import OceanCurrentModel
from control_benchmarks.benchmark_logger_csv import BenchmarkLoggerCSV
from control_benchmarks.benchmark_metrics import BenchmarkMetrics
from control_benchmarks.ranking_analysis import RankingAnalysis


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


class CustomCurrentModel(OceanCurrentModel):
    """Supports arbitrary randomized NED speed & direction for Monte Carlo S9."""

    def __init__(self, scenario="C1", v_mag=None, dir_deg=None):
        super().__init__(scenario=scenario)
        self.v_mag_override = v_mag
        self.dir_deg_override = dir_deg

    def get_inertial_current(self, t):
        if self.v_mag_override is not None and self.dir_deg_override is not None:
            ang = np.deg2rad(float(self.dir_deg_override))
            vm = float(self.v_mag_override)
            v_c_n = np.array([vm * np.cos(ang), vm * np.sin(ang), 0.0], dtype=float)
            return v_c_n, np.zeros(3, dtype=float)
        return super().get_inertial_current(t)


class HelicalTrajectoryGenerator:
    """Exact C2-continuous 3D Helical trajectory matching Scenario S6 protocol."""

    def __init__(self, radius_m=2.0, depth_start_m=1.0, depth_vel_m_s=0.05, period_s=20.0):
        self.radius = float(radius_m)
        self.z0 = float(depth_start_m)
        self.vz = float(depth_vel_m_s)
        self.omega = 2.0 * np.pi / float(period_s)

    def get_reference(self, t, plant=None):
        w = self.omega
        r = self.radius
        eta_d = np.array([
            r * np.cos(w * t),
            r * np.sin(w * t),
            self.z0 + self.vz * t,
            0.0,
            0.0,
            wrap_to_pi(w * t + np.pi / 2.0),
        ], dtype=float)
        eta_dot_d = np.array([
            -r * w * np.sin(w * t),
            r * w * np.cos(w * t),
            self.vz,
            0.0,
            0.0,
            w,
        ], dtype=float)
        eta_ddot_d = np.array([
            -r * (w ** 2) * np.cos(w * t),
            -r * (w ** 2) * np.sin(w * t),
            0.0,
            0.0,
            0.0,
            0.0,
        ], dtype=float)
        J = plant.kinematics_jacobian(eta_d)
        J_inv = np.linalg.pinv(J)
        nu_d = J_inv @ eta_dot_d
        nu_dot_d = J_inv @ eta_ddot_d
        return eta_d, nu_d, nu_dot_d


def build_perturbed_plant(dt, mass_pct=0.0, added_mass_pct=0.0, lin_damp_pct=0.0, nl_damp_pct=0.0):
    """Create a physical plant with parameter perturbations while keeping controller nominal plant separate."""
    p = FossenBenchmarkPlant(dt=dt)
    m_scale = 1.0 + mass_pct / 100.0
    ma_scale = 1.0 + added_mass_pct / 100.0
    dl_scale = 1.0 + lin_damp_pct / 100.0
    dnl_scale = 1.0 + nl_damp_pct / 100.0

    p.m *= m_scale
    p.W = p.m * p.g_acc
    p.Ix *= m_scale
    p.Iy *= m_scale
    p.Iz *= m_scale

    p.X_udot *= ma_scale
    p.Y_vdot *= ma_scale
    p.Z_wdot *= ma_scale
    p.K_pdot *= ma_scale
    p.M_qdot *= ma_scale
    p.N_rdot *= ma_scale

    p.D_L_diag = p.D_L_diag * dl_scale
    p.D_NL_diag = p.D_NL_diag * dnl_scale

    p.M_RB = p._build_m_rb()
    p.M_A = p._build_m_a()
    p.M = p.M_RB + p.M_A
    p.M_inv = np.linalg.inv(p.M)
    p.G_rot_hover = p._build_hover_restoring_jacobian()
    return p


def execute_single_scenario_run(
    runner: BenchmarkRunner,
    ctrl_key: str,
    scenario_id: str,
    duration_s: float,
    eta_init: np.ndarray,
    traj_gen,
    current_model: OceanCurrentModel,
    true_plant: FossenBenchmarkPlant = None,
    tau_dist: np.ndarray = None,
    noise_cfg: dict = None,
    save_csv_dir: str = None,
):
    dt = runner.dt
    n_intervals = int(round(duration_s / dt))
    time_arr = np.linspace(0.0, duration_s, n_intervals + 1)

    ctrl = runner.instantiate_controller(ctrl_key)
    ctrl_name = runner.CONTROLLER_NAMES[ctrl_key]
    ctrl.reset()
    runner.actuator.reset()

    sim_plant = true_plant if true_plant is not None else runner.plant
    ext_wrench = np.zeros(6, dtype=float) if tau_dist is None else np.array(tau_dist, dtype=float)

    rng = None
    if noise_cfg is not None:
        rng = np.random.default_rng(int(noise_cfg.get("random_seed", 42)))

    logger = BenchmarkLoggerCSV(controller_name=ctrl_name, scenario_id=scenario_id)
    eta = eta_init.copy()
    nu = np.zeros(6, dtype=float)
    diverged = False

    for step_i in range(n_intervals + 1):
        t = time_arr[step_i]
        eta_d, nu_d, nu_dot_d = traj_gen.get_reference(t, runner.plant)
        v_c_n, _ = current_model.get_inertial_current(t)

        if rng is not None:
            eta_meas = eta.copy()
            nu_meas = nu.copy()
            eta_meas[0:3] += rng.normal(0.0, noise_cfg["position_sigma_m"], 3)
            eta_meas[3:6] += rng.normal(0.0, noise_cfg["attitude_sigma_rad"], 3)
            eta_meas[5] = wrap_to_pi(eta_meas[5])
            nu_meas[0:3] += rng.normal(0.0, noise_cfg["velocity_sigma_m_s"], 3)
            nu_meas[3:6] += rng.normal(0.0, noise_cfg["angular_velocity_sigma_rad_s"], 3)
        else:
            eta_meas = eta
            nu_meas = nu

        tau_cmd, tau_raw, _ = ctrl.compute(
            eta_d, nu_d, nu_dot_d, eta_meas, nu_meas, runner.plant, current_ned=None
        )

        if np.isnan(tau_cmd).any() or np.isinf(tau_cmd).any():
            diverged = True
            break

        f_cmd = runner.allocator.allocate(tau_cmd)
        f_act, f_sat, is_sat = runner.actuator.step(f_cmd)
        tau_act = runner.allocator.reconstruct_wrench(f_act)
        ctrl.update_anti_windup(tau_act, tau_cmd)

        logger.log_step(
            t=t, eta=eta, ref_eta=eta_d, nu=nu,
            tau_cmd=tau_cmd, tau_act=tau_act, f_act=f_act,
            current_ned=v_c_n, is_sat=is_sat,
            f_raw=f_cmd, f_sat=f_sat,
        )

        if step_i < n_intervals:
            eta, nu = sim_plant.step_rk4(
                eta=eta, nu=nu, tau=tau_act + ext_wrench, dt=dt,
                ocean_current_model=current_model, t=t,
            )
            if np.isnan(eta).any() or np.isinf(eta).any() or np.linalg.norm(eta[0:3]) > 50.0:
                diverged = True
                break

    log_data = logger.to_numpy_dict()
    if len(log_data["time"]) < 5:
        return {"success": False, "diverged": True}

    csv_path = None
    if save_csv_dir is not None:
        os.makedirs(save_csv_dir, exist_ok=True)
        csv_path = os.path.join(save_csv_dir, f"{scenario_id}_{ctrl_key}.csv")
        logger.save_csv(csv_path)

    metrics = BenchmarkMetrics.evaluate_full_run(
        time_arr=log_data["time"],
        actual_eta=log_data["eta"],
        ref_eta=log_data["ref_eta"],
        thruster_forces=log_data["thrusters"],
        is_sat_arr=log_data["saturation_ratio"],
        f_cmd_forces=log_data.get("f_raw"),
        f_sat_forces=log_data.get("f_sat"),
    )
    # 3D steady-state position error (last 15% of window)
    pos_err_3d = np.linalg.norm(log_data["eta"][:, 0:3] - log_data["ref_eta"][:, 0:3], axis=1)
    last_n = max(5, int(0.15 * len(pos_err_3d)))
    ss_err_3d = float(np.mean(pos_err_3d[-last_n:]))
    metrics["steady_state_error_3d"] = ss_err_3d

    # Total Variation per second (normalized smoothness TV/T across 8 thrusters)
    tv_per_s = float(np.sum(np.abs(np.diff(log_data["thrusters"], axis=0))) / max(1e-6, log_data["time"][-1]))
    metrics["actuator"]["tv_per_sec"] = tv_per_s

    return {
        "success": not diverged,
        "diverged": diverged,
        "controller_key": ctrl_key,
        "controller_name": ctrl_name,
        "scenario_id": scenario_id,
        "csv_path": csv_path,
        "metrics": metrics,
        "log_data": log_data if scenario_id in ("S1", "S3", "S6", "S8") else None,
    }


def run_all_benchmarks():
    t0_wall = time.time()
    protocol_path = os.path.join(BASE_DIR, "config", "experiment_protocol_s1_s9.yaml")
    with open(protocol_path, "r") as f:
        protocol = yaml.safe_load(f)

    out_data_dir = os.path.join(BASE_DIR, "data", "six_controllers_full")
    out_fig_dir = os.path.join(BASE_DIR, "figures")
    os.makedirs(out_data_dir, exist_ok=True)
    os.makedirs(out_fig_dir, exist_ok=True)

    runner = BenchmarkRunner()
    scenarios_cfg = protocol["scenarios"]

    deterministic_ids = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]
    all_results = {}

    print("=" * 84)
    print("EXECUTING S1 - S8 DETERMINISTIC BENCHMARKS ACROSS ALL 6 CONTROLLERS")
    print("=" * 84)

    for sc_id in deterministic_ids:
        sc = scenarios_cfg[sc_id]
        dur = float(sc["duration_s"])
        eta0 = np.array(sc["initial_condition"]["eta_0"], dtype=float)
        t_ref = sc["target_reference"]

        if t_ref["mode"] == "circular":
            traj_gen = HelicalTrajectoryGenerator(
                radius_m=t_ref.get("radius_m", 2.0),
                depth_start_m=t_ref.get("depth_start_m", 1.0),
                depth_vel_m_s=t_ref.get("depth_velocity_m_s", 0.05),
                period_s=t_ref.get("period_s", 20.0),
            )
        else:
            traj_gen = TrajectoryGenerator(
                mode=t_ref["mode"],
                t_start=float(t_ref.get("t_start", 0.5)),
                duration=float(t_ref.get("duration", 6.0)),
                eta_init=eta0,
                eta_target=np.array(t_ref["eta_target"], dtype=float),
            )

        curr_id = sc.get("environmental_current", {}).get("scenario_id", "C0")
        curr_model = OceanCurrentModel(scenario=curr_id)

        tau_dist = sc.get("external_wrench_disturbance", {}).get("tau_dist", None)

        pert = sc.get("parameter_perturbation", {})
        if any(abs(float(v)) > 1e-6 for v in pert.values()):
            true_plant = build_perturbed_plant(
                dt=runner.dt,
                mass_pct=float(pert.get("mass_perturbation_pct", 0.0)),
                added_mass_pct=float(pert.get("added_mass_perturbation_pct", pert.get("mass_perturbation_pct", 0.0))),
                lin_damp_pct=float(pert.get("linear_damping_perturbation_pct", pert.get("damping_perturbation_pct", 0.0))),
                nl_damp_pct=float(pert.get("nonlinear_damping_perturbation_pct", pert.get("damping_perturbation_pct", 0.0))),
            )
        else:
            true_plant = None

        noise_cfg = sc.get("measurement_noise", None)

        all_results[sc_id] = {}
        print(f"\n[{sc_id}] {sc['title']} (T={dur:.0f}s, Current={curr_id})")
        for ck in CTRL_ORDER:
            res = execute_single_scenario_run(
                runner=runner,
                ctrl_key=ck,
                scenario_id=sc_id,
                duration_s=dur,
                eta_init=eta0,
                traj_gen=traj_gen,
                current_model=curr_model,
                true_plant=true_plant,
                tau_dist=tau_dist,
                noise_cfg=noise_cfg,
                save_csv_dir=out_data_dir,
            )
            all_results[sc_id][ck] = res
            m = res["metrics"]
            print(
                f"  - {ck:16s} | RMSE_3D={m['position_3d_rmse']:.4f} m | "
                f"SS_3D={m['steady_state_error_3d']:.4f} m | "
                f"Yaw_RMSE={np.rad2deg(m['tracking_by_dof']['yaw']['rmse']):.2f} deg | "
                f"Slew_RMS={m['actuator']['rms_slew_rate']:.2f} N/s | "
                f"Sat={m['actuator']['actuator_saturation_ratio']*100:.2f}%"
            )

    # =========================================================================
    # SCENARIO S9: 60-RUN PAIRED MONTE CARLO ROBUSTNESS SUITE
    # =========================================================================
    sc9 = scenarios_cfg["S9"]
    n_runs = int(sc9["runs_per_controller"])
    dur_mc = float(sc9["duration_per_run_s"])
    rr = sc9["randomization_ranges"]
    seed_base = int(rr["random_seed_base"])

    print("\n" + "=" * 84)
    print(f"[S9] EXECUTING {n_runs}-RUN PAIRED MONTE CARLO SUITE ({n_runs * len(CTRL_ORDER)} TOTAL RUNS)")
    print("=" * 84)

    mc_rows = []
    mc_summary = {ck: {"rmse_list": [], "ss_list": [], "slew_list": [], "sat_list": [], "pass_strict": 0, "pass_1m": 0} for ck in CTRL_ORDER}

    base_target = np.array([2.0, 1.5, 2.5, 0.0, 0.0, np.deg2rad(30.0)], dtype=float)
    eta0_mc = np.zeros(6, dtype=float)

    for run_idx in range(n_runs):
        rng_case = np.random.default_rng(seed_base + run_idx)
        vc_mag = float(rng_case.uniform(rr["current_velocity_m_s"][0], rr["current_velocity_m_s"][1]))
        vc_dir = float(rng_case.uniform(rr["current_direction_deg"][0], rr["current_direction_deg"][1]))
        m_var = float(rng_case.uniform(rr["mass_variation_pct"][0], rr["mass_variation_pct"][1]))
        d_var = float(rng_case.uniform(rr["damping_variation_pct"][0], rr["damping_variation_pct"][1]))
        jitter = rng_case.uniform(rr["target_jitter_m"][0], rr["target_jitter_m"][1], 3)

        target_mc = base_target.copy()
        target_mc[0:3] += jitter

        mc_plant = build_perturbed_plant(
            dt=runner.dt,
            mass_pct=m_var,
            added_mass_pct=m_var,
            lin_damp_pct=d_var,
            nl_damp_pct=d_var,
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
            res = execute_single_scenario_run(
                runner=runner,
                ctrl_key=ck,
                scenario_id="S9",
                duration_s=dur_mc,
                eta_init=eta0_mc,
                traj_gen=mc_traj,
                current_model=mc_curr,
                true_plant=mc_plant,
                noise_cfg=mc_noise,
                save_csv_dir=None,
            )
            if res.get("success", False):
                m = res["metrics"]
                rmse_3d = m["position_3d_rmse"]
                ss_3d = m["steady_state_error_3d"]
                slew_rms = m["actuator"]["rms_slew_rate"]
                sat_pct = m["actuator"]["actuator_saturation_ratio"] * 100.0
            else:
                rmse_3d = 20.0
                ss_3d = 20.0
                slew_rms = 999.0
                sat_pct = 100.0

            # Engineering pass criteria: converged steady-state error < 0.35 m AND non-chattering slew < 100 N/s
            passed_strict = bool((ss_3d < 0.35) and (slew_rms < 100.0) and res.get("success", False))
            passed_tracking = bool((ss_3d < 0.35) and res.get("success", False))

            mc_summary[ck]["rmse_list"].append(rmse_3d)
            mc_summary[ck]["ss_list"].append(ss_3d)
            mc_summary[ck]["slew_list"].append(slew_rms)
            mc_summary[ck]["sat_list"].append(sat_pct)
            if passed_strict:
                mc_summary[ck]["pass_strict"] += 1
            if passed_tracking:
                mc_summary[ck]["pass_1m"] += 1

            mc_rows.append({
                "run_id": run_idx + 1,
                "controller_key": ck,
                "controller_name": runner.CONTROLLER_NAMES[ck],
                "vc_m_s": round(vc_mag, 4),
                "vc_dir_deg": round(vc_dir, 2),
                "mass_var_pct": round(m_var, 2),
                "damp_var_pct": round(d_var, 2),
                "rmse_3d_m": round(rmse_3d, 5),
                "ss_err_3d_m": round(ss_3d, 5),
                "rms_slew_N_s": round(slew_rms, 3),
                "sat_pct": round(sat_pct, 3),
                "pass_tracking_35cm": int(passed_tracking),
                "pass_engineering_full": int(passed_strict),
            })

    mc_csv_path = os.path.join(out_data_dir, "S9_monte_carlo_360_runs.csv")
    with open(mc_csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(mc_rows[0].keys()))
        writer.writeheader()
        writer.writerows(mc_rows)

    for ck in CTRL_ORDER:
        arr = np.array(mc_summary[ck]["rmse_list"])
        ss_arr = np.array(mc_summary[ck]["ss_list"])
        sl_arr = np.array(mc_summary[ck]["slew_list"])
        print(
            f"  - {ck:16s} | MC RMSE={np.mean(arr):.4f} +- {np.std(arr):.4f} m (P95={np.percentile(arr,95):.4f} m) | "
            f"SS={np.mean(ss_arr):.4f} m | Slew={np.mean(sl_arr):.2f} N/s | "
            f"TrackPass={mc_summary[ck]['pass_1m']/n_runs*100:.1f}% | EngPass={mc_summary[ck]['pass_strict']/n_runs*100:.1f}%"
        )

    # =========================================================================
    # BUILD SCENARIO LOG ROWS & EXECUTIVE REPORT CARD
    # =========================================================================
    scenario_rows = []
    per_sc_nopi = {}
    for sc_id in deterministic_ids:
        kpi_t = RankingAnalysis.extract_kpi_table(all_results[sc_id])
        nopi = RankingAnalysis.compute_normalized_performance_index(kpi_t, w_tracking=0.55, w_effort=0.45)
        ranked_keys = [k for k, _ in sorted(nopi.items(), key=lambda x: x[1]["composite_index"])]
        per_sc_nopi[sc_id] = nopi

        for ck in CTRL_ORDER:
            res = all_results[sc_id][ck]
            m = res["metrics"]
            act = m["actuator"]
            tr_h = m["transient_by_dof"]["heave"]
            tr_s = m["transient_by_dof"]["surge"]
            scenario_rows.append({
                "Skenario": sc_id,
                "Deskripsi_Skenario": scenarios_cfg[sc_id]["title"],
                "Kontroler_ID": ck,
                "Nama_Kontroler": runner.CONTROLLER_NAMES[ck],
                "RMSE_Posisi_3D_m": round(m["position_3d_rmse"], 4),
                "MAE_Posisi_3D_m": round(m["position_3d_mae"], 4),
                "Max_Error_3D_m": round(m["position_3d_max"], 4),
                "Steady_State_Error_3D_m": round(m["steady_state_error_3d"], 4),
                "RMSE_Yaw_deg": round(float(np.rad2deg(m["tracking_by_dof"]["yaw"]["rmse"])), 3),
                "SS_Error_Yaw_deg": round(float(np.rad2deg(m["tracking_by_dof"]["yaw"]["steady_state_error"])), 3),
                "Overshoot_Surge_pct": round(float(tr_s["overshoot"] if tr_s["overshoot_type"] == "percentage" else 0.0), 2),
                "Overshoot_Heave_pct": round(float(tr_h["overshoot"] if tr_h["overshoot_type"] == "percentage" else 0.0), 2),
                "Settling_Time_Heave_s": round(float(tr_h["settling_time"]), 2),
                "Control_Effort_Index_N2s": round(act["control_effort_index"], 2),
                "RMS_Thrust_N": round(act["rms_thrust"], 3),
                "Peak_Thrust_N": round(act["max_thrust"], 3),
                "Actuator_Saturation_pct": round(act["actuator_saturation_ratio"] * 100.0, 2),
                "Command_Saturation_pct": round(act["command_saturation_ratio"] * 100.0, 2),
                "RMS_Slew_Rate_Ns": round(act["rms_slew_rate"], 3),
                "TV_Smoothness_Ns": round(act["tv_per_sec"], 3),
                "NOPI_Score": round(nopi[ck]["composite_index"], 4),
                "Peringkat_Skenario": ranked_keys.index(ck) + 1,
            })

    # Aggregate Final Report Card (Sheet 2)
    summary_raw = {}
    for ck in CTRL_ORDER:
        s1_m = all_results["S1"][ck]["metrics"]
        s3_m = all_results["S3"][ck]["metrics"]
        s4_m = all_results["S4"][ck]["metrics"]
        s6_m = all_results["S6"][ck]["metrics"]
        s7_m = all_results["S7"][ck]["metrics"]
        s8_m = all_results["S8"][ck]["metrics"]

        mean_rmse_s1_s8 = float(np.mean([all_results[s][ck]["metrics"]["position_3d_rmse"] for s in deterministic_ids]))
        mean_ss_s1_s8 = float(np.mean([all_results[s][ck]["metrics"]["steady_state_error_3d"] for s in deterministic_ids]))
        mean_yaw_rmse = float(np.mean([np.rad2deg(all_results[s][ck]["metrics"]["tracking_by_dof"]["yaw"]["rmse"]) for s in deterministic_ids]))
        mean_effort = float(np.mean([all_results[s][ck]["metrics"]["actuator"]["control_effort_index"] for s in deterministic_ids]))
        mean_rms_thrust = float(np.mean([all_results[s][ck]["metrics"]["actuator"]["rms_thrust"] for s in deterministic_ids]))
        mean_sat_pct = float(np.mean([all_results[s][ck]["metrics"]["actuator"]["actuator_saturation_ratio"] * 100.0 for s in deterministic_ids]))
        mean_slew = float(np.mean([all_results[s][ck]["metrics"]["actuator"]["rms_slew_rate"] for s in deterministic_ids]))
        mean_tv = float(np.mean([all_results[s][ck]["metrics"]["actuator"]["tv_per_sec"] for s in deterministic_ids]))

        mc_rmse_arr = np.array(mc_summary[ck]["rmse_list"])
        mc_ss_arr = np.array(mc_summary[ck]["ss_list"])

        summary_raw[ck] = {
            "ck": ck,
            "name": runner.CONTROLLER_NAMES[ck],
            "s1_calm_rmse": s1_m["position_3d_rmse"],
            "s1_calm_ss": s1_m["steady_state_error_3d"],
            "s1_heave_os_pct": s1_m["transient_by_dof"]["heave"]["overshoot"],
            "s1_heave_ts": s1_m["transient_by_dof"]["heave"]["settling_time"],
            "s3_sadeng_rmse": s3_m["position_3d_rmse"],
            "s3_sadeng_ss": s3_m["steady_state_error_3d"],
            "s4_wave_rmse": s4_m["position_3d_rmse"],
            "s6_helix_rmse": s6_m["position_3d_rmse"],
            "s7_mismatch_rmse": s7_m["position_3d_rmse"],
            "s8_noise_slew": s8_m["actuator"]["rms_slew_rate"],
            "mc_rmse_mean": float(np.mean(mc_rmse_arr)),
            "mc_rmse_std": float(np.std(mc_rmse_arr)),
            "mc_rmse_p95": float(np.percentile(mc_rmse_arr, 95)),
            "mc_ss_mean": float(np.mean(mc_ss_arr)),
            "mc_track_pass_pct": mc_summary[ck]["pass_1m"] / n_runs * 100.0,
            "mc_eng_pass_pct": mc_summary[ck]["pass_strict"] / n_runs * 100.0,
            "mean_rmse_all": mean_rmse_s1_s8,
            "mean_ss_all": mean_ss_s1_s8,
            "mean_yaw_rmse": mean_yaw_rmse,
            "mean_effort": mean_effort,
            "mean_rms_thrust": mean_rms_thrust,
            "mean_sat_pct": mean_sat_pct,
            "mean_slew": mean_slew,
            "mean_tv": mean_tv,
        }

    # Compute overall composite NOPI across all scenarios (55% tracking accuracy/robustness, 45% actuator safety/effort)
    track_cols = ["s1_calm_rmse", "s3_sadeng_rmse", "s6_helix_rmse", "s7_mismatch_rmse", "mc_rmse_mean", "mean_ss_all"]
    act_cols = ["mean_effort", "mean_rms_thrust", "mean_sat_pct", "mean_slew", "s8_noise_slew"]
    for ck in CTRL_ORDER:
        t_norm = 0.0
        for c in track_cols:
            vals = [summary_raw[k][c] for k in CTRL_ORDER]
            sp = max(vals) - min(vals) if max(vals) > min(vals) else 1.0
            t_norm += (summary_raw[ck][c] - min(vals)) / sp / len(track_cols)
        a_norm = 0.0
        for c in act_cols:
            vals = [summary_raw[k][c] for k in CTRL_ORDER]
            sp = max(vals) - min(vals) if max(vals) > min(vals) else 1.0
            a_norm += (summary_raw[ck][c] - min(vals)) / sp / len(act_cols)
        summary_raw[ck]["global_nopi"] = 0.55 * t_norm + 0.45 * a_norm

    # Pareto frontier between Mean Tracking RMSE and Mean Slew Rate (Chattering/Effort)
    pareto_set = []
    for k1 in CTRL_ORDER:
        x1, y1 = summary_raw[k1]["mean_rmse_all"], summary_raw[k1]["mean_slew"]
        dom = False
        for k2 in CTRL_ORDER:
            if k1 != k2:
                x2, y2 = summary_raw[k2]["mean_rmse_all"], summary_raw[k2]["mean_slew"]
                if (x2 <= x1 and y2 <= y1) and (x2 < x1 or y2 < y1):
                    dom = True
                    break
        if not dom:
            pareto_set.append(k1)

    sorted_final = sorted(CTRL_ORDER, key=lambda k: summary_raw[k]["global_nopi"])
    summary_rows = []
    for rank_i, ck in enumerate(sorted_final, start=1):
        r = summary_raw[ck]
        summary_rows.append({
            "Peringkat_Akhir": rank_i,
            "Kontroler_ID": ck,
            "Nama_Kontroler": r["name"],
            "S1_Air_Tenang_RMSE_m": round(r["s1_calm_rmse"], 4),
            "S1_Steady_State_Error_m": round(r["s1_calm_ss"], 4),
            "S1_Overshoot_Heave_pct": round(r["s1_heave_os_pct"], 2),
            "S1_Settling_Time_Heave_s": round(r["s1_heave_ts"], 2),
            "S3_Arus_Sadeng_RMSE_m": round(r["s3_sadeng_rmse"], 4),
            "S3_Arus_Sadeng_SSE_m": round(r["s3_sadeng_ss"], 4),
            "S4_Arus_Fluktuatif_RMSE_m": round(r["s4_wave_rmse"], 4),
            "S6_Manuver_Heliks_RMSE_m": round(r["s6_helix_rmse"], 4),
            "S7_Mismatch_Param_RMSE_m": round(r["s7_mismatch_rmse"], 4),
            "Rerata_RMSE_Posisi_S1_S8_m": round(r["mean_rmse_all"], 4),
            "Rerata_RMSE_Yaw_deg": round(r["mean_yaw_rmse"], 3),
            "Rerata_Control_Effort_N2s": round(r["mean_effort"], 2),
            "Rerata_RMS_Thrust_N": round(r["mean_rms_thrust"], 3),
            "Rerata_Saturasi_Aktuator_pct": round(r["mean_sat_pct"], 2),
            "Rerata_Slew_Rate_Chattering_Ns": round(r["mean_slew"], 3),
            "S8_Noise_Chattering_Ns": round(r["s8_noise_slew"], 3),
            "Rerata_TV_Smoothness_Ns": round(r["mean_tv"], 3),
            "MC_60Run_Mean_RMSE_m": round(r["mc_rmse_mean"], 4),
            "MC_60Run_Std_RMSE_m": round(r["mc_rmse_std"], 4),
            "MC_60Run_P95_RMSE_m": round(r["mc_rmse_p95"], 4),
            "MC_Lulus_Tracking_pct": round(r["mc_track_pass_pct"], 1),
            "MC_Lulus_Rekayasa_Aman_pct": round(r["mc_eng_pass_pct"], 1),
            "Pareto_Optimal": "YA" if ck in pareto_set else "TIDAK",
            "Skor_Komposit_NOPI": round(r["global_nopi"], 4),
        })

    # Save CSV exports
    log_csv_path = os.path.join(out_data_dir, "Rekap_Log_Skenario_S1_S8_6Kontroler.csv")
    with open(log_csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(scenario_rows[0].keys()))
        w.writeheader()
        w.writerows(scenario_rows)

    rapor_csv_path = os.path.join(out_data_dir, "Rekap_Rapor_Akhir_6Kontroler.csv")
    with open(rapor_csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    # Save formatted Excel Workbook
    xlsx_path = os.path.join(BASE_DIR, "data", "Rekap_Uji_6_Kontroler_MANTRA.xlsx")
    export_excel_workbook(xlsx_path, scenario_rows, summary_rows, mc_rows)

    # Generate 5 high-resolution figures
    fig_paths = generate_figures(out_fig_dir, all_results, mc_summary, summary_raw, pareto_set, sorted_final)

    elapsed = time.time() - t0_wall
    print("\n" + "=" * 84)
    print(f"ALL S1-S9 BENCHMARKS COMPLETED IN {elapsed:.1f}s!")
    print(f"Excel Workbook : {xlsx_path}")
    print(f"Summary CSV    : {rapor_csv_path}")
    print(f"Scenario CSV   : {log_csv_path}")
    print("=" * 84)
    return xlsx_path, rapor_csv_path, log_csv_path, fig_paths, summary_rows


def _style_worksheet(ws, rows):
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    alt_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    win_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=10, bold=False, color="0F172A")
    bold_font = Font(name="Calibri", size=10, bold=True, color="065F46")
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    headers = list(rows[0].keys())
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = thin_border
    ws.row_dimensions[1].height = 28

    for r_idx, row_dict in enumerate(rows, start=2):
        ws.append([row_dict[h] for h in headers])
        is_winner = (
            row_dict.get("Peringkat_Akhir") == 1
            or row_dict.get("Peringkat_Skenario") == 1
        )
        for c_idx in range(1, len(headers) + 1):
            c = ws.cell(row=r_idx, column=c_idx)
            c.border = thin_border
            if is_winner:
                c.fill = win_fill
                c.font = bold_font
            else:
                if r_idx % 2 == 1:
                    c.fill = alt_fill
                c.font = body_font
            val = c.value
            if isinstance(val, (int, float)):
                c.alignment = Alignment(horizontal="right", vertical="center")
            else:
                c.alignment = Alignment(horizontal="left", vertical="center")

    ws.freeze_panes = "A2"
    for c_idx, h in enumerate(headers, start=1):
        max_len = max([len(str(h))] + [len(str(r[h])) for r in rows[:80]])
        ws.column_dimensions[get_column_letter(c_idx)].width = min(34, max(13, max_len + 3))


def export_excel_workbook(xlsx_path, scenario_rows, summary_rows, mc_rows):
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Log_Skenario_S1_S8"
    _style_worksheet(ws1, scenario_rows)

    ws2 = wb.create_sheet(title="Rapor_Akhir_6_Kontroler")
    _style_worksheet(ws2, summary_rows)

    ws3 = wb.create_sheet(title="Monte_Carlo_S9_360Run")
    _style_worksheet(ws3, mc_rows)

    wb.save(xlsx_path)


def generate_figures(out_fig_dir, all_results, mc_summary, summary_raw, pareto_set, sorted_final):
    plt.rcParams.update({
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.grid": True,
        "grid.alpha": 0.3,
    })
    saved = []

    # 1. S1 Calm Water vs S3 Pantai Sadeng Current 3D Position Error & Yaw Tracking
    fig, axes = plt.subplots(2, 2, figsize=(14, 9), dpi=300)
    for col_i, (sc_id, sc_label) in enumerate([("S1", "S1: Air Tenang (Vc = 0.0 m/s)"), ("S3", "S3: Arus Pantai Sadeng (Vc = 0.25 m/s)")]):
        ax_err = axes[0, col_i]
        ax_z = axes[1, col_i]
        ref_plotted = False
        for ck in CTRL_ORDER:
            ld = all_results[sc_id][ck]["log_data"]
            t = ld["time"]
            err_3d = np.linalg.norm(ld["eta"][:, 0:3] - ld["ref_eta"][:, 0:3], axis=1)
            lw = 2.4 if ck == "proposed_ff_lqri" else 1.5
            ax_err.plot(t, err_3d, label=CTRL_SHORT[ck], color=CTRL_COLORS[ck], linewidth=lw)
            if not ref_plotted:
                ax_z.plot(t, ld["ref_eta"][:, 2], "k--", linewidth=1.3, label="Target Depth z_d")
                ref_plotted = True
            ax_z.plot(t, ld["eta"][:, 2], label=CTRL_SHORT[ck], color=CTRL_COLORS[ck], linewidth=lw)
        ax_err.set_title(f"{sc_label} — Error Posisi 3D ||e_p(t)||")
        ax_err.set_ylabel("3D Position Error [m]")
        ax_err.set_xlabel("Time [s]")
        ax_err.legend(loc="upper right", fontsize=8)
        ax_z.set_title(f"{sc_label} — Pelacakan Kedalaman z(t)")
        ax_z.set_ylabel("Depth NED z [m]")
        ax_z.set_xlabel("Time [s]")
        ax_z.legend(loc="lower right", fontsize=8)
    plt.tight_layout()
    p1 = os.path.join(out_fig_dir, "six_ctrl_01_calm_vs_sadeng_tracking.png")
    fig.savefig(p1, dpi=300)
    plt.close(fig)
    saved.append(p1)

    # 2. S6 Continuous 3D Helical Trajectory Tracking
    fig = plt.figure(figsize=(14, 6.2), dpi=300)
    ax3d = fig.add_subplot(1, 2, 1, projection="3d")
    ax_xy = fig.add_subplot(1, 2, 2)
    ref_ld = all_results["S6"]["proposed_ff_lqri"]["log_data"]
    ax3d.plot(ref_ld["ref_eta"][:, 0], ref_ld["ref_eta"][:, 1], ref_ld["ref_eta"][:, 2], "k--", linewidth=1.8, label="Referensi Heliks")
    ax_xy.plot(ref_ld["ref_eta"][:, 1], ref_ld["ref_eta"][:, 0], "k--", linewidth=1.8, label="Referensi Heliks")
    for ck in CTRL_ORDER:
        ld = all_results["S6"][ck]["log_data"]
        lw = 2.3 if ck == "proposed_ff_lqri" else 1.3
        ax3d.plot(ld["eta"][:, 0], ld["eta"][:, 1], ld["eta"][:, 2], color=CTRL_COLORS[ck], linewidth=lw, label=CTRL_SHORT[ck])
        ax_xy.plot(ld["eta"][:, 1], ld["eta"][:, 0], color=CTRL_COLORS[ck], linewidth=lw, label=CTRL_SHORT[ck])
    ax3d.invert_zaxis()
    ax3d.set_title("S6: Lintasan Heliks 3D di Bawah Arus 0.25 m/s")
    ax3d.set_xlabel("North x [m]")
    ax3d.set_ylabel("East y [m]")
    ax3d.set_zlabel("Depth z [m]")
    ax3d.legend(loc="upper left", fontsize=7.5)
    ax_xy.set_title("S6: Proyeksi Horizontal (East-North) & Drift Arus")
    ax_xy.set_xlabel("East y [m]")
    ax_xy.set_ylabel("North x [m]")
    ax_xy.axis("equal")
    ax_xy.legend(loc="lower right", fontsize=8)
    plt.tight_layout()
    p2 = os.path.join(out_fig_dir, "six_ctrl_02_helical_3d_trajectory_S6.png")
    fig.savefig(p2, dpi=300)
    plt.close(fig)
    saved.append(p2)

    # 3. S8 Sensor Noise & Thruster Chattering Sensitivity
    fig, axes = plt.subplots(2, 1, figsize=(13, 7.5), dpi=300)
    for ck in ["smc", "pid", "lqri", "mb_pid", "proposed_ff_lqri"]:
        ld = all_results["S8"][ck]["log_data"]
        alpha = 0.55 if ck == "smc" else 0.90
        lw = 2.0 if ck == "proposed_ff_lqri" else 1.1
        axes[0].plot(ld["time"], ld["thrusters"][:, 0], color=CTRL_COLORS[ck], alpha=alpha, linewidth=lw, label=f"{CTRL_SHORT[ck]} (T1)")
    axes[0].set_title("S8: Gaya Aktuator Thruster T1 di Bawah Derau Sensor (Uji Chattering)")
    axes[0].set_ylabel("Thrust Force T1 [N]")
    axes[0].set_xlabel("Time [s]")
    axes[0].legend(loc="upper right", ncol=3, fontsize=8.5)

    slew_vals = [all_results["S8"][ck]["metrics"]["actuator"]["rms_slew_rate"] for ck in CTRL_ORDER]
    bars = axes[1].bar([CTRL_SHORT[ck] for ck in CTRL_ORDER], slew_vals, color=[CTRL_COLORS[ck] for ck in CTRL_ORDER], edgecolor="#0F172A")
    axes[1].set_title("S8: Perbandingan RMS Slew Rate Gaya Thruster df/dt [N/s] (Semakin Kecil = Semakin Aman bagi ESC/Motor)")
    axes[1].set_ylabel("RMS Slew Rate [N/s]")
    for b, v in zip(bars, slew_vals):
        axes[1].text(b.get_x() + b.get_width() / 2, v + max(slew_vals) * 0.02, f"{v:.1f} N/s", ha="center", va="bottom", fontsize=9, fontweight="bold")
    plt.tight_layout()
    p3 = os.path.join(out_fig_dir, "six_ctrl_03_actuator_chattering_S8.png")
    fig.savefig(p3, dpi=300)
    plt.close(fig)
    saved.append(p3)

    # 4. S9 Monte Carlo 60-Run Boxplot
    fig, axes = plt.subplots(1, 2, figsize=(14, 6), dpi=300)
    data_mc = [mc_summary[ck]["rmse_list"] for ck in CTRL_ORDER]
    bp = axes[0].boxplot(data_mc, labels=[CTRL_SHORT[ck] for ck in CTRL_ORDER], patch_artist=True, showmeans=True)
    for patch, ck in zip(bp["boxes"], CTRL_ORDER):
        patch.set_facecolor(CTRL_COLORS[ck])
        patch.set_alpha(0.75)
    axes[0].set_title("S9: Distribusi 3D RMSE pada 60-Run Monte Carlo Acak")
    axes[0].set_ylabel("3D Position RMSE [m]")
    axes[0].tick_params(axis="x", rotation=20)

    # Zoomed panel excluding standard LQR if LQR has large steady-state offset
    non_lqr = [ck for ck in CTRL_ORDER if ck != "lqr"]
    data_zoom = [mc_summary[ck]["ss_list"] for ck in non_lqr]
    bp2 = axes[1].boxplot(data_zoom, labels=[CTRL_SHORT[ck] for ck in non_lqr], patch_artist=True, showmeans=True)
    for patch, ck in zip(bp2["boxes"], non_lqr):
        patch.set_facecolor(CTRL_COLORS[ck])
        patch.set_alpha(0.75)
    axes[1].set_title("S9: Zoom Steady-State Error 3D (5 Kontroler dengan Aksi Integral / Robust)")
    axes[1].set_ylabel("3D Steady-State Error [m]")
    axes[1].tick_params(axis="x", rotation=20)
    plt.tight_layout()
    p4 = os.path.join(out_fig_dir, "six_ctrl_04_monte_carlo_60runs_boxplot_S9.png")
    fig.savefig(p4, dpi=300)
    plt.close(fig)
    saved.append(p4)

    # 5. Pareto Trade-off & Global NOPI Ranking
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.8), dpi=300)
    for ck in CTRL_ORDER:
        x = summary_raw[ck]["mean_rmse_all"]
        y = summary_raw[ck]["mean_slew"]
        mk = "*" if ck in pareto_set else "o"
        sz = 220 if ck == "proposed_ff_lqri" else 120
        axes[0].scatter(x, y, s=sz, marker=mk, color=CTRL_COLORS[ck], edgecolors="#0F172A", linewidths=1.2, zorder=5)
        axes[0].annotate(CTRL_SHORT[ck], (x, y), textcoords="offset points", xytext=(7, 6), fontsize=8.5, fontweight="bold")
    axes[0].set_title("Peta Trade-Off Pareto: Akurasi Tracking vs Kehalusan Aktuator")
    axes[0].set_xlabel("Rerata 3D Position RMSE S1–S8 [m] (Kiri = Lebih Presisi)")
    axes[0].set_ylabel("Rerata RMS Slew Rate [N/s] (Bawah = Lebih Halus / Anti-Chattering)")

    nopi_vals = [summary_raw[ck]["global_nopi"] for ck in sorted_final]
    b2 = axes[1].barh([CTRL_SHORT[ck] for ck in sorted_final], nopi_vals, color=[CTRL_COLORS[ck] for ck in sorted_final], edgecolor="#0F172A")
    axes[1].invert_yaxis()
    axes[1].set_title("Peringkat Akhir Komposit NOPI (Semakin Kecil = Juara Umum)")
    axes[1].set_xlabel("Normalized Overall Performance Index (NOPI)")
    for b, v in zip(b2, nopi_vals):
        axes[1].text(v + 0.01, b.get_y() + b.get_height() / 2, f"{v:.4f}", va="center", fontsize=9, fontweight="bold")
    plt.tight_layout()
    p5 = os.path.join(out_fig_dir, "six_ctrl_05_pareto_and_nopi_ranking.png")
    fig.savefig(p5, dpi=300)
    plt.close(fig)
    saved.append(p5)

    return saved


if __name__ == "__main__":
    run_all_benchmarks()
