#!/usr/bin/env python3
"""
Generate a professional, publication-quality Closed-Loop Control System Block Diagram
for the BlueROV2 Heavy system in high-resolution PNG (300 DPI) and vector SVG.
Geometric spacing is rigorously calibrated with generous padding and zero overlapping text.
"""

import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle, FancyArrowPatch

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUTPUT_PNG = os.path.join(WORKSPACE_DIR, "diagram_closed_loop_bluerov.png")
OUTPUT_SVG = os.path.join(WORKSPACE_DIR, "diagram_closed_loop_bluerov.svg")
OUTPUT_PDF = os.path.join(WORKSPACE_DIR, "diagram_closed_loop_bluerov.pdf")

# Canvas dimensions: 18.2 x 8.8 inches at 300 DPI (5460 x 2640 px)
fig, ax = plt.subplots(figsize=(18.2, 8.8), dpi=300)
ax.set_xlim(0, 18.2)
ax.set_ylim(0, 8.8)
ax.axis('off')

# Background
fig.patch.set_facecolor('#ffffff')
ax.set_facecolor('#ffffff')

# Header Title & Subtitle
ax.text(9.10, 8.35, "DIAGRAM BLOK SISTEM KENDALI LOOP TERTUTUP (CLOSED-LOOP CONTROL SYSTEM)",
        ha='center', va='center', fontsize=14.5, fontweight='bold', color='#1a237e')
ax.text(9.10, 8.00, "Arsitektur Rekayasa Kendali MANTRA ROV (8-Thruster Vectored OMNI): Umpan Balik Sensor, Komparator Galat, Pengendali PID, dan Estimasi EKF3",
        ha='center', va='center', fontsize=10.0, color='#455a64', style='italic')

# Separator Line Top
ax.plot([0.5, 17.7], [7.68, 7.68], color='#cfd8dc', lw=1.2)

# Centerlines
Y_FWD = 4.85
Y_FB = 2.10

# -------------------------------------------------------------------------
# 1. Input Signal r(t) -> Summing Junction 1
# -------------------------------------------------------------------------
X_SUM1 = 1.75
R_SUM = 0.28

# Input Arrow
arr_in = FancyArrowPatch((0.40, Y_FWD), (X_SUM1 - R_SUM, Y_FWD),
                         arrowstyle='->,head_width=4.5,head_length=6.5', lw=2.2, color='#0d47a1', zorder=4)
ax.add_patch(arr_in)
ax.text(0.95, Y_FWD + 0.55, "MASUKAN ACUAN (INPUT)\nSetpoint Target: $r(t)$",
        ha='center', va='center', fontsize=8.4, fontweight='bold', color='#0d47a1')
ax.text(0.95, Y_FWD - 0.55, r"[$z_{ref}$ Kedalaman, $\psi_{ref}$ Haluan]",
        ha='center', va='center', fontsize=7.4, color='#546e7a')

# Summing Junction 1 (Circle)
circle_sum1 = Circle((X_SUM1, Y_FWD), R_SUM, facecolor='#ffffff', edgecolor='#37474f', lw=2.0, zorder=5)
ax.add_patch(circle_sum1)
ax.text(X_SUM1, Y_FWD, r"$\sum$", ha='center', va='center', fontsize=15, fontweight='bold', color='#263238', zorder=6)
# Signs (+ and -)
ax.text(X_SUM1 - 0.40, Y_FWD + 0.16, "+", ha='center', va='center', fontsize=13, fontweight='bold', color='#1b5e20', zorder=6)
ax.text(X_SUM1 + 0.16, Y_FWD - 0.40, "–", ha='center', va='center', fontsize=15, fontweight='bold', color='#c62828', zorder=6)

# -------------------------------------------------------------------------
# 2. Error Signal e(t) -> Controller
# -------------------------------------------------------------------------
X_CTRL_L = 3.65
W_CTRL, H_CTRL = 2.30, 1.45

arr_err = FancyArrowPatch((X_SUM1 + R_SUM, Y_FWD), (X_CTRL_L, Y_FWD),
                          arrowstyle='->,head_width=4.5,head_length=6.5', lw=2.0, color='#c62828', zorder=4)
ax.add_patch(arr_err)
ax.text((X_SUM1 + R_SUM + X_CTRL_L)/2, Y_FWD + 0.45, "GALAT (ERROR)\n" + r"$e(t) = r(t) - y_m(t)$",
        ha='center', va='center', fontsize=8.0, fontweight='bold', color='#c62828')

# Controller Block
rect_ctrl = FancyBboxPatch((X_CTRL_L, Y_FWD - H_CTRL/2), W_CTRL, H_CTRL,
                           boxstyle="round,pad=0.08,rounding_size=0.15",
                           facecolor='#e3f2fd', edgecolor='#1565c0', lw=2.2, zorder=5)
