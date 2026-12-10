#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
SKENARIO UJI KHUSUS MENTOR: LURUS -> BELOK 1 -> LURUS -> BELOK 2 -> LURUS
Komparasi 4 Kontroler pada BlueROV2 Heavy 6-DOF (Chu-Jou Wu 2018):
1. Linear Conventional PID
2. Optimal State-Space LQR
3. Advanced Sliding Mode Control (SMC)
4. Model-Based Nonlinear PID
================================================================================
"""

import os
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Tambahkan path benchmark
base_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(base_dir)

from bluerov2_heavy_model import BlueROV2HeavyModel
from controllers import (
    LinearConventionalPID,
    NonlinearModelBasedPID,
    OptimalLQRController,
    SlidingModeController
)

def generate_straight_turn2_trajectory(t_total=30.0, dt=0.02):
    """
    Menghasilkan lintasan uji bertahap:
    - Segmen 1 (0 s.d. 8s): Lurus Maju sejauh 4 meter (Heading 0 deg) -> (4, 0)
    - Segmen 2 (8s s.d. 18s): Belok 1 ke Kanan 90 deg -> (Heading 90 deg) maju ke (4, 4)
    - Segmen 3 (18s s.d. 30s): Belok 2 ke Kiri 90 deg -> (Heading 0 deg) maju ke (8, 4)
    - Kedalaman dipertahankan konstan di z = 1.5 meter
    """
    n_steps = int(t_total / dt)
    time = np.linspace(0, t_total, n_steps)
    
    traj = np.zeros((n_steps, 6)) # [x, y, z, phi, theta, psi]
    nu_ref = np.zeros((n_steps, 6))
    
    for k, t in enumerate(time):
        if t <= 8.0:
            # Segmen 1: Lurus Maju (Surge X: 0 -> 4m, Heading 0 deg)
            s = t / 8.0
            x = 4.0 * s
            y = 0.0
            psi = 0.0
            u = 4.0 / 8.0
            v = 0.0
            r = 0.0
        elif t <= 18.0:
            # Segmen 2: Belok 1 ke Kanan 90 deg (Heading: 0 -> 90 deg, Sway Y: 0 -> 4m)
            tau = (t - 8.0) / 10.0
            x = 4.0
            y = 4.0 * tau
            psi = np.deg2rad(90.0 * min(1.0, tau * 1.5)) # Transisi heading cepat
            u = 0.0
            v = 4.0 / 10.0
            r = np.deg2rad(90.0) / 6.0 if tau <= 0.66 else 0.0
        else:
            # Segmen 3: Belok 2 ke Kiri 90 deg (Heading: 90 -> 0 deg, Surge X: 4 -> 8m)
            tau2 = (t - 18.0) / 12.0
            x = 4.0 + 4.0 * tau2
            y = 4.0
            psi = np.deg2rad(90.0 * max(0.0, 1.0 - tau2 * 1.5)) # Balik ke 0 deg
            u = 4.0 / 12.0
            v = 0.0
            r = -np.deg2rad(90.0) / 8.0 if tau2 <= 0.66 else 0.0
            
        z = 1.5 # Kedalaman konstan
        traj[k, :] = [x, y, z, 0.0, 0.0, psi]
        nu_ref[k, :] = [u, v, 0.0, 0.0, 0.0, r]
        
    return time, traj, nu_ref

def run_maneuver_simulation():
    print("=" * 80)
    print(" MENJALANKAN SIMULASI KHUSUS: LURUS -> BELOK 1 -> LURUS -> BELOK 2 -> LURUS")
    print(" Membandingkan 4 Pengendali pada Model Nonlinier 6-DOF BlueROV2 Heavy")
    print("=" * 80)
    
    model = BlueROV2HeavyModel()
    dt = 0.02
    t_total = 30.0
    time, traj_ref, nu_ref = generate_straight_turn2_trajectory(t_total, dt)
    n_steps = len(time)
    
    # Gangguan arus laut lateral (Pantai Sadeng: 0.20 m/s arah 45 deg)
    current_ned = np.array([0.15, 0.15, 0.02])
    
    controllers = {
        'Linear PID (Klasik)': LinearConventionalPID(dt=dt),
        'Optimal LQR (Modern)': OptimalLQRController(model, dt=dt),
        'Advanced SMC (Lanjut)': SlidingModeController(model, dt=dt),
        'Model-Based PID (Unggulan)': NonlinearModelBasedPID(dt=dt)
    }
    
    colors = {
        'Linear PID (Klasik)': '#d9534f',       # Merah
        'Optimal LQR (Modern)': '#f0ad4e',      # Oranye
        'Advanced SMC (Lanjut)': '#9b59b6',     # Ungu
        'Model-Based PID (Unggulan)': '#0275d8' # Biru
    }
    
    results = {}
    
    for name, ctrl in controllers.items():
        print(f" Simulasi: {name}...")
        if hasattr(ctrl, 'reset'):
            ctrl.reset()
            
        eta = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0]) # Mulai di permukaan
        nu = np.zeros(6)
        
        eta_hist = np.zeros((n_steps, 6))
        nu_hist = np.zeros((n_steps, 6))
        tau_hist = np.zeros((n_steps, 6))
        thruster_hist = np.zeros((n_steps, 8))
        error_pos_3d = np.zeros(n_steps)
        
        for k in range(n_steps):
            eta_d = traj_ref[k, :]
            nu_d = nu_ref[k, :]
            
            # Hitung sinyal kendali
            if isinstance(ctrl, NonlinearModelBasedPID):
                tau, e_b, _, _ = ctrl.compute(eta_d, nu_d, np.zeros(6), eta, nu, model, current_ned=current_ned)
            elif isinstance(ctrl, OptimalLQRController):
                tau, e_b = ctrl.compute(eta_d, eta, nu, model)
            elif isinstance(ctrl, SlidingModeController):
                tau, e_b, _ = ctrl.compute(eta_d, nu_d, eta, nu, model)
            else: # Linear PID
                tau, e_b = ctrl.compute(eta_d, eta, model)
                
            # Alokasi thruster dengan batas saturasi [-40N, +40N]
            f_clamped, tau_actual = model.allocate_thrust(tau)
            
            eta_hist[k, :] = eta
            nu_hist[k, :] = nu
            tau_hist[k, :] = tau_actual
            thruster_hist[k, :] = f_clamped
            
            # Error Euclidean 3D: sqrt(dx^2 + dy^2 + dz^2)
            dx = eta[0] - eta_d[0]
            dy = eta[1] - eta_d[1]
            dz = eta[2] - eta_d[2]
            error_pos_3d[k] = np.sqrt(dx**2 + dy**2 + dz**2)
            
            # Integrasi Dinamika Nonlinier 6-DOF Runge-Kutta Orde-4 (RK4)
            k1_eta, k1_nu = model.dynamics(eta, nu, tau_actual, current_ned=current_ned)
            k2_eta, k2_nu = model.dynamics(eta + 0.5*dt*k1_eta, nu + 0.5*dt*k1_nu, tau_actual, current_ned=current_ned)
            k3_eta, k3_nu = model.dynamics(eta + 0.5*dt*k2_eta, nu + 0.5*dt*k2_nu, tau_actual, current_ned=current_ned)
            k4_eta, k4_nu = model.dynamics(eta + dt*k3_eta, nu + dt*k3_nu, tau_actual, current_ned=current_ned)
            
            eta = eta + (dt / 6.0) * (k1_eta + 2*k2_eta + 2*k3_eta + k4_eta)
            nu = nu + (dt / 6.0) * (k1_nu + 2*k2_nu + 2*k3_nu + k4_nu)
            
        rmse_3d = np.sqrt(np.mean(error_pos_3d**2))
        chattering_rate = np.mean(np.abs(np.diff(thruster_hist, axis=0))) / dt
        
        results[name] = {
            'eta': eta_hist,
            'nu': nu_hist,
            'tau': tau_hist,
            'thrusters': thruster_hist,
            'error_3d': error_pos_3d,
            'rmse_3d': rmse_3d,
            'chattering': chattering_rate
        }
        print(f"   -> RMSE 3D: {rmse_3d:.3f} m | Chattering: {chattering_rate:.1f} N/s")

    # =========================================================================
    # VISUALISASI LENGKAP 4 PANEL (TRAJEKTORI 2D, SUDUT YAW, ERROR 3D, THRUSTER)
    # =========================================================================
    fig, axes = plt.subplots(2, 2, figsize=(14, 11), dpi=200)
    fig.suptitle("UJI EVALUASI MANUVER: LURUS -> BELOK 1 (KANAN 90°) -> LURUS -> BELOK 2 (KIRI 90°)\nKomparasi 4 Aliran Kendali pada Model Fossen BlueROV2 Heavy (Arus Laut 0.20 m/s)", 
                 fontsize=13, fontweight='bold', y=0.98)
    
    # 1. Panel Trajektori Planar (X vs Y)
    ax1 = axes[0, 0]
    ax1.plot(traj_ref[:, 0], traj_ref[:, 1], 'k--', linewidth=2.2, label='Lintasan Target (Desired)')
    ax1.scatter([0.0], [0.0], color='black', marker='o', s=60, label='Mulai (0,0)')
    ax1.scatter([4.0], [0.0], color='red', marker='x', s=70, label='Titik Belok 1')
    ax1.scatter([4.0], [4.0], color='blue', marker='x', s=70, label='Titik Belok 2')
    ax1.scatter([8.0], [4.0], color='green', marker='s', s=70, label='Target Akhir')
    
    for name, res in results.items():
        ax1.plot(res['eta'][:, 0], res['eta'][:, 1], label=f"{name} (RMSE={res['rmse_3d']:.2f}m)", 
                 color=colors[name], linewidth=2.2)
        
    ax1.set_title("1. Penjejakan Lintasan 2D (Surge X vs Sway Y)", fontweight='bold', fontsize=11)
    ax1.set_xlabel("Posisi X - Maju (meter)")
    ax1.set_ylabel("Posisi Y - Menyamping (meter)")
    ax1.grid(True, linestyle=':', alpha=0.6)
    ax1.legend(loc='best', fontsize=8.5)
    
    # 2. Panel Respon Sudut Hadap (Yaw Heading)
    ax2 = axes[0, 1]
    ax2.plot(time, np.rad2deg(traj_ref[:, 5]), 'k--', linewidth=2.0, label='Target Heading ψ_d')
    for name, res in results.items():
        ax2.plot(time, np.rad2deg(res['eta'][:, 5]), label=name, color=colors[name], linewidth=2.0)
        
    ax2.axvline(8.0, color='gray', linestyle=':', label='Mulai Belok 1 (t=8s)')
    ax2.axvline(18.0, color='gray', linestyle='-.', label='Mulai Belok 2 (t=18s)')
    ax2.set_title("2. Respon Sudut Orientasi Haluan (Yaw Heading)", fontweight='bold', fontsize=11)
    ax2.set_xlabel("Waktu (detik)")
    ax2.set_ylabel("Sudut Yaw (derajat)")
    ax2.grid(True, linestyle=':', alpha=0.6)
    ax2.legend(loc='best', fontsize=8.5)
    
    # 3. Panel Deviasi Error Posisi 3D vs Waktu
    ax3 = axes[1, 0]
    for name, res in results.items():
        ax3.plot(time, res['error_3d'], label=f"{name} (Mean={np.mean(res['error_3d']):.2f}m)", 
                 color=colors[name], linewidth=2.0)
    ax3.set_title("3. Deviasi Error Posisi 3D Euclidean vs Waktu", fontweight='bold', fontsize=11)
    ax3.set_xlabel("Waktu (detik)")
    ax3.set_ylabel("Error Posisi 3D ||e|| (meter)")
    ax3.grid(True, linestyle=':', alpha=0.6)
    ax3.legend(loc='upper left', fontsize=8.5)
    
    # 4. Panel Upaya Pendorong Horizontal (Thruster 1)
    ax4 = axes[1, 1]
    ax4.axhline(40.0, color='red', linestyle=':', linewidth=1.5, label='Batas Maksimal Motor (±40 N)')
    ax4.axhline(-40.0, color='red', linestyle=':', linewidth=1.5)
    for name, res in results.items():
        ax4.plot(time, res['thrusters'][:, 0], label=f"{name} (Chatt={res['chattering']:.1f} N/s)", 
                 color=colors[name], linewidth=1.5, alpha=0.85)
    ax4.set_title("4. Beban Upaya Aktuator Motor (Thruster 1 Horizontal)", fontweight='bold', fontsize=11)
    ax4.set_xlabel("Waktu (detik)")
    ax4.set_ylabel("Gaya Dorong Motor (Newton)")
    ax4.grid(True, linestyle=':', alpha=0.6)
    ax4.legend(loc='lower left', fontsize=8.5)
    
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    output_path = os.path.join(base_dir, 'figures', 'maneuver_straight_turn1_turn2_comparison.png')
    plt.savefig(output_path, dpi=300)
    plt.close()
    print(f"\n[SUKSES] Grafik Komparasi Manuver tersimpan di: {output_path}")

    # Simpan juga metrik ke CSV
    csv_path = os.path.join(base_dir, 'data', 'maneuver_straight_turn1_turn2_metrics.csv')
    with open(csv_path, 'w') as f:
        f.write("Controller,RMSE_3D_m,Mean_Error_m,Max_Error_m,Chattering_Rate_N_per_s\n")
        for name, res in results.items():
            f.write(f"{name},{res['rmse_3d']:.4f},{np.mean(res['error_3d']):.4f},{np.max(res['error_3d']):.4f},{res['chattering']:.2f}\n")
    print(f"[SUKSES] CSV Metrik tersimpan di: {csv_path}")

if __name__ == '__main__':
    run_maneuver_simulation()
