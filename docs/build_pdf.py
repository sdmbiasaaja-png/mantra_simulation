#!/usr/bin/env python3
"""
Convert README.md to a publication-quality PDF using WeasyPrint & Graphviz.
Includes:
- Vector architecture diagram (Graphviz DOT -> SVG)
- Embedded high-res screenshots (MANTRA 3D CAD Inspector, Mecha-Subsea HUD Tabs 1-3, pMarineViewer)
- Embedded closed-loop cascaded control architecture diagram (300 DPI)
- Preprocessed LaTeX math formulas & technical badges
- IEEE / Industrial Technical Report standard typography with running headers & page numbers
"""

import os
import re
import subprocess
import markdown
import weasyprint

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
README_MD_PATH = os.path.join(WORKSPACE_DIR, "README.md")
OUTPUT_PDF_PATH = os.path.join(WORKSPACE_DIR, "README.pdf")
LOGS_DIR = os.path.join(WORKSPACE_DIR, "logs", "control_tests")
IMAGES_DIR = os.path.join(WORKSPACE_DIR, "docs", "images")
TEMP_DIR = "/tmp/bluerov_pdf_build"
os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs(IMAGES_DIR, exist_ok=True)

# -------------------------------------------------------------------------
# 1. Generate Architecture Diagram as SVG using Graphviz
# -------------------------------------------------------------------------
DOT_CONTENT = """digraph G {
    graph [rankdir=TB, compound=true, bgcolor="transparent", fontname="Liberation Sans", fontsize=11, nodesep=0.35, ranksep=0.45];
    node [shape=box, style="filled,rounded", fontname="Liberation Sans", fontsize=9.2, margin="0.16,0.10", penwidth=1.3];
    edge [fontname="Liberation Sans", fontsize=8.2, color="#455a64", penwidth=1.3, arrowsize=0.7];

    subgraph cluster_gz {
        label = "1. Lingkungan Fisika & Hidrodinamika (Gazebo Sim Harmonic)";
        style = "filled,rounded"; fillcolor = "#e3f2fd"; color = "#1565c0"; fontcolor = "#0d47a1"; fontsize = 11.5; penwidth = 1.6;
        GZ_WORLD [label="World Simulator\\n- Model 3D MANTRA ROV (8-Thruster Vectored OMNI)\\n- Arus Air Dinamis & Rintangan Paus/Kapal Selam", fillcolor="#ffffff", color="#90caf9"];
        GZ_HYDRO [label="Model Hidrodinamika Subakuatik (Fossen)\\n- Gaya Apung Hidrostatis & Momen Pemulih\\n- Redaman Drag Non-Linear & Sensor IMU/Barometer", fillcolor="#ffffff", color="#90caf9"];
        GZ_PLUGIN [label="Plugin C++ ardupilot_gazebo\\n- Konversi PWM ke Gaya Dorong Thruster (8x Motor)\\n- JSON Socket Port 9002", fillcolor="#bbdefb", color="#1976d2", fontcolor="#0d47a1"];
        GZ_WORLD -> GZ_HYDRO -> GZ_PLUGIN;
    }

    subgraph cluster_sitl {
        label = "2. Autopilot & Low-Level Control (ArduSub SITL)";
        style = "filled,rounded"; fillcolor = "#fff3e0"; color = "#e65100"; fontcolor = "#bf360c"; fontsize = 11.5; penwidth = 1.6;
        SITL_EKF [label="EKF3 State Estimator (24-State)\\nFusi Sensor Attitude, Posisi, dan Kedalaman", fillcolor="#ffffff", color="#ffcc80"];
        SITL_RATE [label="Inner-Loop Rate Controller\\nPID Sudut Roll, Pitch, Yaw & Alt Hold", fillcolor="#ffffff", color="#ffcc80"];
        SITL_ALLOC [label="Motor Matrix Mixer\\nAlokasi Gaya Dorong ke 8 Thruster Vectored", fillcolor="#ffe0b2", color="#f57c00"];
        SITL_EKF -> SITL_RATE -> SITL_ALLOC;
    }

    subgraph cluster_ros2 {
        label = "3. Middleware Robotika (ROS 2 Humble)";
        style = "filled,rounded"; fillcolor = "#e8f5e9"; color = "#2e7d32"; fontcolor = "#1b5e20"; fontsize = 11.5; penwidth = 1.6;
        MAVROS_NODE [label="MAVROS Bridge Node\\nMAVLink UDP Interface (Port 14550)", fillcolor="#ffffff", color="#a5d6a7"];
        ARBITER_NODE [label="Control Arbiter\\nLogika Prioritas Kendali (Manual Joy vs AUV vs Hold)", fillcolor="#ffffff", color="#a5d6a7"];
        COORD_TRANS [label="Transformasi Koordinat\\nROS ENU <--> MOOS Nautical (X, Y, Heading, Depth)", fillcolor="#ffffff", color="#81c784"];
        OUTER_PID [label="Outer-Loop Heading & Depth PID\\nLPF Derivative Filter & Kinematic Speed Scaling", fillcolor="#ffffff", color="#81c784"];
        TELEM_GEN [label="Telemetry Aggregator\\nJSON /rov_control/telemetry (50 Hz)", fillcolor="#ffffff", color="#81c784"];
        MAVROS_NODE -> ARBITER_NODE [style=invis];
        COORD_TRANS -> OUTER_PID -> TELEM_GEN [style=invis];
    }

    subgraph cluster_moos {
        label = "4. Cognitive Mission & Navigation Brain (MOOS-IvP)";
        style = "filled,rounded"; fillcolor = "#ede7f6"; color = "#512da8"; fontcolor = "#311b92"; fontsize = 11.5; penwidth = 1.6;
        MOOS_DB [label="MOOSDB (Port 9000)\\nCentral Blackboard & Mailbox", shape=cylinder, fillcolor="#d1c4e9", color="#7e57c2"];
        HELM_IVP [label="pHelmIvP Solver\\nMulti-Objective Interval Programming", fillcolor="#ffffff", color="#b39ddb"];
        BEHAVIORS [label="Behaviors: BHV_Waypoint (Jalur 24x8m)\\nBHV_AvoidObstacleV24, BHV_StationKeep", fillcolor="#ffffff", color="#b39ddb"];
        MARINE_VIEWER [label="pMarineViewer GUI\\nPeta Taktis 2D Nautikal, Tombol Mode & Mouse", fillcolor="#ffffff", color="#b39ddb"];
        MOOS_DB -> HELM_IVP -> BEHAVIORS [style=invis];
    }

    subgraph cluster_ui {
        label = "5. 3D Digital Twin & Gundam Cockpit OS HUD";
        style = "filled,rounded"; fillcolor = "#fce4ec"; color = "#c2185b"; fontcolor = "#880e4f"; fontsize = 11.5; penwidth = 1.6;
        TWIN_3D [label="MANTRA 3D Digital Twin (OpenGL 60 FPS)\\n- Mini Viewport & Fullscreen Modal (F11)\\n- 8 Thruster Shader: Red Cutoff / Green Active", fillcolor="#ffffff", color="#f48fb1"];
        PID_TUNER [label="MANTRA PID Tuner Desktop HUD (PyQt5)\\n- MechaHudPanel & MechaHudButton (Chamfered)\\n- 3 Tab Telemetri Real-time & 4 KPI Cards\\n- Metallic Warning Ding Engine (<5ms)", fillcolor="#ffffff", color="#f48fb1"];
        JOY_CTRL [label="Gamepad Joystick 6-DOF / monitor_joystick.py\\nSurge, Sway, Heave, Yaw, Pitch, Roll", fillcolor="#ffffff", color="#f48fb1"];
        TWIN_3D -> PID_TUNER -> JOY_CTRL [style=invis];
    }

    subgraph cluster_log {
        label = "6. Pipeline Data Logging & Analisis MATLAB (logs/control_tests/)";
        style = "filled,rounded"; fillcolor = "#f3e5f5"; color = "#7b1fa2"; fontcolor = "#4a148c"; fontsize = 11.5; penwidth = 1.6;
        MAT_FILE [label="Berkas MATLAB Binary (.mat)\\nTime-series & Struct Scalar KPI", fillcolor="#ffffff", color="#ce93d8"];
        M_SCRIPT [label="Script Otomatis MATLAB (.m)\\nPlotting Kurva +-2% Tolerance Band", fillcolor="#ffffff", color="#ce93d8"];
        PNG_PLOTS [label="Grafik Publikasi 300 DPI\\nTransient, Nav Speed, 2D Trajectory", fillcolor="#ffffff", color="#ce93d8"];
        TEST_SUITE [label="Automated Test Suite (pytest)\\ntests/test_control_suite.py (6/6 Pass)", fillcolor="#ffffff", color="#ce93d8"];
        MAT_FILE -> M_SCRIPT -> PNG_PLOTS -> TEST_SUITE [style=invis];
    }

    // Explicit vertical layering
    GZ_PLUGIN -> SITL_EKF [label="Socket 9002 (PWM / Sensor)", dir=both, color="#0288d1", weight=5];
    SITL_ALLOC -> MAVROS_NODE [label="MAVLink UDP 14550", dir=both, color="#f57c00", weight=5];
    ARBITER_NODE -> COORD_TRANS [style=invis, weight=5];
    TELEM_GEN -> MOOS_DB [style=invis, weight=5];
    BEHAVIORS -> TWIN_3D [style=invis, weight=5];
    PID_TUNER -> MAT_FILE [style=invis, weight=5];

    // Data flow edges
    MAVROS_NODE -> COORD_TRANS [label="Pose/State", color="#2e7d32"];
    ARBITER_NODE -> MAVROS_NODE [label="/rc/override", color="#c62828"];
    COORD_TRANS -> MOOS_DB [label="NAV_* (x,y,hdg,d)", color="#388e3c"];
    MOOS_DB -> HELM_IVP [dir=both, color="#512da8"];
    HELM_IVP -> BEHAVIORS [dir=both, color="#512da8"];
    MOOS_DB -> MARINE_VIEWER [dir=both, color="#512da8"];
    HELM_IVP -> MOOS_DB [label="DESIRED_*", color="#512da8"];
    MOOS_DB -> OUTER_PID [label="Helm Targets", color="#512da8"];
    OUTER_PID -> ARBITER_NODE [label="/cmd_vel", color="#2e7d32"];
    JOY_CTRL -> ARBITER_NODE [label="Manual Stick", color="#d81b60"];
    TELEM_GEN -> PID_TUNER [label="/telemetry JSON", color="#00897b"];
    PID_TUNER -> OUTER_PID [style=dashed, label="ROS 2 Params", color="#c2185b"];
    PID_TUNER -> GZ_WORLD [style=dashed, label="Injeksi Arus (N)", color="#0288d1"];
    TWIN_3D -> PID_TUNER [dir=both, color="#e91e63"];
    PID_TUNER -> MAT_FILE [label="Ekspor Otomatis", color="#7b1fa2"];
    PID_TUNER -> M_SCRIPT [color="#7b1fa2"];
    PID_TUNER -> PNG_PLOTS [color="#7b1fa2"];
}
"""

