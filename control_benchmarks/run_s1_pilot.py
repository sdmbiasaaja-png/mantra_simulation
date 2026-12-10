#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
S1 PILOT EXECUTION & BASELINE PERFORMANCE VALIDATION
===============================================================================
Executes Scenario S1 (Station Keeping in Calm Water, V_c = 0.0 m/s)
across all 6 frozen benchmark controllers:
1. Conventional 6-DOF PID
2. Standard 12-State LQR
3. 18-State LQR-I
4. Model-Based SMC
5. Nonlinear Model-Based PID
6. Proposed Fossen Feedforward + LQR-I Feedback

Generates:
- 6 CSV datasets in control_benchmarks/data/ (S1_*.csv)
- Comprehensive metric analysis across tracking, effort, actuator, and energy
- Publication-quality comparative figures in control_benchmarks/figures/
===============================================================================
"""

import os
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Ensure control_benchmarks is discoverable
base_dir = os.path.dirname(os.path.abspath(__file__))
ws_dir = os.path.abspath(os.path.join(base_dir, '..'))
if ws_dir not in sys.path:
    sys.path.insert(0, ws_dir)
if base_dir not in sys.path:
    sys.path.insert(0, base_dir)

from control_benchmarks.benchmark_runner import BenchmarkRunner
from control_benchmarks.benchmark_metrics import BenchmarkMetrics, wrap_to_pi


def compute_t200_electrical_energy(time_arr, thruster_forces):
    """
    Compute BlueRobotics T200 electrical power and total electrical energy.
    Parameters (16V nominal 4S LiPo battery):
      P_idle = 1.6 W (quiescent ESC + motor power per channel)
      k1 = 1.10 W/N (linear back-EMF / electromechanical torque component)
      k2 = 0.152 W/N^2 (ohmic stator copper loss I^2*R and hydrodynamic loading)
    Total Power: P_tot(t) = sum_{i=1}^8 (P_idle + k1*|f_i| + k2*f_i^2)
    Total Energy: E_elec = integral P_tot(t) dt [J]
    """
    dt = np.mean(np.diff(time_arr))
    abs_f = np.abs(thruster_forces)
    sq_f = thruster_forces ** 2
    
    # Power per thruster channel [W]
    p_per_thruster = 1.6 + 1.10 * abs_f + 0.152 * sq_f
    p_total_profile = np.sum(p_per_thruster, axis=1) # [W] over time
    
    # Integrated electrical energy
    e_elec_joules = float(np.trapz(p_total_profile, time_arr))
    e_elec_wh = float(e_elec_joules / 3600.0)
    
    p_mean = float(np.mean(p_total_profile))
    p_peak = float(np.max(p_total_profile))
    
    return {
        'e_elec_joules': e_elec_joules,
        'e_elec_wh': e_elec_wh,
        'p_mean_w': p_mean,
        'p_peak_w': p_peak,
        'p_profile': p_total_profile
    }


def compute_total_variation(thruster_forces):
    """
    Total Variation (TV) of thruster command/force:
    TV = sum_{k=1}^{N-1} sum_{i=1}^8 |f_i[k] - f_i[k-1]|
    Measures high-frequency jitter / thruster activity.
    """
    diffs = np.abs(np.diff(thruster_forces, axis=0))
    return float(np.sum(diffs))


def execute_s1_pilot():
    runner = BenchmarkRunner()
    
    # Scenario S1 definition
    scenario_id = 'S1'
    t_span = 30.0
    eta_init = np.zeros(6, dtype=float)
    eta_target = np.array([2.0, 1.5, 2.5, 0.0, 0.0, np.deg2rad(30.0)], dtype=float)
    current_scenario = 'C0'  # Calm water (0.0 m/s)
    
    controllers = ['pid', 'lqr', 'lqri', 'smc', 'mb_pid', 'proposed_ff_lqri']
    results = {}
    time_series = {}
    
    print("=" * 80)
    print("EXECUTING SCENARIO S1: STATION KEEPING IN CALM WATER (30.0 s, Vc = 0.0 m/s)")
    print("=" * 80)
    
    for key in controllers:
        c_name = runner.CONTROLLER_NAMES[key]
        print(f"--> Simulating {key.upper():16s} ({c_name})...", end=" ", flush=True)
        res = runner.run_simulation(
            ctrl_key=key,
            scenario_id=scenario_id,
            t_span=t_span,
            eta_init=eta_init,
            eta_target=eta_target,
            current_scenario=current_scenario,
            save_csv=True
        )
        
        if not res['success']:
            print(f"FAILED! Error: {res.get('error')}")
            return None
        
        print("SUCCESS")
        results[key] = res
        
        # Load time series from saved CSV to verify raw CSV integrity
        csv_path = res['csv_path']
        data = np.genfromtxt(csv_path, delimiter=',', skip_header=1)
        t = data[:, 0]
        eta = data[:, 1:7]
        ref_eta = data[:, 7:13]
        nu = data[:, 13:19]
        tau_cmd = data[:, 19:25]
        tau_act = data[:, 25:31]
        f_act = data[:, 31:39]
        curr = data[:, 39:42]
        err_6 = data[:, 42:48]
        pos_3d_err = data[:, 48]
        sat_ratio = data[:, 49]
        f_cmd = data[:, 50:58]
        e_clip_step = data[:, 58]
        e_lag_step = data[:, 59]
        
        # Compute electrical energy
        energy_metrics = compute_t200_electrical_energy(t, f_act)
        tv = compute_total_variation(f_act)
        
        # Orientation RMSE and Max orientation error in degrees
        att_err_rad = err_6[:, 3:6]
        att_rmse_deg = float(np.rad2deg(np.sqrt(np.mean(np.sum(att_err_rad ** 2, axis=1)))))
        att_max_deg = float(np.rad2deg(np.max(np.linalg.norm(att_err_rad, axis=1))))
        
        time_series[key] = {
            'time': t,
            'eta': eta,
            'ref_eta': ref_eta,
            'nu': nu,
            'tau_cmd': tau_cmd,
            'tau_act': tau_act,
            'f_act': f_act,
            'f_cmd': f_cmd,
            'err_6': err_6,
            'pos_3d_err': pos_3d_err,
            'e_clip_step': e_clip_step,
            'e_lag_step': e_lag_step,
            'energy': energy_metrics,
            'tv': tv,
            'att_rmse_deg': att_rmse_deg,
            'att_max_deg': att_max_deg
        }
    
    print("=" * 80)
    print("ALL 6 CONTROLLERS EXECUTED SUCCESSFULLY ON S1")
    print("=" * 80)
    
    return results, time_series


def generate_s1_publication_figures(time_series, figures_dir):
    os.makedirs(figures_dir, exist_ok=True)
    
    ctrl_keys = ['pid', 'lqr', 'lqri', 'smc', 'mb_pid', 'proposed_ff_lqri']
    labels = {
        'pid': 'PID (Decoupled)',
        'lqr': 'Standard LQR',
        'lqri': 'LQR-I',
        'smc': 'Model-Based SMC',
        'mb_pid': 'Nonlinear MB-PID',
        'proposed_ff_lqri': 'Proposed FF+LQR-I'
    }
    colors = {
        'pid': '#1f77b4',
        'lqr': '#ff7f0e',
        'lqri': '#2ca02c',
        'smc': '#d62728',
        'mb_pid': '#9467bd',
        'proposed_ff_lqri': '#17becf'
    }
    
    t = time_series['pid']['time']
    ref_eta = time_series['pid']['ref_eta']
    
    # -------------------------------------------------------------------------
    # FIGURE 1: 3D Position Tracking (X, Y, Z vs Time)
    # -------------------------------------------------------------------------
    fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    dof_names = ['X (Surge)', 'Y (Sway)', 'Z (Heave)']
    units = ['m', 'm', 'm']
    
    for i in range(3):
        axes[i].plot(t, ref_eta[:, i], 'k--', linewidth=2.0, label='Target Reference' if i == 0 else "")
        for k in ctrl_keys:
            axes[i].plot(t, time_series[k]['eta'][:, i], color=colors[k], linewidth=1.5,
                         label=labels[k] if i == 0 else "")
        axes[i].set_ylabel(f"{dof_names[i]} [{units[i]}]", fontsize=11, fontweight='bold')
        axes[i].grid(True, linestyle=':', alpha=0.6)
        axes[i].set_xlim([0, 30.0])
    
    axes[0].set_title("Scenario S1: BlueROV2 Heavy 3D Position Tracking in Calm Water", fontsize=13, fontweight='bold')
    axes[0].legend(loc='upper left', ncol=3, fontsize=9, framealpha=0.9)
    axes[2].set_xlabel("Time [s]", fontsize=11, fontweight='bold')
    plt.tight_layout()
    fig1_path = os.path.join(figures_dir, "s1_position_3d_tracking.png")
    fig.savefig(fig1_path, dpi=300)
    plt.close(fig)
    print(f"Generated: {fig1_path}")
    
    # -------------------------------------------------------------------------
    # FIGURE 2: Attitude Tracking (Roll, Pitch, Yaw vs Time)
    # -------------------------------------------------------------------------
    fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    att_names = ['Roll ($\\phi$)', 'Pitch ($\\theta$)', 'Yaw ($\\psi$)']
    
    for i in range(3):
        idx = 3 + i
        axes[i].plot(t, np.rad2deg(ref_eta[:, idx]), 'k--', linewidth=2.0, label='Target Reference' if i == 0 else "")
        for k in ctrl_keys:
            axes[i].plot(t, np.rad2deg(time_series[k]['eta'][:, idx]), color=colors[k], linewidth=1.5,
                         label=labels[k] if i == 0 else "")
        axes[i].set_ylabel(f"{att_names[i]} [deg]", fontsize=11, fontweight='bold')
        axes[i].grid(True, linestyle=':', alpha=0.6)
        axes[i].set_xlim([0, 30.0])
    
    axes[0].set_title("Scenario S1: BlueROV2 Heavy Attitude Response in Calm Water", fontsize=13, fontweight='bold')
    axes[0].legend(loc='upper right', ncol=3, fontsize=9, framealpha=0.9)
    axes[2].set_xlabel("Time [s]", fontsize=11, fontweight='bold')
    plt.tight_layout()
    fig2_path = os.path.join(figures_dir, "s1_attitude_tracking.png")
    fig.savefig(fig2_path, dpi=300)
    plt.close(fig)
    print(f"Generated: {fig2_path}")
    
    # -------------------------------------------------------------------------
    # FIGURE 3: Tracking Errors (3D Position Error & Yaw Error)
    # -------------------------------------------------------------------------
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    for k in ctrl_keys:
        axes[0].plot(t, time_series[k]['pos_3d_err'], color=colors[k], linewidth=1.5, label=labels[k])
        axes[1].plot(t, np.rad2deg(time_series[k]['err_6'][:, 5]), color=colors[k], linewidth=1.5, label=labels[k])
        
    axes[0].set_ylabel("3D Position Error [m]", fontsize=11, fontweight='bold')
    axes[0].set_title("Scenario S1: Tracking Error Evolution (3D Position & Heading)", fontsize=13, fontweight='bold')
    axes[0].grid(True, linestyle=':', alpha=0.6)
    axes[0].set_xlim([0, 30.0])
    axes[0].legend(loc='upper right', ncol=3, fontsize=9, framealpha=0.9)
    
    axes[1].set_ylabel("Yaw Error [deg]", fontsize=11, fontweight='bold')
    axes[1].set_xlabel("Time [s]", fontsize=11, fontweight='bold')
    axes[1].grid(True, linestyle=':', alpha=0.6)
    axes[1].set_xlim([0, 30.0])
    
    plt.tight_layout()
    fig3_path = os.path.join(figures_dir, "s1_tracking_errors.png")
    fig.savefig(fig3_path, dpi=300)
    plt.close(fig)
    print(f"Generated: {fig3_path}")
    
    # -------------------------------------------------------------------------
    # FIGURE 4: 8-Thruster Forces (T1 to T8) for Proposed FF+LQR-I and Conventional PID
    # -------------------------------------------------------------------------
    fig, axes = plt.subplots(4, 2, figsize=(12, 10), sharex=True)
    th_axes = axes.flatten()
    
    for i in range(8):
        th_axes[i].plot(t, time_series['pid']['f_act'][:, i], color=colors['pid'], linewidth=1.4, label='PID')
        th_axes[i].plot(t, time_series['lqri']['f_act'][:, i], color=colors['lqri'], linewidth=1.4, label='LQR-I')
        th_axes[i].plot(t, time_series['smc']['f_act'][:, i], color=colors['smc'], linewidth=1.4, label='SMC')
        th_axes[i].plot(t, time_series['proposed_ff_lqri']['f_act'][:, i], color=colors['proposed_ff_lqri'], linewidth=1.6, label='Proposed FF+LQR-I')
        th_axes[i].axhline(40.0, color='r', linestyle='--', alpha=0.5)
        th_axes[i].axhline(-40.0, color='r', linestyle='--', alpha=0.5)
        role = "Horizontal Vectored" if i < 4 else "Vertical (+2N Buoyancy Trim)"
        th_axes[i].set_title(f"Thruster T{i+1} ({role})", fontsize=10, fontweight='bold')
        th_axes[i].set_ylabel("Thrust [N]", fontsize=9)
        th_axes[i].set_ylim([-45, 45])
        th_axes[i].grid(True, linestyle=':', alpha=0.6)
        if i == 0:
            th_axes[i].legend(loc='upper right', fontsize=8)
    
    th_axes[6].set_xlabel("Time [s]", fontsize=10, fontweight='bold')
    th_axes[7].set_xlabel("Time [s]", fontsize=10, fontweight='bold')
    fig.suptitle("Scenario S1: 8-Thruster Actual Force Allocation Comparison", fontsize=13, fontweight='bold')
    plt.tight_layout()
    fig4_path = os.path.join(figures_dir, "s1_thruster_forces_8ch.png")
    fig.savefig(fig4_path, dpi=300)
    plt.close(fig)
    print(f"Generated: {fig4_path}")
    
    # -------------------------------------------------------------------------
    # FIGURE 5: Commanded vs Actual Thrust (f_raw vs f_sat vs f_act)
    # Demonstrates clipping and actuator lag on vertical Thruster T5
    # -------------------------------------------------------------------------
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    
    # PID on T5
    axes[0].plot(t, time_series['pid']['f_cmd'][:, 4], 'k--', linewidth=1.5, label='Command Thrust $f_{raw}$')
    axes[0].plot(t, np.clip(time_series['pid']['f_cmd'][:, 4], -40, 40), 'g:', linewidth=2.0, label='Saturated Thrust $f_{sat}$')
    axes[0].plot(t, time_series['pid']['f_act'][:, 4], color=colors['pid'], linewidth=1.8, label='Actual Thrust $f_{act}$ (Lagged)')
    axes[0].axhline(40.0, color='r', linestyle='--', alpha=0.5, label='Thruster Limit $\pm 40$ N')
    axes[0].axhline(-40.0, color='r', linestyle='--', alpha=0.5)
    axes[0].set_title("Conventional PID: Vertical Thruster T5 Command vs Actual Response", fontsize=11, fontweight='bold')
    axes[0].set_ylabel("Thrust [N]", fontsize=10, fontweight='bold')
    axes[0].grid(True, linestyle=':', alpha=0.6)
    axes[0].legend(loc='upper right', fontsize=9)
    axes[0].set_ylim([-45, 45])
    
    # Proposed FF+LQR-I on T5
    axes[1].plot(t, time_series['proposed_ff_lqri']['f_cmd'][:, 4], 'k--', linewidth=1.5, label='Command Thrust $f_{raw}$')
    axes[1].plot(t, np.clip(time_series['proposed_ff_lqri']['f_cmd'][:, 4], -40, 40), 'g:', linewidth=2.0, label='Saturated Thrust $f_{sat}$')
    axes[1].plot(t, time_series['proposed_ff_lqri']['f_act'][:, 4], color=colors['proposed_ff_lqri'], linewidth=1.8, label='Actual Thrust $f_{act}$')
    axes[1].axhline(40.0, color='r', linestyle='--', alpha=0.5)
    axes[1].axhline(-40.0, color='r', linestyle='--', alpha=0.5)
    axes[1].set_title("Proposed FF+LQR-I: Vertical Thruster T5 Command vs Actual Response", fontsize=11, fontweight='bold')
    axes[1].set_ylabel("Thrust [N]", fontsize=10, fontweight='bold')
    axes[1].set_xlabel("Time [s]", fontsize=10, fontweight='bold')
    axes[1].grid(True, linestyle=':', alpha=0.6)
    axes[1].set_ylim([-45, 45])
    
    plt.tight_layout()
    fig5_path = os.path.join(figures_dir, "s1_command_vs_actual_thrust.png")
    fig.savefig(fig5_path, dpi=300)
    plt.close(fig)
    print(f"Generated: {fig5_path}")
    
    # -------------------------------------------------------------------------
    # FIGURE 6: Comparative Performance Bar Chart across All 6 Controllers
    # (3D RMSE, Settling Time, Control Effort Index, Electrical Energy)
    # -------------------------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    c_labels = [labels[k] for k in ctrl_keys]
    c_colors = [colors[k] for k in ctrl_keys]
    
    rmse_vals = [time_series[k]['pos_3d_err'].mean() for k in ctrl_keys] # or RMSE
    rmse_vals = [np.sqrt(np.mean(time_series[k]['pos_3d_err']**2)) for k in ctrl_keys]
    cei_vals = [results[k]['metrics']['actuator']['control_effort_index'] for k in ctrl_keys]
    energy_vals = [time_series[k]['energy']['e_elec_joules'] for k in ctrl_keys]
    ts_vals = [results[k]['metrics']['transient_by_dof']['heave']['settling_time'] for k in ctrl_keys]
    
    y_pos = np.arange(len(ctrl_keys))
    
    # 1. RMSE 3D
    axes[0, 0].barh(y_pos, rmse_vals, color=c_colors, alpha=0.85, edgecolor='k')
    axes[0, 0].set_yticks(y_pos)
    axes[0, 0].set_yticklabels(c_labels, fontsize=9, fontweight='bold')
    axes[0, 0].set_xlabel("3D Position RMSE [m]", fontsize=10, fontweight='bold')
    axes[0, 0].set_title("A. Tracking Accuracy (Lower is Better)", fontsize=11, fontweight='bold')
    axes[0, 0].grid(True, linestyle=':', alpha=0.6, axis='x')
    for i, v in enumerate(rmse_vals):
        axes[0, 0].text(v + 0.005, i, f"{v:.4f} m", va='center', fontsize=8)
        
    # 2. Control Effort Index
    axes[0, 1].barh(y_pos, cei_vals, color=c_colors, alpha=0.85, edgecolor='k')
    axes[0, 1].set_yticks(y_pos)
    axes[0, 1].set_yticklabels([])
    axes[0, 1].set_xlabel("Control Effort Index [$N^2 s$]", fontsize=10, fontweight='bold')
    axes[0, 1].set_title("B. Actuator Demand (Lower is Better)", fontsize=11, fontweight='bold')
    axes[0, 1].grid(True, linestyle=':', alpha=0.6, axis='x')
    for i, v in enumerate(cei_vals):
        axes[0, 1].text(v + 15.0, i, f"{v:.1f}", va='center', fontsize=8)
        
    # 3. Settling Time Heave
    axes[1, 0].barh(y_pos, ts_vals, color=c_colors, alpha=0.85, edgecolor='k')
    axes[1, 0].set_yticks(y_pos)
    axes[1, 0].set_yticklabels(c_labels, fontsize=9, fontweight='bold')
    axes[1, 0].set_xlabel("Heave Settling Time $t_s$ [s]", fontsize=10, fontweight='bold')
    axes[1, 0].set_title("C. Transient Response (Lower is Better)", fontsize=11, fontweight='bold')
    axes[1, 0].grid(True, linestyle=':', alpha=0.6, axis='x')
    for i, v in enumerate(ts_vals):
        axes[1, 0].text(v + 0.3, i, f"{v:.2f} s", va='center', fontsize=8)
        
    # 4. Electrical Energy
    axes[1, 1].barh(y_pos, energy_vals, color=c_colors, alpha=0.85, edgecolor='k')
    axes[1, 1].set_yticks(y_pos)
    axes[1, 1].set_yticklabels([])
    axes[1, 1].set_xlabel("Electrical Energy [Joules]", fontsize=10, fontweight='bold')
    axes[1, 1].set_title("D. Battery Energy Consumption (Lower is Better)", fontsize=11, fontweight='bold')
    axes[1, 1].grid(True, linestyle=':', alpha=0.6, axis='x')
    for i, v in enumerate(energy_vals):
        axes[1, 1].text(v + 5.0, i, f"{v:.1f} J", va='center', fontsize=8)
        
    fig.suptitle("Scenario S1: 6-Controller Comprehensive Benchmark Performance Comparison", fontsize=13, fontweight='bold')
    plt.tight_layout()
    fig6_path = os.path.join(figures_dir, "s1_controller_performance_summary.png")
    fig.savefig(fig6_path, dpi=300)
    plt.close(fig)
    print(f"Generated: {fig6_path}")


if __name__ == "__main__":
    res_tuple = execute_s1_pilot()
    if res_tuple is not None:
        results, time_series = res_tuple
        figures_dir = os.path.join(base_dir, "figures")
        generate_s1_publication_figures(time_series, figures_dir)
        print("\nAll S1 Pilot Tasks Completed Successfully!")
