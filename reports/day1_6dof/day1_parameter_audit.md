# LAPORAN AUDIT PARAMETER FISIK & HIDRODINAMIKA BLUEROV2 HEAVY
**Hari 1 (Senin): Audit Model Lokal, Verifikasi Parameter, dan Perilaku Plugin Simulasi**
**Lokasi File Workspace:** `~/Documents/mantrarov_ws/`

---

## 1. Ringkasan Eksekutif & Hirarki Sumber Kebenaran (*Single Source of Truth*)

Audit ini dilakukan secara ketat pada seluruh file lokal yang berada di dalam repositori aktif simulasi, bukan parameter generik repositori publik.

### Hirarki Pemanggilan File oleh Sistem Simulasi
1. **File Eksekusi Utama Gazebo Sim:**
   * World yang dijalankan: [`src/bluerov2_gz/worlds/bluerov2_heavy_underwater.world`](../../src/bluerov2_gz/worlds/bluerov2_heavy_underwater.world) (dipanggil oleh `sim_launch.py:16`).
   * Model kendaraan yang dimuat: [`src/bluerov2_gz/models/bluerov2_heavy/model.sdf`](../../src/bluerov2_gz/models/bluerov2_heavy/model.sdf).
2. **File Konfigurasi Parameter Asal (*Source Config*):**
   * [`src/bluerov2_gz/models/bluerov2_heavy/configs.yaml`](../../src/bluerov2_gz/models/bluerov2_heavy/configs.yaml).
   * Template generator: [`src/bluerov2_gz/models/bluerov2_heavy/model.sdf.in`](../../src/bluerov2_gz/models/bluerov2_heavy/model.sdf.in).
   * Skrip generator: [`src/bluerov2_gz/scripts/generate_model.py`](../../src/bluerov2_gz/scripts/generate_model.py).
3. **Deskripsi Kinematika Robot (ROS 2 / RViz / TF Tree):**
   * [`src/orca4/orca_description/urdf/bluerov2_heavy.urdf`](../../src/orca4/orca_description/urdf/bluerov2_heavy.urdf).

> [!IMPORTANT]
> **Keputusan Sumber Kebenaran (*Ground Truth*):**
> File `model.sdf` adalah file XML yang diparsing langsung oleh runtime Gazebo Sim (`gz-sim8`). Jika terdapat perbedaan angka antara `configs.yaml` dan `model.sdf` (misalnya pada redaman rotasi linier), **nilai pada `model.sdf` adalah nilai yang secara aktual menggerakkan dinamika fisika kendaraan di dalam simulasi**.

---

## 2. Audit Perubahan Git yang Belum Di-Commit (*Uncommitted Git Status*)

Pemeriksaan status Git dilakukan secara non-destruktif (`git status -s` dan `git diff` tanpa mengubah berkas apapun):
* Pada paket `src/bluerov2_gz/`:
  - `models/bluerov2_heavy/configs.yaml`: Nilai `buoyancy_adjustment` dinaikkan dari `0.1` ke `0.3`, dan ditambahkan blok redaman linier awal.
  - `models/bluerov2_heavy/model.sdf`: Ketebalan collision box diubah dari `0.050 m` menjadi `0.051 m` (menghasilkan volume apung $0.0134015\text{ m}^3$ dan massa displacemen $13.4015\text{ kg}$). Koefisien redaman rotasi linier dituning ke $kP=-2.5, mQ=-2.5, nR=-3.0$. Ditambahkan sensor kamera stereo dan sonar Ping360.
  - `worlds/bluerov2_heavy_underwater.world`: Ditambahkan sistem partikel cuaca hujan Pantai Sadeng, rintangan Paus Biru dinamis, dan Kapal Selam Riset.

Seluruh perubahan lokal ini dijaga keutuhannya dan tidak diubah maupun ditimpa.

---

## 3. Verifikasi Rinci Parameter Fisik & Hidrodinamika

Berikut adalah perbandingan nilai parameter dari petunjuk awal pengguna terhadap isi aktual file repositori:

