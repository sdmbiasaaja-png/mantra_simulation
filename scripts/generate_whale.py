#!/usr/bin/env python3
"""
Generate a 3D Giant Blue Whale (Balaenoptera musculus) model for Gazebo Harmonic.
Features:
- Anatomically accurate cetacean geometry (11m length, streamlined body, broad rostrum,
  pectoral flippers, dorsal fin, caudal peduncle, and wide horizontal tail fluke).
- Smooth vertex normals and cylindrical/box UV mapping.
- Procedural oceanic mottled slate-blue texture with ventral throat groove shading.
- Gazebo model.sdf and model.config.
"""

import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

def create_whale_texture(output_path, width=1024, height=512):
    """Generate oceanic slate-blue mottled skin with ventral grooves."""
    img = Image.new('RGB', (width, height), color=(32, 54, 76))
    draw = ImageDraw.Draw(img)

    # Base oceanic gradient: darker dorsal (top), lighter ventral (bottom)
    for y in range(height):
        # Top 60% is dorsal/sides, bottom 40% is ventral
        factor = y / float(height)
        r = int(24 + 40 * factor)
        g = int(45 + 55 * factor)
        b = int(70 + 65 * factor)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Add mottled skin texture noise
    np_img = np.array(img, dtype=np.float32)
    noise = np.random.normal(0, 12, (height, width, 3))
    # Filter noise for soft aquatic mottling
    noise_img = Image.fromarray(np.clip(noise + 128, 0, 255).astype(np.uint8))
    noise_img = noise_img.filter(ImageFilter.GaussianBlur(radius=3))
    noise_filtered = (np.array(noise_img, dtype=np.float32) - 128.0) * 0.8
    np_img = np.clip(np_img + noise_filtered, 0, 255).astype(np.uint8)
    img = Image.fromarray(np_img)
    draw = ImageDraw.Draw(img)

    # Ventral throat pleats (grooves) on the bottom half
    ventral_start_y = int(height * 0.55)
    for y in range(ventral_start_y, height, 8):
        # Parallel grooves with subtle shading
        draw.line([(int(width * 0.2), y), (int(width * 0.8), y)], fill=(20, 35, 50, 180), width=2)
        draw.line([(int(width * 0.2), y+1), (int(width * 0.8), y+1)], fill=(90, 125, 155, 120), width=1)

    # Eye spots
    draw.ellipse([int(width * 0.72), int(height * 0.38), int(width * 0.74), int(height * 0.42)], fill=(15, 20, 28))
    draw.ellipse([int(width * 0.725), int(height * 0.39), int(width * 0.735), int(height * 0.40)], fill=(40, 60, 80))

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    img.save(output_path)
    print(f"Saved whale texture: {output_path}")


