# 📘 Dokumen Arsitektur & Strategi Tuning Presisi BlueROV2
*Disusun untuk: Lead Control System Engineer*

Dokumen ini adalah referensi arsitektur teknis dan panduan komprehensif untuk mencapai performa navigasi dan kendali yang sangat stabil, presisi, dan minim *error* pada sistem *Autonomous Underwater Vehicle* (AUV/ROV) berbasis ROS 2, MOOS-IvP, dan ArduSub.

---

## 1. General Onboarding & Operasi Sistem

### Instalasi & Build System
Proyek ini dibangun menggunakan `colcon` di atas sistem ROS 2 Humble. Selalu jalankan perintah berikut dari root *workspace* setiap ada perubahan kode:
```bash
cd ~/bluerov_ws
colcon build --symlink-install
source install/setup.bash
```
*(Gunakan `--packages-select <nama_paket>` untuk mempercepat kompilasi pada modul spesifik).*

### Menjalankan Environment (Launch)
Jalankan skrip *launcher* utama yang akan memanggil seluruh *node* (Gazebo, MAVROS, pAntler/MOOS):
```bash
./scripts/run_sim.sh
```
Jalankan Web Dashboard PID Tuning di terminal terpisah:
```bash
python3 src/rov_control_dashboard/dashboard_server.py
```

### 🔧 Troubleshooting Umum
* **Blank Gazebo / Crash:** Terjadi jika terdapat *zombie process* dari sesi sebelumnya. Bersihkan dengan: `killall -9 MOOSDB pNodeReporter pHelmIvP ros2_moos_bridge; pkill -9 -f gz; pkill -9 -f ardusub`
* **Mavlink Routing Conflict:** Jika `MAVROS` gagal mendapatkan *heartbeat*, pastikan port UDP SITL (14550/14551) tidak sedang dibajak oleh sesi QGroundControl tersembunyi.
* **ROV Mengabaikan Mode Otonom:** Pastikan `base_controller` telah menerima sinyal `/conn` (True) dari *arbiter*.

---

## 2. Arsitektur Sistem (Closed-Loop Data Flow)

Sistem ini beroperasi dengan **Cascaded Control Architecture** (Kendali Bertingkat) yang memisahkan *High-Level Cognition* dari *Low-Level Actuation*.

```mermaid
flowchart TD
    A[Gazebo Physics] -- "IMU, DVL, Depth" --> B[ArduSub SITL]
    B -- "MAVLink" --> C[MAVROS / ROS 2]
    C -- "Odometry & State" --> D[ros2_moos_bridge]
    D -- "NODE_REPORT" --> E[MOOSDB & pHelmIvP]
    E -- "DESIRED_HEADING / SPEED" --> D
    D -- "Nav PID (Twist / cmd_vel)" --> F[base_controller]
    F -- "RC_OVERRIDE" --> C
    C -- "MAVLink" --> B
    B -- "Thruster PWM" --> A
```

1. **Plant & Sensors (Gazebo $\rightarrow$ ArduSub):** Sensor hidrodinamika di Gazebo disimulasikan dan dikirim ke *flight controller* ArduSub.
2. **Middleware (MAVROS $\rightarrow$ ROS 2):** ArduSub menyiarkan *state estimation* ke ROS 2 melalui MAVLink (diterjemahkan oleh MAVROS).
3. **Cognition (ROS 2 $\rightarrow$ MOOS-IvP):** `ros2_moos_bridge` membungkus *pose* ROV ke dalam *string* NMEA-style (`NODE_REPORT`) yang dimasukkan ke `MOOSDB`.
4. **Decision & Actuation (MOOS-IvP $\rightarrow$ ROS 2 $\rightarrow$ ArduSub):** `pHelmIvP` menghitung lintasan (objektif IvP) dan menghasilkan `DESIRED_HEADING`. Nilai ini dikonversi menjadi perintah kecepatan putar otonom oleh kendali PD di *bridge*, diteruskan ke `base_controller`, dan berakhir sebagai injeksi *RC Override* ke ArduSub.

---

## 3. Penjelasan Kode Python (Dashboard & Filter)

### `dashboard_server.py` (Kamera & PID Web UI)
Skrip ini dirancang secara terpisah (*decoupled*) dari *control loop* utama untuk memastikan *rendering* UI tidak memakan *CPU cycle* yang krusial bagi PID.
* **Multi-threading:** Menjalankan Flask HTTP Server di *thread* utama dan `rclpy.spin()` di *daemon thread*.
* **Parameter Service:** Parameter PID (`kp_yaw`, `kd_yaw`) disetel secara dinamis (*on-the-fly*) menggunakan antarmuka `rcl_interfaces/srv/SetParameters` yang menyuntikkan nilai langsung ke RAM `ros2_moos_bridge` tanpa *restart*.

