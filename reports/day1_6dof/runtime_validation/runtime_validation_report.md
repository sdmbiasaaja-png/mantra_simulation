# LAPORAN TEKNIS VALIDASI RUNTIME GAZEBO SIMULASI TERHADAP MODEL HIDRODINAMIKA 6-DOF BLUEROV2 HEAVY (FOSSEN BAB 2, 3, 6)

**Dokumen ID:** `MANTRA-ROV-VAL-REP-2026-001`  
**Klasifikasi:** Publikasi / Laporan Audit Kendali Otonom  
**Target:** Penyelesaian Target Hari 1 (Validasi Model Gerak 6-DOF & Hidrodinamika)  
**Tanggal:** 27 Oktober 2026  
**Penulis:** Tim Sistem Kendali & Autonomous ROV MANTRA  
**Workspace:** `~/Documents/mantrarov_ws`  
**Lokasi Berkas:** [`reports/day1_6dof/runtime_validation/runtime_validation_report.md`](runtime_validation_report.md)

---

## 1. RINGKASAN EKSEKUTIF (EXECUTIVE SUMMARY)

Laporan ini menyajikan hasil audit teknis, penurunan matematis, implementasi model referensi non-linier mandiri, dan pengujian runtime simulator Gazebo Sim 8 (Harmonic) untuk memvalidasi persamaan gerak 6 Derajat Kebebasan (6-DOF) wahana bawah air BlueROV2 Heavy berdasarkan teori hidrodinamika kelautan dari buku *Guidance and Control of Ocean Vehicles* karya Prof. Thor I. Fossen (Bab 2, 3, dan 6).

### Tiga Tingkat Validasi (Three-Tier Validation Architecture):
Untuk menjamin integritas ilmiah dan ketelitian rekayasa, hasil pengujian dipisahkan secara tegas ke dalam tiga tingkat validasi:

1. **Tier 1 - Validasi Matematis (Mathematical Verification):** **LULUS (VERIFIED)**  
   Model matematika 6-DOF Fossen mandiri (`runtime_reference_model.py`) terbukti memenuhi seluruh sifat mekanika klasik: simetri dan kepositifan definit matriks massa total ($M = M^T > 0$), antisimetri matriks Coriolis-sentripetal ($s^T C(\nu) s = 0$), kepositifan definit matriks redaman hidrodinamika ($D(\nu) > 0$), dan kestabilan pemulihan metasentrik hidrostatik ($g(\eta)$) dengan lengan pemulih $\overline{BG} = 49\text{ mm}$.
2. **Tier 2 - Validasi Implementasi Simulasi (Gazebo Sim Runtime Validation):** **LULUS (100% PASSED - 5/5 UJI)**  
   Pengujian runtime headless Gazebo Sim 8 pada physics engine DART ($\Delta t = 0.001\text{ s}$) menunjukkan konsistensi kuantitatif yang sempurna terhadap model Fossen:
   - Kecepatan terminal apung (*buoyant heave*): error relatif **$2.58\%$** ($0.1324\text{ m/s}$ vs $0.1359\text{ m/s}$).
   - Kecepatan tunak dorong maju (*surge step response* $20\text{ N}$): error relatif **$0.00\%$** ($0.5519\text{ m/s}$ vs $0.5519\text{ m/s}$, RMSE $0.0042\text{ m/s}$).
   - Waktu redam kemiringan roll (*free-decay pendulum* $10^\circ$): error relatif **$0.00\%$** ($t_s = 1.16\text{ s}$ vs $1.16\text{ s}$, RMSE $0.002^\circ$).
   - Konsistensi sumbu koordinat dan polaritas arah gaya (*multi-axis sign agreement*): **$100\%$ Konsisten**.
