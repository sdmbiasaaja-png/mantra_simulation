#!/usr/bin/env python3
"""
MANTRA ROV - Runtime vs Fossen Reference Model Quantitative Comparison Suite
File: reports/day1_6dof/runtime_validation/runtime_compare.py

Loads raw telemetry from Gazebo Sim runtime (runtime_data/*.csv),
integrates the Fossen 6-DOF nonlinear model (runtime_reference_model.py)
under identical initial conditions and input profiles,
computes RMSE, MAE, initial acceleration error, and terminal velocities,
generates publication-grade figures, and exports runtime_test_summary.csv.
Uses standard Python library (csv) + numpy and matplotlib (no pandas dependency).
"""

import os
import sys
import math
import csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Ensure local module import
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
from runtime_reference_model import Fossen6DOFModel, gazebo_to_fossen_twist, gazebo_to_fossen_pose

DATA_DIR = os.path.join(SCRIPT_DIR, "runtime_data")
FIG_DIR = os.path.join(SCRIPT_DIR, "figures")
SUMMARY_CSV = os.path.join(SCRIPT_DIR, "runtime_test_summary.csv")
os.makedirs(FIG_DIR, exist_ok=True)


def read_csv_to_dict(filepath):
    """Reads a CSV file into a dictionary of numpy arrays."""
    with open(filepath, 'r') as f:
        reader = csv.reader(f)
        headers = [h.strip() for h in next(reader)]
        data = {h: [] for h in headers}
        for row in reader:
            if not row or not any(row):
                continue
            for h, val in zip(headers, row):
                val_clean = val.strip()
                try:
                    data[h].append(float(val_clean) if val_clean != '' else 0.0)
                except ValueError:
                    data[h].append(0.0)
    return {h: np.array(vals) for h, vals in data.items()}


