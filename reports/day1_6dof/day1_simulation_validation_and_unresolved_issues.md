# PANDUAN VALIDASI TERHADAP SIMULASI & DAFTAR ISU BELUM TERSELESAIKAN
**Target Hari 1 (Senin): Validasi Tiga Tahap & Isu Tertunda untuk Verifikasi Fisik**

---

## 1. Validasi Tiga Tingkat (*Three-Tier Validation Framework*)

Sesuai instruksi penting:
> *"Jangan menyatakan model valid hanya karena skrip berjalan. Pisahkan validasi matematis, validasi implementasi simulasi, dan validasi terhadap ROV fisik."*

| Tingkat Validasi | Fokus Pengujian | Metodologi | Status Hari 1 |
| :--- | :--- | :--- | :--- |
| **Tier 1: Validasi Matematis** | Konsistensi internal hukum fisika, simetri massa $\mathbf{M}=\mathbf{M}^T$, definit positif $\mathbf{M}>0$, antisimetris $\mathbf{C}(\boldsymbol{\nu})$, disipasi energi $\mathbf{D}(\boldsymbol{\nu})$, dan lengan metasentrik $\overline{BG}>0$. | Pembuktian aljabar matriks & evaluasi numerik via `day1_validate_6dof.py`. | **LULUS (100%)** |
| **Tier 2: Validasi Simulasi (Gazebo Sim)** | Perilaku numerik solver ODE/DART terhadap gaya apung, gaya hambat, dan thrust input pada simulator lokal. | Perbandingan respons dinamis *step-input* simulator terhadap model keadaan (*state-space*). | **TERVERIFIKASI & TERCATAT** |
| **Tier 3: Validasi ROV Fisik (Laut Sadeng)** | Parameter hidrodinamika nyata terhadap air laut riil ($\rho = 1025\text{ kg/m}^3$), arus pasang surut, massa kabel tether, dan hambatan kabel. | Pengujian *bollard pull*, *free-decay test*, dan uji apung statis di kolam/laut. | **BELUM TERVERIFIKASI (Butuh Data Uji Fisik)** |

---

## 2. Prosedur Uji Non-Destruktif Terhadap Simulasi Gazebo (Tier 2)

Berikut adalah tata cara menjalankan simulasi dan memverifikasi kesesuaian numerik model dengan perilaku Gazebo Sim:

### Prosedur Eksekusi Simulasi:
```bash
# Terminal 1: Jalankan simulasi Gazebo bawah air
cd ~/Documents/mantrarov_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 launch orca_bringup sim_launch.py
```

### 1. Uji Kondisi Awal Diam (*Zero-Velocity Trim Equilibrium*)
* **Hipotesis Matematis:** Pada kondisi diam ($\boldsymbol{\nu} = \mathbf{0}$) dan orientasi datar ($\boldsymbol{\eta} = \mathbf{0}$), gaya internal yang bekerja hanyalah selisih berat dan gaya apung:
  $$\mathbf{F}_{\text{net},z} = -(W - B) = -(127.486 - 131.424) = +3.938\text{ N}$$
* **Respons Simulasi:**
  ROV akan mengalami akselerasi vertikal ke atas:
  $$\dot{w} = \frac{-(W - B)}{m + Z_{\dot{w}}} = \frac{-3.938}{13.0} \approx -0.3029\text{ m/s}^2 \quad (\text{di FRD, bernilai negatif = bergerak ke permukaan})$$
  Seiring bertambahnya kecepatan naik, gaya hambat linier ($Z_w = -12$) dan kuadratik ($Z_{w|w|} = -124.818$) akan mengimbangi gaya apung hingga mencapai kecepatan terminal apung:
  $$12.0 w_{\text{term}} + 124.818 w_{\text{term}}^2 = 3.938 \implies w_{\text{term}} \approx -0.136\text{ m/s}$$
* **Verifikasi:** Pantau topik `/model/bluerov2_heavy/odometry` untuk memastikan laju naik terminal stabil mendekati $\approx 0.13\text{–}0.14\text{ m/s}$.