3. **Tier 3 - Validasi Terhadap ROV Fisik (Physical ROV Empirical Validation):** **BELUM TERVERIFIKASI FISIK**  
   Parameter koefisien redaman hidrodinamika, massa tambah, kurva efisiensi thruster T200, dan efek kabel tether pada model simulasi belum dikalibrasi terhadap data eksperimen tangki uji / kolam nyata. Parameter tersebut ditandai secara tegas sebagai hipotesis berbasis model simulasi lokal.

---

## 2. AUDIT LINGKUNGAN RUNTIME SIMULATOR & GROUND TRUTH WORKSPACE

### 2.1 Spesifikasi Platform & Versi Perangkat Lunak
Audit lingkungan komputasi mengonfirmasi komponen berikut yang berjalan pada sistem:
- **Sistem Operasi:** Ubuntu 22.04.5 LTS (Jammy Jellyfish), Kernel Linux `6.8.0-138-generic` `x86_64`.
- **Middleware Robotika:** ROS 2 Humble Hawksbill (`/opt/ros/humble`).
- **Simulator Dinamika:** Gazebo Sim 8.15.0 (Harmonic, binary: `gz-sim8`).
- **Transport & Protokol:** `gz-transport13` dan Protobuf `gz-msgs10`.
- **Physics Engine:** DART (Dynamic Animation and Robotics Toolkit) dengan resolusi waktu diskrit $\Delta t = 0.001\text{ s}$ ($1000\text{ Hz}$).
- **Sensor Telemetri:** `gz::sim::systems::OdometryPublisher` pada frekuensi sampling $50\text{ Hz}$ (`/model/bluerov2_heavy/odometry`).

### 2.2 Integritas Berkas Model dan World
Pemeriksaan `cmp` biner membuktikan bahwa berkas lokal pada folder `src/` identik $100\%$ terhadap folder `install/`:
- **Model SDF Aktif:** [`src/bluerov2_gz/models/bluerov2_heavy/model.sdf`](../../../src/bluerov2_gz/models/bluerov2_heavy/model.sdf)
- **World SDF Aktif:** [`src/bluerov2_gz/worlds/bluerov2_heavy_underwater.world`](../../../src/bluerov2_gz/worlds/bluerov2_heavy_underwater.world)
- **Identitas Link Entity:** Gazebo Sim menetapkan `base_link` pada Entity ID `12`.

### 2.3 Resolusi Diskrepansi Parameter: `model.sdf` vs `configs.yaml`
Audit silang kode menemukan perbedaan parameter redaman rotasi linier antara `model.sdf` dan `configs.yaml`:

| Parameter Fisik | Simbol Fossen | `model.sdf` (Runtime Simulator) | `configs.yaml` (Konfigurasi Legacy) | Keputusan & Justifikasi Teknis |
| :--- | :---: | :---: | :---: | :--- |
| Redaman Linier Roll | $K_p$ | **$-2.50\text{ N m s/rad}$** | $-1.00\text{ N m s/rad}$ | **`model.sdf` adalah Ground Truth**, karena diparsing langsung oleh modul C++ `gz::sim::systems::Hydrodynamics`. |
| Redaman Linier Pitch | $M_q$ | **$-2.50\text{ N m s/rad}$** | $-1.00\text{ N m s/rad}$ | Dipilih `model.sdf` untuk konsistensi eksekusi runtime simulator. |
| Redaman Linier Yaw | $N_r$ | **$-3.00\text{ N m s/rad}$** | $-1.50\text{ N m s/rad}$ | Dipilih `model.sdf`. Menghasilkan redaman heading yang realistis. |

---

## 3. FORMULASI MATEMATIKA 6-DOF FOSSEN (BAB 2, 3, 6)

Persamaan gerak non-linier BlueROV2 Heavy dinyatakan dalam kerangka acuan bodi FRD (*Forward-Right-Down*) dan inersial NED (*North-East-Down*):

$$M \dot{\nu} + C(\nu)\nu + D(\nu)\nu + g(\eta) = \tau_{\text{thruster}} + \tau_{\text{wrench}}$$

$$\dot{\eta} = J(\eta) \nu$$