dot_path = os.path.join(TEMP_DIR, "arch.dot")
svg_path = os.path.join(TEMP_DIR, "arch.svg")
with open(dot_path, "w", encoding="utf-8") as f:
    f.write(DOT_CONTENT)

subprocess.run(["dot", "-Tsvg", dot_path, "-o", svg_path], check=True)
print("✅ Generated Architecture SVG via Graphviz.")

# -------------------------------------------------------------------------
# 2. Read README.md and Preprocess Content & Screenshots
# -------------------------------------------------------------------------
with open(README_MD_PATH, "r", encoding="utf-8") as f:
    raw_md = f.read()

# Normalize list item indentations: 2-3 spaces -> 4 spaces
processed_md = re.sub(r'^( {2,3})([-\*]|\d+\.) ', r'    \2 ', raw_md, flags=re.MULTILINE)

# Replace Mermaid block with SVG image (Gambar 1)
mermaid_pattern = re.compile(r"```mermaid.*?```", re.DOTALL)
svg_html_snippet = f"""
<div class="architecture-diagram-container">
    <div class="diagram-caption">Gambar 1: Arsitektur Terpadu Sistem Simulasi MANTRA ROV (Gazebo Sim - ArduSub SITL - ROS 2 - MOOS-IvP - 3D Digital Twin - PID Tuner - MATLAB)</div>
    <img src="{svg_path}" class="arch-svg-img" alt="Arsitektur Terpadu MANTRA ROV" />
</div>
"""
processed_md = mermaid_pattern.sub(svg_html_snippet, processed_md)

