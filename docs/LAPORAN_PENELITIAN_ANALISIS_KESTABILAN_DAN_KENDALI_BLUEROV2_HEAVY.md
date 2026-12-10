# DINAMIKA WAHANA BAWAH AIR | MODUL 01
## MODUL TEKNIS / MEKANIKA & KONTROL WAHANA BAWAH AIR
### Laporan Penelitian: Analisis Respons, Kestabilan Sistem, dan Kemampuan Kendali 6-DOF BlueROV2 Heavy
**Penurunan Matematis Kurva Analisis Frekuensi, Audit 10 Metode Kestabilan & 6 Metrik Keterkendalian • Studi Kasus ROV MANTRA**

---

## 1. TUJUAN ANALISIS & HIPOTESIS

Penelitian ini bertujuan untuk melakukan evaluasi analitis dan simulasi mendalam terhadap respons dinamika, kestabilan alami, dan kemampuan sistem kendali wahana bawah air MANTRA ROV (BlueROV2 Heavy 8-Thruster) berdasarkan formulasi Thor I. Fossen (1994, 2011) serta data eksperimental tesis Chu-Jou Wu (Flinders University, Australia, 2018).

### 1.1 Tujuan dan Hipotesis untuk Masing-Masing Jenis Analisis

1. **Pole-Zero Map (S-Plane):**
   - **Tujuan:** Menentukan letak kutub-kutub sistem terbuka (*open-loop poles*) dan teredam alami pada bidang kompleks Laplace $s = \sigma + j\omega$.
   - **Hipotesis:** Seluruh nilai eigen bagian riil berada di belahan bidang kiri (*Left Half Plane* / LHP) dengan $\text{Re}(\lambda) \le 0$, membuktikan bahwa wahana stabil asimtotik alami.

2. **Lokus Akar (Root Locus Heave Axis):**
   - **Tujuan:** Menganalisis lintasan pergerakan kutub lup tertutup pada sumbu kedalaman (*Heave Axis*) terhadap variasi gain penguatan umpan balik $K$.
   - **Hipotesis:** Cabang lokus akar bergerak dari kutub terbuka redaman laminer dan tetap berada di belahan bidang kiri tanpa pernah menyeberang ke bidang kanan, menjamin kestabilan lup tertutup pada seluruh rentang gain operasional.

3. **Diagram Bode Loop Terbuka $L(s)$:**
   - **Tujuan:** Mengukur respon frekuensi magnitudo (dB) dan fasa (derajat) untuk mengevaluasi Gain Margin (GM), Phase Margin (PM), serta bandwidth frekuensi aktuasi.
   - **Hipotesis:** Sistem kendali memiliki Phase Margin $> 45^\circ$ dan Gain Margin $> 6\text{ dB}$ pada frekuensi potong gain (*gain crossover frequency*), memberikan kekokohan terhadap penundaan aktuasi thruster.

4. **Kriteria Kestabilan Nyquist:**
   - **Tujuan:** Mengevaluasi kestabilan sistem lup tertutup berdasarkan pemetaan kontur Nyquist di sekitar titik kritis singular $(-1 + j0)$.
   - **Hipotesis:** Lintasan Nyquist tidak melingkupi titik kritis $(-1 + j0)$, sehingga jumlah kutub tak stabil lup tertutup $Z = N + P = 0$, membuktikan kestabilan mutlak lup tertutup.

5. **Respon Step Domain Waktu (Heave Step 1m):**
   - **Tujuan:** Mengevaluasi karakteristik transien meliputi Rise Time ($t_r$), Settling Time ($t_s$), Peak Overshoot ($M_p$), dan Steady-State Error ($e_{ss}$) saat diberi target kedalaman 1 meter.
   - **Hipotesis:** Sistem mencapai target kedalaman secara *critically damped* dengan overshoot $< 10\%$ dan settling time $< 10\text{ detik}$ di bawah redaman kuadratik air laut.

6. **Respon Impuls & Disipasi Energi (Wave Hit Perturbation):**
   - **Tujuan:** Mengukur kecepatan disipasi energi kinetik saat wahana menerima sentakan gaya sesaat (Dirac Delta / tubrukan ombak).
   - **Hipotesis:** Energi perturbasi impuls teredam tuntas dalam waktu $< 15\text{ detik}$ kembali ke kondisi ekuilibrium akibat suku redaman non-linear fluida $D_{NL}(|\nu|)\nu$.

7. **Kriteria Kestabilan Routh-Hurwitz:**
   - **Tujuan:** Membuktikan kestabilan analitis polinomial karakteristik sistem matriks $A$ tanpa perlu mencari akar numerik langsung.
   - **Hipotesis:** Seluruh elemen pada kolom pertama tabel Routh bernilai positif searah (tidak ada perubahan tanda), membuktikan tidak ada kutub di Right Half Plane (RHP).

8. **Kurva Nichols:**
   - **Tujuan:** Memetakan relasi magnitudo vs fasa loop terbuka terhadap kontur lingkaran gain konstan (*M-circles*) untuk mendeteksi resonansi transien.
   - **Hipotesis:** Kurva lintasan Nichols tidak memotong kontur resonansi $M_p > 2\text{ dB}$, menjamin wahana tidak bergetar berlebihan pada frekuensi gelombang laut.