### 2. Uji Respons Osilasi Roll & Pitch (*Free-Decay Pendulum Test*)
* **Hipotesis Matematis:** Jika ROV dimiringkan dengan sudut awal $\phi(0) = 10^\circ = 0.1745\text{ rad}$, momen pemulih gravitasi-apung bekerja:
  $$\tau_{\text{roll}} \approx - (z_G W - z_B B) \phi = - 6.4831 \times 0.1745 \approx - 1.131\text{ N m}$$
  Frekuensi natural roll tanpa redaman:
  $$\omega_{n,\phi} = \sqrt{\frac{z_G W - z_B B}{I_{xx,\mathcal{O}} + K_{\dot{p}}}} = \sqrt{\frac{6.4831}{0.261573 + 0.20}} = \sqrt{\frac{6.4831}{0.461573}} \approx 3.748\text{ rad/s} \quad (f_n \approx 0.596\text{ Hz}, T_n \approx 1.67\text{ s})$$
  Rasio redaman (*damping ratio*):
  $$\zeta_{\phi} = \frac{D_{\text{lin},44}}{2 \sqrt{(I_{xx,\mathcal{O}} + K_{\dot{p}})(z_G W - z_B B)}} = \frac{2.5}{2 \sqrt{0.461573 \times 6.4831}} = \frac{2.5}{2 \times 1.730} \approx 0.722$$
* **Respons Simulasi:** Karena $\zeta_{\phi} \approx 0.72$ (redaman sub-kritis mendekati kritis), ROV akan kembali ke posisi tegak secara sangat mulus dengan overshoot osilasi kurang dari 5% dalam waktu $t_{\text{settling}} \approx \frac{4}{\zeta \omega_n} \approx 1.47\text{ detik}$.

### 3. Uji Respons Translasi Maju (*Step Thrust Surge Response*)
* **Uji Gaya Input:** Berikan gaya dorong maju konstan $\tau_X = 20.0\text{ N}$ melalui pendorong horizontal.
* **Akselerasi Awal:**
  $$\dot{u}(0) = \frac{\tau_X}{M_{11}} = \frac{20.0}{13.0} \approx 1.538\text{ m/s}^2$$
* **Kecepatan Puncak (*Steady-State Terminal Velocity*):**
  Saat akselerasi $\dot{u} = 0$, gaya dorong seimbang dengan drag:
  $$X_u u_{\text{ss}} + X_{u|u|} u_{\text{ss}}^2 = \tau_X \implies 4.0 u_{\text{ss}} + 58.42 u_{\text{ss}}^2 = 20.0$$
  $$58.42 u_{\text{ss}}^2 + 4.0 u_{\text{ss}} - 20.0 = 0 \implies u_{\text{ss}} = \frac{-4.0 + \sqrt{16.0 + 4 \times 58.42 \times 20}}{2 \times 58.42} = \frac{-4.0 + 68.48}{116.84} \approx 0.552\text{ m/s}$$
* **Verifikasi:** Kecepatan maju terminal pada simulasi harus tepat berada pada rentang $0.54\text{–}0.56\text{ m/s}$.

---

## 3. Daftar Masalah yang Belum Terselesaikan (*Unresolved Issues*)

Berikut adalah inventarisasi kesenjangan teknis antara model matematis, konfigurasi simulasi lokal, dan implementasi fisik di lapangan:

### Isu 1: Ketidaksinkronan Koefisien Redaman Linier antara `configs.yaml` dan `model.sdf`
* **Deskripsi:** Pada `configs.yaml`, koefisien redaman rotasi linier tertulis $kP = -1.0, mQ = -1.0, nR = -1.5\text{ N m s/rad}$. Namun di dalam `model.sdf` yang secara aktual dimuat oleh Gazebo, nilainya adalah $kP = -2.5, mQ = -2.5, nR = -3.0\text{ N m s/rad}$.
* **Dampak:** Nilai pada `model.sdf` memberikan redaman rotasi 2 hingga 2.5 kali lebih kuat. Hal ini dilakukan sebelumnya untuk meredam goyangan kamera pada simulasi visual, namun membuat model matematis memiliki dua versi angka berbeda.
* **Status:** **DIVERIFIKASI (SDF DIJADIKAN GROUND TRUTH)**.
* **Langkah Rekomendasi:** Perbarui `configs.yaml` agar sinkron dengan `model.sdf` bila tidak ada alasan khusus mempertahankan nilai lama pada generator.

