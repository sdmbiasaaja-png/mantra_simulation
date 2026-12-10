# RENCANA UJI VALIDASI RUNTIME MODEL DINAMIKA 6-DOF BLUEROV2 HEAVY
## Protokol Validasi Matematis & Numerik Fossen vs Gazebo Sim 8 (Harmonic)

**Dokumen ID:** `MANTRA-ROV-VAL-TP-001`  
**Tanggal:** 27 Oktober 2026  
**Lokasi File:** `reports/day1_6dof/runtime_validation/runtime_test_plan.md`  

---

## 1. Tujuan & Ruang Lingkup Validasi

Tujuan dari pengujian ini adalah membuktikan secara kuantitatif apakah simulasi fisik runtime pada simulator Gazebo Sim 8 (`gz-sim8` dengan physics engine DART) secara akurat merefleksikan model hidrodinamika non-linier 6 Derajat Kebebasan (6-DOF) yang diturunkan dari buku *Guidance and Control of Ocean Vehicles* karya Thor I. Fossen (Bab 2, 3, dan 6).

### Tiga Tingkat Validasi (Three-Tier Validation Architecture):
1. **Tier 1 - Validasi Matematis (Model Mandiri):**  
   Verifikasi sifat struktur matriks Fossen: Simetri massa inersia ($M = M^T > 0$), antisimetri Coriolis ($s^T C(\nu) s = 0$), kepositifan matriks redaman ($D(\nu) > 0$), serta momen pemulihan metasentrik hidrostatik ($g(\eta)$).
2. **Tier 2 - Validasi Implementasi Simulasi (Gazebo Sim Runtime):**  
   Pengujian komparatif antara integrasi model referensi non-linier RK4 Fossen mandiri dengan telemetri aktual yang diekstraksi dari plugin Gazebo (`gz::sim::systems::Buoyancy`, `gz::sim::systems::Hydrodynamics`, `ApplyLinkWrench`).
3. **Tier 3 - Validasi Terhadap ROV Fisik (Hardware-in-the-Loop / Kolam Uji):**  
   Klasifikasi parameter empiris yang belum terkalibrasi secara eksperimental di air nyata (ditandai secara tegas sebagai **BELUM TERVERIFIKASI FISIK**).

---

## 2. Matriks Rencana Pengujian (Test Suite Matrix)

Pengujian terdiri atas 6 prosedur pengujian terstandardisasi:

| ID Uji | Nama Uji | Kondisi Awal ($\eta_0, \nu_0$) | Profil Masukan / Gaya ($\tau$) | Kuantitas Kunci yang Diamati | Hipotesis / Nilai Teoretis Fossen | Kriteria Penerimaan |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| **TEST_01** | *Zero-Input Baseline Buoyant Rise* | $z = -2.0\text{ m}$, pose datar, $\nu = 0$ | $\tau = 0$ (Gaya pendorong nol) | Kecepatan apung terminal vertikal ($v_z$) | $w_{\text{term}} = -0.136\text{ m/s}$ (ke atas: $v_z = +0.136\text{ m/s}$) | Error relatif $\le 10.0\%$, RMSE $\le 0.05\text{ m}$ |
| **TEST_02** | *Heave Rise & Buoyant Terminal Velocity* | $z = -4.0\text{ m}$, pose datar, $\nu = 0$ | $\tau = 0$ (Naik bebas sepanjang 4 meter) | Percepatan awal $\dot{w}_0$ dan kecepatan tunak $v_{z,\text{term}}$ | $\dot{w}_0 = \frac{B-W}{m + Z_{\dot{w}}} = 0.198\text{ m/s}^2$, $v_{z,\text{term}} = 0.136\text{ m/s}$ | Error relatif terminal $\le 10.0\%$ |
| **TEST_03** | *Surge Step Force & Passive Braking* | $z = -2.5\text{ m}$, pose datar, $\nu = 0$ | $F_x = +20\text{ N}$ ($0.5 \le t < 5.5\text{ s}$), lalu $F_x = 0$ | Kecepatan surge puncak ($u_{\text{max}}$) dan laju peluruhan redaman | $u_{\text{term}} = 0.552\text{ m/s}$ pada gaya tunak $20\text{ N}$ | Error relatif kecepatan $\le 10.0\%$, RMSE $\le 0.08\text{ m/s}$ |
| **TEST_04** | *Roll Free-Decay Pendulum Tilt* | $z = -2.5\text{ m}$, $\phi_0 = 10.0^\circ$ ($0.1745\text{ rad}$), $\nu = 0$ | $\tau = 0$ (Dilepas bebas) | Frekuensi alami metasentrik $\omega_n$, waktu redam ($t_s$ ke $<0.5^\circ$) | $t_s \approx 1.1\text{–}1.4\text{ s}$, redaman overdamped/critically damped | RMSE sudut roll $\le 1.5^\circ$, error $t_s \le 15.0\%$ |
| **TEST_05** | *Multi-Axis Coordinate & Sign Consistency* | $z = -3.0\text{ m}$, pose datar, $\nu = 0$ | Pulsa sekuensial: $+X (15\text{N})$, $+Y (15\text{N})$, $+M_z (2.5\text{Nm})$ | Arah gerak $u, v, r$ terhadap konvensi Fossen FRD | $u > 0$ saat $+F_x$, $v > 0$ saat $+F_y$, $r > 0$ saat $+M_z$ | Konsistensi tanda 100% (LULUS biner) |
| **TEST_06** | *Closed-Loop Depth Hold Station Keeping* | $z = -2.0\text{ m}$, ArduSub SITL aktif | Setpoint kedalaman $z = -2.0\text{ m}$ melawan gaya apung positif | *Steady-state depth error*, osilasi pendorong vertikal | Pendorong vertikal mengimbangi gaya apung netto $+3.94\text{ N}$ | $e_{z,\text{ss}} \le 0.05\text{ m}$, saturasi pendorong $< 80\%$ |

