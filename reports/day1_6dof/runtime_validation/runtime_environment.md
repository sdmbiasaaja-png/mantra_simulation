# MANIFEST LINGKUNGAN RUNTIME GAZEBO SIMULASI & WORKSPACE AUDIT
## Target Validasi Model Gerak 6-DOF BlueROV2 Heavy (Fossen Ch. 2, 3, 6)

**Tanggal:** 27 Oktober 2026  
**Penulis/Auditor:** Tim Autonomous ROV MANTRA  
**Workspace:** `~/Documents/mantrarov_ws`  
**Lokasi Laporan:** `reports/day1_6dof/runtime_validation/runtime_environment.md`  

---

## 1. Spesifikasi Sistem Operasi & Platform Komputasi

| Entitas | Nilai Konfigurasi Terverifikasi | Sumber / Verifikasi |
| :--- | :--- | :--- |
| **Sistem Operasi** | Ubuntu 22.04.5 LTS (Jammy Jellyfish) | `/etc/os-release` |
| **Arsitektur Host** | `x86_64` GNU/Linux | `uname -m` |
| **Versi Kernel** | `6.8.0-138-generic` | `uname -r` |
| **Distribusi ROS 2** | ROS 2 Humble Hawksbill | `/opt/ros/humble/setup.bash` |
| **Versi Gazebo Sim** | Gazebo Sim 8.15.0 (Harmonic, binary `gz-sim8`) | `gz sim --version` |
| **Versi GZ Transport** | `gz-transport13` (libgz-transport13.so) | Python binding `from gz.transport13 import Node` |
| **Versi GZ Messages** | `gz-msgs10` (Protobuf v3/v4 bindings) | Python binding `from gz.msgs10 import ...` |
| **Physics Engine** | DART (Dynamic Animation and Robotics Toolkit) | Default backend Gazebo Sim 8 |
| **Physics Step Size ($\Delta t$)** | `0.001 s` ($1000\text{ Hz}$ update rate) | SDF World `<max_step_size>0.001</max_step_size>` |
| **Real-Time Factor (RTF)** | $1.0\times$ (Target real-time) | SDF World `<real_time_factor>1.0</real_time_factor>` |

---

## 2. Peta Berkas Model & World Simulasi

Berdasarkan audit ketat integritas berkas, berkas model dan world yang benar-benar dimuat oleh simulator saat eksekusi runtime adalah:

1. **Model SDF Aktif:**  
   - Jalur: `~/Documents/mantrarov_ws/src/bluerov2_gz/models/bluerov2_heavy/model.sdf`  
   - Status Integritas: Identik 100% (`cmp -s` lulus tanpa perbedaan) terhadap `install/bluerov2_gz/share/bluerov2_gz/models/bluerov2_heavy/model.sdf`.
   - File template: `src/bluerov2_gz/models/bluerov2_heavy/model.sdf.in`.

2. **World SDF Aktif:**  
   - Jalur: `~/Documents/mantrarov_ws/src/bluerov2_gz/worlds/bluerov2_heavy_underwater.world`  
   - Status Integritas: Identik 100% terhadap `install/bluerov2_gz/share/bluerov2_gz/worlds/bluerov2_heavy_underwater.world`.

3. **Konfigurasi Tambahan:**  
   - Jalur: `~/Documents/mantrarov_ws/src/bluerov2_gz/models/bluerov2_heavy/configs.yaml`  
   - Catatan: Menampung data visualisasi dan parameter legacy. Ditemukan diskrepansi pada koefisien redaman rotasi linier yang diaudit pada Bagian 5.

---

## 3. Topologi Plugin Gazebo & Inter-Process Communication (IPC)

### 3.1 Plugin Tingkat World (`bluerov2_heavy_underwater.world`)
* **`gz::sim::systems::Physics`:** Menyediakan integrasi numerik dinamika kaku multi-badan (DART 1000 Hz).
* **`gz::sim::systems::Sensors`:** Manajemen update IMU, kamera visual stereo, dan sonar.
* **`gz::sim::systems::Buoyancy`:**  
  - `<uniform_fluid_density>1000.0</uniform_fluid_density>` ($\rho = 1000\text{ kg/m}^3$).  
  - Mengkalkulasi gaya apung Archimedes dari volume geometri collision kotak base_link:  
    $$V_{\text{disp}} = 0.457 \times 0.575 \times 0.051 = 0.0134015\text{ m}^3 \implies B = \rho g V = 131.424\text{ N}$$
* **`gz::sim::systems::ApplyLinkWrench`:**  
  - Menyediakan injeksi gaya/momen eksternal dinamis dan uji gangguan arus laut.  
  - Topik Instant (1-step): `/world/bluerov2_heavy_underwater/wrench` (`gz.msgs.EntityWrench`)  
  - Topik Persistent: `/world/bluerov2_heavy_underwater/wrench/persistent` (`gz.msgs.EntityWrench`)  
  - Topik Clear: `/world/bluerov2_heavy_underwater/wrench/clear` (`gz.msgs.Entity`)
* **`gz::sim::systems::ParticleEmitter` & `WindEffects`:** Pengaruh partikel visual dan arus lingkungan Pantai Sadeng.