# Embed Closed-Loop Control System Block Diagram in Section 2.1 (Gambar 2)
closed_loop_img_path = os.path.join(WORKSPACE_DIR, "diagram_closed_loop_bluerov.png")
if os.path.exists(closed_loop_img_path):
    closed_loop_pat = re.compile(r"!\[Diagram Blok Sistem Kendali Loop Tertutup\]\([^)]+\)")
    closed_loop_html = f"""
<div class="screenshot-container">
    <div class="diagram-caption">Gambar 2: Diagram Blok Sistem Kendali Loop Tertutup (Closed-Loop Cascaded Control Architecture): Masukan Acuan r(t), Komparator Galat, Pengendali PID Lingkar Luar, Alokasi 8-Thruster Vectored, Gangguan Arus Dinamis d(t), Dinamika 6-DoF Fossen, Sensor & Fusi EKF3</div>
    <img src="{closed_loop_img_path}" class="screenshot-img" alt="Diagram Blok Sistem Kendali Loop Tertutup" />
</div>
"""
    processed_md = closed_loop_pat.sub(closed_loop_html, processed_md)

# Embed 3D Digital Twin CAD Inspector screenshot at end of Section 3 (Gambar 3)
popup_3d_img = os.path.join(IMAGES_DIR, "dark_gui_mantra_3d_popup.png")
if os.path.exists(popup_3d_img):
    target_sec4_head = "## 🕹️ 4. Panduan Komprehensif MANTRA Flight Control & PID Tuner (`pid_tuner.py`)"
    fig3_html = f"""
<div class="screenshot-container">
    <div class="diagram-caption">Gambar 3: MANTRA 3D CAD Inspector Modal Dialog (Layar Penuh F11) - Rekonstruksi Mesh CAD Solid 60 FPS, Status Thruster Dinamis (Merah Cutoff / Hijau Aktif), & 5 Kamera Taktis Orbit</div>
    <img src="{popup_3d_img}" class="screenshot-img" alt="MANTRA 3D Digital Twin CAD Inspector" />
</div>

{target_sec4_head}
"""
    processed_md = processed_md.replace(target_sec4_head, fig3_html)

