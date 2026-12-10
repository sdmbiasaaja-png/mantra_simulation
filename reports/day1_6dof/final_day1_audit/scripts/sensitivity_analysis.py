#!/usr/bin/env python3
"""
Parameter Sensitivity Analysis for BlueROV2 Heavy 6-DOF Fossen Dynamics
Analyzes heave terminal velocity, surge steady velocity, roll frequency & damping.
"""

import math
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

import os
OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
FIG_DIR = f'{OUT_DIR}/figures'

# Nominal parameters
m = 13.0
W = 127.48645
B = 131.424065
Delta_B_nom = B - W  # 3.937615 N

# Heave
D_lin_w_nom = 12.0
D_quad_w_nom = 124.818
m_a_w_nom = 0.0  # model.sdf has 0 added mass for linear DOFs

# Surge
D_lin_u_nom = 4.0
D_quad_u_nom = 58.42
X_thrust_nom = 20.0

# Roll
Ixx_nom = 0.26
Jxx_nom = 0.20
Ixx_tot_nom = Ixx_nom + Jxx_nom  # 0.46
z_G_nom = -0.011
z_B_nom = -0.060
BG_nom = z_G_nom - z_B_nom  # 0.049 m
K_phi_nom = z_G_nom * W - z_B_nom * B  # 6.483093 N.m/rad
D_lin_p_nom = 2.5
D_quad_p_nom = 10.0


def solve_terminal_vel(thrust_or_buoyancy, d_lin, d_quad):
    return (-d_lin + math.sqrt(d_lin**2 + 4.0 * d_quad * thrust_or_buoyancy)) / (2.0 * d_quad)


def solve_roll_dynamics(K_phi, I_tot, d_lin, d_quad, p_peak=0.20):
    omega_n = math.sqrt(K_phi / I_tot)
    zeta_lin = d_lin / (2.0 * I_tot * omega_n)
    zeta_eff = zeta_lin + (d_quad * p_peak) / (2.0 * I_tot * omega_n)
    return omega_n, zeta_lin, zeta_eff


# Sensitivity sweep: +/- 20%
variations = np.linspace(0.8, 1.2, 21)

heave_sens = []
surge_sens = []
roll_sens = []

# Heave variations
for v in variations:
    # Var Delta_B
    w_term_B = solve_terminal_vel(Delta_B_nom * v, D_lin_w_nom, D_quad_w_nom)
    # Var D_lin
    w_term_dlin = solve_terminal_vel(Delta_B_nom, D_lin_w_nom * v, D_quad_w_nom)
    # Var D_quad
    w_term_dquad = solve_terminal_vel(Delta_B_nom, D_lin_w_nom, D_quad_w_nom * v)

    heave_sens.append({
        'factor': v,
        'percent_change': (v - 1.0) * 100.0,
        'w_term_B': w_term_B,
        'w_term_dlin': w_term_dlin,
        'w_term_dquad': w_term_dquad
    })

# Surge variations
for v in variations:
    u_ss_thrust = solve_terminal_vel(X_thrust_nom * v, D_lin_u_nom, D_quad_u_nom)
    u_ss_dlin = solve_terminal_vel(X_thrust_nom, D_lin_u_nom * v, D_quad_u_nom)
    u_ss_dquad = solve_terminal_vel(X_thrust_nom, D_lin_u_nom, D_quad_u_nom * v)

    surge_sens.append({
        'factor': v,
        'percent_change': (v - 1.0) * 100.0,
        'u_ss_thrust': u_ss_thrust,
        'u_ss_dlin': u_ss_dlin,
        'u_ss_dquad': u_ss_dquad
    })

# Roll variations
for v in variations:
    # Var BG (stiffness)
    w_n_BG, z_lin_BG, z_eff_BG = solve_roll_dynamics(K_phi_nom * v, Ixx_tot_nom, D_lin_p_nom, D_quad_p_nom)
    # Var Inertia I_tot
    w_n_I, z_lin_I, z_eff_I = solve_roll_dynamics(K_phi_nom, Ixx_tot_nom * v, D_lin_p_nom, D_quad_p_nom)
    # Var D_lin
    w_n_dl, z_lin_dl, z_eff_dl = solve_roll_dynamics(K_phi_nom, Ixx_tot_nom, D_lin_p_nom * v, D_quad_p_nom)
    # Var D_quad
    w_n_dq, z_lin_dq, z_eff_dq = solve_roll_dynamics(K_phi_nom, Ixx_tot_nom, D_lin_p_nom, D_quad_p_nom * v)

    roll_sens.append({
        'factor': v,
        'percent_change': (v - 1.0) * 100.0,
        'omega_n_BG': w_n_BG,
        'omega_n_I': w_n_I,
        'zeta_lin_dl': z_lin_dl,
        'zeta_eff_dq': z_eff_dq
    })