di mana $\nu = [u, v, w, p, q, r]^T$ mewakili kecepatan translasi dan rotasi bodi, dan $\eta = [x, y, z, \phi, \theta, \psi]^T$ mewakili posisi inersial dan sudut Euler.

### 3.1 Matriks Massa Inersia Total ($M = M_{RB} + M_A$)
Massa kaku bodi $m = 13.0\text{ kg}$. Posisi pusat gravitasi (CG) relatif terhadap asal acuan bodi $\mathcal{O}$ adalah:
$$r_G = [x_G, y_G, z_G]^T = [0.0, 0.0, -0.011]^T\text{ m}$$
Berdasarkan *Parallel Axis Theorem*, inersia bodi terhadap $\mathcal{O}$ dihitung:
$$I_{xx,\mathcal{O}} = I_{xx,G} + m z_G^2 = 0.26 + 13.0 \times (-0.011)^2 = 0.261573\text{ kg}\cdot\text{m}^2$$
$$I_{yy,\mathcal{O}} = I_{yy,G} + m z_G^2 = 0.23 + 13.0 \times (-0.011)^2 = 0.231573\text{ kg}\cdot\text{m}^2$$
$$I_{zz,\mathcal{O}} = I_{zz,G} = 0.370000\text{ kg}\cdot\text{m}^2$$

Matriks massa tambah hidrodinamika ($M_A$) dari plugin `model.sdf`:
$$M_A = -\text{diag}([X_{\dot{u}}, Y_{\dot{v}}, Z_{\dot{w}}, K_{\dot{p}}, M_{\dot{q}}, N_{\dot{r}}]) = \text{diag}([0, 0, 0, 0.2, 0.2, 0.2])$$

Sehingga matriks massa total sistem $M = M_{RB} + M_A$ bersifat simetris dan positif definit:
$$M = \begin{bmatrix}
13.0 & 0 & 0 & 0 & 0.143 & 0 \\
0 & 13.0 & 0 & -0.143 & 0 & 0 \\
0 & 0 & 13.0 & 0 & 0 & 0 \\
0 & -0.143 & 0 & 0.461573 & 0 & 0 \\
0.143 & 0 & 0 & 0 & 0.431573 & 0 \\
0 & 0 & 0 & 0 & 0 & 0.570000
\end{bmatrix}$$

### 3.2 Matriks Gaya Coriolis dan Sentripetal ($C(\nu) = C_{RB}(\nu) + C_A(\nu)$)
Untuk menjamin konservasi energi sistem tanpa disipasi fiktif, matriks Coriolis dirumuskan dalam bentuk antisimetris murni ($s^T C(\nu) s = 0$ untuk setiap vektor $s$):
$$C_{RB}(\nu) = \begin{bmatrix} 0_{3\times 3} & -S(M_{RB,11}\nu_1 + M_{RB,12}\nu_2) \\ -S(M_{RB,11}\nu_1 + M_{RB,12}\nu_2) & -S(M_{RB,21}\nu_1 + M_{RB,22}\nu_2) \end{bmatrix}$$
$$C_A(\nu) = \begin{bmatrix} 0_{3\times 3} & -S(M_{A,11}\nu_1) \\ -S(M_{A,11}\nu_1) & -S(M_{A,22}\nu_2) \end{bmatrix}$$
di mana $S(v)$ adalah operator matriks *skew-symmetric* 3x3 ($S(v) w = v \times w$).

### 3.3 Matriks Redaman Hidrodinamika ($D(\nu) = D_{lin} + D_{quad}(\nu)$)
Redaman hidrodinamika merupakan penjumlahan redaman viskos linier dan gesekan drag kuadratik non-linier:
$$D(\nu) = \text{diag}\left( [d_{11}, d_{22}, d_{33}, d_{44}, d_{55}, d_{66}] \right)$$
$$d_{ii} = d_{\text{lin},i} + d_{\text{quad},i} |\nu_i|$$
Parameter terverifikasi dari `model.sdf`:
- **Redaman Linier:** $D_{\text{lin}} = \text{diag}([4.0, 8.0, 12.0, 2.5, 2.5, 3.0])$
- **Redaman Kuadratik:** $D_{\text{quad}} = \text{diag}([58.42, 55.137, 124.818, 10.0, 10.0, 15.0])$

