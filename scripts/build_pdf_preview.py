#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
BUILD PDF PREVIEW DENGAN GAMBAR ILMIAH TERPASANG (NASKAH SADENG)
===============================================================================
Mengekstrak seluruh 19 halaman PDF naskah, menempatkan gambar ilmiah 300 DPI
(01 sampai 11) pada posisi yang tepat, dan menghasilkan PDF preview:
Naskah_Kendali_BlueROV2_Sadeng_Preview.pdf
===============================================================================
"""

import os
import subprocess
import glob
from PIL import Image

DPI = 300
PT_TO_PX = DPI / 72.0  # 4.166667 px per pt

WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PDF_SOURCE = os.path.join(WS_DIR, "docs", "manuscript_sadeng", "Naskah_Kendali_BlueROV2_Sadeng.pdf")
TMP_DIR = "/tmp/sadeng_pdf_pages"
os.makedirs(TMP_DIR, exist_ok=True)

print(f"Merender 19 halaman PDF pada {DPI} DPI...")
cmd = ["pdftoppm", "-png", "-r", str(DPI), PDF_SOURCE, os.path.join(TMP_DIR, "page")]
subprocess.run(cmd, check=True)

# Pemetaan gambar baru ke halaman
FIGURE_PLACEMENTS = [
    (2, "01_platform_bluerov2_heavy.png", 390.0, 502.0),
    (4, "02_coordinate_frames.png", 550.0, 663.0),
    (5, "05_mission_waypoints.png", 450.0, 560.0),
    (9, "03_thruster_geometry.png", 420.0, 538.0),
    (14, "04_control_architecture.png", 270.0, 382.0),
    (15, "06_control_system_analysis.png", 380.0, 520.0),
    (16, "07_six_dof_step_response.png", 85.0, 240.0),
    (16, "08_master_control_dashboard.png", 510.0, 645.0),
    (17, "09_trajectory_tracking.png", 85.0, 225.0),
    (17, "10_thruster_forces.png", 250.0, 390.0),
    (17, "11_monte_carlo_robustness.png", 420.0, 555.0),
]

FIGURES_DIR = os.path.join(WS_DIR, "figures")

X_LEFT_PT = 65.0
X_RIGHT_PT = 530.0

page_placements = {}
for p, fname, y_top, y_bot in FIGURE_PLACEMENTS:
    if p not in page_placements:
        page_placements[p] = []
    page_placements[p].append((fname, y_top, y_bot))

print("Memasang gambar ilmiah pada halaman terkait...")
final_images = []

for p in range(1, 20):
    page_path = os.path.join(TMP_DIR, f"page-{p:02d}.png")
    if not os.path.exists(page_path):
        page_path = os.path.join(TMP_DIR, f"page-{p}.png")
    
    img = Image.open(page_path).convert('RGB')
    page_w, page_h = img.size

    if p in page_placements:
        for fname, y_top_pt, y_bot_pt in page_placements[p]:
            fig_path = os.path.join(FIGURES_DIR, fname)
            if not os.path.exists(fig_path):
                print(f"Warning: {fig_path} not found!")
                continue

            fig_img = Image.open(fig_path).convert('RGB')

            x0 = int(X_LEFT_PT * PT_TO_PX)
            x1 = int(X_RIGHT_PT * PT_TO_PX)
            y0 = int(y_top_pt * PT_TO_PX)
            y1 = int(y_bot_pt * PT_TO_PX)

            target_w = x1 - x0
            target_h = y1 - y0

            white_patch = Image.new('RGB', (target_w, target_h), (255, 255, 255))
            img.paste(white_patch, (x0, y0))

            fig_w, fig_h = fig_img.size
            scale = min(target_w / fig_w, target_h / fig_h)
            new_w = int(fig_w * scale)
            new_h = int(fig_h * scale)
            resized_fig = fig_img.resize((new_w, new_h), Image.Resampling.LANCZOS)

            offset_x = x0 + (target_w - new_w) // 2
            offset_y = y0 + (target_h - new_h) // 2
            img.paste(resized_fig, (offset_x, offset_y))
            print(f"  [P{p}] Placed {fname} at ({offset_x}, {offset_y}), size {new_w}x{new_h}")

    final_images.append(img)

OUTPUT_PDF_PATHS = [
    os.path.join(WS_DIR, "docs", "manuscript_sadeng", "Naskah_Kendali_BlueROV2_Sadeng_Preview.pdf"),
]

print("Menyimpan PDF preview final...")
final_images[0].save(
    OUTPUT_PDF_PATHS[0],
    save_all=True,
    append_images=final_images[1:],
    resolution=DPI
)

for out_path in OUTPUT_PDF_PATHS[1:]:
    subprocess.run(["cp", OUTPUT_PDF_PATHS[0], out_path], check=True)
    print(f"[OK] Wrote {out_path} ({os.path.getsize(out_path)/1e6:.2f} MB)")

print(f"SELESAI! Seluruh {len(final_images)} halaman berhasil dikompilasi ke PDF Preview.")