### 3.2 Plugin Tingkat Model (`model.sdf`)
* **`gz::sim::systems::Hydrodynamics`:**  
  - Menerapkan persamaan Fossen Bab 6 untuk Added Mass ($M_A$) dan Damping ($D(\nu) = D_{lin} + D_{quad}|\nu|$) langsung pada `base_link`.
* **`gz::sim::systems::Thruster` (8 Unit):**  
  - 4 pendorong horizontal (Thruster 1 s/d 4) berkonfigurasi vektor 45 derajat.  
  - 4 pendorong vertikal (Thruster 5 s/d 8) berorientasi heave murni.  
  - Karakteristik: `propeller_diameter = 0.1 m`, `thrust_coefficient = 0.02`.  
  - Topik Kendali: `/model/bluerov2_heavy/joint/thruster{1..8}_joint/cmd_thrust` (`gz.msgs.Double`).
* **`gz::sim::systems::OdometryPublisher`:**  
  - Memublikasikan ground-truth pose dan twist 6-DOF ROV pada frekuensi 50 Hz.  
  - Topik: `/model/bluerov2_heavy/odometry` (`gz.msgs.Odometry`).
* **`ArduPilotPlugin`:**  
  - Komunikasi MAVLink SITL via JSON UDP port `9002` ke `ardusub`.

---

## 4. Konvensi Kerangka Koordinat & Transformasi Kinematika

Untuk menghindari kebingungan matematis antara Gazebo Sim (konvensi robotika darat ENU/FLU) dan buku Thor I. Fossen (konvensi hidrodinamika laut NED/FRD), seluruh transformasi didefinisikan secara eksplisit:

### 4.1 Posisi Inersial ($\eta_1$)
* **Gazebo Inersial:** East-North-Up (ENU): $x_{\text{ENU}}$ (East), $y_{\text{ENU}}$ (North), $z_{\text{ENU}}$ (Upward).
* **Fossen Inersial:** North-East-Down (NED): $x_{\text{NED}}$ (North), $y_{\text{NED}}$ (East), $z_{\text{NED}}$ (Down/Depth).
* **Hubungan Transformasi:**
  $$\begin{bmatrix} x_{\text{NED}} \\ y_{\text{NED}} \\ z_{\text{NED}} \end{bmatrix} = \begin{bmatrix} 0 & 1 & 0 \\ 1 & 0 & 0 \\ 0 & 0 & -1 \end{bmatrix} \begin{bmatrix} x_{\text{ENU}} \\ y_{\text{ENU}} \\ z_{\text{ENU}} \end{bmatrix}$$

### 4.2 Kecepatan Bodi ($\nu_1 = [u, v, w]^T$ dan $\nu_2 = [p, q, r]^T$)
* **Gazebo Bodi:** Forward-Left-Up (FLU): $x_b$ (Forward), $y_b$ (Port/Left), $z_b$ (Up).
* **Fossen Bodi:** Forward-Right-Down (FRD): $x_b$ (Bow/Forward), $y_b$ (Starboard/Right), $z_b$ (Keel/Down).
* **Hubungan Transformasi:**
  $$\begin{bmatrix} u_{\text{FRD}} \\ v_{\text{FRD}} \\ w_{\text{FRD}} \end{bmatrix} = \begin{bmatrix} 1 & 0 & 0 \\ 0 & -1 & 0 \\ 0 & 0 & -1 \end{bmatrix} \begin{bmatrix} v_{x,\text{FLU}} \\ v_{y,\text{FLU}} \\ v_{z,\text{FLU}} \end{bmatrix}$$
  $$\begin{bmatrix} p_{\text{FRD}} \\ q_{\text{FRD}} \\ r_{\text{FRD}} \end{bmatrix} = \begin{bmatrix} 1 & 0 & 0 \\ 0 & -1 & 0 \\ 0 & 0 & -1 \end{bmatrix} \begin{bmatrix} \omega_{x,\text{FLU}} \\ \omega_{y,\text{FLU}} \\ \omega_{z,\text{FLU}} \end{bmatrix}$$

---

## 5. Audit Diskrepansi Parameter: `model.sdf` vs `configs.yaml`

Pemeriksaan silang kode menemukan perbedaan parameter redaman linier rotasi antara berkas model SDF dan berkas YAML:

| Parameter Fisik | Notasi Fossen | Nilai di `model.sdf` (Runtime Ground Truth) | Nilai di `configs.yaml` (Audit Tambahan) | Keputusan Analisis |
| :--- | :---: | :---: | :---: | :--- |
| Redaman Linier Roll | $K_p$ | **$-2.50\text{ N m s/rad}$** | $-1.00\text{ N m s/rad}$ | Gunakan `model.sdf` karena diparsing langsung oleh `gz-sim8`. |
| Redaman Linier Pitch | $M_q$ | **$-2.50\text{ N m s/rad}$** | $-1.00\text{ N m s/rad}$ | Gunakan `model.sdf` karena diparsing langsung oleh `gz-sim8`. |
| Redaman Linier Yaw | $N_r$ | **$-3.00\text{ N m s/rad}$** | $-1.50\text{ N m s/rad}$ | Gunakan `model.sdf` karena diparsing langsung oleh `gz-sim8`. |

*Catatan Kritis:* Nilai dalam `model.sdf` menghasilkan pemulihan sudut roll/pitch yang lebih teredam secara kuat, selaras dengan stabilitas metacentric kendaraan fisik BlueROV2 Heavy.