ax.add_patch(rect_ctrl)
ax.text(X_CTRL_L + W_CTRL/2, Y_FWD + 0.44, "PENGENDALI (CONTROLLER)",
        ha='center', va='center', fontsize=8.8, fontweight='bold', color='#0d47a1', zorder=6)
ax.text(X_CTRL_L + W_CTRL/2, Y_FWD + 0.08, "Outer-Loop PID + LPF Turunan\n" + r"$C(s) = K_p + \frac{K_i}{s} + \frac{K_d s}{1 + \tau s}$",
        ha='center', va='center', fontsize=7.8, color='#1565c0', zorder=6)
ax.text(X_CTRL_L + W_CTRL/2, Y_FWD - 0.47, "Node ros2_moos_bridge",
        ha='center', va='center', fontsize=7.2, fontweight='bold', color='#37474f', zorder=6)

# -------------------------------------------------------------------------
# 3. Control Sinyal u(t) -> Actuator & Allocation
# -------------------------------------------------------------------------
X_ACT_L = 7.75
W_ACT, H_ACT = 2.35, 1.45

arr_u = FancyArrowPatch((X_CTRL_L + W_CTRL, Y_FWD), (X_ACT_L, Y_FWD),
                        arrowstyle='->,head_width=4.5,head_length=6.5', lw=2.0, color='#e65100', zorder=4)
ax.add_patch(arr_u)
ax.text((X_CTRL_L + W_CTRL + X_ACT_L)/2, Y_FWD + 0.45, "SINYAL KONTROL\n" + r"$u(t)$ (/cmd_vel)",
        ha='center', va='center', fontsize=7.8, fontweight='bold', color='#e65100')

# Actuator Block
rect_act = FancyBboxPatch((X_ACT_L, Y_FWD - H_ACT/2), W_ACT, H_ACT,
                          boxstyle="round,pad=0.08,rounding_size=0.15",
                          facecolor='#fff3e0', edgecolor='#e65100', lw=2.2, zorder=5)
ax.add_patch(rect_act)
ax.text(X_ACT_L + W_ACT/2, Y_FWD + 0.44, "AKTUATOR & ALOKASI",
        ha='center', va='center', fontsize=8.8, fontweight='bold', color='#bf360c', zorder=6)
ax.text(X_ACT_L + W_ACT/2, Y_FWD + 0.08, "ArduSub SITL Mixer\n8x Thruster Vectored PWM",
        ha='center', va='center', fontsize=8.0, color='#d84315', zorder=6)
ax.text(X_ACT_L + W_ACT/2, Y_FWD - 0.47, "Matrix Allocation PWM",
        ha='center', va='center', fontsize=7.2, fontweight='bold', color='#4e342e', zorder=6)

# -------------------------------------------------------------------------
# 4. Actuator Output -> Summing Junction 2 (Disturbance Addition)
# -------------------------------------------------------------------------
X_SUM2 = 11.85
arr_act_sum = FancyArrowPatch((X_ACT_L + W_ACT, Y_FWD), (X_SUM2 - R_SUM, Y_FWD),
                              arrowstyle='->,head_width=4.5,head_length=6.5', lw=2.0, color='#e65100', zorder=4)
ax.add_patch(arr_act_sum)
ax.text((X_ACT_L + W_ACT + X_SUM2 - R_SUM)/2, Y_FWD + 0.42, r"Gaya $\tau_{act}(t)$",
        ha='center', va='center', fontsize=8.0, fontweight='bold', color='#e65100')

# Summing Junction 2
circle_sum2 = Circle((X_SUM2, Y_FWD), R_SUM, facecolor='#ffffff', edgecolor='#37474f', lw=2.0, zorder=5)
ax.add_patch(circle_sum2)
ax.text(X_SUM2, Y_FWD, r"$\sum$", ha='center', va='center', fontsize=15, fontweight='bold', color='#263238', zorder=6)
ax.text(X_SUM2 - 0.40, Y_FWD + 0.16, "+", ha='center', va='center', fontsize=13, fontweight='bold', color='#1b5e20', zorder=6)
ax.text(X_SUM2 + 0.16, Y_FWD + 0.40, "+", ha='center', va='center', fontsize=13, fontweight='bold', color='#1b5e20', zorder=6)

# Disturbance Input Arrow from top
arr_dist = FancyArrowPatch((X_SUM2, 6.85), (X_SUM2, Y_FWD + R_SUM),
                           arrowstyle='->,head_width=4.5,head_length=6.5', lw=2.0, color='#c62828', zorder=4)
ax.add_patch(arr_dist)
ax.text(X_SUM2, 7.05, "GANGGUAN LINGKUNGAN: $d(t)$\n(Arus Air Laut Dinamis & Gaya Apung Hidrostatis)",
        ha='center', va='bottom', fontsize=8.2, fontweight='bold', color='#c62828')

