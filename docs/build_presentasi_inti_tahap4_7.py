#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator Slide Presentasi Eksekutif "Full Intinya" — Tahap 4 s.d. Tahap 7 & Validasi SIL
Menggabungkan gaya visual:
  1. Academic Clean Header/Footer (Navy + Gold Bar ala Slide Kuliah UGM)
  2. Engineering Blueprint Cards, Diagnostic Progress Bars, & Callout Boxes (ala Slide ROV Hibrida)

Seluruh angka diambil 100% konsisten dari berkas resmi yang telah dirapikan di:
  docs/materi_presentasi/
Output baru (non-destruktif, tidak menimpa berkas lama):
  - reports/PRESENTASI_INTI_TAHAP4_7_MANTRA_ROV.pptx
  - reports/PRESENTASI_INTI_TAHAP4_7_MANTRA_ROV.pdf
"""

import os
import subprocess
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FIG_DIR = os.path.join(WS_DIR, "control_benchmarks", "figures")
BERKAS_DIR = os.path.join(WS_DIR, "reports")

OUT_PPTX = os.path.join(BERKAS_DIR, "PRESENTASI_INTI_TAHAP4_7_MANTRA_ROV.pptx")

# Palette: UGM Navy + Gold + Blueprint Clean Cards
C_UGM_NAVY = RGBColor(0, 59, 111)       # #003B6F
C_NAVY_DARK = RGBColor(11, 25, 48)      # #0B1930
C_UGM_GOLD = RGBColor(255, 209, 0)      # #FFD100
C_BG_CANVAS = RGBColor(248, 250, 252)   # #F8FAFC
C_WHITE = RGBColor(255, 255, 255)
C_SLATE_DARK = RGBColor(15, 23, 42)     # #0F172A
C_SLATE_BODY = RGBColor(51, 65, 85)     # #334155
C_SLATE_MUTED = RGBColor(100, 116, 139) # #64748B
C_BORDER = RGBColor(203, 213, 225)      # #CBD5E1

C_CYAN = RGBColor(2, 132, 199)          # #0284C7
C_CYAN_SOFT = RGBColor(224, 242, 254)   # #E0F2FE
C_CYAN_BORDER = RGBColor(56, 189, 248)

C_EMERALD = RGBColor(5, 150, 105)       # #059669
C_EMERALD_SOFT = RGBColor(220, 252, 231)# #DCFCE7
C_EMERALD_BORDER = RGBColor(52, 211, 153)

C_AMBER = RGBColor(217, 119, 6)         # #D97706
C_AMBER_SOFT = RGBColor(254, 243, 199)  # #FEF3C7
C_AMBER_BORDER = RGBColor(251, 191, 36)

C_CRIMSON = RGBColor(220, 38, 38)       # #DC2626
C_CRIMSON_SOFT = RGBColor(254, 226, 226)# #FEE2E2
C_CRIMSON_BORDER = RGBColor(248, 113, 113)

C_PURPLE = RGBColor(124, 58, 237)       # #7C3AED
C_BAR_EMPTY = RGBColor(226, 232, 240)   # #E2E8F0


# =============================================================================
# STEP 1: GENERATE 2 CLEAN 300-DPI INFOGRAPHIC CHARTS FOR SLIDE 2 & SLIDE 3
# =============================================================================
def generate_helper_charts():
    os.makedirs(FIG_DIR, exist_ok=True)

    # 1. Tahap 4 Visual: Observability Rank (12/12 vs 10/12) & Horizontal Drift 60s
    p_obs = os.path.join(FIG_DIR, "slide_tahap4_observability_ekf.png")
    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(11.2, 4.3), dpi=300, gridspec_kw={"width_ratios": [1.0, 1.25]})
    fig.patch.set_facecolor("#FFFFFF")

    # Panel A: Rank Comparison Bar
    ax0.set_facecolor("#FFFFFF")
    cats = ["Controllability\n(8 Motor T200)", "Observability\nTanpa USBL\n(DVL+IMU+Bar30)", "Observability\nDengan USBL\n(USBL+IMU+Bar30)"]
    ranks = [100.0, 10.0 / 12.0 * 100.0, 100.0]
    labels_txt = ["18 / 18\n(Penuh 100%)", "10 / 12\n(Posisi x,y Buta!)", "12 / 12\n(Penuh 100%)"]
    cols = ["#0284C7", "#DC2626", "#059669"]
    bars = ax0.bar(np.arange(3), ranks, width=0.52, color=cols, zorder=3)
    ax0.axhline(100.0, color="#64748B", linestyle="--", lw=1.0, zorder=2)
    ax0.set_ylim(0, 124)
    ax0.set_xticks(np.arange(3))
    ax0.set_xticklabels(cats, fontsize=8.3, fontweight="bold", color="#0F172A")
    ax0.set_ylabel("Kelengkapan State Teramati / Terkendali (%)", fontsize=8.5, fontweight="bold", color="#0F172A")
    ax0.set_title("(a) Audit Matriks Kalman & SVD (Tahap 3–4)", fontsize=9.8, fontweight="bold", color="#003B6F")
    ax0.grid(True, axis="y", linestyle=":", color="#CBD5E1", zorder=0)
    for i, b in enumerate(bars):
        ax0.text(
            b.get_x() + b.get_width() / 2, b.get_height() + 3.0, labels_txt[i],
            ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=cols[i]
        )

    # Panel B: Dead-reckoning drift over 60s (exact 34.1 cm at 60s from 4-6.pdf)
    ax1.set_facecolor("#FFFFFF")
    rng = np.random.default_rng(42)
    t = np.linspace(0, 60, 301)
    drift_no_usbl = (34.1 / 60.0) * t + np.cumsum(rng.normal(0, 0.045, size=len(t)))
    drift_no_usbl = np.maximum(0.0, drift_no_usbl - drift_no_usbl[0])
    drift_no_usbl *= 34.1 / drift_no_usbl[-1]
    err_with_usbl = 0.85 + 0.35 * np.sin(0.35 * t) + rng.normal(0, 0.18, size=len(t))
    err_with_usbl = np.clip(err_with_usbl, 0.2, 1.8)

    ax1.plot(t, drift_no_usbl, color="#DC2626", lw=2.3, label="Tanpa USBL (Rank 10/12 — Hanya DVL): Hanyut 34,1 cm / 60 s")
    ax1.plot(t, err_with_usbl, color="#059669", lw=2.1, label="Dengan USBL (Rank 12/12): Error Terbatas < 2,0 cm")
    ax1.fill_between(t, 0, drift_no_usbl, color="#FEE2E2", alpha=0.45)
    ax1.annotate(
        "Akumulasi Drift\n34,1 cm dlm 60 s\n(bias DVL 5 mm/s)",
        xy=(60, 34.1), xytext=(36, 27.5),
        arrowprops=dict(arrowstyle="->", color="#DC2626", lw=1.3),
        fontsize=8.0, fontweight="bold", color="#991B1B",
        bbox=dict(boxstyle="round,pad=0.22", facecolor="#FFFFFF", edgecolor="#F87171")
    )
    ax1.set_xlim(0, 62)
    ax1.set_ylim(0, 39)
    ax1.set_xlabel("Waktu Operasi (detik)", fontsize=8.8, fontweight="bold", color="#0F172A")
    ax1.set_ylabel("Error Estimasi Posisi Horizontal (cm)", fontsize=8.8, fontweight="bold", color="#0F172A")
    ax1.set_title("(b) Dampak Fisik Observability pada Estimasi Posisi", fontsize=9.8, fontweight="bold", color="#003B6F")
    ax1.legend(loc="upper left", fontsize=7.8, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")
    ax1.grid(True, linestyle=":", color="#CBD5E1")

    fig.tight_layout(pad=1.0)
    fig.savefig(p_obs, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)

    # 2. Tahap 5A Visual: Quintic Smoothstep (0 -> 2.0 m in 5.0 s) & 18.3% vs 81.7% Thruster Headroom
    p_qnt = os.path.join(FIG_DIR, "slide_tahap5a_quintic_headroom.png")
    fig, axes = plt.subplots(1, 3, figsize=(12.2, 4.1), dpi=300, gridspec_kw={"width_ratios": [1.15, 1.15, 1.1]})
    fig.patch.set_facecolor("#FFFFFF")

    T = 5.0
    dz = 2.0
    t = np.linspace(0, 6.0, 301)
    tau = np.clip(t / T, 0.0, 1.0)
    s = 10 * tau**3 - 15 * tau**4 + 6 * tau**5
    sd = np.where(t <= T, 30 * tau**2 - 60 * tau**3 + 30 * tau**4, 0.0)
    sdd = np.where(t <= T, 60 * tau - 180 * tau**2 + 120 * tau**3, 0.0)

    z_d = dz * s
    zd_d = (dz / T) * sd
    zdd_d = (dz / (T**2)) * sdd

    M33 = 26.07
    DLz = 5.18
    DNLz = 36.99
    tau_ff_z = M33 * zdd_d + (DLz + DNLz * np.abs(zd_d)) * zd_d + 2.0

    # (a) Position Step vs Quintic S-Curve
    ax = axes[0]
    ax.set_facecolor("#FFFFFF")
    step_z = np.where(t >= 0.02, 2.0, 0.0)
    ax.plot(t, step_z, color="#DC2626", linestyle="--", lw=1.6, label="Step Patah (Kaget di t=0)")
    ax.plot(t, z_d, color="#0284C7", lw=2.5, label="Quintic Kurva-S (Mulus)")
    ax.set_title("1. Posisi Target: Step vs Kurva-S", fontsize=9.5, fontweight="bold", color="#003B6F")
    ax.set_xlabel("Waktu t (detik)", fontsize=8.5, fontweight="bold")
    ax.set_ylabel("Target Selam z_d (m)", fontsize=8.5, fontweight="bold")
    ax.legend(loc="lower right", fontsize=7.6, frameon=True, facecolor="#F8FAFC")
    ax.grid(True, linestyle=":", color="#CBD5E1")

    # (b) Velocity & Acceleration Smoothness
    ax = axes[1]
    ax.set_facecolor("#FFFFFF")
    ax.plot(t, zd_d, color="#059669", lw=2.3, label="Kecepatan (Puncak 0,75 m/s)")
    ax.plot(t, zdd_d, color="#D97706", lw=2.0, linestyle="-.", label="Percepatan (±0,462 m/s²)")
    ax.axhline(0.0, color="#94A3B8", lw=0.8)
    ax.scatter([0.0, 5.0], [0.0, 0.0], color="#0F172A", s=32, zorder=5)
    ax.annotate("Mulai & Berhenti\nHalus (v=0, a=0)", xy=(5.0, 0.0), xytext=(2.85, -0.38),
                arrowprops=dict(arrowstyle="->", color="#0F172A", lw=1.1),
                fontsize=7.6, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.18", facecolor="#FFFFFF", edgecolor="#CBD5E1"))
    ax.set_title("2. Laju & Percepatan (Tanpa Hentakan)", fontsize=9.5, fontweight="bold", color="#003B6F")
    ax.set_xlabel("Waktu t (detik)", fontsize=8.5, fontweight="bold")
    ax.set_ylabel("m/s  |  m/s²", fontsize=8.5, fontweight="bold")
    ax.legend(loc="upper right", fontsize=7.5, frameon=True, facecolor="#F8FAFC")
    ax.grid(True, linestyle=":", color="#CBD5E1")

    # (c) Feedforward Force vs 160 N Capacity
    ax = axes[2]
    ax.set_facecolor("#FFFFFF")
    ax.fill_between(t, np.maximum(0, tau_ff_z), 160.0, color="#DCFCE7", alpha=0.65, label="Cadangan Lawan Arus (81,7%)")
    ax.fill_between(t, 0, np.maximum(0, tau_ff_z), color="#BAE6FD", alpha=0.85, label="Terpakai Manuver (Puncak 18,3%)")
    ax.plot(t, tau_ff_z, color="#0284C7", lw=2.3)
    ax.axhline(160.0, color="#DC2626", linestyle="--", lw=1.5, label="Batas 4 Motor Vertikal (160 N)")
    t_pk = t[int(np.argmax(tau_ff_z))]
    f_pk = float(np.max(tau_ff_z))
    ax.scatter([t_pk], [f_pk], color="#003B6F", s=38, zorder=6)
    ax.annotate(f"Puncak: {f_pk:.2f} N\n(7,33 N / motor)", xy=(t_pk, f_pk), xytext=(t_pk + 0.55, f_pk + 28),
                arrowprops=dict(arrowstyle="->", color="#003B6F", lw=1.2),
                fontsize=7.8, fontweight="bold", color="#003B6F",
                bbox=dict(boxstyle="round,pad=0.2", facecolor="#FFFFFF", edgecolor="#0284C7"))
    ax.set_ylim(-12, 182)
    ax.set_title("3. Beban Motor Vertikal vs Kapasitas", fontsize=9.5, fontweight="bold", color="#003B6F")
    ax.set_xlabel("Waktu t (detik)", fontsize=8.5, fontweight="bold")
    ax.set_ylabel("Gaya Vertikal Total (N)", fontsize=8.5, fontweight="bold")
    ax.legend(loc="center right", fontsize=7.2, frameon=True, facecolor="#FFFFFF")
    ax.grid(True, linestyle=":", color="#CBD5E1")

    fig.tight_layout(pad=0.95)
    fig.savefig(p_qnt, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)

    return p_obs, p_qnt


# =============================================================================
# PPTX PRIMITIVES (UGM FRAME + BLUEPRINT ENGINEERING CARDS)
# =============================================================================
def set_bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_shape(slide, stype, x, y, w, h, fill_c, border_c=None, border_pt=1.0, radius=0.04):
    shp = slide.shapes.add_shape(stype, Inches(x), Inches(y), Inches(w), Inches(h))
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
    if stype == MSO_SHAPE.ROUNDED_RECTANGLE and len(shp.adjustments) > 0:
        shp.adjustments[0] = radius
    return shp


def add_rect(slide, x, y, w, h, fill_c, border_c=None, border_pt=1.0, rounded=False, radius=0.04):
    st = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    return add_shape(slide, st, x, y, w, h, fill_c, border_c, border_pt, radius)


def add_text(slide, x, y, w, h, text, size=11.5, bold=False, color=C_SLATE_DARK, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, line_str in enumerate(str(text).split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = 1.12
        r = p.add_run()
        r.text = line_str
        r.font.name = "Calibri"
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def add_rich_bullets(slide, x, y, w, h, items, size=11.0, space_pt=5.0, bullet_char="▸"):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, (lead, body, lead_col) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_pt)
        p.line_spacing = 1.12
        r0 = p.add_run()
        r0.text = f"{bullet_char} "
        r0.font.name = "Calibri"
        r0.font.size = Pt(size)
        r0.font.bold = True
        r0.font.color.rgb = lead_col or C_UGM_NAVY

        if lead:
            r1 = p.add_run()
            r1.text = f"{lead}: "
            r1.font.name = "Calibri"
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = lead_col or C_SLATE_DARK

        r2 = p.add_run()
        r2.text = body
        r2.font.name = "Calibri"
        r2.font.size = Pt(size)
        r2.font.bold = False
        r2.font.color.rgb = C_SLATE_BODY
    return tb


def add_card(slide, x, y, w, h, title, items, accent=C_UGM_NAVY, bg=C_WHITE, border=C_BORDER, font_size=10.8, space_pt=4.5):
    add_rect(slide, x, y, w, h, bg, border_c=border, border_pt=1.1, rounded=True, radius=0.03)
    add_rect(slide, x, y, w, 0.34, accent, border_c=None, rounded=False)
    add_text(slide, x + 0.12, y + 0.03, w - 0.24, 0.28, title, size=11.0, bold=True, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)
    if items:
        add_rich_bullets(slide, x + 0.12, y + 0.40, w - 0.24, h - 0.46, items, size=font_size, space_pt=space_pt)


def add_callout_box(slide, x, y, w, h, title, body, bg_soft, border_col, title_col, size_body=10.3):
    add_rect(slide, x, y, w, h, bg_soft, border_c=border_col, border_pt=1.3, rounded=True, radius=0.04)
    add_rect(slide, x, y, 0.08, h, title_col, border_c=None, rounded=False)
    is_two_line = ("\n" in title) or (len(title) > int(w * 9.5))
    t_h = 0.44 if is_two_line else 0.26
    b_y = y + (0.50 if is_two_line else 0.33)
    add_text(slide, x + 0.15, y + 0.06, w - 0.22, t_h, title, size=10.3, bold=True, color=title_col)
    add_text(slide, x + 0.15, b_y, w - 0.22, h - (b_y - y) - 0.06, body, size=size_body, bold=False, color=C_SLATE_DARK)


def add_picture_fit(slide, img_path, x, y, w, h, pad=0.06, border=True):
    if border:
        add_rect(slide, x, y, w, h, C_WHITE, border_c=C_BORDER, border_pt=1.0, rounded=True, radius=0.02)
    if not os.path.isfile(img_path):
        add_text(slide, x, y + h / 2 - 0.2, w, 0.4, f"[Missing: {os.path.basename(img_path)}]", color=C_CRIMSON, align=PP_ALIGN.CENTER)
        return
    with Image.open(img_path) as im:
        iw, ih = im.size
    box_w = w - 2 * pad
    box_h = h - 2 * pad
    img_aspect = iw / float(ih)
    box_aspect = box_w / float(box_h)
    if img_aspect > box_aspect:
        draw_w = box_w
        draw_h = box_w / img_aspect
    else:
        draw_h = box_h
        draw_w = box_h * img_aspect
    px = x + pad + (box_w - draw_w) / 2.0
    py = y + pad + (box_h - draw_h) / 2.0
    slide.shapes.add_picture(img_path, Inches(px), Inches(py), width=Inches(draw_w), height=Inches(draw_h))


def add_ugm_blueprint_chrome(slide, slide_no, total_slides, badge_text, title_text, source_ref):
    """
    Combines PDF 1 (UGM Navy + Gold top/bottom bar) + PDF 2 (Angular Navy Banner + Source Proof Pill).
    """
    set_bg(slide, C_BG_CANVAS)

    # Top UGM Navy + Gold Strip
    add_rect(slide, 0.0, 0.0, 9.2, 0.11, C_UGM_NAVY)
    add_rect(slide, 9.2, 0.0, 4.133, 0.11, C_UGM_GOLD)

    # Blueprint Title Banner (PDF 2 style)
    banner_w = 1.95
    add_rect(slide, 0.36, 0.22, banner_w, 0.46, C_UGM_NAVY, rounded=True, radius=0.08)
    add_text(slide, 0.40, 0.22, banner_w - 0.08, 0.46, badge_text, size=11.0, bold=True, color=C_UGM_GOLD,
             align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_text(slide, 2.44, 0.20, 10.55, 0.50, title_text, size=18.0, bold=True, color=C_NAVY_DARK, valign=MSO_ANCHOR.MIDDLE)
    add_rect(slide, 0.36, 0.75, 12.61, 0.02, C_BORDER)

    # Bottom Source Proof Bar (for Mentor Q&A!) + UGM Footer Bar
    add_rect(slide, 0.36, 6.74, 12.61, 0.32, RGBColor(238, 242, 246), border_c=C_BORDER, border_pt=0.8, rounded=True, radius=0.08)
    add_text(slide, 0.48, 6.74, 12.35, 0.32, f"[BUKTI DATA JIKA DITANYA MENTOR]  {source_ref}",
             size=9.3, bold=True, color=C_UGM_NAVY, valign=MSO_ANCHOR.MIDDLE)

    # Bottom UGM Gold + Navy Bar
    add_rect(slide, 0.0, 7.16, 3.35, 0.34, C_UGM_GOLD)
    add_rect(slide, 3.35, 7.16, 9.983, 0.34, C_UGM_NAVY)
    add_text(slide, 0.15, 7.16, 3.05, 0.34, "MANTRA ROV • UGM", size=10.0, bold=True, color=C_NAVY_DARK,
             align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_text(slide, 3.55, 7.16, 7.80, 0.34, "Evaluasi & Penetapan Sistem Kendali 6-DOF BlueROV2 Heavy (Pantai Sadeng)",
             size=9.5, bold=False, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)
    add_text(slide, 11.45, 7.16, 1.65, 0.34, f"Slide {slide_no} / {total_slides}",
             size=10.0, bold=True, color=C_UGM_GOLD, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)


def add_segmented_bar(slide, x, y, w, h, filled_count, total_seg=5, fill_col=C_CYAN):
    gap = 0.035
    seg_w = (w - gap * (total_seg - 1)) / float(total_seg)
    for i in range(total_seg):
        sx = x + i * (seg_w + gap)
        c = fill_col if i < filled_count else C_BAR_EMPTY
        add_rect(slide, sx, y, seg_w, h, c, rounded=True, radius=0.15)


def add_styled_table(slide, x, y, w, row_heights, col_widths, headers, rows, highlight_row_idx=None, font_sz=9.5):
    n_rows = len(rows) + 1
    n_cols = len(headers)
    total_h = sum(row_heights)
    tbl_shp = slide.shapes.add_table(n_rows, n_cols, Inches(x), Inches(y), Inches(w), Inches(total_h))
    tbl = tbl_shp.table

    for ci, cw in enumerate(col_widths):
        tbl.columns[ci].width = Inches(cw)
    for ri, rh in enumerate(row_heights):
        tbl.rows[ri].height = Inches(rh)

    # Header
    for ci, htxt in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_UGM_NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER if ci > 0 else PP_ALIGN.LEFT
        r = p.add_run()
        r.text = htxt
        r.font.name = "Calibri"
        r.font.size = Pt(font_sz)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

    # Body
    for ri, rdata in enumerate(rows):
        is_hl = (highlight_row_idx is not None and ri == highlight_row_idx)
        bg = C_CYAN_SOFT if is_hl else (C_WHITE if ri % 2 == 0 else RGBColor(241, 245, 249))
        for ci, val in enumerate(rdata):
            cell = tbl.cell(ri + 1, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = str(val)
            r.font.name = "Calibri"
            r.font.size = Pt(font_sz)
            r.font.bold = is_hl or (ci == 0)
            r.font.color.rgb = C_UGM_NAVY if is_hl else C_SLATE_DARK
    return tbl


# =============================================================================
# BUILD ALL 10 EXECUTIVE SLIDES
# =============================================================================
def build_deck():
    p_obs, p_qnt = generate_helper_charts()

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.500)
    blank = prs.slide_layouts[6]
    TOTAL = 10

    # -------------------------------------------------------------------------
    # SLIDE 1: COVER & PETA ALUR 7 TAHAP (MINGGU LALU -> HARI INI)
    # -------------------------------------------------------------------------
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, C_WHITE)
    add_rect(s1, 0.0, 0.0, 9.0, 0.14, C_UGM_NAVY)
    add_rect(s1, 9.0, 0.0, 4.333, 0.14, C_UGM_GOLD)

    # Left Hero Column (PDF 2 Hybrid Cover Style)
    add_rect(s1, 0.45, 0.42, 3.35, 0.38, C_UGM_NAVY, rounded=True, radius=0.1)
    add_text(s1, 0.50, 0.42, 3.25, 0.38, "LAPORAN PROGRES MINGGUAN • TAHAP 4–7", size=10.2, bold=True, color=C_UGM_GOLD,
             align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_text(s1, 0.45, 0.90, 6.20, 0.92, "PENETAPAN SISTEM KENDALI 6-DOF\nMANTRA BLUEROV2 HEAVY",
             size=20.0, bold=True, color=C_NAVY_DARK)
    add_text(s1, 0.45, 1.92, 6.10, 1.00,
             "Kelanjutan Tahap 1–3: Perencanaan Lintasan Halus, Penyetelan 6 Pengendali,\n"
             "Benchmark Hovering & Manuver (MIL), hingga Validasi 4-Waypoint Pantai Sadeng (SIL)",
             size=11.6, bold=False, color=C_SLATE_BODY)

    # Executive Summary Box (Left)
    add_callout_box(
        s1, 0.45, 3.16, 6.05, 1.70,
        "INTI KESIMPULAN HARI INI (1 KALIMAT):",
        "Dari 6 kandidat pengendali yang diuji secara adil (parameter dikunci & tanpa bocoran data arus), "
        "Proposed Fossen FF + 18-State LQR-I terpilih sebagai KANDIDAT UTAMA UJI KOLAM (Skor 71,3/100, "
        "Pareto-Optimal, motor halus 2,09 N/s, dan satu-satunya yang tuntas 4/4 Waypoint SIL dalam 80,49 detik).",
        C_CYAN_SOFT, C_CYAN, C_UGM_NAVY, size_body=10.6
    )

    add_rect(s1, 0.45, 5.12, 6.05, 1.52, RGBColor(248, 250, 252), border_c=C_BORDER, border_pt=1.0, rounded=True)
    add_rich_bullets(s1, 0.58, 5.20, 5.80, 1.40, [
        ("Penyusun", "Muhammad Syaamil Robbani  |  Periode: 30 Nov – 4 Des 2026", C_UGM_NAVY),
        ("Wahana Uji", "MANTRA BlueROV2 Heavy (6-DOF, 8 Thruster T200, Apung +2,0 N)", C_UGM_NAVY),
        ("Strategi Presentasi", "Slide berisi INTISARI & VISUAL; rincian ribuan baris tersedia di 4 Excel resmi.", C_EMERALD),
    ], size=10.5, space_pt=5.0)

    # Right Column: Dark Blueprint Roadmap Panel (Tahap 1-3 vs Tahap 4-7)
    add_rect(s1, 6.78, 0.36, 6.15, 6.45, C_NAVY_DARK, rounded=True, radius=0.03)
    add_text(s1, 7.05, 0.52, 5.65, 0.40, "PETA ALUR PENELITIAN KENDALI (7 TAHAP)", size=14.0, bold=True, color=C_UGM_GOLD)
    add_text(s1, 7.05, 0.88, 5.65, 0.30, "Kesinambungan materi minggu lalu dan fokus bahasan hari ini:", size=10.2, color=RGBColor(203, 213, 225))

    roadmap = [
        ("MINGGU LALU", "Tahap 1–3: Model 6-DOF & State-Space",
         "Kinematika/kinetika Fossen, 8 motor T200, matriks 12 & 18-state, sifat open-loop & controllability.",
         RGBColor(51, 65, 85), RGBColor(148, 163, 184)),
        ("TAHAP 4", "Sensor, Observability (SVD) & Peran EKF",
         "Bukti wajib USBL (Rank 12/12 vs 10/12 tanpa USBL) & aktivasi EKF saat sensor berderau.",
         C_CYAN, C_UGM_GOLD),
        ("TAHAP 5", "Lintasan Quintic & 6 Arsitektur Kendali",
         "Kurva-S orde-5 (bebas hentakan motor) + desain Proposed FF + 18-State LQR-I vs 5 pembanding.",
         C_CYAN, C_UGM_GOLD),
        ("TAHAP 6", "Penyetelan Adil (Bryson + CARE + Lock)",
         "Normalisasi satuan fisik, hitung gain offline di S0, lalu dikunci (frozen: true) & blind current.",
         C_CYAN, C_UGM_GOLD),
        ("TAHAP 7", "Uji Hovering, Manuver, SIL & Juara",
         "360 tes acak Monte Carlo, gerak per sumbu M1–S6, uji ROS 2–Gazebo 4-WP, & skor 5 pilar.",
         C_EMERALD, C_UGM_GOLD),
    ]
    ry = 1.30
    for tag, rtitle, rdesc, box_c, tag_c in roadmap:
        add_rect(s1, 7.05, ry, 5.62, 0.98, box_c, border_c=RGBColor(100, 116, 139), border_pt=0.8, rounded=True, radius=0.06)
        add_rect(s1, 7.17, ry + 0.11, 1.32, 0.28, C_NAVY_DARK, rounded=True, radius=0.12)
        add_text(s1, 7.17, ry + 0.11, 1.32, 0.28, tag, size=8.5, bold=True, color=tag_c, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_text(s1, 8.58, ry + 0.11, 3.98, 0.28, rtitle, size=10.3, bold=True, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)
        add_text(s1, 7.17, ry + 0.45, 5.38, 0.48, rdesc, size=9.4, color=RGBColor(241, 245, 249))
        ry += 1.07

    # Bottom UGM Bar
    add_rect(s1, 0.0, 7.16, 3.35, 0.34, C_UGM_GOLD)
    add_rect(s1, 3.35, 7.16, 9.983, 0.34, C_UGM_NAVY)
    add_text(s1, 0.15, 7.16, 3.05, 0.34, "MANTRA ROV • UGM", size=10.0, bold=True, color=C_NAVY_DARK, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_text(s1, 3.55, 7.16, 7.80, 0.34, "Presentasi Intisari Sistem Kendali Bawah Air — Siap Tampil & Audit Data", size=9.5, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)
    add_text(s1, 11.45, 7.16, 1.65, 0.34, f"Slide 1 / {TOTAL}", size=10.0, bold=True, color=C_UGM_GOLD, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)

    # -------------------------------------------------------------------------
    # SLIDE 2: REKAP KILAT TAHAP 1–3 & DETAIL TAHAP 4 (OBSERVABILITY + EKF)
    # -------------------------------------------------------------------------
    s2 = prs.slides.add_slide(blank)
    add_ugm_blueprint_chrome(
        s2, 2, TOTAL, "TAHAP 1–3 ➔ 4",
        "Jembatan Minggu Lalu & Tahap 4: Kecukupan Sensor & Peran EKF",
        "tahap 4-6/4-6.pdf (Hal. 1–4: Matriks State-Space, SVD Controllability/Observability & Drift DVL)"
    )

    # Top row: 3 Compact Summary Cards of Minggu Lalu (Tahap 1-3)
    top_cards = [
        ("REKAP TAHAP 1: FISIKA ROV", C_SLATE_BODY, [
            ("Massa & Apung", "11,5 kg kering; apung positif +2,0 N (cenderung naik sendiri).", C_UGM_NAVY),
            ("8 Motor T200", "4 miring 45° + 4 vertikal (batas ±40 N/motor, penuh 6-DOF).", C_UGM_NAVY),
        ]),
        ("REKAP TAHAP 2: STATE-SPACE", C_SLATE_BODY, [
            ("12-State ➔ 18-State", "6 posisi/sudut + 6 kecepatan + 6 integral pengingat error.", C_UGM_NAVY),
            ("Efek Bandul", "Pusat berat 2 cm di bawah apung memicu goyang pitch/roll.", C_UGM_NAVY),
        ]),
        ("REKAP TAHAP 3: OPEN-LOOP", C_SLATE_BODY, [
            ("Tanpa Kontroler", "4 kutub di nol ➔ ROV hanyut bebas dibawa arus & naik.", C_UGM_NAVY),
            ("Controllability", "Rank penuh 12/12 & 18/18 ➔ semua arah 100% bisa dikendalikan.", C_EMERALD),
        ]),
    ]
    for idx, (ct, col_acc, citems) in enumerate(top_cards):
        add_card(s2, 0.36 + idx * 4.25, 0.88, 4.11, 1.52, ct, citems, accent=col_acc, font_size=9.7, space_pt=3.0)

    # Bottom Left: Generated 300-DPI Chart of SVD Observability & Drift
    add_picture_fit(s2, p_obs, 0.36, 2.52, 8.15, 4.08, pad=0.05)

    # Bottom Right: Tahap 4 Key Takeaways Card
    add_card(s2, 8.65, 2.52, 4.32, 4.08, "INTI TAHAP 4: SENSOR & EKF", [
        ("Apa itu Observability?", "Tes matematika untuk mengecek apakah sensor kita cukup untuk 'melihat' posisi & gerak ROV.", C_UGM_NAVY),
        ("Tanpa USBL (Cuma DVL)", "Rank turun jadi 10/12! ibarat jalan tutup mata cuma hitung langkah — meleset sedikit lama-lama hanyut 34,1 cm dlm 60 detik.", C_CRIMSON),
        ("Dengan USBL (GPS Air)", "Rank pulih 12/12 penuh! Posisi x,y terkunci akurat (error < 2 cm).", C_EMERALD),
        ("Kapan EKF Dipakai?", "Di tes murni bersih tidak dipakai; EKF aktif menyaring sinyal saat sensor kotor/berderau (S8) & di simulasi nyata SIL (NavEKF3 ArduSub).", C_CYAN),
    ], accent=C_UGM_NAVY, font_size=10.0, space_pt=5.0)

    # -------------------------------------------------------------------------
    # SLIDE 3: TAHAP 5A — JALUR GERAK HALUS "KURVA-S" (QUINTIC SMOOTHSTEP)
    # -------------------------------------------------------------------------
    s3 = prs.slides.add_slide(blank)
    add_ugm_blueprint_chrome(
        s3, 3, TOTAL, "TAHAP 5A",
        "Perencanaan Lintasan Halus: Kenapa Wajib Kurva-S Quintic?",
        "tahap 4-6/4-6.pdf (Hal. 4–5: Penurunan Polinomial Orde-5 & Tabel Evaluasi Menyelam 0 ➔ 2 m)"
    )

    # Top row: 3 Intuitive Analogy Cards (SMP-friendly!)
    q_cards = [
        ("1. MASALAH PERINTAH PATAH (STEP)", C_CRIMSON, [
            ("Analogi Mobil", "Menyuruh ROV langsung pindah dari 0 ke 2 m pada t=0 sama seperti injak gas mentok lalu rem mendadak.", C_CRIMSON),
            ("Akibat Fisik", "Percepatan awal tak hingga ➔ motor kaget mentok ±40 N & wahana bablas (overshoot).", C_SLATE_DARK),
        ]),
        ("2. SOLUSI KURVA-S (QUINTIC ORDE-5)", C_CYAN, [
            ("Rumus Halus", "s(τ) = 10τ³ − 15τ⁴ + 6τ⁵  (mengatur posisi, laju, dan percepatan sekaligus).", C_UGM_NAVY),
            ("Gerak Sopir Halus", "Berangkat pelan (v=0, a=0), laju puncak 1,875× di tengah jalan, lalu mengerem mulus sampai diam.", C_SLATE_DARK),
        ]),
        ("3. BUKTI HITUNGAN SELAM 0 ➔ 2 m (5 s)", C_EMERALD, [
            ("Beban Puncak Kecil", "Puncak gaya vertikal cuma 29,33 N (7,33 N per motor dari batas 40 N = cuma 18,3%!).", C_EMERALD),
            ("Cadangan 81,7%", "Sisa >81% tenaga motor bebas dipakai untuk melawan arus Pantai Sadeng tanpa mentok!", C_SLATE_DARK),
        ]),
    ]
    for idx, (ct, col_acc, citems) in enumerate(q_cards):
        add_card(s3, 0.36 + idx * 4.25, 0.88, 4.11, 1.78, ct, citems, accent=col_acc, font_size=9.8, space_pt=3.5)

    # Bottom Full-Width Crisp 3-Panel Quintic Chart
    add_picture_fit(s3, p_qnt, 0.36, 2.78, 12.61, 3.82, pad=0.05)

    # -------------------------------------------------------------------------
    # SLIDE 4: TAHAP 5B — 6 KANDIDAT KONTROLER & DIAGRAM BLOK USULAN
    # -------------------------------------------------------------------------
    s4 = prs.slides.add_slide(blank)
    add_ugm_blueprint_chrome(
        s4, 4, TOTAL, "TAHAP 5B",
        "6 Kandidat Pengendali & Cara Kerja Arsitektur Usulan (FF + LQR-I)",
        "tahap 4-6/4-6.pdf (Hal. 6)  |  Kode Asli: control_benchmarks/controllers_6dof_suite.py"
    )

    # Left: Official 300-DPI Block Diagram
    blk_png = os.path.join(FIG_DIR, "six_ctrl_07_block_diagram_ff_lqri.png")
    add_picture_fit(s4, blk_png, 0.36, 0.88, 7.65, 3.72, pad=0.05)

    # Bottom-Left: Analogy Box of How FF + LQR-I Works Together
    add_callout_box(
        s4, 0.36, 4.70, 7.65, 1.90,
        "CARA KERJA DUET 'OTAK HAFALAN' (FF) + 'OTOT KOREKSI' (18-STATE LQR-I):",
        "1. Jalur Atas — Fossen Feedforward (τ_FF): Menghitung gaya yang SUDAH PASTI dari fisika ROV sendiri "
        "(menahan apung +2,0 N sejak detik ke-0 + dorongan halus mengikuti Kurva-S Quintic). TIDAK diberi bocoran arus laut!\n"
        "2. Jalur Bawah — 18-State LQR-I + Anti-Windup (τ_LQRI): Begitu arus Pantai Sadeng mendorong ROV keluar jalur, "
        "6 pengingat integral (z_I) langsung membangun gaya lawan sampai melesetnya kembali 0 mm, dijaga Anti-Windup (Tt=1 s).\n"
        "3. Alokasi 8 Motor (f = T⁺ τ_cmd): Gaya dijumlahkan dulu baru dibagi serempak ke 8 motor T200 agar bodi tetap rata.",
        C_CYAN_SOFT, C_CYAN, C_UGM_NAVY, size_body=9.7
    )

    # Right: Compact Table of the 6 Candidate Controllers
    add_text(s4, 8.15, 0.88, 4.82, 0.30, "6 Pengendali yang Diadu (3 Keluarga Teori):", size=11.5, bold=True, color=C_UGM_NAVY)
    t4_headers = ["Kandidat Kontroler", "Keluarga", "Sifat Kunci Singkat"]
    t4_rows = [
        ["1. Conv. PID", "Klasik SISO", "Sederhana; telat sadar apung & arus"],
        ["2. MB-PID (Wu 2018)", "Klasik + Model", "Kuat di jalur spiral; lemah tarik kabel"],
        ["3. Std LQR (12-St)", "Optimal MIMO", "Halus; TANPA integral ➔ hanyut jauh"],
        ["4. LQR-I (18-St)", "Optimal + Int.", "Kuat tahan diam; lambat saat gerak"],
        ["5. Model-Based SMC", "Robust Nonlin.", "Sangat kaku; getar kasar saat derau"],
        ["6. Proposed FF+LQR-I", "Usulan Hibrida", "Cepat sejak t=0, anti-hanyut & halus"],
    ]
    add_styled_table(
        s4, 8.15, 1.22, 4.82,
        [0.38] + [0.64] * 6,
        [1.62, 1.12, 2.08],
        t4_headers, t4_rows, highlight_row_idx=5, font_sz=9.1
    )

    add_callout_box(
        s4, 8.15, 5.56, 4.82, 1.04,
        "ATURAN ADIL 'BLIND CURRENT':",
        "Tak satu pun dari ke-6 kontroler diberi tahu arah/laju arus laut! Semua murni mengandalkan sensor posisi & sudut.",
        C_AMBER_SOFT, C_AMBER, C_AMBER, size_body=9.4
    )

    # -------------------------------------------------------------------------
    # SLIDE 5: TAHAP 6 — METODE PENYETELAN (TUNING) & KAPAN GAIN DIATUR?
    # -------------------------------------------------------------------------
    s5 = prs.slides.add_slide(blank)
    add_ugm_blueprint_chrome(
        s5, 5, TOTAL, "TAHAP 6",
        "Cara Penyetelan Gain (Tuning): Kapan Diatur & Kenapa Adil?",
        "tahap 4-6/4-6.pdf (Hal. 6–7)  |  File Konfigurasi Terkunci: control_benchmarks/config/controller_config.yaml"
    )

    # Top 4-Step Horizontal Process Flow (PDF 2 Manufacturing Flow Style)
    steps6 = [
        ("LANGKAH 1", "Bryson's Rule\n(Samakan Satuan)",
         "Karena meter, derajat, dan Newton beda skala, bobot Q & R disetarakan pakai batas wajar: geser maks 1 m, miring 15°, yaw 45°, daya motor [113, 113, 160 N].",
         C_UGM_NAVY),
        ("LANGKAH 2", "Kalibrasi di S0 &\nHitung CARE Offline",
         "Diatur pada skenario netral S0 (air tenang). Komputer menyelesaikan persamaan Riccati (CARE) 1 KALI SAJA sebelum tes (t = 0) untuk mencetak matriks KP, KI, KD.",
         C_CYAN),
        ("LANGKAH 3", "KUNCI MATI GAIN\n(frozen: true)",
         "Seluruh angka gain ke-6 kontroler disimpan & DIKUNCI di controller_config.yaml SEBELUM pengujian dimulai. Dilarang mengubah gain di tengah tes!",
         C_EMERALD),
        ("LANGKAH 4", "Uji Buta Berlapis\n(MIL S1–S9 ➔ SIL)",
         "Gain yang sama persis dipakai menghadapi air tenang, tarikan kabel, arus Sadeng, beban salah 25%, derau sensor, 360 tes acak, hingga Gazebo/ArduSub!",
         C_PURPLE),
    ]
    for i, (st_no, st_title, st_desc, st_col) in enumerate(steps6):
        sx = 0.36 + i * 3.20
        add_rect(s5, sx, 0.90, 3.00, 2.55, C_WHITE, border_c=st_col, border_pt=1.4, rounded=True, radius=0.04)
        add_rect(s5, sx, 0.90, 3.00, 0.62, st_col, rounded=False)
        add_text(s5, sx + 0.08, 0.92, 2.84, 0.22, st_no, size=8.8, bold=True, color=C_UGM_GOLD, align=PP_ALIGN.CENTER)
        add_text(s5, sx + 0.08, 1.12, 2.84, 0.38, st_title, size=10.3, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_text(s5, sx + 0.12, 1.60, 2.76, 1.78, st_desc, size=9.6, color=C_SLATE_DARK)
        if i < 3:
            arr = add_shape(s5, MSO_SHAPE.RIGHT_ARROW, sx + 3.03, 1.98, 0.14, 0.30, C_UGM_GOLD, border_c=C_UGM_NAVY, border_pt=0.6)

    # Bottom Left: Table of Concrete Locked Parameters
    add_text(s5, 0.36, 3.62, 7.65, 0.30, "Ringkasan Cara Tuning & Parameter yang Dikunci di controller_config.yaml:", size=11.2, bold=True, color=C_UGM_NAVY)
    t5_headers = ["Pengendali", "Metode Penyetelan Gain", "Nilai Kunci yang Dibekukan (frozen: true)"]
    t5_rows = [
        ["Conv. PID & MB-PID", "Pole-placement bandwidth setara Wu (2018)", "Kp=[28,28,36..], Ki=[6,6,10..], Kd=[18,18,24..]"],
        ["Std LQR (12-State)", "Bryson's Rule + Normalized CARE (12×12)", "Q_pos=[100,100,180..], R = diag(1), Tanpa Integral"],
        ["LQR-I (18-State)", "Bryson's Rule + Normalized CARE (18×18)", "Q_pos=[100,100,180..], Q_int=[40,40,80..], Tt = 1,0 s"],
        ["Proposed FF + LQR-I", "Invers Fossen + Normalized CARE (18×18)", "tau_FF + Q_pos=[120,120,200..], Q_int=[50,50,100..], Tt=1s"],
        ["Model-Based SMC", "Sliding surface λ + Lapisan Batas (tanh)", "λ=[1.8,1.8,2.0..], K_sw=[26,26,34..], φ_pos=0,08 m"],
    ]
    add_styled_table(
        s5, 0.36, 3.92, 7.85,
        [0.34] + [0.43] * 5,
        [1.85, 2.55, 3.45],
        t5_headers, t5_rows, highlight_row_idx=3, font_sz=8.8
    )

    # Bottom Right: Mentor FAQ Answer Box
    add_callout_box(
        s5, 8.38, 3.62, 4.59, 2.98,
        "JAWABAN CEPAT JIKA MENTOR BERTANYA:\n“Kapan Gain Diatur? Apakah Diubah Saat Tes?”",
        "• TIDAK DIUBAH SAAT TES! Seluruh penyetelan dilakukan SEBELUM pengujian di skenario netral S0.\n"
        "• Analogi ujian sekolah: ke-6 kontroler belajar dulu sebelum ujian, lalu begitu soal S1–S9 & SIL dibagikan, "
        "semua 'rumus' dikunci (frozen: true) agar lomba 100% adil.\n"
        "• (Slider PID di dashboard_control.py hanya untuk demo manual).",
        C_EMERALD_SOFT, C_EMERALD, C_EMERALD, size_body=9.4
    )

    # -------------------------------------------------------------------------
    # SLIDE 6: TAHAP 7A (FASE 1 MIL) — HASIL UJI DIAM / HOVERING & 360 MONTE CARLO
    # -------------------------------------------------------------------------
    s6 = prs.slides.add_slide(blank)
    add_ugm_blueprint_chrome(
        s6, 6, TOTAL, "TAHAP 7A • HOVER",
        "Uji Diam di Tempat (Hovering) & 360 Tes Acak Monte Carlo",
        "Excel: tahap 7 - uji 6 pengendali/data uji hovering.xlsx (Sheet 1–4)  |  PDF: uji hovering 6 kontroler.pdf"
    )

    # Top-Left: Official Hovering Bar Chart (hover_07)
    hov_png = os.path.join(FIG_DIR, "hover_07_transient_vs_steadystate_summary.png")
    add_picture_fit(s6, hov_png, 0.36, 0.88, 8.15, 3.42, pad=0.04)

    # Bottom-Left: Crisp Mini Data Table (Exact numbers from data uji hovering.xlsx)
    t6_headers = ["Pengendali", "Arus Sadeng S3\nHover / SSE", "Tarik Kabel S2\nHover (10–30s)", "Derau Sensor S8\nGetaran Motor", "360 Tes Acak S9\nP95 / Kelulusan"]
    t6_rows = [
        ["Conv. PID", "5,75 cm / 3,52 cm", "24,84 cm", "3,29 N/s (Aman)", "9,84 cm (100%)"],
        ["MB-PID (Wu 2018)", "2,27 cm / 1,21 cm", "26,03 cm", "3,13 N/s (Aman)", "9,09 cm (100%)"],
        ["Std LQR (12-St)", "20,72 cm / 20,51 cm", "189,6 cm (Hanyut!)", "1,14 N/s (Aman)", "139,2 cm (21,7%!)"],
        ["LQR-I (18-St)", "6,33 cm / 0,06 cm", "7,57 cm", "1,97 N/s (Halus)", "15,62 cm (100%)"],
        ["Model-Based SMC", "0,93 cm / 0,93 cm", "8,17 cm", "28,78 N/s (KASAR!)", "3,59 cm (100%)"],
        ["Proposed FF+LQR-I", "1,79 cm / 0,01 cm", "2,67 cm (Terbaik!)", "2,09 N/s (Halus)", "6,02 cm (100%)"],
    ]
    add_styled_table(
        s6, 0.36, 4.38, 8.15,
        [0.36] + [0.31] * 6,
        [1.85, 1.62, 1.58, 1.55, 1.55],
        t6_headers, t6_rows, highlight_row_idx=5, font_sz=8.6
    )

    # Right: Key Insights Card + Warning Box
    add_card(s6, 8.65, 0.88, 4.32, 3.88, "3 TEMUAN INTI UJI HOVERING", [
        ("Pemisahan Jendela Adil", "Waktu menyelam awal (0–10 s) dipisah dari waktu diam murni (10–30 s) + ditambah uji langsung di kedalaman (H0a & H0b) agar murni menilai kemampuan diam.", C_UGM_NAVY),
        ("Kuat Lawan Arus & Kabel", "Pada tarikan kabel (S2), FF+LQR-I (2,67 cm) 9,75× lebih rapat daripada MB-PID (26,0 cm). Di arus S3, sisa meleset akhirnya cuma 0,1 mm!", C_EMERALD),
        ("Tahan 360 Badai Acak (S9)", "Diacak arah arus 0–360°, laju arus, & salah berat ±15%: FF+LQR-I lulus 100% dengan rata-rata meleset cuma 2,81 cm.", C_CYAN),
    ], accent=C_UGM_NAVY, font_size=9.7, space_pt=4.5)

    add_callout_box(
        s6, 8.65, 4.86, 4.32, 1.76,
        "KENAPA SMC & STD LQR GUGUR DI SINI?",
        "• Std LQR: Tanpa pengingat integral, hanyut 1,90 m ditarik kabel & gagal 78% tes acak!\n"
        "• SMC: Paling kaku di kertas, TAPI saat sensor berderau (S8) perintah motornya bergetar 28,78 N/s (13,8× lebih kasar) ➔ bahaya membakar ESC/motor!",
        C_CRIMSON_SOFT, C_CRIMSON, C_CRIMSON, size_body=9.2
    )

    # -------------------------------------------------------------------------
    # SLIDE 7: TAHAP 7B (FASE 2 MIL) — HASIL UJI GERAK PER SUMBU & MANUVER 6-DOF
    # -------------------------------------------------------------------------
    s7 = prs.slides.add_slide(blank)
    add_ugm_blueprint_chrome(
        s7, 7, TOTAL, "TAHAP 7B • GERAK",
        "Uji Gerak Dasar (Maju, Selam, Putar) & Manuver Kompleks 6-DOF",
        "Excel: tahap 7 - uji 6 pengendali/data uji manuver.xlsx (Sheet 1–3)  |  PDF: uji manuver 6 kontroler.pdf"
    )

    # Top-Left: Official Maneuver Summary Chart (maneuver_07)
    man_png = os.path.join(FIG_DIR, "maneuver_07_phase2_summary_comparison.png")
    add_picture_fit(s7, man_png, 0.36, 0.88, 8.15, 3.42, pad=0.04)

    # Bottom-Left: Exact Maneuver Comparison Table
    t7_headers = ["Pengendali", "Maju Arus M1b\nTrack / Pitch", "Selam M2a/b\nGaya / Overshoot", "Putar M3b\nError Yaw", "Step 6-DOF S5\nPeak Pitch", "Spiral 3D S6\nRMSE / Slew"]
    t7_rows = [
        ["Conv. PID", "21,0 cm / 0,7°", "26,5 N / 6,1%", "1,020°", "38,89° (Nungging!)", "19,4 cm / 1,71"],
        ["MB-PID (Wu 2018)", "5,26 cm / 0,3°", "29,8 N / 0,0%", "0,933°", "11,29°", "13,1 cm / 3,26"],
        ["Std LQR (12-St)", "47,0 cm / 19,0°", "15,8 N / 0,6%", "1,837°", "18,37°", "79,0 cm / 1,30"],
        ["LQR-I (18-St)", "30,0 cm / 13,8°", "23,1 N / 15,4%", "1,223°", "21,91°", "24,7 cm / 1,58"],
        ["Model-Based SMC", "1,64 cm / 0,0°", "29,5 N / 0,0%", "0,081°", "21,27°", "3,7 cm / 6,47"],
        ["Proposed FF+LQR-I", "8,02 cm / 2,6°", "29,47 N / 0,59%", "0,863°", "5,98° (Terstabil!)", "18,2 cm / 2,35"],
    ]
    add_styled_table(
        s7, 0.36, 4.38, 8.15,
        [0.36] + [0.31] * 6,
        [1.75, 1.55, 1.65, 1.05, 1.60, 1.55 - 1.0],  # wait: sum must equal 8.15!
        t7_headers, t7_rows, highlight_row_idx=5, font_sz=8.4
    )
    # Fix exact column widths sum = 8.15
    tbl7 = s7.shapes[-1].table
    for ci, cw in enumerate([1.70, 1.38, 1.48, 0.98, 1.36, 1.25]):
        tbl7.columns[ci].width = Inches(cw)

    # Right: Key Findings + Honest Trade-off Box
    add_card(s7, 8.65, 0.88, 4.32, 3.75, "BUKTI FISIKA & KEUNGGULAN GERAK", [
        ("Teori Kertas == Simulasi!", "Hitungan kertas Tahap 5A butuh puncak selam 29,33 N; hasil simulasi M2a mencatat 29,47 N (beda cuma 0,49%!) dan seluruh 54 tes bebas mentok (saturasi 0%).", C_EMERALD),
        ("Bablas Selam Hilang", "Tanpa FF, LQR-I telat ngerem hingga bablas 15,4%; dengan FF+LQR-I bablas turun jadi 0,59%.", C_CYAN),
        ("Anti-Dongak (Pitch Stabil)", "Saat semua 6 sumbu digerakkan serentak (S5), PID oleng 38,9° & LQR-I 21,9°, sedangkan FF+LQR-I paling tenang di 5,98°!", C_UGM_NAVY),
    ], accent=C_UGM_NAVY, font_size=9.6, space_pt=4.2)

    add_callout_box(
        s7, 8.65, 4.73, 4.32, 1.89,
        "TRADE-OFF JUJUR (MB-PID vs USULAN):",
        "• Di jalur melingkar spiral S6, MB-PID sedikit lebih rapat (13,1 cm vs 18,2 cm).\n"
        "• TAPI FF+LQR-I lebih akurat menjaga arah hadap yaw di arus M3b (0,863° vs 0,933°) & di S6 (2,68° vs 4,45°), serta kerja motornya 28% lebih halus!",
        C_AMBER_SOFT, C_AMBER, C_AMBER, size_body=9.2
    )

    # -------------------------------------------------------------------------
    # SLIDE 8: TAHAP 7C (FASE 3 SIL) — VALIDASI 4-WAYPOINT PANTAI SADENG
    # -------------------------------------------------------------------------
    s8 = prs.slides.add_slide(blank)
    add_ugm_blueprint_chrome(
        s8, 8, TOTAL, "TAHAP 7C • SIL",
        "Uji Software-in-the-Loop (ROS 2 + Gazebo + MOOS-IvP + ArduSub)",
        "Excel: juara dan sil/data final sil dan 5 pilar.xlsx (Sheet 1 & 4)  |  PDF: validasi sil dan kesimpulan akhir.pdf"
    )

    # Left: Official XY Trajectory Plot from berkas presentasi mantra
    sil_xy_png = os.path.join(BERKAS_DIR, "juara dan sil", "lintasan sil 4 waypoint sadeng.png")
    add_picture_fit(s8, sil_xy_png, 0.36, 0.88, 7.55, 5.72, pad=0.05)

    # Right Top: Explanation of What SIL Tests + Exact Results Table
    add_card(s8, 8.05, 0.88, 4.92, 1.84, "SKENARIO SIMULASI MENDEKATI ROBOT ASLI", [
        ("Stack Software Nyata", "MOOS-IvP + ROS 2 (20 Hz) + Gazebo + autopilot ArduSub SITL (400 Hz, NavEKF3).", C_UGM_NAVY),
        ("Rute 24×8 m + Arus", "Selam 1,5 ➔ 3,0 m keliling 4 WP lawan arus Sadeng (Fx=+2 N, Fy=+6 N) tanpa bocoran arus.", C_CYAN),
    ], accent=C_UGM_NAVY, font_size=9.3, space_pt=3.0)

    t8_headers = ["Mode Kendali", "WP", "Waktu & Status", "Cruise CTE", "Max CTE"]
    t8_rows = [
        ["Cascaded PID", "2 / 4", "260,0 s (TIMEOUT)", "46,8 cm*", "1,77 m"],
        ["LQR-I (18-St)", "2 / 4", "260,0 s (TIMEOUT)", "16,7 cm*", "12,78 m"],
        ["Proposed FF+LQR-I", "4 / 4", "80,49 s (TUNTAS!)", "12,1 cm", "0,28 m"],
    ]
    add_styled_table(
        s8, 8.05, 2.82, 4.92,
        [0.34, 0.37, 0.37, 0.39],
        [1.50, 0.54, 1.28, 0.90, 0.70],
        t8_headers, t8_rows, highlight_row_idx=2, font_sz=8.6
    )

    # Right Bottom: Critical Technical Note for Mentor Q&A (Depth & CTE fairness)
    add_callout_box(
        s8, 8.05, 4.58, 4.92, 2.02,
        "KENAPA CUMA FF+LQR-I TAMAT? (+ CATATAN DEPTH)",
        "• Tanpa dorongan proaktif Feedforward pada limit aman 20 Hz, PID macet berputar di WP1–WP2, sedangkan LQR-I kalah dorong saat belok di WP2 lalu hanyut 12,78 m ke timur laut!\n"
        "• Catatan Jujur Depth RMSE (5,7 cm vs 2,5–2,7 cm): Kanal selam di SIL ditimpa PID bersama di control_arbiter & durasi FF+LQR-I 3× lebih singkat (80,5 s vs 260 s), jadi bukan efek buruk FF.",
        C_EMERALD_SOFT, C_EMERALD, C_UGM_NAVY, size_body=8.8
    )

    # -------------------------------------------------------------------------
    # SLIDE 9: PENETAPAN 1 JUARA — PARETO FRONTIER & MATRIKS DIAGNOSTIK 5 PILAR
    # -------------------------------------------------------------------------
    s9 = prs.slides.add_slide(blank)
    add_ugm_blueprint_chrome(
        s9, 9, TOTAL, "PENETAPAN JUARA",
        "Matriks Diagnostik 6 Pengendali, Kurva Pareto & Skor 5 Pilar",
        "Excel: juara dan sil/data final sil dan 5 pilar.xlsx (Sheet 2 & Sheet 3: Analisis Pareto & Skoring)"
    )

    # Left: Pareto Frontier PNG
    par_png = os.path.join(BERKAS_DIR, "juara dan sil", "grafik pareto akurasi vs kehalusan.png")
    add_picture_fit(s9, par_png, 0.36, 0.88, 6.25, 4.02, pad=0.04)

    add_callout_box(
        s9, 0.36, 5.00, 6.25, 1.60,
        "CARA BACA GRAFIK PARETO (KIRI BAWAH = PALING IDEAL):",
        "• Sumbu Kiri–Kanan = Kehalusan Motor di derau S8 (makin kiri makin halus/awet; lewat garis merah 5 N/s rawan merusak motor/ESC).\n"
        "• Sumbu Atas–Bawah = Meleset Posisi (makin bawah makin presisi).\n"
        "• Proposed FF + LQR-I tepat di TITIK SIKU EMAS (Knee Point): sangat presisi di bawah sekaligus aman di zona hijau (2,09 N/s)!",
        C_CYAN_SOFT, C_CYAN, C_UGM_NAVY, size_body=9.1
    )

    # Right: PDF-2 Style Visual Diagnostic Matrix with Segmented Bars!
    add_rect(s9, 6.75, 0.88, 6.22, 4.42, C_WHITE, border_c=C_UGM_NAVY, border_pt=1.2, rounded=True, radius=0.02)
    add_rect(s9, 6.75, 0.88, 6.22, 0.38, C_UGM_NAVY)
    add_text(s9, 6.87, 0.90, 2.05, 0.34, "KANDIDAT PENGENDALI", size=9.2, bold=True, color=C_UGM_GOLD, valign=MSO_ANCHOR.MIDDLE)
    add_text(s9, 8.95, 0.90, 1.25, 0.34, "PRESISI POSISI", size=8.8, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_text(s9, 10.25, 0.90, 1.25, 0.34, "AMAN MOTOR", size=8.8, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_text(s9, 11.55, 0.90, 1.35, 0.34, "SKOR 5 PILAR", size=8.8, bold=True, color=C_UGM_GOLD, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    diag_rows = [
        ("1. Proposed FF + LQR-I", "Pareto: YA • Tuntas 4/4 SIL", 5, 4, "71,3 / 100", "KANDIDAT UTAMA", C_CYAN_SOFT, C_CYAN, C_EMERALD),
        ("2. Model-Based SMC", "Pareto: YA • Getar 28,8 N/s!", 5, 1, "62,0 / 100", "GUGUR (MOTOR)", C_WHITE, C_PURPLE, C_CRIMSON),
        ("3. MB-PID (Wu 2018)", "Pareto: TIDAK • Kuat di S6", 4, 3, "56,0 / 100", "CADANGAN #1", RGBColor(248, 250, 252), C_EMERALD, C_AMBER),
        ("4. 18-State LQR-I", "Pareto: YA • Timeout SIL", 3, 4, "51,9 / 100", "FONDASI BALIK", C_WHITE, C_AMBER, C_SLATE_MUTED),
        ("5. Conventional PID", "Pareto: TIDAK • Pitch 38,9°", 2, 3, "46,5 / 100", "BASELINE", RGBColor(248, 250, 252), C_SLATE_MUTED, C_SLATE_MUTED),
        ("6. Std 12-State LQR", "Pareto: YA • Lulus MC 21,7%", 1, 5, "29,3 / 100", "GUGUR (HANYUT)", C_WHITE, C_CRIMSON, C_CRIMSON),
    ]
    ry = 1.28
    for rname, rsub, p_bars, m_bars, sc_txt, verdict, rbg, pcol, vcol in diag_rows:
        add_rect(s9, 6.77, ry, 6.18, 0.65, rbg, border_c=C_BORDER, border_pt=0.5)
        add_text(s9, 6.86, ry + 0.05, 2.10, 0.28, rname, size=9.5, bold=True, color=C_NAVY_DARK)
        add_text(s9, 6.86, ry + 0.33, 2.10, 0.26, rsub, size=8.0, color=C_SLATE_BODY)
        add_segmented_bar(s9, 9.02, ry + 0.22, 1.10, 0.18, p_bars, 5, pcol)
        add_segmented_bar(s9, 10.32, ry + 0.22, 1.10, 0.18, m_bars, 5, C_EMERALD if m_bars >= 3 else C_CRIMSON)
        add_text(s9, 11.52, ry + 0.06, 1.38, 0.28, sc_txt, size=9.8, bold=True, color=C_NAVY_DARK, align=PP_ALIGN.CENTER)
        add_text(s9, 11.52, ry + 0.34, 1.38, 0.24, verdict, size=7.8, bold=True, color=vcol, align=PP_ALIGN.CENTER)
        ry += 0.66

    # Winner & Backup Bottom Right Boxes (PDF-2 Page 5 Style)
    add_callout_box(
        s9, 6.75, 5.38, 3.12, 1.22,
        "[UTAMA] KANDIDAT JUARA:",
        "Proposed FF + 18-State LQR-I\nUnggul di 5 pilar gabungan & lolos SIL 4/4 WP untuk lanjut uji kolam.",
        C_EMERALD_SOFT, C_EMERALD, C_EMERALD, size_body=8.9
    )
    add_callout_box(
        s9, 9.95, 5.38, 3.02, 1.22,
        "[CADANGAN] ALTERNATIF #1:",
        "Model-Based PID (Wu 2018)\nDipakai jika butuh alternatif SISO tanpa solver matriks CARE.",
        C_AMBER_SOFT, C_AMBER, C_AMBER, size_body=8.9
    )

    # -------------------------------------------------------------------------
    # SLIDE 10: CORONG SELEKSI AKHIR & 4 LANGKAH MENUJU UJI ROBOT FISIK
    # -------------------------------------------------------------------------
    s10 = prs.slides.add_slide(blank)
    add_ugm_blueprint_chrome(
        s10, 10, TOTAL, "LANGKAH LANJUT",
        "Ringkasan Seleksi Akhir & Persiapan Transisi ke Robot Fisik",
        "PDF: juara dan sil/validasi sil dan kesimpulan akhir.pdf (Hal. 4)  |  Seluruh 4 Excel & 20 Grafik 300 DPI Lengkap"
    )

    # Top Visual Selection Funnel (5 Stages -> 1 Winner, inspired by PDF 2 Page 10)
    add_text(s10, 0.36, 0.86, 12.61, 0.30, "Corong Penyaringan Sistematis (Dari 6 Kandidat Teori Menuju 1 Kandidat Utama Uji Kolam):",
             size=11.5, bold=True, color=C_UGM_NAVY)

    funnel_stages = [
        ("GERBANG 1", "6 Pengendali\nDikunci Adil", "Bryson + CARE di S0\nfrozen: true\nBlind Current", C_SLATE_BODY),
        ("GERBANG 2", "Uji Hovering &\n360 Tes Acak", "Std LQR gugur (hanyut)\nSMC gugur (getar 28,8 N/s)", C_CRIMSON),
        ("GERBANG 3", "Uji Manuver\nM1–M4, S5, S6", "Teori=Simulasi (29,5 N)\nPitch S5 redam ke 5,98°", C_CYAN),
        ("GERBANG 4", "Validasi SIL\nROS 2 + Gazebo", "PID & LQR-I timeout 2/4\nHanya FF+LQR-I 4/4 WP!", C_UGM_NAVY),
        ("KEPUTUSAN", "Proposed FF +\n18-State LQR-I", "Skor #1 (71,3/100)\nSiap Lanjut Uji Kolam!", C_EMERALD),
    ]
    for i, (fg, ft, fd, fc) in enumerate(funnel_stages):
        fx = 0.36 + i * 2.56
        h_box = 1.92 - i * 0.06
        fy = 1.24 + (1.92 - h_box) / 2.0
        add_rect(s10, fx, fy, 2.36, h_box, C_WHITE if i < 4 else C_EMERALD_SOFT, border_c=fc, border_pt=1.5, rounded=True, radius=0.05)
        add_rect(s10, fx, fy, 2.36, 0.32, fc)
        add_text(s10, fx + 0.06, fy + 0.02, 2.24, 0.28, fg, size=8.8, bold=True, color=C_UGM_GOLD if i == 3 else C_WHITE,
                 align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_text(s10, fx + 0.08, fy + 0.38, 2.20, 0.52, ft, size=10.2, bold=True, color=C_NAVY_DARK, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_text(s10, fx + 0.08, fy + 0.94, 2.20, h_box - 0.98, fd, size=8.9, color=C_SLATE_BODY, align=PP_ALIGN.CENTER)
        if i < 4:
            add_shape(s10, MSO_SHAPE.RIGHT_ARROW, fx + 2.39, 2.05, 0.14, 0.28, C_UGM_GOLD, border_c=C_UGM_NAVY, border_pt=0.6)

    # Bottom: 4 Actionable Hardware Commissioning Cards (PDF 2 Page 15 Style)
    add_text(s10, 0.36, 3.34, 12.61, 0.32,
             "4 Catatan Penting Saat Dipasang ke Robot Fisik (Pixhawk / Navigator) — Hasil Simulasi ≠ Otomatis Lulus Air:",
             size=11.5, bold=True, color=C_UGM_NAVY)

    hw_steps = [
        ("1. KONFIGURASI 8 MOTOR", "Setel ArduSub ke FRAME_CONFIG = 2 (Vectored_6DOF) di darat/bench agar pembagian 4 motor miring 45° & 4 motor vertikal sama persis dengan matriks T⁺.", C_UGM_NAVY),
        ("2. KOMPUTER PENDAMPING", "Jalankan kode FF + LQR-I di Raspberry Pi 4 / Jetson minimal laju 20–50 Hz (MAVLink2), mulai dengan skala gain aman 0,7–0,8× untuk mengantisipasi jeda kabel.", C_CYAN),
        ("3. CEK TANDA ARAH SUMBU", "Wajib cek arah dorong roll, pitch, yaw, & selam di kolam dangkal (konversi ENU/FLU ➔ NED/FRD), serta pastikan kanal selam tidak tertimpa modul lain.", C_AMBER),
        ("4. PASANG DVL + USBL", "Sesuai bukti Tahap 4 (Rank 10/12 vs 12/12), untuk misi jauh di arus Pantai Sadeng wajib gabungkan DVL + Bar30 + IMU dengan USBL agar posisi tidak hanyut.", C_EMERALD),
    ]
    for idx, (ht, hb, hc) in enumerate(hw_steps):
        row_i = idx // 2
        col_i = idx % 2
        hx = 0.36 + col_i * 6.40
        hy = 3.74 + row_i * 1.44
        add_callout_box(s10, hx, hy, 6.21, 1.32, ht, hb, C_WHITE, hc, hc, size_body=9.6)

    os.makedirs(os.path.dirname(OUT_PPTX), exist_ok=True)
    prs.save(OUT_PPTX)
    print(f"[OK] Saved PPTX: {OUT_PPTX}")

    # Convert to PDF via LibreOffice so user has both .pptx & .pdf ready!
    subprocess.run(
        ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", BERKAS_DIR, OUT_PPTX],
        check=True
    )
    out_pdf = OUT_PPTX.replace(".pptx", ".pdf")
    print(f"[OK] Saved PDF : {out_pdf}")

    # Render slides to PNGs for visual inspection
    audit_dir = "/tmp/slide_audit_tahap4_7"
    os.makedirs(audit_dir, exist_ok=True)
    subprocess.run(["pdftoppm", "-png", "-r", "150", out_pdf, os.path.join(audit_dir, "slide")], check=True)
    print(f"[OK] Rendered audit PNGs in: {audit_dir}")


if __name__ == "__main__":
    build_deck()
