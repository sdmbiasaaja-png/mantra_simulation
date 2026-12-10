#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator Otomatis Slide Presentasi Eksekutif 10 Menit (8 Slide Widescreen 16:9)
Output (tanpa menimpa file presentasi lama):
  ./reports/PRESENTASI_10MENIT_PEMILIHAN_KENDALI_MANTRA_ROV.pptx
"""

import os
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

WS_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
FIG_DIR = os.path.join(WS_DIR, "control_benchmarks", "figures")
OUT_PPTX = os.path.join(WS_DIR, "reports", "PRESENTASI_10MENIT_PEMILIHAN_KENDALI_MANTRA_ROV.pptx")

# Palette (High-Contrast Industrial Engineering Deck)
C_NAVY_DARK = RGBColor(11, 17, 32)
C_NAVY = RGBColor(15, 23, 42)
C_SLATE_DARK = RGBColor(30, 41, 59)
C_SLATE_MUTED = RGBColor(71, 85, 105)
C_BG_LIGHT = RGBColor(248, 250, 252)
C_WHITE = RGBColor(255, 255, 255)
C_BORDER = RGBColor(203, 213, 225)
C_BLUE = RGBColor(2, 132, 199)
C_BLUE_SOFT = RGBColor(224, 242, 254)
C_EMERALD = RGBColor(5, 150, 105)
C_EMERALD_SOFT = RGBColor(220, 252, 231)
C_CRIMSON = RGBColor(220, 38, 38)
C_CRIMSON_SOFT = RGBColor(254, 226, 226)
C_AMBER = RGBColor(217, 119, 6)
C_AMBER_SOFT = RGBColor(254, 243, 199)


def set_slide_bg(slide, color):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, x, y, w, h, fill_color, border_color=None, border_pt=1.0, rounded=False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    if border_color is not None:
        shp.line.color.rgb = border_color
        shp.line.width = Pt(border_pt)
    else:
        shp.line.fill.background()
    if rounded and len(shp.adjustments) > 0:
        shp.adjustments[0] = 0.04
    return shp


def add_textbox(slide, x, y, w, h, text="", font_size=12, bold=False, color=C_NAVY, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = "Calibri"
    r.font.size = Pt(font_size)
    r.font.bold = bold
    r.font.color.rgb = color
    return tb


def add_bullets_card(slide, x, y, w, h, title, items, accent_color=C_BLUE, bg_color=C_WHITE, font_pt=12.0):
    add_rect(slide, x, y, w, h, bg_color, border_color=C_BORDER, border_pt=1.2, rounded=True)
    # Top accent bar
    add_rect(slide, x, y, w, 0.07, accent_color, border_color=None, rounded=False)
    add_textbox(slide, x + 0.16, y + 0.12, w - 0.32, 0.36, title, font_size=12.8, bold=True, color=C_NAVY)

    tb = slide.shapes.add_textbox(Inches(x + 0.16), Inches(y + 0.56), Inches(w - 0.32), Inches(h - 0.64))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)

    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(6)
        p.line_spacing = 1.12
        r1 = p.add_run()
        r1.text = f"▪ {lead}: " if lead else "▪ "
        r1.font.name = "Calibri"
        r1.font.size = Pt(font_pt)
        r1.font.bold = True
        r1.font.color.rgb = C_NAVY

        r2 = p.add_run()
        r2.text = body
        r2.font.name = "Calibri"
        r2.font.size = Pt(font_pt)
        r2.font.bold = False
        r2.font.color.rgb = C_SLATE_DARK


def add_header_and_footer(slide, slide_num, time_badge, title_text):
    set_slide_bg(slide, C_BG_LIGHT)
    # Top Navy Bar
    add_rect(slide, 0.0, 0.0, 13.333, 0.80, C_NAVY)
    # Time badge pill
    pill = add_rect(slide, 0.38, 0.18, 1.72, 0.44, C_BLUE, rounded=True)
    tf = pill.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = time_badge
    r.font.name = "Calibri"
    r.font.size = Pt(11.0)
    r.font.bold = True
    r.font.color.rgb = C_WHITE

    # Title (single-line crisp vertically centered)
    tb_t = add_textbox(slide, 2.22, 0.16, 9.75, 0.48, title_text, font_size=16.0, bold=True, color=C_WHITE)
    tb_t.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    # Slide counter
    add_textbox(slide, 11.90, 0.22, 1.05, 0.36, f"{slide_num} / 9", font_size=12, bold=True, color=RGBColor(148, 163, 184), align=PP_ALIGN.RIGHT)

    # Subtle bottom footer
    add_rect(slide, 0.0, 7.20, 13.333, 0.30, RGBColor(226, 232, 240))
    add_textbox(
        slide, 0.40, 7.21, 12.50, 0.26,
        "MANTRA BlueROV2 Heavy — Pemilihan Kendali 6-DOF (MIL S1–S9 & Validasi SIL 4-Waypoint Pantai Sadeng)  |  Muhammad Syaamil Robbani",
        font_size=9.5, bold=False, color=C_SLATE_MUTED
    )


def fit_image_in_box(slide, img_path, box_x, box_y, box_w, box_h, frame=True, caption=None):
    cap_h = 0.34 if caption else 0.0
    avail_h = box_h - cap_h
    if frame:
        add_rect(slide, box_x, box_y, box_w, box_h, C_WHITE, border_color=C_BORDER, border_pt=1.0, rounded=True)

    if not os.path.isfile(img_path):
        add_textbox(slide, box_x + 0.1, box_y + avail_h / 2 - 0.2, box_w - 0.2, 0.4, f"[Missing: {os.path.basename(img_path)}]", font_size=11, color=C_CRIMSON, align=PP_ALIGN.CENTER)
        return

    with Image.open(img_path) as im:
        iw, ih = im.size
    aspect = iw / float(ih)
    pad = 0.08 if frame else 0.0
    inner_w = box_w - 2 * pad
    inner_h = avail_h - 2 * pad

    if inner_w / inner_h > aspect:
        disp_h = inner_h
        disp_w = disp_h * aspect
    else:
        disp_w = inner_w
        disp_h = disp_w / aspect

    px = box_x + pad + (inner_w - disp_w) / 2.0
    py = box_y + pad + (inner_h - disp_h) / 2.0
    slide.shapes.add_picture(img_path, Inches(px), Inches(py), width=Inches(disp_w), height=Inches(disp_h))

    if caption:
        add_textbox(
            slide, box_x + 0.06, box_y + avail_h + 0.01, box_w - 0.12, cap_h - 0.03,
            caption, font_size=8.8, bold=True, color=C_SLATE_MUTED, align=PP_ALIGN.CENTER
        )


def add_kpi_box(slide, x, y, w, h, label, big_val, sub_val, accent=C_BLUE, bg=C_WHITE):
    add_rect(slide, x, y, w, h, bg, border_color=accent, border_pt=1.5, rounded=True)
    add_textbox(slide, x + 0.12, y + 0.06, w - 0.24, 0.26, label, font_size=10, bold=True, color=C_SLATE_MUTED)
    add_textbox(slide, x + 0.12, y + 0.30, w - 0.24, 0.42, big_val, font_size=18, bold=True, color=accent)
    add_textbox(slide, x + 0.12, y + 0.72, w - 0.24, 0.30, sub_val, font_size=9.5, bold=False, color=C_SLATE_DARK)


def add_styled_pptx_table(slide, x, y, w, h, headers, rows, col_widths, highlight_row=None, font_pt=10.0):
    tbl_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = tbl_shape.table
    for idx, cw in enumerate(col_widths):
        tbl.columns[idx].width = Inches(cw)

    for j, h_text in enumerate(headers):
        c = tbl.cell(0, j)
        c.fill.solid()
        c.fill.fore_color.rgb = C_NAVY
        c.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = c.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
        r = p.add_run()
        r.text = h_text
        r.font.name = "Calibri"
        r.font.size = Pt(font_pt)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

    for i, row_vals in enumerate(rows):
        is_hl = (highlight_row is not None and i == highlight_row)
        bg = C_EMERALD_SOFT if is_hl else (RGBColor(241, 245, 249) if i % 2 == 1 else C_WHITE)
        for j, val in enumerate(row_vals):
            c = tbl.cell(i + 1, j)
            c.fill.solid()
            c.fill.fore_color.rgb = bg
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j in (0, 1) and len(headers) <= 5 else (PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER)
            r = p.add_run()
            r.text = str(val)
            r.font.name = "Calibri"
            r.font.size = Pt(font_pt)
            r.font.bold = bool(is_hl or j == 0)
            r.font.color.rgb = RGBColor(6, 95, 70) if is_hl else C_NAVY
    return tbl


def build_deck():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.500)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: JUDUL & PETA BESAR 9 TAHAP (0:00 - 1:00)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, C_NAVY_DARK)
    add_rect(s1, 0.0, 0.0, 13.333, 0.10, C_BLUE)

    pill1 = add_rect(slide=s1, x=0.55, y=0.42, w=5.00, h=0.40, fill_color=C_BLUE, rounded=True)
    pill1.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = pill1.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = "PRESENTASI EKSEKUTIF 10 MENIT  •  00:00 – 01:00"
    r.font.name = "Calibri"
    r.font.size = Pt(11)
    r.font.bold = True
    r.font.color.rgb = C_WHITE

    add_textbox(
        s1, 0.55, 0.95, 12.20, 1.05,
        "Pemilihan & Validasi Pengendali Optimal 6-DOF\nMANTRA BlueROV2 Heavy untuk Perairan Pantai Sadeng",
        font_size=27, bold=True, color=C_WHITE
    )
    add_textbox(
        s1, 0.55, 2.08, 12.00, 0.55,
        "Muhammad Syaamil Robbani   |   Rujukan Fisik: Wu (2018) & Fossen (2021)   |   30 November 2026",
        font_size=13, bold=False, color=RGBColor(148, 163, 184)
    )

    # Two Big Phase Cards (9-Stage V&V Roadmap)
    add_bullets_card(
        s1, 0.55, 2.82, 5.95, 4.20,
        "FASE A — Simulasi Pra-Fabrikasi / MIL (Tahap 1–7: TUNTAS 100%)",
        [
            ("Tahap 1–2 (Model)", "Plant nonlinier 6-DOF Fossen, 8 thruster T200 & linearisasi hover 12/18-state."),
            ("Tahap 3–4 (Rontgen)", "Poles lup terbuka, Controllability 12/12 & 18/18, Observability 10/12 & EKF."),
            ("Tahap 5–6 (Desain Adil)", "Quintic smoothstep, 6 arsitektur kontroler, Bryson's Rule & blind current."),
            ("Tahap 7 (Seleksi S1–S9)", "Adu 6 kontroler di arus Sadeng, noise S8 & 360-run Monte Carlo -> Pilih 1 Juara."),
        ],
        accent_color=C_BLUE, bg_color=C_WHITE, font_pt=12.0
    )

    add_bullets_card(
        s1, 6.80, 2.82, 5.98, 4.20,
        "FASE B — Validasi Realita X-in-the-Loop (Tahap 8–9: SIL TUNTAS)",
        [
            ("Tahap 8a (SIL Gazebo — TUNTAS)", "Uji seragam 4-waypoint arus Pantai Sadeng di ROS 2 + Gazebo + ArduSub + MOOS-IvP."),
            ("Bukti Konsistensi MIL <-> SIL", "Feedforward memangkas error LQR-I 75,6% di MIL dan 75,8% di SIL Gazebo!"),
            ("Tahap 8b–9a (Jembatan HIL)", "Evaluasi batas simulasi (tether & wajib posisi absolut USBL) menuju HIL Pixhawk."),
            ("Tahap 9b (Uji Kolam — SOP Siap)", "SOP 5-langkah isolasi masalah lapangan sebelum terjun ke Pantai Sadeng."),
        ],
        accent_color=C_EMERALD, bg_color=C_WHITE, font_pt=12.0
    )

    # =========================================================================
    # SLIDE 2: FONDASI FISIK & DAMPAK LINEARISASI HOVER (1:00 - 2:30)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header_and_footer(s2, 2, "01:00 – 02:30", "Fondasi Fisik BlueROV2 Heavy & Dampak Linearisasi Hover (Tahap 1–2)")

    add_kpi_box(s2, 0.45, 0.98, 2.95, 1.12, "APUNG PASIF (FAIL-SAFE)", "+2,0 N ke Atas", "W = 112,8 N  |  B = 114,8 N", accent=C_BLUE)
    add_kpi_box(s2, 3.60, 0.98, 2.95, 1.12, "EFEK BANDUL HIDROSTATIK", "zg = +2,0 cm", "CG di bawah CB (Roll/Pitch tipis)", accent=C_AMBER)
    add_kpi_box(s2, 6.75, 0.98, 2.95, 1.12, "SUMBU INERSIA TERBERAT", "Heave 26,07 kg", "Massa 11,5 kg + Added Mass 14,57 kg", accent=C_NAVY)
    add_kpi_box(s2, 9.90, 0.98, 2.98, 1.12, "PROPULSI 8 THRUSTER T200", "±40 N / Motor", "Rank Alokasi T+ = 6 Penuh (κ = 8,36)", accent=C_EMERALD)

    add_bullets_card(
        s2, 0.45, 2.30, 6.00, 4.68,
        "Tahap 1 — Karakteristik Plant Nonlinier 6-DOF (Wu 2018)",
        [
            ("6-DOF Penuh (4 Vectored + 4 Vertikal)", "Mampu bergerak independen di surge, sway, heave, roll, pitch, dan yaw."),
            ("Beban Tunak Kedalaman", "Apung +2,0 N membuat robot selalu terdorong naik jika kontroler tidak punya trim/integrator."),
            ("Kopling Nonlinier Kuat", "Gaya Coriolis + seret vorteks kuadratik D_NL|ν_r|ν_r mendominasi saat melawan arus."),
            ("Batas Fisik Aktuator", "Saturasi keras [-40, +40] N dan jeda propulsi τ_m = 0,05 s wajib masuk di simulasi."),
        ],
        accent_color=C_BLUE, font_pt=12.2
    )

    add_bullets_card(
        s2, 6.75, 2.30, 6.13, 4.68,
        "Tahap 2 — Dampak Linearisasi Hover -> Butuh 18-State",
        [
            ("Drag Kuadratik Hilang di v0 = 0", "Saat dilinearisasi pada hover diam, matriks A hanya melihat redaman linier kecil D_L."),
            ("Kelemahan LQR 12-State Murni", "Tanpa memori masa lalu, gaya arus tetap Pantai Sadeng membuat posisi robot melenceng jauh."),
            ("Solusi Augmentasi 18-State (LQR-I)", "Menambah 6 state integral error posisi/sudut (x_18 = [e_b, z, ν_tilde]) agar SSE = 0."),
            ("Wajib Anti-Windup", "Back-calculation (Tt = 1,0 s) mencegah memori integral meledak saat thruster jenuh ±40 N."),
        ],
        accent_color=C_EMERALD, font_pt=12.2
    )

    # =========================================================================
    # SLIDE 3: RONTGEN SISTEM, SENSOR & PERAN EKF (2:30 - 3:30)
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header_and_footer(s3, 3, "02:30 – 03:30", "Rontgen Kesehatan Sistem, Batas Sensor & Peran EKF (Tahap 3–4)")

    add_bullets_card(
        s3, 0.45, 0.98, 6.10, 6.00,
        "4 Temuan Kunci Audit Ruang Keadaan (A, B, C) & EKF",
        [
            ("Open-Loop Poles (12 Kutub)", "4 kutub tepat di 0 (x, y, z, yaw -> pasti hanyut tanpa kontrol) & 2 pasang kutub ayun roll-pitch beredaman sangat tipis (ζ = 4,5%)."),
            ("Controllability Penuh", "Rank = 12/12 (LQR) dan Rank = 18/18 (LQR-I) -> formasi 8 thruster sanggup mengendalikan seluruh sumbu & integral."),
            ("Observability & Peran Kritis USBL", "Rank = 12/12 dengan USBL, namun turun ke Rank = 10/12 tanpa USBL (hanya IMU+Bar30+DVL, karena DVL hanya ukur kecepatan bukan posisi x-y)."),
            ("Peran EKF Closed-Loop (Tahap 4)", "Menyaring derau sensor sebelum dikalikan gain kontroler; di SIL dijalankan oleh ArduSub NavEKF3 (24-State)."),
        ],
        accent_color=C_BLUE, font_pt=12.2
    )

    fit_image_in_box(
        s3,
        os.path.join(FIG_DIR, "six_ctrl_06_controllability_observability_usbl.png"),
        6.75, 0.98, 6.13, 6.00,
        caption="Bukti Audit SVD: Controllability 12/12, Observability (+USBL 12/12 vs No-USBL 10/12) & Peta Kutub"
    )

    # =========================================================================
    # SLIDE 4: DESAIN 6 KONTROLER & STANDAR UJI ADIL (3:30 - 4:30)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header_and_footer(s4, 4, "03:30 – 04:30", "Desain 6 Kontroler & Kerangka Ujian Adil (Tahap 5–6)")

    add_kpi_box(s4, 0.45, 0.98, 4.00, 1.15, "1. JALUR GERAK HALUS (C²)", "Quintic Smoothstep", "v & a awal/akhir = 0 (motor tidak kaget)", accent=C_BLUE)
    add_kpi_box(s4, 4.66, 0.98, 4.00, 1.15, "2. PENYETELAN SETARA & TERKUNCI", "Bryson's Rule + S0", "Skala fisik seragam + Anti-Windup Tt=1s", accent=C_EMERALD)
    add_kpi_box(s4, 8.88, 0.98, 4.00, 1.15, "3. KEADILAN GANGGUAN MUTLAK", "Blind Current", "0 bocoran kecepatan arus ke kontroler", accent=C_AMBER)

    add_styled_pptx_table(
        s4, 0.45, 2.30, 12.43, 4.68,
        ["Kontroler", "Cara Kerja Inti", "Keunggulan Utama", "Potensi Kelemahan yang Diuji"],
        [
            ["1. Conventional PID", "6 lup SISO terpisah tanpa model fisika", "Sederhana & sinyal tenang", "Lamban & kewalahan hadapi kopling arus"],
            ["2. Model-Based PID (Wu)", "Kompensasi fisika Fossen + PID virtual", "Akurat & tahan gangguan moderat", "Lebih peka derau dibanding gain optimal LQR-I"],
            ["3. Standard LQR (12-St)", "Gain optimal CARE pada hover + trim +2N", "Hemat energi & sangat halus", "Tanpa integral -> rawan hanyut kena arus"],
            ["4. MIMO LQR-I (18-St)", "LQR + 6 state integral error posisi/sudut", "Hapus steady-state error hingga 0", "Transien lambat & overshoot saat isi integral"],
            ["5. Proposed FF + LQR-I", "Invers dinamika Fossen (FF) + 18-St LQR-I", "Cepat, presisi arus & motor halus", "Butuh parameter nominal bodi yang wajar"],
            ["6. Model-Based SMC", "Permukaan luncur kokoh + boundary layer φ", "Paling kebal mismatch parameter", "Risiko chattering tinggi saat kena noise sensor"],
        ],
        col_widths=[2.45, 3.55, 3.15, 3.28],
        highlight_row=4,
        font_pt=10.5
    )

    # =========================================================================
    # SLIDE 5: ARSITEKTUR DIAGRAM BLOK PROPOSED FF + 18-STATE LQR-I (4:30 - 5:30)
    # =========================================================================
    s4b = prs.slides.add_slide(blank)
    add_header_and_footer(s4b, 5, "04:30 – 05:30", "Diagram Blok Arsitektur Usulan: Proposed Fossen FF + 18-State LQR-I")

    fit_image_in_box(
        s4b,
        os.path.join(FIG_DIR, "six_ctrl_07_block_diagram_ff_lqri.png"),
        0.40, 0.92, 12.53, 4.62,
        caption="Arsitektur Lup Tertutup 6-DOF MANTRA BlueROV2 Heavy (Terverifikasi 100% terhadap controllers_6dof_suite.py & Wu 2018)"
    )

    add_bullets_card(
        s4b, 0.40, 5.66, 4.05, 1.42,
        "1. Lengan Proaktif Fossen FF",
        [
            ("Tanpa Tunggu Error", "Menyuplai τ_FF inersia, Coriolis, drag & apung +2,0 N sejak t=0 (blind current)."),
        ],
        accent_color=C_BLUE, font_pt=9.8
    )
    add_bullets_card(
        s4b, 4.64, 5.66, 4.05, 1.42,
        "2. Umpan Balik 18-State LQR-I",
        [
            ("Gain Optimal CARE", "Koreksi MIMO τ_LQRI = K_P e_b + K_I z_I + K_D(ν_d − ν) menyapu sisa arus ke 0,1 mm."),
        ],
        accent_color=C_EMERALD, font_pt=9.8
    )
    add_bullets_card(
        s4b, 8.88, 5.66, 4.05, 1.42,
        "3. Alokasi T⁺ & Anti-Windup",
        [
            ("Aman Saat Jenuh ±40 N", "Selisih Δτ = τ_A − τ_cmd langsung mengoreksi Integral State (+K_I⁻¹Δτ / T_t, T_t=1s)."),
        ],
        accent_color=C_AMBER, font_pt=9.8
    )

    # =========================================================================
    # SLIDE 6: HASIL UJI MIL S1-S9 & BUKTI CHATTERING (5:30 - 7:00)
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header_and_footer(s5, 6, "05:30 – 07:00", "Hasil Uji MIL S1–S9: Akurasi Arus Sadeng vs Risiko Chattering (Tahap 7a)")

    add_kpi_box(s5, 0.45, 0.95, 4.00, 0.98, "LQR 12-STATE GUGUR", "MC Lulus: 21,7%", "Hanyut di S3 (20,5 cm) & S7 (1,64 m)", accent=C_CRIMSON, bg=C_CRIMSON_SOFT)
    add_kpi_box(s5, 4.66, 0.95, 4.00, 0.98, "SMC GUGUR OPERASI HARIAN", "Slew S8: 28,743 N/s", "Chattering 10,7x lebih kasar (bahaya ESC)", accent=C_CRIMSON, bg=C_CRIMSON_SOFT)
    add_kpi_box(s5, 8.88, 0.95, 4.00, 0.98, "PROPOSED FF + LQR-I UNGGUL", "Sadeng SSE: 0,1 mm", "RMSE S3: 5,78 cm (-75,6% vs LQR-I) & 2,68 N/s", accent=C_EMERALD, bg=C_EMERALD_SOFT)

    fit_image_in_box(
        s5,
        os.path.join(FIG_DIR, "six_ctrl_01_calm_vs_sadeng_tracking.png"),
        0.45, 2.05, 6.10, 4.98,
        caption="S1 (Air Tenang) vs S3 (Arus Pantai Sadeng 0,25 m/s): FF+LQR-I Tanpa Overshoot & Tanpa Hanyut"
    )
    fit_image_in_box(
        s5,
        os.path.join(FIG_DIR, "six_ctrl_03_actuator_chattering_S8.png"),
        6.75, 2.05, 6.13, 4.98,
        caption="S8 (Uji Derau Sensor): Bukti Ledakan Chattering SMC (28,7 N/s) vs Tenangnya FF+LQR-I (2,7 N/s)"
    )

    # =========================================================================
    # SLIDE 7: PARETO FRONTIER & BUKTI SIL 4-WAYPOINT (7:00 - 8:30)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header_and_footer(s6, 7, "07:00 – 08:30", "Dominasi Pareto Frontier & Bukti SIL 4-Waypoint Pantai Sadeng (Tahap 7b–8)")

    fit_image_in_box(
        s6,
        os.path.join(FIG_DIR, "six_ctrl_05_pareto_and_nopi_ranking.png"),
        0.45, 0.95, 6.05, 3.85,
        caption="Pareto Frontier: Proposed FF+LQR-I Mendominasi MB-PID di Akurasi & Kehalusan"
    )

    add_bullets_card(
        s6, 0.45, 4.92, 6.05, 2.12,
        "Mengapa FF + LQR-I Menang atas MB-PID?",
        [
            ("Dominasi Pareto Mutlak", "Unggul serentak di RMSE rata-rata (0,1162 vs 0,1213 m), Yaw (1,16° vs 1,74°), SSE Sadeng (0,1 vs 11,9 mm), P95 MC (0,218 vs 0,248 m) & noise S8 (2,68 vs 4,00 N/s)."),
            ("Konsistensi MIL <-> SIL", "Penurunan error -75,6% di MIL terkonfirmasi identik -75,8% di SIL Gazebo!"),
        ],
        accent_color=C_EMERALD, font_pt=10.5
    )

    fit_image_in_box(
        s6,
        os.path.join(FIG_DIR, "sil_03_proposed_ff_lqri.png"),
        6.68, 0.95, 6.20, 3.85,
        caption="Bukti SIL Gazebo + ArduSub + MOOS-IvP: Juara FF + LQR-I pada 4-Waypoint Pantai Sadeng"
    )

    add_styled_pptx_table(
        s6, 6.68, 4.92, 6.20, 2.12,
        ["Mode SIL (LAW)", "Durasi", "CTE RMSE", "Depth RMSE", "ROL / PIT Hold"],
        [
            ["CASCADED PID", "236,1 s", "7,030 m", "1,272 m", "-0,09° / +0,11°"],
            ["LQR-I (18-ST)", "78,4 s", "3,734 m", "1,527 m", "-0,06° / +0,17°"],
            ["FF + LQR-I (Juara)", "79,7 s", "0,904 m (-75,8%)", "0,013 m (1,3 cm)", "+0,74° / -0,33°"],
        ],
        col_widths=[1.75, 0.95, 1.35, 1.15, 1.00],
        highlight_row=2,
        font_pt=9.5
    )

    # =========================================================================
    # SLIDE 8: KEPUTUSAN AKHIR & SOP TROUBLESHOOTING KOLAM (8:30 - 10:00)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header_and_footer(s7, 8, "08:30 – 10:00", "Keputusan Akhir, Batas Sim-to-Real & SOP Uji Kolam (Tahap 8b–9)")

    add_bullets_card(
        s7, 0.45, 0.98, 5.95, 2.95,
        "Keputusan Pemilihan Pengendali MANTRA ROV",
        [
            ("Pengendali Utama: Proposed FF + LQR-I", "Lulus Monte Carlo 100%, SSE Sadeng 0,1 mm, kedalaman SIL 1,3 cm, saturasi 0% & motor aman bebas chattering."),
            ("Cadangan Utama: Model-Based PID", "Alternatif berbasis struktur PID bila diperlukan penyesuaian gain lapangan cepat."),
        ],
        accent_color=C_EMERALD, bg_color=C_WHITE, font_pt=11.8
    )

    add_bullets_card(
        s7, 0.45, 4.10, 5.95, 2.90,
        "Batas Validitas Simulasi (Kejujuran Ilmiah)",
        [
            ("Gaya Kabel Tether Dinamis", "MIL baru memodelkan beban konstan (S2), belum kelenturan kabel panjang di arus."),
            ("Syarat Mutlak Referensi Posisi USBL", "DVL hanya meredam laju drift kecepatan; tanpa USBL (observability 10/12), posisi absolut x-y tetap unobservable."),
        ],
        accent_color=C_AMBER, bg_color=C_WHITE, font_pt=11.8
    )

    add_bullets_card(
        s7, 6.62, 0.98, 6.26, 6.02,
        "Rencana HIL Pixhawk & SOP 5-Langkah Troubleshooting Kolam",
        [
            ("1. Motor Test 1–8 Darat/Permukaan", "Nyalakan 1550 PWM satu per satu; pastikan urutan kanal & arah putar CW/CCW persis matriks alokasi T+."),
            ("2. Audit Konvensi Sumbu & Kompas", "Cek tanda NED/FRD vs ENU/FLU pada IMU/Bar30 & jauhkan kompas dari gangguan arus kabel ESC."),
            ("3. Tes Tanda P-Only Satu Sumbu", "Nolkan Ki & Kd dengan tali pengaman; dorong bodi manual untuk memastikan thruster melawan ke arah benar."),
            ("4. Wajib Rekam 4 Sinyal Kunci", "Log serempak: state ukur η, referensi η_d, komando kontroler τ_cmd/integral, dan PWM T1–T8."),
            ("5. De-Tuning & Setel Trim Ballast", "Turunkan gain 20–30% bila muncul getaran jeda sensor & atur timah agar apung fisik +1,5 s.d. +2,5 N."),
        ],
        accent_color=C_BLUE, bg_color=C_WHITE, font_pt=11.6
    )

    # =========================================================================
    # SLIDE 9: LAMPIRAN CADANGAN Q&A (MONTE CARLO, HELIKS & PEMBANDING SIL)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header_and_footer(s8, 9, "LAMPIRAN Q&A", "Slide Cadangan Tanya-Jawab: Monte Carlo S9, Heliks S6 & Pembanding SIL")

    fit_image_in_box(
        s8,
        os.path.join(FIG_DIR, "six_ctrl_04_monte_carlo_60runs_boxplot_S9.png"),
        0.45, 0.95, 6.05, 2.98,
        caption="S9: Boxplot 360-Run Monte Carlo Acak (FF+LQR-I P95 = 0,218 m, Lulus 100%)"
    )
    fit_image_in_box(
        s8,
        os.path.join(FIG_DIR, "six_ctrl_02_helical_3d_trajectory_S6.png"),
        6.78, 0.95, 6.10, 2.98,
        caption="S6: Pelacakan Lintasan Heliks 3D Kontinu di Bawah Arus 0,25 m/s"
    )
    fit_image_in_box(
        s8,
        os.path.join(FIG_DIR, "sil_01_cascaded_pid.png"),
        0.45, 4.08, 6.05, 2.98,
        caption="SIL Pembanding 1: CASCADED PID (Durasi 236,1 s | CTE RMSE 7,030 m)"
    )
    fit_image_in_box(
        s8,
        os.path.join(FIG_DIR, "sil_02_lqri_18st.png"),
        6.78, 4.08, 6.10, 2.98,
        caption="SIL Pembanding 2: LQR-I 18-State Tanpa Feedforward (Durasi 78,4 s | CTE RMSE 3,734 m)"
    )

    os.makedirs(os.path.dirname(OUT_PPTX), exist_ok=True)
    prs.save(OUT_PPTX)
    print(f"[OK] Presentation saved: {OUT_PPTX}")


if __name__ == "__main__":
    build_deck()