def generate_whale_mesh(output_obj_path):
    """Generate 3D OBJ mesh for giant blue whale."""
    # Whale spans from x = +5.2m (snout/head) to x = -5.8m (fluke tip)
    # Total length ~ 11.0m.
    # Longitudinal rings along X axis
    x_stations = [
        # (x, rx, rz_up, rz_down, is_head/type)
        ( 5.20, 0.08, 0.05, 0.05),  # Rostrum tip
        ( 4.80, 0.65, 0.35, 0.30),  # Anterior rostrum
        ( 4.20, 1.25, 0.65, 0.55),  # Mid rostrum
        ( 3.40, 1.65, 0.90, 0.85),  # Posterior rostrum / blowhole ridge
        ( 2.40, 1.85, 1.15, 1.25),  # Head-body junction / jaw hinge
        ( 1.20, 1.95, 1.25, 1.45),  # Pectoral arch / max girth
        ( 0.00, 1.85, 1.20, 1.35),  # Mid torso
        (-1.20, 1.60, 1.10, 1.15),  # Posterior torso
        (-2.40, 1.25, 0.95, 0.90),  # Dorsal fin region
        (-3.40, 0.85, 0.75, 0.65),  # Anterior peduncle
        (-4.20, 0.50, 0.55, 0.45),  # Posterior peduncle
        (-4.80, 0.28, 0.35, 0.25),  # Tail stock insertion
        (-5.05, 0.15, 0.12, 0.10),  # Fluke base
    ]

    num_radial = 32
    vertices = []
    normals = []
    uvs = []
    faces = []

    # 1. Main Torso Lofting
    ring_start_indices = []
    for ring_idx, (x_pos, rx, rz_up, rz_down) in enumerate(x_stations):
        start_v = len(vertices) + 1
        ring_start_indices.append(start_v)

        u = (5.20 - x_pos) / 10.25  # Longitudinal UV [0, 1]

        for r_i in range(num_radial):
            theta = 2.0 * math.pi * r_i / num_radial
            sin_t = math.sin(theta)
            cos_t = math.cos(theta)

            # Lateral span (Y axis)
            y = rx * sin_t

            # Vertical span (Z axis): asymmetric dorsal vs ventral
            if cos_t >= 0:
                z = rz_up * cos_t
            else:
                z = rz_down * cos_t

            # Add dorsal fin prominence at station x = -2.4m on dorsal peak (theta ~ 0)
            if abs(x_pos - (-2.40)) < 0.5 and abs(sin_t) < 0.15 and cos_t > 0.85:
                fin_factor = (1.0 - abs(sin_t) / 0.15) * (1.0 - abs(x_pos - (-2.40)) / 0.5)
                z += 0.42 * fin_factor

            # Normal vector
            nx = 0.0
            ny = sin_t
            nz = cos_t
            mag = math.hypot(math.hypot(nx, ny), nz) or 1.0

            v_coord = (math.atan2(sin_t, cos_t) / (2.0 * math.pi)) + 0.5

            vertices.append((x_pos, y, z))
            normals.append((nx / mag, ny / mag, nz / mag))
            uvs.append((u, v_coord))

    # Connect rings with quads
    for ring_idx in range(len(x_stations) - 1):
        r1 = ring_start_indices[ring_idx]
        r2 = ring_start_indices[ring_idx + 1]
        for r_i in range(num_radial):
            next_i = (r_i + 1) % num_radial
            v1 = r1 + r_i
            v2 = r1 + next_i
            v3 = r2 + next_i
            v4 = r2 + r_i
            faces.append((v1, v2, v3, v4))

    # Cap head tip
    head_tip_v = len(vertices) + 1
    vertices.append((5.25, 0.0, 0.0))
    normals.append((1.0, 0.0, 0.0))
    uvs.append((0.0, 0.5))
    r_front = ring_start_indices[0]
    for r_i in range(num_radial):
        next_i = (r_i + 1) % num_radial
        faces.append((head_tip_v, r_front + next_i, r_front + r_i, head_tip_v))

    # 2. Add Horizontal Tail Flukes
    # Broad aerodynamic cetacean flukes spanning laterally at tail base
    fluke_points = [
        # (x, y, z)
        # Center notch
        (-5.50,  0.00,  0.00),
        # Starboard fluke (Right, -Y)
        (-5.05, -0.45,  0.02),
        (-5.20, -1.10,  0.01),
        (-5.45, -1.80,  0.00),  # Starboard tip
        (-5.65, -1.30, -0.01),
        (-5.75, -0.60, -0.01),
        # Port fluke (Left, +Y)
        (-5.05,  0.45,  0.02),
        (-5.20,  1.10,  0.01),
        (-5.45,  1.80,  0.00),  # Port tip
        (-5.65,  1.30, -0.01),
        (-5.75,  0.60, -0.01),
    ]

    fluke_base_v = len(vertices) + 1
    for pt in fluke_points:
        vertices.append(pt)
        normals.append((0.0, 0.0, 1.0))
        uvs.append((0.95, 0.5 + pt[1] / 4.0))

    # Fluke faces (top and bottom with slight thickness)
    # Starboard fluke top
    c_base = fluke_base_v
    # Fluke faces
    f_notch = c_base + 0
    f_r1    = c_base + 1
    f_r2    = c_base + 2
    f_rtip  = c_base + 3
    f_r3    = c_base + 4
    f_r4    = c_base + 5
    f_l1    = c_base + 6
    f_l2    = c_base + 7
    f_ltip  = c_base + 8
    f_l3    = c_base + 9
    f_l4    = c_base + 10

    faces.append((f_notch, f_r1, f_r2, f_r4))
    faces.append((f_r2, f_rtip, f_r3, f_r4))
    faces.append((f_notch, f_l4, f_l2, f_l1))
    faces.append((f_l4, f_l3, f_ltip, f_l2))

    # 3. Add Left and Right Pectoral Flippers
    # Flippers branch off from station x = 1.2m
    # Left Pectoral Flipper (+Y)
    flipper_base_l = len(vertices) + 1
    flipper_pts_l = [
        (1.40,  1.90, -0.40),
        (0.90,  1.90, -0.40),
        (0.60,  3.10, -0.90),
        (0.30,  3.80, -1.25),  # Flipper tip
        (0.10,  3.30, -1.10),
        (0.50,  2.20, -0.65),
    ]
    for pt in flipper_pts_l:
        vertices.append(pt)
        normals.append((0.1, 0.2, 0.95))
        uvs.append((0.45, 0.85))

    fl_v = flipper_base_l
    faces.append((fl_v+0, fl_v+1, fl_v+5, fl_v+0))
    faces.append((fl_v+1, fl_v+2, fl_v+4, fl_v+5))
    faces.append((fl_v+2, fl_v+3, fl_v+4, fl_v+2))

    # Right Pectoral Flipper (-Y)
    flipper_base_r = len(vertices) + 1
    for pt in flipper_pts_l:
        pt_r = (pt[0], -pt[1], pt[2])
        vertices.append(pt_r)
        normals.append((0.1, -0.2, 0.95))
        uvs.append((0.45, 0.15))

    fr_v = flipper_base_r
    faces.append((fr_v+0, fr_v+5, fr_v+1, fr_v+0))
    faces.append((fr_v+1, fr_v+5, fr_v+4, fr_v+2))
    faces.append((fr_v+2, fr_v+4, fr_v+3, fr_v+2))

    # Write OBJ file
    os.makedirs(os.path.dirname(output_obj_path), exist_ok=True)
    with open(output_obj_path, 'w') as f:
        f.write("# Giant Blue Whale (Balaenoptera musculus)\n")
        f.write("mtllib blue_whale.mtl\n")
        f.write("o GiantBlueWhale\n")

        for v in vertices:
            f.write(f"v {v[0]:.4f} {v[1]:.4f} {v[2]:.4f}\n")
        for vt in uvs:
            f.write(f"vt {vt[0]:.4f} {vt[1]:.4f}\n")
        for vn in normals:
            f.write(f"vn {vn[0]:.4f} {vn[1]:.4f} {vn[2]:.4f}\n")

        f.write("usemtl BlueWhaleSkin\n")
        f.write("s 1\n")
        for face in faces:
            if len(face) == 4:
                f.write(f"f {face[0]}/{face[0]}/{face[0]} {face[1]}/{face[1]}/{face[1]} {face[2]}/{face[2]}/{face[2]} {face[3]}/{face[3]}/{face[3]}\n")
            elif len(face) == 3:
                f.write(f"f {face[0]}/{face[0]}/{face[0]} {face[1]}/{face[1]}/{face[1]} {face[2]}/{face[2]}/{face[2]}\n")

    print(f"Saved whale mesh OBJ: {output_obj_path} ({len(vertices)} vertices, {len(faces)} faces)")

    # Write MTL file
    mtl_path = os.path.splitext(output_obj_path)[0] + ".mtl"
    with open(mtl_path, 'w') as f:
        f.write("newmtl BlueWhaleSkin\n")
        f.write("Ka 0.25 0.35 0.45\n")
        f.write("Kd 0.65 0.75 0.85\n")
        f.write("Ks 0.20 0.25 0.30\n")
        f.write("Ns 15.0\n")
        f.write("d 1.0\n")
        f.write("illum 2\n")
        f.write("map_Kd ../materials/textures/whale_diffuse.png\n")
    print(f"Saved whale MTL: {mtl_path}")


