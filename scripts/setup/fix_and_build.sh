#!/bin/bash
set -e

echo "=== 1. Meminta akses sudo untuk instalasi Gazebo Harmonic & dependencies ==="
sudo apt-get update
sudo apt-get install -y wget curl joystick libasio-dev

echo "=== 2. Menambahkan Repository Gazebo Harmonic ==="
sudo wget https://packages.osrfoundation.org/gazebo.gpg -O /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/gazebo-stable.list > /dev/null

echo "=== 3. Instalasi Gazebo Harmonic & ROS GZ Bridge ==="
sudo apt-get update
sudo apt-get install -y gz-harmonic ros-humble-ros-gzharmonic || echo "ros-humble-ros-gzharmonic mungkin belum tersedia, akan menggunakan default."

echo "=== 4. Membersihkan sisa CMake lama ==="
rm -rf build/ install/ log/ build_pc/ install_pc/ log_pc/ build_test/ install_test/ log_test/

echo "=== 5. Build Workspace Ulang ==="
source /opt/ros/humble/setup.bash
MAKEFLAGS="-j$(nproc)" colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON --parallel-workers $(( $(nproc) / 2 > 0 ? $(nproc) / 2 : 1 ))

echo ""
echo "=========================================================="
echo "SET UP SELESAI & BERHASIL!"
echo "Anda sekarang bisa menjalankan simulasi sesuai PANDUAN."
echo "=========================================================="
