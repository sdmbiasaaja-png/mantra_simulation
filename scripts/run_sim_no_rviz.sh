#!/usr/bin/env bash
# Menjalankan simulasi BlueROV2 DENGAN Gazebo 3D tapi TANPA RViz2
# Cocok untuk merekam layar/laporan tanpa membuat komputer terlalu nge-lag.

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bash "$DIR/run_sim.sh" rviz:=False cameras:=False "$@"
