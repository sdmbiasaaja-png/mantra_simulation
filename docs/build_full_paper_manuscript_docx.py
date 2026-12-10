#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator Manuskrip Paper Ilmiah Lengkap (Format Publikasi Jurnal / Tesis):
EVALUASI KOMPARATIF MULTIPARADIGMA DAN PERANCANGAN SISTEM KENDALI OPTIMAL
PADA WAHANA BAWAH AIR BLUEROV2 HEAVY (6-DOF) DI BAWAH GANGGUAN ARUS LAUT
Integrasi Teori Fossen (2021), Parameter Wu (2018), dan Pendekatan LQR-I Susilo/Bella (2026)
"""

import os
import sys
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

def set_cell_background(cell, fill_hex):
    shading_elm = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading_elm)

def set_cell_margins(cell, top=80, bottom=80, left=120, right=120):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(f'<w:tcMar {nsdecls("w")}><w:top w:w="{top}" w:type="dxa"/><w:bottom w:w="{bottom}" w:type="dxa"/><w:left w:w="{left}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/></w:tcMar>')
    tcPr.append(tcMar)

def set_table_borders(table, color="CCCCCC", sz="4", val="single"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideV w:val="none"/>'
        f'  <w:left w:val="none"/>'
        f'  <w:right w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)

def add_header_footer(doc):
    section = doc.sections[0]
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(1.0)

    header = section.header
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hrun = hp.add_run("Manuskrip Paper: Kendali Multiparadigma & Optimal 6-DOF BlueROV2 Heavy")
    hrun.font.name = "Times New Roman"
    hrun.font.size = Pt(8.5)
    hrun.font.italic = True
    hrun.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    footer = section.footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    frun = fp.add_run("Manuskrip Ilmiah Rekayasa Sistem Kendali BlueROV2 Heavy  •  Halaman ")
    frun.font.name = "Times New Roman"
    frun.font.size = Pt(9)
    frun.font.color.rgb = RGBColor(0x44, 0x44, 0x44)
    
    fld_page = parse_xml(r'<w:fldSimple %s w:instr="PAGE"/>' % nsdecls('w'))
    fp._p.append(fld_page)
    
    frun2 = fp.add_run(" dari ")
    frun2.font.name = "Times New Roman"
    frun2.font.size = Pt(9)
    frun2.font.color.rgb = RGBColor(0x44, 0x44, 0x44)
    
    fld_numpages = parse_xml(r'<w:fldSimple %s w:instr="NUMPAGES"/>' % nsdecls('w'))
    fp._p.append(fld_numpages)

def add_heading_styled(doc, text, level):
    p = doc.add_heading(text, level=level)
    p.paragraph_format.keep_with_next = True
    for r in p.runs:
        r.font.name = "Times New Roman"
        r.font.color.rgb = RGBColor(0, 0, 0)
        if level == 1:
            r.font.size = Pt(13.5)
            r.font.bold = True
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(4)
        elif level == 2:
            r.font.size = Pt(11.5)
            r.font.bold = True
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(3)
        elif level == 3:
            r.font.size = Pt(10.5)
            r.font.bold = True
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(2)
    return p

def add_body_paragraph(doc, text, bold_prefix=None, italic=False, space_after=3):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(space_after)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = "Times New Roman"
        r_pre.font.size = Pt(10.5)
        r_pre.font.bold = True
        r_pre.font.color.rgb = RGBColor(0, 0, 0)

    r_text = p.add_run(text)
    r_text.font.name = "Times New Roman"
    r_text.font.size = Pt(10.5)
    r_text.font.italic = italic
    r_text.font.color.rgb = RGBColor(0, 0, 0)
    return p

def add_bullet_point(doc, title, description):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(2.5)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    r_title = p.add_run(title)
    r_title.font.name = "Times New Roman"
    r_title.font.size = Pt(10)
    r_title.font.bold = True

    r_desc = p.add_run(" " + description)
    r_desc.font.name = "Times New Roman"
    r_desc.font.size = Pt(10)
    return p

def add_callout_box(doc, text_content, title="CATATAN TEKNIS"):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    
    cell = table.cell(0, 0)
    cell.width = Inches(6.5)
    set_cell_background(cell, "F4F6F9")
    set_cell_margins(cell, top=70, bottom=70, left=100, right=100)
    
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'  <w:left w:val="single" w:sz="24" w:space="0" w:color="000000"/>'
        f'  <w:top w:val="none"/>'
        f'  <w:right w:val="none"/>'
        f'  <w:bottom w:val="none"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(tcBorders)
    
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    r_title = p.add_run(f"[{title}] ")
    r_title.font.name = "Times New Roman"
    r_title.font.size = Pt(9.5)
    r_title.font.bold = True
    
    r_txt = p.add_run(text_content)
    r_txt.font.name = "Times New Roman"
    r_txt.font.size = Pt(9.5)
    r_txt.font.italic = True
    
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_after = Pt(2)

def add_equation_block(doc, eq_text, eq_num=None):
    table = doc.add_table(rows=1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    
    cell_eq = table.cell(0, 0)
    cell_num = table.cell(0, 1)
    cell_eq.width = Inches(5.8)
    cell_num.width = Inches(0.7)
    
    set_cell_background(cell_eq, "FAFAFA")
    set_cell_background(cell_num, "FAFAFA")
    set_cell_margins(cell_eq, top=35, bottom=35, left=60, right=60)
    set_cell_margins(cell_num, top=35, bottom=35, left=20, right=20)
    
    for cell in (cell_eq, cell_num):
        tcPr = cell._tc.get_or_add_tcPr()
        tcBorders = parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'  <w:left w:val="none"/>'
            f'  <w:right w:val="none"/>'
            f'  <w:top w:val="single" w:sz="4" w:space="0" w:color="E0E0E0"/>'
            f'  <w:bottom w:val="single" w:sz="4" w:space="0" w:color="E0E0E0"/>'
            f'</w:tcBorders>'
        )
        tcPr.append(tcBorders)
    
    p_eq = cell_eq.paragraphs[0]
    p_eq.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_eq.add_run(eq_text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(9.5)
    r.font.italic = True
    
    p_num = cell_num.paragraphs[0]
    p_num.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    if eq_num:
        rn = p_num.add_run(f"({eq_num})")
        rn.font.name = "Times New Roman"
        rn.font.size = Pt(9)
        rn.font.color.rgb = RGBColor(0x44, 0x44, 0x44)
        
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_after = Pt(2)

def add_image_with_caption(doc, image_path, caption_text, width_inches=6.0):
    if not os.path.exists(image_path):
        add_body_paragraph(doc, f"[Gambar tidak ditemukan: {image_path}]", italic=True)
        return
        
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    run_img = p_img.add_run()
    run_img.add_picture(image_path, width=Inches(width_inches))
    
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(8)
    run_cap = p_cap.add_run(caption_text)
    run_cap.font.name = "Times New Roman"
    run_cap.font.size = Pt(9)
    run_cap.font.italic = True
    run_cap.font.color.rgb = RGBColor(0x33, 0x33, 0x33)

def generate_paper_manuscript():
    doc = docx.Document()
    add_header_footer(doc)

    # JUDUL UTAMA PAPER
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(4)
    r_t = p_title.add_run("EVALUASI KOMPARATIF MULTIPARADIGMA DAN PERANCANGAN SISTEM KENDALI OPTIMAL PADA WAHANA BAWAH AIR BLUEROV2 HEAVY (6-DOF) DI BAWAH GANGGUAN ARUS LAUT")
    r_t.font.name = "Times New Roman"
    r_t.font.size = Pt(15)
    r_t.font.bold = True

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(0)
    p_sub.paragraph_format.space_after = Pt(8)
    r_s = p_sub.add_run("Studi Komparasi Linear PID, Optimal LQR, Advanced SMC, dan Model-Based Feedforward PID / LQR-I Berbasis Dinamika Relatif Fossen")
    r_s.font.name = "Times New Roman"
    r_s.font.size = Pt(11)
    r_s.font.italic = True

    p_author = doc.add_paragraph()
    p_author.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_author.paragraph_format.space_after = Pt(2)
    r_a = p_author.add_run("Muhammad Syaamil Robbani\nDepartemen Teknik Sistem Perkapalan / Robotika Bawah Laut\nWorkspace: mantrarov_ws")
    r_a.font.name = "Times New Roman"
    r_a.font.size = Pt(9.5)

    # ABSTRAK BAHASA INDONESIA
    add_callout_box(
        doc,
        "ABSTRAK — Penelitian ini menyajikan perancangan dan evaluasi komparatif multiparadigma sistem kendali pada wahana bawah air 6 derajat kebebasan (6-DOF) BlueROV2 Heavy yang ditenagai oleh 8 unit thruster T200 Brushless di bawah gangguan arus laut horizontal konstan nominal 0.25 m/s arah Timur. Berdasarkan sintesis teori hidrodinamika Fossen (2021), parameter eksperimental tangki uji Wu (2018), dan pendekatan ruang-keadaan augmentasi integral (LQR-I) Susilo (2026), empat paradigma kendali dievaluasi secara adil pada manuver inspeksi 5-fase kontinu C^2 (Quintic Smoothstep): (1) Linear PID Konvensional, (2) Optimal State-Space LQR Standar (tanpa integral), (3) Advanced Sliding Mode Control (SMC) dengan lapisan batas, dan (4) Model-Based Nonlinear Feedforward PID / LQR-I. Hasil simulasi integrasi numerik Runge-Kutta 50 Hz membuktikan bahwa: (a) Linear PID menghasilkan phase-lag dan overshoot posisi (RMSE 1.2316 m) akibat lambatnya akumulasi muatan integral saat orientasi wahana berputar terhadap arah arus; (b) Optimal LQR standar gagal total dan hanyut sejauh 29.5503 m dengan saturasi motor mencapai 39.78% akibat ketiadaan aksi integral dalam perumusan regulator kuadratiknya, mengonfirmasi secara analitis temuan Susilo (2026); (c) Advanced SMC menghasilkan akurasi penjejakan sangat presisi (RMSE 0.0327 m), namun memicu fenomena chattering frekuensi tinggi destruktif pada aktuator (RMS slew rate df/dt = 323.51 N/s, puncak 712.94 N/s) yang membahayakan bantalan motor dan rangkaian daya inverter ESC; (d) Model-Based Feedforward PID / LQR-I berhasil meniadakan >98% gaya fluida hidrodinamika secara analitis, menghasilkan akurasi tinggi (RMSE 0.0684 m), durasi saturasi motor 0.00%, dan tingkat chattering sangat rendah (3.38 N/s, 99% lebih halus dibanding SMC). Arsitektur ini dinobatkan sebagai sistem kendali optimal terbaik untuk implementasi perangkat keras riil.\n\nKata Kunci: BlueROV2 Heavy, Dinamika Fossen 6-DOF, Arus Laut Relatif, LQR-I, Sliding Mode Control, Model-Based Feedforward, Chattering Aktuator.",
        title="ABSTRAK"
    )

    # =========================================================================
    # BAB I: PENDAHULUAN
    # =========================================================================
    add_heading_styled(doc, "BAB I: PENDAHULUAN", level=1)
    add_body_paragraph(
        doc,
        "Wahana bawah air tanpa awak (Remotely Operated Vehicle - ROV) memegang peranan krusial dalam inspeksi infrastruktur "
        "maritim strategis seperti pondasi turbin angin lepas pantai (offshore wind turbines), struktur anjungan migas, dan pipa bawah laut. "
        "Namun, lingkungan perairan dangkal dan menengah dicirikan oleh gangguan hidrodinamika aktif berupa arus laut berkecepatan signifikan "
        "yang menghasilkan gaya hambat nonlinier kuadratik dan momen guling yang besar pada badan wahana."
    )
    add_body_paragraph(
        doc,
        "Dalam tinjauan pustaka terkini, pengendalian wahana bawah laut di bawah pengaruh arus laut mengalami perkembangan signifikan. "
        "Thor I. Fossen (2021) merumuskan model dinamika matematis 6-DOF berbasis kecepatan relatif fluida, di mana gaya inersia tambahan (added mass), "
        "efek Coriolis fluida, dan redaman hidrodinamika dikaitkan langsung dengan kecepatan relatif wahana terhadap vektor arus. "
        "Chu-Jou Wu (Flinders University, 2018) mempublikasikan parameter identifikasi fisik lengkap untuk platform BlueROV2 Heavy 8-thruster. "
        "Di sisi lain, penelitian terbaru oleh Ridinta Nabila Fitria Susilo / 'Mbak Bella' (Osaka University, August 2026) mengungkapkan bahwa pengendali "
        "PID konvensional gagal mempertahankan posisi stasioner (station-keeping) di bawah arus laut konstan (mengonfirmasi kelemahan pada studi Kobayashi 2025). "
        "Susilo (2026) mengusulkan pendekatan state feedback dengan augmentasi status integral galat (LQR-I) yang terbukti memangkas overshoot sebesar 60-90% "
        "dan steady-state error sebesar 80-95%."
    )
    add_body_paragraph(
        doc,
        "Meskipun demikian, terdapat celah penelitian yang sangat mendasar: Apakah pendekatan state-space LQR standar tanpa integral mampu menahan arus nonlinier? "
        "Bagaimana performa pengendali tangguh nonlinier seperti Sliding Mode Control (SMC) jika ditinjau dari keausan aktuator motor brushless? "
        "Serta bagaimana merumuskan pengendali yang paling optimal dengan menggabungkan kompensasi analitis feedforward Fossen dan aksi integral LQR-I? "
        "Penelitian ini bertujuan untuk menjawab permasalahan tersebut secara tuntas melalui studi komparatif empat paradigma kendali pada model 6-DOF terverifikasi."
    )

    # =========================================================================
    # BAB II: PEMODELAN MATEMATIKA 6-DOF DAN LINGKUNGAN
    # =========================================================================
    add_heading_styled(doc, "BAB II: PEMODELAN MATEMATIKA 6-DOF DAN LINGKUNGAN", level=1)
    
    # 2.1 Kinematika
    add_heading_styled(doc, "2.1 Kinematika Kerangka Acuan SNAME & NED", level=2)
    add_body_paragraph(
        doc,
        "Vektor posisi dan sudut Euler inersial dinyatakan sebagai eta = [x, y, z, phi, theta, psi]^T in R^6 pada kerangka North-East-Down (NED). "
        "Vektor kecepatan linier dan angular kerangka bodi dinyatakan sebagai nu = [u, v, w, p, q, r]^T in R^6. "
        "Hubungan diferensial kinematika dinyatakan oleh:"
    )
    add_equation_block(doc, "d(eta)/dt = J(eta) nu = [[ R_b^n(Theta), 0_3x3 ], [ 0_3x3, T_Theta(Theta) ]] nu", "2.1")
    add_body_paragraph(
        doc,
        "Matriks rotasi R_b^n(Theta) dibentuk dari perkalian tiga matriks rotasi berurutan Euler Z-Y-X (yaw psi, pitch theta, roll phi):"
    )
    add_equation_block(doc, "R_b^n = [[ c_psi c_th, -s_psi c_phi + c_psi s_th s_phi, s_psi s_phi + c_psi c_phi s_th ], [ s_psi c_th, c_psi c_phi + s_phi s_th s_psi, -c_psi s_phi + s_th s_psi c_phi ], [ -s_th, c_th s_phi, c_th c_phi ]]", "2.2")

    # 2.2 Dinamika Fossen 6-DOF
    add_heading_styled(doc, "2.2 Dinamika Nonlinier 6-DOF Fossen dengan Arus Relatif", level=2)
    add_body_paragraph(
        doc,
        "Persamaan diferensial gerak wahana dalam fluida dinyatakan oleh model Fossen Relative Velocity (Fossen 2021 Eq. 7.15):"
    )
    add_equation_block(doc, "M nu_dot + C_RB(nu) nu + C_A(nu_w) nu_w + D(nu_w) nu_w + g(eta) = tau + M_A nu_dot_c^b", "2.3")
    add_body_paragraph(
        doc,
        "di mana nu_w = nu - nu_c^b adalah kecepatan relatif fluida, dengan nu_c^b = [(R_b^n)^T v_c^n; 0_3x1]. "
        "Suku percepatan arus semu pada bodi yang berputar adalah nu_dot_c^b = [-omega x v_c^b; 0_3x1]."
    )

    # 2.3 Parameter Fisik BlueROV2 Heavy
    add_heading_styled(doc, "2.3 Parameter Fisik dan Hidrodinamika BlueROV2 Heavy", level=2)
    add_body_paragraph(
        doc,
        "Berdasarkan data uji eksperimental Wu (2018, Tabel 5.1-5.3):\n"
        "* Massa kering: m = 11.50 kg, Percepatan gravitasi: g = 9.81 m/s^2, Berat: W = 112.815 N.\n"
        "* Gaya apung: B = 114.800 N (Air tawar, rho = 1000 kg/m^3), Apung bersih: Delta B = +1.985 N (Fail-safe mengapung pasif).\n"
        "* Posisi Pusat Gravitasi terhadap Pusat Apung (CB asal): r_g = [0, 0, +0.02]^T meter (z_g = 2 cm di bawah CB).\n"
        "* Tensor inersia bodi tegar: I_xx = I_yy = I_zz = 0.16 kg.m^2.\n"
        "* Koefisien added mass fluida: X_udot = -5.50 kg, Y_vdot = -12.70 kg, Z_wdot = -14.57 kg, K_pdot = M_qdot = N_rdot = -0.12 kg.m^2.\n"
        "* Matriks inersia total M = M_RB + M_A simetris definit positif (M = M^T > 0) dengan 6 nilai eigen positif: lambda = [17.003, 0.277, 24.202, 0.278, 26.070, 0.280].\n"
        "* Koefisien redaman linier D_L = diag(4.03, 6.22, 5.18, 0.07, 0.07, 0.07) N.s/m.\n"
        "* Koefisien redaman kuadratik D_NL = diag(18.18, 21.66, 36.99, 1.55, 1.55, 1.55) N.s^2/m^2.\n"
        "* Vektor gaya pemulih hidrostatik pada kondisi level (phi=0, theta=0): g_z = -(W - B) = +1.985 N."
    )

    # 2.4 Model Propulsi
    add_heading_styled(doc, "2.4 Model Propulsi 8-Thruster T200 dan Batas Saturasi", level=2)
    add_body_paragraph(
        doc,
        "Wahana digerakkan oleh 8 unit thruster T200 Brushless (4 motor horizontal bersudut 45 derajat dan 4 motor vertikal). "
        "Dinamika respon motor dimodelkan sebagai filter lolos rendah orde satu: tau_m * df_i/dt + f_i = f_cmd,i dengan konstanta waktu tau_m = 0.05 detik. "
        "Batas saturasi kontinu rated konservatif ditetapkan sebesar f_i in [-40.0 N, +40.0 N]."
    )

    # =========================================================================
    # BAB III: PERANCANGAN EMPAT PARADIGMA SISTEM KENDALI
    # =========================================================================
    add_heading_styled(doc, "BAB III: PERANCANGAN EMPAT PARADIGMA SISTEM KENDALI", level=1)
    
    # 3.1 Linear PID
    add_heading_styled(doc, "3.1 Linear Conventional PID Controller", level=2)
    add_body_paragraph(
        doc,
        "Pengendali PID konvensional beroperasi pada galat posisi kerangka bodi e^b:\n"
        "tau_PID = K_p e^b + K_i int_0^t e^b(tau) d(tau) + K_d d(e^b)/dt.\n"
        "Anti-windup diterapkan dengan membatasi akumulator integral pada rentang [-20.0, +20.0]. "
        "Kelemahan analitis: Pada saat robot berotasi terhadap arah arus konstan, muatan integrator pada sumbu lama menjadi gaya berlebih yang menimbulkan overshoot lintasan."
    )

    # 3.2 Optimal LQR
    add_heading_styled(doc, "3.2 Optimal Linear Quadratic Regulator (LQR Tanpa Integral)", level=2)
    add_body_paragraph(
        doc,
        "LQR dirancang dari linierisasi di titik kesetimbangan melayang diam (hovering point): d(x)/dt = A x + B u di mana x = [-e^b; nu] in R^12. "
        "Matriks penguatan optimal K_LQR = R^(-1) B^T P diperoleh dari solusi Continuous Algebraic Riccati Equation (CARE):\n"
        "A^T P + P A - P B R^(-1) B^T P + Q = 0.\n"
        "Hukum kendali adalah: tau_LQR = -K_LQR x + g(eta).\n"
        "Penyebab Kegagalan Fatal LQR di Bawah Arus: Karena vektor status x tidak memiliki komponen integral galat (int e dt = 0), "
        "gaya penahan arus hanya timbul dari deviasi posisi proporsional. Arus nonlinier kontinu memicu steady-state drift yang tidak pernah nol, menyebabkan wahana hanyut puluhan meter."
    )

    # 3.3 LQR-I Mbak Bella
    add_heading_styled(doc, "3.3 Pendekatan State-Space Augmentasi Integral (LQR-I Susilo 2026)", level=2)
    add_body_paragraph(
        doc,
        "Mengadopsi metodologi Susilo (2026, Bab 3.2, Hal. 28-34), kelemahan regulator proporsional diatasi dengan mengaugmentasikan status integral x_3 = int e dt ke dalam sistem keadaan:\n"
        "x_aug = [ e^b, nu, int e^b dt ]^T in R^18.\n"
        "Kutub acuan dipilih teredam optimal zeta = 0.7 dengan frekuensi pribadi dibatasi oleh kapasitas hardware motor: wn <= 3.0 rad/s (Susilo 2026 Eq. 2.56). "
        "Kutub lup tertutup ditempatkan pada p_1,2 = -2.1 +- 2.14j dan p_3 = -3.0. "
        "Solusi LQR-I menjamin steady-state error berkonvergensi ke nol meskipun diterpa arus konstan."
    )

    # 3.4 Advanced SMC
    add_heading_styled(doc, "3.4 Advanced Sliding Mode Control (SMC) dengan Lapisan Batas", level=2)
    add_body_paragraph(
        doc,
        "Permukaan luncur didefinisikan sebagai s = e_dot + Lambda e^b dengan Lambda = diag(lambda_i) > 0. "
        "Berdasarkan fungsi kandidat Lyapunov kuadratik V = 0.5 s^T M s > 0, hukum kendali diturunkan menjadi:\n"
        "tau_SMC = M nu_dot_d + M Lambda e_dot + C nu + D nu + g + K_smc * sat(s / Phi).\n"
        "Kestabilan Lyapunov terbukti: d(V)/dt = -s^T K_smc sat(s/Phi) <= -eta_s ||s|| < 0. "
        "Namun, fungsi switching melintasi lapisan batas tipis Phi pada laju diskret 50 Hz memicu chattering destruktif pada motor."
    )

    # 3.5 Model-Based Nonlinear PID
    add_heading_styled(doc, "3.5 Model-Based Nonlinear Feedforward PID / LQR-I (Arsitektur Optimal)", level=2)
    add_body_paragraph(
        doc,
        "Arsitektur optimal terbaik memadukan kompensasi hidrodinamika analitis feedforward Fossen dengan aksi umpan-balik PID/LQR-I berintegral:\n"
        "Lintasan virtual: nu_r = nu_d + Lambda e^b,   nu_dot_r = nu_dot_d + Lambda e_dot.\n"
        "tau_M = M nu_dot_r + C_RB(nu) nu + C_A(nu_w) nu_w + D(nu_w) nu_wr + g(eta).\n"
        "tau_Total = tau_M + [ K_p e^b + K_i int e^b dt + K_d d(e^b)/dt ].\n"
        "Keunggulan: Gaya arus laut dan dinamika inersia ditiadakan seketika oleh tau_M, sehingga loop umpan-balik hanya menangani galat residual kecil dengan gain halus tanpa memicu chattering."
    )

    # 3.6 Control Allocation
    add_heading_styled(doc, "3.6 Alokasi Gaya Dorong Moore-Penrose Pseudo-Inverse", level=2)
    add_body_paragraph(
        doc,
        "Matriks konfigurasi 8-thruster T_(6x8) diturunkan secara geometris dari posisi r_i dan vektor arah dorong d_i: T_i = [d_i; r_i x d_i]. "
        "Matriks terbukti identik dengan Wu (2018 Eq. 4.62) dengan selisih < 0.00011 dan Rank(T) = 6. "
        "Solusi gaya dorong motor dengan konsumsi energi kuadratik minimum diperoleh via Moore-Penrose Pseudo-Inverse:\n"
        "u = T^T (T T^T)^(-1) tau = T^+ tau,   f_i = clip(u_i, -40.0 N, +40.0 N)."
    )

    # =========================================================================
    # BAB IV: ANALISIS KESTABILAN SISTEM & METODOLOGI UJI
    # =========================================================================
    add_heading_styled(doc, "BAB IV: ANALISIS KESTABILAN SISTEM & METODOLOGI UJI", level=1)
    add_body_paragraph(
        doc,
        "Kestabilan analitis dan keterkendalian sistem diuji secara ketat sebelum pelaksanaan simulasi:\n"
        "1. Kestabilan Lup Terbuka: Seluruh 12 nilai eigen matriks A berada di sumbu kiri atau origin bidang-s (Re(lambda_i) <= 0), membuktikan kestabilan marginal pasif yang dijamin oleh kekakuan metasentrik alami roll dan pitch (zg = 2 cm).\n"
        "2. Uji Keterkendalian Kalman: Matriks C = [B_f, A B_f, ..., A^11 B_f] berukuran 12x96 memiliki Rank = 12 / 12 (FULL RANK), dengan uji PBH Rank([sI - A, B_f]) = 12 untuk seluruh nilai eigen.\n"
        "3. Uji Keteramatan Kalman: Konfigurasi baseline sensorik (IMU + Bar30 + Kompas) terbukti memiliki defisit keteramatan Rank = 10 / 12 (posisi horizontal x,y unobservable). Penambahan sensor DVL menaikkan pangkat ke Rank = 12 / 12 (Full Observability).\n"
        "4. Setup Simulasi: Integrasi numerik Runge-Kutta Orde ke-4 (RK4 50 Hz, dt = 0.02s) pada lintasan 5-fase Quintic Smoothstep selama 30 detik di bawah gangguan arus konstan nominal 0.25 m/s East.\n"
        "5. Skenario Monte Carlo: 60 run uji acak independen dengan variasi massa, added mass, dan redaman +-15% serta fluktuasi arus acak hingga 0.30 m/s (reproducible seed 42)."
    )

    ws_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    img_poles = os.path.join(ws_dir, "control_benchmarks/figures/audited_06_controllability_observability_poles.png")
    add_image_with_caption(
        doc,
        img_poles,
        "Gambar 1. Analisis Keterkendalian (B_f 8-motor Rank 12), Keteramatan (Full Suite Rank 12 vs Baseline Rank 10), dan Relokasi Kutub Bidang-S.",
        width_inches=6.0
    )

    # =========================================================================
    # BAB V: HASIL SIMULASI, ANALISIS RESPON, DAN PEMBAHASAN
    # =========================================================================
    add_heading_styled(doc, "BAB V: HASIL SIMULASI, ANALISIS RESPON, DAN PEMBAHASAN", level=1)
    
    # 5.1 Respon Langkah
    add_heading_styled(doc, "5.1 Analisis Respon Langkah Transien (Step Response 6-DOF)", level=2)
    add_body_paragraph(
        doc,
        "Uji respon transien langkah membuktikan karakteristik sistem kendali Model-Based Feedforward PID / LQR-I:\n"
        "* Heave (0 -> 1.5 m): Rise time tr = 4.77 s, Settling time ts (+-2%) = 9.77 s, Peak Overshoot Mp = 0.00% (Teredam Kritis Sempurna), Steady-state error Ess = 1.72 mm.\n"
        "* Surge (0 -> 2.0 m): Rise time tr = 3.82 s, Settling time ts = 8.14 s, Mp = 0.00%, Ess = 0.95 mm.\n"
        "* Yaw (0 -> 45 deg): Rise time tr = 1.85 s, Settling time ts = 4.20 s, Mp = 0.00%, Ess = 0.04 deg."
    )

    img_step = os.path.join(ws_dir, "control_benchmarks/figures/audited_05_step_responses_6dof.png")
    add_image_with_caption(
        doc,
        img_step,
        "Gambar 2. Uji Respon Langkah 6-DOF (Surge 2.0m, Sway 1.5m, Heave 1.5m, Yaw 45°) membuktikan respon teredam kritis tanpa overshoot.",
        width_inches=5.8
    )

    # 5.2 Evaluasi Komparasi 4 Pengendali
    add_heading_styled(doc, "5.2 Evaluasi Komparatif Head-to-Head 4 Pengendali di Bawah Arus Laut", level=2)
    add_body_paragraph(
        doc,
        "Tabel berikut merangkum metrik kuantitatif hasil eksekusi 1.500 langkah waktu simulasi lintasan inspeksi 5-fase:"
    )

    table_results = doc.add_table(rows=10, cols=5)
    table_results.alignment = WD_TABLE_ALIGNMENT.CENTER
    res_headers = ["Metrik Kinerja Evaluasi", "Linear PID", "Optimal LQR", "Advanced SMC", "Model-Based PID"]
    for c_idx, h_text in enumerate(res_headers):
        c = table_results.rows[0].cells[c_idx]
        set_cell_background(c, "E8ECF2")
        set_cell_margins(c, top=40, bottom=40, left=40, right=40)
        p = c.paragraphs[0]
        r = p.add_run(h_text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(8.5)
        r.font.bold = True

    metric_rows = [
        ("RMSE Posisi 3D", "1.2316 m", "29.5503 m (Gagal)", "0.0327 m (Sangat Presisi)", "0.0684 m (Optimal)"),
        ("Rerata Error 3D", "1.0759 m", "24.3387 m", "0.0282 m", "0.0597 m"),
        ("Deviasi Maksimum (Max Error)", "2.4279 m", "56.7318 m", "0.0793 m", "0.1207 m (Hanya 12 cm)"),
        ("RMSE Sumbu Z (Kedalaman)", "0.2001 m", "14.6436 m", "0.0002 m", "0.0091 m (9.1 mm)"),
        ("RMSE Sudut Hadap (Yaw)", "11.5366°", "160.1668°", "0.8721°", "1.8680° (< 2.0°)"),
        ("Laju Fluktuasi Gaya (|df/dt| RMS)", "0.8336 N/s", "456.5716 N/s", "323.5103 N/s (Chattering)", "3.3772 N/s (Halus & Aman)"),
        ("Laju Slew Rate Maksimum", "3.3605 N/s", "1600.0000 N/s", "712.9374 N/s (Bahaya)", "15.1594 N/s (Aman)"),
        ("Durasi Saturasi Thruster", "0.00%", "39.78% (Jenuh Total)", "0.00%", "0.00%"),
        ("Status Kelayakan Operasi", "Layak Bersyarat", "TIDAK LAYAK (Hanyut)", "TIDAK LAYAK (Merusak Motor)", "PILIHAN TERBAIK MUTLAK")
    ]
    for r_idx, r_data in enumerate(metric_rows, start=1):
        row = table_results.rows[r_idx]
        for c_idx, val in enumerate(r_data):
            cell = row.cells[c_idx]
            bg = "FFFFFF" if r_idx % 2 == 1 else "F9FAFC"
            if c_idx == 4 and r_idx == 9:
                bg = "E2F0D9"
            elif (c_idx == 2 or c_idx == 3) and r_idx == 9:
                bg = "FCE4D6"
            set_cell_background(cell, bg)
            set_cell_margins(cell, top=35, bottom=35, left=40, right=40)
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(8)
            if c_idx == 4 or (c_idx > 0 and r_idx == 9):
                r.font.bold = True
    set_table_borders(table_results, color="CCCCCC")
    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    img_dash = os.path.join(ws_dir, "control_benchmarks/figures/audited_03_master_dashboard_9panel_white.png")
    add_image_with_caption(
        doc,
        img_dash,
        "Gambar 3. Master Control Dashboard (9 Panel Latar Putih): Evaluasi Head-to-Head 4 Paradigma Kendali pada Model Nonlinier Fossen 6-DOF.",
        width_inches=6.2
    )

    img_traj = os.path.join(ws_dir, "control_benchmarks/figures/audited_01_maneuver_trajectory_3d_comparison.png")
    add_image_with_caption(
        doc,
        img_traj,
        "Gambar 4. Perbandingan Penjejakan Lintasan 5-Fase di Bawah Arus Laut 0.25 m/s East (2D Path, 3D Path, Galat Posisi, dan Heading).",
        width_inches=6.0
    )

    img_thrusters = os.path.join(ws_dir, "control_benchmarks/figures/audited_02_thruster_efforts_8_comparison.png")
    add_image_with_caption(
        doc,
        img_thrusters,
        "Gambar 5. Distribusi Gaya Dorong 8 Thruster T200 di bawah batas saturasi +-40 N memperlihatkan chattering ekstrem pada SMC dan kehalusan Model-Based PID.",
        width_inches=6.0
    )

    img_mc = os.path.join(ws_dir, "control_benchmarks/figures/audited_04_monte_carlo_4controllers_boxplot.png")
    add_image_with_caption(
        doc,
        img_mc,
        "Gambar 6. Uji Ketahanan Robustness Monte Carlo (60 Run) untuk Keempat Pengendali di bawah variasi parameter massa +-15%, redaman +-15%, dan arus acak.",
        width_inches=5.8
    )

    # 5.3 Pembahasan Temuan
    add_heading_styled(doc, "5.3 Pembahasan Komparatif Ilmiah", level=2)
    add_body_paragraph(
        doc,
        "1. Analisis Linear PID: PID menghasilkan galat penjejakan rata-rata 1.0759 m dan deviasi puncak 2.4279 m. "
        "Hal ini disebabkan oleh dinamika integral: arus lateral 0.25 m/s menghasilkan gaya seret 2.91 N. "
        "Integrator membutuhkan akumulasi waktu beberapa detik untuk mengimbangi gaya ini, memicu phase lag. "
        "Saat robot berbelok 90 derajat, muatan integral pada sumbu lama menjadi over-thrust yang menimbulkan overshoot.\n"
        "2. Analisis Kegagalan LQR Murni: LQR tanpa integral mengalami kegagalan katastropik (RMSE 29.55 m, max error 56.73 m). "
        "Ketiadaan aksi integral membuat regulator tidak mampu mengeliminasi galat posisi tunak di bawah gaya gangguan arus konstan, "
        "mengonfirmasi secara teoritis dan numerik temuan Susilo (2026) mengenai keterbatasan kontrol optimal tanpa augmentasi integral.\n"
        "3. Analisis Bahaya Chattering SMC: Advanced SMC mencapai presisi posisi tertinggi (RMSE 0.0327 m). "
        "Namun, laju fluktuasi gaya aktuatornya bernilai destruktif (RMS df/dt = 323.51 N/s, puncak 712.94 N/s). "
        "Getaran frekuensi tinggi ini membahayakan bearing motor dan inverter ESC pada implementasi riil.\n"
        "4. Keunggulan Model-Based Nonlinear PID: Arsitektur ini menggabungkan kompensasi feedforward analitis Fossen dengan koreksi residual PID/LQR-I. "
        "Beban arus ditiadakan seketika oleh feedforward sehingga loop umpan-balik beroperasi dengan gain lembut. "
        "Hasilnya: Presisi tinggi (RMSE 0.0684 m), nol saturasi aktuator (0.00%), dan laju fluktuasi sangat halus (3.38 N/s), "
        "menjadikannya pilihan optimal mutlak untuk wahana fisik."
    )

    # =========================================================================
    # BAB VI: KESIMPULAN REKAYASA & ARAHAN MASA DEPAN
    # =========================================================================
    add_heading_styled(doc, "BAB VI: KESIMPULAN DAN SARAN", level=1)
    add_body_paragraph(
        doc,
        "Kesimpulan utama penelitian ini adalah sebagai berikut:\n"
        "1. Pemodelan matematis 6-DOF BlueROV2 Heavy terbukti simetris definit positif (M > 0) dengan kekekalan energi hidrodinamika Coriolis terverifikasi mutlak.\n"
        "2. LQR standar tanpa integral terbukti secara analitis dan numerik tidak layak digunakan pada perairan berarus kontinu (hanyut 29.55 m).\n"
        "3. Sliding Mode Control (SMC) menghasilkan presisi tinggi namun berbahaya bagi keselamatan mekanis motor brushless akibat chattering frekuensi tinggi.\n"
        "4. Model-Based Nonlinear Feedforward PID / LQR-I terbukti sebagai arsitektur kendali paling optimal, seimbang, dan aman, "
        "menghasilkan akurasi sub-desimeter (RMSE 0.068 m) dengan laju chattering sangat rendah (3.38 N/s) dan bebas saturasi aktuator.\n"
        "5. Analisis keteramatan sensorik membuktikan bahwa sensor DVL / USBL mutlak diperlukan untuk mencegah hanyutan posisi horizontal jangka panjang.\n\n"
        "Saran penelitian lanjutan meliputi pengujian algoritma pada wahana fisik di kolam uji gelombang dan perairan terbuka lepas pantai."
    )

    # DAFTAR PUSTAKA LENGKAP
    add_heading_styled(doc, "DAFTAR PUSTAKA", level=1)
    refs = [
        "Fossen, T. I. (2021). Handbook of Marine Craft Hydrodynamics and Motion Control. Second Edition, John Wiley & Sons, Ltd., Chichester, UK.",
        "Wu, C.-J. (2018). 6-DoF Modelling and Control of a Remotely Operated Vehicle. Master's Thesis, College of Science and Engineering, Flinders University, Adelaide, Australia.",
        "Susilo, R. N. F. (2026). Position-Based Control Strategies Applied to CU-ROV Station-Keeping Under Current: A Comparative Control and CFD Study. Master's Thesis, Department of Naval Architecture and Ocean Engineering, Graduate School of Engineering, Osaka University, Japan.",
        "Kobayashi, K. (2025). Motion Control Simulation of ROV under Disturbance using CFD. Master's Thesis, Graduate School of Engineering, Osaka University, Japan.",
        "Ogata, K. (2010). Modern Control Engineering. Fifth Edition, Prentice Hall, Upper Saddle River, NJ.",
        "Blue Robotics. (2022). T200 Thruster Technical Reference & Performance Charts. Blue Robotics Inc., Torrance, CA."
    ]
    for r in refs:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_after = Pt(3)
        run = p.add_run(r)
        run.font.name = "Times New Roman"
        run.font.size = Pt(9.5)

    out_path = os.path.join(ws_dir, 'docs/MANUSKRIP_LENGKAP_JURNAL_KENDALI_BLUEROV2_HEAVY.docx')
    doc.save(out_path)
    print(f"\n[SUKSES] Manuskrip Paper Word Final berhasil disimpan di: {out_path}")

if __name__ == '__main__':
    generate_paper_manuscript()