# -------------------------------------------------------------------------
# 5. Sum2 Output -> Plant Block (MANTRA ROV Dynamics)
# -------------------------------------------------------------------------
X_PLANT_L = 13.50
W_PLANT, H_PLANT = 2.45, 1.45
arr_sum_plant = FancyArrowPatch((X_SUM2 + R_SUM, Y_FWD), (X_PLANT_L, Y_FWD),
                                arrowstyle='->,head_width=4.5,head_length=6.5', lw=2.0, color='#2e7d32', zorder=4)
ax.add_patch(arr_sum_plant)
ax.text((X_SUM2 + R_SUM + X_PLANT_L)/2, Y_FWD + 0.42, r"$\tau_{total}$",
        ha='center', va='center', fontsize=8.2, fontweight='bold', color='#2e7d32')

# Plant Block
rect_plant = FancyBboxPatch((X_PLANT_L, Y_FWD - H_PLANT/2), W_PLANT, H_PLANT,
                            boxstyle="round,pad=0.08,rounding_size=0.15",
                            facecolor='#e8f5e9', edgecolor='#2e7d32', lw=2.2, zorder=5)
ax.add_patch(rect_plant)
ax.text(X_PLANT_L + W_PLANT/2, Y_FWD + 0.44, "PLANT (SISTEM WAHANA)",
        ha='center', va='center', fontsize=8.8, fontweight='bold', color='#1b5e20', zorder=6)
ax.text(X_PLANT_L + W_PLANT/2, Y_FWD + 0.08, "Dinamika MANTRA ROV 6-DoF\n" + r"$M\dot{\nu} + C(\nu)\nu + D(\nu)\nu + g(\eta) = \tau$",
        ha='center', va='center', fontsize=7.8, color='#2e7d32', zorder=6)
ax.text(X_PLANT_L + W_PLANT/2, Y_FWD - 0.47, "Gazebo Sim Harmonic 3D",
        ha='center', va='center', fontsize=7.2, fontweight='bold', color='#1b5e20', zorder=6)

# -------------------------------------------------------------------------
# 6. Output Signal y(t) & Feedback Pickoff Point
# -------------------------------------------------------------------------
X_BRANCH = 16.50
arr_out = FancyArrowPatch((X_PLANT_L + W_PLANT, Y_FWD), (17.70, Y_FWD),
                          arrowstyle='->,head_width=4.5,head_length=6.5', lw=2.2, color='#0d47a1', zorder=4)
ax.add_patch(arr_out)
ax.text(17.10, Y_FWD + 0.55, "KELUARAN (OUTPUT)\nRespon Aktual: $y(t)$",
        ha='center', va='center', fontsize=8.6, fontweight='bold', color='#0d47a1')
ax.text(17.10, Y_FWD - 0.55, r"[$z$ Kedalaman, $\psi$ Haluan, $u$ Kec]",
        ha='center', va='center', fontsize=7.4, color='#546e7a')

# Pickoff Node (Branch Point)
circle_branch = Circle((X_BRANCH, Y_FWD), 0.09, facecolor='#0d47a1', edgecolor='#0d47a1', zorder=7)
ax.add_patch(circle_branch)

# -------------------------------------------------------------------------
# 7. Feedback Path: Line Down -> Sensor Block -> Line Up to Sum1
# -------------------------------------------------------------------------
# Line down from branch point
line_down = FancyArrowPatch((X_BRANCH, Y_FWD), (X_BRANCH, Y_FB),
                            arrowstyle='-', lw=2.0, color='#6a1b9a', zorder=3)
ax.add_patch(line_down)

# Sensor & Estimator Block
W_SENS, H_SENS = 4.00, 1.30
X_SENS_R = 12.60
X_SENS_L = X_SENS_R - W_SENS

# Arrow from right into Sensor block
arr_into_sens = FancyArrowPatch((X_BRANCH, Y_FB), (X_SENS_R, Y_FB),
                                arrowstyle='->,head_width=4.5,head_length=6.5', lw=2.0, color='#6a1b9a', zorder=4)
ax.add_patch(arr_into_sens)
ax.text((X_BRANCH + X_SENS_R)/2, Y_FB + 0.40, "State Aktual\n" + r"$y(t)$",
        ha='center', va='center', fontsize=8.0, fontweight='bold', color='#6a1b9a')

rect_sens = FancyBboxPatch((X_SENS_L, Y_FB - H_SENS/2), W_SENS, H_SENS,
                           boxstyle="round,pad=0.08,rounding_size=0.15",
                           facecolor='#ede7f6', edgecolor='#6a1b9a', lw=2.2, zorder=5)
