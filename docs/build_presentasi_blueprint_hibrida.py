#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator Slide Presentasi Gaya "Engineering Blueprint Infographic" (NotebookLM Hybrid ROV Style)
100% mengadopsi bahasa desain visual PDF contoh pengguna ("PLATFORM ROV/AUV MODULAR HIBRIDA"):
  - Kanvas Kertas Blueprint CAD Terang (#F3F6FA + grid halus + crosshair + dimensi teknis)
  - Kanvas Subsea Blueprint Gelap (#071D36 + grid sian bercahaya) untuk slide sorotan utama
  - Pita Judul Navy Miring/Chamfered (bukan bar PPT kuliah/dosen!)
  - Tipografi Tegas Ubuntu Condensed Bold + Ubuntu Regular
  - Ikon Vektor Teknis Garis Putih, Kartu Angka Besar, Matriks Diagnostik Bar Kapsul,
    Corong Seleksi 5-Gerbang, dan Strip Eksekutif Bercahaya Sian.

Cakupan 12 Slide Lengkap (Tahap 1–3 Rekap -> Tahap 4 -> 5A -> 5B -> 6 -> 7A -> 7B -> 7C SIL -> Pareto -> 5 Pilar -> Transisi Kolam).
Seluruh angka 100% sinkron dengan berkas resmi di:
  docs/materi_presentasi/
"""

import math
import os
import shutil
import subprocess
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle, Wedge
from PIL import Image

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FIG_DIR = os.path.join(WS_DIR, "control_benchmarks", "figures")
REPORTS_DIR = os.path.join(WS_DIR, "reports")
BERKAS_DIR = os.path.join(WS_DIR, "docs", "materi_presentasi")
BUKTI_DIR = os.path.join(BERKAS_DIR, "presentasi tahap 4-7", "bukti dan grafik")
ASSET_DIR = "/tmp/blueprint_deck_assets"

OUT_PPTX = os.path.join(BERKAS_DIR, "PRESENTASI_INTI_TAHAP4_7_MANTRA_ROV.pptx")
OUT_PDF = os.path.join(BERKAS_DIR, "PRESENTASI_INTI_TAHAP4_7_MANTRA_ROV.pdf")

FONT_COND = "Ubuntu Condensed"
FONT_BODY = "Ubuntu"

# Blueprint Palette (matched to PLATFORM ROV/AUV MODULAR HIBRIDA)
C_NAVY_BANNER = RGBColor(12, 35, 64)     # #0C2340
C_NAVY_DEEP = RGBColor(7, 29, 54)        # #071D36
C_NAVY_CARD = RGBColor(13, 43, 77)       # #0D2B4D
C_BLUE_ICON = RGBColor(2, 106, 167)      # #026AA7
C_BLUE_HERO = RGBColor(0, 114, 188)      # #0072BC
C_CYAN_GLOW = RGBColor(0, 194, 255)      # #00C2FF
C_CYAN_TINT = RGBColor(224, 245, 254)    # #E0F5FE
C_TEAL_SOFT = RGBColor(218, 243, 240)    # #DAF3F0
C_TEAL_LINE = RGBColor(45, 149, 150)     # #2D9596

C_EMERALD = RGBColor(5, 150, 105)        # #059669
C_EMERALD_TINT = RGBColor(220, 252, 231) # #DCFCE7
C_AMBER = RGBColor(217, 119, 6)          # #D97706
C_AMBER_TINT = RGBColor(254, 243, 199)   # #FEF3C7
C_CRIMSON = RGBColor(200, 30, 30)        # #C81E1E
C_CRIMSON_DARK = RGBColor(69, 18, 28)    # #45121C
C_CRIMSON_TINT = RGBColor(254, 226, 226) # #FEE2E2

C_WHITE = RGBColor(255, 255, 255)
C_CARD_OFFWHITE = RGBColor(250, 252, 255)
C_SLATE_INK = RGBColor(15, 23, 42)       # #0F172A
C_SLATE_SUB = RGBColor(71, 85, 105)      # #475569
C_SLATE_MUTED = RGBColor(100, 116, 139)  # #64748B
C_BORDER_CAD = RGBColor(176, 196, 216)   # #B0C4D8
C_PILL_EMPTY = RGBColor(219, 228, 238)   # #DBE4EE


# =============================================================================
# 1. GENERATE BESPOKE BLUEPRINT BACKGROUNDS, VECTOR ICONS & VISUALS
# =============================================================================
def generate_blueprint_assets():
    os.makedirs(ASSET_DIR, exist_ok=True)

    # A. Light CAD Blueprint Sheet Background (13.333 x 7.5 in)
    bg_light = os.path.join(ASSET_DIR, "bg_light_blueprint.png")
    fig, ax = plt.subplots(figsize=(13.333, 7.5), dpi=220)
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, 13.333)
    ax.set_ylim(0, 7.5)
    ax.axis("off")
    fig.patch.set_facecolor("#F3F6FA")
    ax.set_facecolor("#F3F6FA")

    for gx in np.arange(0, 13.4, 0.25):
        ax.axvline(gx, color="#E4ECF4", lw=0.45, zorder=1)
    for gy in np.arange(0, 7.6, 0.25):
        ax.axhline(gy, color="#E4ECF4", lw=0.45, zorder=1)
    for gx in np.arange(0, 13.4, 1.0):
        ax.axvline(gx, color="#D5E2EE", lw=0.75, zorder=2)
    for gy in np.arange(0, 7.6, 1.0):
        ax.axhline(gy, color="#D5E2EE", lw=0.75, zorder=2)

    frame = Rectangle((0.20, 0.18), 12.933, 7.14, fill=False, edgecolor="#B8C9DA", lw=1.1, zorder=3)
    ax.add_patch(frame)
    for cx, cy in [(0.20, 0.18), (13.133, 0.18), (0.20, 7.32), (13.133, 7.32)]:
        ax.plot([cx - 0.08, cx + 0.08], [cy, cy], color="#7C96B0", lw=1.0, zorder=4)
        ax.plot([cx, cx], [cy - 0.08, cy + 0.08], color="#7C96B0", lw=1.0, zorder=4)

    ax.add_patch(Circle((11.9, 6.2), 0.72, fill=False, edgecolor="#DCE6F0", lw=1.0, ls="--", zorder=2))
    ax.add_patch(Circle((11.9, 6.2), 0.42, fill=False, edgecolor="#DCE6F0", lw=0.9, zorder=2))
    ax.plot([10.8, 12.95], [6.2, 6.2], color="#DCE6F0", lw=0.8, zorder=2)
    ax.plot([11.9, 11.9], [5.2, 7.15], color="#DCE6F0", lw=0.8, zorder=2)

    fig.savefig(bg_light, dpi=220, facecolor="#F3F6FA")
    plt.close(fig)

    # B. Dark Subsea Blueprint Sheet Background
    bg_dark = os.path.join(ASSET_DIR, "bg_dark_blueprint.png")
    fig, ax = plt.subplots(figsize=(13.333, 7.5), dpi=220)
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, 13.333)
    ax.set_ylim(0, 7.5)
    ax.axis("off")
    fig.patch.set_facecolor("#071D36")
    ax.set_facecolor("#071D36")

    for gx in np.arange(0, 13.4, 0.25):
        ax.axvline(gx, color="#0D2B4D", lw=0.5, zorder=1)
    for gy in np.arange(0, 7.6, 0.25):
        ax.axhline(gy, color="#0D2B4D", lw=0.5, zorder=1)
    for gx in np.arange(0, 13.4, 1.0):
        ax.axvline(gx, color="#133B66", lw=0.85, zorder=2)
    for gy in np.arange(0, 7.6, 1.0):
        ax.axhline(gy, color="#133B66", lw=0.85, zorder=2)

    frame_d = Rectangle((0.20, 0.18), 12.933, 7.14, fill=False, edgecolor="#1E568C", lw=1.2, zorder=3)
    ax.add_patch(frame_d)
    fig.savefig(bg_dark, dpi=220, facecolor="#071D36")
    plt.close(fig)

    # C. Slide 1 Split Cover Visual (Left White + Right Deep Subsea ROV HUD & Modular Matrix)
    cover_bg = os.path.join(ASSET_DIR, "slide1_cover_art.png")
    fig, ax = plt.subplots(figsize=(13.333, 7.5), dpi=240)
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, 13.333)
    ax.set_ylim(0, 7.5)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    for gx in np.linspace(0.45, 6.45, 25):
        ax.plot([gx, gx], [0.35, 2.05], color="#EDF2F7", lw=0.5, zorder=1)
    for gy in np.linspace(0.35, 2.05, 8):
        ax.plot([0.45, 6.45], [gy, gy], color="#EDF2F7", lw=0.5, zorder=1)

    rx, ry = 4.90, 1.20
    ax.add_patch(FancyBboxPatch((rx - 1.05, ry - 0.58), 2.10, 1.16, boxstyle="round,pad=0.06,rounding_size=0.18",
                                fill=False, edgecolor="#475569", lw=1.4, zorder=3))
    ax.add_patch(FancyBboxPatch((rx - 0.55, ry - 0.26), 1.10, 0.52, boxstyle="round,pad=0.02,rounding_size=0.12",
                                facecolor="#E0F2FE", edgecolor="#026AA7", lw=1.2, zorder=4))
    for dx, dy in [(-0.78, 0.40), (0.78, 0.40), (-0.78, -0.40), (0.78, -0.40)]:
        ax.add_patch(Circle((rx + dx, ry + dy), 0.14, facecolor="#F8FAFC", edgecolor="#0C2340", lw=1.2, zorder=5))
        ax.plot([rx + dx - 0.08, rx + dx + 0.08], [ry + dy - 0.08, ry + dy + 0.08], color="#0284C7", lw=1.2, zorder=6)
    for dx, dy in [(-0.42, 0.44), (0.42, 0.44), (-0.42, -0.44), (0.42, -0.44)]:
        ax.add_patch(Circle((rx + dx, ry + dy), 0.10, facecolor="#DCFCE7", edgecolor="#059669", lw=1.1, zorder=5))
    ax.text(rx, 0.42, "CAD TOP-VIEW: 8× T200 VECTORED 6-DOF", ha="center", va="center",
            fontsize=7.2, fontweight="bold", color="#475569", family="DejaVu Sans")

    ax.add_patch(Rectangle((6.85, 0.0), 6.483, 7.5, facecolor="#061A30", edgecolor="none", zorder=2))
    for i in range(18):
        poly = Polygon([
            (7.5 + i * 0.32, 7.5),
            (7.9 + i * 0.32, 7.5),
            (6.9 + i * 0.42, 2.4),
            (6.7 + i * 0.42, 2.4),
        ], closed=True, facecolor="#0E3A66", alpha=0.14, edgecolor="none", zorder=3)
        ax.add_patch(poly)

    cx, cy = 10.10, 4.55
    for rad, alp, ls in [(2.15, 0.35, "--"), (1.65, 0.55, "-"), (1.15, 0.35, ":")]:
        el = matplotlib.patches.Ellipse((cx, cy - 0.55), rad * 2.1, rad * 0.72,
                                        fill=False, edgecolor="#00C2FF", lw=1.1, ls=ls, alpha=alp, zorder=4)
        ax.add_patch(el)
    for gx in np.linspace(7.2, 12.9, 13):
        ax.plot([gx, gx], [2.2, 7.2], color="#0E345A", lw=0.55, alpha=0.6, zorder=3)
    for gy in np.linspace(2.2, 7.2, 11):
        ax.plot([7.2, 12.9], [gy, gy], color="#0E345A", lw=0.55, alpha=0.6, zorder=3)

    hull = FancyBboxPatch((cx - 1.15, cy - 0.38), 2.30, 0.82, boxstyle="round,pad=0.05,rounding_size=0.25",
                          facecolor="#0284C7", edgecolor="#7DD3FC", lw=2.0, zorder=6)
    ax.add_patch(hull)
    dome = Circle((cx + 0.92, cy + 0.03), 0.34, facecolor="#0C2340", edgecolor="#00C2FF", lw=2.0, zorder=7)
    ax.add_patch(dome)
    frame_skid = FancyBboxPatch((cx - 1.22, cy - 0.62), 2.44, 0.24, boxstyle="round,pad=0.02,rounding_size=0.08",
                                facecolor="#1E293B", edgecolor="#94A3B8", lw=1.3, zorder=5)
    ax.add_patch(frame_skid)
    ax.annotate("", xy=(cx + 1.85, cy + 0.03), xytext=(cx + 1.28, cy + 0.03),
                arrowprops=dict(arrowstyle="->", color="#00FFCC", lw=2.2), zorder=8)
    ax.text(cx + 1.90, cy + 0.03, "Surge (x)", color="#00FFCC", fontsize=8.5, fontweight="bold", va="center", zorder=8)
    ax.annotate("", xy=(cx, cy - 1.25), xytext=(cx, cy - 0.66),
                arrowprops=dict(arrowstyle="->", color="#FFD100", lw=2.2), zorder=8)
    ax.text(cx + 0.10, cy - 1.22, "Heave (z = 3,0 m)", color="#FFD100", fontsize=8.5, fontweight="bold", va="center", zorder=8)
    ax.annotate("", xy=(cx - 1.75, cy + 0.68), xytext=(cx - 1.05, cy + 0.32),
                arrowprops=dict(arrowstyle="<-", color="#F87171", lw=2.0), zorder=8)
    ax.text(cx - 2.45, cy + 0.78, "Arus Sadeng\n(Fx=2N, Fy=6N)", color="#FCA5A5", fontsize=8.0, fontweight="bold", zorder=8)

    for bx, by, btitle, bval in [
        (7.20, 6.45, "TARGET DEPTH", "3,00 m (Sadeng)"),
        (9.35, 6.45, "JUARA KENDALI", "FF + 18-St LQR-I"),
        (11.45, 6.45, "VALIDASI SIL", "4/4 WP (80,5 s)"),
    ]:
        ax.add_patch(FancyBboxPatch((bx, by), 1.62, 0.68, boxstyle="round,pad=0.03,rounding_size=0.08",
                                    facecolor="#0B2748", edgecolor="#00C2FF", lw=1.0, alpha=0.92, zorder=7))
        ax.text(bx + 0.81, by + 0.46, btitle, color="#7DD3FC", fontsize=6.8, fontweight="bold", ha="center", zorder=8)
        ax.text(bx + 0.81, by + 0.17, bval, color="#FFFFFF", fontsize=8.4, fontweight="bold", ha="center", zorder=8)

    ax.add_patch(FancyBboxPatch((7.12, 0.32), 5.95, 1.65, boxstyle="round,pad=0.02,rounding_size=0.06",
                                facecolor="#092340", edgecolor="#1D639E", lw=1.3, zorder=6))
    ax.text(7.28, 1.76, "MATRIKS EVALUASI SISTEM (TAHAP 4 – TAHAP 7)", color="#7DD3FC",
            fontsize=8.0, fontweight="bold", zorder=7)
    sub_cols = [
        (7.25, "TAHAP 4–5", "Sensor USBL/EKF\n6 Kontroler & Quintic", "#00C2FF"),
        (9.18, "TAHAP 6", "Bryson + CARE S0\nfrozen: true (Adil)", "#38BDF8"),
        (11.11, "TAHAP 7 & SIL", "60 kondisi × 6 + Manuver\n+ Gazebo 4-WP", "#34D399"),
    ]
    for sx, sh, sb, scol in sub_cols:
        ax.add_patch(FancyBboxPatch((sx, 0.46), 1.78, 1.14, boxstyle="round,pad=0.02,rounding_size=0.06",
                                    facecolor="#0D2F54", edgecolor=scol, lw=1.0, zorder=7))
        ax.text(sx + 0.89, 1.32, sh, color=scol, fontsize=8.0, fontweight="bold", ha="center", zorder=8)
        ax.text(sx + 0.89, 0.78, sb, color="#F1F5F9", fontsize=7.5, ha="center", va="center", zorder=8)

    fig.savefig(cover_bg, dpi=240)
    plt.close(fig)

    # D. Slide 12 Converging 5-Gate Funnel Graphic
    funnel_png = os.path.join(ASSET_DIR, "slide12_funnel.png")
    fig, ax = plt.subplots(figsize=(12.4, 2.75), dpi=260)
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, 12.4)
    ax.set_ylim(0, 2.75)
    ax.axis("off")
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)

    ax.add_patch(FancyBboxPatch((0.10, 0.82), 1.65, 1.10, boxstyle="round,pad=0.03,rounding_size=0.12",
                                facecolor="#0D2F54", edgecolor="#00C2FF", lw=1.6, zorder=4))
    ax.text(0.925, 1.52, "6 Kandidat\nPengendali", color="#FFFFFF", fontsize=9.8, fontweight="bold", ha="center", va="center", zorder=5)
    ax.text(0.925, 1.05, "PID • MB-PID • LQR\nLQR-I • SMC • FF+LQR-I", color="#BAE6FD", fontsize=7.0, ha="center", va="center", zorder=5)
    ax.annotate("", xy=(2.05, 1.37), xytext=(1.78, 1.37), arrowprops=dict(arrowstyle="->", color="#00C2FF", lw=2.0), zorder=5)

    gates = [
        ("1", "Kunci Setelan\nAdil (Tahap 6)", "Bryson + CARE\nfrozen: true\nBlind Current", "#0284C7"),
        ("2", "Hovering &\n60 Kondisi Acak", "LQR: S9 21,7%\nS2 hanyut 1,9 m", "#0369A1"),
        ("3", "Derau Sensor\nS8 (Tahap 7A)", "SMC: slew 28,8 N/s\n(perlu uji fisik)", "#075985"),
        ("4", "Manuver 6-DOF\nM1–S6 (7B)", "Teori=Simulasi\nPitch 5,98°", "#0C4A6E"),
        ("5", "Validasi SIL\n4-WP Sadeng", "PID & LQR-I\ntimeout 2/4 WP", "#059669"),
    ]
    x_starts = [2.10, 3.66, 5.22, 6.78, 8.34]
    w_seg = 1.50
    h_tops = [2.58, 2.40, 2.22, 2.06, 1.94]
    h_bots = [0.16, 0.34, 0.52, 0.68, 0.80]

    for i, (gnum, gtitle, gdesc, gcol) in enumerate(gates):
        x0 = x_starts[i]
        x1 = x0 + w_seg
        yt0 = h_tops[i]
        yb0 = h_bots[i]
        yt1 = h_tops[i + 1] if i < 4 else 1.84
        yb1 = h_bots[i + 1] if i < 4 else 0.90
        trap = Polygon([(x0, yb0), (x1, yb1), (x1, yt1), (x0, yt0)],
                       closed=True, facecolor=gcol, edgecolor="#38BDF8", lw=1.3, zorder=4)
        ax.add_patch(trap)
        ax.text(x0 + 0.13, yt0 - 0.21, gnum, color="#7DD3FC", fontsize=9.0, fontweight="bold", zorder=5)
        ax.text((x0 + x1) / 2, 1.54, gtitle, color="#FFFFFF", fontsize=7.9, fontweight="bold", ha="center", va="center", zorder=5)
        ax.text((x0 + x1) / 2, 1.09, gdesc, color="#E0F2FE", fontsize=6.8, ha="center", va="center", zorder=5)

    ax.annotate("", xy=(10.22, 1.37), xytext=(9.88, 1.37), arrowprops=dict(arrowstyle="->", color="#34D399", lw=2.2), zorder=5)

    ax.add_patch(FancyBboxPatch((10.25, 0.72), 2.05, 1.30, boxstyle="round,pad=0.03,rounding_size=0.12",
                                facecolor="#064E3B", edgecolor="#34D399", lw=2.0, zorder=4))
    ax.text(11.275, 1.62, "KANDIDAT UTAMA\nUJI KOLAM", color="#6EE7B7", fontsize=8.5, fontweight="bold", ha="center", va="center", zorder=5)
    ax.text(11.275, 1.08, "Proposed FF +\nLQR-I\n(71,3/100 • 4/4 WP)", color="#FFFFFF", fontsize=8.2, fontweight="bold", ha="center", va="center", zorder=5)

    fig.savefig(funnel_png, dpi=260, transparent=True)
    plt.close(fig)

    # E. Crisp Vector Line-Art Technical Icons inside Blue Squares
    icons = {}
    icon_specs = [
        ("scale", "#026AA7"),
        ("thruster", "#026AA7"),
        ("pendulum", "#026AA7"),
        ("matrix", "#026AA7"),
        ("check", "#059669"),
        ("shield", "#0C2340"),
        ("scurve", "#026AA7"),
        ("tune", "#026AA7"),
        ("lock", "#059669"),
        ("wave", "#0284C7"),
        ("go", "#00C2FF"),
        ("radar", "#00C2FF"),
        ("cpu", "#00C2FF"),
        ("compass", "#00C2FF"),
    ]
    for iname, bg_hex in icon_specs:
        ip = os.path.join(ASSET_DIR, f"icon_{iname}.png")
        fig, ax = plt.subplots(figsize=(1.0, 1.0), dpi=200)
        fig.subplots_adjust(0, 0, 1, 1)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")
        fig.patch.set_alpha(0.0)
        ax.add_patch(FancyBboxPatch((0.06, 0.06), 0.88, 0.88, boxstyle="round,pad=0.02,rounding_size=0.18",
                                    facecolor=bg_hex, edgecolor="#7DD3FC" if bg_hex == "#0C2340" else "none", lw=1.5))
        c = "#FFFFFF"
        if iname == "scale":
            ax.plot([0.22, 0.78], [0.62, 0.62], color=c, lw=3)
            ax.plot([0.50, 0.50], [0.25, 0.78], color=c, lw=3)
            ax.plot([0.32, 0.68], [0.25, 0.25], color=c, lw=3)
            ax.add_patch(Polygon([(0.22, 0.62), (0.15, 0.42), (0.29, 0.42)], fill=False, edgecolor=c, lw=2.2))
            ax.add_patch(Polygon([(0.78, 0.62), (0.71, 0.42), (0.85, 0.42)], fill=False, edgecolor=c, lw=2.2))
        elif iname == "thruster":
            ax.add_patch(Circle((0.5, 0.5), 0.28, fill=False, edgecolor=c, lw=2.8))
            ax.add_patch(Circle((0.5, 0.5), 0.07, facecolor=c))
            for ang in [0, 90, 180, 270]:
                rad = math.radians(ang + 45)
                ax.plot([0.5, 0.5 + 0.24 * math.cos(rad)], [0.5, 0.5 + 0.24 * math.sin(rad)], color=c, lw=3.0)
        elif iname == "pendulum":
            ax.plot([0.28, 0.72], [0.76, 0.76], color=c, lw=3)
            ax.plot([0.50, 0.64], [0.76, 0.32], color=c, lw=2.8)
            ax.add_patch(Circle((0.64, 0.30), 0.10, facecolor=c))
        elif iname == "matrix":
            ax.plot([0.30, 0.22, 0.22, 0.30], [0.76, 0.76, 0.24, 0.24], color=c, lw=2.8)
            ax.plot([0.70, 0.78, 0.78, 0.70], [0.76, 0.76, 0.24, 0.24], color=c, lw=2.8)
            for gx in [0.38, 0.62]:
                for gy in [0.36, 0.50, 0.64]:
                    ax.add_patch(Circle((gx, gy), 0.035, facecolor=c))
        elif iname == "check":
            ax.add_patch(Circle((0.5, 0.5), 0.30, fill=False, edgecolor=c, lw=2.8))
            ax.plot([0.34, 0.46, 0.68], [0.50, 0.36, 0.64], color=c, lw=3.4)
        elif iname == "shield":
            ax.add_patch(Polygon([(0.5, 0.80), (0.76, 0.68), (0.70, 0.34), (0.5, 0.20), (0.30, 0.34), (0.24, 0.68)],
                                 fill=False, edgecolor=c, lw=2.8))
            ax.plot([0.38, 0.62], [0.52, 0.52], color=c, lw=2.8)
        elif iname == "scurve":
            xs = np.linspace(0.20, 0.80, 50)
            tau = (xs - 0.20) / 0.60
            ys = 0.25 + 0.50 * (10 * tau**3 - 15 * tau**4 + 6 * tau**5)
            ax.plot(xs, ys, color=c, lw=3.4)
            ax.scatter([0.20, 0.80], [0.25, 0.75], color=c, s=30)
        elif iname == "tune":
            for yv, xv in [(0.68, 0.38), (0.50, 0.64), (0.32, 0.44)]:
                ax.plot([0.22, 0.78], [yv, yv], color=c, lw=2.4)
                ax.add_patch(Circle((xv, yv), 0.065, facecolor=c))
        elif iname == "lock":
            ax.add_patch(FancyBboxPatch((0.28, 0.22), 0.44, 0.34, boxstyle="round,pad=0.01,rounding_size=0.06",
                                        fill=False, edgecolor=c, lw=2.8))
            ax.add_patch(Wedge((0.50, 0.56), 0.16, 0, 180, width=0.04, facecolor=c))
        elif iname == "wave":
            xs = np.linspace(0.20, 0.80, 60)
            ax.plot(xs, 0.58 + 0.08 * np.sin(14 * xs), color=c, lw=2.8)
            ax.plot(xs, 0.38 + 0.08 * np.sin(14 * xs), color=c, lw=2.8)
        elif iname in ("go", "radar", "cpu", "compass"):
            ax.add_patch(Circle((0.5, 0.5), 0.28, fill=False, edgecolor="#071D36", lw=2.8))
            if iname == "go":
                ax.add_patch(Polygon([(0.42, 0.34), (0.42, 0.66), (0.68, 0.50)], facecolor="#071D36"))
            elif iname == "radar":
                ax.add_patch(Circle((0.5, 0.5), 0.14, fill=False, edgecolor="#071D36", lw=2.2))
                ax.plot([0.5, 0.70], [0.5, 0.70], color="#071D36", lw=2.6)
            elif iname == "cpu":
                ax.add_patch(Rectangle((0.34, 0.34), 0.32, 0.32, fill=False, edgecolor="#071D36", lw=2.6))
            elif iname == "compass":
                ax.plot([0.5, 0.5], [0.26, 0.74], color="#071D36", lw=2.4)
                ax.plot([0.26, 0.74], [0.5, 0.5], color="#071D36", lw=2.4)

        fig.savefig(ip, dpi=200, transparent=True)
        plt.close(fig)
        icons[iname] = ip

    return bg_light, bg_dark, cover_bg, funnel_png, icons


# =============================================================================
# 2. PPTX BLUEPRINT PRIMITIVES (ZERO "PPT DOSEN" CHROME!)
# =============================================================================
def set_full_bg_image(slide, img_path):
    slide.shapes.add_picture(img_path, Inches(0), Inches(0), width=Inches(13.333), height=Inches(7.5))


def add_rect(slide, x, y, w, h, fill_c, border_c=None, border_pt=1.2, rounded=False, radius=0.03):
    st = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(st, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill_c is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill_c
    else:
        shp.fill.background()
    if border_c is not None:
        shp.line.color.rgb = border_c
        shp.line.width = Pt(border_pt)
    else:
        shp.line.fill.background()
    if rounded and len(shp.adjustments) > 0:
        shp.adjustments[0] = radius
    return shp


def add_chamfer_banner(slide, title_text, subtitle_right="", source_stamp="", dark_mode=False, slide_num=None, total_slides=12):
    """
    Exact angled dark-navy ribbon header from PLATFORM ROV/AUV MODULAR HIBRIDA!
    """
    banner_w = min(7.65, max(4.6, 0.165 * len(title_text) + 0.72))
    shp = slide.shapes.add_shape(MSO_SHAPE.SNIP_1_RECTANGLE, Inches(0.32), Inches(0.26), Inches(banner_w), Inches(0.66))
    shp.fill.solid()
    shp.fill.fore_color.rgb = RGBColor(14, 48, 86) if dark_mode else C_NAVY_BANNER
    if dark_mode:
        shp.line.color.rgb = C_CYAN_GLOW
        shp.line.width = Pt(1.2)
    else:
        shp.line.fill.background()
    if len(shp.adjustments) > 0:
        shp.adjustments[0] = 0.18

    add_txt(slide, 0.48, 0.28, banner_w - 0.30, 0.62, title_text,
            font=FONT_COND, size=19.8, bold=True, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)

    if subtitle_right:
        add_txt(slide, banner_w + 0.42, 0.28, 12.98 - (banner_w + 0.42), 0.62, subtitle_right,
                font=FONT_BODY, size=10.2, bold=True,
                color=RGBColor(125, 211, 252) if dark_mode else C_SLATE_SUB,
                align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)

    if source_stamp:
        stamp_bg = RGBColor(11, 39, 72) if dark_mode else RGBColor(232, 239, 247)
        stamp_bd = RGBColor(30, 86, 140) if dark_mode else C_BORDER_CAD
        stamp_fg = RGBColor(186, 230, 253) if dark_mode else C_NAVY_BANNER
        add_rect(slide, 0.32, 7.00, 12.69, 0.28, stamp_bg, border_c=stamp_bd, border_pt=0.8)
        add_txt(slide, 0.44, 7.00, 9.85, 0.28, f"BUKTI DATA (JIKA DITANYA MENTOR):  {source_stamp}",
                font=FONT_BODY, size=8.4, bold=True, color=stamp_fg, valign=MSO_ANCHOR.MIDDLE)
        right_tag = f"MANTRA ROV • SLIDE {slide_num}/{total_slides}" if slide_num else "MANTRA ROV • TAHAP 4–7"
        add_txt(slide, 10.30, 7.00, 2.60, 0.28, right_tag,
                font=FONT_COND, size=8.8, bold=True, color=stamp_fg, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)


def add_txt(slide, x, y, w, h, text, font=FONT_BODY, size=11.0, bold=False, color=C_SLATE_INK,
            align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line_sp=1.10):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, ln in enumerate(str(text).split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_sp
        r = p.add_run()
        r.text = ln
        r.font.name = font
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def add_pic_fit(slide, img_path, x, y, w, h, pad=0.06, card_bg=C_WHITE, border_c=C_BORDER_CAD):
    if card_bg is not None:
        add_rect(slide, x, y, w, h, card_bg, border_c=border_c, border_pt=1.3)
    with Image.open(img_path) as im:
        iw, ih = im.size
    bw, bh = w - 2 * pad, h - 2 * pad
    ia, ba = iw / float(ih), bw / float(bh)
    if ia > ba:
        dw, dh = bw, bw / ia
    else:
        dh, dw = bh, bh * ia
    px = x + pad + (bw - dw) / 2.0
    py = y + pad + (bh - dh) / 2.0
    slide.shapes.add_picture(img_path, Inches(px), Inches(py), width=Inches(dw), height=Inches(dh))


def add_spec_hero_card(slide, x, y, w, h, icon_path, title, big_metric, desc, bg_c=C_CARD_OFFWHITE, border_c=C_NAVY_BANNER, metric_c=C_BLUE_HERO):
    add_rect(slide, x, y, w, h, bg_c, border_c=border_c, border_pt=1.3)
    slide.shapes.add_picture(icon_path, Inches(x + 0.14), Inches(y + 0.14), width=Inches(0.62), height=Inches(0.62))
    add_txt(slide, x + 0.84, y + 0.14, w - 0.96, 0.62, title,
            font=FONT_COND, size=14.0, bold=True, color=C_NAVY_BANNER, valign=MSO_ANCHOR.MIDDLE)
    add_txt(slide, x + 0.14, y + 0.84, w - 0.28, 0.68, big_metric,
            font=FONT_COND, size=24.5, bold=True, color=metric_c, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_txt(slide, x + 0.16, y + 1.56, w - 0.32, h - 1.66, desc,
            font=FONT_BODY, size=10.2, bold=False, color=C_SLATE_SUB, align=PP_ALIGN.CENTER)


def add_chamfer_callout(slide, x, y, w, h, head, body, fill_c=C_NAVY_BANNER, head_c=C_CYAN_GLOW, body_c=C_WHITE, border_c=C_CYAN_GLOW):
    shp = slide.shapes.add_shape(MSO_SHAPE.SNIP_1_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_c
    shp.line.color.rgb = border_c
    shp.line.width = Pt(1.3)
    if len(shp.adjustments) > 0:
        shp.adjustments[0] = 0.12
    add_rect(slide, x, y, 0.08, h, border_c)
    add_txt(slide, x + 0.18, y + 0.09, w - 0.28, 0.30, head, font=FONT_COND, size=13.2, bold=True, color=head_c)
    add_txt(slide, x + 0.18, y + 0.41, w - 0.28, h - 0.48, body, font=FONT_BODY, size=9.7, color=body_c, line_sp=1.13)


def add_pill_bar(slide, x, y, w, h, score_5, fill_c):
    gap = 0.035
    sw = (w - 4 * gap) / 5.0
    for i in range(5):
        c = fill_c if i < score_5 else C_PILL_EMPTY
        add_rect(slide, x + i * (sw + gap), y, sw, h, c, rounded=True, radius=0.4)


def add_score_bar(slide, x, y, w, h, score_100, fill_c, bg_c=None, border_c=None):
    """Bar proporsional 0-100 dengan jejak kosong, tanpa pembulatan tingkat."""
    bg_c = bg_c or C_PILL_EMPTY
    add_rect(slide, x, y, w, h, bg_c, border_c=border_c, border_pt=0.5 if border_c else None, rounded=True, radius=0.45)
    frac = max(0.0, min(1.0, float(score_100) / 100.0)) * w
    if frac > 0.015:
        add_rect(slide, x, y, frac, h, fill_c, rounded=True, radius=0.45)


# =============================================================================
# 3. BUILD ALL 12 SLIDES IN HYBRID ROV BLUEPRINT INFOGRAPHIC STYLE
# =============================================================================
def build_blueprint_deck():
    bg_light, bg_dark, cover_bg, funnel_png, icons = generate_blueprint_assets()

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.500)
    blank = prs.slide_layouts[6]
    TOTAL = 12

    # =========================================================================
    # SLIDE 1: SPLIT HERO COVER
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_full_bg_image(s1, cover_bg)

    add_txt(s1, 0.45, 0.48, 6.20, 1.55,
            "SISTEM KENDALI 6-DOF\nMANTRA BLUEROV2",
            font=FONT_COND, size=38.0, bold=True, color=C_NAVY_BANNER, line_sp=1.02)

    add_txt(s1, 0.45, 2.08, 6.10, 0.90,
            "Evaluasi Lanjutan Tahap 4–7: Estimator, Lintasan Halus Quintic,\n"
            "6 Arsitektur Pengendali, Tuning CARE, & Validasi SIL Sadeng",
            font=FONT_BODY, size=13.2, bold=False, color=C_SLATE_SUB, line_sp=1.18)

    add_rect(s1, 0.45, 3.16, 6.00, 1.48, C_WHITE, border_c=C_BLUE_ICON, border_pt=1.5)
    add_rect(s1, 0.45, 3.16, 0.10, 1.48, C_CYAN_GLOW)
    add_txt(s1, 0.68, 3.28, 5.62, 1.24,
            "Menyaring 6 arsitektur kendali secara adil (gain terkunci frozen: true & "
            "tanpa bocoran arus) hingga menetapkan 1 kandidat utama uji kolam: "
            "Proposed FF + LQR-I (Skor 71,3/100 • 4/4 WP SIL).",
            font=FONT_BODY, size=11.6, bold=False, color=C_SLATE_INK, valign=MSO_ANCHOR.MIDDLE, line_sp=1.18)

    add_rect(s1, 0.45, 4.92, 3.15, 2.10, RGBColor(246, 249, 252), border_c=C_BORDER_CAD, border_pt=1.0)
    add_txt(s1, 0.58, 5.02, 2.90, 0.28, "SPESIFIKASI PROGRES", font=FONT_COND, size=11.0, bold=True, color=C_BLUE_ICON)
    add_txt(s1, 0.58, 5.34, 2.90, 1.58,
            "• Penyusun: M. Syaamil Robbani\n"
            "• Periode: 30 Nov – 4 Des 2026\n"
            "• Cakupan: Lanjutan Tahap 1–3\n"
            "• Bukti: 4 Workbook & 5 PDF (mentor: 3 workbook)\n"
            "• Lokasi Uji: Arus Pantai Sadeng",
            font=FONT_BODY, size=9.6, color=C_SLATE_INK, line_sp=1.22)

    # =========================================================================
    # SLIDE 2: FONDASI WAHANA & REKAP TAHAP 1–3
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    set_full_bg_image(s2, bg_light)
    add_chamfer_banner(
        s2, "FONDASI WAHANA & REKAP TAHAP 1–3",
        subtitle_right="Jembatan Materi Minggu Lalu Menuju Tahap 4–7",
        source_stamp="tahap 4-6/4-6.pdf (Halaman 1–3: Model Fossen 6-DOF, State-Space & Controllability)",
        slide_num=2, total_slides=TOTAL
    )

    add_rect(s2, 1.50, 2.45, 10.30, 0.03, C_TEAL_LINE)
    add_rect(s2, 1.50, 5.25, 10.30, 0.03, C_TEAL_LINE)
    add_rect(s2, 6.65, 2.45, 0.03, 2.85, C_TEAL_LINE)

    cards_s2 = [
        (0.42, 1.18, icons["scale"], "BERAT & APUNGAN", "11,5 kg  |  +2,0 N",
         "Apung bersih positif (+2,0 N): tanpa dorongan motor, wahana naik sendiri ke permukaan.", C_CARD_OFFWHITE, C_BLUE_HERO),
        (4.62, 1.18, icons["thruster"], "PROPULSI VECTORED", "8 × Motor T200",
         "4 motor horizontal miring 45° + 4 motor vertikal (batas keras ±40 N/motor, jeda 0,05 s).", C_CARD_OFFWHITE, C_BLUE_HERO),
        (8.82, 1.18, icons["pendulum"], "EFEK BANDUL BODI", "zg = +2,0 cm",
         "Pusat berat di bawah titik apung memicu ayunan roll–pitch lemah (ζ = 4,47%) saat berakselerasi.", C_CARD_OFFWHITE, C_BLUE_HERO),
        (0.42, 3.98, icons["matrix"], "MODEL STATE-SPACE", "12 ➔ 18 State",
         "6 posisi/sudut + 6 kecepatan + 6 integral pengingat error agar tidak hanyut didorong arus.", C_CARD_OFFWHITE, C_NAVY_BANNER),
        (4.62, 3.98, icons["check"], "CONTROLLABILITY", "Rank 18 / 18 Penuh",
         "Uji matriks Kalman membuktikan 8 motor sanggup mengendalikan 100% arah gerak 6-DOF.", C_CARD_OFFWHITE, C_EMERALD),
        (8.82, 3.98, icons["shield"], "ATURAN ADIL UJIAN", "Blind Current",
         "Kontroler tidak diberi data arus laut; hanya membaca keadaan wahana (posisi, sudut, kecepatan).", C_TEAL_SOFT, C_NAVY_BANNER),
    ]
    for cx, cy, ic, ct, cm, cd, cbg, cmc in cards_s2:
        add_spec_hero_card(s2, cx, cy, 4.08, 2.55, ic, ct, cm, cd, bg_c=cbg, metric_c=cmc)

    # =========================================================================
    # SLIDE 3: TAHAP 4 — OBSERVABILITY SENSOR & PERAN EKF
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    set_full_bg_image(s3, bg_light)
    add_chamfer_banner(
        s3, "TAHAP 4: OBSERVABILITY SENSOR & PERAN EKF",
        subtitle_right="Kecukupan Paket Sensor & Filtrasi EKF 12-State",
        source_stamp="4-6.pdf (Hal. 3–4)  &  bukti dan grafik/perhitungan ekf quintic dan tuning.pdf (Hal. 1–2, Gambar 1)",
        slide_num=3, total_slides=TOTAL
    )

    add_txt(s3, 0.42, 1.06, 12.48, 0.44,
            "Aturan Inti: Tanpa referensi posisi USBL, posisi horizontal (x, y) tak teramati mutlak dan hanyut 34,1 cm dalam 60 detik.",
            font=FONT_COND, size=16.2, bold=True, color=C_NAVY_BANNER)

    # Tight fit for gambar 1 (aspect 3.47 -> 7.65 x 2.48)
    ekf_img = os.path.join(BUKTI_DIR, "gambar 1 - simulasi ekf.png")
    add_pic_fit(s3, ekf_img, 0.42, 1.58, 7.65, 2.48, pad=0.05)

    # Middle strip: DARE analytical steady-state verification
    add_rect(s3, 0.42, 4.18, 7.65, 0.74, C_CYAN_TINT, border_c=C_BLUE_ICON, border_pt=1.1)
    add_txt(s3, 0.56, 4.22, 7.38, 0.66,
            "Verifikasi Analitis DARE (Joseph Form 50 Hz): Stabil asimtotik (|λ_max| = 0,904 < 1) — menekan simpangan baku derau posisi "
            "σ_raw = 10,00 mm ➔ σ_EKF = 3,09 mm (−69,1%) & sikap IMU 0,200° ➔ 0,073° (−63,4%).",
            font=FONT_BODY, size=9.2, bold=True, color=C_NAVY_BANNER, valign=MSO_ANCHOR.MIDDLE)

    # Bottom-Left: 2 Contrast Diagnostic Boxes (Tanpa USBL vs Dengan USBL)
    add_rect(s3, 0.42, 5.04, 3.74, 1.76, C_CRIMSON_TINT, border_c=C_CRIMSON, border_pt=1.4)
    add_txt(s3, 0.56, 5.12, 3.46, 0.30, "TANPA USBL (DVL + IMU + BAR30)", font=FONT_COND, size=12.4, bold=True, color=C_CRIMSON)
    add_txt(s3, 0.56, 5.46, 3.46, 1.24,
            "Rank Observability turun ke 10 / 12 (buta posisi x, y). "
            "Ibarat jalan tutup mata cuma hitung langkah: bias DVL 5 mm/s memicu hanyut kumulatif 34,1 cm dalam 60 detik!",
            font=FONT_BODY, size=9.5, color=C_SLATE_INK)

    add_rect(s3, 4.33, 5.04, 3.74, 1.76, C_EMERALD_TINT, border_c=C_EMERALD, border_pt=1.4)
    add_txt(s3, 4.47, 5.12, 3.46, 0.30, "DENGAN USBL (GPS AKUSTIK BAWAH AIR)", font=FONT_COND, size=12.4, bold=True, color=C_EMERALD)
    add_txt(s3, 4.47, 5.46, 3.46, 1.24,
            "Rank Observability pulih 12 / 12 Penuh. "
            "Seluruh 6 posisi & orientasi terkunci langsung dengan batas error tetap < 2,0 cm.",
            font=FONT_BODY, size=9.5, color=C_SLATE_INK)

    # Right: 3 Chamfered Dark Callout Cards
    add_chamfer_callout(
        s3, 8.28, 1.58, 4.65, 1.66,
        "1. Uji Domain Waktu 10 Detik (Gambar 1):",
        "EKF memangkas derau kedalaman Bar30 dari RMSE 9,37 mm menjadi 1,50 mm (−84,0%) dan derau sudut roll IMU dari 0,209° menjadi 0,058° (−72,3%).",
        fill_c=C_NAVY_BANNER, head_c=C_CYAN_GLOW, border_c=C_CYAN_GLOW
    )
    add_chamfer_callout(
        s3, 8.28, 3.38, 4.65, 1.66,
        "2. Kebijakan Kondisional EKF (MIL vs SIL):",
        "Pada uji MIL keadaan bersih (S1–S7), EKF dimatikan agar murni mengadu kecerdasan kontroler. S8 juga tanpa EKF: derau ditambahkan langsung. SIL menggunakan NavEKF3.",
        fill_c=C_NAVY_BANNER, head_c=C_CYAN_GLOW, border_c=C_BLUE_ICON
    )
    add_chamfer_callout(
        s3, 8.28, 5.18, 4.65, 1.62,
        "3. Syarat Wajib Misi Pantai Sadeng:",
        "Untuk survei waypoint jarak jauh melawan arus laut, DVL wajib dipadukan dengan USBL ke NavEKF3 agar estimasi posisi horizontal bebas hanyut.",
        fill_c=RGBColor(6, 78, 59), head_c=RGBColor(110, 231, 183), border_c=C_EMERALD
    )

    # =========================================================================
    # SLIDE 4: TAHAP 5A — JALUR GERAK HALUS QUINTIC SMOOTHSTEP
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    set_full_bg_image(s4, bg_light)
    add_chamfer_banner(
        s4, "TAHAP 5A: JALUR GERAK HALUS (QUINTIC SMOOTHSTEP)",
        subtitle_right="Mengubah Perintah Patah Menjadi Kurva-S Bebas Hentakan",
        source_stamp="4-6.pdf (Hal. 4–5)  &  perhitungan ekf quintic dan tuning.pdf (Hal. 2–3, Gambar 2)",
        slide_num=4, total_slides=TOTAL
    )

    add_txt(s4, 0.42, 1.06, 12.48, 0.44,
            "Quintic s(τ) = 10τ³ − 15τ⁴ + 6τ⁵: v = a = 0 pada batas; referensi halus, batas motor tetap perlu diuji.",
            font=FONT_COND, size=16.2, bold=True, color=C_NAVY_BANNER)

    # Tight fit for gambar 2 (aspect 2.436 -> 7.65 x 3.28)
    q_img = os.path.join(BUKTI_DIR, "gambar 2 - hitungan quintic.png")
    add_pic_fit(s4, q_img, 0.42, 1.58, 7.65, 3.28, pad=0.05)

    # Bottom-Left: 2 Exact Numeric Proof Cards from Table 2.2 (2.0 m vs 2.5 m)
    add_rect(s4, 0.42, 4.98, 3.74, 1.82, C_CARD_OFFWHITE, border_c=C_BLUE_ICON, border_pt=1.3)
    add_rect(s4, 0.42, 4.98, 0.08, 1.82, C_BLUE_ICON)
    add_txt(s4, 0.58, 5.06, 3.46, 0.28, "CONTOH UJI SELAM 0 ➔ 2,0 m (T = 5 s)", font=FONT_COND, size=12.0, bold=True, color=C_BLUE_ICON)
    add_txt(s4, 0.58, 5.36, 3.46, 0.42, "29,33 N  (18,3% Kapasitas)", font=FONT_COND, size=19.5, bold=True, color=C_NAVY_BANNER)
    add_txt(s4, 0.58, 5.82, 3.46, 0.90,
            "Laju puncak 0,750 m/s; percepatan ±0,462 m/s²; beban hanya 7,33 N/motor vertikal (cadangan 81,7%).",
            font=FONT_BODY, size=9.2, color=C_SLATE_INK)

    add_rect(s4, 4.33, 4.98, 3.74, 1.82, C_EMERALD_TINT, border_c=C_EMERALD, border_pt=1.3)
    add_rect(s4, 4.33, 4.98, 0.08, 1.82, C_EMERALD)
    add_txt(s4, 4.49, 5.06, 3.46, 0.28, "BENCHMARK S1/S3: 0 ➔ 2,5 m (T = 5 s)", font=FONT_COND, size=12.0, bold=True, color=C_EMERALD)
    add_txt(s4, 4.49, 5.36, 3.46, 0.42, "42,07 N  (26,3% Kapasitas)", font=FONT_COND, size=19.5, bold=True, color=C_EMERALD)
    add_txt(s4, 4.49, 5.82, 3.46, 0.90,
            "Laju puncak 0,938 m/s; percepatan ±0,577 m/s²; beban 10,52 N/motor vertikal (cadangan 73,7%).",
            font=FONT_BODY, size=9.2, color=C_SLATE_INK)

    add_chamfer_callout(
        s4, 8.28, 1.58, 4.65, 1.66,
        "Kenapa Perintah Patah (Step) Bahaya?",
        "Menyuruh ROV loncat dari 0 ke 2,5 m pada t=0 sama seperti injak gas mentok lalu rem mendadak: percepatan awal tak hingga memicu saturasi motor & overshoot besar.",
        fill_c=C_CRIMSON_DARK, head_c=RGBColor(252, 165, 165), border_c=C_CRIMSON
    )
    add_chamfer_callout(
        s4, 8.28, 3.38, 4.65, 1.66,
        "Turunan Puncak Tak Berdimensi Eksak:",
        "Di titik tengah τ = 0,5 laju maksimum s'_max = 15/8 = 1,875× laju rata-rata, sedangkan percepatan puncak s''_max = ±5,7735 muncul halus di τ = 0,21 & 0,79.",
        fill_c=C_NAVY_BANNER, head_c=C_CYAN_GLOW, border_c=C_CYAN_GLOW
    )
    add_chamfer_callout(
        s4, 8.28, 5.18, 4.65, 1.62,
        "Beban Puncak Contoh 18,3% – 26,3% Kapasitas",
        "Dari 160 N kapasitas 4 motor vertikal, contoh 2,5 m memakai 42,07 N (26,3%) pada model; cadangan sebenarnya saat melawan arus/gelombang belum diuji di kolam.",
        fill_c=RGBColor(6, 78, 59), head_c=RGBColor(110, 231, 183), border_c=C_EMERALD
    )

    # =========================================================================
    # SLIDE 5: TAHAP 5B — 6 ARSITEKTUR PENGENDALI & DUET USULAN FF + LQR-I
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    set_full_bg_image(s5, bg_light)
    add_chamfer_banner(
        s5, "TAHAP 5B: 6 KANDIDAT PENGENDALI & DUET FF + LQR-I",
        subtitle_right="Perbandingan Struktur 6 Hukum Kendali & Parameter Terkunci",
        source_stamp="perhitungan ekf quintic dan tuning.pdf (Hal. 3–4, Tabel 5A)  &  controller_config.yaml (frozen: true)",
        slide_num=5, total_slides=TOTAL
    )

    # Top Left: Clean Block Diagram (aspect 2.422 -> 7.65 x 3.22)
    blk_img = os.path.join(FIG_DIR, "six_ctrl_07_block_diagram_ff_lqri.png")
    add_pic_fit(s5, blk_img, 0.42, 1.06, 7.65, 3.22, pad=0.05)

    # Top Right: Split Role Card (FF vs LQR-I + Anti-Windup)
    add_rect(s5, 8.22, 1.06, 4.71, 3.22, C_NAVY_BANNER, border_c=C_CYAN_GLOW, border_pt=1.4)
    add_rect(s5, 8.22, 1.06, 0.09, 3.22, C_CYAN_GLOW)
    add_txt(s5, 8.42, 1.14, 4.38, 0.30, "CARA KERJA DUET USULAN (BLIND CURRENT)",
            font=FONT_COND, size=13.5, bold=True, color=C_CYAN_GLOW)
    add_txt(s5, 8.42, 1.48, 4.38, 2.72,
            "1. Fossen Feedforward τ_FF (Jalur Atas):\n"
            "Menghitung gaya fisika ROV yang sudah pasti sejak t=0 (menahan apung +2,0 N & inersia/drag Kurva-S). Tidak membaca arus!\n\n"
            "2. 18-State LQR-I + Anti-Windup (Jalur Bawah):\n"
            "Menolak arus tak terduga via 6 integral (z_I); proposed: SSE S3 sekitar 0,1 mm, dijaga Back-Calculation Anti-Windup (Tt = 1,0 s).\n\n"
            "3. Alokasi 8 Motor: f = sat(T⁺ τ_cmd, ±40 N).",
            font=FONT_BODY, size=9.2, color=C_WHITE, line_sp=1.11)

    # Bottom: 6-Controller Comparison Grid (2 rows x 3 cards) with EXACT gains from controller_config.yaml
    ctrl_cards = [
        ("1. Conventional PID (SISO Baseline)",
         "Kp=[40,40,60,8,8,15] • Ki=[2,2,5,0.5,0.5,1] • Kd=[25,25,35,4,4,8]",
         "6 kanal terpisah tanpa model Fossen (buta apung +2 N & kopling); Tt = 1 s.",
         C_WHITE, C_BORDER_CAD, C_NAVY_BANNER),
        ("2. Model-Based PID (Nonlinier Wu 2018)",
         "Λ=[1.2,1.2,1.8,1,1,1.2] • Kd=[20,20,30,3.5,3.5,7] • Ki=[1.5..0.8]",
         "Kompensasi Fossen via kecepatan virtual ν_r tanpa solver CARE; Tt = 1 s.",
         C_WHITE, C_BLUE_ICON, C_BLUE_ICON),
        ("3. Standard 12-State LQR (MIMO CARE)",
         "Q_pos=[100,100,150,30,30,60] • Q_vel=[15,15,25,5,5,10] + Trim +2 N",
         "Kenal kopling silang 6-DOF, TAPI tanpa integral ➔ hanyut kena arus/kabel!",
         C_CRIMSON_TINT, C_CRIMSON, C_CRIMSON),
        ("4. 18-State MIMO LQR-I (CARE Murni)",
         "Q_eb=[100,100,180,30,30,60] • Q_z=[40,40,80,10,10,20] • R = I_6",
         "Tambah 6 integral penghapus offset arus (Tt = 1 s), tapi lamban tanpa FF.",
         C_WHITE, C_BLUE_ICON, C_NAVY_BANNER),
        ("5. Model-Based SMC (Boundary Layer)",
         "Λ=[1.5,1.5,2,1.2,1.2,1.5] • K=[15,15,25,3,3,8] • φ=[0.10..0.08]",
         "Permukaan luncur kaku sat(s/φ): tahan badai, tapi amplifikasi derau sensor!",
         C_AMBER_TINT, C_AMBER, C_AMBER),
        ("6. Proposed FF + LQR-I (Utama)",
         "τ_FF(η_d,ν_d) + Q_eb=[120,120,200,35,35,70] • Q_z=[50,50,100,10,10,25]",
         "Hybrid 2-DOF: gesit sejak t=0 + SSE S3 ~0,1 mm + halus (Tt = 1 s).",
         C_EMERALD_TINT, C_EMERALD, C_EMERALD),
    ]
    cw, ch = 4.06, 1.16
    for idx, (ctitle, cgains, cdesc, cbg, cbd, chcol) in enumerate(ctrl_cards):
        col = idx % 3
        row = idx // 3
        cx = 0.42 + col * 4.22
        cy = 4.42 + row * 1.24
        add_rect(s5, cx, cy, cw, ch, cbg, border_c=cbd, border_pt=1.5 if idx == 5 else 1.1)
        add_rect(s5, cx, cy, 0.07, ch, cbd)
        add_txt(s5, cx + 0.14, cy + 0.05, cw - 0.20, 0.25, ctitle, font=FONT_COND, size=11.4, bold=True, color=chcol)
        add_txt(s5, cx + 0.14, cy + 0.31, cw - 0.20, 0.32, cgains, font=FONT_BODY, size=8.0, bold=True, color=C_SLATE_INK)
        add_txt(s5, cx + 0.14, cy + 0.65, cw - 0.20, 0.46, cdesc, font=FONT_BODY, size=8.3, color=C_SLATE_SUB, line_sp=1.08)

    # =========================================================================
    # SLIDE 6: TAHAP 6 — METODE TUNING (BRYSON + CARE) & KUTUB CLOSED-LOOP
    # =========================================================================
    s6t = prs.slides.add_slide(blank)
    set_full_bg_image(s6t, bg_light)
    add_chamfer_banner(
        s6t, "TAHAP 6: METODE TUNING & KUTUB CLOSED-LOOP",
        subtitle_right="Bryson's Rule + CARE Offline di S0 + Verifikasi Stabilitas",
        source_stamp="perhitungan ekf quintic dan tuning.pdf (Hal. 4–5, Gambar 3)  &  controller_config.yaml (frozen: true)",
        slide_num=6, total_slides=TOTAL
    )

    # Top Full-Width 4-Step Fair Tuning Pipeline
    add_rect(s6t, 0.42, 1.06, 12.51, 1.66, C_WHITE, border_c=C_BORDER_CAD, border_pt=1.2)
    add_rect(s6t, 0.42, 1.06, 2.22, 1.66, C_NAVY_BANNER)
    add_txt(s6t, 0.50, 1.14, 2.06, 1.50,
            "PROTOKOL TUNING\nADIL (TAHAP 6)\n\nDiatur 1× SEBELUM\nujian dimulai!",
            font=FONT_COND, size=12.4, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    pipe_steps = [
        (icons["scale"], "1. Bryson's Rule", "Samakan skala 1 m, sudut 15°/45°, & kapasitas [113, 113, 160 N]."),
        (icons["tune"], "2. CARE Offline di S0", "Hitung gain optimal 6×18 (Ke, Kν, Kz) 1× di air tenang sebelum t=0."),
        (icons["lock"], "3. Kunci Gain (Frozen)", "Bekukan seluruh 6 kontroler (frozen: true) — dilarang ubah saat tes!"),
        (icons["wave"], "4. Uji Buta S1–S9 & SIL", "Enam kontroler diuji MIL; hanya tiga mode diuji pada SIL."),
    ]
    for i, (pic, phead, pdesc) in enumerate(pipe_steps):
        px = 2.80 + i * 2.53
        add_rect(s6t, px, 1.16, 2.34, 1.46, RGBColor(244, 248, 252), border_c=C_BLUE_ICON, border_pt=1.0, rounded=True, radius=0.06)
        s6t.shapes.add_picture(pic, Inches(px + 0.94), Inches(1.21), width=Inches(0.46), height=Inches(0.46))
        add_txt(s6t, px + 0.08, 1.70, 2.18, 0.25, phead, font=FONT_COND, size=11.2, bold=True, color=C_NAVY_BANNER, align=PP_ALIGN.CENTER)
        add_txt(s6t, px + 0.08, 1.96, 2.18, 0.62, pdesc, font=FONT_BODY, size=8.3, color=C_SLATE_SUB, align=PP_ALIGN.CENTER, line_sp=1.06)
        if i < 3:
            arr = s6t.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(px + 2.37), Inches(1.77), Inches(0.13), Inches(0.24))
            arr.fill.solid()
            arr.fill.fore_color.rgb = C_CYAN_GLOW
            arr.line.fill.background()

    # Bottom Left: Official Closed-Loop Pole Figure (gambar 3, aspect 3.014 -> 8.35 x 2.88)
    pole_img = os.path.join(BUKTI_DIR, "gambar 3 - kutub closed loop.png")
    add_pic_fit(s6t, pole_img, 0.42, 2.86, 8.35, 2.88, pad=0.05)

    # Bottom Left Analytical CARE Strip beneath Figure 3
    add_rect(s6t, 0.42, 5.86, 8.35, 0.96, C_CYAN_TINT, border_c=C_BLUE_ICON, border_pt=1.2)
    add_rect(s6t, 0.42, 5.86, 0.08, 0.96, C_BLUE_ICON)
    add_txt(s6t, 0.60, 5.92, 8.05, 0.84,
            "Bukti Eksak Matriks CARE 6×18 (Proposed FF + LQR-I):\n"
            "• Kopling Silang MIMO Otomatis: Elemen non-diagonal Ke,51 = +3,8244 & Ke,42 = −4,3195 otomatis menahan anggukan pitch saat maju surge & goyangan roll saat geser sway (PID SISO tidak punya!).\n"
            "• Verifikasi Analitis Eksak: Kanal selam & yaw terpisah memenuhi Kz,33 = √100 = 10,0000 dan Kz,66 = √25 = 5,0000.",
            font=FONT_BODY, size=8.6, color=C_NAVY_BANNER, line_sp=1.10)

    # Bottom Right: 2 Hero Callouts for Closed-Loop Eigenvalues
    add_rect(s6t, 8.94, 2.86, 3.99, 1.92, C_EMERALD_TINT, border_c=C_EMERALD, border_pt=1.4)
    add_rect(s6t, 8.94, 2.86, 0.09, 1.92, C_EMERALD)
    add_txt(s6t, 9.12, 2.94, 3.70, 0.28, "REDAMAN AYUNAN BANDUL NAIK DRASTIS", font=FONT_COND, size=12.0, bold=True, color=C_EMERALD)
    add_txt(s6t, 9.12, 3.24, 3.70, 0.48, "ζ_min: 4,47% ➔ 62,17%", font=FONT_COND, size=21.5, bold=True, color=C_EMERALD)
    add_txt(s6t, 9.12, 3.76, 3.70, 0.94,
            "Seluruh 18 kutub pindah ketat ke bidang stabil kiri (LHP). Pasangan kutub dominan (−0,467 ± j0,565) mencapai redaman optimal ζ = 63,72%.",
            font=FONT_BODY, size=9.0, color=C_SLATE_INK, line_sp=1.12)

    add_rect(s6t, 8.94, 4.90, 3.99, 1.92, C_NAVY_BANNER, border_c=C_CYAN_GLOW, border_pt=1.4)
    add_rect(s6t, 8.94, 4.90, 0.09, 1.92, C_CYAN_GLOW)
    add_txt(s6t, 9.12, 4.98, 3.70, 0.28, "PERBANDINGAN SKALA WAKTU MODEL", font=FONT_COND, size=12.0, bold=True, color=C_CYAN_GLOW)
    add_txt(s6t, 9.12, 5.28, 3.70, 0.48, "|−12,13| < |−20,0| s⁻¹", font=FONT_COND, size=21.0, bold=True, color=C_WHITE)
    add_txt(s6t, 9.12, 5.80, 3.70, 0.94,
            "Kutub closed-loop tercepat (−12,13 s⁻¹) masih lebih lambat dari lebar pita aktuator T200 yang diasumsikan (−20 s⁻¹ dari τ_m = 0,05 s); ini perbandingan model, bukan jaminan stabilitas aktuator nyata.",
            font=FONT_BODY, size=9.0, color=RGBColor(226, 232, 240), line_sp=1.12)

    # =========================================================================
    # SLIDE 7: TAHAP 7A — UJI HOVERING & 360 TES ACAK MONTE CARLO
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    set_full_bg_image(s7, bg_light)
    add_chamfer_banner(
        s7, "TAHAP 7A: UJI DIAM (HOVERING) & 60 KONDISI ACAK",
        subtitle_right="Pemisahan Fase Menyelam (0–10 s) vs Diam Murni (10–30 s)",
        source_stamp="tahap 7 - uji 6 pengendali/data uji hovering.xlsx (Sheet 1–4)  &  uji hovering 6 kontroler.pdf",
        slide_num=7, total_slides=TOTAL
    )

    # Full-width crisp 3-panel plot (aspect 3.00 -> 12.51 x 4.02 -> zero wasted space!)
    hov_img = os.path.join(FIG_DIR, "hover_07_transient_vs_steadystate_summary.png")
    add_pic_fit(s7, hov_img, 0.42, 1.06, 12.51, 4.02, pad=0.05)

    # Bottom 3 Horizontal Big-Number Blueprint Diagnostic Cards
    h_cards = [
        ("TAHAN ARUS, KABEL & MISMATCH PARAMETER (H0, S2–S4, S7)", "2,67 cm  vs  26,03 cm",
         "Tarik kabel S2: FF+LQR-I 9,75× lebih rapat dari MB-PID (26,03 cm). Arus tetap S3: SSE 0,1 mm. Arus berdenyut S4; mismatch parameter S7 (massa +20%, redaman −20%): uji ketahanan tambahan.",
         C_CARD_OFFWHITE, C_NAVY_BANNER, C_BLUE_HERO),
        ("S9: 60 KONDISI × 6 KONTROLER", "100% Lulus  (Mean 2,81 cm)",
         "S9: 60 kondisi × 6 kontroler = 360 run. FF+LQR-I lulus 60/60 kriteria simulasi (P95 6,02 cm); LQR 21,7%. Ini bukan sertifikasi motor. S2 terpisah: LQR hanyut 1,90 m.",
         C_EMERALD_TINT, C_EMERALD, C_EMERALD),
        ("DERAU SENSOR S8 (DIAM 10–30 S)", "2,09 N/s  vs  28,78 N/s!",
         "Saat sensor berderau (S8), sinyal perintah dorong SMC berosilasi 28,78 N/s (13,8× FF+LQR-I, 2,09 N/s); dampak fisik ke motor belum diuji.",
         C_CRIMSON_TINT, C_CRIMSON, C_CRIMSON),
    ]
    for idx, (ht, hm, hd, hbg, hbd, hmc) in enumerate(h_cards):
        hx = 0.42 + idx * 4.22
        add_rect(s7, hx, 5.20, 4.07, 1.64, hbg, border_c=hbd, border_pt=1.4)
        add_rect(s7, hx, 5.20, 0.08, 1.64, hbd)
        add_txt(s7, hx + 0.16, 5.26, 3.82, 0.26, ht, font=FONT_COND, size=11.6, bold=True, color=hbd)
        add_txt(s7, hx + 0.16, 5.52, 3.82, 0.42, hm, font=FONT_COND, size=19.8, bold=True, color=hmc)
        add_txt(s7, hx + 0.16, 5.96, 3.82, 0.82, hd, font=FONT_BODY, size=8.8, color=C_SLATE_INK, line_sp=1.10)

    # =========================================================================
    # SLIDE 8: TAHAP 7B — UJI GERAK DASAR (M1–M4) & MANUVER 6-DOF (S5–S6)
    # =========================================================================
    s8m = prs.slides.add_slide(blank)
    set_full_bg_image(s8m, bg_light)
    add_chamfer_banner(
        s8m, "TAHAP 7B: UJI GERAK DASAR & MANUVER 6-DOF",
        subtitle_right="Maju (M1), Selam (M2), Putar (M3), 4-DOF (M4), Step (S5) & Heliks (S6)",
        source_stamp="tahap 7 - uji 6 pengendali/data uji manuver.xlsx (Sheet 1–3)  &  uji manuver 6 kontroler.pdf",
        slide_num=8, total_slides=TOTAL
    )

    # Full-width crisp 3-panel plot (aspect 2.95 -> 12.51 x 4.02 -> zero wasted space!)
    man_img = os.path.join(FIG_DIR, "maneuver_07_phase2_summary_comparison.png")
    add_pic_fit(s8m, man_img, 0.42, 1.06, 12.51, 4.02, pad=0.05)

    m_cards = [
        ("BUKTI KERTAS ≈ SIMULASI (M2a)", "29,47 N  vs  29,33 N",
         "Gaya selam M2a berbeda 0,49% dari hitungan Tahap 5A (0,14 N dari 29,33 N). Bablas selam (overshoot) LQR-I dipangkas dari 15,40% ke 0,59%.",
         C_EMERALD_TINT, C_EMERALD, C_EMERALD),
        ("PUNCAK PITCH M1b, M4 & 6-DOF (S5)", "5,98°  vs  38,89° (PID)",
         "Di S5, puncak pitch PID 38,89° & LQR-I 21,92°, sedang FF+LQR-I paling tenang 5,98° (M1b pitch 2,57°, M4 SSE 0,07 cm, saturasi 0% di semua 54 tes).",
         C_CARD_OFFWHITE, C_NAVY_BANNER, C_BLUE_HERO),
        ("TRADE-OFF JUJUR DI SPIRAL HELIKS (S6)", "18,2 cm  |  Yaw 2,68°",
         "MB-PID sedikit lebih rapat posisi di spiral S6 (13,1 vs 18,2 cm), namun FF+LQR-I menang arah yaw S6 (2,68° vs 4,45°), yaw M3b (0,86°), & slew S6 28,1% lebih rendah (2,347 vs 3,264 N/s).",
         C_AMBER_TINT, C_AMBER, C_AMBER),
    ]
    for idx, (mt, mm, md, mbg, mbd, mmc) in enumerate(m_cards):
        mx_c = 0.42 + idx * 4.22
        add_rect(s8m, mx_c, 5.20, 4.07, 1.64, mbg, border_c=mbd, border_pt=1.4)
        add_rect(s8m, mx_c, 5.20, 0.08, 1.64, mbd)
        add_txt(s8m, mx_c + 0.16, 5.26, 3.82, 0.26, mt, font=FONT_COND, size=11.6, bold=True, color=mbd)
        add_txt(s8m, mx_c + 0.16, 5.52, 3.82, 0.42, mm, font=FONT_COND, size=19.8, bold=True, color=mmc)
        add_txt(s8m, mx_c + 0.16, 5.96, 3.82, 0.82, md, font=FONT_BODY, size=8.8, color=C_SLATE_INK, line_sp=1.10)

    # =========================================================================
    # SLIDE 9: TAHAP 7C — VALIDASI SIL 4-WAYPOINT (Dark Subsea Blueprint Style!)
    # =========================================================================
    s9s = prs.slides.add_slide(blank)
    set_full_bg_image(s9s, bg_dark)
    add_chamfer_banner(
        s9s, "TAHAP 7C: VALIDASI SIL 4-WAYPOINT PANTAI SADENG",
        subtitle_right="ROS 2 (20 Hz) + Gazebo + MOOS-IvP + ArduSub SITL (400 Hz)",
        source_stamp="juara dan sil/data final sil dan 5 pilar.xlsx (Sheet 1 & 4)  &  validasi sil dan kesimpulan akhir.pdf",
        dark_mode=True, slide_num=9, total_slides=TOTAL
    )

    # Tight fit for lintasan sil (aspect 1.868 -> 7.65 x 4.22)
    sil_img = os.path.join(BERKAS_DIR, "juara dan sil", "lintasan sil 4 waypoint sadeng.png")
    add_pic_fit(s9s, sil_img, 0.42, 1.08, 7.65, 4.22, pad=0.05, card_bg=C_WHITE, border_c=C_CYAN_GLOW)

    # Bottom-Left Dark Subsea Protocol Telemetry Box
    add_rect(s9s, 0.42, 5.42, 7.65, 1.40, C_NAVY_CARD, border_c=RGBColor(29, 99, 158), border_pt=1.2)
    add_rect(s9s, 0.42, 5.42, 0.08, 1.40, C_CYAN_GLOW)
    add_txt(s9s, 0.60, 5.48, 7.35, 0.28, "PARAMETER LINGKUNGAN UJI SIL KORIDOR BERSIH (IDENTIK 3 MODE)",
            font=FONT_COND, size=11.8, bold=True, color=RGBColor(125, 211, 252))
    add_txt(s9s, 0.60, 5.78, 7.35, 0.96,
            "• Rute Persegi: Start/WP4 (0, 0) ➔ WP1 (24, 0) ➔ WP2 (24, −8) ➔ WP3 (0, −8) ➔ WP4 (0, 0) m + selam 1,50 ➔ 3,00 m.\n"
            "• Gangguan & Akuisisi: Arus Pantai Sadeng Fx = +2,0 N Timur, Fy = +6,0 N Utara; jembatan ros2_moos_bridge.py 20 Hz; RC Effort FF+LQR-I 6,6% (saturasi 0,0%).",
            font=FONT_BODY, size=8.9, color=RGBColor(226, 232, 240), line_sp=1.14)

    # Right Dark Blueprint Glowing Cards
    add_rect(s9s, 8.25, 1.08, 4.68, 1.86, RGBColor(6, 62, 52), border_c=RGBColor(52, 211, 153), border_pt=1.8)
    add_rect(s9s, 8.25, 1.08, 0.10, 1.86, RGBColor(52, 211, 153))
    add_txt(s9s, 8.48, 1.16, 4.30, 0.28, "SATU-SATUNYA TUNTAS PENUH: PROPOSED FF + LQR-I",
            font=FONT_COND, size=12.4, bold=True, color=RGBColor(110, 231, 183))
    add_txt(s9s, 8.48, 1.46, 4.30, 0.50, "4 / 4 Waypoint  •  80,49 Detik",
            font=FONT_COND, size=23.0, bold=True, color=C_WHITE)
    add_txt(s9s, 8.48, 2.00, 4.30, 0.86,
            "Menempel rapi di koridor 24×8 m dengan Cruise CTE cuma 12,1 cm (turun 27,9% dari LQR-I & 74,2% dari PID; simpangan maks 28 cm).",
            font=FONT_BODY, size=9.2, color=RGBColor(226, 232, 240), line_sp=1.12)

    add_rect(s9s, 8.25, 3.06, 4.68, 1.72, C_NAVY_CARD, border_c=RGBColor(248, 113, 113), border_pt=1.4)
    add_rect(s9s, 8.25, 3.06, 0.10, 1.72, RGBColor(248, 113, 113))
    add_txt(s9s, 8.48, 3.14, 4.30, 0.28, "2 PEMBANDING GAGAL TUNTAS (TIMEOUT 260 DETIK)",
            font=FONT_COND, size=12.2, bold=True, color=RGBColor(252, 165, 165))
    add_txt(s9s, 8.48, 3.46, 4.30, 1.24,
            "• Cascaded PID (2/4 WP, CTE 46,8 cm*): Terjebak berputar di antara WP1 & WP2 (Max 1,77 m).\n"
            "• LQR-I 18-State (2/4 WP, CTE 16,7 cm*): Hanyut hingga 12,78 m pada run timeout.",
            font=FONT_BODY, size=9.0, color=RGBColor(241, 245, 249), line_sp=1.13)

    add_rect(s9s, 8.25, 4.82, 4.68, 2.00, C_NAVY_CARD, border_c=C_CYAN_GLOW, border_pt=1.3)
    add_rect(s9s, 8.25, 4.82, 0.10, 2.00, C_CYAN_GLOW)
    add_txt(s9s, 8.48, 4.89, 4.30, 0.28, "BATAS INTERPRETASI CTE, KEDALAMAN & EKF",
            font=FONT_COND, size=12.2, bold=True, color=C_CYAN_GLOW)
    add_txt(s9s, 8.48, 5.19, 4.30, 1.56,
            "• Depth RMSE (5,7 cm vs 2,5–2,7 cm): Kanal selam ditimpa PID identik oleh modul control_arbiter, & misi FF+LQR-I 3× lebih singkat (80,5 s vs 260 s).\n"
            "• *CTE dihitung hanya pada lintasan yang ditempuh; dua run timeout tidak sebanding sebagai misi lengkap.\n"
            "• NavEKF3: lonjakan Run 2–3 = artefak teleport SITL; Run 1 tanpa reset stabil 0,1906 m.",
            font=FONT_BODY, size=8.4, color=RGBColor(226, 232, 240), line_sp=1.10)

    # =========================================================================
    # SLIDE 10: PARETO FRONTIER 2D — KETELITIAN VS KEHALUSAN MOTOR FISIK
    # =========================================================================
    sp = prs.slides.add_slide(blank)
    set_full_bg_image(sp, bg_light)
    add_chamfer_banner(
        sp, "KURVA PARETO FRONTIER: AKURASI VS KEHALUSAN",
        subtitle_right="Trade-off simulasi; ambang 5 N/s bukan batas keselamatan",
        source_stamp="grafik Pareto digambar ulang dari data final sil dan 5 pilar.xlsx (Sheet 2)",
        slide_num=10, total_slides=TOTAL
    )

    # Grafik Pareto digambar ulang dari Excel (docs/make_pareto_figure.py) agar
    # legenda "Zona Aman/Risiko" yang tak pernah diuji tidak ikut tercetak.
    par_img = os.path.join(ASSET_DIR, "pareto_tanpa_label_aman.png")
    _here = os.path.dirname(os.path.abspath(__file__))
    if _here not in sys.path:
        sys.path.insert(0, _here)
    from make_pareto_figure import main as _build_pareto
    _build_pareto()
    add_pic_fit(sp, par_img, 0.42, 1.08, 8.15, 3.40, pad=0.05)

    # Bottom-Left: 2 Coordinate Breakdown Cards for the 2 Subplots
    add_rect(sp, 0.42, 4.62, 3.98, 2.20, C_CARD_OFFWHITE, border_c=C_BLUE_ICON, border_pt=1.3)
    add_rect(sp, 0.42, 4.62, 0.08, 2.20, C_BLUE_ICON)
    add_txt(sp, 0.58, 4.70, 3.72, 0.28, "PLOT 1: PARETO HOVERING (S8 SLEW vs S9 P95)",
            font=FONT_COND, size=11.6, bold=True, color=C_BLUE_ICON)
    add_txt(sp, 0.58, 5.02, 3.72, 1.72,
            "• Proposed FF+LQR-I: (2,09 N/s ; 6,0 cm) — Siku Ideal!\n"
            "• 18-State LQR-I: (1,97 N/s ; 15,6 cm) — 2,6× kalah rapat\n"
            "• MB-PID & PID: (3,13 ; 9,1 cm) & (3,29 ; 9,8 cm) — Terdominasi\n"
            "• Std LQR: (1,14 N/s ; 139,2 cm) — Hanyut\n"
            "• SMC: (28,78 N/s ; 3,6 cm) — Slew tinggi!",
            font=FONT_BODY, size=8.5, color=C_SLATE_INK, line_sp=1.15)

    add_rect(sp, 4.59, 4.62, 3.98, 2.20, C_EMERALD_TINT, border_c=C_EMERALD, border_pt=1.3)
    add_rect(sp, 4.59, 4.62, 0.08, 2.20, C_EMERALD)
    add_txt(sp, 4.75, 4.70, 3.72, 0.28, "PLOT 2: PARETO MANUVER (S8 SLEW vs RERATA F2)",
            font=FONT_COND, size=11.6, bold=True, color=C_EMERALD)
    add_txt(sp, 4.75, 5.02, 3.72, 1.72,
            "• Proposed FF+LQR-I: (2,09 N/s ; 7,6 cm) — Siku Ideal!\n"
            "• 18-State LQR-I: (1,97 N/s ; 31,3 cm) — galat 4,1× lebih besar\n"
            "• MB-PID: (3,13 N/s ; 5,8 cm) — posisi lebih rapat, slew 50% lebih kasar\n"
            "• Conv. PID: (3,29 N/s ; 23,4 cm) — Terdominasi penuh\n"
            "• SMC: (28,78 N/s ; 1,7 cm) — slew tinggi; perlu uji fisik",
            font=FONT_BODY, size=8.5, color=C_SLATE_INK, line_sp=1.15)

    add_chamfer_callout(
        sp, 8.75, 1.08, 4.18, 1.80,
        "Cara Baca Kurva Pareto (Kiri-Bawah Ideal):",
        "Sumbu X: slew S8; sumbu Y: galat posisi. Warna & garis 5 N/s pada grafik hanyalah panduan grafik, bukan batas aman terverifikasi.",
        fill_c=C_NAVY_BANNER, head_c=C_CYAN_GLOW, border_c=C_CYAN_GLOW
    )
    add_chamfer_callout(
        sp, 8.75, 3.05, 4.18, 1.80,
        "Titik Siku Terbaik (Proposed FF + LQR-I):",
        "Siku Pareto: hovering 6,0 cm, manuver 7,6 cm dan slew S8 2,09 N/s. Keamanan aktuator belum dibuktikan; garis 5 N/s bukan ambang tervalidasi.",
        fill_c=RGBColor(6, 78, 59), head_c=RGBColor(110, 231, 183), border_c=C_EMERALD
    )
    add_chamfer_callout(
        sp, 8.75, 5.02, 4.18, 1.80,
        "Slew Tinggi pada SMC:",
        "SMC terlempar jauh ke kanan di 28,78 N/s (13,8× lebih kasar), sementara MB-PID & Conv. PID terdominasi pada grafik hovering.",
        fill_c=C_CRIMSON_DARK, head_c=RGBColor(252, 165, 165), border_c=C_CRIMSON
    )

    # =========================================================================
    # SLIDE 11: MATRIKS DIAGNOSTIK 6 PENGENDALI & SKOR 5 PILAR
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    set_full_bg_image(s11, bg_light)
    add_chamfer_banner(
        s11, "MATRIKS DIAGNOSTIK 6 PENGENDALI & SKOR 5 PILAR",
        subtitle_right="Sintesis Objektif Hovering (7A) + Manuver (7B) + SIL (7C)",
        source_stamp="juara dan sil/data final sil dan 5 pilar.xlsx (Sheet 2 & Sheet 3)  &  validasi sil dan kesimpulan akhir.pdf",
        slide_num=11, total_slides=TOTAL
    )

    mx, my, mw, mh = 0.42, 1.08, 12.50, 3.88
    add_rect(s11, mx, my, mw, mh, C_WHITE, border_c=C_NAVY_BANNER, border_pt=1.8)
    add_rect(s11, mx, my, mw, 0.50, C_NAVY_BANNER)

    col_defs = [
        (0.52, 2.35, "ARSITEKTUR KENDALI", PP_ALIGN.LEFT),
        (2.95, 1.85, "Pilar 1: Hover\n& Tarik Kabel", PP_ALIGN.CENTER),
        (4.88, 1.85, "Pilar 2: S9\n60 kondisi × 6", PP_ALIGN.CENTER),
        (6.81, 1.85, "Pilar 3: Gerak\nManuver 6-DOF", PP_ALIGN.CENTER),
        (8.74, 1.85, "Pilar 4:\nSikap & Pitch", PP_ALIGN.CENTER),
        (10.67, 1.15, "Pilar 5:\nKehalusan", PP_ALIGN.CENTER),
        (11.86, 1.00, "SKOR 5 PILAR\n& SIL", PP_ALIGN.CENTER),
    ]
    for cx, cw_col, chdr, cal in col_defs:
        add_txt(s11, cx, my + 0.03, cw_col, 0.44, chdr, font=FONT_COND, size=10.6, bold=True,
                color=C_CYAN_GLOW if "SKOR" in chdr else C_WHITE, align=cal, valign=MSO_ANCHOR.MIDDLE)

    matrix_data = [
        # (nama, sub, skor_pilar1..5, teks1..5, skor_total, status)
        ("Proposed FF + LQR-I", "Pareto: YA (Knee-Point)",
         (85.34, 69.23, 65.82, 72.09, 63.96),
         ("S2: 2,67 cm", "Lulus 100%", "Rerata 7,6 cm", "S5 5,98°", "2,09 N/s"),
         "71,3", "4/4 WP SIL", C_CYAN_TINT, C_BLUE_HERO, C_EMERALD),
        ("Model-Based SMC", "Pareto: YA (Ekstrem)",
         (65.22, 66.12, 90.07, 78.59, 10.26),
         ("S2: 8,17 cm", "Lulus 100%", "Rerata 1,7 cm", "S5 21,27°", "28,8 N/s!"),
         "62,0", "Tidak diuji SIL", C_WHITE, C_BLUE_ICON, C_CRIMSON),
        ("MB-PID (Wu 2018)", "Pareto: Terdominasi (hover)",
         (45.97, 51.74, 69.76, 64.71, 47.85),
         ("S2: 26,0 cm", "Lulus 100%", "Rerata 5,8 cm", "S5 11,29°", "3,13 N/s"),
         "56,0", "Tidak diuji SIL", RGBColor(246, 249, 252), C_BLUE_ICON, C_AMBER),
        ("18-State LQR-I", "Pareto: YA (Lamban)",
         (70.82, 45.01, 38.44, 36.62, 68.60),
         ("S2: 7,57 cm", "Lulus 100%", "Rerata 31,3 cm", "S5 21,92°", "1,97 N/s"),
         "51,9", "2/4 Timeout", C_WHITE, C_BLUE_ICON, C_SLATE_SUB),
        ("Conventional PID", "Pareto: Terdominasi (2 panel)",
         (35.56, 50.14, 45.20, 50.86, 50.92),
         ("S2: 24,8 cm", "Lulus 100%", "Rerata 23,4 cm", "S5 38,89°", "3,29 N/s"),
         "46,5", "2/4 Timeout", RGBColor(246, 249, 252), C_SLATE_MUTED, C_SLATE_SUB),
        ("Std 12-State LQR", "Tanpa Aksi Integral",
         (9.18, 1.27, 26.57, 27.35, 82.06),
         ("S2: 1,90 m!", "Lulus 21,7%!", "Rerata 56,4 cm", "S5 18,37°", "1,14 N/s"),
         "29,3", "Tidak diuji SIL", C_WHITE, C_CRIMSON, C_CRIMSON),
    ]

    ry = my + 0.52
    rh = 0.555
    for idx, row in enumerate(matrix_data):
        (rname, rsub, scores, texts, sc, st_sil, rbg, pcol, scol) = row
        add_rect(s11, mx + 0.02, ry, mw - 0.04, rh, rbg, border_c=C_BORDER_CAD, border_pt=0.6)
        add_txt(s11, 0.52, ry + 0.04, 2.35, 0.26, rname, font=FONT_COND, size=11.5, bold=True, color=C_NAVY_BANNER)
        add_txt(s11, 0.52, ry + 0.29, 2.35, 0.22, rsub, font=FONT_BODY, size=8.0, color=C_SLATE_SUB)

        for col_i, ((bx, bw), sval, btxt) in enumerate(zip(
            [(3.12, 1.50), (5.05, 1.50), (6.98, 1.50), (8.91, 1.50), (10.72, 1.04)],
            scores, texts,
        )):
            is_motor = (col_i == 4)
            # Bar mengikuti skor pilar apa adanya (0-100), bukan tingkat bulat.
            bar_c = pcol if not is_motor else (C_EMERALD if sval >= 50 else C_CRIMSON)
            add_score_bar(s11, bx, ry + 0.09, bw, 0.14, sval, bar_c)
            add_txt(s11, bx - 0.14, ry + 0.27, bw + 0.28, 0.24,
                    f"{btxt} ({sval:.1f})".replace(".", ","),
                    font=FONT_BODY, size=7.8,
                    bold=(idx == 0), color=C_CRIMSON if (is_motor and sval < 50) else C_SLATE_INK,
                    align=PP_ALIGN.CENTER)

        add_txt(s11, 11.84, ry + 0.04, 1.04, 0.26, sc, font=FONT_COND, size=13.0, bold=True, color=C_NAVY_BANNER, align=PP_ALIGN.CENTER)
        add_txt(s11, 11.84, ry + 0.29, 1.04, 0.22, st_sil, font=FONT_BODY, size=8.0, bold=True, color=scol, align=PP_ALIGN.CENTER)
        ry += rh

    add_rect(s11, 6.45, 4.96, 0.03, 0.28, C_NAVY_BANNER)

    add_rect(s11, 0.42, 5.12, 5.90, 1.72, C_TEAL_SOFT, border_c=C_TEAL_LINE, border_pt=1.8)
    add_txt(s11, 0.60, 5.20, 5.55, 0.34, "Kandidat Utama Uji Kolam: Proposed FF + LQR-I",
            font=FONT_COND, size=14.0, bold=True, color=C_NAVY_BANNER)
    add_txt(s11, 0.60, 5.56, 5.55, 0.66,
            "Angka dalam kurung = skor pilar /100; panjang bar proporsional. Susunan pilar: "
            "1) H0b, S3, SSE S3, S2 · 2) S7 + MC × %lulus · 3) M1b–S6 · 4) pitch S3, M1b, S5 · 5) slew S8 70% + S6 30%.",
            font=FONT_BODY, size=8.4, color=C_SLATE_SUB, line_sp=1.12)
    add_txt(s11, 0.60, 6.22, 5.55, 0.56,
            "Titik siku Pareto: akurasi tahan arus/kabel terbaik, pitch S5 5,98°, slew S8 2,09 N/s, satu-satunya 4/4 WP SIL.",
            font=FONT_BODY, size=9.2, color=C_SLATE_INK, line_sp=1.12)

    add_rect(s11, 6.52, 5.12, 6.40, 0.96, RGBColor(235, 241, 248), border_c=C_NAVY_BANNER, border_pt=1.2)
    add_txt(s11, 6.68, 5.18, 6.10, 0.28, "Kandidat Cadangan: Model-Based PID — Wu 2018 (Skor 56,0)",
            font=FONT_COND, size=12.5, bold=True, color=C_NAVY_BANNER)
    add_txt(s11, 6.68, 5.46, 6.10, 0.56,
            "Justifikasi: Unggul tipis di jalur spiral S6 (13,1 cm) tanpa perlu solver matriks CARE, cocok sebagai cadangan meski kalah 9,75× pada tarik kabel S2.",
            font=FONT_BODY, size=9.0, color=C_SLATE_INK)

    add_rect(s11, 6.52, 6.16, 6.40, 0.68, C_CRIMSON_DARK, border_c=C_CRIMSON, border_pt=1.2)
    add_txt(s11, 6.68, 6.20, 6.12, 0.60,
            "Catatan MIL: SMC mencatat slew S8 28,78 N/s; perlu uji aktuator. "
            "LQR hanyut 1,90 m pada S2 dan lulus 21,7% pada S9; SMC & LQR belum diuji SIL.",
            font=FONT_BODY, size=8.5, bold=True, color=RGBColor(254, 226, 226), valign=MSO_ANCHOR.MIDDLE)

    # =========================================================================
    # SLIDE 12: CORONG VALIDASI 5-GERBANG & LANGKAH UJI FISIK
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    set_full_bg_image(s12, bg_dark)
    add_chamfer_banner(
        s12, "CORONG SELEKSI & LANGKAH TRANSISI UJI KOLAM",
        subtitle_right="Simulasi Tahap 4–7 Selesai ➔ Komisioning Perangkat Keras",
        source_stamp="ArduPilot: AP_Motors6DOF.h (SUB_FRAME_VECTORED_6DOF=2) | 20 grafik hover/maneuver/SIL 300 DPI",
        dark_mode=True, slide_num=12, total_slides=TOTAL
    )

    s12.shapes.add_picture(funnel_png, Inches(0.46), Inches(1.04), width=Inches(12.40), height=Inches(2.75))

    strips = [
        (icons["go"], "1. Alokasi Frame 8 Motor:",
         "ArduSub FRAME_CONFIG = 2: Vectored_6DOF. Verifikasi urutan, arah motor dan mixer di bench; tidak otomatis identik dengan T⁺.", False),
        (icons["cpu"], "2. Komputer Pendamping & Gain:",
         "Jalankan node FF + LQR-I di Raspberry Pi 4 / Jetson minimal 20–50 Hz (MAVLink2) lalu validasi latensi dan gain bertahap pada pengujian terkendali.", False),
        (icons["compass"], "3. Komisioning Tanda Sumbu:",
         "Verifikasi arah dorong roll, pitch, yaw, & selam (transformasi ENU/FLU <-> NED/FRD) di kolam dangkal & periksa pengaruh arbiter pada kanal heave.", False),
        (icons["radar"], "4. Keputusan Akhir & Sensor:",
         "Proposed FF + LQR-I dikunci sebagai Kandidat Utama Uji Kolam; untuk misi jauh Pantai Sadeng wajib gabungkan DVL + USBL ke NavEKF3.", True),
    ]
    for i, (sic, shead, sbody, is_final) in enumerate(strips):
        sy = 3.92 + i * 0.75
        sbg = RGBColor(10, 56, 74) if is_final else C_NAVY_CARD
        sbd = C_CYAN_GLOW if is_final else RGBColor(29, 99, 158)
        bw_pt = 2.0 if is_final else 1.1
        add_rect(s12, 0.46, sy, 12.40, 0.66, sbg, border_c=sbd, border_pt=bw_pt)
        s12.shapes.add_picture(sic, Inches(0.58), Inches(sy + 0.07), width=Inches(0.52), height=Inches(0.52))
        tb = s12.shapes.add_textbox(Inches(1.22), Inches(sy + 0.06), Inches(11.50), Inches(0.54))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        r1 = p.add_run()
        r1.text = f"{shead} "
        r1.font.name = FONT_COND
        r1.font.size = Pt(12.5)
        r1.font.bold = True
        r1.font.color.rgb = C_CYAN_GLOW if is_final else RGBColor(125, 211, 252)
        r2 = p.add_run()
        r2.text = sbody
        r2.font.name = FONT_BODY
        r2.font.size = Pt(10.2)
        r2.font.bold = False
        r2.font.color.rgb = C_WHITE

    prs.save(OUT_PPTX)
    print(f"[OK] Saved Blueprint PPTX: {OUT_PPTX}")

    subprocess.run(
        ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", BERKAS_DIR, OUT_PPTX],
        check=True
    )
    print(f"[OK] Saved Blueprint PDF : {OUT_PDF}")

    os.makedirs(REPORTS_DIR, exist_ok=True)
    shutil.copy2(OUT_PPTX, os.path.join(REPORTS_DIR, os.path.basename(OUT_PPTX)))
    shutil.copy2(OUT_PDF, os.path.join(REPORTS_DIR, os.path.basename(OUT_PDF)))
    print(f"[OK] Synced PPTX & PDF   : {REPORTS_DIR}")

    audit_dir = "/tmp/slide_blueprint_audit"
    os.makedirs(audit_dir, exist_ok=True)
    for f in os.listdir(audit_dir):
        os.remove(os.path.join(audit_dir, f))
    subprocess.run(["pdftoppm", "-png", "-r", "150", OUT_PDF, os.path.join(audit_dir, "slide")], check=True)
    print(f"[OK] Rendered {TOTAL} PNGs in : {audit_dir}")


if __name__ == "__main__":
    build_blueprint_deck()