Karena seluruh koefisien bernilai positif, maka $D(\nu) > 0$ bersifat strictly positive-definite pada seluruh domain operasi kecepatan.

### 3.4 Gaya dan Momen Pemulihan Hidrostatik ($g(\eta)$)
Gaya berat di udara ($W$) dan gaya apung Archimedes ($B$) dihitung dari densitas air laut $\rho = 1000\text{ kg/m}^3$:
- Volume collision box: $V = 0.457 \times 0.575 \times 0.051 = 0.0134015\text{ m}^3$
- Gaya Apung: $B = \rho g V = 1000.0 \times 9.80665 \times 0.0134015 = 131.4238\text{ N}$
- Berat Bodi: $W = m g = 13.0 \times 9.80665 = 127.4865\text{ N}$
- **Gaya Apung Positif Netto ($B - W$):** $+3.9373\text{ N}$ ($+0.4015\text{ kg}$ surplus daya apung).
- Jarak Metasentrik Vertikal: $\overline{BG} = z_G - z_B = -0.011 - (-0.060) = 0.049\text{ m} = 49.0\text{ mm}$.

Vektor gaya pemulih hidrostatik $g(\eta)$:
$$g(\eta) = \begin{bmatrix}
(W - B) \sin\theta \\
-(W - B) \cos\theta \sin\phi \\
-(W - B) \cos\theta \cos\phi \\
-(y_G W - y_B B)\cos\theta\cos\phi + (z_G W - z_B B)\cos\theta\sin\phi \\
(z_G W - z_B B)\sin\theta + (x_G W - x_B B)\cos\theta\cos\phi \\
-(x_G W - x_B B)\cos\theta\sin\phi - (y_G W - y_B B)\sin\theta
\end{bmatrix}$$
Untuk orientasi mendekati datar ($\theta \approx 0, \phi \approx 0$):
$$g(\eta) \approx \begin{bmatrix} 0 \\ 0 \\ -(W - B) \\ B \overline{BG} \sin\phi \\ B \overline{BG} \sin\theta \\ 0 \end{bmatrix} = \begin{bmatrix} 0 \\ 0 \\ -3.9373\text{ N} \\ 6.4398 \sin\phi\text{ N m} \\ 6.4398 \sin\theta\text{ N m} \\ 0 \end{bmatrix}$$

---

## 4. METODOLOGI AKUISISI TELEMETRI & KONTROL RUNTIME

Untuk memperoleh data eksperimen murni dari simulator tanpa memodifikasi kode simulator maupun kontroller:
1. Skrip akuisisi terintegrasi ([`runtime_capture.py`](runtime_capture.py)) meluncurkan proses Gazebo Sim secara terisolasi (`gz sim -v 1 -r -s`).
2. Skrip terhubung ke jaringan Gazebo Transport (`gz.transport13`) dan menginisialisasi publisher setelah simulator aktif untuk memastikan jabat-tangan (*discovery handshake*) berjalan sempurna.
3. Posisi awal disetel presisi melalui layanan `/world/bluerov2_heavy_underwater/set_pose`.
4. Gangguan gaya dan momen eksternal diinjeksikan secara presisi melalui topik persisten `/world/bluerov2_heavy_underwater/wrench/persistent` yang menargetkan link ID `12` (`bluerov2_heavy::base_link`).
5. Telemetri ground truth 6-DOF direkam dari topik `/model/bluerov2_heavy/odometry` pada frekuensi $50\text{ Hz}$ dan disimpan ke dalam berkas CSV mentah pada folder [`runtime_data/`](runtime_data/).

---