# Plotting Sensitivity Analysis
fig, axs = plt.subplots(1, 3, figsize=(16, 5))

pct = [r['percent_change'] for r in heave_sens]

# Subplot 1: Heave Terminal Velocity Sensitivity
axs[0].plot(pct, [r['w_term_B'] for r in heave_sens], label=r'Net Buoyancy $(B-W)$', color='#1f77b4', lw=2)
axs[0].plot(pct, [r['w_term_dquad'] for r in heave_sens], label=r'Quad Drag $D_{w|w|}$', color='#d62728', lw=2)
axs[0].plot(pct, [r['w_term_dlin'] for r in heave_sens], label=r'Lin Drag $D_w$', color='#2ca02c', lw=2)
axs[0].set_title('Heave Terminal Velocity Sensitivity', fontweight='bold')
axs[0].set_xlabel('Parameter Variation (%)')
axs[0].set_ylabel(r'$v_{z,terminal}$ (m/s)')
axs[0].grid(True, linestyle='--', alpha=0.6)
axs[0].legend(loc='best')

# Subplot 2: Surge Steady Velocity Sensitivity
axs[1].plot(pct, [r['u_ss_thrust'] for r in surge_sens], label=r'Thrust Force $X_{thrust}$', color='#ff7f0e', lw=2)
axs[1].plot(pct, [r['u_ss_dquad'] for r in surge_sens], label=r'Quad Drag $D_{u|u|}$', color='#d62728', lw=2)
axs[1].plot(pct, [r['u_ss_dlin'] for r in surge_sens], label=r'Lin Drag $D_u$', color='#2ca02c', lw=2)
axs[1].set_title('Surge Steady Velocity Sensitivity', fontweight='bold')
axs[1].set_xlabel('Parameter Variation (%)')
axs[1].set_ylabel(r'$u_{ss}$ (m/s)')
axs[1].grid(True, linestyle='--', alpha=0.6)
axs[1].legend(loc='best')

# Subplot 3: Roll Dynamics Sensitivity
axs[2].plot(pct, [r['omega_n_BG'] for r in roll_sens], label=r'$\omega_n$ vs $K_\phi$ ($\overline{BG}$)', color='#9467bd', lw=2)
axs[2].plot(pct, [r['omega_n_I'] for r in roll_sens], label=r'$\omega_n$ vs Total Inertia $I_{xx,tot}$', color='#8c564b', lw=2)
axs[2].plot(pct, [r['zeta_eff_dq'] for r in roll_sens], label=r'$\zeta_{eff}$ vs Quad Damping $D_{p|p|}$', color='#e377c2', lw=2, linestyle='--')
axs[2].set_title('Roll Stability & Frequency Sensitivity', fontweight='bold')
axs[2].set_xlabel('Parameter Variation (%)')
axs[2].set_ylabel(r'$\omega_n$ (rad/s) / $\zeta_{eff}$')
axs[2].grid(True, linestyle='--', alpha=0.6)
axs[2].legend(loc='best')

fig.suptitle('Figure 9: Parameter Sensitivity Analysis for BlueROV2 Heavy 6-DOF Hydrodynamics', fontsize=14, fontweight='bold')
plt.tight_layout()
fig.savefig(f'{FIG_DIR}/fig9_parameter_sensitivity.png', dpi=300)
plt.close(fig)

print("Figure 9 saved to", f'{FIG_DIR}/fig9_parameter_sensitivity.png')

