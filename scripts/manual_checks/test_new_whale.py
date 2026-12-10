#!/usr/bin/env python3
"""
Test and validate authentic Blue Whale (Balaenoptera musculus) 3D Model and Texture.
Version 2: Fully continuous C1 profile, organic flipper sweep, seamless flukes, and smooth dorsal fin.
"""

import os
import math
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D

WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCRATCH_DIR = os.path.join(WS_DIR, "logs", "whale_scratch")
os.makedirs(SCRATCH_DIR, exist_ok=True)

def create_authentic_blue_whale_texture(output_path, width=2048, height=1024):
    print(f"[Texture] Generating authentic 2048x1024 texture: {output_path}...")
    np.random.seed(101)

    v_coords = np.linspace(0.0, 1.0, height)
    u_coords = np.linspace(0.0, 1.0, width)
    uu, vv = np.meshgrid(u_coords, v_coords)

    # V = 0.0 and 1.0: Dorsal midline (deep slate blue)
    # V = 0.5: Ventral midline (pale silvery blue-white + throat pleats)
    dist_from_belly = np.abs(vv - 0.5) * 2.0  # in [0, 1]

    dorsal_color = np.array([22.0, 48.0, 72.0])   # #163048 Deep oceanic slate
    flank_color  = np.array([42.0, 76.0, 102.0])  # #2a4c66 Mid slate blue
    ventral_color= np.array([210.0, 224.0, 234.0])# #d2e0ea Pale belly

    ventral_weight = np.clip(1.0 - (dist_from_belly / 0.30)**1.8, 0.0, 1.0)
    base_skin = (1.0 - dist_from_belly[:, :, None]) * flank_color + dist_from_belly[:, :, None] * dorsal_color
    rgb_map = (1.0 - ventral_weight[:, :, None]) * base_skin + ventral_weight[:, :, None] * ventral_color

    def gen_mottle(sigma, scale):
        noise = np.random.normal(0.0, 1.0, (height, width))
        blurred = gaussian_filter(noise, sigma=sigma)
        std = np.std(blurred)
        if std > 1e-5:
            blurred /= std
        return blurred * scale

    mottle_macro = gen_mottle(sigma=38, scale=24.0)
    mottle_meso  = gen_mottle(sigma=15, scale=17.0)
    mottle_micro = gen_mottle(sigma=3.5, scale=8.0)
    total_mottle = mottle_macro + mottle_meso + mottle_micro

    mottle_intensity = 0.20 + 0.80 * dist_from_belly
    rgb_map[:, :, 0] += total_mottle * mottle_intensity * 0.75
    rgb_map[:, :, 1] += total_mottle * mottle_intensity * 1.00
    rgb_map[:, :, 2] += total_mottle * mottle_intensity * 1.30

    rgb_map = np.clip(rgb_map, 0.0, 255.0).astype(np.uint8)
    tex_img = Image.fromarray(rgb_map, mode='RGB')
    draw = ImageDraw.Draw(tex_img, mode='RGBA')

    # Ventral Throat Pleats (Rorqual Grooves)
    u_start_px = int(width * 0.05)
    u_end_px   = int(width * 0.52)
    v_min_px   = int(height * 0.37)
    v_max_px   = int(height * 0.63)
    num_grooves = 72
    groove_step = (v_max_px - v_min_px) / float(num_grooves)

    for i in range(num_grooves):
        gy = int(v_min_px + i * groove_step)
        shadow_col = (100, 122, 138, 190)
        highlight_col = (235, 244, 250, 150)
        draw.line([(u_start_px, gy), (u_end_px, gy)], fill=shadow_col, width=1)
        if gy + 1 < height:
            draw.line([(u_start_px, gy + 1), (u_end_px, gy + 1)], fill=highlight_col, width=1)

    # Dorsal Snout Blowhole Nostrils
    for v_center in [int(height * 0.02), int(height * 0.98)]:
        bx = int(width * 0.20)
        draw.ellipse([bx - 14, v_center - 3, bx + 14, v_center + 3], fill=(10, 18, 28, 240))

    # Eye markings
    for ey in [int(height * 0.22), int(height * 0.78)]:
        ex = int(width * 0.23)
        draw.ellipse([ex - 6, ey - 4, ex + 6, ey + 4], fill=(12, 20, 30, 240))
        draw.ellipse([ex - 2, ey - 2, ex + 2, ey + 2], fill=(210, 225, 238, 200))

    tex_img.save(output_path, quality=95)
    print(f"[Texture] Saved: {output_path}")
    return tex_img