# Embed PID Tuner Tab 1 Dashboard in Section 4 (Gambar 4)
tab1_img = os.path.join(IMAGES_DIR, "dark_gui_tab1_nav.png")
if os.path.exists(tab1_img):
    tuner_ascii_pat = re.compile(r"(```text\s*\+-+\+.*?MANTRA ROV // SUBSEA FLIGHT CONTROL.*?---+\+\s*```)", re.DOTALL)
    fig4_html = f"""
<div class="screenshot-container">
    <div class="diagram-caption">Gambar 4: Tampilan Antarmuka Mecha-Subsea HUD OS (Tab 1: Attitude & Velocity Dynamics) - Panel Chamfered 45°, Glowing Status Bar, dan Palet Telemetri Maritim Berkontras Tinggi</div>
    <img src="{tab1_img}" class="screenshot-img" alt="MANTRA Flight Control HUD Tab 1" />
</div>

\\1
"""
    processed_md = tuner_ascii_pat.sub(fig4_html, processed_md)

# Embed PID Tuner Tab 2 in Section 4.1 (Gambar 5)
tab2_img = os.path.join(IMAGES_DIR, "dark_gui_tab2_pos.png")
if os.path.exists(tab2_img):
    target_sec42 = "### 🌊 4.2 Matriks Simulator Gangguan Arus (`[ENV-03]`)"
    fig5_html = f"""
<div class="screenshot-container">
    <div class="diagram-caption">Gambar 5: Tampilan HUD Taktis Tab 2: 2D Trajectory Real-time & 3D Station-Keeping Position Error (ΔX Surge Ice Cyan, ΔY Sway Soft Amber, ΔZ Heave Seafoam Mint)</div>
    <img src="{tab2_img}" class="screenshot-img" alt="MANTRA Flight Control HUD Tab 2" />
</div>

{target_sec42}
"""
    processed_md = processed_md.replace(target_sec42, fig5_html)

