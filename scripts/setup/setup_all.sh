#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "${WS_DIR}"

echo "=== 1. Meminta akses sudo untuk instalasi dependensi dasar & vcstool ==="
sudo apt update
sudo apt install -y python3-vcstool python3-rosdep python3-pyqt5 python3-matplotlib python3-pip geographiclib-tools

echo "=== 2. Import Paket Vendor Eksternal (mantra_deps.repos) & Override Humble ==="
if [ ! -d "src/ardupilot_gazebo" ] || [ ! -d "src/mavros" ] || [ ! -d "src/orb_slam_2_ros" ]; then
    vcs import src < mantra_deps.repos
fi
"${SCRIPT_DIR}/apply_vendor_overrides.sh"
find src/ -type d -name ".git" -execdir bash -c 'git submodule update --init --recursive' \; || true

echo "=== 3. Setup ROSDEP ==="
if [ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]; then
    sudo rosdep init
fi
rosdep update
rosdep install --from-paths src --ignore-src -r -y --rosdistro humble

echo "=== 4. Install GeographicLib Datasets (Untuk MAVROS) ==="
sudo chmod +x src/mavros/mavros/scripts/install_geographiclib_datasets.sh
sudo src/mavros/mavros/scripts/install_geographiclib_datasets.sh

echo "=== 5. Build Workspace ==="
source /opt/ros/humble/setup.bash
MAKEFLAGS="-j$(nproc)" colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON --parallel-workers $(( $(nproc) / 2 > 0 ? $(nproc) / 2 : 1 ))

echo "=== 6. Fix Wayland / Qt ==="
if ! grep -q "export QT_QPA_PLATFORM=xcb" ~/.bashrc; then
    echo "export QT_QPA_PLATFORM=xcb" >> ~/.bashrc
fi

echo ""
echo "=========================================================="
echo "SET UP SELESAI!"
echo "Silakan tutup terminal ini, buka terminal baru, dan jalankan:"
echo "./scripts/run_sim.sh"
echo "lalu di terminal lainnya:"
echo "./pid_tuner.py"
echo "=========================================================="