| Parameter Uji | Target Uji Awal | Nilai Terverifikasi di `model.sdf` | Nilai di `configs.yaml` | Nomor Baris Sumber | Satuan SI | Status Audit |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Massa Kering ($m$)** | $13.0\text{ kg}$ | **$13.0$** | $13.0$ | `model.sdf:11` | $\text{kg}$ | **LULUS** |
| **Pose Inertial (CG)** | $[0, 0, 0.011]$ | **$[0.0, 0.0, 0.011]$** | $[0.0, 0.0, 0.011]$ | `model.sdf:10` | $\text{m}$ | **LULUS** |
| **Inersia Roll ($I_{xx,G}$)** | $0.26$ | **$0.26$** | $0.26$ | `model.sdf:13` | $\text{kg m}^2$ | **LULUS** |
| **Inersia Pitch ($I_{yy,G}$)**| $0.23$ | **$0.23$** | $0.23$ | `model.sdf:16` | $\text{kg m}^2$ | **LULUS** |
| **Inersia Yaw ($I_{zz,G}$)**  | $0.37$ | **$0.37$** | $0.37$ | `model.sdf:18` | $\text{kg m}^2$ | **LULUS** |
| **Pose Collision (CB)**| $[0, 0, 0.060]$ | **$[0.0, 0.0, 0.060]$** | $[0.0, 0.0, 0.060]$ | `model.sdf:33` | $\text{m}$ | **LULUS** |
| **Ukuran Collision Box**| $0.457 \times 0.575 \times 0.051$ | **$0.457 \times 0.575 \times 0.051$** | Box: $0.457 \times 0.575 \times 0.254$ | `model.sdf:36` | $\text{m}$ | **LULUS** |
| **Massa Tambah Translasi** | $X_{\dot{u}}=Y_{\dot{v}}=Z_{\dot{w}}=0$ | **$0, 0, 0$** | `xDotU: 0, yDotV: 0, zDotW: 0` | `model.sdf:133-135` | $\text{kg}$ | **LULUS** |
| **Massa Tambah Rotasi** | $K_{\dot{p}}=M_{\dot{q}}=N_{\dot{r}}=-0.2$| **$-0.2, -0.2, -0.2$** | (default nol) | `model.sdf:136-138` | $\text{kg m}^2$ | **LULUS** |
| **Redaman Linier Translasi** | $X_u=-4, Y_v=-8, Z_w=-12$ | **$-4.0, -8.0, -12.0$** | $-4.0, -8.0, -12.0$ | `model.sdf:140-142` | $\text{N s/m}$ | **LULUS** |
| **Redaman Linier Rotasi** | Periksa kP, mQ, nR | **$kP=-2.5, mQ=-2.5, nR=-3.0$** | $kP=-1.0, mQ=-1.0, nR=-1.5$ | `model.sdf:143-145` | $\text{N m s/rad}$ | **DIVERIFIKASI (SDF)** |
| **Redaman Kuadratik Translasi**| $-58.42, -55.137, -124.818$ | **$-58.42, -55.137, -124.818$** | Dihitung otomatis | `model.sdf:147-149` | $\text{kg/m}$ | **LULUS** |
| **Redaman Kuadratik Rotasi** | $-10, -10, -15$ | **$-10.0, -10.0, -15.0$** | Dihitung otomatis | `model.sdf:150-152` | $\text{kg m}^2$ | **LULUS** |
| **Densitas Fluida** | $1000.0\text{ kg/m}^3$ | **$1000.0$** | $1000.0$ | `model.sdf:131` | $\text{kg/m}^3$ | **LULUS** |

---

## 4. Analisis Mendalam Implementasi Plugin Fisika

### A. Perilaku Plugin Buoyancy (`gz-sim-buoyancy-system`)
1. **Bagaimana Gaya Apung Dihitung:**
   Plugin `gz::sim::systems::Buoyancy` di dalam Gazebo Sim menghitung gaya apung berdasarkan **seluruh elemen `<collision>` yang ada pada link robot**:
   $$V = \sum V_{\text{collision}} = 0.457\text{ m} \times 0.575\text{ m} \times 0.051\text{ m} = 0.013401525\text{ m}^3$$
   Dengan densitas fluida $\rho = 1000.0\text{ kg/m}^3$, massa air yang dipindahkan adalah:
   $$m_{\text{disp}} = \rho V = 13.401525\text{ kg}$$
2. **Gaya Apung Bersih (*Net Buoyancy*):**
   $$W = m \cdot g = 13.0\text{ kg} \times 9.80665\text{ m/s}^2 = 127.486\text{ N}$$
   $$B = \rho V g = 13.401525\text{ kg} \times 9.80665\text{ m/s}^2 = 131.424\text{ N}$$
   $$\Delta F_z = B - W = +3.938\text{ N} \quad (\approx +0.4015\text{ kg positive buoyancy})$$
   *Interpretasi Fisik:* BlueROV2 Heavy memiliki gaya apung positif sekitar $400\text{ gram}$. Hal ini merupakan desain standar kendaraan bawah air nirawak agar ROV dapat mengapung perlahan ke permukaan jika terjadi kegagalan daya (*fail-safe surfacing*).
