#!/usr/bin/env bash
# ==============================================================================
# SCRIPT MENJALANKAN AUDIT KESTABILAN, BENCHMARK SIMULASI, DAN MENAMPILKAN GRAFIK
# MANTRA ROV - BLUEROV2 HEAVY (CHU-JOU WU 2018)
# ==============================================================================

set -e
BENCH_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${BENCH_DIR}"

echo "================================================================================"
echo " [LANGKAH 1/3] Menjalankan Audit 10 Metode Kestabilan & 6 Metrik Controllability"
echo "================================================================================"
python3 run_stability_analysis.py

echo ""
echo "================================================================================"
echo " [LANGKAH 2/3] Menjalankan Simulasi Benchmark Komparasi 6-DOF & Monte Carlo"
echo "================================================================================"
python3 run_simulation_benchmarks.py

echo ""
echo "================================================================================"
echo " [LANGKAH 3/3] Membuka Galeri 5 Grafik Hasil Pengujian untuk Screenshot (SS)"
echo "================================================================================"
if which eog >/dev/null 2>&1; then
    echo "Membuka seluruh grafik menggunakan Eye of GNOME (eog)..."
    eog "${BENCH_DIR}/figures/"*.png >/dev/null 2>&1 &
elif which xdg-open >/dev/null 2>&1; then
    echo "Membuka folder grafik..."
    xdg-open "${BENCH_DIR}/figures/" >/dev/null 2>&1 &
fi

echo ""
echo "================================================================================"
echo " SEMUA PENGUJIAN SELESAI DENGAN SUKSES (100% VALID)"
echo " File grafik tersimpan di: ${BENCH_DIR}/figures/"
echo "================================================================================"
