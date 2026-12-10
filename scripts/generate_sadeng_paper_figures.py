#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
GENERATOR VISUALISASI NASKAH KENDALI BLUEROV2 HEAVY (PERAIRAN SADENG)
===============================================================================
Menghasilkan 10 visualisasi resmi sesuai instruksi ketat PROMPT_AGENT_VISUAL_ONLY:
1. 01_platform_bluerov2_heavy.png   (Foto/ilustrasi teknis BlueROV2 Heavy 8 thruster)
2. 02_coordinate_frames.png         (Diagram kerangka koordinat BODY dan NED)
3. 03_thruster_geometry.png         (Geometri tampak atas dan samping T1-T8)
4. 04_control_architecture.png      (Diagram blok arsitektur kendali lengkap Fossen)
5. 05_mission_waypoints.png         (Geometri waypoint P0-P3, 3 segmen, 2 belokan 90 deg, zd=10m)
6. 06_reference_profiles.png        (Kartu diagnostik profil referensi Sadeng pending generator)
7. 07_tracking_trajectories.png     (Kartu diagnostik trajektori komparatif pending simulasi Sadeng)
8. 08_tracking_errors.png           (Kartu diagnostik respons galat pelacakan pending simulasi Sadeng)
9. 09_thruster_forces.png           (Kartu diagnostik distribusi gaya 8 thruster pending simulasi Sadeng)
10. 10_controller_metrics.png       (Kartu diagnostik metrik kuantitatif Tabel 3 pending simulasi Sadeng)