3. **Pusat Apung (CB) vs. Pusat Gravitasi (CG):**
   * Di dalam SDF body frame (FLU, $Z$ ke atas):
     $$z_B = +0.060\text{ m}, \quad z_G = +0.011\text{ m}$$
     $$\overline{BG} = z_B - z_G = 0.060 - 0.011 = +0.049\text{ m} = +49\text{ mm}$$
   * Karena Pusat Apung ($z_B$) berada **$49\text{ mm}$ di atas Pusat Gravitasi ($z_G$)**, ROV memiliki stabilitas metasentrik statis yang sangat kuat. Setiap kali ROV mengalami kemiringan roll ($\phi$) atau pitch ($\theta$), pasangan gaya berat dan gaya apung akan menciptakan momen pemulih (*righting moment*) yang menegakkan kembali ROV ke posisi datar.

### B. Perilaku Plugin Hidrodinamika (`gz-sim-hydrodynamics-system`)
1. **Penerapan Massa Tambah (*Added Mass*):**
   * Di dalam `model.sdf`: $X_{\dot{u}} = Y_{\dot{v}} = Z_{\dot{w}} = 0$, sedangkan $K_{\dot{p}} = M_{\dot{q}} = N_{\dot{r}} = -0.2$.
   * Plugin `gz::sim::systems::Hydrodynamics` menghitung gaya massa tambah secara eksplisit melalui aproksimasi diferensiasi kecepatan numerik:
     $$\mathbf{F}_A = - \mathbf{M}_A \dot{\boldsymbol{\nu}}$$
   * Suku rotasi $K_{\dot{p}} = -0.2$ menambahkan inersia virtual air sebesar $+0.2\text{ kg m}^2$ pada ketiga sumbu putar, sehingga inersia total pada sumbu roll menjadi $0.2616 + 0.2 = 0.4616\text{ kg m}^2$, pitch $0.2316 + 0.2 = 0.4316\text{ kg m}^2$, dan yaw $0.37 + 0.2 = 0.57\text{ kg m}^2$. Hal ini mencegah osilasi sudut berfrekuensi tinggi di air.
2. **Penerapan Gaya Hambat / Redaman (*Hydrodynamic Damping*):**
   * Plugin menerapkan rumus kuadratik dan linier gabungan:
     $$F_{D,i} = X_i u_i + X_{i|i|} u_i |u_i|$$
   * Konvensi tanda parameter di SDF adalah **negatif** ($X_u < 0, X_{u|u|} < 0$), sehingga gaya hambat yang dihasilkan selalu berlawanan arah dengan kecepatan gerak ($\mathbf{F}_D \cdot \boldsymbol{\nu} \le 0$).

---

## 5. Konfigurasi Delapan Pendorong (*8-Thruster T200 Vector Configuration*)

BlueROV2 Heavy dilengkapi dengan 8 pendorong BlueRobotics T200 yang disusun secara simetris:
* **4 Pendorong Horizontal (T1 s/d T4) — Membentuk Formasi Vektor 45°:**
  - $T_1$ (Depan Kanan, CCW): Posisi $[+0.140, -0.092, 0.0]\text{ m}$, Vektor dorong: $[-0.7071, -0.7071, 0.0]^T$
  - $T_2$ (Depan Kiri, CCW): Posisi $[+0.140, +0.092, 0.0]\text{ m}$, Vektor dorong: $[-0.7071, +0.7071, 0.0]^T$
  - $T_3$ (Belakang Kanan, CW): Posisi $[-0.140, -0.092, 0.0]\text{ m}$, Vektor dorong: $[+0.7071, -0.7071, 0.0]^T$
  - $T_4$ (Belakang Kiri, CW): Posisi $[-0.140, +0.092, 0.0]\text{ m}$, Vektor dorong: $[+0.7071, +0.7071, 0.0]^T$
* **4 Pendorong Vertikal (T5 s/d T8) — Dorongan Murni Sumbu $Z$:**
  - $T_5$ (Depan Kanan, CCW): Posisi $[+0.118, -0.215, +0.064]\text{ m}$, Vektor dorong: $[0.0, 0.0, -1.0]^T$
  - $T_6$ (Depan Kiri, CW): Posisi $[+0.118, +0.215, +0.064]\text{ m}$, Vektor dorong: $[0.0, 0.0, -1.0]^T$
  - $T_7$ (Belakang Kanan, CW): Posisi $[-0.118, -0.215, +0.064]\text{ m}$, Vektor dorong: $[0.0, 0.0, -1.0]^T$
  - $T_8$ (Belakang Kiri, CCW): Posisi $[-0.118, +0.215, +0.064]\text{ m}$, Vektor dorong: $[0.0, 0.0, -1.0]^T$

Kombinasi formasi ini memberikan otoritas kendali penuh 6-DOF (Surge, Sway, Heave, Roll, Pitch, Yaw) tanpa keterikatan non-holonomik (*fully omnidirectional*).

