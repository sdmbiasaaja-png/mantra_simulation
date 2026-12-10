#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
PUBLICATION-GRADE BLOCK DIAGRAM GENERATOR (300 DPI, VECTOR-CLEAN MATPLOTLIB)
Proposed Nonlinear Fossen Feedforward (FF) + 18-State LQR-I Control System
for MANTRA BlueROV2 Heavy (6-DOF, 8x T200 Thrusters)
===============================================================================
Mathematical Sign Conventions Verified 100% Against Source Code:
- controllers_6dof_suite.py (compute_tracking_error & ProposedFFLQRIController):
    e         = eta_d - eta                           (+ on eta_d, - on eta)
    e_b       = diag(R^T(Theta), I_3) * e  (~ J^-1 e) (body-frame pose error)
    tilde_nu  = nu_d - nu                             (body velocity error)
    tau_FF    = M*nu_dot_d + C_RB(nu_d)*nu_d + C_A(nu_d)*nu_d + D(nu_d)*nu_d + g(eta_d)
                (blind-current standard: enable_current_feedforward = False)
    Delta_tau = tau_A - tau_cmd                       (reconstructed vs commanded wrench)
    dot(z_I)  = e_b + K_I^-1 * (Delta_tau / T_t)      (back-calculation, T_t = 1.0 s)
    tau_LQRI  = -K_aug * [e_b; z_I; tilde_nu] = K_P*e_b + K_I*z_I + K_D*(nu_d - nu)
    tau_cmd   = tau_FF + tau_LQRI                     (+ on tau_FF, + on tau_LQRI)
- control_allocation.py (ThrusterAllocation):
    f         = T^+ * tau_cmd  in R^8                 (Moore-Penrose pseudoinverse)
    tau_A     = T * f_act      in R^6
- actuator_model.py & fossen_benchmark_plant.py:
    f_act     = LPF_tau_m(clip(f, -40 N, +40 N)), tau_m = 0.05 s
    M*nu_dot + C(nu)*nu + D(nu_r)*nu_r + g(eta) = tau_A + tau_dist
    eta_dot   = J(eta) * nu
