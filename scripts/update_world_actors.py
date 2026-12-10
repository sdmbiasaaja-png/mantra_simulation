#!/usr/bin/env python3
"""
Updates bluerov2_heavy_underwater.world with:
1. Removal of shark actor.
2. Addition of Giant Blue Whale actor with smooth oceanic trajectory.
3. Repositioning Reef Cliff to x=4.0, y=0.5.
4. Repositioning Sunken Shipwreck to x=20.0, y=-0.6 (spaced 16m apart, on Leg 3).
"""

import os

_WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
world_file = os.path.join(_WS_DIR, "src", "bluerov2_gz", "worlds", "bluerov2_heavy_underwater.world")
snippet_file = os.path.join(_WS_DIR, "scripts", "whale_trajectory_snippet.xml")

with open(snippet_file, 'r') as f:
    traj_xml = f.read()

whale_actor_xml = f"""    <!-- REALISTIC UNDERWATER ENVIRONMENT ASSETS -->

    <!-- 1. Photorealistic Marine Megafauna: Giant Blue Whale (Balaenoptera musculus) -->
    <actor name="giant_blue_whale">
      <skin>
        <filename>model://giant_blue_whale/meshes/blue_whale.obj</filename>
        <scale>1.0 1.0 1.0</scale>
      </skin>
      <script>
        <loop>true</loop>
        <delay_start>0.000000</delay_start>
        <auto_start>true</auto_start>
{traj_xml}
      </script>
    </actor>

    <!-- 2. Realistic DARPA Photogrammetry Reef Cliff Formation (Leg 1 corridor) -->
    <include>
      <uri>model://underwater_reef_cliff</uri>
      <name>reef_cliff_formation</name>
      <pose>4.0 0.5 -4.6 0 0 0.45</pose>
    </include>

    <!-- 3. Authentic Sunken Shipwreck Site (Spaced 16m away on Leg 3 corridor) -->
    <include>
      <uri>model://sunken_shipwreck</uri>
      <name>sunken_shipwreck_site</name>
      <pose>20.0 -0.6 -5.1 0.05 0.08 -0.35</pose>
    </include>"""

with open(world_file, 'r') as f:
    content = f.read()

# Locate section to replace
start_marker = "    <!-- REALISTIC UNDERWATER ENVIRONMENT ASSETS -->"
end_marker = "  </world>"

idx_start = content.find(start_marker)
idx_end = content.find(end_marker)

if idx_start == -1 or idx_end == -1:
    raise ValueError(f"Could not locate markers in {world_file}")

new_content = content[:idx_start] + whale_actor_xml + "\n\n" + content[idx_end:]

with open(world_file, 'w') as f:
    f.write(new_content)

print(f"Successfully updated {world_file}!")