---

## 3. Formulasi Persamaan Gerak Acuan (Fossen 6-DOF)

Model referensi numerik mandiri (`runtime_reference_model.py`) mengintegrasikan sistem persamaan diferensial non-linier:

$$M \dot{\nu} + C(\nu)\nu + D(\nu)\nu + g(\eta) = \tau_{\text{control}} + \tau_{\text{env}}$$

### 3.1 Matriks Massa Total ($M = M_{RB} + M_A$)
* **Massa Rigid Body ($M_{RB}$):**  
  $$m = 13.0\text{ kg}, \quad r_G = [0, 0, 0.011]^T\text{ m}$$  
  Inersia bodi terhadap titik pusat bodi $\mathcal{O}$ dihitung dengan *Parallel Axis Theorem*:  
  $$I_{xx,\mathcal{O}} = 0.26 + 13.0 \times (0.011)^2 = 0.261573\text{ kg}\cdot\text{m}^2$$  
  $$I_{yy,\mathcal{O}} = 0.23 + 13.0 \times (0.011)^2 = 0.231573\text{ kg}\cdot\text{m}^2$$  
  $$I_{zz,\mathcal{O}} = 0.370000\text{ kg}\cdot\text{m}^2$$  
* **Matriks Massa Tambah Hidrodinamika ($M_A$):**  
  $$M_A = \text{diag}([6.36, 7.12, 18.69, 0.189, 0.216, 0.281])$$

### 3.2 Matriks Gaya Pemulihan Hidrostatik ($g(\eta)$)
* Berat ROV di udara: $W = m g = 13.0 \times 9.80665 = 127.4865\text{ N}$
* Gaya Apung Archimedes: $B = \rho g V = 1000 \times 9.80665 \times 0.0134015 = 131.4238\text{ N}$
* Gaya apung netto positif: $B - W = +3.9373\text{ N}$ ($+0.4015\text{ kg}$ surplus daya apung).
* Jarak vertikal metasentrik: $\overline{BG} = z_G - z_B = 0.011 - (-0.038) = 0.049\text{ m}$ ($49\text{ mm}$ stabilitas positif).

---

## 4. Metodologi Akuisisi Data & Komputasi Metrik

1. Data runtime diekstrak langsung dari topik `/model/bluerov2_heavy/odometry` (`gz.msgs.Odometry`) pada frekuensi sampling $50\text{ Hz}$.
2. Transformasi koordinat dari ENU/FLU Gazebo ke NED/FRD Fossen dilakukan secara instan pada setiap stempel waktu.
3. Model matematika Fossen dijalankan dengan integrator Runge-Kutta orde 4 (RK4) menggunakan kisi waktu ($\Delta t$) yang identik dengan runtime Gazebo.
4. Metrik evaluasi mencakup:
   - Root Mean Square Error (RMSE)
   - Mean Absolute Error (MAE)
   - Relative Percentage Error pada kondisi tunak ($e_{\text{rel}} = \frac{|y_{\text{gz}} - y_{\text{fossen}}|}{y_{\text{fossen}}} \times 100\%$)