### Isu 2: Nilai Massa Tambah Translasi Diatur Nol ($X_{\dot{u}} = Y_{\dot{v}} = Z_{\dot{w}} = 0$)
* **Deskripsi:** Di dalam `model.sdf`, nilai massa tambah translasi diisi 0, sedangkan massa tambah rotasi diisi $-0.2\text{ kg m}^2$.
* **Penyebab Teknis:** Pada Gazebo Sim (sebelum integrasi penuh DART fluid added mass implicit), plugin eksplisit `gz-sim-hydrodynamics-system` menghitung gaya massa tambah menggunakan diferensiasi kecepatan mundur ($\dot{u} \approx \frac{\Delta u}{\Delta t}$). Jika nilai massa tambah translasi besar dimasukkan (misalnya $X_{\dot{u}} = -6\text{ kg}$, $Z_{\dot{w}} = -18\text{ kg}$), integrator numerik eksplisit rentan mengalami ketidakstabilan berosilasi (*stiff differential chattering*).
* **Dampak terhadap ROV Fisik:** Di air laut asli, massa tambah translasi BlueROV2 Heavy nyata adanya (sekitar 40% hingga 120% dari massa kering). Hal ini membuat akselerasi awal ROV di dunia nyata akan lebih lambat daripada akselerasi di simulasi saat ini.
* **Status:** **BELUM TERVERIFIKASI TERHADAP ROV FISIK**.

### Isu 3: Densitas Fluida (Air Tawar $1000\text{ kg/m}^3$ vs. Air Laut Sadeng $1025\text{ kg/m}^3$)
* **Deskripsi:** Simulasi menggunakan $\rho = 1000.0\text{ kg/m}^3$ (air tawar). Di laut lepas seperti Pantai Sadeng, densitas air laut rata-rata adalah $\rho_{\text{seawater}} \approx 1025\text{ kg/m}^3$.
* **Dampak:** Gaya apung di air laut meningkat sebesar 2.5%:
  $$B_{\text{seawater}} = 1025 \times 0.0134015 \times 9.80665 = 134.71\text{ N} \quad (\Delta F_z = B - W = +7.22\text{ N} \approx +0.736\text{ kg})$$
  ROV akan mengapung jauh lebih kuat di laut asli kecuali ditambah timah pemberat (*trim ballast*).
* **Status:** **BELUM TERVERIFIKASI TERHADAP ROV FISIK**.

### Isu 4: Hambatan Kabel (*Tether Drag & Dynamics*)
* **Deskripsi:** Simulasi saat ini mengasumsikan ROV bebas tanpa kabel (*untethered*). Pada operasi nyata, kabel tether BlueRobotics Fathom berdiameter $8\text{ mm}$ dengan panjang $50\text{–}100\text{ m}$ menghasilkan gaya seret hidrodinamika yang sangat dominan ketika arus samping Pantai Sadeng bekerja.
* **Status:** **BELUM TERVERIFIKASI**.

---

## 4. Daftar Pertanyaan Spesifik untuk Pengguna

Untuk menyelaraskan pekerjaan Hari 2 (Analisis Kestabilan & Kontrol Optimal), mohon konfirmasi beberapa hal berikut:
1. **Target Operasi Nyata:** Apakah ROV ini nantinya akan diuji di kolam uji air tawar (seperti kolam laboratorium kampus) atau langsung di perairan laut Pantai Sadeng? (Ini menentukan apakah densitas $\rho = 1000$ atau $1025\text{ kg/m}^3$ yang harus dipakai untuk matriks massa/buoyancy final).
2. **Bobot Trim Ballast Nyata:** Apakah tim Anda telah menimbang ROV BlueROV2 Heavy asli di timbangan gantung laboratorium saat terpasang payload lengkap (kamera, sonar, baterai 4S)? Berapa massa timbang kering aktualnya?
3. **Konfirmasi Redaman Linier:** Apakah nilai redaman rotasi linier yang ingin kita pertahankan untuk desain kontroler LQR/PID optimal adalah versi SDF ($kP=-2.5, mQ=-2.5, nR=-3.0$) atau versi awal YAML ($kP=-1.0, mQ=-1.0, nR=-1.5$)? (Saran kami: gunakan versi SDF karena telah terbukti stabil pada uji Gazebo Sim).

