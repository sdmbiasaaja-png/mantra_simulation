#!/usr/bin/env python3
"""
Plotting Script for 8-Thruster Runtime Experiments
Generates high-resolution figures for report
"""

import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

import os
_AUDIT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CSV_PATH = os.path.join(_AUDIT_DIR, 'thruster_runtime_results.csv')
FIG_DIR = os.path.join(_AUDIT_DIR, 'figures')

data = []
with open(CSV_PATH) as f:
    reader = csv.DictReader(f)
    for row in reader:
        data.append({k: float(v) if k != 'phase' else v for k, v in row.items()})

t_sim = np.array([r['t_sim'] for r in data])
t_rel = t_sim - t_sim[0]

u = np.array([r['u_frd'] for r in data])
v = np.array([r['v_frd'] for r in data])
w = np.array([r['w_frd'] for r in data])
p = np.array([r['p_frd'] for r in data])
q = np.array([r['q_frd'] for r in data])
r = np.array([r['r_frd'] for r in data])

t1 = np.array([r['cmd_T1'] for r in data])
t2 = np.array([r['cmd_T2'] for r in data])
t3 = np.array([r['cmd_T3'] for r in data])
t4 = np.array([r['cmd_T4'] for r in data])
t5 = np.array([r['cmd_T5'] for r in data])
t6 = np.array([r['cmd_T6'] for r in data])
t7 = np.array([r['cmd_T7'] for r in data])
t8 = np.array([r['cmd_T8'] for r in data])

# Style settings
plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
plt.rcParams['font.sans-serif'] = 'DejaVu Sans'
plt.rcParams['font.size'] = 10

# Figure 1: 8 Thruster Step Actuation Commands
fig, axs = plt.subplots(4, 2, figsize=(14, 10), sharex=True)
thruster_data = [t1, t2, t3, t4, t5, t6, t7, t8]
colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b', '#e377c2', '#7f7f7f']
labels = ['T1 (Fwd-R 45°)', 'T2 (Fwd-L 45°)', 'T3 (Aft-R 45°)', 'T4 (Aft-L 45°)',
          'T5 (Fwd-R Vert)', 'T6 (Fwd-L Vert)', 'T7 (Aft-R Vert)', 'T8 (Aft-L Vert)']

for i in range(8):
    ax = axs[i // 2, i % 2]
    ax.plot(t_rel, thruster_data[i], color=colors[i], lw=1.5, label=labels[i])
    ax.set_ylabel('Thrust (N)')
    ax.grid(True, linestyle='--', alpha=0.6)
    ax.legend(loc='upper right', frameon=True)
    ax.set_ylim(-4, 6)

axs[3, 0].set_xlabel('Time (s)')
axs[3, 1].set_xlabel('Time (s)')
fig.suptitle('Figure 6: 8-Thruster Actuation Command Sequence in Gazebo Sim', fontsize=14, fontweight='bold')
plt.tight_layout()
fig.savefig(f'{FIG_DIR}/fig6_thruster_commands.png', dpi=300)
plt.close(fig)

# Figure 2: Linear and Angular Velocity Responses during Thruster Actuation
fig, axs = plt.subplots(2, 1, figsize=(14, 8), sharex=True)

axs[0].plot(t_rel, u, label='u (Surge, m/s)', color='#d62728', lw=1.5)
axs[0].plot(t_rel, v, label='v (Sway, m/s)', color='#2ca02c', lw=1.5)
axs[0].plot(t_rel, w, label='w (Heave, m/s)', color='#1f77b4', lw=1.5)
axs[0].set_ylabel('Linear Velocity (m/s)')
axs[0].set_title('Body Linear Velocities (FRD Frame)', fontweight='bold')
axs[0].grid(True, linestyle='--', alpha=0.6)
axs[0].legend(loc='upper right')

axs[1].plot(t_rel, np.rad2deg(p), label='p (Roll rate, deg/s)', color='#9467bd', lw=1.5)
axs[1].plot(t_rel, np.rad2deg(q), label='q (Pitch rate, deg/s)', color='#ff7f0e', lw=1.5)
axs[1].plot(t_rel, np.rad2deg(r), label='r (Yaw rate, deg/s)', color='#8c564b', lw=1.5)
axs[1].set_ylabel('Angular Velocity (deg/s)')
axs[1].set_xlabel('Time (s)')
axs[1].set_title('Body Angular Velocities (FRD Frame)', fontweight='bold')
axs[1].grid(True, linestyle='--', alpha=0.6)
axs[1].legend(loc='upper right')

fig.suptitle('Figure 7: 6-DOF Body Velocity Responses Under Individual and Combined Thruster Allocation', fontsize=14, fontweight='bold')
plt.tight_layout()
fig.savefig(f'{FIG_DIR}/fig7_thruster_velocity_responses.png', dpi=300)
plt.close(fig)

# Figure 3: Combined Decoupled Tests Comparison
# Filter for combined tests
combined_phases = [
    ('COMBINED_SURGE_POS_10N', 'Surge +10N'),
    ('COMBINED_SWAY_POS_10N', 'Sway +10N'),
    ('COMBINED_HEAVE_DOWN_10N', 'Heave Down +10N'),
    ('COMBINED_YAW_POS_1NM', 'Yaw +1Nm')
]

fig, axs = plt.subplots(2, 2, figsize=(12, 8))
axs = axs.flatten()

for idx, (p_name, title) in enumerate(combined_phases):
    pts = [r for r in data if r['phase'] == p_name]
    if pts:
        t_sub = np.array([pt['t_sim'] for pt in pts]) - pts[0]['t_sim']
        u_sub = np.array([pt['u_frd'] for pt in pts]) - pts[0]['u_frd']
        v_sub = np.array([pt['v_frd'] for pt in pts]) - pts[0]['v_frd']
        w_sub = np.array([pt['w_frd'] for pt in pts]) - pts[0]['w_frd']
        r_sub = np.rad2deg(np.array([pt['r_frd'] for pt in pts]) - pts[0]['r_frd'])

        ax = axs[idx]
        ax.plot(t_sub, u_sub, label=r'$\Delta u$ (Surge, m/s)', color='#d62728', lw=1.8)
        ax.plot(t_sub, v_sub, label=r'$\Delta v$ (Sway, m/s)', color='#2ca02c', lw=1.8)
        ax.plot(t_sub, w_sub, label=r'$\Delta w$ (Heave, m/s)', color='#1f77b4', lw=1.8)
        ax.plot(t_sub, r_sub / 10.0, label=r'$\Delta r / 10$ (Yaw, deg/s/10)', color='#8c564b', lw=1.8, linestyle='--')
        ax.set_title(f'Test: {title}', fontweight='bold')
        ax.set_xlabel('Time (s)')
        ax.set_ylabel('Velocity Delta')
        ax.grid(True, linestyle='--', alpha=0.6)
        ax.legend(loc='best', fontsize=8)

fig.suptitle('Figure 8: Decoupled Multi-DOF Dynamic Responses (Verifying $T_{6 \\times 8}$ Allocation)', fontsize=14, fontweight='bold')
plt.tight_layout()
fig.savefig(f'{FIG_DIR}/fig8_combined_decoupling.png', dpi=300)
plt.close(fig)

print('Figures generated successfully in', FIG_DIR)

