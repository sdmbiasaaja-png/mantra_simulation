#!/usr/bin/env python3
"""
Generate a calm, 100% horizontal, realistic swimming trajectory for the
Giant Blue Whale actor in Gazebo Harmonic (bluerov2_heavy_underwater.world).

Guarantees:
- Roll = 0.000, Pitch = 0.000 strictly locked at all times (NO vertical flipping or ramming!).
- Calm, predictable station-keeping / slow gliding centered at X=16.0m, Y=0.0m, Z=-3.0m.
- Subtle, organic biological tail/yaw undulation (<= 3 degrees).
"""

import math
import numpy as np


def generate_trajectory_xml(total_time=80.0, dt=1.0):
    num_points = int(round(total_time / dt))
    t_vals = np.linspace(0.0, total_time, num_points, endpoint=False)

    xml_lines = []
    xml_lines.append('        <trajectory id="0" type="swim" tension="0.1">')

    for t in t_vals:
        tau = 2.0 * math.pi * (t / total_time)

        # Centered at (16.0, 0.0) at depth 3.0m (z = -3.0m) directly on Leg 1
        x = 16.0 + 0.15 * math.sin(tau)
        y = 0.0 + 0.10 * math.cos(2.0 * tau)
        z = -3.00

        # Strictly 100% horizontal posture: ZERO roll and ZERO pitch
        roll = 0.000
        pitch = 0.000

        # Gentle yaw heading facing West (pi rad = 3.142) with subtle biological stroke (+/- 3 deg = +/- 0.05 rad)
        yaw = 3.14159 + 0.052 * math.sin(tau)

        xml_lines.append('          <waypoint>')
        xml_lines.append(f'            <time>{t:.1f}</time>')
        xml_lines.append(f'            <pose>{x:.2f} {y:.2f} {z:.2f} {roll:.3f} {pitch:.3f} {yaw:.3f}</pose>')
        xml_lines.append('          </waypoint>')

    xml_lines.append('        </trajectory>')
    return "\n".join(xml_lines)


def update_world_file(world_path):
    with open(world_path, 'r') as f:
        content = f.read()

    # Locate trajectory block in giant_blue_whale
    start_tag = '<trajectory id="0"'
    end_tag = '</trajectory>'

    start_idx = content.find(start_tag)
    end_idx = content.find(end_tag) + len(end_tag)

    if start_idx == -1 or end_idx == -1:
        print("Error: Could not locate trajectory block in world file.")
        return False

    new_trajectory = generate_trajectory_xml()
    new_content = content[:start_idx] + new_trajectory + content[end_idx:]

    with open(world_path, 'w') as f:
        f.write(new_content)

    print(f"Updated world file trajectory: {world_path}")
    return True


if __name__ == '__main__':
    import os
    ws_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    world_file = os.path.join(ws_dir, "src", "bluerov2_gz", "worlds", "bluerov2_heavy_underwater.world")
    update_world_file(world_file)