# Embed PID Tuner Tab 3 in Section 4.4 (Gambar 6)
tab3_img = os.path.join(IMAGES_DIR, "dark_gui_tab3_step.png")
if os.path.exists(tab3_img):
    target_sec5 = "## 🚀 5. Panduan Menjalankan Sistem Simulasi (Execution Guide)"
    fig6_html = f"""
<div class="screenshot-container">
    <div class="diagram-caption">Gambar 6: Tampilan HUD Taktis Tab 3: Transient Step Response Oscilloscope & 4 Kartu Metrik KPI Kontrol Otomatis (tr, ts, Mp, ess) Serta Pipeline Ekspor MATLAB (.mat & .m)</div>
    <img src="{tab3_img}" class="screenshot-img" alt="MANTRA Flight Control HUD Tab 3" />
</div>

{target_sec5}
"""
    processed_md = processed_md.replace(target_sec5, fig6_html)

# Embed pMarineViewer image in Section 6 (Gambar 7)
pmarine_img_path = os.path.join(LOGS_DIR, "pmarineviewer_clean.png")
if os.path.exists(pmarine_img_path):
    target_pmarine = "* **Tombol Navigasi Taktis di Layar `pMarineViewer`**:"
    fig7_html = f"""
<div class="screenshot-container">
    <div class="diagram-caption">Gambar 7: Tampilan Taktis Peta 2D pMarineViewer (MOOS-IvP) Bawah Air: Wahana, Rute Kotak 24x8m, Rintangan Paus & Kapal Selam</div>
    <img src="{pmarine_img_path}" class="screenshot-img" alt="pMarineViewer Screen" />
</div>

{target_pmarine}
"""
    processed_md = processed_md.replace(target_pmarine, fig7_html)

# -------------------------------------------------------------------------
# Robust LaTeX Math Preprocessing
# -------------------------------------------------------------------------
def clean_math(match):
    m = match.group(1).strip()
    m = m.replace(r"\longrightarrow", " &rarr; ")
    m = m.replace(r"\rightarrow", " &rarr; ")
    m = m.replace(r"\%", "%")
    m = m.replace(r"\times", " &times; ")
    m = m.replace(r"\pm", "&plusmn;")
    m = m.replace(r"\circ", "&deg;")
    m = m.replace(r"\Delta", "&Delta;")
    m = m.replace(r"\psi", "&psi;")
    m = m.replace(r"\tau", "&tau;")
    m = m.replace(r"\nu", "&nu;")
    m = m.replace(r"\eta", "&eta;")
    m = m.replace(r"\dot", "")
    m = m.replace(r"\square", "&#9632;")
    m = m.replace(r"\triangle", "&#9650;")
    m = m.replace(r"\bigcirc", "&#9675;")
    m = m.replace(r"\bigoplus", "&#8853;")
    m = m.replace(r"\quad", " ")
    m = re.sub(r"\\boldsymbol\{([^}]+)\}", r"<b>\1</b>", m)
    m = re.sub(r"\\mathbf\{([^}]+)\}", r"<b>\1</b>", m)
    m = re.sub(r"\\mathrm\{([^}]+)\}", r"\1", m)
    m = re.sub(r"\\frac\{?([^}]+)\}?\{?([^}]+)\}?", r"(\1 / \2)", m)
    m = re.sub(r"\\text\{([^}]+)\}", r"\1", m)
    m = m.replace("{", "").replace("}", "")
    # Subscripts & Superscripts
    m = re.sub(r"\^([a-zA-Z0-9]+)", r"<sup>\1</sup>", m)
    m = re.sub(r"_([a-zA-Z0-9%]+)", r"<sub>\1</sub>", m)
    return f"<i>{m}</i>"

# Replace display math ($$...$$)
processed_md = re.sub(
    r"\$\$(.*?)\$\$",
    lambda m: f'<div class="math-block">{clean_math(m)}</div>',
    processed_md,
    flags=re.DOTALL
)

# Replace inline math ($...$)
processed_md = re.sub(
    r"\$([^$\n]+)\$",
    clean_math,
    processed_md
)

# Convert Markdown to HTML
html_body = markdown.markdown(
    processed_md,
    extensions=["extra", "codehilite", "toc"]
)