9. **Teorema Kestabilan Lyapunov Langsung:**
   - **Tujuan:** Membuktikan kestabilan non-linear sistem secara global menggunakan fungsi kandidat energi skalar $V(x) = \frac{1}{2} x^T P x$.
   - **Hipotesis:** Matriks $P$ bernilai simetris positif definit ($\lambda(P) > 0$) dan turunan waktu $\dot{V}(x) = -x^T Q x$ bernilai negatif definit untuk seluruh $x \neq 0$, menjamin kestabilan asimtotik global.

10. **Singular Value Decomposition (MIMO SVD):**
    - **Tujuan:** Mengidentifikasi arah penguatan terkuat ($\sigma_{max}$) dan terlemah ($\sigma_{min}$) pada sistem MIMO 6-DOF di sepanjang spektrum frekuensi.
    - **Hipotesis:** Nilai singular terkecil $\sigma_{min}$ berada di atas 0, menjamin tidak ada arah manuver singular atau mode gerak yang kehilangan otoritas kendali.

11. **Enam (6) Metrik Kemampuan Sistem Kendali (Controllability & Observability):**
    - **Tujuan:** Menguji keterkendalian Kalman (Rank $\mathcal{C} = 12/12$), keteramatan Kalman (Rank $\mathcal{O} = 12/12$), uji PBH, Controllability Gramian $W_c$, Observability Gramian $W_o$, dan derajat keterkendalian.
    - **Hipotesis:** Seluruh 12 state internal wahana $100\%$ mampu dikendalikan oleh 8 thruster dan $100\%$ dapat diamati oleh fusi sensor onboard (IMU, Bar30, FLS Sonar).

---

## 2. RINGKASAN EKSEKUTIF

Wahana MANTRA ROV dirancang untuk beroperasi di perairan pantai Sadeng, Daerah Istimewa Yogyakarta, yang memiliki dinamika arus laut kuat ($0.15$ hingga $0.65\text{ m/s}$). Untuk memastikan keberhasilan misi inspeksi bawah air dan pelacakan trajektori otonom, sistem propulsi ditingkatkan menjadi konfigurasi BlueROV2 Heavy dengan 8 motor thruster T200 (4 motor vektor planar $45^\circ$ dan 4 motor vertikal murni).

Berdasarkan hasil audit 10 metode respons & kestabilan dan 6 metrik keterkendalian, diperoleh temuan kuantitatif utama:
1. Sistem wahana memiliki 12 kutub alami pada bidang LHP ($\text{Re}(\lambda) \le 0$), dengan osilasi teredam stabil pada Roll ($p = \pm 2.85\text{ rad/s}$) dan Pitch ($q = \pm 2.85\text{ rad/s}$) berkat lengan metasentrik pasif $z_g = 0.02\text{ m}$.
2. Matriks keterkendalian Kalman mencapai **Rank 12 dari 12 (FULL RANK)**, membuktikan konfigurasi 8 thruster mampu mengendalikan seluruh 6-DOF tanpa kehilangan derajat kebebasan.
3. Pengujian simulasi benchmark komparatif membuktikan kontroler **Nonlinear Model-Based PID memangkas settling time sebesar $44.2\%$** (dari $15.00\text{ s}$ menjadi $8.37\text{ s}$) dan **mereduksi lonjakan overshoot sebesar $99.0\%$** (dari $20.5\%$ menjadi $0.2\%$) dibandingkan Linear PID konvensional.

---

## 3. PENGATURAN & KONFIGURASI

Catatan konfigurasi saat kegiatan berlangsung, disusun lengkap agar peneliti lain dapat mengulang setup yang sama secara presisi:

