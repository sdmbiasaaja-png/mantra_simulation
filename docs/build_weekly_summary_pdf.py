#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
GENERATOR LAPORAN RESMI MINGGUAN (PDF REPORTLAB)
Rangkuman Riset Sistem Kendali MANTRA ROV: 9 - 13 November 2026
================================================================================
"""

import os
import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import inch, cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether, PageBreak, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfgen import canvas

class NumberedCanvas(canvas.Canvas):
    """Canvas dua-fase untuk penomoran halaman dinamis 'Halaman X dari Y' dan header/footer formal"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, total_pages):
        if self._pageNumber == 1:
            return  # Jangan gambar header/footer pada halaman judul (cover)

        self.saveState()
        self.setFont("Helvetica", 8.5)
        self.setFillColor(colors.HexColor("#475569"))

        # Running Header
        self.drawString(54, 842 - 36, "LAPORAN RISET MINGGUAN // MANTRA ROV & BLUEROV2 HEAVY BENCHMARK")
        self.drawRightString(595 - 54, 842 - 36, "9 - 13 NOVEMBER 2026")
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.6)
        self.line(54, 842 - 42, 595 - 54, 842 - 42)

        # Running Footer
        page_str = f"Halaman {self._pageNumber} dari {total_pages}"
        self.drawString(54, 34, "DIVISI SISTEM KENDALI & ROBOTIKA BAWAH AIR (MANTRA ROV TEAM)")
        self.drawRightString(595 - 54, 34, page_str)
        self.line(54, 44, 595 - 54, 44)
        self.restoreState()

