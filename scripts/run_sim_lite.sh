#!/usr/bin/env bash
# Menjalankan simulasi BlueROV2 dengan mode ringan (tanpa GUI Gazebo dan tanpa RViz2)
# Ini akan sangat mengurangi beban CPU dan RAM komputer.

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bash "$DIR/run_sim.sh" gzclient:=False rviz:=False cameras:=False "$@"
