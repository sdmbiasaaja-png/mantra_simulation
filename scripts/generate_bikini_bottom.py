#!/usr/bin/env python3
"""
Bikini Bottom Seabed Asset Generator for BlueROV2 Simulation
Generates 3D models and textures for:
1. SpongeBob's Pineapple House
2. Squidward's Moai (Easter Island) House
3. Patrick Star's Rock House
"""

import os
import math
import numpy as np
from PIL import Image, ImageDraw

WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MODELS_DIR = os.path.join(WS_DIR, "src", "bluerov2_gz", "models")


def ensure_dir(path):
    os.makedirs(path, exist_ok=True)


# =============================================================================
# 1. GENERATE TEXTURES
# =============================================================================

def generate_pineapple_texture(output_path):
    """Generate high-res 1024x1024 pineapple texture with diamond criss-cross and tropical details."""
    w, h = 1024, 1024
    img = Image.new("RGB", (w, h), color=(235, 120, 20))
    draw = ImageDraw.Draw(img)

    # Base gradient / warm shading
    for y in range(h):
        factor = 0.85 + 0.3 * math.sin(y / h * math.pi)
        r = int(min(255, 240 * factor))
        g = int(min(255, 125 * factor))
        b = int(min(255, 20 * factor))
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Diamond criss-cross pattern
    grid_size = 64
    for x in range(-w, 2 * w, grid_size):
        # Diagonal /
        draw.line([(x, 0), (x + h, h)], fill=(180, 75, 10), width=4)
        # Diagonal \
        draw.line([(x, 0), (x - h, h)], fill=(180, 75, 10), width=4)

    # Pineapple center nodes (little brown dots in each diamond center)
    for x in range(0, w, grid_size):
        for y in range(0, h, grid_size):
            cx = (x + grid_size // 2) % w
            cy = (y + grid_size // 2) % h
            draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(150, 60, 5))

    img.save(output_path)
    print(f"✅ Generated Pineapple Texture: {output_path}")


def generate_moai_texture(output_path):
    """Generate 1024x1024 weathered slate-blue stone texture for Squidward's Moai house."""
    w, h = 1024, 1024
    # Oceanic deep slate-cyan
    img = Image.new("RGB", (w, h), color=(55, 95, 115))
    draw = ImageDraw.Draw(img)

    # Subtle stone texture noise
    np.random.seed(42)
    noise = np.random.randint(-15, 15, (h, w, 3), dtype=np.int16)
    base = np.full((h, w, 3), [55, 95, 115], dtype=np.int16)
    blended = np.clip(base + noise, 0, 255).astype(np.uint8)
    img = Image.fromarray(blended)
    draw = ImageDraw.Draw(img)

    # Weathered horizontal stone layers
    for y in range(0, h, 32):
        shade = 45 + (y % 64) // 4
        draw.line([(0, y), (w, y)], fill=(shade, shade + 30, shade + 45), width=2)

    img.save(output_path)
    print(f"✅ Generated Moai Stone Texture: {output_path}")


def generate_rock_texture(output_path):
    """Generate 512x512 reddish-brown rock texture for Patrick's house."""
    w, h = 512, 512
    np.random.seed(99)
    noise = np.random.randint(-20, 20, (h, w, 3), dtype=np.int16)
    base = np.full((h, w, 3), [135, 75, 50], dtype=np.int16)
    blended = np.clip(base + noise, 0, 255).astype(np.uint8)
    img = Image.fromarray(blended)
    img.save(output_path)
    print(f"✅ Generated Patrick Rock Texture: {output_path}")


# =============================================================================
# 2. WRITE WAVEFRONT OBJ / MTL FILES
# =============================================================================

def write_wavefront_obj(filepath, vertices, normals, uvs, faces, mtl_name=None, mtl_filename=None):
    with open(filepath, "w") as f:
        f.write("# Generated Bikini Bottom 3D Mesh\n")
        if mtl_filename:
            f.write(f"mtllib {mtl_filename}\n")
        elif mtl_name:
            f.write(f"mtllib {mtl_name}.mtl\n")
        if mtl_name:
            f.write(f"usemtl {mtl_name}\n")
        for v in vertices:
            f.write(f"v {v[0]:.4f} {v[1]:.4f} {v[2]:.4f}\n")
        for vt in uvs:
            f.write(f"vt {vt[0]:.4f} {vt[1]:.4f}\n")
        for vn in normals:
            f.write(f"vn {vn[0]:.4f} {vn[1]:.4f} {vn[2]:.4f}\n")
        for face in faces:
            # 1-indexed (v/vt/vn)
            f.write("f " + " ".join([f"{idx[0]}/{idx[1]}/{idx[2]}" for idx in face]) + "\n")


def write_mtl(filepath, mtl_name, texture_rel_path, diffuse_color=(0.8, 0.8, 0.8)):
    with open(filepath, "w") as f:
        f.write(f"newmtl {mtl_name}\n")
        f.write(f"Kd {diffuse_color[0]:.3f} {diffuse_color[1]:.3f} {diffuse_color[2]:.3f}\n")
        f.write("Ka 0.2 0.2 0.2\n")
        f.write("Ks 0.1 0.1 0.1\n")
        f.write("Ns 10.0\n")
        f.write(f"map_Kd {texture_rel_path}\n")


# =============================================================================
# 3. MESH GEOMETRIES
# =============================================================================

def create_pineapple_mesh():
    """Create a detailed Pineapple house mesh with barrel body and crown leaves."""
    vertices = []
    normals = []
    uvs = []
    faces = []

    # 1. Pineapple Barrel Body
    z_slices = 20
    circ_pts = 24
    height = 3.6
    r_base = 1.35

    base_idx = len(vertices)
    for iz in range(z_slices + 1):
        s = iz / z_slices
        z = s * height
        # Barrel curvature profile: bulge in center
        r = r_base * (1.0 + 0.22 * math.sin(s * math.pi))
        if s > 0.85:
            # taper at top
            r *= 1.0 - 0.45 * (s - 0.85) / 0.15
        elif s < 0.1:
            # slight taper at base
            r *= 0.90 + 0.10 * (s / 0.1)

        v_coord = s
        for ic in range(circ_pts + 1):
            theta = 2.0 * math.pi * (ic / circ_pts)
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            u_coord = ic / circ_pts

            vertices.append((x, y, z))
            # Normal: radially outward + slight z tilt
            nx = math.cos(theta)
            ny = math.sin(theta)
            nz = -0.2 * math.cos(s * math.pi)
            nl = math.hypot(nx, math.hypot(ny, nz))
            normals.append((nx / nl, ny / nl, nz / nl))
            uvs.append((u_coord * 3.0, v_coord * 3.0))

    stride = circ_pts + 1
    for iz in range(z_slices):
        for ic in range(circ_pts):
            p1 = base_idx + iz * stride + ic + 1
            p2 = base_idx + iz * stride + (ic + 1) + 1
            p3 = base_idx + (iz + 1) * stride + (ic + 1) + 1
            p4 = base_idx + (iz + 1) * stride + ic + 1
            faces.append([(p1, p1, p1), (p2, p2, p2), (p3, p3, p3)])
            faces.append([(p1, p1, p1), (p3, p3, p3), (p4, p4, p4)])

    # Bottom Cap
    v_bot_center = len(vertices) + 1
    vertices.append((0.0, 0.0, 0.0))
    normals.append((0.0, 0.0, -1.0))
    uvs.append((0.5, 0.5))
    for ic in range(circ_pts):
        p1 = base_idx + ic + 1
        p2 = base_idx + (ic + 1) + 1
        faces.append([(v_bot_center, v_bot_center, v_bot_center), (p2, p2, p2), (p1, p1, p1)])

    # 2. Crown Leaves (16 curved tropical leaves at top z = 3.5m)
    leaf_count = 14
    for il in range(leaf_count):
        angle = 2.0 * math.pi * (il / leaf_count)
        # Alternate between tall inner leaves and wide outer leaves
        is_inner = (il % 2 == 0)
        reach = 0.85 if is_inner else 1.35
        leaf_h = 1.45 if is_inner else 1.05
        curve_out = 0.55 if not is_inner else 0.25

        # Leaf base at top of pineapple
        z0 = height - 0.15
        r0 = 0.45

        # 4 vertices per leaf: base_left, base_right, mid, tip
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        perp_x = -sin_a * 0.18
        perp_y = cos_a * 0.18

        v1 = (r0 * cos_a + perp_x, r0 * sin_a + perp_y, z0)
        v2 = (r0 * cos_a - perp_x, r0 * sin_a - perp_y, z0)
        v3 = ((r0 + curve_out * 0.6) * cos_a, (r0 + curve_out * 0.6) * sin_a, z0 + leaf_h * 0.6)
        v4 = ((r0 + reach) * cos_a, (r0 + reach) * sin_a, z0 + leaf_h)

        idx = len(vertices) + 1
        vertices.extend([v1, v2, v3, v4])
        # Green leaf normals roughly upward-outward
        normals.extend([(cos_a, sin_a, 0.5)] * 4)
        uvs.extend([(0.1, 0.1), (0.2, 0.1), (0.15, 0.5), (0.15, 0.9)])

        # Two triangles for leaf
        faces.append([(idx, idx, idx), (idx + 1, idx + 1, idx + 1), (idx + 2, idx + 2, idx + 2)])
        faces.append([(idx, idx, idx), (idx + 2, idx + 2, idx + 2), (idx + 3, idx + 3, idx + 3)])
        # Double sided
        faces.append([(idx + 2, idx + 2, idx + 2), (idx + 1, idx + 1, idx + 1), (idx, idx, idx)])
        faces.append([(idx + 3, idx + 3, idx + 3), (idx + 2, idx + 2, idx + 2), (idx, idx, idx)])

    return vertices, normals, uvs, faces


def create_moai_mesh():
    """Create Squidward's Easter Island Moai head house mesh."""
    vertices = []
    normals = []
    uvs = []
    faces = []

    # Octagonal Head column with characteristic profile
    # z: 0.0 (base) to 4.2 (top of head)
    # y: front-to-back, x: left-to-right
    z_levels = [
        (0.00, 0.95, 1.05),  # base
        (0.90, 0.92, 1.00),  # lower jaw
        (1.50, 0.90, 0.98),  # mouth level
        (2.30, 0.88, 0.95),  # eyes / cheeks
        (3.00, 0.96, 1.10),  # brow ridge (protruding forward)
        (3.70, 0.85, 0.90),  # forehead
        (4.20, 0.78, 0.82),  # flat top
    ]

    circ_pts = 16
    base_idx = len(vertices)

    for iz, (z, rx, ry) in enumerate(z_levels):
        for ic in range(circ_pts + 1):
            theta = 2.0 * math.pi * (ic / circ_pts)
            x = rx * math.sin(theta)
            y = -ry * math.cos(theta)  # front is -Y
            # Add brow overhang on front (-Y)
            if iz == 4 and y < 0:
                y *= 1.25

            vertices.append((x, y, z))
            nx = math.sin(theta)
            ny = -math.cos(theta)
            normals.append((nx, ny, 0.1))
            uvs.append((ic / circ_pts, iz / (len(z_levels) - 1)))

    stride = circ_pts + 1
    for iz in range(len(z_levels) - 1):
        for ic in range(circ_pts):
            p1 = base_idx + iz * stride + ic + 1
            p2 = base_idx + iz * stride + (ic + 1) + 1
            p3 = base_idx + (iz + 1) * stride + (ic + 1) + 1
            p4 = base_idx + (iz + 1) * stride + ic + 1
            faces.append([(p1, p1, p1), (p2, p2, p2), (p3, p3, p3)])
            faces.append([(p1, p1, p1), (p3, p3, p3), (p4, p4, p4)])

    # Top Cap
    v_top = len(vertices) + 1
    vertices.append((0.0, 0.0, 4.20))
    normals.append((0.0, 0.0, 1.0))
    uvs.append((0.5, 0.5))
    top_row = base_idx + (len(z_levels) - 1) * stride
    for ic in range(circ_pts):
        p1 = top_row + ic + 1
        p2 = top_row + (ic + 1) + 1
        faces.append([(v_top, v_top, v_top), (p1, p1, p1), (p2, p2, p2)])

    # Add Prominent Nose (protruding forward at front -Y)
    # Nose from z = 1.4 to 2.8, y = -1.0 to -1.45, x = -0.2 to 0.2
    n_idx = len(vertices) + 1
    nose_verts = [
        (-0.18, -0.92, 2.70), (0.18, -0.92, 2.70),
        (-0.22, -1.38, 1.40), (0.22, -1.38, 1.40),
        (-0.20, -1.42, 1.30), (0.20, -1.42, 1.30)
    ]
    for nv in nose_verts:
        vertices.append(nv)
        normals.append((0.0, -1.0, 0.1))
        uvs.append((0.5, 0.5))

    faces.append([(n_idx, n_idx, n_idx), (n_idx + 1, n_idx + 1, n_idx + 1), (n_idx + 3, n_idx + 3, n_idx + 3)])
    faces.append([(n_idx, n_idx, n_idx), (n_idx + 3, n_idx + 3, n_idx + 3), (n_idx + 2, n_idx + 2, n_idx + 2)])
    faces.append([(n_idx + 2, n_idx + 2, n_idx + 2), (n_idx + 3, n_idx + 3, n_idx + 3), (n_idx + 5, n_idx + 5, n_idx + 5)])
    faces.append([(n_idx + 2, n_idx + 2, n_idx + 2), (n_idx + 5, n_idx + 5, n_idx + 5), (n_idx + 4, n_idx + 4, n_idx + 4)])

    return vertices, normals, uvs, faces


def create_patrick_rock_mesh():
    """Create Patrick's Rock House mesh with weather vane on top."""
    vertices = []
    normals = []
    uvs = []
    faces = []

    # Hemispherical dome
    z_slices = 12
    circ_pts = 18
    r_dome = 1.45
    h_dome = 1.25

    base_idx = len(vertices)
    for iz in range(z_slices + 1):
        phi = (math.pi / 2.0) * (iz / z_slices)  # 0 at base, pi/2 at top
        z = h_dome * math.sin(phi)
        r = r_dome * math.cos(phi)

        for ic in range(circ_pts + 1):
            theta = 2.0 * math.pi * (ic / circ_pts)
            # Organic rock ripple
            noise_r = 1.0 + 0.04 * math.sin(3.0 * theta) * math.cos(2.0 * phi)
            x = r * noise_r * math.cos(theta)
            y = r * noise_r * math.sin(theta)

            vertices.append((x, y, z))
            nx = math.cos(phi) * math.cos(theta)
            ny = math.cos(phi) * math.sin(theta)
            nz = math.sin(phi)
            normals.append((nx, ny, nz))
            uvs.append((ic / circ_pts, iz / z_slices))

    stride = circ_pts + 1
    for iz in range(z_slices):
        for ic in range(circ_pts):
            p1 = base_idx + iz * stride + ic + 1
            p2 = base_idx + iz * stride + (ic + 1) + 1
            p3 = base_idx + (iz + 1) * stride + (ic + 1) + 1
            p4 = base_idx + (iz + 1) * stride + ic + 1
            faces.append([(p1, p1, p1), (p2, p2, p2), (p3, p3, p3)])
            faces.append([(p1, p1, p1), (p3, p3, p3), (p4, p4, p4)])

    # Weather vane pole & arrow on top
    v_pole_idx = len(vertices) + 1
    # Vertical pole
    vertices.extend([
        (-0.02, 0.0, h_dome), (0.02, 0.0, h_dome),
        (-0.02, 0.0, h_dome + 0.55), (0.02, 0.0, h_dome + 0.55)
    ])
    normals.extend([(0, 1, 0)] * 4)
    uvs.extend([(0, 0), (1, 0), (0, 1), (1, 1)])
    faces.append([(v_pole_idx, v_pole_idx, v_pole_idx), (v_pole_idx + 1, v_pole_idx + 1, v_pole_idx + 1), (v_pole_idx + 3, v_pole_idx + 3, v_pole_idx + 3)])
    faces.append([(v_pole_idx, v_pole_idx, v_pole_idx), (v_pole_idx + 3, v_pole_idx + 3, v_pole_idx + 3), (v_pole_idx + 2, v_pole_idx + 2, v_pole_idx + 2)])

    # Arrow vane pointing sideways at top
    v_arrow_idx = len(vertices) + 1
    z_top = h_dome + 0.55
    vertices.extend([
        (-0.25, 0.0, z_top + 0.04), (0.15, 0.0, z_top + 0.04),
        (-0.25, 0.0, z_top - 0.04), (0.15, 0.0, z_top - 0.04),
        (0.35, 0.0, z_top)  # arrowhead tip
    ])
    normals.extend([(0, 1, 0)] * 5)
    uvs.extend([(0, 0), (1, 0), (0, 1), (1, 1), (1, 0.5)])
    faces.append([(v_arrow_idx, v_arrow_idx, v_arrow_idx), (v_arrow_idx + 1, v_arrow_idx + 1, v_arrow_idx + 1), (v_arrow_idx + 3, v_arrow_idx + 3, v_arrow_idx + 3)])
    faces.append([(v_arrow_idx, v_arrow_idx, v_arrow_idx), (v_arrow_idx + 3, v_arrow_idx + 3, v_arrow_idx + 3), (v_arrow_idx + 2, v_arrow_idx + 2, v_arrow_idx + 2)])
    # Arrow tip triangle
    faces.append([(v_arrow_idx + 1, v_arrow_idx + 1, v_arrow_idx + 1), (v_arrow_idx + 4, v_arrow_idx + 4, v_arrow_idx + 4), (v_arrow_idx + 3, v_arrow_idx + 3, v_arrow_idx + 3)])

    return vertices, normals, uvs, faces


# =============================================================================
# 4. EXPORT ALL MODELS & GENERATE SDF/CONFIG
# =============================================================================

def build_spongebob_pineapple():
    m_dir = os.path.join(MODELS_DIR, "spongebob_pineapple_house")
    ensure_dir(os.path.join(m_dir, "meshes"))
    ensure_dir(os.path.join(m_dir, "materials", "textures"))

    tex_path = os.path.join(m_dir, "materials", "textures", "pineapple_albedo.png")
    generate_pineapple_texture(tex_path)

    v, n, u, f = create_pineapple_mesh()
    obj_path = os.path.join(m_dir, "meshes", "pineapple.obj")
    mtl_path = os.path.join(m_dir, "meshes", "pineapple.mtl")
    write_mtl(mtl_path, "pineapple_mat", "../materials/textures/pineapple_albedo.png", (0.95, 0.55, 0.1))
    write_wavefront_obj(obj_path, v, n, u, f, "pineapple_mat", "pineapple.mtl")

    # model.config
    with open(os.path.join(m_dir, "model.config"), "w") as f_cfg:
        f_cfg.write("""<?xml version="1.0"?>
<model>
  <name>spongebob_pineapple_house</name>
  <version>1.0</version>
  <sdf version="1.6">model.sdf</sdf>
  <author><name>MANTRA ROV System Team</name></author>
  <description>SpongeBob's Iconic Pineapple House on the Seabed.</description>
</model>
""")

    # model.sdf
    with open(os.path.join(m_dir, "model.sdf"), "w") as f_sdf:
        f_sdf.write("""<?xml version="1.0" ?>
<sdf version="1.6">
  <model name="spongebob_pineapple_house">
    <static>true</static>
    <pose>0 0 0 0 0 0</pose>
    <link name="pineapple_link">
      <collision name="pineapple_collision">
        <geometry>
          <cylinder>
            <radius>1.45</radius>
            <length>3.8</length>
          </cylinder>
        </geometry>
        <pose>0 0 1.9 0 0 0</pose>
      </collision>
      <visual name="pineapple_visual">
        <geometry>
          <mesh>
            <uri>model://spongebob_pineapple_house/meshes/pineapple.obj</uri>
            <scale>1.0 1.0 1.0</scale>
          </mesh>
        </geometry>
        <material>
          <ambient>0.95 0.55 0.10 1.0</ambient>
          <diffuse>0.95 0.55 0.10 1.0</diffuse>
          <pbr>
            <metal>
              <albedo_map>model://spongebob_pineapple_house/materials/textures/pineapple_albedo.png</albedo_map>
              <roughness>0.6</roughness>
              <metalness>0.1</metalness>
            </metal>
          </pbr>
        </material>
      </visual>
      <!-- Door Visual Highlight -->
      <visual name="door_visual">
        <pose>0.0 -1.36 0.85 0 0 0</pose>
        <geometry>
          <box><size>0.65 0.15 1.45</size></box>
        </geometry>
        <material>
          <ambient>0.35 0.22 0.15 1.0</ambient>
          <diffuse>0.45 0.28 0.18 1.0</diffuse>
        </material>
      </visual>
      <!-- Porthole Window 1 (Top Right) -->
      <visual name="window_top_visual">
        <pose>0.75 -1.05 2.50 0 0.45 -0.65</pose>
        <geometry>
          <cylinder><radius>0.26</radius><length>0.12</length></cylinder>
        </geometry>
        <material>
          <ambient>0.2 0.5 0.8 1.0</ambient>
          <diffuse>0.3 0.6 0.95 1.0</diffuse>
        </material>
      </visual>
      <!-- Porthole Window 2 (Bottom Left) -->
      <visual name="window_bot_visual">
        <pose>-0.75 -1.05 1.30 0 -0.45 0.65</pose>
        <geometry>
          <cylinder><radius>0.26</radius><length>0.12</length></cylinder>
        </geometry>
        <material>
          <ambient>0.2 0.5 0.8 1.0</ambient>
          <diffuse>0.3 0.6 0.95 1.0</diffuse>
        </material>
      </visual>
      <!-- Metal Chimney -->
      <visual name="chimney_visual">
        <pose>1.05 0.35 3.50 0 0.25 0</pose>
        <geometry>
          <cylinder><radius>0.14</radius><length>1.20</length></cylinder>
        </geometry>
        <material>
          <ambient>0.35 0.38 0.42 1.0</ambient>
          <diffuse>0.45 0.48 0.52 1.0</diffuse>
        </material>
      </visual>
    </link>
  </model>
</sdf>
""")
    print("✅ Created spongebob_pineapple_house model.")


def build_squidward_moai():
    m_dir = os.path.join(MODELS_DIR, "squidward_moai_house")
    ensure_dir(os.path.join(m_dir, "meshes"))
    ensure_dir(os.path.join(m_dir, "materials", "textures"))

    tex_path = os.path.join(m_dir, "materials", "textures", "moai_albedo.png")
    generate_moai_texture(tex_path)

    v, n, u, f = create_moai_mesh()
    obj_path = os.path.join(m_dir, "meshes", "moai.obj")
    mtl_path = os.path.join(m_dir, "meshes", "moai.mtl")
    write_mtl(mtl_path, "moai_mat", "../materials/textures/moai_albedo.png", (0.35, 0.55, 0.65))
    write_wavefront_obj(obj_path, v, n, u, f, "moai_mat", "moai.mtl")

    # model.config
    with open(os.path.join(m_dir, "model.config"), "w") as f_cfg:
        f_cfg.write("""<?xml version="1.0"?>
<model>
  <name>squidward_moai_house</name>
  <version>1.0</version>
  <sdf version="1.6">model.sdf</sdf>
  <author><name>MANTRA ROV System Team</name></author>
  <description>Squidward's Iconic Easter Island Moai Head House on the Seabed.</description>
</model>
""")

    # model.sdf
    with open(os.path.join(m_dir, "model.sdf"), "w") as f_sdf:
        f_sdf.write("""<?xml version="1.0" ?>
<sdf version="1.6">
  <model name="squidward_moai_house">
    <static>true</static>
    <pose>0 0 0 0 0 0</pose>
    <link name="moai_link">
      <collision name="moai_collision">
        <geometry>
          <box><size>1.9 2.0 4.2</size></box>
        </geometry>
        <pose>0 0 2.1 0 0 0</pose>
      </collision>
      <visual name="moai_visual">
        <geometry>
          <mesh>
            <uri>model://squidward_moai_house/meshes/moai.obj</uri>
            <scale>1.0 1.0 1.0</scale>
          </mesh>
        </geometry>
        <material>
          <ambient>0.35 0.55 0.65 1.0</ambient>
          <diffuse>0.35 0.55 0.65 1.0</diffuse>
          <pbr>
            <metal>
              <albedo_map>model://squidward_moai_house/materials/textures/moai_albedo.png</albedo_map>
              <roughness>0.8</roughness>
              <metalness>0.05</metalness>
            </metal>
          </pbr>
        </material>
      </visual>
      <!-- Eyes / Windows (Left and Right) -->
      <visual name="left_eye_visual">
        <pose>-0.45 -0.92 2.45 1.5708 0 0</pose>
        <geometry>
          <cylinder><radius>0.24</radius><length>0.10</length></cylinder>
        </geometry>
        <material>
          <ambient>0.25 0.55 0.75 1.0</ambient>
          <diffuse>0.35 0.65 0.85 1.0</diffuse>
        </material>
      </visual>
      <visual name="right_eye_visual">
        <pose>0.45 -0.92 2.45 1.5708 0 0</pose>
        <geometry>
          <cylinder><radius>0.24</radius><length>0.10</length></cylinder>
        </geometry>
        <material>
          <ambient>0.25 0.55 0.75 1.0</ambient>
          <diffuse>0.35 0.65 0.85 1.0</diffuse>
        </material>
      </visual>
      <!-- Door (Mouth Entryway) -->
      <visual name="mouth_door_visual">
        <pose>0.0 -0.98 0.75 0 0 0</pose>
        <geometry>
          <box><size>0.62 0.16 1.35</size></box>
        </geometry>
        <material>
          <ambient>0.32 0.20 0.14 1.0</ambient>
          <diffuse>0.42 0.26 0.18 1.0</diffuse>
        </material>
      </visual>
    </link>
  </model>
</sdf>
""")
    print("✅ Created squidward_moai_house model.")


def build_patrick_rock():
    m_dir = os.path.join(MODELS_DIR, "patrick_rock_house")
    ensure_dir(os.path.join(m_dir, "meshes"))
    ensure_dir(os.path.join(m_dir, "materials", "textures"))

    tex_path = os.path.join(m_dir, "materials", "textures", "rock_albedo.png")
    generate_rock_texture(tex_path)

    v, n, u, f = create_patrick_rock_mesh()
    obj_path = os.path.join(m_dir, "meshes", "rock.obj")
    mtl_path = os.path.join(m_dir, "meshes", "rock.mtl")
    write_mtl(mtl_path, "rock_mat", "../materials/textures/rock_albedo.png", (0.55, 0.30, 0.20))
    write_wavefront_obj(obj_path, v, n, u, f, "rock_mat", "rock.mtl")

    # model.config
    with open(os.path.join(m_dir, "model.config"), "w") as f_cfg:
        f_cfg.write("""<?xml version="1.0"?>
<model>
  <name>patrick_rock_house</name>
  <version>1.0</version>
  <sdf version="1.6">model.sdf</sdf>
  <author><name>MANTRA ROV System Team</name></author>
  <description>Patrick Star's Iconic Brown Rock House with Weather Vane on the Seabed.</description>
</model>
""")

    # model.sdf
    with open(os.path.join(m_dir, "model.sdf"), "w") as f_sdf:
        f_sdf.write("""<?xml version="1.0" ?>
<sdf version="1.6">
  <model name="patrick_rock_house">
    <static>true</static>
    <pose>0 0 0 0 0 0</pose>
    <link name="rock_link">
      <collision name="rock_collision">
        <geometry>
          <sphere><radius>1.45</radius></sphere>
        </geometry>
        <pose>0 0 0.65 0 0 0</pose>
      </collision>
      <visual name="rock_visual">
        <geometry>
          <mesh>
            <uri>model://patrick_rock_house/meshes/rock.obj</uri>
            <scale>1.0 1.0 1.0</scale>
          </mesh>
        </geometry>
        <material>
          <ambient>0.55 0.30 0.20 1.0</ambient>
          <diffuse>0.55 0.30 0.20 1.0</diffuse>
          <pbr>
            <metal>
              <albedo_map>model://patrick_rock_house/materials/textures/rock_albedo.png</albedo_map>
              <roughness>0.9</roughness>
              <metalness>0.05</metalness>
            </metal>
          </pbr>
        </material>
      </visual>
      <!-- Yellow Weather Vane Arrow -->
      <visual name="vane_arrow_visual">
        <pose>0.05 0.0 1.80 0 0 0</pose>
        <geometry>
          <box><size>0.48 0.04 0.09</size></box>
        </geometry>
        <material>
          <ambient>0.95 0.85 0.10 1.0</ambient>
          <diffuse>0.98 0.88 0.15 1.0</diffuse>
        </material>
      </visual>
    </link>
  </model>
</sdf>
""")
    print("✅ Created patrick_rock_house model.")


if __name__ == "__main__":
    build_spongebob_pineapple()
    build_squidward_moai()
    build_patrick_rock()
    print("🎉 All 3 Bikini Bottom Houses Successfully Generated!")