### `ros2_moos_bridge.py` (Lightweight Logic & LPF)
Di dalam *bridge*, kita menghadapi tantangan *noisy sensor data* (terutama *yaw rate* turunan).
* **Low-Pass Filter (LPF):** Diimplementasikan *Exponential Moving Average* pada *derivative error* untuk mencegah *Derivative Kick* (hentakan akibat *noise*).
  ```python
  raw_derr = (heading_error_rad - self.last_heading_err) / dt
  self.filtered_heading_rate = (0.10 * raw_derr) + (0.90 * self.filtered_heading_rate)
  ```
* **State Machine Sederhana:** Memisahkan *state* `PARK` (menunggu), `DRIVE` (otonom berjalan), dan pengambilalihan mode penguncian `MOOS_MANUAL_OVERRIDE`.

---

## 4. Mode Operasi & Pengambilalihan Mode

### Mode Manual (Joystick)
Input terbaca melalui `/joy`, diproses oleh `rov_joystick.py` yang melakukan pemetaan *axis* ke struktur *array* 8-*channel*. Sinyal ini ditembakkan langsung ke topik `/mavros/rc/override`. `control_arbiter.py` berada dalam *state standby*.

### Mode Autonomous (MOOS-IvP)
Saat pengguna menekan tombol *Action* (X), `rov_joystick.py` memanggil *service* `/control/set_autonomous` ke `control_arbiter`. 
Otoritas bergeser:
1. `ros2_moos_bridge` mengirim `DEPLOY=true` ke MOOS.
2. *Bridge* menembak *service* `/conn` (True) ke `base_controller` untuk membuka keran *mux* penerima `/cmd_vel`.
3. Sinyal manual diabaikan sepenuhnya; kemudi dikunci murni oleh luaran fungsi IvP Helm.

---

## 5. 🎯 Strategi Tuning & Kendali Presisi (Dari Hulu ke Hilir)

Sebagai Lead Control System Engineer, untuk mencapai performa navigasi dengan *steady-state error* mendekati nol dan menghilangkan *overshoot*, perhatikan rantai tuning berikut:

### A. ArduSub & QGC (Low-Level Control)
Fokus pada *Inner Loop* (Stabilisasi *Attitude* dan *Rate*).
* **Tuning PID Rate (`ATC_RAT_*`):** Atur *Proportional* (P) hingga ROV responsif, lalu naikkan *Derivative* (D) untuk menekan *overshoot* mekanis baling-baling.
* **Mencegah Integral Windup:** Batasi nilai `ATC_RAT_YAW_IMAX` agar kesalahan *integral* yang menumpuk akibat arus air (*current disturbance*) tidak menyebabkan ROV tiba-tiba "melenting" keras saat bermanuver.

### B. Gazebo Physics (Plant Model)
Kendali sebagus apa pun akan gagal jika *plant* disimulasikan secara tidak realistis.
* **Hydrodynamic Damping:** Pastikan parameter `<quadratic_damping>` (Mewakili $D = \frac{1}{2}\rho C_d A v^2$) disetel akurat di file SDF. Gaya hambat air harus secara natural meredam laju ROV, membantu *Derivative gain* bekerja lebih santai.
* **Added Mass:** Massa air yang ikut terseret (*added mass*) membuat inersia ROV lebih besar dari massa fisiknya. Jika inersia asimetris, respons *pitch* dan *yaw* harus di-tuning terpisah.

### C. MOOS-IvP (High-Level Control & Path Planning)
Konfigurasi *Behavior* sangat memengaruhi presisi *track-line following*:
* **`slip_radius` & `capture_radius`:** Jika `capture_radius` terlalu kecil dibanding *turning radius* fisik ROV, ROV akan terkena penyakit *"Orbiting"* (berputar-putar tanpa akhir mengelilingi *waypoint*). Naikkan `capture_radius` ke batas aman.
* **Lead Parameter (`lead`, `lead_damper`):** Pada `BHV_Waypoint`, parameter ini menentukan sejauh mana "titik pancingan" maya berada di depan ROV. *Lead* yang terlalu pendek menyebabkan osilasi S-Curve persis di atas garis; *Lead* terlalu panjang menyebabkan ROV sering terpotong (*corner-cutting*).

### D. ROS 2 & Middleware (Mengatasi Latency & Jitter)
* **Quality of Service (QoS):** Untuk data sensor berfrekuensi tinggi (IMU), pastikan topik disetel ke `BEST_EFFORT` di kedua sisi (Publisher & Subscriber). Transmisi `RELIABLE` pada IMU akan menyebabkan penumpukan paket TCP-style saat sistem *lag*, yang berdampak fatal mencederai perhitungan *Derivative (dt)* di algoritma PID navigasi.

### E. Input Manual Manusia (Joystick Expo)
* **Exponential Curves (Expo):** Dalam memprogram *joystick*, terapkan fungsi pemetaan *cubic* atau kuadratik (misal: $y = x^3$). Ini memberikan sensitivitas yang sangat halus (*deadzone* maya yang mulus) di bagian tengah stik untuk presisi mikroskopik, namun tetap memberikan tenaga 100% saat stik didorong penuh ke ujung.
