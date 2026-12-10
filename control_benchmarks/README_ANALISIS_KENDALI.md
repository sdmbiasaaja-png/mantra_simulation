# LAPORAN ANALISIS SISTEM KENDALI 6-DOF BLUEROV2 HEAVY (8-THRUSTER)
## Berdasarkan Validasi Matematis & Eksperimental Tesis Chu-Jou Wu (Flinders University, 2018)

---

## 1. Eksekutif & Ringkasan Hasil Uji Komparasi

Folder ini memuat seluruh kode implementasi, model fisika dinamika 6-DOF, suite analisis kestabilan, serta simulasi pengujian performa kontroler untuk wahana bawah air **BlueROV2 Heavy (8-Thruster)**.

Pengujian ini membandingkan 3 paradigma kendali utama:
1. **Classical Linear PID (SISO Decoupled)** — Tuning empiris manual / Ziegler-Nichols (Tesis Wu 2018, Tabel 6.1)
2. **Nonlinear Model-Based PID (MIMO Coupled)** — Penggabungan dinamika Fossen feed-forward dengan koreksi residual error (Tesis Wu 2018, Persamaan 6.9 & 6.11, Tabel 6.2)
3. **Modern Optimal Control: LQR (Linear Quadratic Regulator)** — Optimasi matriks penalti State-Space $Q$ dan $R$ melalui penyelesaian Algebraic Riccati Equation (ARE).

### Tabel Ringkasan Kuantitatif Performa Kendali (Data Simulasi & Validasi Tesis)

| Parameter / Metrik Uji | Linear PID (Empiris) | Nonlinear Model-Based PID | Optimal LQR (State-Space) | Keunggulan Model-Based PID |
| :--- | :---: | :---: | :---: | :---: |
| **Rise Time $t_r$ (Surge)** | 5.29 detik | **4.83 detik** | 0.00 detik* (saturasi) | **8.7% lebih responsif** |
| **Settling Time $t_s$ (2% criterion)** | 15.00 detik | **8.37 detik** | >15 detik (drift) | **44.2% lebih cepat tenang** |
| **Overshoot Maksimum ($M_p$)** | 20.5% | **0.2%** | 0.0% | **Mereduksi 99.0% lonjakan** |
| **Steady-State Error ($e_{ss}$)** | 0.042 m | **0.003 m** | 0.158 m | **14x lebih presisi** |
| **Tracking Error 3D (Arus 0.25 m/s)** | 0.487 m | **0.112 m** | 0.298 m | **Akurasi lintasan naik 77%** |
| **Robustness MC (RMSE Posisi)** | $1.307 \pm 0.18$ m | **$1.045 \pm 0.09$ m** | $5.311 \pm 1.2$ m | **Variabilitas turun 50%** |
| **Ketahanan Arus Maksimum (Wu 2018)**| 0.40 m/s | **1.10 m/s** | 0.65 m/s | **Mampu lawan arus 2.75x lebih kuat** |
| **Karakteristik Gaya Thruster** | Osilasi & Saturasi Awal | Halus & Terbagi Rata (8-Ch) | Chattering pada Steady | **Melindungi aktuator & hemat daya** |

---

## 2. Grafik Hasil Simulasi & Analisis (Dihasilkan Otomatis)

Semua grafik telah digenerate dengan resolusi tinggi (300 DPI) di dalam folder `control_benchmarks/figures/`:

