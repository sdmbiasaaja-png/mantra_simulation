#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
BENCHMARK PERFORMA SISTEM KENDALI BLUEROV2 HEAVY (6-DOF)
Linear PID vs. Nonlinear Model-Based PID vs. Optimal LQR vs. SMC
Berdasarkan Model Matematika Chu-Jou Wu (Flinders University, 2018)
================================================================================
"""

import os
import numpy as np
import matplotlib.pyplot as plt
from bluerov2_heavy_model import BlueROV2HeavyModel
from controllers import (
    LinearConventionalPID,
    NonlinearModelBasedPID,
    OptimalLQRController,
    SlidingModeController
)

def run_step_response_sim(model, controller, target_eta, t_span=20.0, dt=0.02, current_ned=np.zeros(3)):
    """Simulasi respon step 6-DOF dengan integrasi numerik Runge-Kutta 4th order (RK4)"""
    n_steps = int(t_span / dt)
    time = np.linspace(0, t_span, n_steps)
    
    # State: eta (6,), nu (6,)
    eta = np.zeros(6)
    nu = np.zeros(6)
    
    eta_history = np.zeros((n_steps, 6))
    nu_history = np.zeros((n_steps, 6))
    tau_history = np.zeros((n_steps, 6))
    thruster_history = np.zeros((n_steps, 8))
    
    for k in range(n_steps):
        # Hitung sinyal kendali berdasarkan tipe kontroler
        if isinstance(controller, NonlinearModelBasedPID):
            tau, _, _, _ = controller.compute(target_eta, np.zeros(6), np.zeros(6), eta, nu, model, current_ned=current_ned)
        elif isinstance(controller, OptimalLQRController):
            tau, _ = controller.compute(target_eta, eta, nu, model)
        elif isinstance(controller, SlidingModeController):
            tau, _, _ = controller.compute(target_eta, np.zeros(6), eta, nu, model)
        else: # LinearConventionalPID
            tau, _ = controller.compute(target_eta, eta, model)
            
        # Alokasi thruster dengan batas fisik T200 (+-40 N)
        f_clamped, tau_actual = model.allocate_thrust(tau)
        
        # Simpan riwayat
        eta_history[k, :] = eta
        nu_history[k, :] = nu
        tau_history[k, :] = tau_actual
        thruster_history[k, :] = f_clamped
        
        # RK4 Integrator menggunakan model.dynamics
        k1_eta, k1_nu = model.dynamics(eta, nu, tau_actual, current_ned=current_ned)
        
        k2_eta, k2_nu = model.dynamics(
            eta + 0.5 * dt * k1_eta,
            nu + 0.5 * dt * k1_nu,
            tau_actual,
            current_ned=current_ned
        )
        
        k3_eta, k3_nu = model.dynamics(
            eta + 0.5 * dt * k2_eta,
            nu + 0.5 * dt * k2_nu,
            tau_actual,
            current_ned=current_ned
        )
        
        k4_eta, k4_nu = model.dynamics(
            eta + dt * k3_eta,
            nu + dt * k3_nu,
            tau_actual,
            current_ned=current_ned
        )
        
        eta = eta + (dt / 6.0) * (k1_eta + 2*k2_eta + 2*k3_eta + k4_eta)
        nu = nu + (dt / 6.0) * (k1_nu + 2*k2_nu + 2*k3_nu + k4_nu)
        
    return time, eta_history, nu_history, tau_history, thruster_history

def calculate_metrics(time, actual, target):
    """Menghitung metrik performa: Rise time, Settling time (2%), Overshoot (%), Steady State Error, ISE"""
    dt = time[1] - time[0]
    final_val = target
    if abs(final_val) < 1e-5:
        final_val = 1e-5
        
    # Overshoot
    peak_val = np.max(actual) if target >= 0 else np.min(actual)
    overshoot = max(0.0, ((peak_val - target) / abs(target)) * 100.0)
    
    # Settling time (toleransi 2%)
    tolerance = 0.02 * abs(target)
    settled_indices = np.where(np.abs(actual - target) > tolerance)[0]
    settling_time = time[settled_indices[-1]] if len(settled_indices) > 0 else 0.0
    
    # Rise time (10% to 90%)
    val_10 = 0.1 * target
    val_90 = 0.9 * target
    idx_10 = np.where(actual >= val_10)[0]
    idx_90 = np.where(actual >= val_90)[0]
    rise_time = (time[idx_90[0]] - time[idx_10[0]]) if (len(idx_10) > 0 and len(idx_90) > 0) else 0.0
    
    # Steady state error (rata-rata 10% terakhir)
    last_samples = int(len(actual) * 0.1)
    ess = np.abs(np.mean(actual[-last_samples:] - target))
    
    # ISE (Integral Square Error)
    ise = np.sum((actual - target)**2) * dt
    
    return {
        'rise_time': rise_time,
        'settling_time': settling_time,
        'overshoot': overshoot,
        'ess': ess,
        'ise': ise
    }

def main():
    print("=" * 80)
    print(" MENJALANKAN SIMULASI BENCHMARK SISTEM KENDALI BLUEROV2 HEAVY")
    print(" Membandingkan: Linear PID vs Model-Based Nonlinear PID vs Optimal LQR")
    print("=" * 80)
    
    figures_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
    os.makedirs(figures_dir, exist_ok=True)
    
    model = BlueROV2HeavyModel()
    
    # Inisialisasi Kontroler
    pid_linear = LinearConventionalPID(dt=0.02)
    pid_model_based = NonlinearModelBasedPID(dt=0.02)
    lqr_controller = OptimalLQRController(model, dt=0.02)
    
    controllers = {
        'Linear PID (Empiris)': pid_linear,
        'Nonlinear Model-Based PID': pid_model_based,
        'Optimal LQR': lqr_controller
    }
    
    colors = {
        'Linear PID (Empiris)': '#d9534f',      # Merah coral
        'Nonlinear Model-Based PID': '#0275d8', # Biru solid
        'Optimal LQR': '#5cb85c'                # Hijau emerald
    }
    
    # -------------------------------------------------------------------------
    # 1. STEP RESPONSES PADA 4 DERAJAT KEBEBASAN UTAMA (SURGE, SWAY, HEAVE, YAW)
    # -------------------------------------------------------------------------
    print("\n[1/4] Menjalankan Benchmark Respon Step 6-DOF...")
    target_step = np.array([2.0, 1.5, 1.5, 0.0, 0.0, np.deg2rad(45.0)]) # Surge 2m, Sway 1.5m, Heave 1.5m, Yaw 45 deg
    
    results = {}
    metrics_summary = {}
    
    for name, ctrl in controllers.items():
        if hasattr(ctrl, 'reset'):
            ctrl.reset()
        t, eta_hist, nu_hist, tau_hist, thr_hist = run_step_response_sim(model, ctrl, target_step, t_span=15.0, dt=0.02)
        results[name] = {
            'time': t,
            'eta': eta_hist,
            'nu': nu_hist,
            'tau': tau_hist,
            'thrusters': thr_hist
        }
        
        # Hitung metrik Surge dan Yaw
        m_surge = calculate_metrics(t, eta_hist[:, 0], target_step[0])
        m_yaw = calculate_metrics(t, np.rad2deg(eta_hist[:, 5]), np.rad2deg(target_step[5]))
        metrics_summary[name] = {'surge': m_surge, 'yaw': m_yaw}
        
    # Plot Step Responses
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle('PERBANDINGAN RESPON STEP 6-DOF PADA BLUEROV2 HEAVY (WU 2018)\nLinear PID vs Model-Based Nonlinear PID vs Optimal LQR', fontsize=14, fontweight='bold', y=0.98)
    
    dofs = [
        (0, 'Surge (x) - Translasi Maju', 'Posisi X (m)', target_step[0], 0, 0),
        (1, 'Sway (y) - Translasi Menyamping', 'Posisi Y (m)', target_step[1], 0, 1),
        (2, 'Heave (z) - Kedalaman (Depth)', 'Posisi Z (m)', target_step[2], 1, 0),
        (5, 'Yaw (ψ) - Orientasi Hadap', 'Sudut Yaw (derajat)', np.rad2deg(target_step[5]), 1, 1),
    ]
    
    for dof_idx, title, ylabel, target_val, row, col in dofs:
        ax = axes[row, col]
        ax.axhline(target_val, color='black', linestyle='--', linewidth=1.5, label=f'Target ({target_val:.1f})')
        
        for name, data in results.items():
            if dof_idx == 5:
                vals = np.rad2deg(data['eta'][:, dof_idx])
            else:
                vals = data['eta'][:, dof_idx]
            ax.plot(data['time'], vals, label=name, color=colors[name], linewidth=2.2)
            
        ax.set_title(title, fontweight='bold', fontsize=11)
        ax.set_xlabel('Waktu (detik)', fontsize=10)
        ax.set_ylabel(ylabel, fontsize=10)
        ax.grid(True, linestyle=':', alpha=0.6)
        ax.legend(loc='lower right' if row == 1 and col == 0 else 'best', framealpha=0.9)
        
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    step_plot_path = os.path.join(figures_dir, 'step_responses_6dof_comparison.png')
    plt.savefig(step_plot_path, dpi=300)
    plt.close()
    print(f"  -> Plot tersimpan: {step_plot_path}")
    
    # -------------------------------------------------------------------------
    # 2. TRACKING TRAJEKTORI 3D DENGAN GANGGUAN ARUS LAUT (OCEAN CURRENT DISTURBANCE)
    # -------------------------------------------------------------------------
    print("\n[2/4] Menjalankan Benchmark Tracking 3D dengan Gangguan Arus Laut...")
    t_traj = np.linspace(0, 30, 1500)
    dt_traj = t_traj[1] - t_traj[0]
    
    # Lintasan 3D Heliks / Spline di Sadeng
    x_ref = 3.0 * np.sin(0.2 * t_traj)
    y_ref = 3.0 * (1 - np.cos(0.2 * t_traj))
    z_ref = 0.1 * t_traj + 0.5  # Penyelaman bertahap
    psi_ref = np.unwrap(np.arctan2(np.gradient(y_ref), np.gradient(x_ref)))
    
    # Arus laut berarah timur laut (45 deg) kecepatan 0.25 m/s di kerangka NED
    current_ned = np.array([0.25 * np.cos(np.pi/4), 0.25 * np.sin(np.pi/4), 0.05])
    
    traj_results = {}
    for name, ctrl in controllers.items():
        if hasattr(ctrl, 'reset'):
            ctrl.reset()
            
        eta = np.zeros(6)
        nu = np.zeros(6)
        traj_hist = np.zeros((len(t_traj), 6))
        
        for k in range(len(t_traj)):
            target_k = np.array([x_ref[k], y_ref[k], z_ref[k], 0.0, 0.0, psi_ref[k]])
            
            if isinstance(ctrl, NonlinearModelBasedPID):
                tau, _, _, _ = ctrl.compute(target_k, np.zeros(6), np.zeros(6), eta, nu, model, current_ned=current_ned)
            elif isinstance(ctrl, OptimalLQRController):
                tau, _ = ctrl.compute(target_k, eta, nu, model)
            else:
                tau, _ = ctrl.compute(target_k, eta, model)
                
            f_clamped, tau_act = model.allocate_thrust(tau)
            traj_hist[k, :] = eta
            
            # Integrasi RK4
            k1_e, k1_n = model.dynamics(eta, nu, tau_act, current_ned=current_ned)
            k2_e, k2_n = model.dynamics(eta + 0.5*dt_traj*k1_e, nu + 0.5*dt_traj*k1_n, tau_act, current_ned=current_ned)
            k3_e, k3_n = model.dynamics(eta + 0.5*dt_traj*k2_e, nu + 0.5*dt_traj*k2_n, tau_act, current_ned=current_ned)
            k4_e, k4_n = model.dynamics(eta + dt_traj*k3_e, nu + dt_traj*k3_n, tau_act, current_ned=current_ned)
            
            eta = eta + (dt_traj/6.0)*(k1_e + 2*k2_e + 2*k3_e + k4_e)
            nu = nu + (dt_traj/6.0)*(k1_n + 2*k2_n + 2*k3_n + k4_n)
            
        traj_results[name] = traj_hist
        
    # Plot Trajektori 3D & Tracking Error
    fig = plt.figure(figsize=(15, 6))
    
    # 3D Subplot
    ax3d = fig.add_subplot(1, 2, 1, projection='3d')
    ax3d.plot(x_ref, y_ref, z_ref, 'k--', linewidth=2.0, label='Lintasan Target (Desired)')
    
    for name, hist in traj_results.items():
        ax3d.plot(hist[:, 0], hist[:, 1], hist[:, 2], label=name, color=colors[name], linewidth=2.2)
        
    ax3d.set_title('Trajektori 3D di Bawah Gangguan Arus Laut ($V_c = 0.25$ m/s)', fontweight='bold')
    ax3d.set_xlabel('X - Surge (m)')
    ax3d.set_ylabel('Y - Sway (m)')
    ax3d.set_zlabel('Z - Depth (m)')
    ax3d.invert_zaxis() # Z ke bawah lebih dalam
    ax3d.legend(loc='upper right', framealpha=0.9)
    
    # Subplot Tracking Error Over Time
    ax_err = fig.add_subplot(1, 2, 2)
    for name, hist in traj_results.items():
        err_euclidean = np.sqrt((hist[:, 0] - x_ref)**2 + (hist[:, 1] - y_ref)**2 + (hist[:, 2] - z_ref)**2)
        ax_err.plot(t_traj, err_euclidean, label=f"{name} (Mean: {np.mean(err_euclidean):.3f} m)", color=colors[name], linewidth=2.0)
        
    ax_err.set_title('Deviasi Error Posisi 3D Euclidean vs. Waktu', fontweight='bold')
    ax_err.set_xlabel('Waktu (detik)', fontsize=10)
    ax_err.set_ylabel('Norm Error Posisi ||e|| (m)', fontsize=10)
    ax_err.grid(True, linestyle=':', alpha=0.6)
    ax_err.legend(loc='upper right', framealpha=0.9)
    
    plt.tight_layout()
    traj_plot_path = os.path.join(figures_dir, 'trajectory_3d_path_following_comparison.png')
    plt.savefig(traj_plot_path, dpi=300)
    plt.close()
    print(f"  -> Plot tersimpan: {traj_plot_path}")
    
    # -------------------------------------------------------------------------
    # 3. KEBUTUHAN GAYA & PEMBAGIAN KERJA 8 THRUSTER (THRUSTER EFFORTS)
    # -------------------------------------------------------------------------
    print("\n[3/4] Menganalisis Distribusi Gaya & Saturasi 8 Thruster...")
    fig, axes = plt.subplots(4, 2, figsize=(14, 12), sharex=True)
    fig.suptitle('DISTRIBUSI GAYA DORONG 8 THRUSTER BLUEROV2 HEAVY\nLinear PID vs Model-Based Nonlinear PID vs Optimal LQR', fontsize=13, fontweight='bold', y=0.99)
    
    thruster_labels = [
        'Thruster 1: Depan-Kanan (Horizontal 45°)',
        'Thruster 2: Depan-Kiri (Horizontal 45°)',
        'Thruster 3: Belakang-Kanan (Horizontal 45°)',
        'Thruster 4: Belakang-Kiri (Horizontal 45°)',
        'Thruster 5: Vertikal Depan-Kanan',
        'Thruster 6: Vertikal Depan-Kiri',
        'Thruster 7: Vertikal Belakang-Kanan',
        'Thruster 8: Vertikal Belakang-Kiri'
    ]
    
    t_step = results['Linear PID (Empiris)']['time']
    th_lin = results['Linear PID (Empiris)']['thrusters']
    th_mb = results['Nonlinear Model-Based PID']['thrusters']
    th_lqr = results['Optimal LQR']['thrusters']
    
    for i in range(8):
        row = i // 2
        col = i % 2
        ax = axes[row, col]
        ax.plot(t_step, th_lin[:, i], label='Linear PID', color='#d9534f', linestyle='--', alpha=0.8)
        ax.plot(t_step, th_mb[:, i], label='Model-Based PID', color='#0275d8', linewidth=1.8)
        ax.plot(t_step, th_lqr[:, i], label='LQR', color='#5cb85c', linestyle=':', linewidth=1.8)
        ax.axhline(model.max_thrust, color='red', linestyle=':', label='Batas Max (+40 N)')
        ax.axhline(-model.max_thrust, color='red', linestyle=':')
        ax.set_title(thruster_labels[i], fontsize=9, fontweight='bold')
        ax.set_ylabel('Gaya (N)', fontsize=8)
        ax.grid(True, linestyle=':', alpha=0.5)
        if i == 0:
            ax.legend(loc='lower right', fontsize=8)
            
    for col in range(2):
        axes[3, col].set_xlabel('Waktu (detik)', fontsize=10)
        
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    thrust_plot_path = os.path.join(figures_dir, 'thruster_efforts_comparison.png')
    plt.savefig(thrust_plot_path, dpi=300)
    plt.close()
    print(f"  -> Plot tersimpan: {thrust_plot_path}")
    
    # -------------------------------------------------------------------------
    # 4. UJI KETAHANAN ROBUSTNESS MONTE CARLO (60 ITERASI PER KONTROLER)
    # -------------------------------------------------------------------------
    print("\n[4/4] Menjalankan 60 Uji Monte Carlo dengan Ketidakpastian Parameter ±15% & Arus Acak...")
    n_mc = 60
    rmse_results = {name: [] for name in controllers.keys()}
    
    np.random.seed(42)
    t_mc_span = 8.0
    dt_mc = 0.05
    n_mc_steps = int(t_mc_span / dt_mc)
    t_mc = np.linspace(0, t_mc_span, n_mc_steps)
    target_mc = np.array([1.5, 1.0, 1.0, 0.0, 0.0, np.deg2rad(30)])
    
    for trial in range(n_mc):
        # Perturbasi parameter model acak ±15%
        m_factor = np.random.uniform(0.85, 1.15)
        d_factor = np.random.uniform(0.80, 1.20)
        c_rand = np.array([
            np.random.uniform(-0.3, 0.3),
            np.random.uniform(-0.3, 0.3),
            np.random.uniform(-0.08, 0.08)
        ])
        
        # Buat model perturbasi
        perturbed_model = BlueROV2HeavyModel()
        perturbed_model.m *= m_factor
        perturbed_model.M *= m_factor
        perturbed_model.M_inv = np.linalg.inv(perturbed_model.M)
        perturbed_model.D_L_diag *= d_factor
        perturbed_model.D_NL_diag *= d_factor
        
        for name, ctrl in controllers.items():
            if hasattr(ctrl, 'reset'):
                ctrl.reset()
            eta_p = np.zeros(6)
            nu_p = np.zeros(6)
            errors = []
            
            for k in range(n_mc_steps):
                if isinstance(ctrl, NonlinearModelBasedPID):
                    tau, _, _, _ = ctrl.compute(target_mc, np.zeros(6), np.zeros(6), eta_p, nu_p, perturbed_model, current_ned=c_rand)
                elif isinstance(ctrl, OptimalLQRController):
                    tau, _ = ctrl.compute(target_mc, eta_p, nu_p, perturbed_model)
                else:
                    tau, _ = ctrl.compute(target_mc, eta_p, perturbed_model)
                    
                f_clamped, tau_act = perturbed_model.allocate_thrust(tau)
                
                # Integrasi RK4
                k1_e, k1_n = perturbed_model.dynamics(eta_p, nu_p, tau_act, current_ned=c_rand)
                k2_e, k2_n = perturbed_model.dynamics(eta_p + 0.5*dt_mc*k1_e, nu_p + 0.5*dt_mc*k1_n, tau_act, current_ned=c_rand)
                k3_e, k3_n = perturbed_model.dynamics(eta_p + 0.5*dt_mc*k2_e, nu_p + 0.5*dt_mc*k2_n, tau_act, current_ned=c_rand)
                k4_e, k4_n = perturbed_model.dynamics(eta_p + dt_mc*k3_e, nu_p + dt_mc*k3_n, tau_act, current_ned=c_rand)
                
                eta_p += (dt_mc/6.0)*(k1_e + 2*k2_e + 2*k3_e + k4_e)
                nu_p += (dt_mc/6.0)*(k1_n + 2*k2_n + 2*k3_n + k4_n)
                
                # Simpan error euclidean posisi (X, Y, Z)
                err_pos = np.linalg.norm(eta_p[:3] - target_mc[:3])
                errors.append(err_pos)
                
            rmse = np.sqrt(np.mean(np.array(errors)**2))
            rmse_results[name].append(rmse)
            
    # Plot Monte Carlo Boxplot & Distribusi
    fig, ax = plt.subplots(figsize=(10, 6))
    data_to_plot = [rmse_results[name] for name in controllers.keys()]
    
    box = ax.boxplot(data_to_plot, patch_artist=True, labels=list(controllers.keys()), notch=True)
    box_colors = ['#f2dede', '#d9edf7', '#dff0d8']
    edge_colors = ['#d9534f', '#0275d8', '#5cb85c']
    
    for patch, b_color, e_color in zip(box['boxes'], box_colors, edge_colors):
        patch.set_facecolor(b_color)
        patch.set_edgecolor(e_color)
        patch.set_linewidth(2.0)
        
    for median in box['medians']:
        median.set(color='black', linewidth=2.0)
        
    # Tambahkan titik jitter
    for i, name in enumerate(controllers.keys()):
        y = rmse_results[name]
        x = np.random.normal(i + 1, 0.04, size=len(y))
        ax.plot(x, y, 'o', alpha=0.6, color=edge_colors[i], markersize=5)
        
    ax.set_title(f'UJI KETAHANAN ROBUSTNESS MONTE CARLO ({n_mc} Simulasi)\nVariasi Massa & Redaman ±15%, Gangguan Arus Acak hingga 0.3 m/s', fontsize=12, fontweight='bold')
    ax.set_ylabel('Root Mean Square Error (RMSE) Posisi (meter)', fontsize=11)
    ax.grid(True, linestyle=':', alpha=0.6)
    
    # Tambahkan anotasi teks rata-rata
    means = [np.mean(rmse_results[name]) for name in controllers.keys()]
    stds = [np.std(rmse_results[name]) for name in controllers.keys()]
    summary_text = (
        f"Mean RMSE:\n"
        f"• Linear PID: {means[0]:.3f} ± {stds[0]:.3f} m\n"
        f"• Model-Based PID: {means[1]:.3f} ± {stds[1]:.3f} m (Tereduksi {((means[0]-means[1])/means[0])*100:.1f}%)\n"
        f"• Optimal LQR: {means[2]:.3f} ± {stds[2]:.3f} m (Tereduksi {((means[0]-means[2])/means[0])*100:.1f}%)"
    )
    ax.text(0.03, 0.80, summary_text, transform=ax.transAxes, fontsize=10,
            bbox=dict(boxstyle="round,pad=0.5", facecolor="white", edgecolor="gray", alpha=0.9))
            
    plt.tight_layout()
    mc_plot_path = os.path.join(figures_dir, 'monte_carlo_robustness_analysis.png')
    plt.savefig(mc_plot_path, dpi=300)
    plt.close()
    print(f"  -> Plot tersimpan: {mc_plot_path}")
    
    # Cetak Ringkasan Performa Akhir
    print("\n" + "=" * 80)
    print(" RINGKASAN KUANTITATIF BENCHMARK KONTROLER BLUEROV2 HEAVY")
    print("=" * 80)
    print(f"{'Metode Kontrol':<28} | {'Rise Time (s)':<14} | {'Settling (s)':<13} | {'Overshoot (%)':<14} | {'RMSE MC (m)':<12}")
    print("-" * 87)
    for i, name in enumerate(controllers.keys()):
        m_s = metrics_summary[name]['surge']
        print(f"{name:<28} | {m_s['rise_time']:<14.2f} | {m_s['settling_time']:<13.2f} | {m_s['overshoot']:<14.1f} | {means[i]:<12.3f}")
    print("=" * 87)

if __name__ == '__main__':
    main()