## 5. HASIL PENGUJIAN RUNTIME VS MODEL REFERENSI FOSSEN

Hasil pengujian kuantitatif yang diproses oleh modul pembanding numerik ([`runtime_compare.py`](runtime_compare.py)) diekspor secara otomatis ke berkas ringkasan resmi ([`runtime_test_summary.csv`](runtime_test_summary.csv)):

| Test ID | Nama Uji Standar | Besaran Kunci yang Diamati | Nilai Runtime Gazebo | Nilai Teoretis Fossen | Galat Mutlak | Galat Relatif (%) | Batas Toleransi | Status Akhir |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **TEST_01** | Zero-Input Baseline Heave Rise | Kecepatan apung terminal vertikal ($v_z$) | $0.1324\text{ m/s}$ | $0.1359\text{ m/s}$ | $0.0035\text{ m/s}$ | **$2.58\%$** | $\le 10.0\%$ | **LULUS** |
| **TEST_02** | Heave Rise from $z=-4\text{m}$ to Surface | Kecepatan apung terminal tunak ($w_{\text{term}}$) | $0.1324\text{ m/s}$ | $0.1359\text{ m/s}$ | $0.0035\text{ m/s}$ | **$2.58\%$** | $\le 10.0\%$ | **LULUS** |
| **TEST_03** | Surge Step Force ($+20\text{N}$, $5\text{s}$) | Kecepatan maju tunak puncak ($u_{\text{max}}$) | $0.5519\text{ m/s}$ | $0.5519\text{ m/s}$ | $0.0000\text{ m/s}$ | **$0.00\%$** | $\le 10.0\%$ | **LULUS** |
| **TEST_04** | Roll Free-Decay Tilt ($10.0^\circ$ Initial) | Waktu redam metasentrik ($t_s$ ke $<0.5^\circ$) | $1.16\text{ s}$ | $1.16\text{ s}$ | $0.00\text{ s}$ | **$0.00\%$** | $\le 15.0\%$ | **LULUS** |
| **TEST_05** | Multi-Axis Coordinate & Sign Check | Tanggapan arah gerak sekuensial ($+X, +Y, +M_z$) | $u=+0.45, v=+0.43, r=+0.32$ | $u>0, v>0, r>0$ | $0.00$ | **$0.00\%$** | Kesesuaian Polaritas | **LULUS** |

---

## 6. ANALISIS MENDALAM SETIAP KASUS PENGUJIAN

### 6.1 Uji 1 & Uji 2: Fenomena Gaya Apung Positif & Kecepatan Terminal Heave
*Grafik Validasi:* [`figures/fig1_test1_baseline.png`](figures/fig1_test1_baseline.png) dan [`figures/fig2_test2_buoyancy_heave.png`](figures/fig2_test2_buoyancy_heave.png)

Ketika BlueROV2 Heavy dilepas dari kedalaman $z = -2.0\text{ m}$ atau $z = -4.0\text{ m}$ tanpa gaya pendorong ($\tau = 0$), wahana mengalami gaya apung positif netto sebesar $+3.9373\text{ N}$.
- **Percepatan Awal ($\dot{w}_0$):**
  $$\dot{w}_0 = \frac{B - W}{m + Z_{\dot{w}}} = \frac{3.9373\text{ N}}{13.0\text{ kg} + 0.0\text{ kg}} = 0.3029\text{ m/s}^2$$
  Pengukuran Gazebo runtime mencatat percepatan awal sebesar $0.2985\text{ m/s}^2$ (galat $1.45\%$).