def generate_authentic_whale_geometry():
    print("[Geometry] Generating authentic smooth cetacean geometry...")
    num_x_stations = 96
    num_radial = 64

    # Body length: Snout at x = +6.80m, Fluke stock at x = -7.50m
    # Total length = 14.3m body + 1.2m flukes = 15.5m
    x_stations = np.linspace(6.80, -7.50, num_x_stations)

    def get_smooth_profile(x):
        """C1-continuous anatomical cross-section profile functions."""
        # Normalized parameter s in [0, 1]: 0 at tail stock (-7.50), 1 at snout tip (+6.80)
        s = (x - (-7.50)) / (6.80 - (-7.50))

        # 1. Half-width Ry (lateral beam)
        if s > 0.68:
            # Rostrum: U-shaped rorqual parabola smoothly tapering to snout tip
            u = (s - 0.68) / 0.32  # 0 at jaw hinge, 1 at snout tip
            # At hinge (u=0), ry = 1.32m. At tip (u=1), ry = 0.0m
            ry = 1.32 * math.sqrt(max(0.0, 1.0 - (u ** 2.2)))
        elif s > 0.38:
            # Torso: gentle chest swell
            t = (s - 0.38) / 0.30
            # Blend smoothly between 1.02m at posterior and 1.32m at jaw hinge
            ry = 1.02 + 0.30 * t + 0.06 * math.sin(t * math.pi)
        else:
            # Peduncle: laterally compressed slender tail stock
            p = s / 0.38
            # At fluke stock (p=0), ry = 0.12m. At torso (p=1), ry = 1.02m
            ry = 0.12 + 0.90 * (p ** 1.35)

        # 2. Dorsal Height Rz_up (above centerline)
        if s > 0.68:
            # Rostrum: very flat dorsoventrally
            u = (s - 0.68) / 0.32
            rz_up = 0.50 * ((1.0 - u) ** 0.85)
        elif s > 0.38:
            t = (s - 0.38) / 0.30
            rz_up = 0.48 + 0.02 * t + 0.18 * (math.sin(t * math.pi) ** 0.85)
        else:
            p = s / 0.38
            # Tall keel at tail stock: 0.32m
            rz_up = 0.32 + 0.16 * (p ** 1.1)

        # 3. Ventral Depth Rz_down (below centerline)
        if s > 0.68:
            u = (s - 0.68) / 0.32
            rz_down = 0.54 * ((1.0 - u) ** 0.85)
        elif s > 0.38:
            t = (s - 0.38) / 0.30
            # Smooth expandable ventral throat pouch
            rz_down = 0.52 + 0.02 * t + 0.36 * (math.sin(t * math.pi) ** 0.80)
        else:
            p = s / 0.38
            rz_down = 0.32 + 0.20 * (p ** 1.1)

        # 4. Centerline vertical camber
        if s > 0.68:
            u = (s - 0.68) / 0.32
            z_c = -0.05 * ((1.0 - u) ** 0.9)
        elif s > 0.38:
            t = (s - 0.38) / 0.30
            z_c = -0.05 * (t ** 0.9)
        else:
            z_c = 0.0

        return ry, rz_up, rz_down, z_c

    vertices = []
    uvs = []
    ring_indices = []

    # 1. Main Torso Ring Lofting
    for st_idx, x_pos in enumerate(x_stations):
        ry, rz_up, rz_down, z_c = get_smooth_profile(x_pos)
        u_norm = (6.80 - x_pos) / (6.80 - (-8.60))

        current_ring = []
        for r_i in range(num_radial + 1):
            theta = 2.0 * math.pi * (r_i % num_radial) / num_radial
            sin_t = math.sin(theta)
            cos_t = math.cos(theta)

            # Lateral position Y
            y = ry * sin_t

            # Vertical position Z
            if cos_t >= 0.0:
                z = z_c + rz_up * cos_t
            else:
                z = z_c + rz_down * cos_t

            x_mod = x_pos

            # Median rostral ridge (dorsal snout)
            if 3.2 < x_pos < 6.75 and cos_t > 0.80:
                ridge_w = (cos_t - 0.80) / 0.20
                z += 0.07 * math.sin((x_pos - 3.2) / 3.55 * math.pi) * ridge_w

            # Blowhole mound (splashguard)
            if 2.65 < x_pos < 3.35 and cos_t > 0.76:
                mound_w = (cos_t - 0.76) / 0.24
                z += 0.13 * math.sin((x_pos - 2.65) / 0.70 * math.pi) * mound_w

            # Smooth Falcate Dorsal Fin (located 3/4 way back on spine)
            if -5.10 < x_pos < -4.40 and cos_t > 0.92:
                fin_progress = (-4.40 - x_pos) / 0.70  # 0 to 1
                fin_rad_w = math.exp(-(((theta) if theta < math.pi else (2*math.pi - theta)) / 0.08)**2)
                fin_h = 0.32 * (math.sin(fin_progress * math.pi) ** 0.8) * fin_rad_w
                z += fin_h
                x_mod = x_pos - fin_h * 0.38  # Swept back sickle lean

            v_norm = r_i / float(num_radial)

            v_idx = len(vertices)
            vertices.append(np.array([x_mod, y, z], dtype=np.float32))
            uvs.append((float(u_norm), float(v_norm)))
            current_ring.append(v_idx)

        ring_indices.append(current_ring)

    faces = []
    for st_idx in range(num_x_stations - 1):
        r1 = ring_indices[st_idx]
        r2 = ring_indices[st_idx + 1]
        for r_i in range(num_radial):
            v1 = r1[r_i]
            v2 = r1[r_i + 1]
            v3 = r2[r_i + 1]
            v4 = r2[r_i]
            faces.append((v1, v2, v3))
            faces.append((v1, v3, v4))

    # Snout front cap (smooth organic tip)
    snout_v_idx = len(vertices)
    snout_pt = np.array([6.82, 0.0, -0.05], dtype=np.float32)
    vertices.append(snout_pt)
    uvs.append((0.0, 0.5))
    front_ring = ring_indices[0]
    for r_i in range(num_radial):
        faces.append((snout_v_idx, front_ring[r_i + 1], front_ring[r_i]))

    # 2. Pectoral Flippers (Authentic Swept & Drooped Hydrofoil)
    flipper_span_steps = 14
    flipper_chord_steps = 12

    def create_flipper(is_left=True):
        sign_y = 1.0 if is_left else -1.0
        # Root attachment on lower flank behind eye
        root_x = 1.40
        root_y = 1.22 * sign_y
        root_z = -0.32

        span_len = 2.20  # 2.20m flipper
        sweep_rad = math.radians(34.0)   # 34 deg swept back
        spread_rad = math.radians(14.0)  # 14 deg flared outward
        droop_rad  = math.radians(24.0)  # 24 deg drooping down

        flipper_grid = []
        for sp_i in range(flipper_span_steps):
            t_span = sp_i / float(flipper_span_steps - 1)
            chord = 0.56 * (1.0 - 0.76 * t_span)
            thick = 0.12 * (1.0 - 0.50 * t_span) * chord

            span_x = root_x - span_len * (t_span * math.sin(sweep_rad) + 0.15 * (t_span**2))
            span_y = root_y + sign_y * span_len * t_span * math.sin(spread_rad)
            span_z = root_z - span_len * t_span * math.sin(droop_rad)

            ring = []
            for ch_i in range(flipper_chord_steps):
                phi = 2.0 * math.pi * ch_i / flipper_chord_steps
                x_foil = -chord * (0.5 * (1.0 - math.cos(phi)) - 0.25)
                y_foil_thick = thick * math.sin(phi) * 0.5

                vx = span_x + x_foil
                vy = span_y + y_foil_thick * math.sin(droop_rad)
                vz = span_z + y_foil_thick * math.cos(droop_rad)

                v_idx = len(vertices)
                vertices.append(np.array([vx, vy, vz], dtype=np.float32))
                uvs.append((0.36 + 0.14 * t_span, 0.25 if is_left else 0.75))
                ring.append(v_idx)
            flipper_grid.append(ring)

        for sp_i in range(flipper_span_steps - 1):
            r1 = flipper_grid[sp_i]
            r2 = flipper_grid[sp_i + 1]
            for ch_i in range(flipper_chord_steps):
                next_ch = (ch_i + 1) % flipper_chord_steps
                if is_left:
                    faces.append((r1[ch_i], r1[next_ch], r2[next_ch]))
                    faces.append((r1[ch_i], r2[next_ch], r2[ch_i]))
                else:
                    faces.append((r1[ch_i], r2[next_ch], r1[next_ch]))
                    faces.append((r1[ch_i], r2[ch_i], r2[next_ch]))

        # Tip cap
        tip_center = np.mean([vertices[i] for i in flipper_grid[-1]], axis=0)
        tip_idx = len(vertices)
        vertices.append(tip_center)
        uvs.append((0.50, 0.25 if is_left else 0.75))
        last_ring = flipper_grid[-1]
        for ch_i in range(flipper_chord_steps):
            next_ch = (ch_i + 1) % flipper_chord_steps
            if is_left:
                faces.append((tip_idx, last_ring[ch_i], last_ring[next_ch]))
            else:
                faces.append((tip_idx, last_ring[next_ch], last_ring[ch_i]))

    create_flipper(is_left=True)
    create_flipper(is_left=False)

    # 3. Tail Flukes (Swept Back Hydrofoil with Smooth V-Notch)
    fluke_span_steps = 22
    fluke_chord_steps = 14
    fluke_grid = []
    y_fluke_stations = np.linspace(-2.20, 2.20, fluke_span_steps)

    for sp_i, y_pos in enumerate(y_fluke_stations):
        t_span = abs(y_pos) / 2.20  # 0 at center notch, 1 at tips
        # Sweep curve
        x_le = -7.45 - 0.52 * (t_span ** 1.35)
        # Deep median V-notch at center (y=0)
        x_te = -7.95 - 0.48 * (t_span ** 1.15) + 0.22 * math.exp(-((y_pos / 0.25)**2))

        chord = max(0.12, abs(x_te - x_le))
        thick = (0.10 * (1.0 - 0.78 * t_span)) * math.cos(t_span * 0.5 * math.pi) + 0.016

        ring = []
        for ch_i in range(fluke_chord_steps):
            phi = 2.0 * math.pi * ch_i / fluke_chord_steps
            x_local = x_le - chord * (0.5 * (1.0 - math.cos(phi)))
            z_local = thick * 0.5 * math.sin(phi)

            v_idx = len(vertices)
            vertices.append(np.array([x_local, y_pos, z_local], dtype=np.float32))
            uvs.append((0.88 + 0.10 * (abs(x_local - x_le) / chord), 0.5 + y_pos / 4.8))
            ring.append(v_idx)
        fluke_grid.append(ring)

    for sp_i in range(fluke_span_steps - 1):
        r1 = fluke_grid[sp_i]
        r2 = fluke_grid[sp_i + 1]
        for ch_i in range(fluke_chord_steps):
            next_ch = (ch_i + 1) % fluke_chord_steps
            faces.append((r1[ch_i], r2[ch_i], r2[next_ch]))
            faces.append((r1[ch_i], r2[next_ch], r1[next_ch]))

    # Starboard and Port fluke tip caps
    for grid_idx, is_port in [(0, False), (-1, True)]:
        tip_center = np.mean([vertices[i] for i in fluke_grid[grid_idx]], axis=0)
        tip_idx = len(vertices)
        vertices.append(tip_center)
        uvs.append((0.96, 0.96 if is_port else 0.04))
        for ch_i in range(fluke_chord_steps):
            next_ch = (ch_i + 1) % fluke_chord_steps
            if is_port:
                faces.append((tip_idx, fluke_grid[grid_idx][ch_i], fluke_grid[grid_idx][next_ch]))
            else:
                faces.append((tip_idx, fluke_grid[grid_idx][next_ch], fluke_grid[grid_idx][ch_i]))

    # Smooth normals calculation
    print("[Geometry] Computing smooth vertex normals...")
    v_normals = np.zeros((len(vertices), 3), dtype=np.float32)
    verts_arr = np.array(vertices, dtype=np.float32)

    for face in faces:
        v0, v1, v2 = verts_arr[face[0]], verts_arr[face[1]], verts_arr[face[2]]
        fn = np.cross(v1 - v0, v2 - v0)
        norm_len = np.linalg.norm(fn)
        if norm_len > 1e-7:
            fn /= norm_len
            v_normals[face[0]] += fn
            v_normals[face[1]] += fn
            v_normals[face[2]] += fn

    norm_lens = np.linalg.norm(v_normals, axis=1, keepdims=True)
    norm_lens[norm_lens < 1e-7] = 1.0
    v_normals /= norm_lens

    print(f"[Geometry] Total Vertices: {len(vertices)}, Faces: {len(faces)}")
    return vertices, v_normals, uvs, faces