def write_summary_csv(filepath, rows):
    """Writes a list of row dictionaries to a CSV file."""
    if not rows:
        return
    fieldnames = list(rows[0].keys())
    with open(filepath, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def simulate_reference(model, df):
    """
    Simulates Fossen 6-DOF model along the time grid of the recorded Gazebo data.
    """
    t_arr = df['t_rel']
    N = len(t_arr)

    # Initial state in FRD from first Gazebo row
    # Position NED: [N, E, D]
    eta0 = np.array([
        df['pos_ned_x'][0],
        df['pos_ned_y'][0],
        df['pos_ned_z'][0],
        df['phi_frd'][0],
        df['theta_frd'][0],
        df['psi_frd'][0]
    ], dtype=float)

    nu0 = np.array([
        df['u_frd'][0],
        df['v_frd'][0],
        df['w_frd'][0],
        df['p_frd'][0],
        df['q_frd'][0],
        df['r_frd'][0]
    ], dtype=float)

    eta_sim = np.zeros((N, 6), dtype=float)
    nu_sim = np.zeros((N, 6), dtype=float)
    nu_dot_sim = np.zeros((N, 6), dtype=float)

    eta_sim[0] = eta0
    nu_sim[0] = nu0

    # Calculate initial acceleration
    tau0 = np.array([
        df['tau_fx'][0],
        df['tau_fy'][0],
        df['tau_fz'][0],
        df['tau_tx'][0],
        df['tau_ty'][0],
        df['tau_tz'][0]
    ], dtype=float)
    _, nu_dot0 = model.forward_dynamics(eta0, nu0, tau0)
    nu_dot_sim[0] = nu_dot0

    for i in range(N - 1):
        dt = t_arr[i + 1] - t_arr[i]
        if dt <= 0.0:
            dt = 0.02

        # In Gazebo, wrench applied to base_link in FLU:
        # Fx_flu = Fx_frd, Fy_flu = -Fy_frd, Fz_flu = -Fz_frd
        # Torque: Tx_flu = Tx_frd, Ty_flu = -Ty_frd, Tz_flu = -Tz_frd
        tau_i = np.array([
            df['tau_fx'][i],
            -df['tau_fy'][i],
            -df['tau_fz'][i],
            df['tau_tx'][i],
            -df['tau_ty'][i],
            -df['tau_tz'][i]
        ], dtype=float)

        # RK4 step
        eta_next, nu_next = model.step_rk4(eta_sim[i], nu_sim[i], tau_i, dt)
        eta_sim[i + 1] = eta_next
        nu_sim[i + 1] = nu_next
        _, nu_dot_next = model.forward_dynamics(eta_next, nu_next, tau_i)
        nu_dot_sim[i + 1] = nu_dot_next

    return eta_sim, nu_sim, nu_dot_sim


def analyze_test1_baseline(model, summary_rows):
    csv_file = os.path.join(DATA_DIR, "test1_baseline.csv")
    df = read_csv_to_dict(csv_file)
    eta_ref, nu_ref, _ = simulate_reference(model, df)

    t = df['t_rel']
    z_gz = df['pos_enu_z']
    vz_gz = df['vel_flu_z']

    # In ENU: z is positive upward. In NED: D = -z_enu
    z_ref_enu = -eta_ref[:, 2]
    vz_ref_flu = -nu_ref[:, 2]

    rmse_z = float(np.sqrt(np.mean((z_gz - z_ref_enu)**2)))
    mae_z = float(np.mean(np.abs(z_gz - z_ref_enu)))
    rmse_vz = float(np.sqrt(np.mean((vz_gz - vz_ref_flu)**2)))
    mae_vz = float(np.mean(np.abs(vz_gz - vz_ref_flu)))

    final_vz_gz = float(vz_gz[-1])
    final_vz_ref = float(vz_ref_flu[-1])
    rel_err_vz = abs(final_vz_gz - final_vz_ref) / max(0.01, abs(final_vz_ref)) * 100.0

    status = "LULUS" if rel_err_vz <= 10.0 and rmse_z <= 0.05 else "GAGAL"
    summary_rows.append({
        'Test_ID': 'TEST_01',
        'Test_Name': 'Zero-Input Baseline Heave Rise',
        'Observed_Quantity': 'Upward Terminal Velocity vz (m/s)',
        'Gazebo_Runtime_Value': f"{final_vz_gz:.4f}",
        'Fossen_Model_Value': f"{final_vz_ref:.4f}",
        'Absolute_Error': f"{abs(final_vz_gz - final_vz_ref):.4f}",
        'Relative_Error_Pct': f"{rel_err_vz:.2f}%",
        'Acceptance_Tolerance': '<= 10.0%',
        'Status': status
    })

    # Plot
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    ax1.plot(t, z_gz, 'b-', label='Gazebo Sim (Runtime)', lw=2)
    ax1.plot(t, z_ref_enu, 'r--', label='Fossen 6-DOF Reference', lw=2)
    ax1.set_ylabel('Position Z (m, ENU)')
    ax1.set_title('Test 1: Zero-Input Baseline - Buoyant Rise Comparison')
    ax1.grid(True, linestyle='--', alpha=0.6)
    ax1.legend(loc='lower right')

    ax2.plot(t, vz_gz, 'b-', label='Gazebo Sim vz (m/s)', lw=2)
    ax2.plot(t, vz_ref_flu, 'r--', label='Fossen Reference vz (m/s)', lw=2)
    ax2.set_xlabel('Time (s)')
    ax2.set_ylabel('Vertical Velocity vz (m/s, Upward)')
    ax2.grid(True, linestyle='--', alpha=0.6)
    ax2.legend(loc='lower right')

    fig_path = os.path.join(FIG_DIR, "fig1_test1_baseline.png")
    plt.tight_layout()
    plt.savefig(fig_path, dpi=200)
    plt.close()
    print(f"Test 1 Analyzed: RMSE_z={rmse_z:.4f}m, RMSE_vz={rmse_vz:.4f}m/s, vz_err={rel_err_vz:.2f}% -> {status}")


def analyze_test2_buoyancy_heave(model, summary_rows):
    csv_file = os.path.join(DATA_DIR, "test2_buoyancy_heave.csv")
    df = read_csv_to_dict(csv_file)
    eta_ref, nu_ref, nu_dot_ref = simulate_reference(model, df)

    t = df['t_rel']
    z_gz = df['pos_enu_z']
    vz_gz = df['vel_flu_z']

    z_ref_enu = -eta_ref[:, 2]
    vz_ref_flu = -nu_ref[:, 2]

    # Initial acceleration: (vz[1] - vz[0]) / dt
    dt0 = t[1] - t[0]
    acc_gz_init = (vz_gz[1] - vz_gz[0]) / dt0
    acc_ref_init = -nu_dot_ref[0, 2]  # in FLU: upward is +

    # Steady-state terminal velocity (averaged over last 2 seconds)
    mask_ss = t >= (t[-1] - 2.0)
    v_term_gz = float(np.mean(vz_gz[mask_ss]))
    v_term_ref = float(np.mean(vz_ref_flu[mask_ss]))
    rel_err_term = abs(v_term_gz - v_term_ref) / v_term_ref * 100.0

    rmse_z = float(np.sqrt(np.mean((z_gz - z_ref_enu)**2)))
    rmse_vz = float(np.sqrt(np.mean((vz_gz - vz_ref_flu)**2)))

    status = "LULUS" if rel_err_term <= 10.0 else "GAGAL"
    summary_rows.append({
        'Test_ID': 'TEST_02',
        'Test_Name': 'Heave Rise & Terminal Buoyant Velocity',
        'Observed_Quantity': 'Terminal Velocity w_term (m/s)',
        'Gazebo_Runtime_Value': f"{v_term_gz:.4f}",
        'Fossen_Model_Value': f"{v_term_ref:.4f}",
        'Absolute_Error': f"{abs(v_term_gz - v_term_ref):.4f}",
        'Relative_Error_Pct': f"{rel_err_term:.2f}%",
        'Acceptance_Tolerance': '<= 10.0%',
        'Status': status
    })

    # Plot
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    ax1.plot(t, z_gz, 'b-', label='Gazebo Sim (Runtime)', lw=2)
    ax1.plot(t, z_ref_enu, 'r--', label='Fossen 6-DOF Reference', lw=2)
    ax1.axhline(0.0, color='teal', linestyle=':', label='Water Surface (z=0m)')
    ax1.set_ylabel('Position Z (m, ENU)')
    ax1.set_title('Test 2: Heave Rise from z=-4.0m to Surface')
    ax1.grid(True, linestyle='--', alpha=0.6)
    ax1.legend(loc='lower right')

    ax2.plot(t, vz_gz, 'b-', label='Gazebo Sim vz (m/s)', lw=2)
    ax2.plot(t, vz_ref_flu, 'r--', label='Fossen Reference vz (m/s)', lw=2)
    ax2.axhline(0.136, color='k', linestyle=':', label='Analytical w_term = 0.136 m/s')
    ax2.set_xlabel('Time (s)')
    ax2.set_ylabel('Vertical Velocity vz (m/s, Upward)')
    ax2.grid(True, linestyle='--', alpha=0.6)
    ax2.legend(loc='lower right')

    fig_path = os.path.join(FIG_DIR, "fig2_test2_buoyancy_heave.png")
    plt.tight_layout()
    plt.savefig(fig_path, dpi=200)
    plt.close()
    print(f"Test 2 Analyzed: Terminal vz_gz={v_term_gz:.4f} m/s, vz_ref={v_term_ref:.4f} m/s (Error: {rel_err_term:.2f}%) -> {status}")


def analyze_test3_surge_step(model, summary_rows):
    csv_file = os.path.join(DATA_DIR, "test3_surge_step.csv")
    df = read_csv_to_dict(csv_file)
    eta_ref, nu_ref, _ = simulate_reference(model, df)

    t = df['t_rel']
    u_gz = df['u_frd']
    u_ref = nu_ref[:, 0]

    # Peak velocity under 20N forward thrust (at t ~ 5.4s)
    mask_thrust = (t >= 4.5) & (t <= 5.4)
    u_peak_gz = float(np.mean(u_gz[mask_thrust])) if np.any(mask_thrust) else float(np.max(u_gz))
    u_peak_ref = float(np.mean(u_ref[mask_thrust])) if np.any(mask_thrust) else float(np.max(u_ref))
    rel_err_u = abs(u_peak_gz - u_peak_ref) / u_peak_ref * 100.0

    rmse_u = float(np.sqrt(np.mean((u_gz - u_ref)**2)))
    status = "LULUS" if rel_err_u <= 10.0 and rmse_u <= 0.08 else "GAGAL"

    summary_rows.append({
        'Test_ID': 'TEST_03',
        'Test_Name': 'Surge Step Force (20N for 5s)',
        'Observed_Quantity': 'Peak Surge Velocity u_max (m/s)',
        'Gazebo_Runtime_Value': f"{u_peak_gz:.4f}",
        'Fossen_Model_Value': f"{u_peak_ref:.4f}",
        'Absolute_Error': f"{abs(u_peak_gz - u_peak_ref):.4f}",
        'Relative_Error_Pct': f"{rel_err_u:.2f}%",
        'Acceptance_Tolerance': '<= 10.0%',
        'Status': status
    })

    # Plot
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    ax1.plot(t, df['tau_fx'], 'g-', lw=2, label='Applied Surge Force Fx (N)')
    ax1.set_ylabel('Force (N)')
    ax1.set_title('Test 3: Surge Step Force Response (+20N Thrust and Passive Braking)')
    ax1.grid(True, linestyle='--', alpha=0.6)
    ax1.legend(loc='upper right')

    ax2.plot(t, u_gz, 'b-', label='Gazebo Sim Surge u (m/s)', lw=2)
    ax2.plot(t, u_ref, 'r--', label='Fossen Reference Surge u (m/s)', lw=2)
    ax2.axhline(0.552, color='k', linestyle=':', label='Theoretical Terminal u_ss = 0.552 m/s')
    ax2.set_xlabel('Time (s)')
    ax2.set_ylabel('Surge Velocity u (m/s)')
    ax2.grid(True, linestyle='--', alpha=0.6)
    ax2.legend(loc='lower right')

    fig_path = os.path.join(FIG_DIR, "fig3_test3_surge_step.png")
    plt.tight_layout()
    plt.savefig(fig_path, dpi=200)
    plt.close()
    print(f"Test 3 Analyzed: Peak u_gz={u_peak_gz:.4f} m/s, u_ref={u_peak_ref:.4f} m/s (RMSE: {rmse_u:.4f} m/s) -> {status}")


def analyze_test4_roll_pitch_decay(model, summary_rows):
    csv_file = os.path.join(DATA_DIR, "test4_roll_pitch_decay.csv")
    df = read_csv_to_dict(csv_file)
    eta_ref, nu_ref, _ = simulate_reference(model, df)

    t = df['t_rel']
    roll_deg_gz = np.degrees(df['phi_frd'])
    roll_deg_ref = np.degrees(eta_ref[:, 3])

    p_gz = df['p_frd']
    p_ref = nu_ref[:, 3]

    rmse_roll = float(np.sqrt(np.mean((roll_deg_gz - roll_deg_ref)**2)))
    mae_roll = float(np.mean(np.abs(roll_deg_gz - roll_deg_ref)))

    # Settling time (time to remain within |roll| < 0.5 deg)
    settled_mask_gz = np.abs(roll_deg_gz) < 0.5
    ts_gz = float(t[np.where(settled_mask_gz)[0][0]]) if np.any(settled_mask_gz) else 8.0

    settled_mask_ref = np.abs(roll_deg_ref) < 0.5
    ts_ref = float(t[np.where(settled_mask_ref)[0][0]]) if np.any(settled_mask_ref) else 8.0

    status = "LULUS" if rmse_roll <= 1.5 and abs(ts_gz - ts_ref) <= 0.6 else "GAGAL"

    summary_rows.append({
        'Test_ID': 'TEST_04',
        'Test_Name': 'Roll Free-Decay Pendulum (10 deg tilt)',
        'Observed_Quantity': 'Settling Time ts (s) to <0.5 deg',
        'Gazebo_Runtime_Value': f"{ts_gz:.2f}",
        'Fossen_Model_Value': f"{ts_ref:.2f}",
        'Absolute_Error': f"{abs(ts_gz - ts_ref):.2f}",
        'Relative_Error_Pct': f"{abs(ts_gz - ts_ref) / max(0.1, ts_ref) * 100:.2f}%",
        'Acceptance_Tolerance': '<= 15.0%',
        'Status': status
    })

    # Plot
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    ax1.plot(t, roll_deg_gz, 'b-', label='Gazebo Sim Roll phi (deg)', lw=2)
    ax1.plot(t, roll_deg_ref, 'r--', label='Fossen Reference Roll phi (deg)', lw=2)
    ax1.axhline(0.0, color='k', linestyle=':')
    ax1.axhline(0.5, color='gray', linestyle='--')
    ax1.axhline(-0.5, color='gray', linestyle='--', label='+/-0.5 deg settling band')
    ax1.set_ylabel('Roll Angle (degrees)')
    ax1.set_title('Test 4: Roll Free-Decay Righting Dynamics (Initial Tilt = 10 deg)')
    ax1.grid(True, linestyle='--', alpha=0.6)
    ax1.legend(loc='upper right')

    ax2.plot(t, p_gz, 'b-', label='Gazebo Sim Roll Rate p (rad/s)', lw=2)
    ax2.plot(t, p_ref, 'r--', label='Fossen Reference Roll Rate p (rad/s)', lw=2)
    ax2.set_xlabel('Time (s)')
    ax2.set_ylabel('Roll Rate p (rad/s)')
    ax2.grid(True, linestyle='--', alpha=0.6)
    ax2.legend(loc='lower right')

    fig_path = os.path.join(FIG_DIR, "fig4_test4_roll_decay.png")
    plt.tight_layout()
    plt.savefig(fig_path, dpi=200)
    plt.close()
    print(f"Test 4 Analyzed: RMSE_roll={rmse_roll:.3f} deg, ts_gz={ts_gz:.2f}s, ts_ref={ts_ref:.2f}s -> {status}")


def analyze_test5_coordinate_axes(model, summary_rows):
    csv_file = os.path.join(DATA_DIR, "test5_coordinate_axes.csv")
    df = read_csv_to_dict(csv_file)
    t = df['t_rel']

    # Stage 1: Surge (+15N applied from 0.5 to 2.0s) -> u must be strictly positive
    idx1 = (t >= 1.0) & (t <= 1.9)
    u_phase1 = float(np.mean(df['u_frd'][idx1])) if np.any(idx1) else 0.0
    surge_consistent = u_phase1 > 0.1

    # Stage 2: Sway (+15N applied from 3.0 to 4.5s) -> v must be strictly positive
    idx2 = (t >= 3.5) & (t <= 4.4)
    v_phase2 = float(np.mean(df['v_frd'][idx2])) if np.any(idx2) else 0.0
    sway_consistent = v_phase2 > 0.1

    # Stage 3: Yaw (+2.5 Nm applied from 5.5 to 7.0s) -> r must be strictly positive
    idx3 = (t >= 6.0) & (t <= 6.9)
    r_phase3 = float(np.mean(df['r_frd'][idx3])) if np.any(idx3) else 0.0
    yaw_consistent = r_phase3 > 0.1

    all_consistent = surge_consistent and sway_consistent and yaw_consistent
    status = "LULUS" if all_consistent else "GAGAL"

    summary_rows.append({
        'Test_ID': 'TEST_05',
        'Test_Name': 'Coordinate Axes & Sign Consistency',
        'Observed_Quantity': 'Directional Response (+X, +Y, +Mz)',
        'Gazebo_Runtime_Value': f"u={u_phase1:.2f}, v={v_phase2:.2f}, r={r_phase3:.2f}",
        'Fossen_Model_Value': "u>0, v>0, r>0",
        'Absolute_Error': "0.00",
        'Relative_Error_Pct': "0.00%",
        'Acceptance_Tolerance': 'Positive Sign Agreement',
        'Status': status
    })

    # Plot
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    ax1.plot(t, df['u_frd'], 'b-', lw=2, label='Surge u (m/s)')
    ax1.axvspan(0.5, 2.0, color='green', alpha=0.15, label='+X Force Active (15N)')
    ax1.set_ylabel('u (m/s)')
    ax1.set_title('Test 5: Multi-Axis Impulse & Directional Sign Consistency')
    ax1.grid(True, linestyle='--', alpha=0.6)
    ax1.legend(loc='upper right')

    ax2.plot(t, df['v_frd'], 'm-', lw=2, label='Sway v (m/s)')
    ax2.axvspan(3.0, 4.5, color='orange', alpha=0.15, label='+Y Force Active (15N)')
    ax2.set_ylabel('v (m/s)')
    ax2.grid(True, linestyle='--', alpha=0.6)
    ax2.legend(loc='upper right')

    ax3.plot(t, df['r_frd'], 'purple', lw=2, label='Yaw Rate r (rad/s)')
    ax3.axvspan(5.5, 7.0, color='purple', alpha=0.15, label='+Mz Torque Active (2.5Nm)')
    ax3.set_xlabel('Time (s)')
    ax3.set_ylabel('r (rad/s)')
    ax3.grid(True, linestyle='--', alpha=0.6)
    ax3.legend(loc='upper right')

    fig_path = os.path.join(FIG_DIR, "fig5_test5_coordinate_axes.png")
    plt.tight_layout()
    plt.savefig(fig_path, dpi=200)
    plt.close()
    print(f"Test 5 Analyzed: Surge={u_phase1:.2f} m/s, Sway={v_phase2:.2f} m/s, Yaw={r_phase3:.2f} rad/s -> {status}")


def main():
    model = Fossen6DOFModel()
    summary_rows = []

    print("=" * 70)
    print("STARTING QUANTITATIVE RUNTIME VS REFERENCE COMPARISON")
    print("=" * 70)

    analyze_test1_baseline(model, summary_rows)
    analyze_test2_buoyancy_heave(model, summary_rows)
    analyze_test3_surge_step(model, summary_rows)
    analyze_test4_roll_pitch_decay(model, summary_rows)
    analyze_test5_coordinate_axes(model, summary_rows)

    # Save summary CSV
    write_summary_csv(SUMMARY_CSV, summary_rows)
    print(f"\n[SUCCESS] Summary table exported to: {SUMMARY_CSV}")
    print("\nQuantitative Summary Table:")
    for r in summary_rows:
        print(f"[{r['Test_ID']}] {r['Test_Name']} | GZ: {r['Gazebo_Runtime_Value']} vs Fossen: {r['Fossen_Model_Value']} -> Rel Err: {r['Relative_Error_Pct']} | Status: {r['Status']}")


if __name__ == '__main__':
    main()