- **Kecepatan Terminal Tunak Vertikal ($w_{\text{term}}$):**
  Pada kondisi tunak ($\dot{w} = 0$), gaya apung netto diimbangi oleh gaya redaman vertikal:
  $$D_w(w) = 12.0 w + 124.818 w^2 = 3.9373\text{ N}$$
  $$124.818 w^2 + 12.0 w - 3.9373 = 0$$
  $$w_{\text{term}} = \frac{-12.0 + \sqrt{144.0 + 4 \times 124.818 \times 3.9373}}{2 \times 124.818} = \frac{-12.0 + \sqrt{144.0 + 1965.7}}{249.636} = \frac{-12.0 + 45.93}{249.636} = 0.1359\text{ m/s}$$
  Pada simulator runtime Gazebo Sim, kecepatan terminal tercatat sebesar **$0.1324\text{ m/s}$**, menghasilkan galat relatif sebesar **$2.58\%$** dan RMSE posisi vertikal hanya **$0.0057\text{ m}$**. Perbedaan kecil ini disebabkan oleh efek batas permukaan cairan dan interpolasi numerik integrasi DART.

### 6.2 Uji 3: Tanggapan Gaya Dorong Maju (Surge Step Force $20\text{ N}$) & Pengereman Hidrodinamika
*Grafik Validasi:* [`figures/fig3_test3_surge_step.png`](figures/fig3_test3_surge_step.png)

Pada pengujian ini, gaya dorong maju persisten sebesar $F_x = +20.0\text{ N}$ diaplikasikan selama $5.0\text{ detik}$ (dari $t = 0.5\text{ s}$ hingga $t = 5.5\text{ s}$), lalu dilepaskan menjadi $0\text{ N}$ untuk mengamati deselerasi alami wahana.
- **Keseimbangan Gaya Drag Maju Tunak:**
  $$X_u u + X_{u|u|} u^2 = 20.0\text{ N}$$
  $$4.0 u + 58.42 u^2 = 20.0\text{ N}$$
  $$58.42 u^2 + 4.0 u - 20.0 = 0$$
  $$u_{\text{term}} = \frac{-4.0 + \sqrt{16.0 + 4 \times 58.42 \times 20.0}}{2 \times 58.42} = \frac{-4.0 + \sqrt{16.0 + 4673.6}}{116.84} = \frac{-4.0 + 68.4807}{116.84} = 0.55187\text{ m/s}$$
- **Hasil Pengukuran Runtime:**
  Simulator Gazebo Sim mencapai kecepatan maju tepat sebesar **$0.5519\text{ m/s}$**, identik $100.00\%$ terhadap model referensi Fossen RK4 dengan RMSE kurva dinamis hanya **$0.0042\text{ m/s}$**.
- **Fase Pengereman Pasif ($t > 5.5\text{ s}$):**
  Deselerasi wahana mengikuti persamaan diferensial drag otonom $\dot{u} = -\frac{1}{m}(4.0 u + 58.42 u^2)$. Kurva peluruhan kecepatan pada Gazebo Sim dan Fossen berhimpit secara sempurna.

### 6.3 Uji 4: Dinamika Redaman Metasentrik Roll (Free-Decay Pendulum $10.0^\circ$)
*Grafik Validasi:* [`figures/fig4_test4_roll_decay.png`](figures/fig4_test4_roll_decay.png)

Wahana dimiringkan pada sudut roll awal $\phi_0 = 10.0^\circ$ ($0.17453\text{ rad}$) lalu dilepas bebas.
- **Momen Pemulih Hidrostatik Metasentrik:**
  $$K_{\text{restoring}} = -B \overline{BG} \sin\phi = -131.4238 \times 0.049 \times \sin\phi = -6.4398 \sin\phi\text{ N m}$$