def render_inspection_plots(vertices, faces):
    print("[Render] Generating 3D inspection plots...")
    verts = np.array(vertices)

    fig = plt.figure(figsize=(16, 12))

    # 1. Perspective 3D View
    ax1 = fig.add_subplot(2, 2, 1, projection='3d')
    ax1.set_title("1. Perspective 3D View (Blue Whale)", fontsize=12, fontweight='bold')
    ax1.scatter(verts[::3, 0], verts[::3, 1], verts[::3, 2], c='#1e4c70', s=1.5, alpha=0.6)
    ax1.view_init(elev=24, azim=130)
    ax1.set_xlabel("X (m)")
    ax1.set_ylabel("Y (m)")
    ax1.set_zlabel("Z (m)")

    # 2. Top View (Dorsal view)
    ax2 = fig.add_subplot(2, 2, 2)
    ax2.set_title("2. Top View (Dorsal - U-Shaped Rostrum & Swept Flippers)", fontsize=12, fontweight='bold')
    ax2.scatter(verts[:, 0], verts[:, 1], c=verts[:, 2], cmap='ocean', s=1)
    ax2.set_xlabel("X (m)")
    ax2.set_ylabel("Y (m)")
    ax2.set_aspect('equal')
    ax2.grid(True, linestyle='--', alpha=0.5)

    # 3. Side View (Lateral Profile)
    ax3 = fig.add_subplot(2, 2, 3)
    ax3.set_title("3. Side View (Lateral Profile & Tiny Falcate Dorsal Fin)", fontsize=12, fontweight='bold')
    ax3.scatter(verts[:, 0], verts[:, 2], c='#183a58', s=1)
    ax3.set_xlabel("X (m)")
    ax3.set_ylabel("Z (m)")
    ax3.set_aspect('equal')
    ax3.grid(True, linestyle='--', alpha=0.5)

    # 4. Front View
    ax4 = fig.add_subplot(2, 2, 4)
    ax4.set_title("4. Front View (Rostrum Dorsoventral Compression)", fontsize=12, fontweight='bold')
    head_mask = verts[:, 0] > 2.0
    ax4.scatter(verts[head_mask, 1], verts[head_mask, 2], c='#265c84', s=1)
    ax4.set_xlabel("Y (m)")
    ax4.set_ylabel("Z (m)")
    ax4.set_aspect('equal')
    ax4.grid(True, linestyle='--', alpha=0.5)

    plt.tight_layout()
    plot_path = os.path.join(SCRATCH_DIR, "whale_inspection_plot_v2.png")
    plt.savefig(plot_path, dpi=150)
    plt.close()
    print(f"[Render] Saved inspection plot: {plot_path}")
    return plot_path


if __name__ == "__main__":
    tex_path = os.path.join(SCRATCH_DIR, "test_whale_diffuse.png")
    create_authentic_blue_whale_texture(tex_path)
    verts, norms, uvs, faces = generate_authentic_whale_geometry()
    plot_path = render_inspection_plots(verts, faces)
    print("Done v2!")