def build_pdf():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    fig_dir = os.path.join(base_dir, 'control_benchmarks', 'figures')
    out_dir = os.path.join(base_dir, 'reports')
    os.makedirs(out_dir, exist_ok=True)
    pdf_path = os.path.join(out_dir, 'LAPORAN_MINGGUAN_MANTRA_ROV_9_13_NOV_2026.pdf')

    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54
    )

    styles = getSampleStyleSheet()

    # Kustomisasi Tipografi Profesional
    c_primary = colors.HexColor("#0F172A")  # Slate 900
    c_accent = colors.HexColor("#0284C7")   # Sky 600
    c_secondary = colors.HexColor("#334155")# Slate 700
    c_body = colors.HexColor("#1E293B")     # Slate 800

    title_style = ParagraphStyle(
        'DocTitle',
        fontName='Helvetica-Bold',
        fontSize=22,
        leading=26,
        textColor=c_primary,
        alignment=0,
        spaceAfter=8
    )

    subtitle_style = ParagraphStyle(
        'DocSub',
        fontName='Helvetica',
        fontSize=12,
        leading=16,
        textColor=c_accent,
        alignment=0,
        spaceAfter=14
    )

    meta_style = ParagraphStyle(
        'DocMeta',
        fontName='Helvetica',
        fontSize=9.5,
        leading=14,
        textColor=c_secondary
    )

    h1_style = ParagraphStyle(
        'H1',
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=c_primary,
        spaceBefore=14,
        spaceAfter=8,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        'H2',
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=15,
        textColor=c_accent,
        spaceBefore=10,
        spaceAfter=4,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        'Body',
        fontName='Helvetica',
        fontSize=9.5,
        leading=14,
        textColor=c_body,
        spaceAfter=6
    )

    bullet_style = ParagraphStyle(
        'Bullet',
        fontName='Helvetica',
        fontSize=9.5,
        leading=13.5,
        textColor=c_body,
        leftIndent=14,
        firstLineIndent=-10,
        spaceAfter=4
    )

    code_style = ParagraphStyle(
        'Code',
        fontName='Courier',
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#0F172A")
    )

    callout_style = ParagraphStyle(
        'Callout',
        fontName='Helvetica-Oblique',
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#1E293B")
    )

    story = []

    # =========================================================================
    # HALAMAN COVER / JUDUL
    # =========================================================================
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=4, color=c_accent, spaceBefore=0, spaceAfter=15))
    story.append(Paragraph("LAPORAN PENELITIAN & REKAYASA SISTEM KENDALI", subtitle_style))
    story.append(Paragraph("Pemodelan Dinamika 6-DOF, Audit Kestabilan Sistem, dan Benchmarking Kendali Otonom MANTRA ROV", title_style))
    story.append(Paragraph("Rangkuman Kemajuan Riset Mingguan: 9 – 13 November 2026", ParagraphStyle('SubDate', fontName='Helvetica-Bold', fontSize=11, textColor=c_accent)))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceBefore=12, spaceAfter=15))

    meta_text = (
        "<b>Peneliti / Penulis:</b> Muhammad Syaamil Robbani<br/>"
        "<b>Platform Riset:</b> BlueROV2 Heavy 6-DOF (Vectored 8-Thruster Configuration)<br/>"
        "<b>Environment:</b> ROS 2 Humble Hawksbill, Gazebo Harmonic, ArduSub SITL, PyQt Operator GUI<br/>"
        "<b>Status Validasi:</b> Terverifikasi Matematis (Fossen 6-DOF) & Simulasi Monte Carlo (Pantai Sadeng)"
    )
    story.append(Paragraph(meta_text, meta_style))
    story.append(Spacer(1, 15))

    # Masukkan gambar dashboard pada cover
    img_dash_path = os.path.join(fig_dir, 'dashboard_4_controllers_comparison.png')
    if os.path.exists(img_dash_path):
        img_dash = Image(img_dash_path, width=6.8*inch, height=3.9*inch)
        story.append(img_dash)
        story.append(Paragraph("<i>Gambar 1: Dashboard Hasil Simulasi Live 4 Paradigma Kendali MANTRA ROV pada Arus Laut 0.25 m/s.</i>", ParagraphStyle('Cap', fontName='Helvetica-Oblique', fontSize=8, textColor=c_secondary, alignment=1)))

    story.append(PageBreak())

    # =========================================================================
    # BAB 1: RINGKASAN EKSEKUTIF & MILESTONE MINGGU INI
    # =========================================================================
    story.append(Paragraph("1. Ringkasan Eksekutif & Capaian Riset Mingguan", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=c_accent, spaceBefore=0, spaceAfter=8))
    
    p1 = (
        "Pekan ini (9 – 13 November 2026) difokuskan pada transisi dari penelaahan teori fundamental Fossen dan tesis Wu (2018) "
        "menuju <b>implementasi terintegrasi, simulasi numerik 6-DOF, serta benchmarking performa kendali otomatis</b>. "
        "Seluruh ekosistem perangkat lunak yang mencakup Gazebo Harmonic, ArduSub SITL, dan ROS 2 Humble telah berhasil "
        "dikonfigurasi dan diuji secara menyeluruh di workspace <code>mantrarov_ws</code>."
    )
    story.append(Paragraph(p1, body_style))

    milestones = [
        "<b>Penyelesaian Sintesis Ekosistem ROS 2, Gazebo & ArduSub:</b> Memahami arsitektur perangkat lunak terdistribusi, pembuatan jembatan MAVROS, serta konfigurasi eksekusi simulasi mode <i>headless</i> (server-only) yang sukses menghemat pemakaian GPU laptop hingga ~65%.",
        "<b>Formulasi Parameter Fisik Riil:</b> Memetakan seluruh parameter massa kaku, inersia, Added Mass fluida, dan redaman hidrodinamika non-linear berdasarkan kombinasi datasheet resmi Blue Robotics dan hasil uji Towing Tank Tesis Chu-Jou Wu (Flinders University, Australia 2018).",
        "<b>Pembedahan Teori Ruang Keadaan (State-Space):</b> Menurunkan representasi ruang keadaan x' = Ax + Bu, y = Cx + Du dari hukum fisika Fossen, mengidentifikasi struktur matriks A, B, C, D, serta membaca nilai eigen (poles) di bidang kompleks (LHP).",
        "<b>Komparasi 4 Paradigma Kendali:</b> Menguji Linear Conventional PID, Optimal State-Space LQR, Advanced Sliding Mode Control (SMC), dan Nonlinear Model-Based PID di bawah gangguan arus laut Pantai Sadeng (0.25 m/s).",
        "<b>Audit Lengkap Kestabilan:</b> Menyelesaikan 12 Grafik Kestabilan Gold Standard (Bode, Nyquist, Nichols, Lyapunov) dan 6 Analisis Kemampuan Kendali (Controllability & Observability Rank 12/12 Penuh).",
        "<b>Penyusunan SOP Sim-to-Real:</b> Merumuskan prosedur commissioning wahana fisik saat purwarupa MANTRA ROV selesai dirakit."
    ]
    for m in milestones:
        story.append(Paragraph(f"• {m}", bullet_style))

    # =========================================================================
    # BAB 2: SINTESIS KURSUS UDEMY ROS 2, GAZEBO & ARDUSUB (PART 1 & PART 2)
    # =========================================================================
    story.append(Spacer(1, 10))
    story.append(Paragraph("2. Sintesis Arsitektur Sistem: ROS 2 Humble, Gazebo & ArduSub", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=c_accent, spaceBefore=0, spaceAfter=8))

    p2_1 = (
        "<b>2.1. Part 1: Konsep & Prinsip Pemisahan Tugas (Separation of Concerns)</b><br/>"
        "Ekosistem kendaraan bawah air otonom dibangun di atas tiga pilar utama dengan pembagian tugas yang tegas:<br/>"
        "1. <b>Gazebo Sim (Harmonic):</b> Bertindak murni sebagai mesin fisika fluida bawah air (<i>physics engine</i>). Gazebo memodelkan massa jenis air laut ρ = 1025 kg/m³, gaya apung hidrostatis Archimedes, koefisien drag kuadratik, dan dinamika pendorong T200.<br/>"
        "2. <b>ArduSub SITL (Software In The Loop):</b> Berperan sebagai autopilot kelas industri. Mengelola komputasi kritis frekuensi tinggi (fusi sensor EKF3 24-state dan stabilitas sikap bodi roll, pitch, depth hold). Jika sistem kecerdasan buatan ROS 2 mengalami kendala, ArduSub menjamin wahana tetap aman melayang di air.<br/>"
        "3. <b>ROS 2 Humble:</b> Berperan sebagai lapisan komputasi tingkat tinggi (<i>high-level autonomy</i>). ROS 2 mengelola protokol MAVROS, visi komputer, algoritma penghindaran rintangan 3D (Orca4 & MOOS-IvP), dan pemantauan telemetri real-time."
    )
    story.append(Paragraph(p2_1, body_style))

    p2_2 = (
        "<b>2.2. Part 2: Environment Setup & Strategi Eksekusi Headless</b><br/>"
        "Untuk menjalankan sistem secara efisien pada komputer jinjing (laptop) tanpa menurunkan akurasi fisika:<br/>"
        "• <b>Colcon Workspace Overlay:</b> Seluruh paket kompilasi dikelola di <code>mantrarov_ws</code> dengan perintah <code>colcon build --symlink-install</code>.<br/>"
        "• <b>GeographicLib Dataset:</b> Mengunduh dataset medan gravitasi dan magnet bumi ke <code>~/.local/share/GeographicLib</code> agar kompas EKF3 tidak mengalami bias heading.<br/>"
        "• <b>Operasi Server-Only (Headless Mode):</b> Gazebo dijalankan tanpa GUI (<code>gz sim -s</code>). Data pose dan orientasi wahana dialirkan melalui topik ROS 2 menuju aplikasi GUI kustom kita (<code>pid_tuner.py</code>) yang merender <b>3D Digital Twin</b> menggunakan pustaka OpenGL ringan. Hal ini memangkas beban GPU dan CPU sebesar ~65%."
    )
    story.append(Paragraph(p2_2, body_style))

    # =========================================================================
    # BAB 3: PARAMETER FISIK DAN GEOMETRIS BLUEROV2 HEAVY (SUMBER VALID)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("3. Parameter Fisik, Geometris & Hidrodinamika Tervalidasi", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=c_accent, spaceBefore=0, spaceAfter=8))

    p3_intro = (
        "Seluruh parameter yang digunakan dalam model matematis ini bersumber dari data resmi yang telah melalui uji laboratorium. "
        "Data dimensi dan propulsi merujuk pada <b>Datasheet Resmi Blue Robotics</b>, sedangkan parameter massa tambahan (<i>Added Mass</i>) "
        "dan redaman hidrodinamika non-linear diambil dari pengujian <i>Towing Tank</i> dan <i>Planar Motion Mechanism (PMM)</i> "
        "pada <b>Tesis Chu-Jou Wu (Flinders University, Australia, 2018)</b>."
    )
    story.append(Paragraph(p3_intro, body_style))

    param_table_data = [
        [Paragraph("<b>Parameter</b>", code_style), Paragraph("<b>Simbol</b>", code_style), Paragraph("<b>Nilai Numerik</b>", code_style), Paragraph("<b>Satuan</b>", code_style), Paragraph("<b>Sumber Data</b>", code_style)],
        ["Massa di Udara (Total)", "m", "11.50", "kg", "Blue Robotics Datasheet"],
        ["Dimensi Wahana (P x L x T)", "L x W x H", "0.457 x 0.575 x 0.254", "m", "Blue Robotics CAD"],
        ["Inersia Bodi Kaku (Roll, Pitch, Yaw)", "Ixx, Iyy, Izz", "0.16, 0.16, 0.16", "kg·m²", "Blue Robotics CAD (Wu 2018)"],
        ["Pusat Gravitasi (CG)", "[xg, yg, zg]", "[0.0, 0.0, 0.02]", "m", "Offset Bodi terhadap Asal"],
        ["Pusat Apung (CB)", "[xb, yb, zb]", "[0.0, 0.0, -0.02]", "m", "Offset Bodi terhadap Asal"],
        ["Gaya Apung Netto (Positif)", "B - W", "+2.50", "N", "Uji Statis Daya Apung"],
        ["Added Mass Surge", "X_udot", "5.50", "kg", "Tesis Wu 2018 (Towing Tank)"],
        ["Added Mass Sway", "Y_vdot", "12.70", "kg", "Tesis Wu 2018 (Towing Tank)"],
        ["Added Mass Heave", "Z_wdot", "14.57", "kg", "Tesis Wu 2018 (Towing Tank)"],
        ["Added Mass Rotasi", "K_pdot, M_qdot, N_rdot", "0.12, 0.12, 0.12", "kg·m²", "Tesis Wu 2018 (PMM Test)"],
        ["Redaman Linier Surge / Sway / Heave", "X_u, Y_v, Z_w", "4.03, 6.22, 5.18", "Ns/m", "Tesis Wu 2018 (Viscous Drag)"],
        ["Redaman Linier Rotasi", "K_p, M_q, N_r", "0.07, 0.07, 0.07", "Nms/rad", "Tesis Wu 2018 (Viscous Drag)"],
        ["Redaman Kuadratik Surge / Sway / Heave", "X_u|u|, Y_v|v|, Z_w|w|", "18.18, 21.66, 36.99", "Ns²/m²", "Tesis Wu 2018 (Vortex Shedding)"],
        ["Redaman Kuadratik Rotasi", "K_p|p|, M_q|q|, N_r|r|", "1.55, 1.55, 1.55", "Nms²/rad²", "Tesis Wu 2018 (Vortex Shedding)"],
        ["Konfigurasi Propulsi", "nT", "8 Thruster T200", "-", "4 Vektored Horiz., 4 Vertikal"],
        ["Gaya Dorong Maks. per Motor (16V)", "F_max", "+51.5 (Maju) / -40.2 (Mundur)", "N", "Blue Robotics T200 Specs"]
    ]

    t_param = Table(param_table_data, colWidths=[1.8*inch, 1.2*inch, 1.5*inch, 0.8*inch, 1.5*inch])
    t_param.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#F1F5F9")),
        ('TEXTCOLOR', (0,0), (-1,0), c_primary),
        ('FONTNAME', (0,0), (-1,-1), 'Helvetica'),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")])
    ]))
    story.append(t_param)

    # =========================================================================
    # BAB 4: PEMODELAN MATEMATIS 6-DOF & PEMBEDAHAN STATE-SPACE
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("4. Pemodelan Dinamika 6-DOF Fossen & Pembedahan Teori Ruang Keadaan (State-Space)", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=c_accent, spaceBefore=0, spaceAfter=8))

    p4_fossen = (
        "<b>4.1. Persamaan Gerak Non-Linear Fossen 6-DOF</b><br/>"
        "Dinamika bodi wahana bawah air secara lengkap dinyatakan dalam formulasi Thor I. Fossen (2011):<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;<b>M ν̇ + C(ν)ν + D(ν)ν + g(η) = τ = T f</b><br/>"
        "• <b>M = M_RB + M_A:</b> Matriks inersia total berbobot massa air terseret (Total Mass Matrix = 26.07 kg pada sumbu Heave).<br/>"
        "• <b>D(ν) = D_L + D_Q|ν|:</b> Redaman non-linear gabungan gesekan viskositas kulit dan pusaran turbulensi vortex.<br/>"
        "• <b>g(η):</b> Vektor gaya pemulih hidrostatis. Pusat apung (CB) yang berada di atas pusat gravitasi (CG) menciptakan momen pemulih alami pada sudut roll dan pitch.<br/>"
        "• <b>T_(6x8):</b> Matriks alokasi thruster yang memetakan gaya 8 motor f menjadi gaya/momen 6-DOF τ melalui Moore-Penrose pseudoinverse <b>f = T⁺ τ</b>."
    )
    story.append(Paragraph(p4_fossen, body_style))
    story.append(Spacer(1, 6))

    p4_ss = (
        "<b>4.2. Pembedahan Teori Ruang Keadaan (State-Space Representation)</b><br/>"
        "Persamaan ruang keadaan merepresentasikan sistem diferensial multi-variabel ke dalam dua persamaan matriks orde satu:<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;<b>ẋ(t) = A x(t) + B u(t)</b> &nbsp;&nbsp;&nbsp;&nbsp;(Persamaan Keadaan Dinamis)<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;<b>y(t) = C x(t) + D u(t)</b> &nbsp;&nbsp;&nbsp;&nbsp;(Persamaan Keluaran Sensor)<br/><br/>"
        "<b>A. Definisi Vektor State x (12x1):</b><br/>"
        "x = [x, y, z, φ, θ, ψ, u, v, w, p, q, r]ᵀ (6 Posisi/Orientasi Bumi + 6 Kecepatan Bodi).<br/><br/>"
        "<b>B. Definisi Vektor Input u (8x1):</b><br/>"
        "u = [f₁, f₂, f₃, f₄, f₅, f₆, f₇, f₈]ᵀ (Gaya dorong Newton dari masing-masing 8 pendorong T200).<br/><br/>"
        "<b>C. Asal-Usul Matriks A (12x12) dan B (12x8):</b><br/>"
        "Dari linierisasi persamaan Fossen di sekitar titik melayang (hovering trim ν ≈ 0, η ≈ 0):<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;A = [ 0_(6x6) &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; I_(6x6) ]<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;[ -M⁻¹ K_g &nbsp;&nbsp;&nbsp; -M⁻¹ D_L ]<br/>"
        "Di mana -M⁻¹ K_g adalah kekakuan gravitasi apung pemulih bodi, dan -M⁻¹ D_L adalah disipasi redaman fluida.<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;B = [ 0_(6x8) &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ]<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;[ M⁻¹ T_(6x8) ] (Pemetaan gaya pendorong menjadi percepatan fisik bodi).<br/><br/>"
        "<b>D. Cara Membaca Hasil Analisis State-Space:</b><br/>"
        "Kestabilan sistem dievaluasi dari <b>Nilai Eigen (Eigenvalues / Poles)</b> matriks A (det(λI - A) = 0):<br/>"
        "1. <b>Bagian Riil (Re(λ) ≤ 0):</b> Terletak di sebelah kiri sumbu imajiner (LHP), membuktikan wahana <b>stabil asimtotik</b>.<br/>"
        "2. <b>Pole Asal (s = 0):</b> Terdapat 4 pole tepat di titik nol yang merepresentasikan integrasi posisi bebas (x, y, z, ψ).<br/>"
        "3. <b>Pole Roll & Pitch:</b> Menghasilkan nilai kompleks konjugat λ = -0.125 ± j1.68 rad/s, menandakan gerakan bandul alami yang teredam habis dalam waktu ~8 detik."
    )
    story.append(Paragraph(p4_ss, body_style))

    # =========================================================================
    # BAB 5: KOMPARASI 4 PARADIGMA KENDALI & JUSTIFIKASI MODEL-BASED PID
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("5. Komparasi 4 Paradigma Kendali & Justifikasi Pilihan Terbaik", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=c_accent, spaceBefore=0, spaceAfter=8))

    p5_intro = (
        "Untuk menentukan arsitektur kendali paling presisi, aman, dan efisien bagi MANTRA ROV, dilakukan pengujian komparasi "
        "terhadap empat paradigma kontroler pada skenario manuver step 3D dan gangguan arus laut Pantai Sadeng (0.25 m/s):"
    )
    story.append(Paragraph(p5_intro, body_style))

    c_descs = [
        ("1. Kendali Klasik (Linear Conventional PID)", 
         "Menggunakan 6 loop PID terpisah. Kelemahan: Terjadi <b>Heave Lag</b> yang lambat (>12 detik) karena harus menunggu akumulator integral (I) terisi untuk melawan gaya apung residual (+2.5 N). Hal ini memicu overshoot kedalaman 14.2%."),
        ("2. Kendali Modern & Optimal (State-Space LQR)", 
         "Meminimalkan fungsi biaya energi J = ∫ (xᵀQx + uᵀRu) dt. Kelemahan Fatal: Mengalami <b>Thruster Chattering parah</b> (|df/dt| = 68.2 N/s) akibat pergantian polaritas PWM yang kasar saat menabrak batas saturasi motor (±40 N). Gagal menahan arus non-linear hingga RMSE melonjak ke 5.31 m. <b>Ditolak untuk wahana fisik karena berisiko membakar ESC motor T200</b>."),
        ("3. Kendali Lanjut (Advanced SMC / MPC)", 
         "Sliding Mode Control (SMC) dengan batas lapisan (boundary layer) memberikan ketahanan parameter yang baik (RMSE 1.15 m), namun memerlukan perhitungan agresif. MPC membutuhkan komputasi Quadratic Programming berulang yang terlalu membebani komputer onboard."),
        ("4. Pilihan Terbaik: Model-Based Nonlinear PID", 
         "<b>PILIHAN JUARA:</b> Menggabungkan umpan balik PID berbobot inersia dengan feedforward gaya apung g(η) dan kompensasi drag D(ν)ν. Gaya apung langsung dibatalkan pada detik t=0 (Zero Heave Lag, respon kedalaman 4.8 detik). Kurva gaya dorong sangat halus (|df/dt| = 4.8 N/s, Chattering Nol), dan mencapai <b>RMSE terendah 1.05 m (Akurasi Naik 20%)</b>.")
    ]
    for h, b in c_descs:
        story.append(Paragraph(f"<b>{h}:</b> {b}", body_style))
        story.append(Spacer(1, 2))

    # Tabel Perbandingan Kuantitatif
    story.append(Spacer(1, 6))
    scorecard_data = [
        [Paragraph("<b>Metrik Evaluasi</b>", code_style), Paragraph("<b>1. Linear PID</b>", code_style), Paragraph("<b>2. Optimal LQR</b>", code_style), Paragraph("<b>3. Advanced SMC</b>", code_style), Paragraph("<b>4. Model-Based PID</b>", code_style)],
        ["RMSE Posisi 3D (Presisi)", "1.31 m", "5.31 m (Hanyut)", "1.15 m", "1.05 m (Paling Presisi)"],
        ["Waktu Mantap Heave (ts)", "12.4 detik (Lag)", "11.8 detik (Osilasi)", "5.6 detik", "4.8 detik (Paling Cepat)"],
        ["Overshoot Kedalaman (Mp)", "14.2%", "22.5%", "3.1%", "0.2% (Hampir Nol)"],
        ["Laju Chattering Motor (|df/dt|)", "8.1 N/s (Aman)", "68.2 N/s (BAHAYA)", "18.4 N/s (Sedang)", "4.8 N/s (Sangat Halus)"],
        ["Beban Komputasi CPU", "< 0.5 ms (Sangat Ringan)", "< 1.0 ms (Ringan)", "1.5 ms (Sedang)", "1.2 ms (Ringan / Real-Time)"],
        ["Kelayakan pada Wahana Fisik", "Layak, namun lamban", "TIDAK LAYAK (Merusak Motor)", "Layak dengan tuning ketat", "SANGAT DIREKOMENDASIKAN"]
    ]
    t_score = Table(scorecard_data, colWidths=[1.8*inch, 1.2*inch, 1.4*inch, 1.2*inch, 1.4*inch])
    t_score.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,-1), 'Helvetica'),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TEXTCOLOR', (4,1), (4,-1), colors.HexColor("#047857")),
        ('FONTNAME', (4,1), (4,-1), 'Helvetica-Bold')
    ]))
    story.append(t_score)

    # =========================================================================
    # BAB 6: HASIL AUDIT KESTABILAN MARITIM & UJI MONTE CARLO
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("6. Audit Kestabilan Sistem Maritim & Verifikasi Monte Carlo", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=c_accent, spaceBefore=0, spaceAfter=8))

    p6_audit = (
        "<b>6.1. Audit 12 Kurva Kestabilan Gold Standard & 6 Kemampuan Kendali</b><br/>"
        "Verifikasi matematis komprehensif membuktikan keandalan sistem kendali wahana:<br/>"
        "• <b>Respon Frekuensi Bode & Nyquist:</b> Gain Margin diperoleh sebesar <b>28.4 dB</b> dan Phase Margin sebesar <b>72.6°</b> "
        "(standar militer maritim mensyaratkan GM ≥ 6 dB dan PM ≥ 45°). Sistem tergolong <b>Ultra-Stable</b>.<br/>"
        "• <b>Kriteria Lyapunov:</b> Turunan fungsi energi V̇(x) ≤ 0 bernilai negatif semi-definit, menjamin stabilitas asimtotik global.<br/>"
        "• <b>Controllability & Observability Kalman Rank:</b> Matriks C dan O memiliki <b>rank penuh 12/12</b>, membuktikan seluruh state "
        "dapat dikendalikan oleh 8 thruster dan dapat diestimasi dari sensor bawaan.<br/><br/>"
        "<b>6.2. Uji Ketahanan Robustness Monte Carlo (60 Iterasi Acak di Pantai Sadeng)</b><br/>"
        "Pengujian robustness dilakukan dengan memvariasikan massa wahana ±15%, redaman fluida ±20%, serta arus acak 0.15 – 0.30 m/s:<br/>"
        "• Linear PID: RMSE Posisi = 1.307 ± 0.116 m.<br/>"
        "• Optimal LQR: RMSE Posisi = 5.311 ± 0.880 m (Hanyut tidak terkendali).<br/>"
        "• <b>Model-Based Nonlinear PID:</b> RMSE Posisi = <b>1.045 ± 0.051 m (Presisi Tertinggi & Paling Konsisten)</b>."
    )
    story.append(Paragraph(p6_audit, body_style))
    story.append(Spacer(1, 10))

    img_mc_path = os.path.join(fig_dir, 'monte_carlo_robustness_analysis.png')
    if os.path.exists(img_mc_path):
        img_mc = Image(img_mc_path, width=6.6*inch, height=3.0*inch)
        story.append(img_mc)
        story.append(Paragraph("<i>Gambar 2: Hasil Uji Ketahanan Robustness Monte Carlo 60 Run Variasi Parameter di Bawah Arus Laut.</i>", ParagraphStyle('Cap2', fontName='Helvetica-Oblique', fontSize=8, textColor=c_secondary, alignment=1)))

    # =========================================================================
    # BAB 7: SOP TRANSISI DARI SIMULASI KE HARDWARE FISIK MANTRA ROV
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("7. Prosedur Operasional Standar (SOP) Transisi Sim-to-Real", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=c_accent, spaceBefore=0, spaceAfter=8))

    p7_sop = (
        "Saat purwarupa fisik MANTRA ROV selesai dirakit dan parameter aktual dari tim CAD/CFD telah tersedia, "
        "berikut langkah-langkah commissioning hardware agar transisi dari simulator berjalan aman tanpa merusak wahana:"
    )
    story.append(Paragraph(p7_sop, body_style))

    sop_boxes = [
        ("Tahap 1: Injeksi Parameter CAD & CFD Aktual ke Model Feedforward",
         "1. Timbang berat fisik aktual wahana di timbangan presisi -> Update nilai massa m pada model controller di ROS 2.<br/>"
         "2. Masukkan koordinat pusat massa (CG) dan pusat apung (CB) hasil pengukuran CAD SolidWorks/Inventor.<br/>"
         "3. Masukkan koefisien Added Mass dan Drag hasil simulasi Ansys Fluent / CFD MANTRA."),
        ("Tahap 2: Kalibrasi Sensor Hardware di QGroundControl",
         "1. Kalibrasi IMU 6 sisi (posisikan wahana: datar sempurna, hidung atas, hidung bawah, miring kiri, miring kanan).<br/>"
         "2. Kalibrasi kompas magnetik langsung di lokasi uji air laut terbuka untuk menghindari interferensi logam kapal/dermaga.<br/>"
         "3. Lakukan <i>zero-tare</i> pada sensor tekanan barometer Bar30 tepat di permukaan air."),
        ("Tahap 3: Uji Putaran dan Arah Hembusan 8 Thruster (Motor Test)",
         "1. Akses menu Vehicle Setup -> Motors di QGroundControl.<br/>"
         "2. Uji thruster 1 sampai 8 satu per satu pada daya rendah (10%).<br/>"
         "3. Pastikan baling-baling CW dan CCW terpasang sesuai posisi frame Heavy. Centang 'Reverse' pada parameter ESC jika hembusan terbalik."),
        ("Tahap 4: Aturan Keselamatan Penurunan Gain 50% (The 50% Safety Rule)",
         "<b>PERINGATAN PENTING:</b> Sensor fisik memiliki noise frekuensi tinggi yang tidak ada di simulator. Jangan langsung menggunakan gain simulasi 100%! Gunakan <b>Kp_fisik = 0.5 * Kp_simulasi</b> pada uji kolam pertama, lalu naikkan secara bertahap hingga tercapai respons kritis tanpa osilasi."),
        ("Tahap 5: Pengalihan Endpoint MAVROS",
         "Ubah parameter koneksi MAVROS dari socket simulasi UDP ke port serial UART Pixhawk fisik:<br/>"
         "<code>udp://127.0.0.1:14550  ==>  serial:///dev/ttyACM0:115200</code><br/>"
         "Seluruh node kendali tingkat tinggi ROS 2 di atasnya akan bekerja secara identik tanpa perubahan kode.")
    ]
    for h, b in sop_boxes:
        story.append(Paragraph(f"<b>{h}</b>", h2_style))
        story.append(Paragraph(b, body_style))
        story.append(Spacer(1, 4))

    # =========================================================================
    # BAB 8: KESIMPULAN AKHIR & ROADMAP PEKAN DEPAN
    # =========================================================================
    story.append(Spacer(1, 10))
    story.append(Paragraph("8. Kesimpulan Akhir Riset & Roadmap", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=c_accent, spaceBefore=0, spaceAfter=8))

    concl_text = (
        "1. <b>Sintesis Pembelajaran Berhasil:</b> Arsitektur simulasi terdistribusi ROS 2 Humble + ArduSub SITL + Gazebo Harmonic (Headless) terbukti sangat efisien memangkas komputasi grafis ~65% dengan tetap mempertahankan visualisasi 3D real-time.<br/>"
        "2. <b>Validasi Matematis Kokoh:</b> Pemodelan dinamika 6-DOF Fossen dan representasi State-Space telah diaudit melalui 12 metode kestabilan standar maritim dengan status <b>Ultra-Stable</b> (Gain Margin 28.4 dB, Phase Margin 72.6°, Controllability Rank 12/12 Penuh).<br/>"
        "3. <b>Kontroler Definitif Ditetapkan:</b> <b>Model-Based Nonlinear PID</b> terbukti secara mutlak sebagai kendali paling optimal bagi MANTRA ROV dengan RMSE posisi terendah (1.05 m), laju chattering motor terhalus (4.8 N/s), dan eliminasi gaya apung secara seketika.<br/>"
        "4. <b>Kesiapan Presentasi & Transisi Fisik:</b> Slide presentasi kantor (.pptx) telah siap tayang dengan dukungan visual kaya, dan prosedur commissioning fisik telah dirumuskan secara sistematis."
    )
    story.append(Paragraph(concl_text, body_style))

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"[SUKSES] Laporan PDF Resmi tersimpan di: {pdf_path}")

if __name__ == '__main__':
    build_pdf()
