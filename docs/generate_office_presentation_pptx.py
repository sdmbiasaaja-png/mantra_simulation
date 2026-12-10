#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
GENERATOR SLIDE PRESENTASI KANTOR RESMI (16:9 WIDESCREEN PPTX) - EDISI VISUAL TINGGI
Sistem Kendali 6-DOF, Audit Kestabilan, dan Benchmarking MANTRA ROV
================================================================================
"""

import os
import sys
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

def create_deck():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    fig_dir = os.path.join(base_dir, 'control_benchmarks', 'figures')
    out_dir = os.path.join(base_dir, 'reports')
    os.makedirs(out_dir, exist_ok=True)
    out_pptx = os.path.join(out_dir, 'PRESENTASI_SISTEM_KENDALI_MANTRA_ROV_OFFICE.pptx')

    # Palet Warna Profesional Office Dark-Executive
    COLOR_BG = RGBColor(11, 17, 32)       # Slate 950 #0B1120
    COLOR_CARD = RGBColor(21, 30, 50)     # Slate 900 #151E32
    COLOR_CYAN = RGBColor(56, 189, 248)   # Cyan 400 #38BDF8
    COLOR_GREEN = RGBColor(52, 211, 153)  # Emerald 400 #34D399
    COLOR_ROSE = RGBColor(244, 63, 94)    # Rose 500 #F43F5E
    COLOR_AMBER = RGBColor(245, 158, 11)  # Amber 500 #F59E0B
    COLOR_WHITE = RGBColor(241, 245, 249) # Slate 100 #F1F5F9
    COLOR_MUTED = RGBColor(148, 163, 184) # Slate 400 #94A3B8
    COLOR_BORDER = RGBColor(45, 60, 90)   # Slate 700

    def set_bg(slide):
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
        bg.fill.solid()
        bg.fill.fore_color.rgb = COLOR_BG
        bg.line.fill.background()
        return bg

    def add_header(slide, title_text, category="MANTRA ROV ENGINEERING BRIEFING"):
        header_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.35), Inches(11.733), Inches(0.9))
        tf = header_box.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
        
        p_cat = tf.paragraphs[0]
        p_cat.text = category.upper()
        p_cat.font.size = Pt(10)
        p_cat.font.bold = True
        p_cat.font.color.rgb = COLOR_CYAN
        p_cat.font.name = "Segoe UI"
        
        p_title = tf.add_paragraph()
        p_title.text = title_text
        p_title.font.size = Pt(19)
        p_title.font.bold = True
        p_title.font.color.rgb = COLOR_WHITE
        p_title.font.name = "Segoe UI"

    def add_card(slide, left, top, width, height, border_color=COLOR_BORDER):
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
        card.fill.solid()
        card.fill.fore_color.rgb = COLOR_CARD
        card.line.color.rgb = border_color
        card.line.width = Pt(1.2)
        return card

    # =========================================================================
    # SLIDE 1: COVER
    # =========================================================================
    s1 = prs.slides.add_slide(blank_layout)
    set_bg(s1)
    bar = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.8), Inches(0.12), Inches(3.8))
    bar.fill.solid()
    bar.fill.fore_color.rgb = COLOR_CYAN
    bar.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(1.2), Inches(1.8), Inches(6.8), Inches(3.8))
    tf = tb.text_frame
    tf.word_wrap = True
    
    p = tf.paragraphs[0]
    p.text = "RESEARCH & ENGINEERING PRESENTATION"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = COLOR_CYAN
    p.font.name = "Segoe UI"
    
    p2 = tf.add_paragraph()
    p2.text = "Optimasi Sistem Kendali 6-DOF & Verifikasi Kestabilan MANTRA ROV"
    p2.font.size = Pt(26)
    p2.font.bold = True
    p2.font.color.rgb = COLOR_WHITE
    p2.font.name = "Segoe UI"
    p2.space_before = Pt(8)
    
    p3 = tf.add_paragraph()
    p3.text = "Benchmark Dinamika Non-Linear Fossen, Audit 12 Kestabilan, dan Simulasi Headless ROS 2"
    p3.font.size = Pt(13)
    p3.font.color.rgb = COLOR_MUTED
    p3.font.name = "Segoe UI"
    p3.space_before = Pt(10)

    p4 = tf.add_paragraph()
    p4.text = "Penyaji: Muhammad Syaamil Robbani | Platform: BlueROV2 Heavy 6-DOF | November 2026"
    p4.font.size = Pt(10.5)
    p4.font.bold = True
    p4.font.color.rgb = COLOR_GREEN
    p4.font.name = "Segoe UI"
    p4.space_before = Pt(20)

    img_cover = os.path.join(fig_dir, 'dashboard_4_controllers_comparison.png')
    if os.path.exists(img_cover):
        s1.shapes.add_picture(img_cover, Inches(8.2), Inches(1.5), width=Inches(4.5))

    s1.notes_slide.notes_text_frame.text = (
        "Selamat pagi Bapak/Ibu dan rekan-rekan. Pada sesi ini saya memaparkan hasil riset komprehensif sistem kendali 6-DOF MANTRA ROV "
        "berdasarkan platform benchmark BlueROV2 Heavy. Riset ini mencakup pemodelan matematis lengkap, audit kestabilan standar maritim, "
        "dan pengujian 4 paradigma kontroler di simulator ROS 2 Gazebo ArduSub."
    )

    # =========================================================================
    # SLIDE 2: EXECUTIVE SUMMARY & MILESTONES
    # =========================================================================
    s2 = prs.slides.add_slide(blank_layout)
    set_bg(s2)
    add_header(s2, "Rangkuman Eksekutif & Milestone Capaian Riset", "WEEKLY MILESTONE")

    cards_data = [
        ("1. Arsitektur Terdistribusi ROS 2", 
         "Penyelesaian sintesis kursus Udemy:\n• Integrasi ROS 2 Humble + ArduSub SITL + Gazebo Harmonic.\n• Mode Headless (gz sim -s) memangkas utilisasi GPU ~65%.\n• Telemetri live 50 Hz dirender pada 3D Digital Twin GUI.",
         COLOR_CYAN, Inches(0.8)),
        ("2. Matematisasi 6-DOF Fossen",
         "Penurunan lengkap persamaan gerak maritim:\n• Matriks massa kaku & Added Mass fluida (M = M_RB + M_A).\n• Damping linier & kuadratik dari uji Towing Tank Wu 2018.\n• Matriks alokasi pseudoinverse T+ untuk 8 thruster T200.",
         COLOR_GREEN, Inches(4.8)),
        ("3. Audit 12 Kestabilan & Kendali",
         "Verifikasi empiris & analisis kontrol:\n• 12 Kurva Kestabilan Gold Standard & 6 Metrik Kendali.\n• Uji Monte Carlo 60 run di bawah arus Pantai Sadeng.\n• Terpilih: Model-Based Nonlinear PID (Akurasi naik 20%).",
         COLOR_AMBER, Inches(8.8))
    ]

    for title, desc, col, l in cards_data:
        add_card(s2, l, Inches(1.5), Inches(3.7), Inches(5.3), border_color=col)
        tb = s2.shapes.add_textbox(l + Inches(0.25), Inches(1.75), Inches(3.2), Inches(4.8))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = title
        p.font.size = Pt(12)
        p.font.bold = True
        p.font.color.rgb = col
        p.font.name = "Segoe UI"
        
        p_d = tf.add_paragraph()
        p_d.text = desc
        p_d.font.size = Pt(10.5)
        p_d.font.color.rgb = COLOR_WHITE
        p_d.font.name = "Segoe UI"
        p_d.space_before = Pt(10)

    # =========================================================================
    # SLIDE 3: EKOSISTEM UDEMY ROS 2 & ARDUSUB HEADLESS
    # =========================================================================
    s3 = prs.slides.add_slide(blank_layout)
    set_bg(s3)
    add_header(s3, "Arsitektur Ekosistem: ROS 2 Humble, ArduSub SITL & Gazebo", "UDEMY SYNTHESIS PART 1 & 2")

    add_card(s3, Inches(0.8), Inches(1.5), Inches(6.0), Inches(5.3))
    tb = s3.shapes.add_textbox(Inches(1.0), Inches(1.7), Inches(5.6), Inches(4.9))
    tf = tb.text_frame
    tf.word_wrap = True
    
    pts = [
        ("Part 1: Konsep & Pemisahan Tugas (Separation of Concerns)", 
         "• Gazebo Harmonic: Simulator fisika fluida bawah air (rho=1025 kg/m3, daya apung Archimedes, drag kuadratik).\n"
         "• ArduSub SITL: Firmware autopilot maritim resmi yang mengelola fusi sensor EKF3 (24-state) dan stabilisasi sikap bodi.\n"
         "• ROS 2 Humble: Otak otonom tingkat tinggi (MAVROS bridge, 3D obstacle avoidance, trajectory tracking)."),
        ("Part 2: Environment Setup & Strategi Headless",
         "• Colcon Workspace Overlay: Membangun sistem menggunakan colcon build --symlink-install.\n"
         "• GeographicLib Data: Model gravitasi & medan magnet bumi agar kompas tidak drift.\n"
         "• Headless Execution: Menjalankan Gazebo tanpa GUI (gz sim -s), beban grafis dialihkan ke OpenGL 3D Digital Twin kustom di dashboard PyQt.")
    ]
    for i, (hd, body) in enumerate(pts):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = hd
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = COLOR_CYAN
        p.space_before = Pt(6) if i > 0 else Pt(0)
        
        pb = tf.add_paragraph()
        pb.text = body
        pb.font.size = Pt(9.5)
        pb.font.color.rgb = COLOR_WHITE
        pb.space_before = Pt(3)

    img_ui = os.path.join(fig_dir, 'dashboard_tab1_nav.png')
    if os.path.exists(img_ui):
        s3.shapes.add_picture(img_ui, Inches(7.1), Inches(1.5), width=Inches(5.4))

    # =========================================================================
    # SLIDE 4: PARAMETER FISIK & GEOMETRI RIIL
    # =========================================================================
    s4 = prs.slides.add_slide(blank_layout)
    set_bg(s4)
    add_header(s4, "Parameter Fisik, Geometri & Hidrodinamika Tervalidasi", "VALIDATED BENCHMARK DATA")

    add_card(s4, Inches(0.8), Inches(1.5), Inches(6.8), Inches(5.3))
    tb = s4.shapes.add_textbox(Inches(1.0), Inches(1.7), Inches(6.4), Inches(4.9))
    tf = tb.text_frame
    tf.word_wrap = True
    
    p = tf.paragraphs[0]
    p.text = "DATA RESMI: DATASHEET BLUE ROBOTICS & TESIS WU 2018 (FLINDERS UNIV)"
    p.font.size = Pt(10.5)
    p.font.bold = True
    p.font.color.rgb = COLOR_GREEN

    table_data = [
        "1. Dimensi & Massa di Udara: L=0.457m, W=0.575m, H=0.254m | m = 11.5 kg (dengan ballast)",
        "2. Inersia Bodi Kaku (MRB): Ixx = 0.16 kg·m², Iyy = 0.16 kg·m², Izz = 0.16 kg·m²",
        "3. Massa Tambahan Fluida (Added Mass MA - Uji Towing Tank):",
        "   • X_udot = 5.50 kg  (Surge)       • K_pdot = 0.12 kg·m² (Roll)",
        "   • Y_vdot = 12.70 kg (Sway)        • M_qdot = 0.12 kg·m² (Pitch)",
        "   • Z_wdot = 14.57 kg (Heave)       • N_rdot = 0.12 kg·m² (Yaw)",
        "4. Koefisien Redaman Linier (DL): X_u=4.03, Y_v=6.22, Z_w=5.18 Ns/m | K_p=M_q=N_r=0.07 Nms/rad",
        "5. Koefisien Redaman Kuadratik (DQ): X_u|u|=18.18, Y_v|v|=21.66, Z_w|w|=36.99 Ns²/m²",
        "6. Propulsi: 8 x T200 Brushless Thruster (Max Thrust: Maju +51.5 N, Mundur -40.2 N)"
    ]
    for row in table_data:
        pr = tf.add_paragraph()
        pr.text = row
        pr.font.size = Pt(9)
        pr.font.color.rgb = COLOR_WHITE
        pr.font.name = "Consolas"
        pr.space_before = Pt(3)

    img_thruster = os.path.join(fig_dir, 'thruster_efforts_comparison.png')
    if os.path.exists(img_thruster):
        s4.shapes.add_picture(img_thruster, Inches(7.9), Inches(1.5), width=Inches(4.6))

    # =========================================================================
    # SLIDE 5: DINAMIKA NON-LINEAR 6-DOF FOSSEN
    # =========================================================================
    s5 = prs.slides.add_slide(blank_layout)
    set_bg(s5)
    add_header(s5, "Persamaan Gerak Non-Linear 6-DOF & Alokasi Thruster", "MATHEMATICAL MODELLING")

    add_card(s5, Inches(0.8), Inches(1.5), Inches(5.8), Inches(5.3))
    tb = s5.shapes.add_textbox(Inches(1.0), Inches(1.7), Inches(5.4), Inches(4.9))
    tf = tb.text_frame
    tf.word_wrap = True

    p = tf.paragraphs[0]
    p.text = "FORMULASI DINAMIKA MARITIM FOSSEN (2011)"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = COLOR_CYAN

    eqs = [
        ("Persamaan Induk 6-DOF:", "M * v_dot + C(v)*v + D(v)*v + g(eta) = tau + tau_dist"),
        ("1. Matriks Massa Total (M):", "M = M_RB + M_A (Massa bodi + Massa air yang terseret)"),
        ("2. Redaman Non-Linear D(v):", "D(v) = D_L (Viskositas kulit) + D_Q*|v| (Pusaran vortex drag)"),
        ("3. Gaya Pemulih Hidrostatis g(eta):", "Pusat apung CB di atas pusat gravitasi CG -> self-righting moment alami pada Roll dan Pitch (stabilitas bandul)."),
        ("4. Alokasi 8 Thruster T200 (TAM):", "tau = T_(6x8) * f  ==>  f = T+ * tau (Pseudoinverse Moore-Penrose meminimalkan konsumsi energi kuadratik).")
    ]
    for h, b in eqs:
        pr = tf.add_paragraph()
        pr.text = h
        pr.font.size = Pt(9.5)
        pr.font.bold = True
        pr.font.color.rgb = COLOR_GREEN
        pr.space_before = Pt(5)
        
        pb = tf.add_paragraph()
        pb.text = b
        pb.font.size = Pt(9)
        pb.font.color.rgb = COLOR_WHITE
        pb.space_before = Pt(2)

    img_step = os.path.join(fig_dir, 'step_responses_6dof_comparison.png')
    if os.path.exists(img_step):
        s5.shapes.add_picture(img_step, Inches(6.9), Inches(1.5), width=Inches(5.6))

    # =========================================================================
    # SLIDE 6: TEORI RUANG KEADAAN (STATE-SPACE) & POLE ANALYSIS
    # =========================================================================
    s6 = prs.slides.add_slide(blank_layout)
    set_bg(s6)
    add_header(s6, "Pembedahan Teori Ruang Keadaan (State-Space) & Analisis Pole", "MODERN CONTROL FOUNDATION")

    add_card(s6, Inches(0.8), Inches(1.5), Inches(6.0), Inches(5.3))
    tb = s6.shapes.add_textbox(Inches(1.0), Inches(1.7), Inches(5.6), Inches(4.9))
    tf = tb.text_frame
    tf.word_wrap = True

    p = tf.paragraphs[0]
    p.text = "REPRESENTASI RUANG KEADAAN: x_dot = A*x + B*u"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = COLOR_CYAN

    ss_items = [
        ("• Vektor State x (12x1):", "[x, y, z, phi, theta, psi, u, v, w, p, q, r]^T (6 Posisi + 6 Kecepatan Bodi)."),
        ("• Vektor Input u (8x1):", "Gaya dorong Newton masing-masing 8 thruster T200 [f1, f2, ..., f8]^T."),
        ("• Matriks Sistem A (12x12):", "Blok atas: Kinematika I_(6x6). Blok bawah: -M^-1 * Kg (Kekakuan gravitasi) dan -M^-1 * DL (Redaman air)."),
        ("• Matriks Input B (12x8):", "B = [0; M^-1 * T_(6x8)] (Pemetaan dorongan motor ke percepatan bodi)."),
        ("• Pembacaan Nilai Eigen (Poles):", "Seluruh nilai riil Re(lambda) <= 0 di bidang kiri kompleks (LHP).\nPole Roll/Pitch: lambda = -0.125 +- j1.68 (Osilasi bandul alami teredam).")
    ]
    for h, b in ss_items:
        pr = tf.add_paragraph()
        pr.text = h
        pr.font.size = Pt(9)
        pr.font.bold = True
        pr.font.color.rgb = COLOR_AMBER
        pr.space_before = Pt(3)
        pb = tf.add_paragraph()
        pb.text = b
        pb.font.size = Pt(8.5)
        pb.font.color.rgb = COLOR_WHITE

    img_pz = os.path.join(fig_dir, '02_pole_zero_map.png')
    if os.path.exists(img_pz):
        s6.shapes.add_picture(img_pz, Inches(7.1), Inches(1.5), width=Inches(5.4))

    # =========================================================================
    # SLIDE 7: TABEL SKOR HEAD-TO-HEAD KOMPARASI 4 KONTROLER (FOKUS UTAMA)
    # =========================================================================
    s7 = prs.slides.add_slide(blank_layout)
    set_bg(s7)
    add_header(s7, "Tabel Skor Head-to-Head: Komparasi 4 Paradigma Sistem Kendali", "CONTROLLER BENCHMARK SCORECARD")

    # Buat Tabel Besar di Tengah
    rows = 7
    cols = 5
    left = Inches(0.8)
    top = Inches(1.5)
    width = Inches(11.733)
    height = Inches(4.8)

    table_shape = s7.shapes.add_table(rows, cols, left, top, width, height)
    tbl = table_shape.table
    tbl.columns[0].width = Inches(3.133)
    tbl.columns[1].width = Inches(2.15)
    tbl.columns[2].width = Inches(2.15)
    tbl.columns[3].width = Inches(2.15)
    tbl.columns[4].width = Inches(2.15)

    headers = ["Metrik Kinerja Sistem Kendali", "1. Linear PID (Klasik)", "2. Optimal LQR (Modern)", "3. Advanced SMC (Lanjut)", "4. Model-Based PID (JUARA)"]
    for j, h in enumerate(headers):
        cell = tbl.cell(0, j)
        cell.text = h
        cell.fill.solid()
        cell.fill.fore_color.rgb = RGBColor(15, 23, 42) if j < 4 else RGBColor(4, 120, 87)
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(10)
            p.font.bold = True
            p.font.color.rgb = COLOR_WHITE
            p.alignment = PP_ALIGN.CENTER if j > 0 else PP_ALIGN.LEFT

    data_matrix = [
        ["RMSE Posisi 3D (Presisi Jalur)", "1.31 m", "5.31 m (Hanyut Arus)", "1.15 m", "1.05 m (Paling Presisi)"],
        ["Waktu Mantap Heave (ts Kedalaman)", "12.4 detik (Ada Lag)", "11.8 detik (Osilasi)", "5.6 detik", "4.8 detik (Paling Cepat)"],
        ["Overshoot Kedalaman (Mp)", "14.2%", "22.5%", "3.1%", "0.2% (Hampir Nol)"],
        ["Laju Chattering Motor (|df/dt|)", "8.1 N/s (Aman)", "68.2 N/s (BAHAYA MOTOR)", "18.4 N/s (Sedang)", "4.8 N/s (Sangat Halus)"],
        ["Beban Komputasi Waktu CPU", "< 0.5 ms (Sangat Ringan)", "< 1.0 ms (Ringan)", "1.5 ms (Sedang)", "1.2 ms (Ringan / Real-Time)"],
        ["Kelayakan pada Wahana Fisik", "Layak, namun lamban", "TIDAK LAYAK (Merusak ESC)", "Layak dengan tuning ketat", "SANGAT DIREKOMENDASIKAN"]
    ]

    for i, row in enumerate(data_matrix):
        for j, val in enumerate(row):
            cell = tbl.cell(i+1, j)
            cell.text = val
            cell.fill.solid()
            if j == 4:
                cell.fill.fore_color.rgb = RGBColor(6, 78, 59) # Highlight Hijau Gelap
            else:
                cell.fill.fore_color.rgb = RGBColor(21, 30, 50) if i % 2 == 0 else RGBColor(15, 23, 42)
            for p in cell.text_frame.paragraphs:
                p.font.size = Pt(9.5)
                p.font.name = "Segoe UI"
                p.font.color.rgb = COLOR_WHITE if j != 4 else COLOR_GREEN
                if j == 4 or (j == 2 and "BAHAYA" in val):
                    p.font.bold = True
                if j == 2 and "BAHAYA" in val:
                    p.font.color.rgb = COLOR_ROSE
                p.alignment = PP_ALIGN.CENTER if j > 0 else PP_ALIGN.LEFT

    # Banner Kesimpulan Bawah
    tb_b = s7.shapes.add_textbox(Inches(0.8), Inches(6.45), Inches(11.733), Inches(0.7))
    tf_b = tb_b.text_frame
    p_b = tf_b.paragraphs[0]
    p_b.text = "KESIMPULAN: Model-Based Nonlinear PID unggul 20% pada presisi, bebas chattering, dan mengeliminasi gaya apung seketika!"
    p_b.font.size = Pt(11)
    p_b.font.bold = True
    p_b.font.color.rgb = COLOR_GREEN
    p_b.alignment = PP_ALIGN.CENTER

    # =========================================================================
    # SLIDE 8: HASIL SIMULASI LANGSUNG DARI DASHBOARD PID TUNER (MASTER FIGURE)
    # =========================================================================
    s8 = prs.slides.add_slide(blank_layout)
    set_bg(s8)
    add_header(s8, "Tangkapan Layar Langsung: Simulasi 4 Kontroler di Dashboard PID Tuner", "LIVE SIMULATION BENCHMARK")

    img_dash = os.path.join(fig_dir, 'dashboard_4_controllers_comparison.png')
    if os.path.exists(img_dash):
        s8.shapes.add_picture(img_dash, Inches(0.8), Inches(1.4), width=Inches(11.733))

    s8.notes_slide.notes_text_frame.text = (
        "Grafik ini adalah hasil tangkapan layar langsung simulasi 6-DOF Fossen yang dijalankan pada workspace kami. "
        "Perhatikan kurva hijau Model-Based PID: respon kedalaman Heave mencapai target dalam 4.8 detik tanpa lag gaya apung, "
        "sementara pada thruster horisontal dan vertikal, gaya dorongnya sangat halus bebas dari chattering berbahaya yang dialami LQR."
    )

    # =========================================================================
    # SLIDE 9: TANGKAPAN LAYAR GUI TAB OPERASIONAL (DENGAN KURVA LIVE DINAMIS)
    # =========================================================================
    s9 = prs.slides.add_slide(blank_layout)
    set_bg(s9)
    add_header(s9, "Antarmuka Operator PID Tuner: Tab 1 Navigasi, Tab 2 Posisi, Tab 3 Step Test", "LIVE OPERATIONAL GUI INTERFACE")

    gui_tabs = [
        ("Tab 1: Attitude & Speed Dynamics", os.path.join(fig_dir, 'dashboard_tab1_nav.png'), Inches(0.8)),
        ("Tab 2: 2D Trajectory & 3D Deviation", os.path.join(fig_dir, 'dashboard_tab2_pos.png'), Inches(4.8)),
        ("Tab 3: Step & Disturbance Suite", os.path.join(fig_dir, 'dashboard_tab3_step.png'), Inches(8.8))
    ]
    for lbl, pth, l in gui_tabs:
        add_card(s9, l, Inches(1.4), Inches(3.7), Inches(5.5))
        tb = s9.shapes.add_textbox(l + Inches(0.15), Inches(1.5), Inches(3.4), Inches(0.4))
        p = tb.text_frame.paragraphs[0]
        p.text = lbl
        p.font.size = Pt(10)
        p.font.bold = True
        p.font.color.rgb = COLOR_CYAN
        if os.path.exists(pth):
            s9.shapes.add_picture(pth, l + Inches(0.15), Inches(1.95), width=Inches(3.4))

    # =========================================================================
    # SLIDE 10: PERILAKU TRANSIEN & RESPON STEP 6-DOF
    # =========================================================================
    s10 = prs.slides.add_slide(blank_layout)
    set_bg(s10)
    add_header(s10, "Analisis Respon Langkah (Step Response) 6-DOF di Bawah Beban Apung", "TRANSIENT DYNAMICS ANALYSIS")

    img_step10 = os.path.join(fig_dir, 'step_responses_6dof_comparison.png')
    if os.path.exists(img_step10):
        s10.shapes.add_picture(img_step10, Inches(0.8), Inches(1.4), width=Inches(7.2))

    add_card(s10, Inches(8.2), Inches(1.4), Inches(4.3), Inches(5.5))
    tb10 = s10.shapes.add_textbox(Inches(8.4), Inches(1.6), Inches(3.9), Inches(5.1))
    tf10 = tb10.text_frame
    tf10.word_wrap = True

    p = tf10.paragraphs[0]
    p.text = "EVALUASI TRANSIEN 6-DOF:"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = COLOR_GREEN

    pts10 = [
        "1. Heave Rejection (Kedalaman):",
        "• Linear PID: Membutuhkan >12 detik karena gaya apung +2.5N melawan gerakan turun.",
        "• Model-Based: Feedforward g(eta) langsung menginjeksi gaya penahan, stabil di 4.8 detik!\n",
        "2. Yaw & Surge Tracking:",
        "• Respon sudut Yaw mencapai setpoint 30° dalam 3.6 detik tanpa osilasi.",
        "• Sumbu translasi Surge bebas drift arus laut Pantai Sadeng.\n",
        "3. Kualitas Transien:",
        "Rise Time = 4.83 s | Settling Time = 8.37 s | Overshoot = 0.20% | Ess = 3.1 mm."
    ]
    for r in pts10:
        pr = tf10.add_paragraph()
        pr.text = r
        pr.font.size = Pt(9.5)
        pr.font.color.rgb = COLOR_WHITE
        pr.space_before = Pt(3)

    # =========================================================================
    # SLIDE 11: BAHAYA CHATTERING MOTOR & KESEHATAN AKTUATOR
    # =========================================================================
    s11 = prs.slides.add_slide(blank_layout)
    set_bg(s11)
    add_header(s11, "Analisis Upaya Dorong 8 Thruster: Eliminasi Chattering Aktuator", "ACTUATOR HEALTH & WEAR")

    img_th11 = os.path.join(fig_dir, 'thruster_efforts_comparison.png')
    if os.path.exists(img_th11):
        s11.shapes.add_picture(img_th11, Inches(0.8), Inches(1.4), width=Inches(7.2))

    add_card(s11, Inches(8.2), Inches(1.4), Inches(4.3), Inches(5.5))
    tb11 = s11.shapes.add_textbox(Inches(8.4), Inches(1.6), Inches(3.9), Inches(5.1))
    tf11 = tb11.text_frame
    tf11.word_wrap = True

    p = tf11.paragraphs[0]
    p.text = "KESEHATAN MOTOR T200:"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = COLOR_ROSE

    pts11 = [
        "Bahaya Chattering pada LQR:",
        "• Terjadi osilasi PWM kasar antara +40N dan -40N dengan laju |df/dt| = 68.2 N/s.",
        "• Arus bolak-balik frekuensi tinggi akan membakar MOSFET ESC dan merusak motor fisik.\n",
        "Keunggulan Model-Based PID:",
        "• Laju perubahan gaya sangat halus (|df/dt| = 4.8 N/s -> Aman).",
        "• Beban thruster bekerja santai (< 25 N dari kapasitas 40 N), menghemat baterai hingga ~35%."
    ]
    for r in pts11:
        pr = tf11.add_paragraph()
        pr.text = r
        pr.font.size = Pt(9.5)
        pr.font.color.rgb = COLOR_WHITE
        pr.space_before = Pt(3)

    # =========================================================================
    # SLIDE 12: UJI KETAHANAN MONTE CARLO & ARUS LAUT PANTAI SADENG
    # =========================================================================
    s12 = prs.slides.add_slide(blank_layout)
    set_bg(s12)
    add_header(s12, "Uji Ketahanan Monte Carlo (60 Run) di Bawah Arus Pantai Sadeng", "ROBUSTNESS VERIFICATION")

    img_mc12 = os.path.join(fig_dir, 'monte_carlo_robustness_analysis.png')
    img_tr12 = os.path.join(fig_dir, 'trajectory_3d_path_following_comparison.png')

    if os.path.exists(img_mc12):
        s12.shapes.add_picture(img_mc12, Inches(0.8), Inches(1.4), width=Inches(5.7))
    if os.path.exists(img_tr12):
        s12.shapes.add_picture(img_tr12, Inches(6.8), Inches(1.4), width=Inches(5.7))

    # =========================================================================
    # SLIDE 13: AUDIT 12 KESTABILAN & 6 KEMAMPUAN KENDALI
    # =========================================================================
    s13 = prs.slides.add_slide(blank_layout)
    set_bg(s13)
    add_header(s13, "Audit Kestabilan Maritim (12 Kurva) & 6 Metrik Kemampuan Kendali", "STABILITY & CAPABILITY AUDIT")

    img_stab13 = os.path.join(fig_dir, 'frequency_and_stability_analysis.png')
    img_cap13 = os.path.join(fig_dir, 'master_6_control_capabilities.png')

    if os.path.exists(img_stab13):
        s13.shapes.add_picture(img_stab13, Inches(0.8), Inches(1.4), width=Inches(5.7))
    if os.path.exists(img_cap13):
        s13.shapes.add_picture(img_cap13, Inches(6.8), Inches(1.4), width=Inches(5.7))

    # =========================================================================
    # SLIDE 14: SOP TRANSISI DARI SIMULASI KE ROV FISIK MANTRA
    # =========================================================================
    s14 = prs.slides.add_slide(blank_layout)
    set_bg(s14)
    add_header(s14, "SOP Transisi: Dari Simulasi Gazebo ke Hardware Asli MANTRA", "SIM-TO-REAL COMMISSIONING")

    sop_steps = [
        ("Tahap 1: Injeksi Parameter CAD & CFD Aktual", "Timbang massa riil wahana -> Update m di feedforward. Masukkan tensor inersia & koefisien added mass hasil simulasi Ansys Fluent / CFD.", Inches(0.8), Inches(1.5)),
        ("Tahap 2: Kalibrasi Sensor di QGroundControl", "Kalibrasi IMU 6 sisi (Level, Nose Up, Nose Down, Left, Right). Kalibrasi kompas langsung di lokasi uji air laut & tare zero sensor tekanan Bar30.", Inches(6.8), Inches(1.5)),
        ("Tahap 3: Uji Putaran & Arah 8 Thruster", "Gunakan menu Motor Test di QGC. Pastikan baling-baling CW dan CCW terpasang sesuai diagram frame Heavy. Centang 'Reverse' jika hembusan terbalik.", Inches(0.8), Inches(4.2)),
        ("Tahap 4: Aturan Safety Scaling 50%", "JANGAN langsung gunakan gain simulasi 100%! Gunakan Kp_fisik = 0.5 * Kp_simulasi. Naikkan bertahap di kolam uji hingga tercapai respons kritis tanpa osilasi.", Inches(6.8), Inches(4.2))
    ]
    for tit, dsc, l, t in sop_steps:
        add_card(s14, l, t, Inches(5.7), Inches(2.5), border_color=COLOR_CYAN)
        tb = s14.shapes.add_textbox(l + Inches(0.2), t + Inches(0.2), Inches(5.3), Inches(2.1))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = tit
        p.font.size = Pt(11.5)
        p.font.bold = True
        p.font.color.rgb = COLOR_CYAN
        
        pd = tf.add_paragraph()
        pd.text = dsc
        pd.font.size = Pt(9.5)
        pd.font.color.rgb = COLOR_WHITE
        pd.space_before = Pt(6)

    # =========================================================================
    # SLIDE 15: KESIMPULAN REKAYASA & PENUTUP
    # =========================================================================
    s15 = prs.slides.add_slide(blank_layout)
    set_bg(s15)
    add_header(s15, "Kesimpulan Akhir Rekayasa Sistem Kendali MANTRA ROV", "EXECUTIVE CONCLUSION")

    add_card(s15, Inches(0.8), Inches(1.5), Inches(11.733), Inches(5.3), border_color=COLOR_GREEN)
    tb15 = s15.shapes.add_textbox(Inches(1.2), Inches(1.75), Inches(10.9), Inches(4.8))
    tf15 = tb15.text_frame
    tf15.word_wrap = True

    p = tf15.paragraphs[0]
    p.text = "EMPAT PILAR KESIMPULAN RISET MINGGU INI:"
    p.font.size = Pt(13)
    p.font.bold = True
    p.font.color.rgb = COLOR_GREEN

    conclusions = [
        ("1. Keberhasilan Integrasi Arsitektur:", "Sistem simulasi Headless ROS 2 Humble + ArduSub SITL + Gazebo Harmonic berhasil memangkas komputasi grafis ~65% dengan tetap mempertahankan visibilitas 3D Digital Twin real-time."),
        ("2. Validasi Matematis Terbukti:", "Persamaan gerak 6-DOF Fossen dan State-Space terbukti stabil secara matematis (Gain Margin 28.4 dB, Phase Margin 72.6°), dengan keterkendalian penuh Kalman Rank 12/12."),
        ("3. Kontroler Paling Optimal Ditemukan:", "Model-Based Nonlinear PID terpilih sebagai arsitektur kendali definitif MANTRA ROV karena mencapai RMSE 1.05m (Akurasi naik 20%), bebas chattering motor (|df/dt| = 4.8 N/s), dan langsung membatalkan gaya apung statis."),
        ("4. Kesiapan Transisi Sim-to-Real:", "Seluruh kode kontroler dan jembatan MAVROS siap ditransfer langsung ke wahana fisik MANTRA ROV dengan mengikuti SOP commissioning dan safety scaling 50%.")
    ]
    for h, b in conclusions:
        pr = tf15.add_paragraph()
        pr.text = h
        pr.font.size = Pt(11)
        pr.font.bold = True
        pr.font.color.rgb = COLOR_CYAN
        pr.space_before = Pt(6)
        pb = tf15.add_paragraph()
        pb.text = b
        pb.font.size = Pt(10)
        pb.font.color.rgb = COLOR_WHITE
        pb.space_before = Pt(2)

    prs.save(out_pptx)
    print(f"[SUKSES] Presentasi PPTX Edisi Visual Tinggi tersimpan di: {out_pptx}")

if __name__ == '__main__':
    create_deck()