===============================================================================
"""

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Circle, FancyArrowPatch, FancyBboxPatch


OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
OUT_PNG = os.path.join(OUT_DIR, "six_ctrl_07_block_diagram_ff_lqri.png")


def draw_box(ax, x, y, w, h, lines, border_color="#1E293B", fill_color="#FFFFFF",
             lw=1.65, rounding=0.65, zorder=4):
    """Draw a crisp academic rectangular block with centered multi-line text."""
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.0,rounding_size={rounding}",
        facecolor=fill_color,
        edgecolor=border_color,
        linewidth=lw,
        zorder=zorder,
    )
    ax.add_patch(patch)

    n = len(lines)
    if n == 1:
        ys = [y + h * 0.50]
    elif n == 2:
        ys = [y + h * 0.67, y + h * 0.31]
    elif n == 3:
        ys = [y + h * 0.77, y + h * 0.48, y + h * 0.20]
    else:
        step = h / (n + 1)
        ys = [y + h - step * (i + 1) for i in range(n)]

    cx = x + w * 0.5
    for (txt, fs, weight, col), py in zip(lines, ys):
        ax.text(
            cx, py, txt,
            ha="center", va="center",
            fontsize=fs, fontweight=weight, color=col,
            family="DejaVu Sans",
            zorder=zorder + 1,
        )
    return patch


def draw_summing_junction(ax, cx, cy, r=1.40, signs=None, zorder=5):
    """
    Draw a Chu-Jou Wu (2018) Fig. 6.4 style circular summing junction.
    Port signs are placed in dedicated non-overlapping quadrants opposite to wire labels.
    """
    circ = Circle(
        (cx, cy), r,
        facecolor="#FFFFFF",
        edgecolor="#0F172A",
        linewidth=1.65,
        zorder=zorder,
    )
    ax.add_patch(circ)

    ax.text(
        cx, cy, "+",
        ha="center", va="center",
        fontsize=11.5, fontweight="bold", color="#334155",
        zorder=zorder + 1,
    )

    if signs:
        offsets = {
            "left":   (-r - 0.85, -1.15),
            "top":    (-1.15,      r + 0.95),
            "bottom": (-1.15,     -r - 1.00),
            "right":  ( r + 0.85, -1.15),
        }
        for side, sym in signs:
            dx, dy = offsets[side]
            col = "#B91C1C" if sym in ("-", "−") else "#0F172A"
            ax.text(
                cx + dx, cy + dy, sym,
                ha="center", va="center",
                fontsize=10.5, fontweight="bold", color=col,
                zorder=zorder + 2,
            )
    return circ


def draw_arrow(ax, x0, y0, x1, y1, color="#0F172A", lw=1.65, ls="-",
               head=True, mut=13.0, zorder=3):
    """Draw a straight segment or single-headed orthogonal arrow."""
    if head:
        arr = FancyArrowPatch(
            (x0, y0), (x1, y1),
            arrowstyle="-|>",
            mutation_scale=mut,
            linewidth=lw,
            linestyle=ls,
            color=color,
            shrinkA=0.0,
            shrinkB=0.0,
            zorder=zorder,
        )
        ax.add_patch(arr)
    else:
        ax.plot(
            [x0, x1], [y0, y1],
            color=color, linewidth=lw, linestyle=ls,
            solid_capstyle="projecting",
            zorder=zorder,
        )


def draw_polyline_arrow(ax, pts, color="#0F172A", lw=1.65, ls="-", mut=13.0, zorder=3):
    """Draw a multi-segment orthogonal path with an arrowhead on the final segment."""
    for i in range(len(pts) - 2):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        ax.plot(
            [x0, x1], [y0, y1],
            color=color, linewidth=lw, linestyle=ls,
            solid_capstyle="round",
            zorder=zorder,
        )
    x_prev, y_prev = pts[-2]
    x_end, y_end = pts[-1]
    draw_arrow(ax, x_prev, y_prev, x_end, y_end, color=color, lw=lw, ls=ls, head=True, mut=mut, zorder=zorder)


def draw_tap_dot(ax, x, y, color="#0F172A", r=0.40, zorder=6):
    """Draw a solid signal branch node dot."""
    dot = Circle((x, y), r, facecolor=color, edgecolor=color, linewidth=0.8, zorder=zorder)
    ax.add_patch(dot)


def add_signal_label(ax, x, y, text, color="#0F172A", fs=9.0, ha="center", va="center",
                     bg_white=False, zorder=7):
    """Add crisp math/signal annotation with optional white pill pad."""
    bbox = (
        dict(boxstyle="round,pad=0.16", facecolor="#FFFFFF", edgecolor="none", alpha=0.95)
        if bg_white else None
    )
    ax.text(
        x, y, text,
        ha=ha, va=va,
        fontsize=fs, color=color,
        family="DejaVu Sans",
        bbox=bbox,
        zorder=zorder,
    )


def generate_block_diagram():
    os.makedirs(OUT_DIR, exist_ok=True)

    # High-legibility 2.48:1 canvas (169 x 68 units, 10 units = 1 inch) on pure #FFFFFF
    fig, ax = plt.subplots(figsize=(16.9, 6.8), dpi=300)
    fig.subplots_adjust(left=0.008, right=0.992, bottom=0.008, top=0.992)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    ax.set_xlim(0.0, 169.0)
    ax.set_ylim(0.0, 68.0)
    ax.set_aspect("equal")
    ax.axis("off")

    # =========================================================================
    # 0. TOP TITLE BANNER (Pure White Background)
    # =========================================================================
    ax.text(
        84.5, 65.2,
        "Proposed Nonlinear Fossen Feedforward (FF) + 18-State LQR-I Control Architecture",
        ha="center", va="center",
        fontsize=13.5, fontweight="bold", color="#0F172A",
        family="DejaVu Sans",
    )
    ax.text(
        84.5, 62.3,
        "MANTRA BlueROV2 Heavy (6-DOF, 8× T200 Thrusters)  •  Blind-Current Benchmark Standard  •  Back-Calculation Anti-Windup",
        ha="center", va="center",
        fontsize=9.2, color="#475569",
        family="DejaVu Sans",
    )

    # =========================================================================
    # 1. TWO DASHED GROUP CONTAINERS (Light-Blue Controller & Light-Green Plant)
    # =========================================================================
    # Left Container: Proposed FF + 18-State LQR-I Control System
    ctrl_box = FancyBboxPatch(
        (16.2, 13.0), 70.6, 46.2,
        boxstyle="round,pad=0.0,rounding_size=1.1",
        facecolor="#EBF5FF",
        edgecolor="#0284C7",
        linewidth=1.9,
        linestyle=(0, (6, 4)),
        zorder=1,
    )
    ax.add_patch(ctrl_box)
    ax.text(
        18.0, 57.0,
        "Proposed FF + 18-State LQR-I Control System",
        ha="left", va="center",
        fontsize=10.0, fontweight="bold", color="#0369A1",
        family="DejaVu Sans",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#FFFFFF", edgecolor="#7DD3FC", linewidth=1.05),
        zorder=6,
    )

    # Right Container: ROV System - BlueROV2 Heavy 6-DOF Plant
    plant_box = FancyBboxPatch(
        (90.4, 13.0), 73.0, 46.2,
        boxstyle="round,pad=0.0,rounding_size=1.1",
        facecolor="#ECFDF3",
        edgecolor="#15803D",
        linewidth=1.9,
        linestyle=(0, (6, 4)),
        zorder=1,
    )
    ax.add_patch(plant_box)
    ax.text(
        92.2, 57.0,
        "ROV System — BlueROV2 Heavy 6-DOF Plant",
        ha="left", va="center",
        fontsize=10.0, fontweight="bold", color="#166534",
        family="DejaVu Sans",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#FFFFFF", edgecolor="#86EFAC", linewidth=1.05),
        zorder=6,
    )

    # Key Y levels
    y_ff   = 49.0   # Upper feedforward / disturbance level
    y_main = 35.4   # Primary forward signal path
    y_aw   = 20.6   # Integral state & anti-windup level
    y_nu   = 8.0    # Inner velocity feedback path (nu)
    y_eta  = 2.8    # Outer pose feedback path (eta)

    r_sj = 1.40

    # =========================================================================
    # 2. REFERENCE GENERATOR (Left of Blue Container)
    # =========================================================================
    draw_box(
        ax, x=0.6, y=y_main - 4.1, w=14.0, h=8.2,
        lines=[
            ("Quintic Smoothstep", 7.9, "bold", "#0F172A"),
            (r"($C^2$ Ref. Trajectory)", 7.5, "normal", "#475569"),
            (r"$\eta_d,\; \dot{\eta}_d,\; \ddot{\eta}_d$", 8.8, "normal", "#0369A1"),
        ],
        border_color="#334155", fill_color="#FFFFFF", lw=1.6,
    )

    # =========================================================================
    # 3. BLOCKS INSIDE CONTROLLER CONTAINER (Light-Blue: x = 16.2 .. 86.8)
    # =========================================================================
    # Summing Junction #1: e = eta_d - eta
    sj1_x = 22.4
    draw_summing_junction(ax, sj1_x, y_main, r=r_sj, signs=[("left", "+"), ("bottom", "−")])

    # Inverse Kinematics J^-1(eta)
    draw_box(
        ax, x=26.8, y=y_main - 3.9, w=13.6, h=7.8,
        lines=[
            ("Inverse Kinematics", 7.8, "bold", "#0F172A"),
            (r"$J^{-1}(\eta)$", 9.0, "normal", "#0369A1"),
            (r"$\mathrm{diag}(R^T(\Theta),\, I_3)$", 7.6, "normal", "#475569"),
        ],
        border_color="#0284C7",
    )

    # Upper Block: Fossen Nonlinear Feedforward (FF)
    draw_box(
        ax, x=27.6, y=y_ff - 3.95, w=35.4, h=7.9,
        lines=[
            ("Fossen Nonlinear Feedforward (FF)", 8.8, "bold", "#0F172A"),
            (r"$\tau_{\mathrm{FF}} = M\dot{\nu}_d + C_{RB}(\nu_d)\nu_d + C_A(\nu_d)\nu_d + D(\nu_d)\nu_d + g(\eta_d)$", 8.0, "normal", "#0369A1"),
            ("(Calm-Water Inverse Dynamics — Blind Current Standard)", 7.3, "normal", "#475569"),
        ],
        border_color="#0284C7", lw=1.65,
    )

    # 18-State LQR-I Controller (CARE)
    draw_box(
        ax, x=45.0, y=y_main - 4.2, w=18.8, h=8.4,
        lines=[
            ("18-State LQR-I Controller", 8.2, "bold", "#0F172A"),
            ("(Normalized CARE)", 7.7, "bold", "#0369A1"),
            (r"$\tau_{\mathrm{LQRI}} = K_P e_b + K_I z_I + K_D(\nu_d - \nu)$", 7.8, "normal", "#0F172A"),
        ],
        border_color="#0284C7", lw=1.65,
    )

    # Integral State z_I
    draw_box(
        ax, x=43.4, y=y_aw - 3.85, w=13.2, h=7.7,
        lines=[
            ("Integral State", 8.3, "bold", "#0F172A"),
            (r"$z_I = \int \dot{z}_I\,dt$", 8.8, "normal", "#0369A1"),
            (r"$\dot{z}_I = e_b + K_I^{-1}\Delta\tau / T_t$", 7.4, "normal", "#475569"),
        ],
        border_color="#0284C7",
    )

    # Active Anti-Windup (Back-Calculation, T_t = 1.0 s)
    draw_box(
        ax, x=67.6, y=y_aw - 3.85, w=17.8, h=7.7,
        lines=[
            ("Active Anti-Windup", 8.3, "bold", "#92400E"),
            (r"(Back-Calc, $T_t = 1.0\;\mathrm{s}$)", 7.6, "normal", "#B45309"),
            (r"$u_{\mathrm{aw}} = +K_I^{-1}(\Delta\tau / T_t)$", 7.8, "normal", "#0F172A"),
        ],
        border_color="#D97706", lw=1.65,
    )

    # Summing Junction #2: tau_cmd = tau_FF + tau_LQRI
    sj2_x = 69.0
    draw_summing_junction(ax, sj2_x, y_main, r=r_sj, signs=[("top", "+"), ("left", "+")])

    # Control Allocation: f = T^+ tau_cmd
    draw_box(
        ax, x=73.2, y=y_main - 3.9, w=12.4, h=7.8,
        lines=[
            ("Control Allocation", 7.8, "bold", "#0F172A"),
            (r"$f = T^{+}\tau_{\mathrm{cmd}}$", 8.8, "normal", "#0369A1"),
            (r"$T^{+} = T^T(TT^T)^{-1}$", 7.3, "normal", "#475569"),
        ],
        border_color="#0284C7",
    )

    # =========================================================================
    # 4. BLOCKS INSIDE PLANT CONTAINER (Light-Green: x = 90.4 .. 163.4)
    # =========================================================================
    # Thruster System (8x T200, +-40 N, tau_m)
    draw_box(
        ax, x=91.8, y=y_main - 3.9, w=16.4, h=7.8,
        lines=[
            ("Thruster System", 8.3, "bold", "#0F172A"),
            (r"8× T200 ($\pm 40\;\mathrm{N},\;\tau_m=0.05\;\mathrm{s}$)", 7.0, "normal", "#166534"),
            (r"$\tau_A = T\,f_{\mathrm{act}}$", 8.6, "normal", "#15803D"),
        ],
        border_color="#15803D",
    )

    # Summing Junction #3: tau = tau_A + tau_dist
    sj3_x = 112.8
    draw_summing_junction(ax, sj3_x, y_main, r=r_sj, signs=[("left", "+"), ("top", "+")])

    # Disturbance Block (Arus Pantai Sadeng) above SJ3
    draw_box(
        ax, x=sj3_x - 7.2, y=y_ff - 3.4, w=14.4, h=6.8,
        lines=[
            (r"Disturbance ($\tau_{\mathrm{dist}}$)", 8.2, "bold", "#991B1B"),
            ("Arus Pantai Sadeng", 7.7, "normal", "#B91C1C"),
        ],
        border_color="#DC2626", lw=1.6,
    )

    # Kinetics (6-DOF Fossen Dynamics)
    draw_box(
        ax, x=117.4, y=y_main - 4.2, w=17.6, h=8.4,
        lines=[
            ("Kinetics (6-DOF Fossen)", 7.9, "bold", "#0F172A"),
            (r"$M\dot{\nu} + C(\nu)\nu + D(\nu_r)\nu_r$", 7.9, "normal", "#166534"),
            (r"$+\, g(\eta) = \tau$", 8.1, "normal", "#166534"),
        ],
        border_color="#15803D", lw=1.65,
    )

    # Integrator #1: nu_dot -> nu
    draw_box(
        ax, x=138.2, y=y_main - 2.8, w=3.8, h=5.6,
        lines=[(r"$\int$", 16.5, "bold", "#0F172A")],
        border_color="#15803D", rounding=0.45,
    )

    # Kinematics J(eta)
    draw_box(
        ax, x=146.0, y=y_main - 3.9, w=9.8, h=7.8,
        lines=[
            ("Kinematics", 8.2, "bold", "#0F172A"),
            (r"$J(\eta)$", 8.8, "normal", "#166534"),
            (r"$\dot{\eta} = J(\eta)\,\nu$", 7.6, "normal", "#475569"),
        ],
        border_color="#15803D",
    )

    # Integrator #2: eta_dot -> eta
    draw_box(
        ax, x=158.6, y=y_main - 2.8, w=3.8, h=5.6,
        lines=[(r"$\int$", 16.5, "bold", "#0F172A")],
        border_color="#15803D", rounding=0.45,
    )

    # =========================================================================
    # 5. FORWARD & INTERNAL SIGNAL ARROWS + LABELS
    # =========================================================================
    # Ref -> Branch node B_ref -> SJ1 & FF
    b_ref_x = 18.0
    draw_arrow(ax, 14.6, y_main, sj1_x - r_sj, y_main, color="#0F172A")
    draw_tap_dot(ax, b_ref_x, y_main, color="#0F172A")
    add_signal_label(ax, 19.6, y_main + 1.55, r"$\eta_d$", color="#0369A1", fs=9.1)

    # Branch (a) up to Fossen Nonlinear Feedforward
    draw_polyline_arrow(
        ax,
        [(b_ref_x, y_main), (b_ref_x, y_ff), (27.6, y_ff)],
        color="#0284C7", lw=1.6,
    )
    add_signal_label(
        ax, 22.7, y_ff + 1.65,
        r"$\eta_d,\; \dot{\eta}_d,\; \ddot{\eta}_d$",
        color="#0369A1", fs=8.6,
    )

    # SJ1 -> Inverse Kinematics (e)
    draw_arrow(ax, sj1_x + r_sj, y_main, 26.8, y_main, color="#0F172A")
    add_signal_label(ax, 25.3, y_main + 1.55, r"$e$", color="#0F172A", fs=9.3)

    # Inverse Kinematics -> Branch node B_eb -> LQR-I & Integral State
    b_eb_x = 42.2
    draw_arrow(ax, 40.4, y_main, 45.0, y_main, color="#0F172A")
    draw_tap_dot(ax, b_eb_x, y_main, color="#0F172A")
    add_signal_label(ax, 41.3, y_main + 1.55, r"$e_b$", color="#0369A1", fs=9.1)

    # Branch down from B_eb into Integral State
    draw_polyline_arrow(
        ax,
        [(b_eb_x, y_main), (b_eb_x, y_aw), (43.4, y_aw)],
        color="#0284C7", lw=1.6,
    )
    add_signal_label(ax, b_eb_x - 1.25, 28.0, r"$e_b$", color="#0369A1", fs=8.8)

    # Integral State -> LQR-I (z_I)
    z_rise_x = 50.0
    draw_arrow(ax, z_rise_x, y_aw + 3.85, z_rise_x, y_main - 4.2, color="#0284C7", lw=1.6)
    add_signal_label(ax, z_rise_x - 1.35, 27.8, r"$z_I$", color="#0369A1", fs=9.1)

    # FF -> SJ2 (tau_FF)
    draw_polyline_arrow(
        ax,
        [(63.0, y_ff), (sj2_x, y_ff), (sj2_x, y_main + r_sj)],
        color="#0284C7", lw=1.6,
    )
    add_signal_label(ax, sj2_x + 1.95, 42.5, r"$\tau_{\mathrm{FF}}$", color="#0369A1", fs=9.3)

    # LQR-I -> SJ2 (tau_LQRI)
    draw_arrow(ax, 63.8, y_main, sj2_x - r_sj, y_main, color="#0F172A")
    add_signal_label(ax, 65.7, y_main + 1.65, r"$\tau_{\mathrm{LQRI}}$", color="#0369A1", fs=8.7)

    # SJ2 -> Control Allocation (tau_cmd)
    draw_arrow(ax, sj2_x + r_sj, y_main, 73.2, y_main, color="#0F172A")
    add_signal_label(ax, 71.8, y_main + 1.60, r"$\tau_{\mathrm{cmd}}$", color="#0F172A", fs=8.8)

    # Control Allocation -> Thruster System (f)
    draw_arrow(ax, 85.6, y_main, 91.8, y_main, color="#0F172A", lw=1.65)
    add_signal_label(ax, 88.65, y_main + 1.65, r"$f \in \mathbb{R}^8$", color="#0F172A", fs=8.8, bg_white=True)

    # Dashed Saturation Info: Thruster System -> Active Anti-Windup
    thr_tap_x = 100.0
    draw_polyline_arrow(
        ax,
        [(thr_tap_x, y_main - 3.9), (thr_tap_x, y_aw), (85.4, y_aw)],
        color="#D97706", lw=1.6, ls=(0, (4.8, 3.2)),
    )
    add_signal_label(
        ax, 95.3, y_aw + 1.75,
        r"$\Delta\tau = \tau_A - \tau_{\mathrm{cmd}}$",
        color="#B45309", fs=8.3, bg_white=True,
    )

    # Anti-Windup Correction -> Directly into Integral State (NOT output junction!)
    draw_arrow(ax, 67.6, y_aw, 56.6, y_aw, color="#D97706", lw=1.65)
    add_signal_label(
        ax, 64.1, y_aw - 2.25,
        r"$+\frac{1}{T_t}K_I^{-1}\Delta\tau$",
        color="#B45309", fs=8.2,
    )

    # Thruster System -> SJ3 (tau_A)
    draw_arrow(ax, 108.2, y_main, sj3_x - r_sj, y_main, color="#0F172A")
    add_signal_label(ax, 109.8, y_main + 1.55, r"$\tau_A$", color="#166534", fs=9.1)

    # Disturbance -> SJ3 (tau_dist)
    draw_arrow(ax, sj3_x, y_ff - 3.4, sj3_x, y_main + r_sj, color="#DC2626", lw=1.6)
    add_signal_label(ax, sj3_x + 2.0, 41.8, r"$\tau_{\mathrm{dist}}$", color="#B91C1C", fs=9.1)

    # SJ3 -> Kinetics (tau)
    draw_arrow(ax, sj3_x + r_sj, y_main, 117.4, y_main, color="#0F172A")
    add_signal_label(ax, 115.7, y_main + 1.55, r"$\tau$", color="#0F172A", fs=9.2)

    # Kinetics -> Integrator #1 (nu_dot)
    draw_arrow(ax, 135.0, y_main, 138.2, y_main, color="#0F172A")
    add_signal_label(ax, 136.6, y_main + 1.60, r"$\dot{\nu}$", color="#166534", fs=9.3)

    # Integrator #1 -> Kinematics (nu) + Tap B_nu
    b_nu_x = 143.9
    draw_arrow(ax, 142.0, y_main, 146.0, y_main, color="#0F172A")
    draw_tap_dot(ax, b_nu_x, y_main, color="#0F172A")
    add_signal_label(ax, 143.9, y_main + 1.65, r"$\nu$", color="#166534", fs=9.4)

    # Kinematics -> Integrator #2 (eta_dot)
    draw_arrow(ax, 155.8, y_main, 158.6, y_main, color="#0F172A")
    add_signal_label(ax, 157.2, y_main + 1.60, r"$\dot{\eta}$", color="#166534", fs=9.3)

    # Integrator #2 -> Output Pose (eta) + Tap B_eta
    b_eta_x = 165.4
    draw_arrow(ax, 162.4, y_main, 168.4, y_main, color="#0F172A", lw=1.65)
    draw_tap_dot(ax, b_eta_x, y_main, color="#0F172A")
    add_signal_label(ax, 166.9, y_main + 1.65, r"$\eta$", color="#0F172A", fs=10.0)

    # =========================================================================
    # 6. TWO BOTTOM FEEDBACK PATHS (with Clean Line-Jump Bridge on nu)
    # =========================================================================
    # Path 1 (Inner Bottom): Body Velocity nu -> 18-State LQR-I Controller
    # Crosses horizontal anti-windup arrow (67.6 -> 56.6, y = y_aw = 20.6) at x = 60.0
    nu_rise_x = 60.0
    r_bridge = 0.90

    ax.plot(
        [b_nu_x, b_nu_x, nu_rise_x, nu_rise_x],
        [y_main, y_nu, y_nu, y_aw - r_bridge],
        color="#0F766E", linewidth=1.65, solid_capstyle="round", zorder=3,
    )
    bridge = Arc(
        (nu_rise_x, y_aw),
        width=2.0 * r_bridge,
        height=2.0 * r_bridge,
        angle=0.0,
        theta1=90.0,
        theta2=270.0,
        color="#0F766E",
        linewidth=1.65,
        zorder=5,
    )
    ax.add_patch(bridge)
    draw_arrow(ax, nu_rise_x, y_aw + r_bridge, nu_rise_x, y_main - 4.2, color="#0F766E", lw=1.65, zorder=4)
    add_signal_label(ax, nu_rise_x - 1.30, 27.8, r"$\nu$", color="#0F766E", fs=9.1)
    add_signal_label(
        ax, 102.0, y_nu + 1.55,
        r"Body-Frame Velocity Feedback  $\nu = [u,\, v,\, w,\, p,\, q,\, r]^T$",
        color="#0F766E", fs=8.7,
    )

    # Path 2 (Outer Bottom): Pose eta -> Minus (-) Port of Summing Junction #1
    draw_polyline_arrow(
        ax,
        [(b_eta_x, y_main), (b_eta_x, y_eta), (sj1_x, y_eta), (sj1_x, y_main - r_sj)],
        color="#1E293B", lw=1.65,
    )
    add_signal_label(ax, sj1_x + 1.45, 18.0, r"$\eta$", color="#1E293B", fs=9.1)
    add_signal_label(
        ax, 94.0, y_eta + 1.55,
        r"NED Position & Euler Attitude Feedback  $\eta = [x,\, y,\, z,\, \phi,\, \theta,\, \psi]^T$",
        color="#1E293B", fs=8.7,
    )

    plt.savefig(OUT_PNG, dpi=300, facecolor="#FFFFFF", bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    print(f"[OK] Saved 300-DPI block diagram: {OUT_PNG}")


if __name__ == "__main__":
    generate_block_diagram()