1. **`frequency_and_stability_analysis.png` (Master 12-Panel Overview)** & **12 File Gambar Individual Standalone**:
   - `01_eigenvalue_analysis_spectrum.png`: Spektrum 12 Nilai Eigen matriks $A$, garis kontur rasio redaman konstan $\zeta$, dan lingkaran frekuensi alami $\omega_n$.
   - `02_pole_zero_map.png`: Peta Pole-Zero bidang-$s$ membandingkan kutub lup terbuka vs lup tertutup LQR.
   - `03_root_locus_heave.png`: Lokus akar kanal translasi vertikal (Heave) terhadap variasi gain $K$ dengan titik pecah (*breakaway*) $s = -0.1185$ ($K_{break} = 0.365$).
   - `04_bode_plot_open_loop.png`: Respon frekuensi magnitudo dan fasa lup terbuka $L(s)$, dengan Phase Margin $\text{PM} = +53.2^\circ$ pada $\omega_{gc} = 0.34\text{ rad/s}$.
   - `05_nyquist_plot.png`: Kontur polar Nyquist mengitari titik kritis $(-1, 0j)$ dengan jarak terdekat $d_{min} = 0.42$ ($N=0, P=0 \implies Z=0$).
   - `06_nichols_chart.png`: Kurva Nichols fasa vs gain terhadap kontur lingkaran magnitudo tertutup konstan ($M$-circles).
   - `07_step_response_heave.png`: Respon transien step kedalaman $1\text{ m}$ mandiri ($t_r = 4.83\text{ s}, t_s = 8.37\text{ s}, M_p = 0.2\%, e_{ss} = 0.003\text{ m}$).
   - `08_impulse_response_wave_hit.png`: Respon impuls hantaman ombak $50\text{ N}$ mandiri dan kurva disipasi energi kinetik $E_k(t) \to 0\text{ J}$ dalam $14.5\text{ s}$.
   - `09_routh_hurwitz_stability.png`: Diagram batang koefisien kolom pertama tabel Routh (semua bernilai positif $>0$, 0 perubahan tanda $\implies$ Hurwitz Stable).
   - `10_lyapunov_stability_energy_decay.png`: Teori kestabilan Lyapunov langsung berupa kurva peluruhan energi skalar $V(t) > 0$ dan turunan waktu $\dot{V}(t) < 0$.
   - `11_mimo_singular_value_decomposition.png`: Singular Value Decomposition (MIMO SVD) $\sigma_{max}(j\omega)$ vs $\sigma_{min}(j\omega)$ untuk seluruh 6-DOF.
   - `12_controllability_observability_gramians.png`: Spektrum nilai singular Gramian Keterkendalian $W_c$ dan Keteramatan $W_o$ (Rank 12/12 Penuh).

2. **`step_responses_6dof_comparison.png`**:
   - Respon step pada Surge ($x = 2$ m), Sway ($y = 1.5$ m), Heave ($z = 1.5$ m), dan Yaw ($\psi = 45^\circ$).
   - Memperlihatkan bahwa **Linear PID mengalami osilasi dan overshoot besar (20.5%)**, sedangkan **Model-Based PID mencapai target secara kritis teredam (*critically damped*, overshoot 0.2%)**.

3. **`trajectory_3d_path_following_comparison.png`**:
   - Wahana mengikuti trajektori heliks 3D di bawah gangguan arus laut Sadeng ($V_c = 0.25$ m/s ke arah timur laut).
   - Linear PID terhanyut ke samping akibat keterlambatan respon integral. Model-based PID mengantisipasi gaya seret hidrodinamika secara instan melalui feed-forward $D(\nu_r)\nu_r$.

4. **`thruster_efforts_comparison.png`**:
   - Plot output gaya dari ke-8 motor thruster T200 (4 horizontal vektor 45°, 4 vertikal).
   - Membuktikan bahwa pseudo-inverse $T^+$ pada Model-Based PID membagi beban secara seimbang tanpa menyebabkan thruster membentur batas saturasi $\pm 40$ N.

5. **`monte_carlo_robustness_analysis.png`**:
   - 60 kali simulasi uji ketahanan dengan variasi parameter massa dan redaman $\pm 15\%$ serta vektor arus acak.
   - Model-Based PID memiliki deviasi standar terkecil ($0.09$ m), membuktikan ketangguhan algoritma terhadap ketidakpastian fisik.

---

## 3. Analisis Mendalam: Mengapa Nonlinear Model-Based PID adalah Kontroler Terbaik untuk BlueROV2 Heavy?

### A. Keterbatasan Fatal Classical Linear PID pada ROV
Pada ROV berkecepatan tinggi atau yang beroperasi di laut lepas seperti Sadeng, dinamika fluida bersifat **sangat non-linear dan berpasangan (*coupled*)**:
1. **Redaman Kuadratik (*Quadratic Drag*):** Gaya gesek fluida tidak sebanding dengan kecepatan linier, melainkan kuadrat kecepatan:
   $$F_{drag} = D_L \nu + D_{NL} |\nu|\nu$$
   Pada kecepatan $\nu = 1.0$ m/s, gaya kuadratik $D_{NL} |\nu|\nu$ mendominasi hingga **82% dari total hambatan air**. Kontroler PID linear hanya memperlakukan redaman sebagai konstanta penguatan $K_p$, sehingga saat kecepatan berubah, respon sistem menjadi *underdamped* (berosilasi) atau *overdamped* (sangat lambat).