Standar: Resolusi minimal 300 DPI, latar putih bersih, kontras tinggi, font terbaca jelas,
mematuhi aturan integritas visual 100% tanpa fabrikasi data fiktif.
===============================================================================
"""

import os
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from PIL import Image

WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUTPUT_DIRS = [
    os.path.join(WS_DIR, "figures"),
    os.path.join(WS_DIR, "docs", "figures"),
]

for d in OUTPUT_DIRS:
    os.makedirs(d, exist_ok=True)


def save_fig_to_all_dirs(fig, filename):
    """Menyimpan gambar ke seluruh direktori target dengan DPI 300."""
    for d in OUTPUT_DIRS:
        target_path = os.path.join(d, filename)
        fig.savefig(target_path, dpi=300, bbox_inches='tight', facecolor='white', edgecolor='none')
    print(f"[OK] Saved {filename} to {len(OUTPUT_DIRS)} directories.")


# =============================================================================
# GAMBAR 1: 01_platform_bluerov2_heavy.png
# =============================================================================
def generate_fig_01():
    print("Generating 01_platform_bluerov2_heavy.png...")
    src_img_path = os.path.join(WS_DIR, "src", "bluerov2_gz", "images", "bluerov2_heavy.png")
    
    fig = plt.figure(figsize=(10, 6.2), dpi=300, facecolor='white')
    ax = fig.add_subplot(111)
    ax.set_facecolor('white')
    
    if os.path.exists(src_img_path):
        img = Image.open(src_img_path)
        ax.imshow(img, extent=[0, 10, 0, 6.2])
    else:
        rect = patches.Rectangle((2, 1.5), 6, 3.2, facecolor='#e0f2fe', edgecolor='#0369a1', lw=2)
        ax.add_patch(rect)
        ax.text(5, 3.1, "BlueROV2 Heavy Physical Render", ha='center', va='center', fontsize=14, fontweight='bold')

    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.2)
    ax.axis('off')

    # Header Banner
    ax.text(5.0, 5.9, "BlueROV2 Heavy Underwater Vehicle (8-Thruster Configuration)", 
            ha='center', va='center', fontsize=13, fontweight='bold', color='#0f172a',
            bbox=dict(boxstyle='square,pad=0.4', facecolor='white', edgecolor='#cbd5e1', lw=1.2))

    # Technical Annotations
    ax.annotate("4x Thruster Horizontal Vektor (T1--T4)\nSudut pemasangan ±45° terhadap sumbu x\nKontrol: Gerak Surge, Sway, dan Yaw",
                xy=(2.8, 4.4), xytext=(0.3, 4.9),
                arrowprops=dict(arrowstyle="->", color="#0284c7", lw=1.5),
                fontsize=8, fontweight='medium', color='#0f172a',
                bbox=dict(boxstyle='round,pad=0.4', facecolor='#f8fafc', edgecolor='#0284c7', lw=1))

    ax.annotate("4x Thruster Vertikal Heavy (T5--T8)\nPemasangan tegak sejajar sumbu z\nKontrol: Gerak Heave, Roll, dan Pitch",
                xy=(7.3, 4.4), xytext=(6.5, 5.1),
                arrowprops=dict(arrowstyle="->", color="#0284c7", lw=1.5),
                fontsize=8, fontweight='medium', color='#0f172a',
                bbox=dict(boxstyle='round,pad=0.4', facecolor='#f8fafc', edgecolor='#0284c7', lw=1))

    ax.annotate("Tabung Elektronika Kedap Air (4\" Enclosure)\nBerisi Autopilot Pixhawk/Navigator & Single Board Computer",
                xy=(5.0, 3.8), xytext=(0.4, 3.5),
                arrowprops=dict(arrowstyle="->", color="#334155", lw=1.3),
                fontsize=8, fontweight='medium', color='#0f172a',
                bbox=dict(boxstyle='round,pad=0.4', facecolor='#f8fafc', edgecolor='#64748b', lw=1))

    ax.annotate("Tabung Baterai Kedap Air (3\" Enclosure)\nCatu daya 14.8V 18Ah Li-ion, Pusat Massa Rendah",
                xy=(5.0, 2.2), xytext=(0.4, 1.8),
                arrowprops=dict(arrowstyle="->", color="#334155", lw=1.3),
                fontsize=8, fontweight='medium', color='#0f172a',
                bbox=dict(boxstyle='round,pad=0.4', facecolor='#f8fafc', edgecolor='#64748b', lw=1))

    ax.annotate("Busa Apung Sintaktik (Fairing Foam Blocks)\nMenghasilkan gaya apung netto B - W = +1.985 N",
                xy=(6.5, 3.7), xytext=(6.2, 2.3),
                arrowprops=dict(arrowstyle="->", color="#16a34a", lw=1.3),
                fontsize=8, fontweight='medium', color='#0f172a',
                bbox=dict(boxstyle='round,pad=0.4', facecolor='#f0fdf4', edgecolor='#16a34a', lw=1))

    spec_text = (
        "Spesifikasi Model Acuan (Wu 2018): Massa m = 11.50 kg | Berat W = 112.815 N | Gaya Apung B = 114.800 N\n"
        "Pusat Gravitasi zg = +0.02 m (di bawah CB) | Batas Dorong ±40 N/thruster | Model Aktuator: τm = 0.05 s"
    )
    ax.text(5.0, 0.4, spec_text, ha='center', va='center', fontsize=8, color='#334155',
            bbox=dict(boxstyle='square,pad=0.4', facecolor='#f1f5f9', edgecolor='#94a3b8', lw=1))

    save_fig_to_all_dirs(fig, "01_platform_bluerov2_heavy.png")
    plt.close(fig)


# =============================================================================
# GAMBAR 2: 02_coordinate_frames.png
# =============================================================================
def generate_fig_02():
    print("Generating 02_coordinate_frames.png...")
    fig = plt.figure(figsize=(10, 6.5), dpi=300, facecolor='white')
    ax = fig.add_subplot(111, projection='3d')
    ax.set_facecolor('white')

    # Water surface plane (Z = 0)
    xs = np.linspace(-1, 5, 10)
    ys = np.linspace(-1, 5, 10)
    X, Y = np.meshgrid(xs, ys)
    Z = np.zeros_like(X)
    ax.plot_wireframe(X, Y, Z, color='#93c5fd', alpha=0.3, lw=0.8)

    # 1. Inertial NED Frame at Origin (0,0,0)
    o_ned = np.array([0, 0, 0])
    l_ned = 2.2
    # X_n: North
    ax.quiver(o_ned[0], o_ned[1], o_ned[2], l_ned, 0, 0, color='#dc2626', lw=2.5, arrow_length_ratio=0.12)
    ax.text(l_ned + 0.2, 0, 0, "$x_n$ (North / Utara)", color='#dc2626', fontsize=10, fontweight='bold')
    # Y_n: East
    ax.quiver(o_ned[0], o_ned[1], o_ned[2], 0, l_ned, 0, color='#16a34a', lw=2.5, arrow_length_ratio=0.12)
    ax.text(0, l_ned + 0.2, 0, "$y_n$ (East / Timur)", color='#16a34a', fontsize=10, fontweight='bold')
    # Z_n: Down
    ax.quiver(o_ned[0], o_ned[1], o_ned[2], 0, 0, -l_ned, color='#2563eb', lw=2.5, arrow_length_ratio=0.12)
    ax.text(0, 0, -l_ned - 0.3, "$z_n$ (Down / Bawah)\n[Kedalaman bertambah]", color='#2563eb', fontsize=10, fontweight='bold', ha='center')

    # 2. Submerged ROV BODY Frame at position (3, 3, -2.5)
    p_rov = np.array([3.0, 3.0, -2.5])
    l_body = 1.4

    psi = np.deg2rad(35.0)
    theta = np.deg2rad(10.0)
    phi = np.deg2rad(5.0)

    R_z = np.array([[np.cos(psi), -np.sin(psi), 0], [np.sin(psi), np.cos(psi), 0], [0, 0, 1]])
    R_y = np.array([[np.cos(theta), 0, np.sin(theta)], [0, 1, 0], [-np.sin(theta), 0, np.cos(theta)]])
    R_x = np.array([[1, 0, 0], [0, np.cos(phi), -np.sin(phi)], [0, np.sin(phi), np.cos(phi)]])
    R_b_n = R_z @ R_y @ R_x

    xb = R_b_n @ np.array([l_body, 0, 0])
    yb = R_b_n @ np.array([0, l_body, 0])
    zb = R_b_n @ np.array([0, 0, -l_body])

    dx, dy, dz = 0.6, 0.4, 0.3
    corners = np.array([
        [-dx, -dy, -dz], [dx, -dy, -dz], [dx, dy, -dz], [-dx, dy, -dz],
        [-dx, -dy, dz], [dx, -dy, dz], [dx, dy, dz], [-dx, dy, dz]
    ])
    rotated_corners = (R_b_n @ corners.T).T + p_rov
    edges = [
        (0,1), (1,2), (2,3), (3,0),
        (4,5), (5,6), (6,7), (7,4),
        (0,4), (1,5), (2,6), (3,7)
    ]
    for e in edges:
        p1, p2 = rotated_corners[e[0]], rotated_corners[e[1]]
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], [p1[2], p2[2]], color='#0284c7', lw=1.5, alpha=0.8)

    ax.scatter([p_rov[0]], [p_rov[1]], [p_rov[2]], color='#0284c7', s=60, label='CB (Origin BODY)')
    p_cg = p_rov + R_b_n @ np.array([0, 0, -0.4])
    ax.scatter([p_cg[0]], [p_cg[1]], [p_cg[2]], color='#d97706', s=60, label='CG ($z_g = +0.02$ m)')

    ax.quiver(p_rov[0], p_rov[1], p_rov[2], xb[0], xb[1], xb[2], color='#b91c1c', lw=2.8, arrow_length_ratio=0.15)
    ax.text(p_rov[0] + xb[0]*1.1, p_rov[1] + xb[1]*1.1, p_rov[2] + xb[2]*1.1, "$x_b$ (Surge / Maju)\n[$u, X$]", color='#b91c1c', fontsize=9, fontweight='bold')

    ax.quiver(p_rov[0], p_rov[1], p_rov[2], yb[0], yb[1], yb[2], color='#15803d', lw=2.8, arrow_length_ratio=0.15)
    ax.text(p_rov[0] + yb[0]*1.1, p_rov[1] + yb[1]*1.1, p_rov[2] + yb[2]*1.1, "$y_b$ (Sway / Kanan)\n[$v, Y$]", color='#15803d', fontsize=9, fontweight='bold')

    ax.quiver(p_rov[0], p_rov[1], p_rov[2], zb[0], zb[1], zb[2], color='#1d4ed8', lw=2.8, arrow_length_ratio=0.15)
    ax.text(p_rov[0] + zb[0]*1.1, p_rov[1] + zb[1]*1.1, p_rov[2] + zb[2]*1.1, "$z_b$ (Heave / Bawah)\n[$w, Z$]", color='#1d4ed8', fontsize=9, fontweight='bold')

    ax.plot([0, p_rov[0]], [0, p_rov[1]], [0, 0], 'k--', lw=1, alpha=0.6)
    ax.plot([p_rov[0], p_rov[0]], [p_rov[1], p_rov[1]], [0, p_rov[2]], 'b--', lw=1.2, alpha=0.7)
    ax.text(p_rov[0] + 0.1, p_rov[1], p_rov[2]/2, "$z = 10$ m\n(Target Kedalaman)", color='#1e3a8a', fontsize=9, fontweight='bold')

    ax.set_xlabel('North / $x_n$ (m)', fontsize=9, labelpad=5)
    ax.set_ylabel('East / $y_n$ (m)', fontsize=9, labelpad=5)
    ax.set_zlabel('Depth / $-z_n$ (m)', fontsize=9, labelpad=5)
    ax.set_title("Konvensi Kerangka Koordinat Inersial NED dan BODY Wahana (SNAME / Fossen)", 
                 fontsize=12, fontweight='bold', pad=15)
    ax.view_init(elev=24, azim=-55)

    save_fig_to_all_dirs(fig, "02_coordinate_frames.png")
    plt.close(fig)


# =============================================================================
# GAMBAR 3: 03_thruster_geometry.png
# =============================================================================
def generate_fig_03():
    print("Generating 03_thruster_geometry.png...")
    fig, (ax_top, ax_side) = plt.subplots(1, 2, figsize=(12, 5.5), dpi=300, facecolor='white')

    # PANEL A: TOP VIEW
    ax_top.set_facecolor('white')
    ax_top.set_title("Tampak Atas (Top View: Bidang $x_b - y_b$)\nSusunan Thruster T1--T4 (Horizontal) dan T5--T8 (Vertikal)", 
                     fontsize=10, fontweight='bold', pad=10)

    chassis = patches.Rectangle((-0.24, -0.17), 0.48, 0.34, fill=True, facecolor='#f1f5f9', edgecolor='#64748b', lw=1.5)
    ax_top.add_patch(chassis)
    
    enc_elec = patches.Rectangle((-0.18, -0.06), 0.36, 0.12, fill=True, facecolor='#e0f2fe', edgecolor='#0284c7', lw=1.2)
    ax_top.add_patch(enc_elec)

    ax_top.plot(0, 0, 'k+', markersize=12, mew=2, label='CB (Origin BODY)')
    ax_top.text(0.015, -0.025, "CB", fontsize=9, fontweight='bold')

    t_h_pos = {
        'T1': (0.156, -0.111, 0.7071, -0.7071),
        'T2': (0.156,  0.111, 0.7071,  0.7071),
        'T3': (-0.156, -0.111, -0.7071, -0.7071),
        'T4': (-0.156,  0.111, -0.7071,  0.7071)
    }

    scale = 0.07
    for name, (tx, ty, dx, dy) in t_h_pos.items():
        ax_top.plot(tx, ty, 's', color='#dc2626', markersize=8)
        ax_top.annotate('', xy=(tx + dx*scale, ty + dy*scale), xytext=(tx, ty),
                        arrowprops=dict(arrowstyle="-|>", color='#dc2626', lw=2.2, mutation_scale=14))
        offset_x = 0.02 if tx > 0 else -0.05
        offset_y = -0.03 if ty < 0 else 0.02
        ax_top.text(tx + offset_x, ty + offset_y, f"{name}\n({dx:+.2f}, {dy:+.2f})", 
                    fontsize=8, fontweight='bold', color='#991b1b')

    t_v_pos = {
        'T5': ( 0.120, -0.218, '$\\odot$ Up ($-z$)'),
        'T6': ( 0.120,  0.218, '$\\otimes$ Down ($+z$)'),
        'T7': (-0.120,  0.218, '$\\otimes$ Down ($+z$)'),
        'T8': (-0.120, -0.218, '$\\odot$ Up ($-z$)')
    }

    for name, (vx, vy, t_dir) in t_v_pos.items():
        ax_top.plot(vx, vy, 'o', color='#2563eb', markersize=10, fillstyle='none', mew=2)
        ax_top.plot(vx, vy, '.', color='#2563eb', markersize=4)
        offset_y = -0.035 if vy < 0 else 0.025
        ax_top.text(vx, vy + offset_y, f"{name}\n{t_dir}", ha='center', fontsize=7.5, fontweight='bold', color='#1d4ed8')

    ax_top.axhline(0, color='gray', lw=0.6, ls='--')
    ax_top.axvline(0, color='gray', lw=0.6, ls='--')
    ax_top.set_xlim(-0.32, 0.32)
    ax_top.set_ylim(-0.32, 0.32)
    ax_top.set_xlabel("Sumbu $x_b$ Maju / Forward (m)", fontsize=9)
    ax_top.set_ylabel("Sumbu $y_b$ Kanan / Starboard (m)", fontsize=9)
    ax_top.grid(True, linestyle=':', alpha=0.5)

    # PANEL B: SIDE VIEW
    ax_side.set_facecolor('white')
    ax_side.set_title("Tampak Samping (Side View: Bidang $x_b - z_b$)\nPosisi Vertikal CG ($z_g = +0.02$ m) dan Thruster Vertikal", 
                      fontsize=10, fontweight='bold', pad=10)

    enc_top = patches.Rectangle((-0.18, -0.08), 0.36, 0.10, fill=True, facecolor='#e0f2fe', edgecolor='#0284c7', lw=1.2)
    enc_bot = patches.Rectangle((-0.15, 0.05), 0.30, 0.08, fill=True, facecolor='#fef3c7', edgecolor='#d97706', lw=1.2)
    ax_side.add_patch(enc_top)
    ax_side.add_patch(enc_bot)

    ax_side.plot(0, 0, 'k+', markersize=14, mew=2, label='CB (0, 0, 0)')
    ax_side.plot(0, 0.02, 'ro', markersize=8, label='CG (0, 0, +0.02 m)')
    ax_side.text(0.02, -0.015, "CB", fontsize=9, fontweight='bold', color='black')
    ax_side.text(0.02, 0.025, "CG ($z_g = +0.02$ m)", fontsize=8, fontweight='bold', color='red')

    ax_side.plot(0.12, 0.0, 'o', color='#2563eb', markersize=9)
    ax_side.plot(-0.12, 0.0, 's', color='#1d4ed8', markersize=9)
    ax_side.annotate('T5, T6\n($x = +0.12$ m)', xy=(0.12, 0.0), xytext=(0.14, -0.06),
                     arrowprops=dict(arrowstyle="->", color='#2563eb', lw=1.2), fontsize=8, fontweight='bold', color='#2563eb')
    ax_side.annotate('T7, T8\n($x = -0.12$ m)', xy=(-0.12, 0.0), xytext=(-0.24, -0.06),
                     arrowprops=dict(arrowstyle="->", color='#1d4ed8', lw=1.2), fontsize=8, fontweight='bold', color='#1d4ed8')

    ax_side.annotate('', xy=(0.12, -0.07), xytext=(0.12, 0.07), arrowprops=dict(arrowstyle="<->", color='#2563eb', lw=1.8))
    ax_side.annotate('', xy=(-0.12, -0.07), xytext=(-0.12, 0.07), arrowprops=dict(arrowstyle="<->", color='#1d4ed8', lw=1.8))

    ax_side.axhline(0, color='gray', lw=0.6, ls='--')
    ax_side.axvline(0, color='gray', lw=0.6, ls='--')
    ax_side.set_xlim(-0.28, 0.28)
    ax_side.set_ylim(-0.16, 0.18)
    ax_side.invert_yaxis()
    ax_side.set_xlabel("Sumbu $x_b$ Maju / Forward (m)", fontsize=9)
    ax_side.set_ylabel("Sumbu $z_b$ Bawah / Downward (m)", fontsize=9)
    ax_side.grid(True, linestyle=':', alpha=0.5)

    plt.tight_layout()
    save_fig_to_all_dirs(fig, "03_thruster_geometry.png")
    plt.close(fig)


# =============================================================================
# GAMBAR 4: 04_control_architecture.png
# =============================================================================
def generate_fig_04():
    print("Generating 04_control_architecture.png...")
    fig = plt.figure(figsize=(12, 6.5), dpi=300, facecolor='white')
    ax = fig.add_subplot(111)
    ax.set_facecolor('white')
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 7.5)
    ax.axis('off')

    ax.text(6.0, 7.1, "Arsitektur Lengkap Sistem Kendali Lintasan dan Plant 6-DOF BlueROV2 Heavy",
            ha='center', va='center', fontsize=12, fontweight='bold', color='#0f172a')

    # 1. Mission / Waypoint Planner
    rect_wp = patches.FancyBboxPatch((0.4, 4.3), 1.8, 1.6, boxstyle="round,pad=0.1", fc='#fef3c7', ec='#d97706', lw=1.5)
    ax.add_patch(rect_wp)
    ax.text(1.3, 5.4, "Mission & Guidance", ha='center', va='center', fontsize=9, fontweight='bold', color='#92400e')
    ax.text(1.3, 4.8, "Waypoints P0--P3\n$z_d = 10$ m, $v_d \\leq 0.3$ m/s\n[MOOS-IvP Helm]", ha='center', va='center', fontsize=7.5, color='#78350f')

    # 2. Trajectory Generator
    rect_tg = patches.FancyBboxPatch((2.6, 4.3), 1.8, 1.6, boxstyle="round,pad=0.1", fc='#fef3c7', ec='#d97706', lw=1.5)
    ax.add_patch(rect_tg)
    ax.text(3.5, 5.4, "Trajectory\nGenerator", ha='center', va='center', fontsize=9, fontweight='bold', color='#92400e')
    ax.text(3.5, 4.7, "Profil Halus $C^2$\n$\\eta_d(t), \\nu_d(t), \\dot{\\nu}_d(t)$", ha='center', va='center', fontsize=8, color='#78350f')

    # 3. Controller Block
    rect_ctrl = patches.FancyBboxPatch((4.8, 3.8), 2.2, 2.5, boxstyle="round,pad=0.1", fc='#e0f2fe', ec='#0284c7', lw=1.8)
    ax.add_patch(rect_ctrl)
    ax.text(5.9, 5.9, "Sistem Kendali 6-DOF", ha='center', va='center', fontsize=9.5, fontweight='bold', color='#0369a1')
    ax.text(5.9, 5.2, "• Nonlinier Feedforward $\\tau_{ff}$\n• Feedback PID / LQR-I / SMC\n• Galat Frame BODY $e_b, \\tilde{\\nu}$", ha='center', va='center', fontsize=7.5, color='#075985')
    ax.text(5.9, 4.2, "$\\tau_{cmd} = \\tau_{ff} + \\tau_{fb}$", ha='center', va='center', fontsize=9, fontweight='bold', color='#0c4a6e')

    # 4. TAM
    rect_tam = patches.FancyBboxPatch((7.4, 4.3), 1.7, 1.6, boxstyle="round,pad=0.1", fc='#f3e8ff', ec='#9333ea', lw=1.5)
    ax.add_patch(rect_tam)
    ax.text(8.25, 5.4, "Alokasi Gaya\n(TAM $T^\\dagger$)", ha='center', va='center', fontsize=9, fontweight='bold', color='#6b21a8')
    ax.text(8.25, 4.7, "Moore-Penrose\n$f_{cmd} = T^\\dagger \\tau_{cmd}$", ha='center', va='center', fontsize=8, color='#581c87')

    # 5. Actuator
    rect_act = patches.FancyBboxPatch((9.5, 4.3), 2.1, 1.6, boxstyle="round,pad=0.1", fc='#ccfbf1', ec='#0d9488', lw=1.5)
    ax.add_patch(rect_act)
    ax.text(10.55, 5.4, "Dinamika Aktuator", ha='center', va='center', fontsize=9, fontweight='bold', color='#0f766e')
    ax.text(10.55, 4.7, "Filter Orde-1 ($\\tau_m = 0.05$ s)\nSaturasi $[ -40, +40 ]$ N\n$\\tau_{act} = T f_{act}$", ha='center', va='center', fontsize=7.5, color='#115e59')

    # 6. Nonlinear Plant
    rect_plant = patches.FancyBboxPatch((7.0, 1.0), 4.6, 2.2, boxstyle="round,pad=0.1", fc='#e2e8f0', ec='#334155', lw=1.8)
    ax.add_patch(rect_plant)
    ax.text(9.3, 2.8, "Nonlinear Plant 6-DOF BlueROV2 Heavy (Fossen 2021)", ha='center', va='center', fontsize=9.5, fontweight='bold', color='#1e293b')
    ax.text(9.3, 2.0, "$M \\dot{\\nu} + C_{RB}(\\nu)\\nu + C_A(\\nu_r)\\nu_r + D(\\nu_r)\\nu_r + g(\\eta) = \\tau_{act} + M_A \\dot{\\nu}_{cb}$\n"
                      "Kinematika: $\\dot{\\eta} = J(\\eta)\\nu$ | Integrator RK4 (50 Hz)", 
            ha='center', va='center', fontsize=7.5, color='#334155')

    # 7. Ocean Current
    rect_env = patches.FancyBboxPatch((3.2, 1.0), 3.2, 2.2, boxstyle="round,pad=0.1", fc='#dcfce7', ec='#16a34a', lw=1.5)
    ax.add_patch(rect_env)
    ax.text(4.8, 2.8, "Model Arus Laut Relatif", ha='center', va='center', fontsize=9.5, fontweight='bold', color='#15803d')
    ax.text(4.8, 1.9, "Arus Inersial: $v_c^n = [V_c \\cos\\beta_c, V_c \\sin\\beta_c, 0]^T$\n"
                      "Transformasi BODY: $\\nu_{cb} = [(R_b^n)^T v_c^n, 0]^T$\n"
                      "Kecepatan Relatif: $\\nu_r = \\nu - \\nu_{cb}$", 
            ha='center', va='center', fontsize=7.5, color='#166534')

    # 8. Sensor Feedback
    rect_sens = patches.FancyBboxPatch((0.4, 1.0), 2.2, 2.2, boxstyle="round,pad=0.1", fc='#ffedd5', ec='#ea580c', lw=1.5)
    ax.add_patch(rect_sens)
    ax.text(1.5, 2.8, "Sensor & Estimator", ha='center', va='center', fontsize=9, fontweight='bold', color='#c2410c')
    ax.text(1.5, 1.9, "IMU (Orientasi / Angular)\nDepth Sensor (Tekanan $z$)\nDVL (Kecepatan Relatif)\nEstimasi State: $\\hat{\\eta}, \\hat{\\nu}$", ha='center', va='center', fontsize=7.5, color='#9a3412')

    # Arrows
    ax.annotate('', xy=(2.6, 5.1), xytext=(2.2, 5.1), arrowprops=dict(arrowstyle="->", color='#334155', lw=1.8))
    ax.annotate('', xy=(4.8, 5.1), xytext=(4.4, 5.1), arrowprops=dict(arrowstyle="->", color='#334155', lw=1.8))
    ax.text(4.6, 5.3, "$\\eta_d, \\nu_d$", ha='center', fontsize=7.5, fontweight='bold')
    ax.annotate('', xy=(7.4, 5.1), xytext=(7.0, 5.1), arrowprops=dict(arrowstyle="->", color='#334155', lw=1.8))
    ax.text(7.2, 5.3, "$\\tau_{cmd}$", ha='center', fontsize=7.5, fontweight='bold')
    ax.annotate('', xy=(9.5, 5.1), xytext=(9.1, 5.1), arrowprops=dict(arrowstyle="->", color='#334155', lw=1.8))
    ax.text(9.3, 5.3, "$f_{cmd}$", ha='center', fontsize=7.5, fontweight='bold')
    ax.annotate('', xy=(9.8, 3.2), xytext=(10.5, 4.3), arrowprops=dict(arrowstyle="->", color='#334155', lw=1.8))
    ax.text(10.5, 3.7, "$\\tau_{act} = T f_{act}$", ha='center', fontsize=8, fontweight='bold', color='#0f766e')

    ax.annotate('', xy=(7.0, 2.1), xytext=(6.4, 2.1), arrowprops=dict(arrowstyle="->", color='#16a34a', lw=1.8))
    ax.text(6.7, 2.3, "$\\nu_r, \\dot{\\nu}_{cb}$", ha='center', fontsize=8, fontweight='bold', color='#15803d')

    ax.annotate('', xy=(6.4, 1.5), xytext=(7.0, 1.5), arrowprops=dict(arrowstyle="->", color='#16a34a', lw=1.5, ls='--'))
    ax.text(6.7, 1.25, "$R_b^n(\\eta)$", ha='center', fontsize=7, color='#15803d')

    ax.plot([7.0, 1.5, 1.5], [1.1, 1.1, 1.0], color='#ea580c', lw=1.5, ls='--')
    ax.annotate('', xy=(1.5, 1.0), xytext=(1.5, 1.1), arrowprops=dict(arrowstyle="->", color='#ea580c', lw=1.5))

    ax.plot([1.5, 1.5, 4.8], [3.2, 4.1, 4.1], color='#ea580c', lw=1.5)
    ax.annotate('', xy=(4.8, 4.1), xytext=(4.3, 4.1), arrowprops=dict(arrowstyle="->", color='#ea580c', lw=1.8))
    ax.text(3.0, 3.85, "Umpan Balik: $\\hat{\\eta}, \\hat{\\nu}$", ha='center', fontsize=8, fontweight='bold', color='#c2410c')

    save_fig_to_all_dirs(fig, "04_control_architecture.png")
    plt.close(fig)


# =============================================================================
# GAMBAR 5: 05_mission_waypoints.png
# =============================================================================
def generate_fig_05():
    print("Generating 05_mission_waypoints.png...")
    fig, ax = plt.subplots(figsize=(8.5, 7.5), dpi=300, facecolor='white')
    ax.set_facecolor('white')

    e_pts = [0.0, 0.0, 4.0, 4.0]
    n_pts = [0.0, 4.0, 4.0, 8.0]

    ax.plot(e_pts, n_pts, 'k--', lw=2.0, label='Geometri Polyline Waypoint Acuan (Bukan Lintasan Halus)')

    labels = ['$P_0$ (0, 0)', '$P_1$ (4, 0)', '$P_2$ (4, 4)', '$P_3$ (8, 4)']
    offsets = [(-0.6, -0.4), (-0.8, 0.2), (0.2, -0.4), (0.2, 0.2)]
    
    for i in range(4):
        ax.plot(e_pts[i], n_pts[i], 'ro', markersize=9, mew=1.5, mec='#991b1b')
        ax.text(e_pts[i] + offsets[i][0], n_pts[i] + offsets[i][1], 
                f"{labels[i]}\n(Utara={n_pts[i]:.0f} m, Timur={e_pts[i]:.0f} m)", 
                fontsize=8.5, fontweight='bold', color='#1e293b')

    # Segmen 1
    ax.annotate('', xy=(0.0, 2.5), xytext=(0.0, 1.5),
                arrowprops=dict(arrowstyle="-|>", color='#0284c7', lw=3.0, mutation_scale=18))
    ax.text(-0.25, 2.0, "Segmen 1: Maju ke Utara ($L = 4$ m)\nHeading $\\psi_d = 0^\\circ$ (0 rad)", 
            ha='right', va='center', fontsize=8, fontweight='medium', color='#0369a1')

    # Belokan 1
    turn1_arc = patches.Arc((0.0, 4.0), 1.2, 1.2, angle=0, theta1=270, theta2=360, color='#dc2626', lw=2)
    ax.add_patch(turn1_arc)
    ax.annotate("Belokan 1: Kanan 90°\n$\\psi: 0^\\circ \\to +90^\\circ$", xy=(0.3, 3.7), xytext=(0.6, 2.8),
                arrowprops=dict(arrowstyle="->", color='#dc2626', lw=1.2), fontsize=8, fontweight='bold', color='#dc2626')

    # Segmen 2
    ax.annotate('', xy=(2.5, 4.0), xytext=(1.5, 4.0),
                arrowprops=dict(arrowstyle="-|>", color='#0284c7', lw=3.0, mutation_scale=18))
    ax.text(2.0, 4.35, "Segmen 2: Maju ke Timur ($L = 4$ m)\nHeading $\\psi_d = +90^\\circ$ ($+\\pi/2$ rad)", 
            ha='center', va='bottom', fontsize=8, fontweight='medium', color='#0369a1')

    # Belokan 2
    turn2_arc = patches.Arc((4.0, 4.0), 1.2, 1.2, angle=0, theta1=90, theta2=180, color='#dc2626', lw=2)
    ax.add_patch(turn2_arc)
    ax.annotate("Belokan 2: Kiri 90°\n$\\psi: +90^\\circ \\to 0^\\circ$", xy=(3.7, 4.3), xytext=(2.2, 5.2),
                arrowprops=dict(arrowstyle="->", color='#dc2626', lw=1.2), fontsize=8, fontweight='bold', color='#dc2626')

    # Segmen 3
    ax.annotate('', xy=(4.0, 6.5), xytext=(4.0, 5.5),
                arrowprops=dict(arrowstyle="-|>", color='#0284c7', lw=3.0, mutation_scale=18))
    ax.text(4.25, 6.0, "Segmen 3: Maju ke Utara ($L = 4$ m)\nHeading $\\psi_d = 0^\\circ$ (0 rad)", 
            ha='left', va='center', fontsize=8, fontweight='medium', color='#0369a1')

    badge_text = (
        "TARGET KEDALAMAN OPERASI: $z_d = 10.0$ m (Konstan Selama Misi)\n"
        "Kecepatan Jelajah Maksimum: $v_d \\leq 0.30$ m/s\n"
        "Panjang 3 Segmen Garis: $L_{total} = 12.0$ m\n"
        "Waktu Tempuh Teoretis: $T_{min} \\geq 40.0$ s (Belum termasuk belokan)\n"
        "Batas Yaw Rate Belokan Melingkar: $|\\dot{\\psi}_d| = v_d / R_t \\leq 0.3 / R_t$ rad/s"
    )
    ax.text(2.0, 0.8, badge_text, ha='center', va='center', fontsize=8.5, color='#0f172a',
            bbox=dict(boxstyle='round,pad=0.5', facecolor='#f8fafc', edgecolor='#0284c7', lw=1.5))

    warn_text = (
        "CATATAN INTEGRITAS GEOMETRI:\n"
        "Garis putus-putus hitam adalah geometri waypoint acuan desain misi.\n"
        "Workspace belum memiliki radius belokan tervalidasi; tidak ada lintasan fiktif yang dikarang."
    )
    ax.text(2.0, 7.5, warn_text, ha='center', va='center', fontsize=7.5, color='#7f1d1d',
            bbox=dict(boxstyle='square,pad=0.4', facecolor='#fef2f2', edgecolor='#ef4444', lw=1.2))

    ax.set_xlim(-1.8, 5.8)
    ax.set_ylim(-1.0, 9.0)
    ax.set_xlabel("Koordinat Timur / East $y_n$ (meter)", fontsize=9.5, fontweight='bold')
    ax.set_ylabel("Koordinat Utara / North $x_n$ (meter)", fontsize=9.5, fontweight='bold')
    ax.set_title("Geometri Rencana Misi Lintasan Tiga Segmen dan Dua Belokan 90° (Pantai Sadeng)", 
                 fontsize=11.5, fontweight='bold', pad=12)
    ax.grid(True, linestyle=':', alpha=0.6)
    ax.legend(loc='lower right', fontsize=8)

    save_fig_to_all_dirs(fig, "05_mission_waypoints.png")
    plt.close(fig)


# =============================================================================
# HELPER: DRAW SCIENTIFIC DIAGNOSTIC CARD
# =============================================================================
def draw_diagnostic_card(filename, title, subtitle, sec1_title, sec1_lines, sec2_title, sec2_lines, sec3_title, sec3_lines, status_footer):
    fig, ax = plt.subplots(figsize=(10.5, 6.4), dpi=300, facecolor='white')
    ax.set_facecolor('white')
    ax.axis('off')

    # Outer border
    card = patches.FancyBboxPatch((0.02, 0.02), 0.96, 0.96, boxstyle="round,pad=0.015", 
                                  fc='#ffffff', ec='#1e3a8a', lw=2.0)
    ax.add_patch(card)

    # Top Header Banner
    banner = patches.Rectangle((0.035, 0.83), 0.93, 0.13, facecolor='#1e3a8a', edgecolor='none')
    ax.add_patch(banner)
    ax.text(0.50, 0.90, title, ha='center', va='center', fontsize=12.5, fontweight='bold', color='white')
    ax.text(0.50, 0.855, subtitle, ha='center', va='center', fontsize=8.5, color='#93c5fd')

    # Section 1
    y = 0.78
    ax.text(0.06, y, sec1_title, fontsize=9.5, fontweight='bold', color='#1e293b')
    y -= 0.035
    for line in sec1_lines:
        ax.text(0.08, y, line, fontsize=8.2, color='#334155')
        y -= 0.028

    # Section 2
    y -= 0.015
    ax.text(0.06, y, sec2_title, fontsize=9.5, fontweight='bold', color='#1e293b')
    y -= 0.035
    for line in sec2_lines:
        ax.text(0.08, y, line, fontsize=8.2, color='#334155')
        y -= 0.028

    # Section 3
    y -= 0.015
    ax.text(0.06, y, sec3_title, fontsize=9.5, fontweight='bold', color='#1e293b')
    y -= 0.035
    for line in sec3_lines:
        ax.text(0.08, y, line, fontsize=8.2, color='#334155')
        y -= 0.028

    # Footer Box
    foot_box = patches.Rectangle((0.035, 0.04), 0.93, 0.075, facecolor='#fef2f2', edgecolor='#ef4444', lw=1.2)
    ax.add_patch(foot_box)
    ax.text(0.50, 0.078, status_footer, ha='center', va='center', fontsize=8.5, fontweight='bold', color='#991b1b')

    save_fig_to_all_dirs(fig, filename)
    plt.close(fig)


# =============================================================================
# GAMBAR 6: 06_reference_profiles.png
# =============================================================================
def generate_fig_06():
    print("Generating 06_reference_profiles.png (Diagnostic Visual Status Card)...")
    draw_diagnostic_card(
        filename="06_reference_profiles.png",
        title="STATUS VISUAL DATASET: PROFIL REFERENSI MISI SADENG",
        subtitle="Kepatuhan Ketat Aturan Integritas Visual: Tidak Membuat Profil Tiruan / Sintetis Tanpa Data Generator",
        sec1_title="1. Deskripsi Kebutuhan Gambar 6 (Naskah Bab 9 & Gambar 6):",
        sec1_lines=[
            "• Naskah mensyaratkan kurva referensi runtun waktu (time-series) untuk 6 kanal:",
            "  (a) Posisi translasi referensi: x_d(t) (Utara), y_d(t) (Timur), z_d(t) = 10.0 m (Kedalaman konstan).",
            "  (b) Kecepatan referensi: u_d(t), v_d(t) dengan batas kecepatan jelajah absolut v_d <= 0.30 m/s.",
            "  (c) Orientasi heading referensi psi_d(t) dan laju yaw dot(psi)_d(t) pada 2 sudut belokan 90 derajat."
        ],
        sec2_title="2. Hasil Audit Forensik Trajectory Generator di Workspace:",
        sec2_lines=[
            "• Modul control_benchmarks/trajectory_generator.py yang aktif di repositori saat ini hanya mendukung:",
            "  - Mode smooth_step (translasi lurus 1-segmen 1.5 m, T=8 s, v_puncak = 0.35 m/s).",
            "  - Mode circular (lingkaran horizontal radius 2.0 m pada kedalaman 2.5 m).",
            "• Generator profil multi-segmen 3 segmen (P0 -> P1 -> P2 -> P3) dengan jeda belokan dan durasi",
            "  T >= 25 s per segmen (syarat v_max <= 0.3 m/s) BELUM DIIMPLEMENTASIKAN DI REPOSITORI."
        ],
        sec3_title="3. Tindakan Sesuai Kaidah Integritas Ilmiah:",
        sec3_lines=[
            "• Sesuai instruksi: \"Jika trajectory generator belum ada atau belum benar, jangan membuat plot yang",
            "  tampak seperti hasil aktual. Laporkan kekurangan datanya.\"",
            "• Plot tidak boleh disintesis secara sepihak untuk menghindari fabrikasi data matematis palsu.",
            "• Rincian kebutuhan implementasi dicatat lengkap pada dokumen MISSING_VISUAL_DATA.md."
        ],
        status_footer="STATUS: PENDING IMPLEMENTASI TRAJECTORY GENERATOR SKENARIO SADENG (10 m, 0.3 m/s, 3 SEGMEN)"
    )


# =============================================================================
# GAMBAR 7: 07_tracking_trajectories.png
# =============================================================================
def generate_fig_07():
    print("Generating 07_tracking_trajectories.png (Diagnostic Visual Status Card)...")
    draw_diagnostic_card(
        filename="07_tracking_trajectories.png",
        title="STATUS VISUAL DATASET: LINTASAN AKTUAL 3D VS REFERENSI",
        subtitle="Kepatuhan Ketat Aturan Integritas: Tidak Menggunakan Dataset S1 Calm-Water / Eksperimen Lama",
        sec1_title="1. Deskripsi Kebutuhan Gambar 7 (Naskah Bab 10 & Gambar 7):",
        sec1_lines=[
            "• Menampilkan perbandingan 3D dan proyeksi 2D bidang North-East antara lintasan referensi misi Sadeng",
            "  dan lintasan aktual seluruh sistem kendali (PID Konvensional, LQR, LQR-I, SMC, dan MB-PID).",
            "• Harus dihasilkan dari file CSV log simulasi pada skenario misi Sadeng yang identik (10 m, 0.3 m/s, 2 belokan)."
        ],
        sec2_title="2. Hasil Audit Forensik Log Simulasi CSV di Workspace:",
        sec2_lines=[
            "• File CSV yang tersedia di control_benchmarks/data/ mencakup:",
            "  - S1_v2_*.csv: Dataset uji air tenang (calm water) N=1501, dt=0.02 s, T=30 s, translasi 1.5 m.",
            "    STATUS: DILARANG DIGUNAKAN SESUAI INSTRUKSI KARENA BUKAN SKENARIO SADENG.",
            "  - audited_maneuver_*.csv: Run lama dengan arus 0.25 m/s ke Timur, kedalaman 1.5 m, v_max = 1.25 m/s.",
            "    STATUS: DILARANG DIGUNAKAN KARENA BUKAN LINTASAN 10 m DAN KECEPATAN MELANGGAR 0.3 m/s.",
            "• Log CSV simulasi 6-DOF penuh untuk skenario Sadeng 10 m / 0.3 m/s BELUM DIJALANKAN."
        ],
        sec3_title="3. Tindakan Sesuai Kaidah Integritas Ilmiah:",
        sec3_lines=[
            "• Sesuai instruksi: \"Hanya gunakan CSV dari skenario misi Sadeng: 10 m, 0,3 m/s, dua belokan. Jangan gunakan",
            "  dataset S1 calm-water, lintasan 1,5 m, atau benchmark 0,25 m/s East yang lama.\"",
            "• Tidak ada grafik sintetis yang digambar untuk mencegah klaim performa prematur atau bias pemenang.",
            "• Rincian parameter eksekusi simulasi dicatat pada MISSING_VISUAL_DATA.md."
        ],
        status_footer="STATUS: PENDING EKSEKUSI SIMULASI KAMPANYE SADENG 6-DOF PADA 5 ARSITEKTUR KENDALI"
    )


# =============================================================================
# GAMBAR 8: 08_tracking_errors.png
# =============================================================================
def generate_fig_08():
    print("Generating 08_tracking_errors.png (Diagnostic Visual Status Card)...")
    draw_diagnostic_card(
        filename="08_tracking_errors.png",
        title="STATUS VISUAL DATASET: RESPONS GALAT PELACAKAN LINTASAN",
        subtitle="Kepatuhan Ketat Aturan Integritas: Time-Series Galat Harus Sinkron dengan CSV Misi Sadeng",
        sec1_title="1. Deskripsi Kebutuhan Gambar 8 (Naskah Bab 9, Bab 10 & Gambar 8):",
        sec1_lines=[
            "• Menyajikan 4 kurva galat runtun waktu terhadap basis waktu yang sama (t in [0, T_f] detik):",
            "  (a) Along-track error (kesalahan posisi longitudinal sepanjang garis singgung lintasan).",
            "  (b) Cross-track error (penyimpangan tegak lurus lintasan akibat arus samping).",
            "  (c) Depth error (kesalahan kedalaman terhadap target konstan z_d = 10.0 m).",
            "  (d) Heading error (kesalahan sudut hadap e_psi = wrap(psi - psi_d) pada segmen lurus dan belokan)."
        ],
        sec2_title="2. Hasil Audit Forensik Log Simulasi CSV di Workspace:",
        sec2_lines=[
            "• Formula galat terdefinisi secara analitis pada Persamaan (59)--(60) dan Tabel 2 naskah.",
            "• Namun, data runtun waktu numerik untuk keempat galat tersebut pada skenario Sadeng 10 m",
            "  belum tersedia karena simulasi lintasan 3 segmen dengan arus Sadeng belum dijalankan.",
            "• Menggunakan data galat dari benchmark S1 calm-water akan menghasilkan visual yang salah dan menyesatkan."
        ],
        sec3_title="3. Tindakan Sesuai Kaidah Integritas Ilmiah:",
        sec3_lines=[
            "• Sesuai instruksi: \"Grafik time-series harus menggunakan timebase yang sama jika dibandingkan. Jika sumber",
            "  data tidak ditemukan, jangan membuat plot sintetis. Tulis daftar file yang tidak tersedia.\"",
            "• Formulir pemetaan dan kebutuhan komputasi metrik dicatat pada MISSING_VISUAL_DATA.md."
        ],
        status_footer="STATUS: PENDING DATA TIME-SERIES GALAT 4-KANAL DARI SIMULASI MISI SADENG"
    )


# =============================================================================
# GAMBAR 9: 09_thruster_forces.png
# =============================================================================
def generate_fig_09():
    print("Generating 09_thruster_forces.png (Diagnostic Visual Status Card)...")
    draw_diagnostic_card(
        filename="09_thruster_forces.png",
        title="STATUS VISUAL DATASET: DISTRIBUSI GAYA DELAPAN THRUSTER",
        subtitle="Kepatuhan Ketat Aturan Integritas: Membedakan Perintah (Command) vs Gaya Aktual Orde-1",
        sec1_title="1. Deskripsi Kebutuhan Gambar 9 (Naskah Bab 5, Bab 10 & Gambar 9):",
        sec1_lines=[
            "• Menyajikan grafik runtun waktu gaya dorong 8 unit thruster T200 (f_1 s.d. f_8) selama misi berlangsung.",
            "• Menampilkan garis batas saturasi fisik yang dimodelkan: f_min = -40 N dan f_max = +40 N.",
            "• Membedakan secara visual antara gaya perintah f_{i,cmd} (hasil alokasi TAM T^dagger) dan gaya aktual f_{i,act}",
            "  setelah melalui filter dinamika aktuator orde-1 (tau_m = 0.05 s, Persamaan 42--44)."
        ],
        sec2_title="2. Hasil Audit Forensik Log Simulasi CSV di Workspace:",
        sec2_lines=[
            "• Log gaya thruster 8 kanal yang tersedia saat ini hanya mencatat uji S1_v2 air tenang (di mana thruster",
            "  vertikal T5--T8 hanya menahan gaya trim hover konstan tau_{0,Z} = +1.985 N atau -0.5 N per pendorong).",
            "• Distribusi gaya dinamis pada manuver belokan 90 derajat dengan arus laut relatif Sadeng belum terekam.",
            "• Parameter saturasi dan laju perubahan gaya (df/dt) harus dihitung dari log simulasi Sadeng yang valid."
        ],
        sec3_title="3. Tindakan Sesuai Kaidah Integritas Ilmiah:",
        sec3_lines=[
            "• Sesuai instruksi: \"Plot perintah dan gaya aktual delapan thruster. Tandai batas saturasi yang benar-benar",
            "  digunakan. Bedakan command thrust dari actual thrust setelah actuator model.\"",
            "• Gambar ditahan hingga kampanye simulasi 6-DOF Sadeng dijalankan."
        ],
        status_footer="STATUS: PENDING DATA TELEMETRI GAYA 8-THRUSTER DARI SIMULASI MISI SADENG"
    )


# =============================================================================
# GAMBAR 10: 10_controller_metrics.png
# =============================================================================
def generate_fig_10():
    print("Generating 10_controller_metrics.png (Diagnostic Visual Status Card)...")
    draw_diagnostic_card(
        filename="10_controller_metrics.png",
        title="STATUS VISUAL DATASET: PERBANDINGAN KUANTITATIF KINERJA KONTROLER",
        subtitle="Kepatuhan Ketat Aturan Integritas: Tidak Menggabungkan Metrik dari Eksperimen yang Berbeda",
        sec1_title="1. Deskripsi Kebutuhan Gambar 10 (Naskah Bab 9, Bab 10, Tabel 3 & Gambar 10):",
        sec1_lines=[
            "• Menyajikan diagram batang / grafik radar perbandingan metrik kinerja seluruh kontroler:",
            "  - Akurasi Lintasan: RMSE_3D (m), MAE_3D (m), RMSE_cross-track (m), RMSE_along-track (m).",
            "  - Kestabilan Sikap: RMSE_kedalaman (m), RMSE_psi (derajat).",
            "  - Kehalusan Aktuator & Beban Energi: RMS Slew Rate (N/s), Peak Slew Rate (N/s), Rasio Saturasi (%), Usaha Kendali."
        ],
        sec2_title="2. Hasil Audit Forensik Status Naskah Teknis (Bab 10 & Lampiran B):",
        sec2_lines=[
            "• Naskah menyatakan secara tegas: \"Bagian ini sengaja belum diisi dengan angka hasil. Hasil dari skenario",
            "  lama berupa arus 0,25 m/s ke Timur, kedalaman 1,5 m... tidak boleh dipindahkan sebagai hasil misi Sadeng.\"",
            "• Tabel 3 pada naskah utama saat ini berstatus kosong (intentionally held) menunggu pengujian seragam.",
            "• Menyajikan grafik perbandingan performa sekarang akan melanggar klaim naskah dan menghasilkan bias ilmiah."
        ],
        sec3_title="3. Tindakan Sesuai Kaidah Integritas Ilmiah:",
        sec3_lines=[
            "• Sesuai instruksi: \"Grafik perbandingan metrik dari Tabel hasil. Gunakan data CSV hasil misi Sadeng, bukan",
            "  data S1 calm-water atau lintasan lama. Jangan membuat nilai atau menggabungkan hasil dari skenario berbeda.\"",
            "• Skema metrik dan format komparasi terdokumentasi lengkap pada MISSING_VISUAL_DATA.md."
        ],
        status_footer="STATUS: PENDING PENGISIAN TABEL 3 MELALUI BENCHMARK SIMULASI SADENG SERAGAM"
    )


# =============================================================================
# MAIN RUNNER
# =============================================================================
if __name__ == '__main__':
    print("=================================================================")
    print("MENJALANKAN GENERATOR VISUALISASI NASKAH KENDALI BLUEROV2 HEAVY")
    print("=================================================================")
    generate_fig_01()
    generate_fig_02()
    generate_fig_03()
    generate_fig_04()
    generate_fig_05()
    generate_fig_06()
    generate_fig_07()
    generate_fig_08()
    generate_fig_09()
    generate_fig_10()
    print("=================================================================")
    print("SEMUA 10 GAMBAR BERHASIL DIBUAT DENGAN RESOLUSI 300 DPI.")
    print("=================================================================")
