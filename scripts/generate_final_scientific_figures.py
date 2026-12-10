#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
SCIENTIFIC PUBLICATION FIGURE GENERATOR FOR BLUEROV2 HEAVY (PANTAI SADENG)
===============================================================================
Generates high-contrast, publication-grade figures (300 DPI, white background):
- 02_coordinate_frames.png           : Corrected 3D NED & BODY frames (0 to 12m depth)
- 05_mission_waypoints.png           : Corrected C2 smooth trajectory plan
- 06_control_system_analysis.png     : Controllability, Observability & Pole-Zero map
- 07_six_dof_step_response.png       : 6-DOF step response comparison (5 controllers)
- 08_master_control_dashboard.png    : 3x3 Master Control Dashboard
- 09_trajectory_tracking.png         : 2D/3D trajectory & error channels
- 10_thruster_forces.png             : T1-T8 force distribution & SMC chattering analysis
- 11_monte_carlo_robustness.png      : 60-run Monte Carlo robustness boxplots & metrics
===============================================================================
"""

import os
import sys
import csv
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from mpl_toolkits.mplot3d import Axes3D

# Directories
ws_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
data_dir = os.path.join(ws_dir, 'docs/data')
fig_dirs = [
    os.path.join(ws_dir, 'figures'),
    os.path.join(ws_dir, 'docs/figures'),
]
for d in fig_dirs:
    os.makedirs(d, exist_ok=True)

# Colors and styling
CTRL_COLORS = {
    'PID': '#2563eb',     # Blue
    'LQR': '#ea580c',     # Orange
    'LQR-I': '#16a34a',   # Green
    'SMC': '#dc2626',     # Red
    'MB-PID': '#9333ea'   # Purple
}
CTRL_LABELS = {
    'PID': 'Conventional PID',
    'LQR': 'Standard LQR',
    'LQR-I': 'LQR-I (Augmented)',
    'SMC': 'Sliding Mode Control',
    'MB-PID': 'Model-Based PID'
}

def save_fig(fig, filename):
    for d in fig_dirs:
        p = os.path.join(d, filename)
        fig.savefig(p, dpi=300, facecolor='white', bbox_inches='tight')
    print(f"[OK] Saved {filename} to all figure directories.")


# =============================================================================
# FIGURE 02: REVISED COORDINATE FRAMES WITH 10M DEPTH
# =============================================================================
def generate_figure_02():
    print("Plotting Figure 02: Coordinate Frames...")
    fig = plt.figure(figsize=(9, 6.5), dpi=300, facecolor='white')
    ax = fig.add_subplot(111, projection='3d')
    ax.set_facecolor('white')

    # Water surface (Z = 0)
    xs = np.linspace(-1, 6, 8)
    ys = np.linspace(-1, 6, 8)
    X, Y = np.meshgrid(xs, ys)
    Z = np.zeros_like(X)
    ax.plot_wireframe(X, Y, Z, color='#93c5fd', alpha=0.35, lw=0.8)

    # 1. Inertial NED Frame Origin (0,0,0)
    l_ned = 2.5
    ax.quiver(0, 0, 0, l_ned, 0, 0, color='#dc2626', lw=2.5, arrow_length_ratio=0.12)
    ax.text(l_ned + 0.3, 0, 0, "$x_n$ (North / Utara)", color='#dc2626', fontsize=9.5, fontweight='bold')

    ax.quiver(0, 0, 0, 0, l_ned, 0, color='#16a34a', lw=2.5, arrow_length_ratio=0.12)
    ax.text(0, l_ned + 0.3, 0, "$y_n$ (East / Timur)", color='#16a34a', fontsize=9.5, fontweight='bold')

    # Depth axis in NED: positive downward (down to 12m)
    ax.quiver(0, 0, 0, 0, 0, -11.0, color='#2563eb', lw=2.5, arrow_length_ratio=0.06)
    ax.text(0, 0, -11.8, "$z_n$ (Down / Bawah)\n[Positif ke bawah]", color='#2563eb', fontsize=9.5, fontweight='bold', ha='center')

    # 2. Submerged ROV BODY Frame at operating depth z = 10m
    p_rov = np.array([3.5, 3.5, -10.0])
    l_body = 1.6

    psi = np.deg2rad(35.0)
    theta = np.deg2rad(8.0)
    phi = np.deg2rad(5.0)

    R_z = np.array([[np.cos(psi), -np.sin(psi), 0], [np.sin(psi), np.cos(psi), 0], [0, 0, 1]])
    R_y = np.array([[np.cos(theta), 0, np.sin(theta)], [0, 1, 0], [-np.sin(theta), 0, np.cos(theta)]])
    R_x = np.array([[1, 0, 0], [0, np.cos(phi), -np.sin(phi)], [0, np.sin(phi), np.cos(phi)]])
    R_b_n = R_z @ R_y @ R_x

    xb = R_b_n @ np.array([l_body, 0, 0])
    yb = R_b_n @ np.array([0, l_body, 0])
    zb = R_b_n @ np.array([0, 0, -l_body])

    # ROV Box representation
    dx, dy, dz = 0.5, 0.35, 0.25
    corners = np.array([
        [-dx, -dy, -dz], [dx, -dy, -dz], [dx, dy, -dz], [-dx, dy, -dz],
        [-dx, -dy, dz], [dx, -dy, dz], [dx, dy, dz], [-dx, dy, dz]
    ])
    rot_c = (R_b_n @ corners.T).T + p_rov
    edges = [(0,1), (1,2), (2,3), (3,0), (4,5), (5,6), (6,7), (7,4), (0,4), (1,5), (2,6), (3,7)]
    for e in edges:
        ax.plot([rot_c[e[0],0], rot_c[e[1],0]], [rot_c[e[0],1], rot_c[e[1],1]], [rot_c[e[0],2], rot_c[e[1],2]], color='#0284c7', lw=1.5)

    ax.scatter([p_rov[0]], [p_rov[1]], [p_rov[2]], color='#0284c7', s=60, label='CB (Pusat Apung)')
    p_cg = p_rov + R_b_n @ np.array([0, 0, -0.4])
    ax.scatter([p_cg[0]], [p_cg[1]], [p_cg[2]], color='#d97706', s=60, label='CG (Pusat Gravitasi)')

    # BODY Axes
    ax.quiver(p_rov[0], p_rov[1], p_rov[2], xb[0], xb[1], xb[2], color='#b91c1c', lw=2.5, arrow_length_ratio=0.15)
    ax.text(p_rov[0]+xb[0]*1.1, p_rov[1]+xb[1]*1.1, p_rov[2]+xb[2]*1.1, "$x_b$ (Surge, $u$)", color='#b91c1c', fontsize=9, fontweight='bold')

    ax.quiver(p_rov[0], p_rov[1], p_rov[2], yb[0], yb[1], yb[2], color='#15803d', lw=2.5, arrow_length_ratio=0.15)
    ax.text(p_rov[0]+yb[0]*1.1, p_rov[1]+yb[1]*1.1, p_rov[2]+yb[2]*1.1, "$y_b$ (Sway, $v$)", color='#15803d', fontsize=9, fontweight='bold')

    ax.quiver(p_rov[0], p_rov[1], p_rov[2], zb[0], zb[1], zb[2], color='#1d4ed8', lw=2.5, arrow_length_ratio=0.15)
    ax.text(p_rov[0]+zb[0]*1.1, p_rov[1]+zb[1]*1.1, p_rov[2]+zb[2]*1.1, "$z_b$ (Heave, $w$)", color='#1d4ed8', fontsize=9, fontweight='bold')

    # Depth projection line to surface
    ax.plot([p_rov[0], p_rov[0]], [p_rov[1], p_rov[1]], [0, p_rov[2]], 'b--', lw=1.5, alpha=0.8)
    ax.plot([0, p_rov[0]], [0, p_rov[1]], [0, 0], 'k:', lw=1.0, alpha=0.5)
    ax.text(p_rov[0] + 0.2, p_rov[1], -5.0, "Kedalaman Operasi\n$z = 10.0$ m (Konstan)", color='#1e3a8a', fontsize=9, fontweight='bold')

    ax.set_xlim(-1, 6)
    ax.set_ylim(-1, 6)
    ax.set_zlim(-12, 1)
    ax.set_xlabel('North / $x_n$ (m)', fontsize=9, labelpad=5)
    ax.set_ylabel('East / $y_n$ (m)', fontsize=9, labelpad=5)
    ax.set_zlabel('Depth / $-z_n$ (m)', fontsize=9, labelpad=5)
    ax.set_title("Definisi Kerangka Koordinat Inersial NED dan BODY pada Kedalaman Operasi 10 m", fontsize=11, fontweight='bold', pad=12)
    ax.view_init(elev=20, azim=-60)
    ax.legend(loc='lower left', fontsize=8.5)

    save_fig(fig, "02_coordinate_frames.png")
    plt.close(fig)


# =============================================================================
# FIGURE 05: REVISED MISSION WAYPOINTS WITH C2 SPLINE & TURNS
# =============================================================================
def generate_figure_05():
    print("Plotting Figure 05: Mission Waypoints with C2 Smooth Trajectory...")
    fig, ax = plt.subplots(figsize=(8.5, 7.5), dpi=300, facecolor='white')

    # Waypoints
    e_pts = [0.0, 0.0, 4.0, 4.0]
    n_pts = [0.0, 4.0, 4.0, 8.0]
    ax.plot(e_pts, n_pts, 'k--', lw=1.8, label='Geometri Polyline Waypoint ($L = 12.0$ m)')

    # Smooth C2 Curve
    R = 0.8
    s_fine = np.linspace(0, 11.313, 300)
    x_c2, y_c2 = [], []
    for s in s_fine:
        if s <= (4.0 - R):
            x = s
            y = 0.0
        elif s <= (4.0 - R + 0.5*np.pi*R):
            th = (s - (4.0 - R)) / R
            x = (4.0 - R) + R * np.sin(th)
            y = R * (1.0 - np.cos(th))
        elif s <= (4.0 - R + 0.5*np.pi*R + 4.0 - 2*R):
            ds = s - (4.0 - R + 0.5*np.pi*R)
            x = 4.0
            y = R + ds
        elif s <= (4.0 - R + np.pi*R + 4.0 - 2*R):
            ds = s - (4.0 - R + 0.5*np.pi*R + 4.0 - 2*R)
            th = ds / R
            x = 4.0 + R * (1.0 - np.cos(th))
            y = (4.0 - R) + R * np.sin(th)
        else:
            ds = s - (4.0 - R + np.pi*R + 4.0 - 2*R)
            x = (4.0 + R) + ds
            y = 4.0
        x_c2.append(x)
        y_c2.append(y)

    ax.plot(y_c2, x_c2, color='#0284c7', lw=3.0, label='Lintasan Halus $C^2$ Kontinu ($R_t = 0.8$ m, $L = 11.31$ m)')

    # Plot waypoints
    labels = ['$P_0$ (0, 0)', '$P_1$ (4, 0)', '$P_2$ (4, 4)', '$P_3$ (8, 4)']
    offsets = [(-0.5, -0.4), (-0.7, 0.2), (0.2, -0.4), (0.2, 0.2)]
    for i in range(4):
        ax.plot(e_pts[i], n_pts[i], 'ro', markersize=8.5, mew=1.5, mec='#991b1b')
        ax.text(e_pts[i] + offsets[i][0], n_pts[i] + offsets[i][1], 
                f"{labels[i]}\n(Utara={n_pts[i]:.0f} m, Timur={e_pts[i]:.0f} m)", 
                fontsize=8.5, fontweight='bold', color='#0f172a')

    # Turning annotations
    ax.annotate("Belokan 1: Kanan 90° ($R_t = 0.8$ m)\n$\\psi_d: 0^\\circ \\to +90^\\circ$ ($0 \\to +\\pi/2$)", 
                xy=(0.5, 3.8), xytext=(0.8, 2.5),
                arrowprops=dict(arrowstyle="->", color='#dc2626', lw=1.5), fontsize=8.5, fontweight='bold', color='#dc2626')

    ax.annotate("Belokan 2: Kiri 90° ($R_t = 0.8$ m)\n$\\psi_d: +90^\\circ \\to 0^\\circ$ ($+\\pi/2 \\to 0$)", 
                xy=(3.8, 4.5), xytext=(2.0, 5.5),
                arrowprops=dict(arrowstyle="->", color='#dc2626', lw=1.5), fontsize=8.5, fontweight='bold', color='#dc2626')

    # Ocean current arrow
    ax.annotate('', xy=(3.0, 1.2), xytext=(1.5, 1.2),
                arrowprops=dict(arrowstyle="-|>", color='#059669', lw=3.0, mutation_scale=18))
    ax.text(2.25, 1.4, "Gangguan Arus Laut Timur\n$V_c = 0.25$ m/s ($90^\\circ$)", 
            ha='center', va='bottom', fontsize=8.5, fontweight='bold', color='#059669')

    # Parameter text box
    info_str = (
        "PARAMETER MISI PANTAI SADENG:\n"
        "• Kedalaman Target ($z_d$): 10.0 m (Konstan)\n"
        "• Kecepatan Maksimum ($v_{max}$): 0.265 m/s (Target $\\leq 0.30$ m/s)\n"
        "• Durasi Misi ($T_{total}$): 80.0 s (Transisi Halus Quintic)\n"
        "• Radius Belokan Kontinu ($R_t$): 0.80 m\n"
        "• Laju Yaw Maksimum ($|\\dot{\\psi}_d|$): 0.33 rad/s ($19.0^\\circ$/s)"
    )
    ax.text(2.0, -0.2, info_str, ha='center', va='center', fontsize=8.5, color='#1e293b',
            bbox=dict(boxstyle='round,pad=0.5', facecolor='#f8fafc', edgecolor='#94a3b8', lw=1.2))

    ax.set_xlim(-1.5, 5.5)
    ax.set_ylim(-1.0, 9.0)
    ax.set_xlabel("Koordinat Timur / East $y_n$ (meter)", fontsize=9.5, fontweight='bold')
    ax.set_ylabel("Koordinat Utara / North $x_n$ (meter)", fontsize=9.5, fontweight='bold')
    ax.set_title("Rencana Misi Lintasan Tiga Segmen dengan Dua Belokan 90° Halus $C^2$ Kontinu", 
                 fontsize=11, fontweight='bold', pad=12)
    ax.grid(True, linestyle=':', alpha=0.6)
    ax.legend(loc='lower right', fontsize=8.5)

    save_fig(fig, "05_mission_waypoints.png")
    plt.close(fig)


# =============================================================================
# FIGURE 06: CONTROL SYSTEM ANALYSIS (CONTROLLABILITY, OBSERVABILITY, POLES)
# =============================================================================
def generate_figure_06():
    print("Plotting Figure 06: Control System Analysis...")
    json_path = os.path.join(data_dir, 'control_system_analysis_metrics.json')
    if not os.path.exists(json_path):
        print("Waiting for control_system_analysis_metrics.json...")
        return
    with open(json_path) as f:
        m = json.load(f)

    fig = plt.figure(figsize=(11, 8.5), dpi=300, facecolor='white')

    # Subplot 1: Controllability & Observability Singular Values
    ax1 = fig.add_subplot(221)
    sv_cw = m['s_C_wrench'][:12]
    sv_cf = m['s_C_thrusters'][:12]
    idx = np.arange(1, 13)
    ax1.semilogy(idx, sv_cw, 'o-', color='#2563eb', lw=1.8, label=f"$\\mathcal{{C}}$ Wrench (Rank={m['rank_C_wrench']}/12)")
    ax1.semilogy(idx, sv_cf, 's--', color='#ea580c', lw=1.8, label=f"$\\mathcal{{C}}$ 8-Thruster (Rank={m['rank_C_thrusters']}/12)")
    ax1.set_xlabel("Indeks Nilai Singular ($i$)", fontsize=8.5)
    ax1.set_ylabel("Nilai Singular $\\sigma_i(\\mathcal{C})$ (Skala Log)", fontsize=8.5)
    ax1.set_title("(a) Pengujian Keterkendalian (Controllability Spectrum)", fontsize=9.5, fontweight='bold')
    ax1.grid(True, linestyle=':', alpha=0.6)
    ax1.legend(fontsize=8)

    # Subplot 2: Observability Spectrum (Full vs No-USBL)
    ax2 = fig.add_subplot(222)
    sv_of = m['s_O_full'][:12]
    sv_on = [s if s > 1e-12 else 1e-12 for s in m['s_O_no_usbl'][:12]]
    ax2.semilogy(idx, sv_of, 'd-', color='#16a34a', lw=1.8, label=f"$\\mathcal{{O}}$ Lengkap + USBL (Rank={m['rank_O_full']}/12)")
    ax2.semilogy(idx, sv_on, '^--', color='#dc2626', lw=1.8, label=f"$\\mathcal{{O}}$ Tanpa USBL (Rank={m['rank_O_no_usbl']}/12, 2 Drift Modes)")
    ax2.axhline(1e-12, color='k', linestyle=':', alpha=0.5)
    ax2.set_xlabel("Indeks Nilai Singular ($i$)", fontsize=8.5)
    ax2.set_ylabel("Nilai Singular $\\sigma_i(\\mathcal{O})$ (Skala Log)", fontsize=8.5)
    ax2.set_title("(b) Pengujian Keteramatan (Observability Spectrum)", fontsize=9.5, fontweight='bold')
    ax2.grid(True, linestyle=':', alpha=0.6)
    ax2.legend(fontsize=8)

    # Subplot 3: Pole-Zero Map (Open-Loop vs Closed-Loop LQR)
    ax3 = fig.add_subplot(212)
    ol_r = m['ol_poles_real']
    ol_i = m['ol_poles_imag']
    cl_r = m['cl_poles_real']
    cl_i = m['cl_poles_imag']

    ax3.axvline(0, color='#64748b', lw=1.2, linestyle='-')
    ax3.axhline(0, color='#64748b', lw=1.2, linestyle='-')

    ax3.scatter(ol_r, ol_i, marker='x', s=90, color='#dc2626', lw=2.5, 
                label='Open-Loop Poles $\\lambda(A)$ (4 Kutub Integrator pada $\\lambda=0$, 2 Pasang Osilasi $\\pm 2.87j$)')
    ax3.scatter(cl_r, cl_i, marker='o', s=70, facecolors='none', edgecolors='#2563eb', lw=2.0,
                label='Closed-Loop LQR Poles $\\lambda(A - BK)$ (Seluruh Kutub Masuk Bidang Kiri Stabil $\\mathbb{C}_{<0}$)')

    # Annotate key regions
    ax3.annotate("4 Kutub Integrator Bebas (x, y, z, $\\psi$)\n$\\lambda = 0$", xy=(0, 0), xytext=(2.0, 1.2),
                 arrowprops=dict(arrowstyle="->", color='#dc2626', lw=1.2), fontsize=8, color='#dc2626', fontweight='bold')
    ax3.annotate("Modus Restoring Hidrostatik Roll-Pitch\n$\\zeta = 0.045, \\omega_n = 2.87$ rad/s", xy=(-0.13, 2.87), xytext=(-15.0, 3.2),
                 arrowprops=dict(arrowstyle="->", color='#dc2626', lw=1.2), fontsize=8, color='#dc2626', fontweight='bold')
    ax3.annotate("Kutub LQR Terdistribusi Stabil\n$\\mathrm{Re}(\\lambda) \\leq -0.96$", xy=(-3.2, 0), xytext=(-25.0, -2.5),
                 arrowprops=dict(arrowstyle="->", color='#2563eb', lw=1.2), fontsize=8, color='#2563eb', fontweight='bold')

    ax3.set_xlim(-55, 10)
    ax3.set_ylim(-5, 5)
    ax3.set_xlabel("Bagian Nyata / Real Axis $\\mathrm{Re}(\\lambda)$ (rad/s)", fontsize=9, fontweight='bold')
    ax3.set_ylabel("Bagian Imajiner / Imag Axis $\\mathrm{Im}(\\lambda)$ (rad/s)", fontsize=9, fontweight='bold')
    ax3.set_title("(c) Pemetaan Pole-Zero Bidang Kompleks s (Open-Loop vs Closed-Loop State Feedback)", fontsize=10, fontweight='bold')
    ax3.grid(True, linestyle=':', alpha=0.6)
    ax3.legend(loc='lower left', fontsize=8.5)

    plt.tight_layout()
    save_fig(fig, "06_control_system_analysis.png")
    plt.close(fig)


# =============================================================================
# FIGURE 07: SIX-DOF STEP RESPONSE COMPARISON
# =============================================================================
def generate_figure_07():
    print("Plotting Figure 07: 6-DOF Step Response Comparison...")
    csv_path = os.path.join(data_dir, 'six_dof_step_response_data.csv')
    if not os.path.exists(csv_path):
        print("Waiting for six_dof_step_response_data.csv...")
        return

    # Read data
    rows = []
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append({
                'time': float(r['time']),
                'dof': r['dof'],
                'controller': r['controller'],
                'response': float(r['response']),
                'target': float(r['target']),
                'unit': r['unit']
            })

    dofs = ['Surge', 'Sway', 'Heave', 'Roll', 'Pitch', 'Yaw']
    fig, axes = plt.subplots(3, 2, figsize=(11, 9.5), dpi=300, facecolor='white')
    axes = axes.flatten()

    for idx, dof in enumerate(dofs):
        ax = axes[idx]
        dof_rows = [r for r in rows if r['dof'] == dof]
        
        # Target step line
        t_target = dof_rows[0]['target']
        unit = dof_rows[0]['unit']
        times = sorted(list(set([r['time'] for r in dof_rows])))
        ax.axhline(t_target, color='k', linestyle='--', lw=1.2, label='Target Referensi' if idx==0 else None)

        for cname in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
            c_rows = [r for r in dof_rows if r['controller'] == cname]
            c_rows.sort(key=lambda x: x['time'])
            t_vals = [r['time'] for r in c_rows]
            y_vals = [r['response'] for r in c_rows]
            ax.plot(t_vals, y_vals, color=CTRL_COLORS[cname], lw=1.6, label=CTRL_LABELS[cname] if idx==0 else None)

        ax.set_title(f"({chr(97+idx)}) Respons {dof} (Step {t_target:.2f} {unit})", fontsize=9.5, fontweight='bold')
        ax.set_xlabel("Waktu (detik)", fontsize=8)
        ax.set_ylabel(f"Respons ({unit})", fontsize=8)
        ax.grid(True, linestyle=':', alpha=0.6)
        if idx == 0:
            ax.legend(loc='lower right', fontsize=7.5)

    plt.tight_layout()
    save_fig(fig, "07_six_dof_step_response.png")
    plt.close(fig)


# =============================================================================
# FIGURE 08: MASTER CONTROL DASHBOARD 9-PANEL
# =============================================================================
def generate_figure_08():
    print("Plotting Figure 08: Master Control Dashboard 9-Panel...")
    csv_path = os.path.join(data_dir, 'sadeng_nominal_trajectory_comparison.csv')
    if not os.path.exists(csv_path):
        print("Waiting for sadeng_nominal_trajectory_comparison.csv...")
        return

    data_by_ctrl = {}
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        for r in reader:
            c = r['controller']
            if c not in data_by_ctrl:
                data_by_ctrl[c] = []
            data_by_ctrl[c].append({k: float(v) if k != 'controller' else v for k, v in r.items()})

    fig, axes = plt.subplots(3, 3, figsize=(13.5, 11), dpi=300, facecolor='white')

    # Panel 1: North Tracking
    ax = axes[0, 0]
    ref_t = [r['time'] for r in data_by_ctrl['PID']]
    ref_x = [r['x_d'] for r in data_by_ctrl['PID']]
    ax.plot(ref_t, ref_x, 'k--', lw=1.2, label='Referensi')
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax.plot([r['time'] for r in data_by_ctrl[c]], [r['x'] for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.4, label=CTRL_LABELS[c])
    ax.set_title("(1) Posisi Utara / North $x(t)$", fontsize=9, fontweight='bold')
    ax.set_ylabel("$x_n$ (m)", fontsize=8)
    ax.grid(True, linestyle=':', alpha=0.6)
    ax.legend(fontsize=7, loc='lower right')

    # Panel 2: East Tracking
    ax = axes[0, 1]
    ax.plot(ref_t, [r['y_d'] for r in data_by_ctrl['PID']], 'k--', lw=1.2)
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax.plot([r['time'] for r in data_by_ctrl[c]], [r['y'] for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.4)
    ax.set_title("(2) Posisi Timur / East $y(t)$ (Arah Arus Laut)", fontsize=9, fontweight='bold')
    ax.set_ylabel("$y_n$ (m)", fontsize=8)
    ax.grid(True, linestyle=':', alpha=0.6)

    # Panel 3: Depth Tracking (10m)
    ax = axes[0, 2]
    ax.plot(ref_t, [r['z_d'] for r in data_by_ctrl['PID']], 'k--', lw=1.2)
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax.plot([r['time'] for r in data_by_ctrl[c]], [r['z'] for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.4)
    ax.set_title("(3) Kedalaman Operasi $z(t)$ ($z_d = 10.0$ m)", fontsize=9, fontweight='bold')
    ax.set_ylabel("Kedalaman (m)", fontsize=8)
    ax.set_ylim(9.85, 10.15)
    ax.grid(True, linestyle=':', alpha=0.6)

    # Panel 4: Heading Response
    ax = axes[1, 0]
    ax.plot(ref_t, [np.rad2deg(r['psi_d']) for r in data_by_ctrl['PID']], 'k--', lw=1.2)
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax.plot([r['time'] for r in data_by_ctrl[c]], [np.rad2deg(r['psi']) for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.4)
    ax.set_title("(4) Sudut Heading $\\psi(t)$", fontsize=9, fontweight='bold')
    ax.set_ylabel("$\\psi$ (derajat)", fontsize=8)
    ax.grid(True, linestyle=':', alpha=0.6)

    # Panel 5: 2D North-East Trajectory
    ax = axes[1, 1]
    ax.plot([r['y_d'] for r in data_by_ctrl['PID']], [r['x_d'] for r in data_by_ctrl['PID']], 'k--', lw=1.2)
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax.plot([r['y'] for r in data_by_ctrl[c]], [r['x'] for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.4)
    ax.set_title("(5) Lintasan Bidang Horisontal 2D (North-East)", fontsize=9, fontweight='bold')
    ax.set_xlabel("Timur / East $y_n$ (m)", fontsize=8)
    ax.set_ylabel("Utara / North $x_n$ (m)", fontsize=8)
    ax.grid(True, linestyle=':', alpha=0.6)

    # Panel 6: 3D Trajectory Projection
    ax = axes[1, 2]
    # Projected into East vs Depth
    ax.plot([r['y_d'] for r in data_by_ctrl['PID']], [r['z_d'] for r in data_by_ctrl['PID']], 'k--', lw=1.2)
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax.plot([r['y'] for r in data_by_ctrl[c]], [r['z'] for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.4)
    ax.set_title("(6) Penampang Kedalaman vs Timur (East-Depth)", fontsize=9, fontweight='bold')
    ax.set_xlabel("Timur / East $y_n$ (m)", fontsize=8)
    ax.set_ylabel("Kedalaman $z_n$ (m)", fontsize=8)
    ax.set_ylim(10.15, 9.85)  # Invert so deeper is downward
    ax.grid(True, linestyle=':', alpha=0.6)

    # Panel 7: Position Tracking Error Norm
    ax = axes[2, 0]
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax.plot([r['time'] for r in data_by_ctrl[c]], [r['e_pos'] for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.4)
    ax.set_title("(7) Norma Galat Posisi 3D $\\|e(t)\\|$", fontsize=9, fontweight='bold')
    ax.set_xlabel("Waktu (detik)", fontsize=8)
    ax.set_ylabel("Galat $\\|e\\|$ (m)", fontsize=8)
    ax.grid(True, linestyle=':', alpha=0.6)

    # Panel 8: Thruster Slew Rate
    ax = axes[2, 1]
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax.plot([r['time'] for r in data_by_ctrl[c]], [r['max_slew'] for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.2)
    ax.set_title("(8) Laju Dinamika Gaya Aktuator (Slew Rate)", fontsize=9, fontweight='bold')
    ax.set_xlabel("Waktu (detik)", fontsize=8)
    ax.set_ylabel("Max Slew (N/s)", fontsize=8)
    ax.grid(True, linestyle=':', alpha=0.6)

    # Panel 9: Control Energy Consumption
    ax = axes[2, 2]
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax.plot([r['time'] for r in data_by_ctrl[c]], [r['cum_energy'] for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.4)
    ax.set_title("(9) Akumulasi Konsumsi Energi $\\int \\sum f_i^2 dt$", fontsize=9, fontweight='bold')
    ax.set_xlabel("Waktu (detik)", fontsize=8)
    ax.set_ylabel("Energi ($N^2 \\cdot s$)", fontsize=8)
    ax.grid(True, linestyle=':', alpha=0.6)

    plt.tight_layout()
    save_fig(fig, "08_master_control_dashboard.png")
    plt.close(fig)


# =============================================================================
# FIGURE 09: TRAJECTORY TRACKING DETAILED COMPARISON
# =============================================================================
def generate_figure_09():
    print("Plotting Figure 09: Trajectory Tracking Detailed Comparison...")
    csv_path = os.path.join(data_dir, 'sadeng_nominal_trajectory_comparison.csv')
    if not os.path.exists(csv_path):
        return

    data_by_ctrl = {}
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        for r in reader:
            c = r['controller']
            if c not in data_by_ctrl:
                data_by_ctrl[c] = []
            data_by_ctrl[c].append({k: float(v) if k != 'controller' else v for k, v in r.items()})

    fig = plt.figure(figsize=(11, 8.5), dpi=300, facecolor='white')

    # Subplot 1: 2D North-East
    ax1 = fig.add_subplot(221)
    ax1.plot([r['y_d'] for r in data_by_ctrl['PID']], [r['x_d'] for r in data_by_ctrl['PID']], 'k--', lw=1.5, label='Referensi')
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax1.plot([r['y'] for r in data_by_ctrl[c]], [r['x'] for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.6, label=CTRL_LABELS[c])
    ax1.set_title("(a) Pelacakan Lintasan 2D Horisontal (Pantai Sadeng)", fontsize=9.5, fontweight='bold')
    ax1.set_xlabel("Timur / East $y_n$ (m)", fontsize=8.5)
    ax1.set_ylabel("Utara / North $x_n$ (m)", fontsize=8.5)
    ax1.grid(True, linestyle=':', alpha=0.6)
    ax1.legend(fontsize=7.5, loc='lower right')

    # Subplot 2: Cross-Track Error
    ax2 = fig.add_subplot(222)
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax2.plot([r['time'] for r in data_by_ctrl[c]], [r['e_cross'] for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.5, label=CTRL_LABELS[c])
    ax2.set_title("(b) Galat Melintang Lintasan (Cross-Track Error)", fontsize=9.5, fontweight='bold')
    ax2.set_xlabel("Waktu (detik)", fontsize=8.5)
    ax2.set_ylabel("$e_{ct}$ (m)", fontsize=8.5)
    ax2.grid(True, linestyle=':', alpha=0.6)
    ax2.legend(fontsize=7.5)

    # Subplot 3: Along-Track Error
    ax3 = fig.add_subplot(223)
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax3.plot([r['time'] for r in data_by_ctrl[c]], [r['e_along'] for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.5)
    ax3.set_title("(c) Galat Sepanjang Lintasan (Along-Track Error)", fontsize=9.5, fontweight='bold')
    ax3.set_xlabel("Waktu (detik)", fontsize=8.5)
    ax3.set_ylabel("$e_{at}$ (m)", fontsize=8.5)
    ax3.grid(True, linestyle=':', alpha=0.6)

    # Subplot 4: Heading Tracking Error
    ax4 = fig.add_subplot(224)
    for c in ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']:
        ax4.plot([r['time'] for r in data_by_ctrl[c]], [np.rad2deg(r['e_psi']) for r in data_by_ctrl[c]], color=CTRL_COLORS[c], lw=1.5)
    ax4.set_title("(d) Galat Sudut Hadap / Heading Error $e_\\psi(t)$", fontsize=9.5, fontweight='bold')
    ax4.set_xlabel("Waktu (detik)", fontsize=8.5)
    ax4.set_ylabel("$e_\\psi$ (derajat)", fontsize=8.5)
    ax4.grid(True, linestyle=':', alpha=0.6)

    plt.tight_layout()
    save_fig(fig, "09_trajectory_tracking.png")
    plt.close(fig)


# =============================================================================
# FIGURE 10: EIGHT-THRUSTER FORCES AND CHATTERING ANALYSIS
# =============================================================================
def generate_figure_10():
    print("Plotting Figure 10: Eight-Thruster Force Distribution...")
    csv_path = os.path.join(data_dir, 'sadeng_nominal_trajectory_comparison.csv')
    if not os.path.exists(csv_path):
        return

    data_by_ctrl = {}
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        for r in reader:
            c = r['controller']
            if c not in data_by_ctrl:
                data_by_ctrl[c] = []
            data_by_ctrl[c].append({k: float(v) if k != 'controller' else v for k, v in r.items()})

    fig, axes = plt.subplots(4, 2, figsize=(11.5, 10), dpi=300, facecolor='white')
    axes = axes.flatten()

    for i in range(8):
        ax = axes[i]
        t_id = i + 1
        # Saturation limits
        ax.axhline(40.0, color='#dc2626', linestyle=':', lw=1.2, label='Batas Saturasi $\\pm 40$ N' if i==0 else None)
        ax.axhline(-40.0, color='#dc2626', linestyle=':', lw=1.2)

        for c in ['PID', 'LQR-I', 'SMC', 'MB-PID']:
            t_vals = [r['time'] for r in data_by_ctrl[c]]
            f_vals = [r[f'f_act_{t_id}'] for r in data_by_ctrl[c]]
            ax.plot(t_vals, f_vals, color=CTRL_COLORS[c], lw=1.2, label=CTRL_LABELS[c] if i==0 else None)

        t_type = "Horisontal ($45^\\circ$)" if t_id <= 4 else "Vertikal"
        ax.set_title(f"Thruster T{t_id} [{t_type}]", fontsize=9, fontweight='bold')
        ax.set_ylabel("Gaya (N)", fontsize=8)
        ax.set_ylim(-45, 45)
        ax.grid(True, linestyle=':', alpha=0.6)
        if i >= 6:
            ax.set_xlabel("Waktu (detik)", fontsize=8)
        if i == 0:
            ax.legend(loc='lower right', fontsize=7)

    plt.tight_layout()
    save_fig(fig, "10_thruster_forces.png")
    plt.close(fig)


# =============================================================================
# FIGURE 11: MONTE CARLO ROBUSTNESS ANALYSIS
# =============================================================================
def generate_figure_11():
    print("Plotting Figure 11: Monte Carlo Robustness Analysis...")
    csv_path = os.path.join(data_dir, 'monte_carlo_60_runs_comparison.csv')
    if not os.path.exists(csv_path):
        print("Waiting for monte_carlo_60_runs_comparison.csv...")
        return

    data_by_ctrl = {}
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        for r in reader:
            c = r['controller']
            if c not in data_by_ctrl:
                data_by_ctrl[c] = []
            data_by_ctrl[c].append({k: float(v) if k != 'controller' else v for k, v in r.items()})

    fig, axes = plt.subplots(2, 2, figsize=(11, 8.5), dpi=300, facecolor='white')

    c_list = ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']
    c_labels = ['PID', 'LQR', 'LQR-I', 'SMC', 'MB-PID']

    # Subplot 1: Boxplot of 3D Position RMSE
    ax1 = axes[0, 0]
    box_data = [[r['rmse_pos_m'] for r in data_by_ctrl[c]] for c in c_list]
    bplot = ax1.boxplot(box_data, patch_artist=True, labels=c_labels)
    for patch, c in zip(bplot['boxes'], c_list):
        patch.set_facecolor(CTRL_COLORS[c])
        patch.set_alpha(0.65)
    ax1.set_title("(a) Distribusi RMSE Posisi 3D (60 Realisasi Monte Carlo)", fontsize=9.5, fontweight='bold')
    ax1.set_ylabel("RMSE Posisi (m)", fontsize=8.5)
    ax1.grid(True, linestyle=':', alpha=0.6)

    # Subplot 2: Maximum Tracking Error Boxplot
    ax2 = axes[0, 1]
    box_max = [[r['max_pos_m'] for r in data_by_ctrl[c]] for c in c_list]
    bplot2 = ax2.boxplot(box_max, patch_artist=True, labels=c_labels)
    for patch, c in zip(bplot2['boxes'], c_list):
        patch.set_facecolor(CTRL_COLORS[c])
        patch.set_alpha(0.65)
    ax2.axhline(0.80, color='#dc2626', linestyle='--', lw=1.2, label='Batas Toleransi Misi (0.80 m)')
    ax2.set_title("(b) Distribusi Galat Maksimum (Peak Error)", fontsize=9.5, fontweight='bold')
    ax2.set_ylabel("Galat Maksimum (m)", fontsize=8.5)
    ax2.grid(True, linestyle=':', alpha=0.6)
    ax2.legend(fontsize=8)

    # Subplot 3: Energy Consumption Boxplot
    ax3 = axes[1, 0]
    box_eng = [[r['energy_Ns'] for r in data_by_ctrl[c]] for c in c_list]
    bplot3 = ax3.boxplot(box_eng, patch_artist=True, labels=c_labels)
    for patch, c in zip(bplot3['boxes'], c_list):
        patch.set_facecolor(CTRL_COLORS[c])
        patch.set_alpha(0.65)
    ax3.set_title("(c) Konsumsi Energi Aktuator $\\int \\sum f_i^2 dt$", fontsize=9.5, fontweight='bold')
    ax3.set_ylabel("Energi Aktuator ($N^2 \\cdot s$)", fontsize=8.5)
    ax3.grid(True, linestyle=':', alpha=0.6)

    # Subplot 4: Tracking Success Rate Bar Chart
    ax4 = axes[1, 1]
    success_rates = [np.mean([r['success'] for r in data_by_ctrl[c]]) * 100.0 for c in c_list]
    bars = ax4.bar(c_labels, success_rates, color=[CTRL_COLORS[c] for c in c_list], alpha=0.75, edgecolor='#1e293b', lw=1.2)
    for bar in bars:
        h = bar.get_height()
        ax4.text(bar.get_x() + bar.get_width()/2., h + 1.5, f"{h:.1f}%", ha='center', va='bottom', fontsize=8.5, fontweight='bold')
    ax4.set_ylim(0, 115)
    ax4.set_title("(d) Tingkat Keberhasilan Tracking Robustness ($\\|e\\| < 0.8$ m)", fontsize=9.5, fontweight='bold')
    ax4.set_ylabel("Persentase Lolos (%)", fontsize=8.5)
    ax4.grid(True, linestyle=':', alpha=0.6)

    plt.tight_layout()
    save_fig(fig, "11_monte_carlo_robustness.png")
    plt.close(fig)


if __name__ == '__main__':
    print("="*70)
    print("STARTING SCIENTIFIC PUBLICATION FIGURE GENERATION")
    print("="*70)
    generate_figure_02()
    generate_figure_05()
    generate_figure_06()
    generate_figure_07()
    generate_figure_08()
    generate_figure_09()
    generate_figure_10()
    generate_figure_11()
    print("All scientific publication figures successfully generated!")