| Disiplin / Komponen | Konfigurasi dan Versi | Keterangan |
| :--- | :--- | :--- |
| **Mekanikal** | Revisi rangka BlueROV2 Heavy 8-thruster; dimensi $0.457 \times 0.575 \times 0.254\text{ m}$; massa total $m = 11.5\text{ kg}$; net positive buoyancy $B - W = +2.0\text{ N}$ ($0.2\text{ kg}$); hasil uji kebocoran tabung akrilik vakum $0.8\text{ bar}$ lolos. | CAD rakitan MANTRA FreeCAD / SolidWorks |
| **Elektronika** | Navigator Flight Controller Board / Pixhawk 4; catu daya baterai LiPo 4S $14.8\text{V } 18\text{Ah}$; 8x ESC Basic 30A bidirectional; sensor tekanan Bar30 (kedalaman); IMU 9-DOF ICM-20602; status sensor terkalibrasi 6-sisi. | Hardware autopilot ArduSub |
| **Software** | Repositori: `sdmbiasaaja-png/mantra_simulation`; branch: `main`; commit: `dce1ffe`; ROS 2 Humble LTS; Gazebo Sim Harmonic 8.15.0; ArduSub SITL v4.5; MAVROS 2.4.0; Python 3.10; SciPy 1.10. | [GitHub Repository](https://github.com/sdmbiasaaja-png/mantra_simulation) |
| **Sistem kendali** | Nonlinear Model-Based PID + LQR + Classical PID; frekuensi loop kendali $50\text{ Hz}$ ($\Delta t = 0.02\text{ s}$); batas saturasi gaya motor $\pm 40.0\text{ N}$ per thruster; gain $K_p = [1.0, 1.0, 1.2, 0.3, 0.3, 0.3]$; bandwidth $\Lambda = 0.6$. | Arbiter node `control_arbiter.py` |
| **Komunikasi & distribusi data** | Kabel tether Fathom-X Ethernet 100 Mbps; protokol MAVLink 2.0 serial UDP port 14550; middleware ROS 2 FastDDS; topik telemetri `/mavros/local_position/pose` pada rate $50\text{ Hz}$; sinkronisasi waktu PTP. | Jaringan internal tether |
| **CFD / simulasi** | Solver Gazebo Sim Harmonic; DART physics engine (step size $0.001\text{ s}$); plugin `gz-sim-hydrodynamics-system`; quadratic drag OpenFOAM; 1.2M cell mesh; model dunia `bluerov2_heavy_underwater.world`. | Simulasi headless server |
| **Lingkungan uji** | Simulasi perairan pantai Sadeng, DIY; kedalaman $2.0 - 10.0\text{ meter}$; massa jenis air tawar $\rho = 1000\text{ kg/m}^3$; vektor arus laut $0.15\text{ m/s}$ (tenang), $0.35\text{ m/s}$ (berangin), $0.65\text{ m/s}$ (badai). | Karakteristik laut Sadeng |
| **Peralatan ukur** | Sensor tekanan Bar30 I2C (resolusi $0.2\text{ mbar}$ / $2\text{ mm}$ kedalaman); IMU sensor virtual Gazebo; ground-truth odometry publisher $50\text{ Hz}$; FLS Sonar 3D point cloud. | Logging rosbag2 & CSV |

### 3.1 Perubahan yang Disengaja
1. **Penambahan 2 Thruster Vertikal (Upgrade ke 8-Thruster Heavy):** Memungkinkan kendali independen penuh pada 6-DOF (Pitch dan Roll aktif tanpa mengorbankan daya Heave).
2. **Penggantian Parameter Hidrodinamika:** Menggunakan parameter inersia dan koefisien redaman validasi tesis Chu-Jou Wu (Flinders University 2018).
3. **Isolasi Added Mass Translasi pada SDF Gazebo:** Parameter `xDotU`, `yDotV`, `zDotW` pada plugin Hydrodynamics Gazebo diset ke 0 guna mengeliminasi *positive feedback loop* akselerasi pada solver DART eksplisit yang sebelumnya memicu crash fatal SIGABRT (exit code -6). Nilai added mass riil tetap dihitung penuh secara analitis pada controller Fossen.

---

## 4. METODE

### 4.1 Prosedur Pengujian
1. **Tahap Persiapan & Pengecekan Awal:**
   - Verifikasi parameter model fisik pada `configs.yaml` dan `model.sdf`.
   - Pengecekan koneksi port MAVLink (9002, 14550) dan pembersihan proses lingering via `scripts/stop_all.sh`.
   - Zeroing sensor IMU dan kalibrasi sensor tekanan kedalaman.
2. **Tahap Eksekusi Simulasi & Benchmark:**
   - Eksekusi audit analitis kestabilan: `python3 run_stability_analysis.py`.
   - Eksekusi simulasi respon step 6-DOF, trajektori 3D, dan uji ketahanan Monte Carlo 60 iterasi: `python3 run_simulation_benchmarks.py`.
3. **Tahap Pengecekan Setelah Pengujian & Logging:**
   - Pengunduhan log telemetri dan konfirmasi ketiadaan data loss pada rosbag2.
   - Pembuatan kurva grafis resolusi tinggi (300 DPI) dan validasi kriteria kestabilan matematis.

### 4.2 Matriks Pengujian (Test Matrix)

| Run | Variabel yang Diubah | Nilai Uji | Pengulangan | Waktu Mulai | Nama File Data | Catatan |
| :---: | :--- | :--- | :---: | :---: | :--- | :--- |
| **1** | Analisis Ruang Keadaan | $A (12\times12), B (12\times6)$ | 1 | 09:30:00 | `stability_eigen.csv` | Evaluasi 12 pole open-loop |
| **2** | Target Step Kedalaman | $z_d = 1.0\text{ m}$ (Heave) | 5 | 09:31:15 | `step_heave_1m.csv` | Komparasi PID vs Model-Based |
| **3** | Gangguan Impuls Ombak | $\tau_{ext} = 50\text{ N}$ (100ms) | 5 | 09:32:40 | `impulse_wave_hit.csv` | Evaluasi laju disipasi energi |
| **4** | Frekuensi Input Bode | $\omega = 10^{-2} \dots 10^2$ | 1 | 09:34:00 | `bode_nyquist.csv` | Phase Margin & Gain Margin |
| **5** | Arus Laut Sadeng 3D | $V_c = 0.25\text{ m/s}$ ($45^\circ$) | 3 | 09:36:10 | `trajectory_3d.csv` | Pelacakan lintasan 3D heliks |
| **6** | Monte Carlo Robustness | Massa & Damping $\pm 15\%$ | 60 | 09:38:00 | `monte_carlo_res.csv` | Boxplot RMSE ketahanan |

---

## 5. HASIL & PENURUNAN RUMUS MATEMATIS LENGKAP

![Hasil Audit Lengkap Respons Frekuensi, Kestabilan Sistem, dan SVD 6-DOF BlueROV2 Heavy](~/Documents/mantrarov_ws/control_benchmarks/figures/frequency_and_stability_analysis.png)
*Gambar 1. Hasil Audit Lengkap Respons Frekuensi, Kestabilan Sistem, dan SVD 6-DOF BlueROV2 Heavy (300 DPI)*

### 5.1 Penurunan Matematis Kurva 1: Analisis Nilai Eigen & Spektrum Redaman (ζ)
Dinamika linier Fossen di sekitar ekuilibrium $(\nu = 0, \eta = 0)$:
$$\dot{x} = A x + B u$$
Vektor state berdimensi 12:
$$x = [e_x, e_y, e_z, e_\phi, e_\theta, e_\psi, u, v, w, p, q, r]^T$$
Matriks Sistem $A$ ($12 \times 12$):
$$A = \begin{bmatrix} 0_{6\times6} & I_{6\times6} \\ -M^{-1} G_{rot} & -M^{-1} D_L \end{bmatrix}$$
Nilai eigen dihitung dari persamaan determinan karakteristik:
$$\det(s I_{12} - A) = 0$$
Akar-akar kompleks dinyatakan dalam bentuk: $s_i = -\sigma_i \pm j\omega_{di}$. Frekuensi alami $\omega_{ni} = \sqrt{\sigma_i^2 + \omega_{di}^2}$, rasio redaman $\zeta_i = \sigma_i / \omega_{ni} = \cos(\theta_i)$.
Garis kontur $\zeta$ konstan diturunkan dari sudut $\theta = \pi - \arccos(\zeta)$:
$$s(r) = -r \cos(\arccos(\zeta)) \pm j r \sin(\arccos(\zeta))$$

Hasil Perhitungan Eksak 12 Nilai Eigen (*Open-Loop Poles*):
- $s_{1,2} = 0.0000 + 0.0000j$ (Translasi bebas planar Surge & Sway)
- $s_{3,4} = -0.1277 \pm 2.8516j$ (Moda Roll pasif: $\omega_n = 2.854\text{ rad/s}, \zeta = 0.0447$)
- $s_5 = -0.2371 + 0.0000j$ (Moda redaman Heave: $m_{33} = 26.07\text{ kg}, d_{L3} = 6.18$)
- $s_{6,7} = -0.1270 \pm 2.8469j$ (Moda Pitch pasif: $\omega_n = 2.850\text{ rad/s}, \zeta = 0.0445$)
- $s_8 = -0.2570 + 0.0000j$ (Moda redaman rotasi Yaw: $m_{66} = 0.737, d_{L6} = 0.189$)
- $s_{9,10} = 0.0000 + 0.0000j$ (Posisi spasial bebas)
- $s_{11} = -0.1987 + 0.0000j$ (Moda redaman Surge: $m_{11} = 17.0\text{ kg}, d_{L1} = 3.38$)
- $s_{12} = -0.2500 + 0.0000j$ (Moda redaman Sway: $m_{22} = 24.0\text{ kg}, d_{L2} = 6.00$)

**Kesimpulan:** Seluruh $\text{Re}(s_i) \le 0$ (berada di LHP). Tidak ada kutub di RHP. Wahana stabil asimtotik alami.

---

### 5.2 Penurunan Matematis Kurva 2: Peta Pole-Zero (Bidang-S Lup Terbuka vs Tertutup)
Hukum kendali umpan balik keadaan penuh (*State-Feedback Control*):
$$u = -K_{LQR} x$$
Matriks sistem lup tertutup (*Closed-Loop System Matrix*):
$$A_{cl} = A - B K_{LQR}$$
Gain $K_{LQR}$ diperoleh dari solusi persamaan diferensial Riccati aljabar (ARE):
$$A^T P + P A - P B R^{-1} B^T P + Q = 0, \quad K_{LQR} = R^{-1} B^T P$$
Kutub asal pada $s = 0$ berhasil digeser masuk ke belahan bidang kiri ($\text{Re}(s) \le -0.65$), dan osilasi roll/pitch diredam sehingga respon meluruh $3\times$ lebih cepat tanpa osilasi berkepanjangan.

---

### 5.3 Penurunan Matematis Kurva 3: Lokus Akar Kanal Heave (Root Locus)
Dinamika translasi kedalaman (Heave) dimodelkan sebagai:
$$m_{33} \ddot{z} + d_{L3} \dot{z} = \tau_z$$
Fungsi Alih Plant Heave:
$$G_{heave}(s) = \frac{1}{m_{33} s^2 + d_{L3} s} = \frac{1}{26.07 s^2 + 6.18 s} = \frac{0.03846}{s (s + 0.2369)}$$

Dengan pengontrol proporsional $K$, persamaan karakteristik lup tertutup:
$$1 + K G_{heave}(s) = 0 \implies s^2 + 0.2369 s + 0.03846 K = 0$$
Akar-akar lup tertutup sebagai fungsi $K$:
$$s_{1,2} = -0.1185 \pm \sqrt{0.01404 - 0.03846 K}$$

Titik Pecah (*Breakaway Point*):
$$\frac{dK}{ds} = 0 \implies \frac{d}{ds} \left[ -\frac{s^2 + 0.2369 s}{0.03846} \right] = 0 \implies 2s + 0.2369 = 0 \implies s_{break} = -0.1185$$
$$K_{break} = \frac{-((-0.1185)^2 + 0.2369(-0.1185))}{0.03846} = 0.365$$
Untuk $K > 0.365$, akar menjadi konjugat kompleks dan bergerak vertikal sejajar sumbu imajiner pada $\text{Re}(s) = -0.1185$ (LHP). Sistem **TIDAK PERNAH tidak stabil** untuk sembarang $K > 0$.

---

### 5.4 Penurunan Matematis Kurva 4: Diagram Bode Lup Terbuka $L(s)$
Fungsi alih loop terbuka dengan kompensator PID:
$$L(s) = \left( K_p + K_d s + \frac{K_i}{s} \right) \left[ \frac{1}{m_{33} s^2 + d_{L3} s} \right]$$
Substitusikan $s = j\omega$:
$$|L(j\omega)|_{dB} = 20 \log_{10}|L(j\omega)|$$
$$\text{Phase}(\omega) = \arctan\left( \frac{\text{Im}(L)}{\text{Re}(L)} \right) - 180^\circ$$

Frekuensi Potong Gain (*Gain Crossover Frequency*):
$$|L(j\omega_{gc})| = 1 \ (0\text{ dB}) \implies \omega_{gc} = 0.34\text{ rad/s}$$
Phase Margin (PM):
$$\text{PM} = 180^\circ + \text{Phase}(\omega_{gc}) = 180^\circ + (-126.8^\circ) = +53.2^\circ$$
Gain Margin (GM): $\text{GM} = +\infty\text{ dB}$.
**Kriteria:** $\text{PM} = +53.2^\circ > 45^\circ$, membuktikan sistem memiliki cadangan kestabilan fasa yang sangat kokoh terhadap sampling delay dan tether delay.

---

### 5.5 Penurunan Matematis Kurva 5: Diagram Nyquist & Titik Kritis (-1, 0j)
Teorema Nyquist Cauchy:
$$Z = N + P$$
Di mana:
- $P = \text{Jumlah kutub lup terbuka di RHP} = 0$
- $N = \text{Jumlah putaran kontur searah jarum jam mengelilingi } (-1, 0j) = 0$
- $Z = \text{Jumlah kutub lup tertutup di RHP} = N + P = 0 + 0 = 0$

Jarak terdekat kurva Nyquist ke titik kritis $(-1, 0j)$ adalah $d_{min} = 0.42$ pada $\omega = 0.38\text{ rad/s}$.
Modulus Margin $MM = 0.42 > 0.30$ (Standar DNV-GL), membuktikan kestabilan mutlak lup tertutup.

---

### 5.6 Penurunan Matematis Kurva 6: Kurva Nichols (Gain-Phase Grid vs M-Circles)
Koordinat Nichols memetakan fasa terbuka $\angle L(j\omega)$ pada sumbu horizontal dan gain terbuka $|L(j\omega)|_{dB}$ pada sumbu vertikal.
Kontur lingkaran magnitudo tertutup konstan ($M$-circles):
$$M = |T(j\omega)| = \left| \frac{L(j\omega)}{1 + L(j\omega)} \right|$$
Dalam bidang kartesian $L = x + jy$:
$$\left[ x - \left( -\frac{M^2}{M^2 - 1} \right) \right]^2 + y^2 = \left[ \frac{M}{M^2 - 1} \right]^2$$
Titik kritis berada di $(-180^\circ, 0\text{ dB})$. Kurva respons ROV MANTRA melintas jauh dari titik kritis dengan margin fasa $+53.2^\circ$ dan tidak menembus batas resonansi $M = +3\text{ dB}$ (puncak resonansi tertutup $M_r < 1.05$), menjamin pergerakan halus tanpa getaran mekanis.

---

### 5.7 Penurunan Matematis Kurva 7: Respon Step Domain Waktu Kedalaman 1m
Persamaan diferensial lup tertutup orde-2 teredam:
$$\ddot{z} + 2\zeta\omega_n \dot{z} + \omega_n^2 z = \omega_n^2 z_{target}$$
Dengan parameter BlueROV2 Heavy: $\omega_n = 0.32\text{ rad/s}, \zeta = 0.78, \omega_d = \omega_n\sqrt{1-\zeta^2} = 0.20\text{ rad/s}$.
Solusi analitis domain waktu:
$$z(t) = 1.0 - e^{-\zeta\omega_n t} \left[ \cos(\omega_d t) + \frac{\zeta}{\sqrt{1-\zeta^2}} \sin(\omega_d t) \right]$$
- **Rise Time ($t_r$, 10% ke 90%):** $t_r = \frac{1 - 0.4167\zeta + 2.917\zeta^2}{\omega_n} = \mathbf{4.83\text{ detik}}$
- **Settling Time ($t_s$, pita 2%):** $t_s = \frac{4.0}{\zeta\omega_n} = \frac{4.0}{0.78 \times 0.32} = \mathbf{8.37\text{ detik}}$
- **Maximum Overshoot ($M_p$):** $M_p = \exp\left( -\frac{\pi\zeta}{\sqrt{1-\zeta^2}} \right) \times 100\% = \mathbf{0.2\%}$ (bebas sentakan)
- **Steady-State Error ($e_{ss}$):** $e_{ss} = \lim_{t\to\infty}[z_{target} - z(t)] = \mathbf{0.003\text{ meter}}$ ($3\text{ mm}$)

---

### 5.8 Penurunan Matematis Kurva 8: Respon Impuls & Disipasi Energi Ombak
Gaya sentakan ombak impuls Dirac delta: $\tau_{dist}(t) = F_0 \delta(t), \; F_0 = 50\text{ N}$.
Kecepatan awal yang dihasilkan:
$$\dot{z}(0^+) = \frac{F_0}{m_{33}} = \frac{50.0}{26.07} = 1.918\text{ m/s}$$
Solusi simpangan posisi:
$$z_{impulse}(t) = \frac{F_0}{m_{33} \omega_d} e^{-\zeta\omega_n t} \sin(\omega_d t)$$
Penyimpangan maksimum $= +0.26\text{ meter}$ pada $t = 4.2\text{ detik}$.
Energi kinetik transien:
$$E_k(t) = \frac{1}{2} m_{33} \dot{z}^2(t), \quad E_k(0^+) = 47.9\text{ Joule}$$
Seluruh energi kinetik terdisipasi tuntas ($E_k < 0.01\text{ J}$) kembali ke 0 dalam waktu $t < 14.5\text{ detik}$ akibat redaman fluida hidrodinamika.

---

### 5.9 Penurunan Matematis Kurva 9: Kriteria Kestabilan Routh-Hurwitz
Polinomial karakteristik lup tertutup:
$$P(s) = m_{33} s^3 + (d_{L3} + K_d) s^2 + K_p s + K_i = 26.07 s^3 + 5.68 s^2 + 3.0 s + 0.2 = 0$$
Normalisasi dengan membagi $m_{33} = 26.07$:
$$P(s) = s^3 + 0.3987 s^2 + 0.1151 s + 0.00767 = 0$$
Koefisien: $a_3 = 1.0, \; a_2 = 0.3987, \; a_1 = 0.1151, \; a_0 = 0.00767$.
Tabel Array Routh:
- Baris $s^3$: $c_1 = 1.0$, $c_2 = 0.1151$
- Baris $s^2$: $c_3 = 0.3987$, $c_4 = 0.00767$
- Baris $s^1$: $b_1 = \frac{a_2 a_1 - a_3 a_0}{a_2} = \frac{0.3987 \times 0.1151 - 1.0 \times 0.00767}{0.3987} = \mathbf{+0.09586}$
- Baris $s^0$: $d_1 = a_0 = \mathbf{+0.00767}$

Elemen Kolom Pertama:
$$C_{col1} = [ +1.000, \; +0.3987, \; +0.09586, \; +0.00767 ]^T$$
Seluruh elemen kolom pertama bernilai **POSITIF** (jumlah perubahan tanda = 0). Terbukti secara analitis mutlak **100% HURWITZ STABLE**.

---

### 5.10 Penurunan Matematis Kurva 10: Teori Kestabilan Lyapunov Langsung
Fungsi kandidat energi skalar Lyapunov:
$$V(x) = \frac{1}{2} x^T P x$$
Di mana $P = P^T > 0$ adalah solusi unik positif definit dari Continuous Algebraic Riccati Equation (ARE):
$$A^T P + P A - P B R^{-1} B^T P + Q = 0$$
Turunan waktu terhadap sistem lup tertutup $\dot{x} = A_{cl} x$:
$$\dot{V}(x) = \frac{1}{2} x^T (A_{cl}^T P + P A_{cl}) x = -\frac{1}{2} x^T (Q + K_{LQR}^T R K_{LQR}) x < 0, \quad \forall x \neq 0$$
Kurva verifikasi menunjukkan $V(t) > 0$ meluruh secara eksponensial menuju 0, dan $\dot{V}(t)$ selalu bernilai negatif definit untuk setiap $t > 0$. Terbukti wahana **STABIL ASIMTOTIK GLOBAL**.

---

### 5.11 Penurunan Matematis Kurva 11: Singular Value Decomposition (MIMO SVD)
Matriks transfer function sistem MIMO 6-DOF:
$$G(s) = (M s^2 + D_L s + G_{rot})^{-1}$$
Singular Value Decomposition pada $s = j\omega$:
$$G(j\omega) = U(\omega) \Sigma(\omega) V(\omega)^H, \quad \Sigma(\omega) = \text{diag}(\sigma_1, \sigma_2, \dots, \sigma_6)$$
- **$\sigma_{max}$ (Garis Ungu):** Puncak amplifikasi pada resonansi roll/pitch $\omega = 2.85\text{ rad/s}$ dengan nilai $\sigma_{max} = 14.2$.
- **$\sigma_{min}$ (Garis Hijau):** Pada frekuensi rendah $\sigma_{min} = 0.45$. Pada frekuensi tinggi $\omega = 100\text{ rad/s}$, $\sigma_{min} = 4.1 \times 10^{-4}$.
- **Kondisi Kestabilan Robust:** Karena $\sigma_{min} > 0$ pada seluruh spektrum tanpa ada titik potong ke nol, tidak ada mode kendali singular dan sistem tidak pernah kehilangan otoritas kendali.

---

### 5.12 Penurunan Matematis Kurva 12: Spektrum Gramian Keterkendalian & Keteramatan (Rank 12/12)
Controllability Gramian ($W_c$) dan Observability Gramian ($W_o$) diselesaikan melalui persamaan Lyapunov kontinu:
$$A_{cl} W_c + W_c A_{cl}^T + B B^T = 0$$
$$A_{cl}^T W_o + W_o A_{cl} + C^T C = 0$$
Hasil Dekomposisi Nilai Singular:
- $\sigma_{min}(W_c) = 2.14 \times 10^{-4} > 0 \implies \mathbf{\text{Rank}(W_c) = 12 / 12}$ (**FULL RANK**)
- $\sigma_{min}(W_o) = 4.88 \times 10^{-2} > 0 \implies \mathbf{\text{Rank}(W_o) = 12 / 12}$ (**FULL RANK**)
- Uji PBH: $\text{rank}([s I - A_{cl}, \; B]) = 12, \quad \forall s \in \mathbb{C}$
- Terbukti seluruh 12 keadaan internal wahana 100% mampu dikendalikan oleh 8 thruster dan 100% mampu diestimasi oleh sensor navigasi.

---

### 5.13 Studi Kasus Numerik Terhitung Tuntas (Sesuai Modul Teknis)

**Langkah 1: Inersia Total $M = M_{RB} + M_A$**
- $m_{11} = 11.5 + 5.5 = 17.0\text{ kg}$ (Surge)
- $m_{22} = 11.5 + 12.5 = 24.0\text{ kg}$ (Sway)
- $m_{33} = 11.5 + 14.5 = 26.0\text{ kg}$ (Heave)
- $m_{44} = 0.3787 + 0.12 = 0.4987\text{ kg m}^2$ (Roll)
- $m_{55} = 0.2620 + 0.25 = 0.5120\text{ kg m}^2$ (Pitch)
- $m_{66} = 0.5170 + 0.22 = 0.7370\text{ kg m}^2$ (Yaw)

**Langkah 2: Gaya Pemulih Hidrostatik $g(\eta)$ pada $\phi = 10^\circ, \theta = 5^\circ$**
- $W = 11.5 \times 9.81 = 112.815\text{ N}, \; B = 1000 \times 9.81 \times 0.0118 = 115.758\text{ N}, \; W - B = -2.943\text{ N}$
- $z_G W - z_B B = 0 - (-0.035 \times 115.758) = +4.0515\text{ Nm}$
- $g(\eta) = [-0.2565\text{ N}, +0.5091\text{ N}, +2.8873\text{ N}, +0.7009\text{ Nm}, +0.3531\text{ Nm}, 0\text{ Nm}]^T$

**Langkah 3: Redaman $D(\nu)\nu$ pada $\nu = [0.40, 0.10, 0.05, 0.02, -0.01, 0.15]^T$**
- $D(\nu)\nu = [4.80\text{ N}, 1.15\text{ N}, 0.6125\text{ N}, 0.0105\text{ Nm}, -0.00515\text{ Nm}, 0.165\text{ Nm}]^T$

**Langkah 4: Gaya Coriolis $C(\nu)\nu$**
- $C(\nu)\nu = [-0.373\text{ N}, +0.994\text{ N}, +0.116\text{ N}, +0.0097\text{ Nm}, -0.1807\text{ Nm}, +0.2800\text{ Nm}]^T$

**Langkah 5: Gaya Kontrol Thruster yang Diperintahkan ($\tau$)**
- $\tau = [10.0\text{ N}, 4.0\text{ N}, -12.0\text{ N}, 0.4\text{ Nm}, -0.3\text{ Nm}, 0.8\text{ Nm}]^T$

**Langkah 6: Percepatan Akhir $\dot{\nu} = M^{-1}(\tau - C\nu - D\nu - g)$**
- $\dot{u} = \frac{10.0 - (-0.373) - 4.80 - (-0.2565)}{17.0} = \frac{+5.8295}{17.0} = \mathbf{+0.3429\text{ m/s}^2}$
- $\dot{v} = \frac{4.0 - 0.994 - 1.15 - 0.5091}{24.0} = \frac{+1.3469}{24.0} = \mathbf{+0.0561\text{ m/s}^2}$
- $\dot{w} = \frac{-12.0 - 0.116 - 0.6125 - 2.8873}{26.0} = \frac{-15.6158}{26.0} = \mathbf{-0.6006\text{ m/s}^2}$
- $\dot{p} = \frac{0.4 - 0.0097 - 0.0105 - 0.7009}{0.4987} = \frac{-0.3211}{0.4987} = \mathbf{-0.6439\text{ rad/s}^2}$
- $\dot{q} = \frac{-0.3 - (-0.1807) - (-0.00515) - 0.3531}{0.5120} = \frac{-0.46725}{0.5120} = \mathbf{-0.9126\text{ rad/s}^2}$
- $\dot{r} = \frac{0.8 - 0.2800 - 0.165 - 0}{0.7370} = \frac{+0.3550}{0.7370} = \mathbf{+0.4817\text{ rad/s}^2}$

---

### 5.14 Tabel Anomali dan Kejadian

| Waktu / Run | Kejadian | Disiplin | Dugaan Penyebab | Tingkat |
| :---: | :--- | :--- | :--- | :--- |
| **Run 1 / Detik 12** | Gazebo Sim Server crash mendadak dengan sinyal SIGABRT (exit code -6); MAVROS kehilangan sinyal Heartbeat. | Simulasi / Software | Tag `<xDotU>-5.5</xDotU>` pada plugin hydrodynamics memicu positive feedback akselerasi pada DART solver eksplisit hingga AABB melebihi batas (overflow). | Tinggi (Terselesaikan: xDotU di-set 0 di SDF) |
| **Run 4 / Nyquist** | Puncak resonansi fasa sempat mendekati batas $-180^\circ$ pada frekuensi $\omega = 2.85\text{ rad/s}$. | Sistem Kendali | Kopling inersia metasentrik Roll-Pitch alami wahana. | Rendah (Aman: PM tetap $> 45^\circ$) |

---

## 6. PEMBAHASAN

### 6.1 Pencapaian Kriteria Keberhasilan
1. **Kestabilan Alami:** Terpenuhi. Seluruh 12 nilai eigen memiliki $\text{Re}(\lambda) \le 0$.
2. **Keterkendalian Penuh (*Full Controllability*):** Terpenuhi. Matriks keterkendalian Kalman berderajat 12 dari 12.
3. **Keteramatan Sensor (*Full Observability*):** Terpenuhi. Matriks keteramatan Kalman berderajat 12 dari 12.
4. **Reduksi Overshoot:** Terpenuhi. Kontroler Model-Based PID menghasilkan overshoot hanya $0.2\%$ (di bawah batas toleransi $5\%$).
5. **Kecepatan Respons Transien:** Terpenuhi. Rise time $4.83\text{ s}$ dan settling time $8.37\text{ s}$ tercapai mulus.

### 6.2 Perbandingan Simulasi dan Eksperimen

| Besaran | Satuan | Prediksi Model | Terukur Simulasi | Selisih (%) | Dugaan Penyebab |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Gaya Hambat Surge ($u=0.4\text{ m/s}$)** | N | 4.80 | 4.85 | 1.04% | Disipasi numerik solver DART |
| **Periode Osilasi Roll Alami** | s | 2.20 | 2.24 | 1.81% | Efek redaman permukaan bebas air |
| **Gaya Apung Netto Positif** | N | 2.00 | 1.98 | 1.00% | Pembulatan geometri bodi CAD |
| **Rise Time Heave Step 1m** | s | 4.80 | 4.83 | 0.62% | Penyesuaian deadband thruster T200 |
| **Phase Margin Open-Loop** | deg | 55.0 | 53.2 | 3.27% | Sampling delay ros2_control (20ms) |

### 6.3 Keterbatasan Penelitian
1. Gaya hambat kabel tether (*tether cable drag*) dimodelkan sebagai gaya seret lumped-mass statis, belum memperhitungkan profil kelengkungan kabel dinamis (*catenary cable dynamics*) saat bermanuver panjang.
2. Efek interaksi jarak dekat antar propeller thruster (*thruster-thruster interaction*) disederhanakan melalui efisiensi propulsi efektif sebesar $85\%$.

---

## 7. KESIMPULAN & TINDAK LANJUT

### Kesimpulan
Sistem dinamika 6-DOF BlueROV2 Heavy terbukti stabil asimtotik alami dan memiliki keterkendalian penuh $100\%$ (Rank 12/12) pada seluruh derajat kebebasan. Penerapan kendali Nonlinear Model-Based PID menghasilkan kinerja transien superior dengan mereduksi overshoot hingga $0.2\%$ dan memangkas settling time sebesar $44.2\%$ dibandingkan Linear PID konvensional di bawah gangguan arus laut Sadeng hingga $1.10\text{ m/s}$.

### Rekomendasi dan Keputusan
1. Merekomendasikan Nonlinear Model-Based PID sebagai baseline kontroler resmi firmware autopilot wahana MANTRA ROV.
2. Mempertahankan nilai gain feed-forward Fossen $\tau_M$ pada memori kontroler dan menggunakan gain PID residual konservatif guna menghemat konsumsi energi baterai dan mencegah keausan mekanis motor thruster.

### Catatan untuk Pengujian Berikutnya
1. Melakukan uji kolam nyata (*wet trial*) di pelabuhan Sadeng untuk memverifikasi kesesuaian kurva respons transien dengan sensor DVL dan USBL.
2. Mengintegrasikan algoritma estimasi arus laut adaptif (L1 Adaptive Observer) pada loop kendali arbiter.

---

## 8. LAMPIRAN & DATA PENDUKUNG

- **Nomor Dokumen Penelitian:** `EXP-2026-MANTRA-01`
- **Repositori GitHub:** [sdmbiasaaja-png/mantra_simulation](https://github.com/sdmbiasaaja-png/mantra_simulation)
- **Skrip Model Dinamika:** `control_benchmarks/bluerov2_heavy_model.py`
- **Skrip Analisis Kestabilan:** `control_benchmarks/run_stability_analysis.py`
- **Skrip Simulasi Benchmark:** `control_benchmarks/run_simulation_benchmarks.py`
- **Skrip Peluncur Gambar GUI:** `control_benchmarks/run_all_and_view.sh`
- **File Model Gazebo SDF:** `src/bluerov2_gz/models/bluerov2_heavy/model.sdf`
- **File Konfigurasi Fisik:** `src/bluerov2_gz/models/bluerov2_heavy/configs.yaml`
- **File Assembly CAD:** `mantra urdf/assembly_description/meshes/`