ax.add_patch(rect_sens)
ax.text(X_SENS_L + W_SENS/2, Y_FB + 0.36, "SENSOR & ESTIMASI KEADAAN (FEEDBACK)",
        ha='center', va='center', fontsize=9.0, fontweight='bold', color='#4a148c', zorder=6)
ax.text(X_SENS_L + W_SENS/2, Y_FB - 0.02, "Barometer Tekanan, IMU 9-DoF, Kompas Nautikal\nFilter Estimasi EKF3 (ArduSub SITL)",
        ha='center', va='center', fontsize=8.0, color='#6a1b9a', zorder=6)
ax.text(X_SENS_L + W_SENS/2, Y_FB - 0.44, "Karakteristik Sensor: H(s)",
        ha='center', va='center', fontsize=7.4, fontweight='bold', color='#311b92', zorder=6)

# Arrow from Sensor block back to Sum1 X coordinate
line_fb_left = FancyArrowPatch((X_SENS_L, Y_FB), (X_SUM1, Y_FB),
                               arrowstyle='-', lw=2.0, color='#6a1b9a', zorder=3)
ax.add_patch(line_fb_left)
ax.text((X_SENS_L + X_SUM1)/2, Y_FB + 0.40, r"SINYAL UMPAN BALIK (FEEDBACK): $y_m(t)$",
        ha='center', va='center', fontsize=8.2, fontweight='bold', color='#6a1b9a')

# Arrow up into Sum1 negative port
arr_fb_up = FancyArrowPatch((X_SUM1, Y_FB), (X_SUM1, Y_FWD - R_SUM),
                            arrowstyle='->,head_width=4.5,head_length=6.5', lw=2.0, color='#6a1b9a', zorder=4)
ax.add_patch(arr_fb_up)

# -------------------------------------------------------------------------
# 8. Background Bounding Boxes (Forward Path & Feedback Path)
# -------------------------------------------------------------------------
# Forward Path Box
rect_fwd_box = FancyBboxPatch((3.15, Y_FWD - 1.05), 13.00, 2.15,
                             boxstyle="round,pad=0.06,rounding_size=0.25",
                             facecolor='none', edgecolor='#b0bec5', lw=1.3, ls='--', zorder=1)
ax.add_patch(rect_fwd_box)
ax.text(3.30, Y_FWD + 1.25, "JALUR MAJU (FORWARD PATH: PENGENDALI + AKTUATOR + PLANT HIDRODINAMIKA)",
        ha='left', va='bottom', fontsize=8.0, fontweight='bold', color='#546e7a')

# Feedback Path Box (Placed higher so label at bottom does not collide with footer line)
rect_fb_box = FancyBboxPatch((1.55, Y_FB - 0.85), 15.20, 1.70,
                            boxstyle="round,pad=0.06,rounding_size=0.25",
                            facecolor='none', edgecolor='#ce93d8', lw=1.3, ls=':', zorder=1)
ax.add_patch(rect_fb_box)
ax.text(1.70, Y_FB - 1.05, "JALUR UMPAN BALIK TERTUTUP (CLOSED-LOOP FEEDBACK: INSTRUMEN SENSOR & ESTIMATOR EKF3)",
        ha='left', va='top', fontsize=8.0, fontweight='bold', color='#7b1fa2')

# -------------------------------------------------------------------------
# 9. Engineering Summary Footer
# -------------------------------------------------------------------------
# Placed safely at Y = 0.70 to avoid any overlap with feedback box
ax.plot([0.5, 17.7], [0.70, 0.70], color='#cfd8dc', lw=1.0)
summary_text = (
    r"$\mathbf{Prinsip\ Kerja:}$ Masukan setpoint $r(t)$ dikurangkan dengan sinyal umpan balik sensor $y_m(t)$ pada komparator untuk menghasilkan galat $e(t) = r(t) - y_m(t)$." + "\n"
    r"Pengendali PID mengolah galat menjadi sinyal aktuasi $u(t)$, yang dialokasikan ke 8 thruster untuk menggerakkan wahana ROV melawan gangguan arus laut $d(t)$," + "\n"
    r"menjamin respon transien optimal (Rise Time $t_r$ = 3.45 s, Overshoot $M_p$ = 0.7%, dan Galat Mantap $e_{ss}$ = 0.00 m)."
)
ax.text(9.10, 0.35, summary_text, ha='center', va='center', fontsize=8.4, color='#37474f', linespacing=1.35)

plt.tight_layout()
plt.savefig(OUTPUT_PNG, dpi=300, bbox_inches='tight')
plt.savefig(OUTPUT_SVG, format='svg', bbox_inches='tight')
plt.savefig(OUTPUT_PDF, format='pdf', bbox_inches='tight')
plt.close()

print(f"✅ Generated PNG (300 DPI): {OUTPUT_PNG}")
print(f"✅ Generated SVG: {OUTPUT_SVG}")
print(f"✅ Generated PDF: {OUTPUT_PDF}")