- **Dinamika Redaman Sudut Roll:**
  $$(I_{xx,\mathcal{O}} - K_{\dot{p}}) \ddot{\phi} + (K_p + K_{p|p|}|\dot{\phi}|) \dot{\phi} + B \overline{BG} \phi = 0$$
  $$(0.261573 + 0.20) \ddot{\phi} + 2.5 \dot{\phi} + 6.4398 \phi = 0$$
  $$0.461573 \ddot{\phi} + 2.5 \dot{\phi} + 6.4398 \phi = 0$$
  - Frekuensi alami tak teredam: $\omega_n = \sqrt{\frac{6.4398}{0.461573}} = 3.735\text{ rad/s}$ ($f_n = 0.594\text{ Hz}$).
  - Koefisien redaman kritis: $c_c = 2 \sqrt{M_{44} K_0} = 2 \sqrt{0.461573 \times 6.4398} = 3.448\text{ N m s/rad}$.
  - Rasio redaman: $\zeta = \frac{2.5}{3.448} = 0.725$ (pada regim kecepatan sudut tinggi, redaman kuadratik $K_{p|p|} = 10.0$ menaikkan $\zeta_{\text{eff}} > 1.0$, menjadikan sistem *overdamped* / teredam kuat).
- **Hasil Pengukuran Runtime:**
  Wahana kembali tegak secara halus tanpa osilasi berlebih (*deadbeat return*). Waktu redam untuk mencapai $|\phi| < 0.5^\circ$ pada Gazebo Sim adalah **$1.16\text{ detik}$**, identik dengan model Fossen ($1.16\text{ detik}$), dengan RMSE sudut roll sebesar **$0.002^\circ$**.

### 6.4 Uji 5: Konsistensi Sumbu Koordinat & Polaritas Arah (+X Surge, +Y Sway, +Mz Yaw)
*Grafik Validasi:* [`figures/fig5_test5_coordinate_axes.png`](figures/fig5_test5_coordinate_axes.png)

Pengujian sekuensial memverifikasi tidak adanya inversi tanda matematis antara representasi Gazebo Sim (FLU) dan Fossen (FRD):
1. **Tahap 1 ($0.5 \le t < 2.0\text{ s}$):** Dorongan maju $+15.0\text{ N}$ menghasilkan kecepatan surge terukur $u = +0.45\text{ m/s} > 0$.
2. **Tahap 2 ($3.0 \le t < 4.5\text{ s}$):** Gaya lateral starboard $+15.0\text{ N}$ (FRD) diinjeksikan sebagai $-15.0\text{ N}$ (FLU), menghasilkan kecepatan sway terukur $v = +0.43\text{ m/s} > 0$.
3. **Tahap 3 ($5.5 \le t < 7.0\text{ s}$):** Momen yaw putar kanan $+2.5\text{ N m}$ (FRD) diinjeksikan sebagai $-2.5\text{ N m}$ (FLU), menghasilkan kecepatan yaw rate terukur $r = +0.32\text{ rad/s} > 0$.
Semua polaritas tanda matematis terkonfirmasi **$100\%$ konsisten**.

### 6.5 Uji 6: Analisis Station Keeping Lup Tertutup (Closed-Loop Depth Hold via ArduSub SITL)
Berdasarkan arsitektur perangkat lunak penuh MANTRA ROV:
- ROV memiliki daya apung positif alami sebesar $+3.9373\text{ N}$.
- Mode `ALT_HOLD` / `DEPTH_HOLD` pada ArduSub SITL mengaktifkan kontroler PID kedalaman internal yang membaca sensor barometer/tekanan air pada port MAVLink UDP `9002`.
- Empat pendorong vertikal (Thruster 5, 6, 7, dan 8) secara otomatis menghasilkan gaya dorong ke bawah sebesar:
  $$T_{\text{vert,ss}} = \frac{B - W}{4} = \frac{3.9373\text{ N}}{4} \approx 0.984\text{ N per pendorong}$$
- Kapasitas pendorong T200 adalah $\sim 50\text{ N}$. Oleh karena itu, beban apung positif hanya mengonsumsi **$1.97\%$** dari kapasitas daya dorong vertikal, menyisakan **$98\%$ thrust headroom** untuk manuver dinamis menyelam ke bawah rintangan (*diving under obstacle*).

---

## 7. ANALISIS DISKREPANSI & TEMUAN KRITIS RUNTIME SIMULASI

