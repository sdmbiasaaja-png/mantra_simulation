#!/usr/bin/env python3
"""
Render a 3D isometric and street-level preview of Bikini Bottom Conch Street
Houses: Patrick's Rock, Squidward's Moai, SpongeBob's Pineapple.
Saves image to artifact directory.
"""

import os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ARTIFACT_DIR = os.path.join(WS_DIR, "logs", "previews")
os.makedirs(ARTIFACT_DIR, exist_ok=True)
OUT_PATH = os.path.join(ARTIFACT_DIR, "bikini_bottom_preview.png")

def load_obj(path):
    verts = []
    faces = []
    with open(path, 'r') as f:
        for line in f:
            if line.startswith('v '):
                parts = line.strip().split()
                verts.append([float(parts[1]), float(parts[2]), float(parts[3])])
            elif line.startswith('f '):
                parts = line.strip().split()
                # indices can be v, v/vt, or v/vt/vn
                face = []
                for p in parts[1:]:
                    idx = int(p.split('/')[0]) - 1
                    face.append(idx)
                faces.append(face)
    return np.array(verts), faces

models_dir = os.path.join(WS_DIR, "src", "bluerov2_gz", "models")
pine_obj = os.path.join(models_dir, "spongebob_pineapple_house", "meshes", "pineapple.obj")
moai_obj = os.path.join(models_dir, "squidward_moai_house", "meshes", "moai.obj")
rock_obj = os.path.join(models_dir, "patrick_rock_house", "meshes", "rock.obj")

v_pine, f_pine = load_obj(pine_obj)
v_moai, f_moai = load_obj(moai_obj)
v_rock, f_rock = load_obj(rock_obj)

# Downsample faces for faster matplotlib 3D rendering
def make_polys(verts, faces, offset, max_faces=1200):
    step = max(1, len(faces) // max_faces)
    polys = []
    for f in faces[::step]:
        poly = [verts[idx] + offset for idx in f]
        polys.append(poly)
    return polys

# Offsets based on world placement:
# Patrick: x=6.0, y=5.5, z=-9.6
# Squidward: x=9.5, y=5.5, z=-9.6
# SpongeBob: x=13.0, y=5.5, z=-9.6
p_rock = make_polys(v_rock, f_rock, np.array([6.0, 5.5, -9.6]), max_faces=600)
p_moai = make_polys(v_moai, f_moai, np.array([9.5, 5.5, -9.6]), max_faces=700)
p_pine = make_polys(v_pine, f_pine, np.array([13.0, 5.5, -9.6]), max_faces=1100)

fig = plt.figure(figsize=(15, 7), facecolor='#0b192c')

# Subplot 1: Wide Conch Street View
ax1 = fig.add_subplot(1, 2, 1, projection='3d', facecolor='#071426')
ax1.set_title("Conch Street (Bikini Bottom Seabed at z=-9.6m)", color='#e0f2fe', fontsize=13, fontweight='bold', pad=15)

col_rock = Poly3DCollection(p_rock, facecolors='#994d38', edgecolors='#6e3020', alpha=0.9, linewidths=0.2)
col_moai = Poly3DCollection(p_moai, facecolors='#4a728c', edgecolors='#2c495e', alpha=0.9, linewidths=0.2)
col_pine = Poly3DCollection(p_pine, facecolors='#e67e22', edgecolors='#b85a08', alpha=0.9, linewidths=0.15)

ax1.add_collection3d(col_rock)
ax1.add_collection3d(col_moai)
ax1.add_collection3d(col_pine)

# Seabed sand floor grid
xx, yy = np.meshgrid(np.linspace(4.0, 15.0, 10), np.linspace(3.5, 7.5, 6))
zz = np.full_like(xx, -9.6)
ax1.plot_wireframe(xx, yy, zz, color='#d4a373', alpha=0.25, linewidth=0.6)

# Labels
ax1.text(6.0, 4.8, -7.5, "Patrick's Rock", color='#fca5a5', fontsize=10, fontweight='bold', ha='center')
ax1.text(9.5, 4.8, -5.0, "Squidward's Moai", color='#93c5fd', fontsize=10, fontweight='bold', ha='center')
ax1.text(13.0, 4.8, -4.5, "SpongeBob's Pineapple", color='#fde047', fontsize=10, fontweight='bold', ha='center')

ax1.set_xlim([4.0, 15.0])
ax1.set_ylim([3.5, 7.5])
ax1.set_zlim([-9.6, -3.5])
ax1.view_init(elev=20, azim=-75)
ax1.tick_params(colors='#94a3b8')

# Subplot 2: Frontal View Facing Houses
ax2 = fig.add_subplot(1, 2, 2, projection='3d', facecolor='#071426')
ax2.set_title("ROV Front Camera Perspective", color='#e0f2fe', fontsize=13, fontweight='bold', pad=15)

col_rock2 = Poly3DCollection(p_rock, facecolors='#a8533c', edgecolors='#6e3020', alpha=0.95, linewidths=0.2)
col_moai2 = Poly3DCollection(p_moai, facecolors='#517d99', edgecolors='#2c495e', alpha=0.95, linewidths=0.2)
col_pine2 = Poly3DCollection(p_pine, facecolors='#f39c12', edgecolors='#c0392b', alpha=0.95, linewidths=0.15)

ax2.add_collection3d(col_rock2)
ax2.add_collection3d(col_moai2)
ax2.add_collection3d(col_pine2)
ax2.plot_wireframe(xx, yy, zz, color='#d4a373', alpha=0.25, linewidth=0.6)

ax2.set_xlim([4.5, 14.5])
ax2.set_ylim([3.5, 7.0])
ax2.set_zlim([-9.6, -3.5])
ax2.view_init(elev=12, azim=-90)
ax2.tick_params(colors='#94a3b8')

plt.tight_layout()
plt.savefig(OUT_PATH, dpi=160, facecolor=fig.get_facecolor(), edgecolor='none')
plt.close()
print(f"✅ Rendered preview successfully saved to: {OUT_PATH}")

