#!/bin/bash
echo "Meminta akses sudo untuk menginstal dependensi (masukkan password jika diminta)..."
sudo apt update
sudo apt install -y python3-rosdep python3-pyqt5 python3-matplotlib python3-pip
sudo rosdep init || true
rosdep update
rosdep install --from-paths src --ignore-src -r -y --rosdistro humble

echo "Dependensi berhasil diinstal! Sekarang Anda bisa menjalankan colcon build."