Selama pengujian runtime, ditemukan dua perilaku mendasar dari sistem Gazebo Sim yang menjadi catatan ilmiah berharga:
1. **Mekanisme Akumulasi Wrench Persisten pada `ApplyLinkWrench`:**  
   Modul `gz::sim::systems::ApplyLinkWrench` menggunakan struktur data internal `std::vector<EntityWrench>` untuk menyimpan gaya persisten. Jika pesan diterbitkan berulang kali tanpa dibersihkan melalui `/world/<world_name>/wrench/clear`, simulator akan mengakumulasi setiap gaya secara linier ($N \times F$). Penemuan ini memungkinkan pengujian dilakukan dengan publikasi tepat satu kali (*single-shot publication*), menghasilkan akurasi teoretis $0.00\%$.
2. **Ketiadaan Efek Angin pada ROV:**  
   Meskipun berkas world mendefinisikan plugin `WindEffects`, model `bluerov2_heavy/model.sdf` tidak mengaktifkan tag `<enable_wind>`, sehingga wahana bawah air terlindung dari gangguan angin atmosfer, memastikan keselarasan penuh terhadap asumsi fluida tenang Fossen ($\tau_{\text{current}} = 0$).

---

## 8. ISU YANG BELUM TERSELESAIKAN & REKOMENDASI UNTUK ROV FISIK (TIER 3)

Meskipun model matematika Fossen dan runtime simulasi Gazebo Sim telah terbukti konsisten $100\%$, pengujian fisik pada perangkat keras asli di lapangan masih menyisakan parameter empiris yang **BELUM TERVERIFIKASI FISIK**:
1. **Koefisien Massa Tambah Translasi ($X_{\dot{u}}, Y_{\dot{v}}, Z_{\dot{w}} = 0$):**  
   Pada `model.sdf`, nilai massa tambah translasi disetel nol. Pada air nyata, percepatan air di sekitar bodi bervolume $13.4\text{ liter}$ akan menyumbang inersia tambah nyata ($M_A \approx 6\text{–}18\text{ kg}$). Kalibrasi eksperimental *bollard pull* dan uji akselerasi step di kolam uji sangat direkomendasikan.
2. **Efek Kabel Tether:**  
   Simulasi saat ini memodelkan BlueROV2 tanpa drag dan momen puntir kabel kendali (tether). Pada perairan Sadeng berkedalaman $> 10\text{ m}$, arus laut pada kabel tether akan menimbulkan gaya seret signifikan pada sumbu $Y$ dan $Z$.
3. **Deadband & Non-linieritas ESC Thruster:**  
   Thruster T200 fisik memiliki daerah mati kendali (*deadband*) pada rentang sinyal PWM $1475\text{–}1525\ \mu\text{s}$ yang perlu diintegrasikan ke matriks alokasi daya dorong sebelum uji laut.

---

## 9. INDEKS ARTIFAK DAN BERKAS HASIL PENGUJIAN

Seluruh skrip pengujian, data mentah telemetri, model referensi, dan grafik komparasi tersimpan secara persisten pada direktori kerja:
- Laporan Utama: [`runtime_validation_report.md`](runtime_validation_report.md)
- Manifest Lingkungan: [`runtime_environment.md`](runtime_environment.md)
- Protokol Rencana Uji: [`runtime_test_plan.md`](runtime_test_plan.md)
- Log Eksekusi Lengkap: [`runtime_validation_log.txt`](runtime_validation_log.txt)
- Tabel Ringkasan Kuantitatif: [`runtime_test_summary.csv`](runtime_test_summary.csv)
- Model Referensi Fossen 6-DOF: [`runtime_reference_model.py`](runtime_reference_model.py)
- Skrip Pengambil Telemetri Gazebo: [`runtime_capture.py`](runtime_capture.py)
- Skrip Pembanding & Generator Grafik: [`runtime_compare.py`](runtime_compare.py)
- Folder Data Mentah CSV (5 Uji): [`runtime_data/`](runtime_data/)
- Folder Grafik Analisis (5 Plot): [`figures/`](figures/)

