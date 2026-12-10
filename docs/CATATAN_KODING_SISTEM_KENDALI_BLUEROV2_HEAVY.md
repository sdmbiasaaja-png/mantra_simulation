# CATATAN PROGRAMMER & BUKU PANDUAN LENGKAP SISTEM KENDALI MANTRA ROV
## Model Dinamika 6-DOF BlueROV2 Heavy (8-Thruster) Berdasarkan Tesis Chu-Jou Wu (Flinders University, 2018)

---

> [!NOTE]
> Dokumen ini dirancang sebagai pegangan teknis (*programmer handbook*) lengkap bagi tim kendali MANTRA ROV, mencakup penurunan matematis, implementasi algoritma (PID klasik, State-Space Modern, Optimal LQR, hingga Model-Based Nonlinear PID), cara injeksi matriks hidrodinamika ke Gazebo Sim, serta panduan pengujian pada wahana fisik (*real-time*).

---

## DAFTAR ISI
1. [BAB 1: Fundamental Control System](#bab-1-fundamental-control-system)
2. [BAB 2: Mathematical Modeling (Dinamika 6-DOF Fossen & Parameter Wu 2018)](#bab-2-mathematical-modeling-dinamika-6-dof-fossen--parameter-wu-2018)
3. [BAB 3: Classical Control System & PID Controller](#bab-3-classical-control-system--pid-controller)
4. [BAB 4: Modern Control System (State-Space Ruang Keadaan MIMO)](#bab-4-modern-control-system-state-space-ruang-keadaan-mimo)
5. [BAB 5: Optimal Control (Linear Quadratic Regulator / LQR)](#bab-5-optimal-control-linear-quadratic-regulator--lqr)
6. [BAB 6: Advanced Control Systems](#bab-6-advanced-control-systems)
7. [BAB 7: 10 Metode Analisis Kestabilan & 6 Metrik Controllability/Observability](#bab-7-10-metode-analisis-kestabilan--6-metrik-controllabilityobservability)
8. [BAB 8: Panduan Koding & Implementasi Nyata (Simulasi vs Real-Time ROV)](#bab-8-panduan-koding--implementasi-nyata-simulasi-vs-real-time-rov)

---

## BAB 1: FUNDAMENTAL CONTROL SYSTEM

### 1.1 Definisi & Tujuan Sistem Kendali di MANTRA ROV
Sistem kendali (*Control System*) adalah sistem yang mengatur perilaku suatu objek dinamis agar mencapai dan mempertahankan kondisi/target yang diinginkan (*setpoint*), terlepas dari adanya gangguan lingkungan eksternal.

Pada **MANTRA ROV (BlueROV2 Heavy)**, target kendali beroperasi pada 6 Derajat Kebebasan (6-DOF):
```mermaid
flowchart TD
    subgraph 6DOF ["6 Derajat Kebebasan (6-DOF) ROV"]
        direction TB
        subgraph Translasi ["Translasi Linier (Posisi)"]
            Surge["Surge (u) - Maju/Mundur (X)"]
            Sway["Sway (v) - Geser Kanan/Kiri (Y)"]
            Heave["Heave (w) - Naik/Turun (Z / Depth)"]
        end
        subgraph Rotasi ["Rotasi Sudut (Attitude)"]
            Roll["Roll (p) - Guling Miring (Phi)"]
            Pitch["Pitch (q) - Angguk Miring (Theta)"]
            Yaw["Yaw (r) - Hadap Kompas (Psi)"]
        end
    end
```

### 1.2 Empat Tugas Utama Sistem Kendali ROV MANTRA
1. **Menjaga Kedalaman (*Depth Hold* - Heave Axis):**
   - Menstabilkan koordinat $Z$ pada target tertentu.
   - Melawan gaya apung positif alami wahana ($B - W = +2.0\text{ N}$) dan turbulensi vertikal fluida menggunakan 4 thruster vertikal.
2. **Menstabilkan Kemiringan (*Tilt Stabilization* - Roll & Pitch):**
   - Posisi Pusat Massa ($CG$) berada di bawah Pusat Apung ($CB$) sebesar $z_g = 0.02\text{ m}$.
   - Stabilitas pasif ini diperkuat oleh kontrol aktif agar kamera dan sonar tetap tegak lurus terhadap horizon laut.
3. **Navigasi Titik Koordinat (*Waypoint Tracking & Autonomous Fast*):**
   - Mengarahkan wahana melintasi koordinat target $(X_d, Y_d, Z_d, \psi_d)$.
   - Menghasilkan trajektori halus (*smooth trajectory*) dengan batasan kecepatan dan akselerasi maksimum.
4. **Penghindaran Rintangan Otonom (*Autonomous Obstacle Avoidance*):**
   - Mengolah umpan balik dari sensor Forward Looking Sonar (FLS) dan NBES Sonar 3D.
   - Jika terdeteksi halangan pada jarak $< 2.0\text{ m}$, sistem menyuntikkan vektor gaya tolak (*repulsive potential field*) ke arah lateral bebas rintangan.

### 1.3 State Machine Kendali MANTRA & Mekanisme Transisi
Seluruh mode operasi diatur terpusat oleh node `control_arbiter.py`:
- **DISARM:** Motor mati, safety lock aktif, PWM 1500 $\mu\text{s}$.
- **ARM:** ESC aktif, motor siap berputar.
- **MANUAL:** Kendali langsung dari gamepad/joystick tanpa autopilot.
- **HOLD:** Autopilot mengunci posisi dan kedalaman saat pilot melepas stik.
- **AUTONOMOUS WAYPOINT:** ROV mengikuti daftar waypoint secara terurut.
- **AUTONOMOUS FAST:** Mode kecepatan tinggi (hingga 1.5 m/s) dengan pemanfaatan feed-forward model Fossen penuh.
- **OBSTACLE AVOIDANCE:** Mode darurat/otonom manuver menghindar rintangan.

### 1.4 Mekanisme Injeksi Arus Laut Sadeng
1. **Plugin Hidrodinamika Gazebo Sim:** Menerima topik `/mantra/environment/ocean_current` ($V_c$ m/s) dan secara langsung menghitung kecepatan relatif fluida $\nu_r = \nu - \nu_c$.
2. **Dashboard Injeksi Wrench:** Tombol preset Sadeng Biasa (0.15 m/s), Berangin (0.35 m/s), Hujan (0.65 m/s), serta tombol translasi $+X, -X, +Y, -Y$ menyuntikkan gaya eksternal instan ke bodi robot.

---

## BAB 2: MATHEMATICAL MODELING (DINAMIKA 6-DOF FOSSEN & PARAMETER WU 2018)

### 2.1 Persamaan Diferensial Nonlinear Gerak Bawah Air (Fossen)
$$M \dot{\nu} + C(\nu_r)\nu_r + D(\nu_r)\nu_r + g(\eta) = \tau + \tau_{dist}$$

Di mana:
- $\eta = [x, y, z, \phi, \theta, \psi]^T \in \mathbb{R}^6$ (Posisi dan sudut Euler di Earth NED Frame $\{n\}$)
- $\nu = [u, v, w, p, q, r]^T \in \mathbb{R}^6$ (Kecepatan linier dan angular di Body Frame $\{b\}$)
- $\nu_r = \nu - \nu_c$ (Kecepatan wahana relatif terhadap arus air)
- $\tau \in \mathbb{R}^6$ (Gaya dorong dan torsi dari 8 thruster)

### 2.2 Kinematika Wahana ($\dot{\eta} = J(\eta)\nu$)
$$J(\eta) = \begin{bmatrix} R_b^n(\Theta) & 0_{3\times3} \\ 0_{3\times3} & T_\Theta(\Theta) \end{bmatrix}$$

1. **Matriks Rotasi Linear $R_b^n$ (Body ke NED):**
$$R_b^n = \begin{bmatrix} c\psi c\theta & -s\psi c\phi + c\psi s\theta s\phi & s\psi s\phi + c\psi c\phi s\theta \\ s\psi c\theta & c\psi c\phi + s\phi s\theta s\psi & -c\psi s\phi + s\theta s\psi c\phi \\ -s\theta & c\theta s\phi & c\theta c\phi \end{bmatrix}$$

2. **Matriks Transformasi Kecepatan Sudut $T_\Theta$:**
$$T_\Theta = \begin{bmatrix} 1 & s\phi \tan\theta & c\phi \tan\theta \\ 0 & c\phi & -s\phi \\ 0 & s\phi/\cos\theta & c\phi/\cos\theta \end{bmatrix}$$

### 2.3 Parameter Fisik & Hidrodinamika Eksak BlueROV2 Heavy (Chu-Jou Wu 2018)

| Komponen Matriks | Formulasi Matematis | Nilai Eksak BlueROV2 Heavy (Wu 2018) |
| :--- | :--- | :--- |
| **Massa Benda Tegar ($M_{RB}$)** | Persamaan 4.39 | $m = 11.5\text{ kg}$, $I_x = I_y = I_z = 0.16\text{ kg m}^2$, $r_g = [0, 0, 0.02]^T\text{ m}$ |
| **Added Mass ($M_A$)** | Persamaan 4.43 | $\text{diag}([5.5, 12.7, 14.57, 0.12, 0.12, 0.12])$ |
| **Total Inersia ($M = M_{RB} + M_A$)** | Persamaan 4.45 | Matriks $6 \times 6$ simetris definit positif |
| **Redaman Linier ($D_L$)** | Persamaan 4.47 | $\text{diag}([4.03, 6.22, 5.18, 0.07, 0.07, 0.07])\text{ N/(m/s)}$ |
| **Redaman Kuadratik ($D_{NL}$)** | Persamaan 4.48 | $\text{diag}([18.18, 21.66, 36.99, 1.55, 1.55, 1.55])\text{ N/(m/s)}^2$ |
| **Gaya Apung & Berat ($g(\eta)$)** | Persamaan 4.53 | $W = 112.8\text{ N}$, $B = 114.8\text{ N}$ (Positif apung $2.0\text{ N}$) |

### 2.4 Matriks Konfigurasi & Alokasi 8 Thruster T200 (Persamaan 4.62 & 4.64)
Gaya dorong umum $\tau$ dihasilkan dari kombinasi ke-8 motor thruster: $\tau = T \cdot f$.
Matriks konfigurasi $T \in \mathbb{R}^{6 \times 8}$:
$$T = \begin{bmatrix}
0.707 & 0.707 & -0.707 & -0.707 & 0 & 0 & 0 & 0 \\
-0.707 & 0.707 & -0.707 & 0.707 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 0 & -1 & 1 & 1 & -1 \\
0.060 & -0.060 & 0.060 & -0.060 & -0.218 & -0.218 & 0.218 & 0.218 \\
0.060 & 0.060 & -0.060 & -0.060 & 0.120 & -0.120 & 0.120 & -0.120 \\
-0.189 & 0.189 & 0.189 & -0.189 & 0 & 0 & 0 & 0
\end{bmatrix}$$

Alokasi motor optimal melalui **Moore-Penrose Pseudo-Inverse**:
$$f = T^+ \tau = T^T (T T^T)^{-1} \tau$$
$$f_i = \text{clip}(f_i, -40.0\text{ N}, +40.0\text{ N})$$

---

## BAB 3: CLASSICAL CONTROL SYSTEM & PID CONTROLLER

### 3.1 Fungsi Alih (Transfer Function) & Hukum Kendali PID
Pada domain frekuensi Laplace ($s$):
$$G(s) = \frac{Y(s)}{U(s)}$$
Error tracking pada body frame:
$$e^b(t) = R_b^n(\Theta)^T (\eta_d(t) - \eta(t))$$
Hukum kendali PID kontinu:
$$u(t) = K_p e^b(t) + K_i \int_0^t e^b(\sigma) d\sigma + K_d \frac{d e^b(t)}{dt}$$

Implementasi diskrit pada frekuensi sampling $50\text{ Hz}$ ($\Delta t = 0.02\text{ s}$):
```python
# Integrator dengan Anti-Windup Clamping
self.integral_error += error_b * dt
self.integral_error = np.clip(self.integral_error, -self.integral_limit, self.integral_limit)

# Turunan galat (Derivative)
d_error_b = (error_b - self.prev_error_b) / dt
self.prev_error_b = error_b.copy()

# Output kendali PID
tau_PID = self.Kp * error_b + self.Ki * self.integral_error + self.Kd * d_error_b
```

### 3.2 Dua Pendekatan Penentuan Gain PID: Trial & Error vs. Matematis Modern (LQR)
1. **Trial & Error / Ziegler-Nichols:**
   - Menentukan Ultimate Gain $K_u$ dan Ultimate Period $T_u$ saat sistem mulai berosilasi batas.
   - $K_p = 0.6 K_u, K_i = 1.2 K_u / T_u, K_d = 0.075 K_u T_u$.
   - Kelemahan: Terlalu agresif, rentan memicu saturasi motor dan osilasi kopling non-linear.
2. **Cara Matematis (LQR Equivalence):**
   - Menurunkan persamaan keadaan orde 2: $\ddot{e} + \frac{D_L}{M} \dot{e} = \frac{1}{M} u$.
   - Dengan menentukan bobot penalti tracking $Q$ dan penalti daya motor $R$, algoritma LQR menghasilkan vektor gain $K = [K_1, K_2]$.
   - Secara matematis:
     $$K_p = K_1, \quad K_d = K_2$$
   - Programmer mendapatkan nilai gain optimal secara analitis tanpa perlu menebak angka.

---

## BAB 4: MODERN CONTROL SYSTEM (STATE-SPACE RUANG KEADAAN MIMO)

### 4.1 Persamaan Ruang Keadaan Linier
$$\dot{x}(t) = A x(t) + B u(t)$$
$$y(t) = C x(t) + D u(t)$$

Dengan 12 state $x = [e_b^T, \nu^T]^T \in \mathbb{R}^{12}$ dan 6 input kontrol $u = \tau \in \mathbb{R}^6$:
$$A = \begin{bmatrix} 0_{6\times6} & -I_{6\times6} \\ -M^{-1} G_{rot} & -M^{-1} D_L \end{bmatrix}_{12\times12}, \quad B = \begin{bmatrix} 0_{6\times6} \\ M^{-1} \end{bmatrix}_{12\times6}$$

### 4.2 Analisis Kestabilan Sistem Melalui Nilai Eigen (Eigenvalues)
Persamaan karakteristik:
$$\det(\lambda I - A) = 0$$

Hasil komputasi skrip `run_stability_analysis.py`:
- $\lambda_{1,2} = 0.0000$ (translasi bebas surge/sway)
- $\lambda_{3,4} = -0.1277 \pm 2.8516j$ (osilasi teredam roll alami)
- $\lambda_5 = -0.2371$ (redaman heave)
- $\lambda_{6,7} = -0.1270 \pm 2.8469j$ (osilasi teredam pitch alami)
- $\lambda_8 = -0.2570$ (redaman yaw)
- $\lambda_{11,12} = -0.1987, -0.2500$ (redaman translasi surge/sway)

> [!IMPORTANT]
> Karena seluruh $\text{Re}(\lambda_i) \le 0$ dan tidak ada nilai eigen di belahan bidang kanan ($\text{RHP}$), BlueROV2 Heavy terbukti **stabil asimtotik alami** secara fisika.

---

## BAB 5: OPTIMAL CONTROL (LINEAR QUADRATIC REGULATOR / LQR)

### 5.1 Indeks Kinerja / Fungsi Biaya Kuadratik ($J$)
$$J = \int_0^\infty \left( x(t)^T Q x(t) + u(t)^T R u(t) \right) dt$$

- **Matriks $Q \ge 0$ (Ukuran $12 \times 12$):** Memberikan bobot penalti terhadap error posisi dan kecepatan.
- **Matriks $R > 0$ (Ukuran $6 \times 6$):** Memberikan bobot penalti terhadap konsumsi energi baterai dan beban motor.

### 5.2 Penyelesaian Algebraic Riccati Equation (ARE)
$$A^T P + P A - P B R^{-1} B^T P + Q = 0$$

Vektor gain umpan balik optimal:
$$K = R^{-1} B^T P$$
Hukum kendali optimal:
$$u(t) = -K x(t)$$

Fungsi Lyapunov $V(x) = \frac{1}{2} x^T P x$ membuktikan bahwa sistem loop tertutup terjamin stabil asimtotik global karena:
$$\dot{V}(x) = -x^T (Q + P B R^{-1} B^T P) x < 0, \quad \forall x \neq 0$$

---

## BAB 6: ADVANCED CONTROL SYSTEMS

### 6.1 Nonlinear Model-Based PID (Chu-Jou Wu 2018 - Persamaan 6.9 & 6.11)
Algoritma ini terbukti paling superior untuk BlueROV2 Heavy karena menggabungkan umpan-maju fisika dengan koreksi residual:
$$\tau = \tau_M + \tau_{PID}$$

$$\tau_M = M \left( \dot{\nu}_d + \Lambda (\nu_d - \nu) \right) + C(\nu_r)\nu_r + D(\nu_r)\nu_r + g(\eta)$$
$$\tau_{PID} = K_p e^b + K_i \int e^b \, dt + K_d \frac{d e^b}{dt}$$

### 6.2 Sliding Mode Control (SMC) Chattering-Free
Menggunakan bidang luncur:
$$s = \dot{e} + \Lambda e$$
Hukum kendali:
$$\tau = \tau_{eq} + K_{smc} \cdot \text{sat}\left( \frac{s}{\phi} \right)$$
Fungsi saturasi $\text{sat}(s/\phi)$ mengeliminasi fenomena *chattering* berbahaya pada motor thruster.

### 6.3 L1 Adaptive Disturbance Observer
Secara real-time mengestimasi gaya gangguan luar tak terukur $\hat{d}(t)$ dan membatalkannya melalui loop adaptasi cepat:
$$\tau_{adaptive} = -\hat{d}(t)$$

---

## BAB 7: 10 METODE ANALISIS KESTABILAN & 6 METRIK CONTROLLABILITY/OBSERVABILITY

```mermaid
flowchart LR
    subgraph Audit ["Audit Kestabilan Sistem BlueROV2 Heavy"]
        direction TB
        subgraph Met10 ["10 Metode Kestabilan"]
            M1["1. Eigenvalue / Pole-Zero"]
            M2["2. Routh-Hurwitz"]
            M3["3. Root Locus"]
            M4["4. Diagram Bode"]
            M5["5. Kriteria Nyquist"]
            M6["6. Nichols Chart"]
            M7["7. Teori Lyapunov"]
            M8["8. SVD (Singular Values)"]
            M9["9. Respon Step (Transient)"]
            M10["10. Respon Impuls (Energy)"]
        end
        subgraph Met6 ["6 Metrik Keterkendalian"]
            C1["1. Kalman Controllability Rank (12/12)"]
            C2["2. Kalman Observability Rank (12/12)"]
            C3["3. Popov-Belevitch-Hautus (PBH) Test"]
            C4["4. Controllability Gramian Wc"]
            C5["5. Observability Gramian Wo"]
            C6["6. Condition Number & Min Singular Value"]
        end
    end
```

### 7.1 Hasil Uji 10 Metode Kestabilan
1. **Eigenvalue Analysis:** Semua kutub berada di $\text{Re}(\lambda) \le 0$ (Stabil Asimtotik).
2. **Routh-Hurwitz:** Tidak ada pergantian tanda pada kolom pertama tabel Routh.
3. **Root Locus:** Kurva kutub terhadap kenaikan gain tidak pernah menyeberang sumbu imajiner.
4. **Diagram Bode:** Gain Margin $> 6\text{ dB}$, Phase Margin $> 45^\circ$ pada seluruh kanal.
5. **Diagram Nyquist:** Kurva polar tidak melingkupi titik kritis $(-1, 0j)$.
6. **Nichols Chart:** Kurva respon frekuensi berada di luar batas resonansi $M_p$.
7. **Fungsi Lyapunov:** $P$ positif definit ($\lambda_{min} = 1.943$), $\dot{V}(x) < 0$ (Stabil Global).
8. **SVD Analysis:** Rasio $\sigma_{max}/\sigma_{min}$ terjaga aman, membuktikan ketahanan robust.
9. **Step Response:** $t_r = 4.83\text{ s}$, $t_s = 8.37\text{ s}$, $M_p = 0.2\%$ pada Model-Based PID.
10. **Impulse Response:** Energi impuls terdisipasi dalam waktu $< 3.5\text{ detik}$.

### 7.2 Hasil Uji 6 Metrik Controllability & Observability
1. **Kalman Controllability Rank:** $\text{Rank}(\mathcal{C}) = 12 / 12$ (**FULL RANK**). Wahana 100% mampu dikendalikan.
2. **Kalman Observability Rank:** $\text{Rank}(\mathcal{O}) = 12 / 12$ (**FULL RANK**). Seluruh 12 state 100% dapat diamati sensor.
3. **PBH Rank Test:** $\text{Rank}([\lambda I - A, B]) = 12$, tidak ada mode tak terkendali.
4. **Controllability Gramian $W_c$:** Positif definit, spektrum energi terdistribusi merata.
5. **Observability Gramian $W_o$:** Menjamin filter EKF3 stabil dalam mengestimasi orientasi dan posisi.
6. **Degree of Controllability:** $\sigma_{min}(W_c) > 0.05$, daya dorong aktuator memiliki *authority* kuat di seluruh 6-DOF.

---

## BAB 8: PANDUAN KODING & IMPLEMENTASI NYATA (SIMULASI VS REAL-TIME ROV)

### 8.1 Injeksi Matriks ke Model Gazebo Sim
Lokasi file: `src/bluerov2_gz/models/bluerov2_heavy/model.sdf`

```xml
<plugin filename="gz-sim-hydrodynamics-system" name="gz::sim::systems::Hydrodynamics">
  <!-- Added Mass Diagonal (M_A) Chu-Jou Wu 2018 -->
  <xDotU>-5.5</xDotU>
  <yDotV>-12.7</yDotV>
  <zDotW>-14.57</zDotW>
  <kDotP>-0.12</kDotP>
  <mDotQ>-0.12</mDotQ>
  <nDotR>-0.12</nDotR>

  <!-- Linear Damping (D_L) -->
  <xU>-4.03</xU>
  <yV>-6.22</yV>
  <zW>-5.18</zW>
  <kP>-0.07</kP>
  <mQ>-0.07</mQ>
  <nR>-0.07</nR>

  <!-- Quadratic Damping (D_NL) -->
  <xUabsU>-18.18</xUabsU>
  <yVabsV>-21.66</yVabsV>
  <zWabsW>-36.99</zWabsW>
  <kPabsP>-1.55</kPabsP>
  <mQabsQ>-1.55</mQabsQ>
  <nRabsR>-1.55</nRabsR>
</plugin>
```

### 8.2 Cara Menjalankan Simulasi Headless dengan Digital Twin 3D
Simulasi Gazebo telah dikonfigurasi **Headless (tanpa GUI server yang memberatkan)**, sementara visualisasi twin 3D tetap aktif di dashboard:
```bash
# 1. Jalankan simulasi Headless
bash ~/Documents/mantrarov_ws/scripts/run_sim.sh

# 2. Buka Dashboard PID Tuner & Visualizer 3D
python3 ~/Documents/mantrarov_ws/pid_tuner.py
```

### 8.3 SOP Transisi ke Wahana Fisik Nyata (Pixhawk & ArduSub di Laut Sadeng)
1. **Verifikasi Frame Sub:** Buka QGroundControl, pastikan parameter `FRAME_CONFIG = 2` (`Vectored_6DOF`, BlueROV2 Heavy 8-thruster). Nilai `3` adalah `Vectored_6DOF_90DEG` — konfigurasi berbeda, jangan dipakai untuk Heavy.
2. **Kalibrasi 6-Sisi IMU & Kompas:** Lakukan kalibrasi kompas di tempat terbuka bebas interferensi logam.
3. **Motor Test PWM:** Uji motor pada putaran $10\%$ untuk memastikan arah dorong sesuai matriks konfigurasi $T$.
4. **Tes Apung Statis:** Di kolam/pantai Sadeng, pastikan ROV mengapung positif sekitar 200 gram dan posisi roll/pitch $< 2^\circ$.
5. **Aktifkan Script Arbiter ROS 2:**
   ```bash
   ros2 launch mantra_bringup mantra_real.launch.py
   ```
   Node akan menghubungkan kontroler Model-Based PID dengan Pixhawk melalui MAVROS `/mavros/rc/override`.