def write_model_sdf_and_config(model_dir):
    """Write Gazebo model.sdf and model.config."""
    config_path = os.path.join(model_dir, 'model.config')
    with open(config_path, 'w') as f:
        f.write("""<?xml version="1.0"?>
<model>
  <name>giant_blue_whale</name>
  <version>1.0</version>
  <sdf version="1.6">model.sdf</sdf>
  <author>
    <name>MANTRA ROV System Team</name>
    <email>info@mantra-rov.org</email>
  </author>
  <description>
    Authentic Giant Blue Whale (Balaenoptera musculus) 3D Model with PBR skin.
  </description>
</model>
""")

    sdf_path = os.path.join(model_dir, 'model.sdf')
    with open(sdf_path, 'w') as f:
        f.write("""<?xml version="1.0" ?>
<sdf version="1.6">
  <model name="giant_blue_whale">
    <static>true</static>
    <pose>0 0 0 0 0 0</pose>
    <link name="whale_body">
      <collision name="collision">
        <geometry>
          <mesh>
            <uri>model://giant_blue_whale/meshes/blue_whale.obj</uri>
            <scale>1.0 1.0 1.0</scale>
          </mesh>
        </geometry>
      </collision>
      <visual name="whale_visual">
        <geometry>
          <mesh>
            <uri>model://giant_blue_whale/meshes/blue_whale.obj</uri>
            <scale>1.0 1.0 1.0</scale>
          </mesh>
        </geometry>
        <material>
          <diffuse>0.35 0.50 0.65 1.0</diffuse>
          <specular>0.2 0.3 0.4 1.0</specular>
        </material>
      </visual>
    </link>
  </model>
</sdf>
""")
    print(f"Saved model.sdf and model.config in {model_dir}")


def main():
    ws_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    model_dir = os.path.join(ws_dir, "src", "bluerov2_gz", "models", "giant_blue_whale")
    tex_path = os.path.join(model_dir, "materials/textures/whale_diffuse.png")
    obj_path = os.path.join(model_dir, "meshes/blue_whale.obj")

    create_whale_texture(tex_path)
    generate_whale_mesh(obj_path)
    write_model_sdf_and_config(model_dir)
    print("Giant Blue Whale asset generation complete!")

if __name__ == '__main__':
    main()