# Save sensitivity table CSV
with open(f'{OUT_DIR}/parameter_sensitivity_table.csv', 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['parameter_name', 'nominal_value', 'unit', 'variation_range', 'output_metric', 'nominal_metric', 'metric_at_minus_20pct', 'metric_at_plus_20pct', 'normalized_sensitivity_S'])

    # S = (dY / Y_nom) / (dX / X_nom)
    # Heave B-W
    w_nom = heave_sens[10]['w_term_B']
    S_heave_B = ((heave_sens[-1]['w_term_B'] - heave_sens[0]['w_term_B']) / w_nom) / 0.4
    writer.writerow(['Net Buoyancy (B-W)', f'{Delta_B_nom:.4f}', 'N', '[-20%, +20%]', 'Heave Terminal Velocity', f'{w_nom:.4f} m/s', f"{heave_sens[0]['w_term_B']:.4f}", f"{heave_sens[-1]['w_term_B']:.4f}", f'{S_heave_B:+.4f}'])

    # Heave D_quad
    S_heave_dq = ((heave_sens[-1]['w_term_dquad'] - heave_sens[0]['w_term_dquad']) / w_nom) / 0.4
    writer.writerow(['Heave Quad Drag D_w|w|', f'{D_quad_w_nom:.4f}', 'N/(m/s)^2', '[-20%, +20%]', 'Heave Terminal Velocity', f'{w_nom:.4f} m/s', f"{heave_sens[0]['w_term_dquad']:.4f}", f"{heave_sens[-1]['w_term_dquad']:.4f}", f'{S_heave_dq:+.4f}'])

    # Heave D_lin
    S_heave_dl = ((heave_sens[-1]['w_term_dlin'] - heave_sens[0]['w_term_dlin']) / w_nom) / 0.4
    writer.writerow(['Heave Lin Drag D_w', f'{D_lin_w_nom:.4f}', 'N/(m/s)', '[-20%, +20%]', 'Heave Terminal Velocity', f'{w_nom:.4f} m/s', f"{heave_sens[0]['w_term_dlin']:.4f}", f"{heave_sens[-1]['w_term_dlin']:.4f}", f'{S_heave_dl:+.4f}'])

    # Surge Thrust
    u_nom = surge_sens[10]['u_ss_thrust']
    S_surge_T = ((surge_sens[-1]['u_ss_thrust'] - surge_sens[0]['u_ss_thrust']) / u_nom) / 0.4
    writer.writerow(['Surge Thrust X_thrust', f'{X_thrust_nom:.4f}', 'N', '[-20%, +20%]', 'Surge Steady Velocity', f'{u_nom:.4f} m/s', f"{surge_sens[0]['u_ss_thrust']:.4f}", f"{surge_sens[-1]['u_ss_thrust']:.4f}", f'{S_surge_T:+.4f}'])

    # Surge D_quad
    S_surge_dq = ((surge_sens[-1]['u_ss_dquad'] - surge_sens[0]['u_ss_dquad']) / u_nom) / 0.4
    writer.writerow(['Surge Quad Drag D_u|u|', f'{D_quad_u_nom:.4f}', 'N/(m/s)^2', '[-20%, +20%]', 'Surge Steady Velocity', f'{u_nom:.4f} m/s', f"{surge_sens[0]['u_ss_dquad']:.4f}", f"{surge_sens[-1]['u_ss_dquad']:.4f}", f'{S_surge_dq:+.4f}'])

    # Roll Stiffness K_phi
    wn_nom = roll_sens[10]['omega_n_BG']
    S_roll_K = ((roll_sens[-1]['omega_n_BG'] - roll_sens[0]['omega_n_BG']) / wn_nom) / 0.4
    writer.writerow(['Roll Restoring Stiffness K_phi', f'{K_phi_nom:.4f}', 'N.m/rad', '[-20%, +20%]', 'Roll Natural Frequency', f'{wn_nom:.4f} rad/s', f"{roll_sens[0]['omega_n_BG']:.4f}", f"{roll_sens[-1]['omega_n_BG']:.4f}", f'{S_roll_K:+.4f}'])

    # Roll Inertia
    S_roll_I = ((roll_sens[-1]['omega_n_I'] - roll_sens[0]['omega_n_I']) / wn_nom) / 0.4
    writer.writerow(['Total Roll Inertia I_xx,tot', f'{Ixx_tot_nom:.4f}', 'kg.m^2', '[-20%, +20%]', 'Roll Natural Frequency', f'{wn_nom:.4f} rad/s', f"{roll_sens[0]['omega_n_I']:.4f}", f"{roll_sens[-1]['omega_n_I']:.4f}", f'{S_roll_I:+.4f}'])

print("Sensitivity CSV saved successfully.")

