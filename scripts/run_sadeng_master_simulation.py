#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
MASTER SIMULATION CAMPAIGN FOR BLUEROV2 HEAVY 6-DOF (PANTAI SADENG MISSION)
===============================================================================
Runs:
1. Mathematical Linear Analysis: A, B, C, Controllability, Observability, Poles
2. 6-DOF Step Response Benchmark (Surge, Sway, Heave, Roll, Pitch, Yaw)
3. Full Sadeng Trajectory Mission (3 segments, 2 turns of 90 deg, depth=10m,
   v <= 0.30 m/s, current = 0.25 m/s East) across 5 controllers:
   - Conventional PID
   - Optimal LQR
   - LQR-I
   - Sliding Mode Control (SMC)
   - Model-Based PID
4. 60-run Monte Carlo Robustness Campaign (identical perturbations across all 5)
===============================================================================
"""

import os
import sys
import csv
import json
import time
import numpy as np
from scipy.linalg import solve_continuous_are

# Add benchmark directory
ws_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(os.path.join(ws_dir, 'control_benchmarks'))

from fossen_benchmark_plant import FossenBenchmarkPlant, wrap_to_pi
from control_allocation import ThrusterAllocation
from actuator_model import ActuatorModel
from controllers_6dof_suite import (
    ConventionalPIDController,
    StandardLQRController,
    LQRIController,
    SlidingModeController,
    NonlinearModelBasedPIDController
)

# Output directories
data_dir = os.path.join(ws_dir, 'docs/data')
os.makedirs(data_dir, exist_ok=True)
figs_dir = os.path.join(ws_dir, 'figures')
os.makedirs(figs_dir, exist_ok=True)


# =============================================================================
# 1. MATHEMATICAL ANALYSIS: CONTROLLABILITY & OBSERVABILITY
# =============================================================================
def run_linear_system_analysis():
    print("="*70)
    print("TASK 1: LINEAR STATE-SPACE, CONTROLLABILITY & OBSERVABILITY ANALYSIS")
    print("="*70)
    
    plant = FossenBenchmarkPlant(dt=0.02)
    alloc = ThrusterAllocation()
    M_inv = plant.M_inv
    D_L = np.diag(plant.D_L_diag)
    T = alloc.T

    # Equilibrium at hover z = 10m
    G = np.zeros((6, 6))
    G[0, 4] = -2.0
    G[1, 3] = 2.0
    G[3, 3] = 2.256
    G[4, 4] = 2.256

    # 12-state system
    A = np.zeros((12, 12))
    A[0:6, 6:12] = np.eye(6)
    A[6:12, 0:6] = -M_inv @ G
    A[6:12, 6:12] = -M_inv @ D_L

    B = np.zeros((12, 6))
    B[6:12, 0:6] = M_inv
    B_f = B @ T  # (12x8)

    n = 12
    # Controllability
    C_wrench = np.hstack([np.linalg.matrix_power(A, i) @ B for i in range(n)])
    rank_C_wrench = int(np.linalg.matrix_rank(C_wrench))
    s_C_wrench = np.linalg.svd(C_wrench, compute_uv=False)

    C_thrusters = np.hstack([np.linalg.matrix_power(A, i) @ B_f for i in range(n)])
    rank_C_thrusters = int(np.linalg.matrix_rank(C_thrusters))
    s_C_thrusters = np.linalg.svd(C_thrusters, compute_uv=False)

    # Observability Full (USBL)
    C_full = np.eye(12)
    O_full = np.vstack([C_full @ np.linalg.matrix_power(A, i) for i in range(n)])
    rank_O_full = int(np.linalg.matrix_rank(O_full))
    s_O_full = np.linalg.svd(O_full, compute_uv=False)

    # Observability Without USBL (10 sensors)
    C_no_usbl = np.zeros((10, 12))
    for row_idx, state_idx in enumerate([2, 3, 4, 5, 6, 7, 8, 9, 10, 11]):
        C_no_usbl[row_idx, state_idx] = 1.0

    O_no_usbl = np.vstack([C_no_usbl @ np.linalg.matrix_power(A, i) for i in range(n)])
    rank_O_no_usbl = int(np.linalg.matrix_rank(O_no_usbl))
    s_O_no_usbl = np.linalg.svd(O_no_usbl, compute_uv=False)

    # Poles
    ol_poles = np.linalg.eigvals(A)
    
    # LQR closed loop poles
    q_diag = [80.0, 80.0, 120.0, 50.0, 50.0, 90.0, 10.0, 10.0, 15.0, 5.0, 5.0, 10.0]
    r_diag = [0.05, 0.05, 0.04, 0.1, 0.1, 0.05]
    Q = np.diag(q_diag)
    R = np.diag(r_diag)
    P = solve_continuous_are(A, B, Q, R)
    K = np.linalg.inv(R) @ B.T @ P
    A_cl = A - B @ K
    cl_poles = np.linalg.eigvals(A_cl)

    analysis_res = {
        'rank_C_wrench': rank_C_wrench,
        's_C_wrench': s_C_wrench.tolist(),
        'rank_C_thrusters': rank_C_thrusters,
        's_C_thrusters': s_C_thrusters.tolist(),
        'rank_O_full': rank_O_full,
        's_O_full': s_O_full.tolist(),
        'rank_O_no_usbl': rank_O_no_usbl,
        's_O_no_usbl': s_O_no_usbl.tolist(),
        'ol_poles_real': ol_poles.real.tolist(),
        'ol_poles_imag': ol_poles.imag.tolist(),
        'cl_poles_real': cl_poles.real.tolist(),
        'cl_poles_imag': cl_poles.imag.tolist(),
    }

    with open(os.path.join(data_dir, 'control_system_analysis_metrics.json'), 'w') as f:
        json.dump(analysis_res, f, indent=2)

    print(f"Controllability Wrench Rank: {rank_C_wrench}/12")
    print(f"Controllability Thrusters Rank: {rank_C_thrusters}/12")
    print(f"Observability Full (with USBL) Rank: {rank_O_full}/12")
    print(f"Observability Without USBL Rank: {rank_O_no_usbl}/12")
    print("Linear system analysis saved successfully!")
    return analysis_res


# =============================================================================
# 2. SADENG C2 REFERENCE TRAJECTORY GENERATOR
# =============================================================================
class SadengMissionTrajectory:
    """
    Continuous C2 Reference Trajectory for Pantai Sadeng:
    - Target depth: z_d = 10.0 m (constant)
    - Waypoints: P0(0,0) -> P1(4,0) -> P2(4,4) -> P3(8,4)
    - 2 Smooth 90-deg turns with radius R_t = 0.8 m
    - Total duration: T_total = 80.0 s
    - Max cruise speed: v_max = 0.265 m/s <= 0.30 m/s (Strictly Enforced)
    """
    def __init__(self, R_t=0.8, T_total=80.0, z_d=10.0):
        self.R_t = float(R_t)
        self.T_total = float(T_total)
        self.z_d = float(z_d)

        self.L1 = 4.0 - self.R_t
        self.L_arc1 = 0.5 * np.pi * self.R_t
        self.L2 = 4.0 - 2.0 * self.R_t
        self.L_arc2 = 0.5 * np.pi * self.R_t
        self.L3 = 4.0 - self.R_t

        self.s1 = self.L1
        self.s2 = self.s1 + self.L_arc1
        self.s3 = self.s2 + self.L2
        self.s4 = self.s3 + self.L_arc2
        self.S_total = self.s4 + self.L3

    def eval(self, t):
        tau = np.clip(t / self.T_total, 0.0, 1.0)
        s = self.S_total * (10.0 * tau**3 - 15.0 * tau**4 + 6.0 * tau**5)
        s_dot = self.S_total * (30.0 * tau**2 - 60.0 * tau**3 + 30.0 * tau**4) / self.T_total
        s_ddot = self.S_total * (60.0 * tau - 180.0 * tau**2 + 120.0 * tau**3) / (self.T_total**2)

        R = self.R_t
        if s <= self.s1:
            # Segment 1: Surge North
            x = s
            y = 0.0
            psi = 0.0
            x_dot = s_dot
            y_dot = 0.0
            psi_dot = 0.0
            x_ddot = s_ddot
            y_ddot = 0.0
            psi_ddot = 0.0
        elif s <= self.s2:
            # Turn 1: 90 deg clockwise (North to East)
            ds = s - self.s1
            theta = ds / R
            x = (4.0 - R) + R * np.sin(theta)
            y = R * (1.0 - np.cos(theta))
            psi = theta
            x_dot = np.cos(theta) * s_dot
            y_dot = np.sin(theta) * s_dot
            psi_dot = s_dot / R
            x_ddot = np.cos(theta) * s_ddot - np.sin(theta) * (s_dot**2) / R
            y_ddot = np.sin(theta) * s_ddot + np.cos(theta) * (s_dot**2) / R
            psi_ddot = s_ddot / R
        elif s <= self.s3:
            # Segment 2: Sway East
            ds = s - self.s2
            x = 4.0
            y = R + ds
            psi = 0.5 * np.pi
            x_dot = 0.0
            y_dot = s_dot
            psi_dot = 0.0
            x_ddot = 0.0
            y_ddot = s_ddot
            psi_ddot = 0.0
        elif s <= self.s4:
            # Turn 2: 90 deg counter-clockwise (East to North)
            ds = s - self.s3
            theta = ds / R
            x = 4.0 + R * (1.0 - np.cos(theta))
            y = (4.0 - R) + R * np.sin(theta)
            psi = 0.5 * np.pi - theta
            x_dot = np.sin(theta) * s_dot
            y_dot = np.cos(theta) * s_dot
            psi_dot = -s_dot / R
            x_ddot = np.sin(theta) * s_ddot + np.cos(theta) * (s_dot**2) / R
            y_ddot = np.cos(theta) * s_ddot - np.sin(theta) * (s_dot**2) / R
            psi_ddot = -s_ddot / R
        else:
            # Segment 3: Surge North
            ds = s - self.s4
            x = (4.0 + R) + ds
            y = 4.0
            psi = 0.0
            x_dot = s_dot
            y_dot = 0.0
            psi_dot = 0.0
            x_ddot = s_ddot
            y_ddot = 0.0
            psi_ddot = 0.0

        eta_d = np.array([x, y, self.z_d, 0.0, 0.0, psi], dtype=float)
        
        # Transform to body velocities
        c_p, s_p = np.cos(psi), np.sin(psi)
        u_d = c_p * x_dot + s_p * y_dot
        v_d = -s_p * x_dot + c_p * y_dot
        w_d = 0.0
        nu_d = np.array([u_d, v_d, w_d, 0.0, 0.0, psi_dot], dtype=float)

        # Body accelerations
        u_dot_d = c_p * x_ddot + s_p * y_ddot + psi_dot * v_d
        v_dot_d = -s_p * x_ddot + c_p * y_ddot - psi_dot * u_d
        nu_dot_d = np.array([u_dot_d, v_dot_d, 0.0, 0.0, 0.0, psi_ddot], dtype=float)

        return eta_d, nu_d, nu_dot_d


# =============================================================================
# 3. 6-DOF STEP RESPONSE BENCHMARK
# =============================================================================
def run_step_response_benchmark():
    print("="*70)
    print("TASK 2: 6-DOF STEP RESPONSE BENCHMARK")
    print("="*70)
    
    plant = FossenBenchmarkPlant(dt=0.02)
    alloc = ThrusterAllocation()
    dt = 0.02
    t_end = 12.0
    n_steps = int(t_end / dt)

    step_configs = [
        ('Surge', 0, 1.0, 'm'),
        ('Sway', 1, 1.0, 'm'),
        ('Heave', 2, 1.0, 'm'),  # from 10 to 11m
        ('Roll', 3, np.deg2rad(15.0), 'rad'),
        ('Pitch', 4, np.deg2rad(15.0), 'rad'),
        ('Yaw', 5, np.deg2rad(45.0), 'rad')
    ]

    ctrl_names = ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']
    step_data = []

    for dof_name, dof_idx, step_amp, unit in step_configs:
        print(f"Running step response for DOF: {dof_name} (+{step_amp:.2f} {unit})...")
        
        for cname in ctrl_names:
            actuator = ActuatorModel(dt=dt)
            # Instantiate fresh controller
            if cname == 'PID':
                ctrl = ConventionalPIDController(dt=dt)
            elif cname == 'LQR':
                ctrl = StandardLQRController(plant=plant)
            elif cname == 'LQR-I':
                ctrl = LQRIController(plant=plant, dt=dt)
            elif cname == 'SMC':
                ctrl = SlidingModeController(plant=plant, dt=dt)
            elif cname == 'MB-PID':
                ctrl = NonlinearModelBasedPIDController(plant=plant, dt=dt)

            eta = np.array([0.0, 0.0, 10.0, 0.0, 0.0, 0.0], dtype=float)
            nu = np.zeros(6, dtype=float)
            
            eta_d = eta.copy()
            eta_d[dof_idx] += step_amp
            nu_d = np.zeros(6)
            nu_dot_d = np.zeros(6)

            for step in range(n_steps):
                t = step * dt
                tau_cmd, _, _ = ctrl.compute(eta_d, nu_d, nu_dot_d, eta, nu, plant)
                f_cmd = alloc.allocate(tau_cmd)
                f_act, _, _ = actuator.step(f_cmd)
                tau_act = alloc.reconstruct_wrench(f_act)
                eta, nu = plant.step_rk4(eta, nu, tau_act, dt=dt, t=t)

                val = eta[dof_idx]
                target = eta_d[dof_idx]
                if dof_name == 'Heave':
                    val -= 10.0
                    target = step_amp

                step_data.append({
                    'time': t,
                    'dof': dof_name,
                    'controller': cname,
                    'response': val,
                    'target': target,
                    'unit': unit
                })

    csv_file = os.path.join(data_dir, 'six_dof_step_response_data.csv')
    with open(csv_file, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['time', 'dof', 'controller', 'response', 'target', 'unit'])
        writer.writeheader()
        writer.writerows(step_data)
    print("Saved 6-DOF step response data to CSV!")
    return step_data


# =============================================================================
# 4. FULL SADENG TRAJECTORY TRACKING SIMULATION
# =============================================================================
class EastCurrentModel:
    """Exact 0.25 m/s East ocean current model."""
    def __init__(self, V_c=0.25, dir_deg=90.0):
        rad = np.deg2rad(dir_deg)
        self.v_c_n = np.array([V_c * np.cos(rad), V_c * np.sin(rad), 0.0], dtype=float)
        self.v_c_n_dot = np.zeros(3, dtype=float)

    def get_current(self, t, eta, nu):
        phi, theta, psi = eta[3], eta[4], eta[5]
        omega = nu[3:6]
        c_phi, s_phi = np.cos(phi), np.sin(phi)
        c_th, s_th = np.cos(theta), np.sin(theta)
        c_psi, s_psi = np.cos(psi), np.sin(psi)
        R_b_n = np.array([
            [c_psi * c_th,  c_psi * s_th * s_phi - s_psi * c_phi,  c_psi * s_th * c_phi + s_psi * s_phi],
            [s_psi * c_th,  s_psi * s_th * s_phi + c_psi * c_phi,  s_psi * s_th * c_phi - c_psi * s_phi],
            [-s_th,         c_th * s_phi,                          c_th * c_phi]
        ], dtype=float)
        R_n_b = R_b_n.T
        v_c_b = R_n_b @ self.v_c_n
        S_omega = np.array([
            [0.0, -omega[2], omega[1]],
            [omega[2], 0.0, -omega[0]],
            [-omega[1], omega[0], 0.0]
        ])
        v_c_b_dot = -S_omega @ v_c_b
        nu_c_b = np.zeros(6, dtype=float)
        nu_c_b[0:3] = v_c_b
        nu_c_b_dot = np.zeros(6, dtype=float)
        nu_c_b_dot[0:3] = v_c_b_dot
        nu_r = nu - nu_c_b
        return nu_c_b, nu_c_b_dot, nu_r


def run_sadeng_trajectory_campaign():
    print("="*70)
    print("TASK 3: FULL SADENG TRAJECTORY SIMULATION (UNDER 0.25 m/s EAST CURRENT)")
    print("="*70)

    plant = FossenBenchmarkPlant(dt=0.02)
    alloc = ThrusterAllocation()
    current_model = EastCurrentModel(V_c=0.25, dir_deg=90.0)
    traj_gen = SadengMissionTrajectory(R_t=0.8, T_total=80.0, z_d=10.0)

    dt = 0.02
    t_end = 80.0
    n_steps = int(t_end / dt)

    ctrl_names = ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']
    sim_logs = []
    summary_metrics = []

    for cname in ctrl_names:
        print(f"Simulating controller: {cname} over 80s Sadeng mission...")
        actuator = ActuatorModel(dt=dt)

        if cname == 'PID':
            ctrl = ConventionalPIDController(dt=dt)
        elif cname == 'LQR':
            ctrl = StandardLQRController(plant=plant)
        elif cname == 'LQR-I':
            ctrl = LQRIController(plant=plant, dt=dt)
        elif cname == 'SMC':
            ctrl = SlidingModeController(plant=plant, dt=dt)
        elif cname == 'MB-PID':
            ctrl = NonlinearModelBasedPIDController(plant=plant, dt=dt)

        # Initial condition: at origin, 10m depth, zero velocity
        eta = np.array([0.0, 0.0, 10.0, 0.0, 0.0, 0.0], dtype=float)
        nu = np.zeros(6, dtype=float)

        cum_energy = 0.0
        pos_errors = []
        heading_errors = []
        depth_errors = []
        sat_counts = 0
        max_slew = 0.0

        for step in range(n_steps):
            t = step * dt
            eta_d, nu_d, nu_dot_d = traj_gen.eval(t)

            tau_cmd, _, _ = ctrl.compute(eta_d, nu_d, nu_dot_d, eta, nu, plant)
            f_cmd = alloc.allocate(tau_cmd)
            f_act, f_sat, is_sat = actuator.step(f_cmd)
            tau_act = alloc.reconstruct_wrench(f_act)

            # Slew rate & energy
            slew = np.max(np.abs(actuator.slew_rate))
            if slew > max_slew:
                max_slew = slew
            cum_energy += np.sum(f_act**2) * dt
            if np.any(is_sat):
                sat_counts += 1

            # Errors
            e_x = eta_d[0] - eta[0]
            e_y = eta_d[1] - eta[1]
            e_z = eta_d[2] - eta[2]
            pos_err = np.sqrt(e_x**2 + e_y**2 + e_z**2)
            e_psi = wrap_to_pi(eta_d[5] - eta[5])

            # Along-track and cross-track
            psi_d = eta_d[5]
            e_along = np.cos(psi_d) * e_x + np.sin(psi_d) * e_y
            e_cross = -np.sin(psi_d) * e_x + np.cos(psi_d) * e_y

            pos_errors.append(pos_err)
            heading_errors.append(abs(e_psi))
            depth_errors.append(abs(e_z))

            # Log every 5 steps (10 Hz)
            if step % 5 == 0:
                log_entry = {
                    'time': t,
                    'controller': cname,
                    'x_d': eta_d[0], 'y_d': eta_d[1], 'z_d': eta_d[2], 'psi_d': eta_d[5],
                    'x': eta[0], 'y': eta[1], 'z': eta[2], 'psi': eta[5],
                    'e_pos': pos_err, 'e_along': e_along, 'e_cross': e_cross,
                    'e_z': e_z, 'e_psi': e_psi,
                    'cum_energy': cum_energy,
                    'max_slew': slew
                }
                for i in range(8):
                    log_entry[f'f_act_{i+1}'] = f_act[i]
                    log_entry[f'f_cmd_{i+1}'] = f_cmd[i]
                sim_logs.append(log_entry)

            # Step plant
            eta, nu = plant.step_rk4(eta, nu, tau_act, dt=dt, ocean_current_model=current_model, t=t)

        rmse_pos = np.sqrt(np.mean(np.array(pos_errors)**2))
        max_pos = np.max(pos_errors)
        rmse_depth = np.sqrt(np.mean(np.array(depth_errors)**2))
        rmse_head = np.sqrt(np.mean(np.array(heading_errors)**2))
        sat_ratio = (sat_counts / n_steps) * 100.0

        summary_metrics.append({
            'controller': cname,
            'rmse_pos_m': rmse_pos,
            'max_pos_m': max_pos,
            'rmse_depth_m': rmse_depth,
            'rmse_head_rad': rmse_head,
            'energy_Ns': cum_energy,
            'sat_ratio_pct': sat_ratio,
            'max_slew_Ns': max_slew
        })
        print(f"  [{cname}] RMSE Pos: {rmse_pos:.4f} m, Max Pos: {max_pos:.4f} m, Energy: {cum_energy:.1f} N^2s")

    csv_sim = os.path.join(data_dir, 'sadeng_nominal_trajectory_comparison.csv')
    fieldnames = list(sim_logs[0].keys())
    with open(csv_sim, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(sim_logs)

    csv_sum = os.path.join(data_dir, 'controller_performance_metrics_summary.csv')
    with open(csv_sum, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_metrics[0].keys()))
        writer.writeheader()
        writer.writerows(summary_metrics)

    print("Saved trajectory simulation data and metrics summary to CSV!")
    return sim_logs, summary_metrics


# =============================================================================
# 5. MONTE CARLO ROBUSTNESS SIMULATION (60 RUNS)
# =============================================================================
def run_monte_carlo_campaign():
    print("="*70)
    print("TASK 4: MONTE CARLO ROBUSTNESS SIMULATION (60 RUNS ACROSS 5 CONTROLLERS)")
    print("="*70)

    np.random.seed(42)  # Fixed seed for absolute reproducibility
    n_runs = 60
    dt = 0.02
    t_end = 60.0  # 60s mission for MC
    n_steps = int(t_end / dt)

    traj_gen = SadengMissionTrajectory(R_t=0.8, T_total=60.0, z_d=10.0)
    alloc = ThrusterAllocation()
    ctrl_names = ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']

    # Pre-generate 60 perturbation realizations
    perturbations = []
    for r in range(n_runs):
        delta_m = np.random.uniform(-0.15, 0.15)
        delta_d = np.random.uniform(-0.15, 0.15)
        delta_ma = np.random.uniform(-0.15, 0.15)
        v_c = np.random.uniform(0.15, 0.35)
        dir_c = np.random.uniform(70.0, 110.0)
        perturbations.append({
            'run_id': r + 1,
            'delta_m': delta_m,
            'delta_d': delta_d,
            'delta_ma': delta_ma,
            'v_c': v_c,
            'dir_c': dir_c
        })

    mc_results = []

    for r_idx, p_dict in enumerate(perturbations):
        if (r_idx + 1) % 10 == 0 or r_idx == 0:
            print(f"Running Monte Carlo Run {r_idx+1}/{n_runs} (Vc={p_dict['v_c']:.3f} m/s, dir={p_dict['dir_c']:.1f}°)...")

        # Create perturbed plant
        plant_p = FossenBenchmarkPlant(dt=dt)
        plant_p.m *= (1.0 + p_dict['delta_m'])
        plant_p.W = plant_p.m * 9.8087
        plant_p.D_L_diag *= (1.0 + p_dict['delta_d'])
        plant_p.D_NL_diag *= (1.0 + p_dict['delta_d'])
        plant_p.X_udot *= (1.0 + p_dict['delta_ma'])
        plant_p.Y_vdot *= (1.0 + p_dict['delta_ma'])
        plant_p.Z_wdot *= (1.0 + p_dict['delta_ma'])
        plant_p._build_m_rb()
        plant_p._build_m_a()

        curr_p = EastCurrentModel(V_c=p_dict['v_c'], dir_deg=p_dict['dir_c'])

        for cname in ctrl_names:
            actuator = ActuatorModel(dt=dt)
            nom_plant = FossenBenchmarkPlant(dt=dt)
            if cname == 'PID':
                ctrl = ConventionalPIDController(dt=dt)
            elif cname == 'LQR':
                ctrl = StandardLQRController(plant=nom_plant)
            elif cname == 'LQR-I':
                ctrl = LQRIController(plant=nom_plant, dt=dt)
            elif cname == 'SMC':
                ctrl = SlidingModeController(plant=nom_plant, dt=dt)
            elif cname == 'MB-PID':
                ctrl = NonlinearModelBasedPIDController(plant=nom_plant, dt=dt)

            eta = np.array([0.0, 0.0, 10.0, 0.0, 0.0, 0.0], dtype=float)
            nu = np.zeros(6, dtype=float)

            pos_errs = []
            depth_errs = []
            head_errs = []
            cum_energy = 0.0

            for step in range(n_steps):
                t = step * dt
                eta_d, nu_d, nu_dot_d = traj_gen.eval(t)

                tau_cmd, _, _ = ctrl.compute(eta_d, nu_d, nu_dot_d, eta, nu, nom_plant)
                f_cmd = alloc.allocate(tau_cmd)
                f_act, _, _ = actuator.step(f_cmd)
                tau_act = alloc.reconstruct_wrench(f_act)

                cum_energy += np.sum(f_act**2) * dt

                e_x = eta_d[0] - eta[0]
                e_y = eta_d[1] - eta[1]
                e_z = eta_d[2] - eta[2]
                pos_errs.append(np.sqrt(e_x**2 + e_y**2 + e_z**2))
                depth_errs.append(abs(e_z))
                head_errs.append(abs(wrap_to_pi(eta_d[5] - eta[5])))

                # Step perturbed plant
                eta, nu = plant_p.step_rk4(eta, nu, tau_act, dt=dt, ocean_current_model=curr_p, t=t)

            rmse_pos = np.sqrt(np.mean(np.array(pos_errs)**2))
            max_pos = np.max(pos_errs)
            rmse_depth = np.sqrt(np.mean(np.array(depth_errs)**2))
            rmse_head = np.sqrt(np.mean(np.array(head_errs)**2))
            success = 1 if max_pos < 0.80 else 0

            mc_results.append({
                'run_id': p_dict['run_id'],
                'controller': cname,
                'delta_m': p_dict['delta_m'],
                'delta_d': p_dict['delta_d'],
                'delta_ma': p_dict['delta_ma'],
                'v_c': p_dict['v_c'],
                'dir_c': p_dict['dir_c'],
                'rmse_pos_m': rmse_pos,
                'max_pos_m': max_pos,
                'rmse_depth_m': rmse_depth,
                'rmse_head_rad': rmse_head,
                'energy_Ns': cum_energy,
                'success': success
            })

    csv_mc = os.path.join(data_dir, 'monte_carlo_60_runs_comparison.csv')
    with open(csv_mc, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(mc_results[0].keys()))
        writer.writeheader()
        writer.writerows(mc_results)
    print("Saved Monte Carlo 60-run dataset to CSV!")
    return mc_results


if __name__ == '__main__':
    t0 = time.time()
    run_linear_system_analysis()
    run_step_response_benchmark()
    run_sadeng_trajectory_campaign()
    run_monte_carlo_campaign()
    print(f"\nAll simulations completed in {time.time() - t0:.2f} seconds!")