# Convert blockquote alerts
html_body = re.sub(
    r"<blockquote>\s*<p>\[!NOTE\](.*?)</p>\s*</blockquote>",
    r'<div class="alert alert-note"><b>CATATAN PENTING:</b> \1</div>',
    html_body,
    flags=re.DOTALL
)
html_body = re.sub(
    r"<blockquote>\s*<p>\[!IMPORTANT\](.*?)</p>\s*</blockquote>",
    r'<div class="alert alert-important"><b>PERHATIAN:</b> \1</div>',
    html_body,
    flags=re.DOTALL
)
html_body = re.sub(
    r"<blockquote>\s*<p>\[!WARNING\](.*?)</p>\s*</blockquote>",
    r'<div class="alert alert-warning"><b>PERINGATAN:</b> \1</div>',
    html_body,
    flags=re.DOTALL
)

# -------------------------------------------------------------------------
# 3. Assemble Complete HTML with Print CSS
# -------------------------------------------------------------------------
FULL_HTML = f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<title>MANTRA ROV // Subsea Flight Control, Autopilot HUD & 3D Digital Twin - Panduan Teknis Lengkap</title>
<style>
@page {{
    size: A4 portrait;
    margin: 16mm 13mm 18mm 13mm;
    @top-left {{
        content: "MANTRA ROV // Subsea Flight Control & 3D Digital Twin";
        font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
        font-weight: bold;
        font-size: 7.8pt;
        color: #0d47a1;
        border-bottom: 0.6pt solid #cfd8dc;
        padding-bottom: 2mm;
    }}
    @top-right {{
        content: "Panduan Teknis & Spesifikasi Lengkap";
        font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
        font-size: 7.5pt;
        color: #546e7a;
        border-bottom: 0.6pt solid #cfd8dc;
        padding-bottom: 2mm;
    }}
    @bottom-left {{
        content: "mantrarov_ws | 8-Thruster Vectored OMNI | ArduSub SITL + ROS 2 + MOOS-IvP";
        font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
        font-size: 7.5pt;
        color: #78909c;
        border-top: 0.6pt solid #cfd8dc;
        padding-top: 2mm;
    }}
    @bottom-right {{
        content: "Halaman " counter(page) " dari " counter(pages);
        font-family: "Liberation Sans", "DejaVu Sans", sans-serif;
        font-weight: bold;
        font-size: 8pt;
        color: #0d47a1;
        border-top: 0.6pt solid #cfd8dc;
        padding-top: 2mm;
    }}
}}

body {{
    font-family: "Liberation Sans", "DejaVu Sans", Arial, sans-serif;
    font-size: 9.0pt;
    line-height: 1.42;
    color: #212121;
    margin: 0;
    padding: 0;
}}

/* Typography */
h1 {{
    color: #0d47a1;
    font-size: 17pt;
    font-weight: 800;
    margin-top: 0;
    margin-bottom: 3px;
    letter-spacing: -0.2px;
}}

h1 + h3 {{
    color: #455a64;
    font-size: 10pt;
    font-weight: 500;
    margin-top: 0;
    margin-bottom: 12px;
    font-style: italic;
}}

h2 {{
    color: #1565c0;
    font-size: 12.5pt;
    font-weight: bold;
    border-bottom: 1.5pt solid #bbdefb;
    padding-bottom: 3px;
    margin-top: 16px;
    margin-bottom: 7px;
    page-break-after: avoid;
}}

h3 {{
    color: #2e7d32;
    font-size: 10.2pt;
    font-weight: bold;
    margin-top: 12px;
    margin-bottom: 5px;
    page-break-after: avoid;
}}

h4 {{
    color: #37474f;
    font-size: 9.2pt;
    font-weight: bold;
    margin-top: 9px;
    margin-bottom: 3px;
    page-break-after: avoid;
}}

p {{
    margin-top: 0;
    margin-bottom: 6px;
    text-align: justify;
}}

/* Tables */
table {{
    border-collapse: collapse;
    width: 100%;
    margin: 8px 0 12px 0;
    font-size: 7.8pt;
    page-break-inside: avoid;
}}

th, td {{
    border: 0.5pt solid #b0bec5;
    padding: 4px 6.5px;
    vertical-align: middle;
}}