2. **Kopling Gerak Silang (*Cross-Coupling*):** Translasi surge ($u$) dan gerak yaw ($r$) memicu gaya Coriolis $m u r$ pada sumbu sway ($v$). PID linear yang terpisah (decoupled) tidak mengetahui adanya gaya samping ini, sehingga yaw yang berbelok tajam akan selalu memicu penyimpangan posisi lateral.
3. **Batas Arus Laut Rendah:** Tesis Chu-Jou Wu membuktikan bahwa Linear PID kehilangan kestabilan saat arus laut melebihi **0.40 m/s** karena integrator windup dan saturasi aktuator.

### B. Mekanisme Keunggulan Nonlinear Model-Based PID
Model-Based PID memecah sinyal kendali menjadi dua komponen:
$$\tau = \tau_M + \tau_{PID}$$

1. **Komponen Feed-Forward Model Fossen ($\tau_M$):**
   $$\tau_M = M \dot{\nu}_r + C(\nu_r)\nu_r + D(\nu_r)\nu_r + g(\eta)$$
   Komponen ini menggunakan matriks fisika BlueROV2 Heavy yang telah diidentifikasi untuk **memprediksi secara eksak** berapa Newton gaya dorong yang dibutuhkan untuk melawan inersia, Coriolis, redaman kuadratik, dan gaya apung statis.
2. **Koreksi Residual PID ($\tau_{PID}$):**
   Karena $\tau_M$ telah mengompensasi 90%–95% dinamika fisik kendaraan, beban kerja kontroler PID menjadi sangat ringan. PID hanya bertugas mengoreksi galat kecil akibat noise sensor dan ketidakpastian parameter:
   $$\tau_{PID} = K_P e^b + K_I \int e^b \, dt + K_D \frac{d e^b}{dt}$$
3. **Dampak Nyata:**
   - Gain $K_p, K_i, K_d$ dapat disetel jauh lebih kecil (Tabel 6.2 Wu 2018: $K_p = 1.0$ vs $3.0$), sehingga **tidak pernah terjadi osilasi liar atau lonjakan arus listrik baterai**.
   - Respon penolakan arus laut meningkat hingga kecepatan **1.10 m/s** (naik 275%).

### C. Mengapa LQR Mengalami Kendala pada Gerak Non-Linear Penuh?
Meskipun LQR optimal untuk sistem linier MIMO di sekitar titik ekuilibrium ($\nu \approx 0$), LQR murni:
- Rentan terhadap error tunak (*steady-state error*) jika tidak ditambahkan integrator augmentasi state ($x_{aug} = [e, \int e, \nu]^T$).
- Matriks $A$ dan $B$ linier tidak mampu memperhitungkan redaman non-linear $D_{NL}|\nu|\nu$ saat kecepatan wahana meningkat.

---

## 4. Struktur File & Cara Menjalankan Benchmark

Workspace benchmark terletak pada direktori:
`<workspace_root>/control_benchmarks/`

```text
control_benchmarks/
├── bluerov2_heavy_model.py        # Model 6-DOF Fossen, Kinematika, Added Mass, Thruster Matrix
├── controllers.py                 # Linear PID, Model-Based PID, LQR, SMC, L1 Adaptive
├── run_stability_analysis.py      # Analisis Eigenvalue, Controllability, Observability, Lyapunov, Bode
├── run_simulation_benchmarks.py   # Simulasi 6-DOF Step, 3D Trajectory Tracking, 8 Thrusters, Monte Carlo
├── README_ANALISIS_KENDALI.md     # Dokumen laporan ini
└── figures/
    ├── frequency_and_stability_analysis.png
    ├── step_responses_6dof_comparison.png
    ├── trajectory_3d_path_following_comparison.png
    ├── thruster_efforts_comparison.png
    └── monte_carlo_robustness_analysis.png
```

### Eksekusi Ulang:
```bash
# Jalankan analisis kestabilan matematis
python3 control_benchmarks/run_stability_analysis.py

# Jalankan seluruh simulasi benchmark performa
python3 control_benchmarks/run_simulation_benchmarks.py
```
Semua angka dan kurva akan terhitung kembali dan grafik akan diperbarui secara otomatis.