th {{
    background-color: #e8eaf6;
    color: #1a237e;
    font-weight: bold;
    text-align: left;
}}

tr:nth-child(even) td {{
    background-color: #fbfcfe;
}}

/* Code & Preformatted */
code {{
    background-color: #f0f4f8;
    color: #0d47a1;
    font-family: "Liberation Mono", "DejaVu Sans Mono", monospace;
    font-size: 7.8pt;
    padding: 1.2px 3px;
    border-radius: 3px;
    border: 0.5pt solid #cfd8dc;
}}

pre {{
    background-color: #f8f9fa;
    border: 0.8pt solid #cfd8dc;
    border-left: 3pt solid #1976d2;
    border-radius: 4px;
    padding: 6px 9px;
    font-family: "Liberation Mono", "DejaVu Sans Mono", monospace;
    font-size: 7.0pt;
    line-height: 1.32;
    overflow-x: hidden;
    margin: 7px 0 9px 0;
    page-break-inside: avoid;
}}

pre code {{
    background: transparent;
    padding: 0;
    border: none;
    color: #263238;
}}

/* Alerts / Callouts */
.alert {{
    border-radius: 4px;
    padding: 7px 11px;
    margin: 8px 0;
    font-size: 8.2pt;
    page-break-inside: avoid;
}}

.alert-important {{
    background-color: #fff8e1;
    border: 1pt solid #ffe082;
    border-left: 4pt solid #ff8f00;
    color: #b78103;
}}

.alert-note {{
    background-color: #e3f2fd;
    border: 1pt solid #90caf9;
    border-left: 4pt solid #1976d2;
    color: #0d47a1;
}}

.alert-warning {{
    background-color: #ffebee;
    border: 1pt solid #ffcdd2;
    border-left: 4pt solid #d32f2f;
    color: #c62828;
}}

/* Math */
.math-block {{
    background-color: #f1f8e9;
    border-radius: 4px;
    border-left: 3.5pt solid #388e3c;
    padding: 6px 12px;
    margin: 8px 0;
    text-align: center;
    font-size: 9.0pt;
    color: #1b5e20;
    font-weight: 500;
    page-break-inside: avoid;
}}

/* Architecture Diagram & Screenshot Containers */
.architecture-diagram-container {{
    margin: 10px 0 14px 0;
    padding: 7px;
    background: #ffffff;
    border: 0.8pt solid #cfd8dc;
    border-radius: 6px;
    text-align: center;
    page-break-inside: avoid;
}}

.screenshot-container {{
    margin: 10px 0 14px 0;
    padding: 6px;
    background: #ffffff;
    border: 0.8pt solid #cfd8dc;
    border-radius: 6px;
    text-align: center;
    page-break-inside: avoid;
}}

.diagram-caption {{
    font-size: 8.0pt;
    font-weight: bold;
    color: #1a237e;
    margin-bottom: 5px;
    line-height: 1.3;
}}

.arch-svg-img {{
    width: 98%;
    max-height: 185mm;
    object-fit: contain;
}}

.screenshot-img {{
    width: 98%;
    max-height: 110mm;
    object-fit: contain;
    border-radius: 4px;
    border: 0.5pt solid #e0e0e0;
}}

/* Lists */
ul, ol {{
    margin-top: 0;
    margin-bottom: 7px;
    padding-left: 17px;
}}

li {{
    margin-bottom: 2.5px;
}}

hr {{
    border: none;
    border-top: 0.8pt solid #e0e0e0;
    margin: 12px 0;
}}
</style>
</head>
<body>
{html_body}
</body>
</html>
"""

html_path = os.path.join(TEMP_DIR, "readme_styled.html")
with open(html_path, "w", encoding="utf-8") as f:
    f.write(FULL_HTML)

print("✅ Generated HTML with styled print CSS.")

# -------------------------------------------------------------------------
# 4. Render PDF with WeasyPrint
# -------------------------------------------------------------------------
print("⏳ Rendering PDF via WeasyPrint...")
html_doc = weasyprint.HTML(filename=html_path)
html_doc.write_pdf(OUTPUT_PDF_PATH)
pdf_size = os.path.getsize(OUTPUT_PDF_PATH) / 1024
print(f" PDF created successfully: {OUTPUT_PDF_PATH} ({pdf_size:.1f} KB)")
