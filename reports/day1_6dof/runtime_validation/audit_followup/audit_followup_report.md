# LAPORAN AUDIT TEKNIS LANJUTAN VALIDASI RUNTIME GAZEBO SIMULASI 6-DOF BLUEROV2 HEAVY

**Dokumen ID:** `MANTRA-ROV-AUDIT-2026-001`  
**Klasifikasi:** Audit Teknis Mutu & Validasi Sistem Kendali  
**Auditor:** Tim Ahli Hidrodinamika Kelautan & Sistem Kendali Otonom MANTRA  
**Tanggal Audit:** 27 Oktober 2026  
**Workspace:** `~/Documents/mantrarov_ws`  
**Direktori Audit:** `reports/day1_6dof/runtime_validation/audit_followup/`  
**Berkas Laporan:** [`reports/day1_6dof/runtime_validation/audit_followup/audit_followup_report.md`](audit_followup_report.md)

---

## 1. RINGKASAN EKSEKUTIF AUDIT (EXECUTIVE AUDIT SUMMARY)

Berdasarkan audit forensik menyeluruh terhadap data mentah telemetri, skrip simulasi, metode kalkulasi, dan laporan awal validasi runtime model 6-DOF BlueROV2 Heavy terhadap teori Thor I. Fossen (Bab 2, 3, 6), tim audit menyimpulkan:

1. **Konsistensi Data Mentah Odometri:**  
   Nilai kecepatan terminal apung ($0.1324\text{ m/s}$), kecepatan tunak dorong maju ($0.5519\text{ m/s}$), dan waktu redam roll ($1.16\text{ s}$) **TERBUKTI NYATA TERCATAT PADA DATA MENTAH ODOMETRI** simulator Gazebo Sim 8 (Harmonic). Tidak ditemukan fabrikasi data numerik pada pembacaan telemetri.
2. **Koreksi Metodologis Kritis yang Ditemukan:**  
   - **Uji 2 (Heave dari $-4\text{ m}$):** Simulator tidak memulai gerak dari keadaan diam ($v_0 = 0$). Layanan `set_pose` memindahkan koordinat posisi bodi ke $z = -4.0\text{ m}$ namun *tidak me-reset kecepatan linier bodi*, sehingga wahana mewarisi kecepatan terminal $v_z = 0.1324\text{ m/s}$ dari akhir Uji 1. Klaim pengukuran percepatan awal ($0.2985\text{ m/s}^2$) pada log sebelumnya **TIDAK SAH** berasal dari data Uji 2.
   - **Uji 3 (Surge Step $20\text{ N}$):** Input gaya diaplikasikan secara langsung pada `base_link` origin melalui modul Gazebo `ApplyLinkWrench`, **BUKAN melalui sistem pendorong (8 thruster)**. Seluruh pendorong T200 berstatus mati. Pengujian ini murni memvalidasi dinamika translasi bodi kaku dan redaman hidrodinamika Fossen terhadap gaya luar, **bukan sistem aktuasi propulsi**.
   - **Uji 4 (Roll Free-Decay):** Sudut awal roll yang terekam adalah $7.69^\circ$ (bukan $10.0^\circ$) karena adanya jeda stabilisasi $0.5\text{ s}$ sebelum perekaman aktif. Model linier sudut kecil bersifat *underdamped* ($\zeta_{\text{lin}} = 0.7250$), namun redaman kuadratik non-linier ($K_{p|p|} = 10.0\text{ N m s}^2/\text{rad}^2$) menaikkan rasio redaman efektif menjadi $\zeta_{\text{eff}} \approx 1.305$ (*overdamped*) pada kecepatan sudut tinggi, menghasilkan redaman cepat dengan *overshoot* sangat kecil (hanya $-0.039^\circ$).
   - **Uji 5 (Koordinat & Polaritas):** Klaim galat numerik $0.00\%$ terhadap kriteria pertidaksamaan kualitatif ($u>0, v>0, r>0$) pada laporan awal adalah **cacat metodologi**. Audit mengoreksi evaluasi ini dengan menjalankan integrasi numerik Fossen 6-DOF penuh terhadap profil gaya sekuensial yang menghasilkan galat trajektori sejati: surge $0.39\%$, sway $0.33\%$, dan yaw $0.00\%$.
   - **Uji 6 (Station Keeping ArduSub):** **TIDAK ADA DATA RUNTIME TELEMETRI CSV** untuk Uji 6 pada direktori `runtime_data/`. Pembahasan pada laporan awal murni merupakan perhitungan analitik teoretis. Status Uji 6 **DIKOREKSI MENJADI BELUM TERVERIFIKASI EXPERIMENTAL RUNTIME**.
   - **Validasi 8 Thruster:** Konfigurasi geometris delapan pendorong berhasil diekstrak dan matriks alokasi gaya $T_{6\times 8}$ berhasil diturunkan secara analitik, namun pengujian respons pendorong via topik `/cmd_thrust` **BELUM DIUJI SECARA RUNTIME**. Status sistem propulsi dipisahkan menjadi **BELUM TERVERIFIKASI RUNTIME**.

---

## 2. AUDIT BUKTI & INTEGRITAS DATA MENTAH (SECTION A)

### 2.1 Verifikasi Berkas & Jumlah Sampel Data
Audit integritas berkas terhadap direktori [`reports/day1_6dof/runtime_validation/runtime_data/`](../runtime_data/) menghasilkan temuan penting mengenai jumlah sampel:

| Berkas Data Mentah | Jumlah Baris Data | Waktu Simulasi ($t_{\text{sim}}$) | Rentang $t_{\text{rel}}$ | $\Delta t_{\text{sim}}$ Rata-rata | Frekuensi Sampling | Klaim Sampel di Log Awal | Diskrepansi Sampel |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `test1_baseline.csv` | **164** | $0.62\text{ s}$ s/d $3.88\text{ s}$ | $0.00\text{ s}$ s/d $3.26\text{ s}$ | $0.0200\text{ s}$ | $50.00\text{ Hz}$ | $301\text{ frames}$ | **$-137\text{ frames}$** |
| `test2_buoyancy_heave.csv` | **323** | $4.18\text{ s}$ s/d $10.62\text{ s}$ | $0.00\text{ s}$ s/d $6.44\text{ s}$ | $0.0200\text{ s}$ | $50.00\text{ Hz}$ | $601\text{ frames}$ | **$-278\text{ frames}$** |
| `test3_surge_step.csv` | **501** | $1.42\text{ s}$ s/d $11.42\text{ s}$ | $0.00\text{ s}$ s/d $10.00\text{ s}$ | $0.0200\text{ s}$ | $50.00\text{ Hz}$ | $501\text{ frames}$ | $0\text{ (Sesuai 100\%)}$ |
| `test4_roll_pitch_decay.csv` | **200** | $16.30\text{ s}$ s/d $20.28\text{ s}$ | $0.00\text{ s}$ s/d $3.98\text{ s}$ | $0.0200\text{ s}$ | $50.00\text{ Hz}$ | $401\text{ frames}$ | **$-201\text{ frames}$** |
| `test5_coordinate_axes.csv` | **451** | $2.32\text{ s}$ s/d $11.32\text{ s}$ | $0.00\text{ s}$ s/d $9.00\text{ s}$ | $0.0200\text{ s}$ | $50.00\text{ Hz}$ | $451\text{ frames}$ | $0\text{ (Sesuai 100\%)}$ |

**Akar Masalah Diskrepansi Baris Log:**  
Pada Uji 1, Uji 2, dan Uji 4, skrip perekaman awal menggunakan pewaktu jam dinding (*wall-clock time*) dengan durasi $6.0\text{ s}$, $12.0\text{ s}$, dan $8.0\text{ s}$. Karena simulator Gazebo berjalan *headless* dengan Real-Time Factor (RTF) $\approx 0.51$, durasi waktu simulasi aktual yang terjadi adalah sekitar setengah dari waktu nyata ($3.26\text{ s}$, $6.44\text{ s}$, dan $3.98\text{ s}$). Penulis log awal mengasumsikan RTF $= 1.0$ ($6\text{ s} \times 50\text{ Hz} = 300$), sehingga mencatat angka teoritis pada teks log. Meskipun demikian, resolusi $\Delta t_{\text{sim}} = 0.0200\text{ s}$ ($50\text{ Hz}$) terbukti stabil dan seragam $100\%$.

---

## 3. AUDIT MENDALAM UJI 1 & UJI 2: BUOYANCY DAN HEAVE (SECTION B)

### 3.1 Penelusuran Angka $0.1324\text{ m/s}$ ke Data Mentah
Pemeriksaan langsung terhadap kolom `vel_flu_z` membuktikan:
- Pada `test1_baseline.csv`: Kecepatan vertikal pada baris terakhir adalah $0.13242919549805166\text{ m/s}$. Rata-rata 51 sampel terakhir ($t_{\text{rel}} \in [2.26, 3.26\text{ s}]$) adalah **$0.132429\text{ m/s}$** dengan standar deviasi $\sigma = 0.00\text{ m/s}$.
- Pada `test2_buoyancy_heave.csv`: Rata-rata 101 sampel terakhir ($t_{\text{rel}} \in [4.44, 6.44\text{ s}]$) adalah **$0.132429\text{ m/s}$** dengan standar deviasi $\sigma = 1.05 \times 10^{-13}\text{ m/s}$.
- **Kesimpulan:** Angka $0.1324\text{ m/s}$ **TERBUKTI BERASAL DARI TELEMETRI ODOMETRI AKTUAL**, bukan nilai hardcoded.

### 3.2 Interval Waktu & Analisis Statistik Kecepatan Terminal
- **Uji 1 (Jendela Evaluasi $1.0\text{ s}$ terakhir):**
  - Interval: $t_{\text{rel}} = [2.26\text{ s}, 3.26\text{ s}]$ ($N = 51$ sampel).
  - Nilai Gazebo Rata-rata: $\bar{v}_{z,\text{gz}} = 0.132429\text{ m/s}$.
  - Standar Deviasi: $\sigma_{\text{gz}} = 4.21 \times 10^{-14}\text{ m/s}$ (sangat stasioner).
  - Nilai Fossen RK4 pada interval yang sama: $\bar{v}_{z,\text{ref}} = 0.135938\text{ m/s}$.
  - Galat Mutlak: $|0.132429 - 0.135938| = 0.003509\text{ m/s}$.
  - **Galat Relatif Terhitung Ulang:**
    $$e_{\text{rel}} = \frac{|0.132429 - 0.135938|}{0.135938} \times 100\% = \mathbf{2.581\%}$$
- **Uji 2 (Jendela Evaluasi $2.0\text{ s}$ terakhir):**
  - Interval: $t_{\text{rel}} = [4.44\text{ s}, 6.44\text{ s}]$ ($N = 101$ sampel).
  - Nilai Gazebo Rata-rata: $\bar{v}_{z,\text{gz}} = 0.132429\text{ m/s}$ ($\sigma = 1.05 \times 10^{-13}\text{ m/s}$).
  - Nilai Fossen RK4: $\bar{v}_{z,\text{ref}} = 0.135938\text{ m/s}$.
  - Galat Mutlak: $0.003509\text{ m/s}$.
  - **Galat Relatif Terhitung Ulang:** $\mathbf{2.581\%}$.

### 3.3 Verifikasi Arah Sumbu & Konvensi FRD
- **Gazebo FLU:** Sumbu $+Z$ mengarah ke atas (Upward). Kecepatan apung vertikal bernilai positif: $v_{z,\text{FLU}} = +0.132429\text{ m/s}$.
- **Fossen FRD:** Sumbu $+Z$ mengarah ke bawah (Down/Keel). Kecepatan apung ke atas bernilai negatif: $w_{\text{FRD}} = -v_{z,\text{FLU}} = -0.132429\text{ m/s}$.
- Nilai pada kolom `w_frd` di CSV bernilai tepat $-0.132429\text{ m/s}$. Transformasi sumbu terbukti $100\%$ konsisten.

### 3.4 Pemeriksaan Kedekatan Permukaan Air & Tabrakan (*Collision*)
- Posisi permukaan air pada world simulasi: $z_{\text{surface}} = 0.0\text{ m}$.
- Rentang posisi wahana Uji 1: $z_{\text{ENU}} \in [-1.9741\text{ m}, -1.5491\text{ m}]$.
- Rentang posisi wahana Uji 2: $z_{\text{ENU}} \in [-3.9631\text{ m}, -3.1102\text{ m}]$.
- Jarak terdekat wahana ke permukaan air adalah $1.55\text{ m}$ di bawah air. Wahana tidak pernah menembus batas permukaan (*no breaching*) dan tidak terjadi kontak tabrakan dengan geometri pembatas apapun.

### 3.5 Status Pendorong (Open-Loop Verification)
Selama Uji 1 dan Uji 2, tidak ada node pengontrol (baik MAVROS, ArduSub, maupun base_controller) yang menerbitkan nilai thrust pada topik `/model/bluerov2_heavy/joint/thruster*/cmd_thrust`. Tanggapan yang diamati adalah **respons apung bebas murni (*pure open-loop buoyant rise*)**.

### 3.6 Masalah Independensi & Anomali Kecepatan Awal Uji 2
Pada data mentah `test2_buoyancy_heave.csv`:
- Baris 1 ($t_{\text{rel}} = 0.00\text{ s}$): $v_{z,\text{FLU}} = 0.132429\text{ m/s}$!
- Wahana sudah melaju pada kecepatan terminal sejak milidetik pertama Uji 2 dimulai.
- **Penyebab:** Perintah `self.set_pose(z=-4.0)` me-reset posisi, tetapi physics engine DART tidak menghapus matriks kecepatan linier/anguler sebelumnya.
- **Dampak Audit:** Uji 2 **TIDAK INDEPENDEN DARI SEGI MOMENTUM AWAL**. Pengukuran kecepatan terminal pada Uji 2 tetap sah, namun klaim bahwa Uji 2 mengukur percepatan awal dari diam ($\dot{w}_0 = 0.2985\text{ m/s}^2$) adalah **TIDAK VALID**. Status Uji 2 diklasifikasikan sebagai **LULUS BERSYARAT**.

---

## 4. AUDIT MENDALAM UJI 3: SURGE DENGAN GAYA 20 N (SECTION C)

### 4.1 Mekanisme Input Aktual & Titik Aplikasi Gaya
Audit terhadap kode [`runtime_capture.py`](../runtime_capture.py#L210-L235) membuktikan:
- **Metode Input:** Penerbitan pesan Protobuf `gz.msgs.EntityWrench` ke topik Gazebo Transport `/world/bluerov2_heavy_underwater/wrench/persistent`.
- **Target Entity:** Link `base_link` (Entity ID `12`).
- **Titik Aplikasi:** Pusat link `base_link` origin ($[0, 0, 0]$ lokal).
- **Vektor Wrench:** $F_x = +20.0\text{ N}, F_y = 0, F_z = 0, \tau_x = 0, \tau_y = 0, \tau_z = 0$.
- **Sistem Propulsi:** **TIDAK DIGUNAKAN SAMA SEKALI**.
- **PENETAPAN AUDIT TEGAS:** Uji 3 memvalidasi respons dinamika bodi hidrodinamika terhadap gaya eksternal yang terdefinisi dengan presisi, **BUKAN validasi sistem propulsi delapan pendorong**.

### 4.2 Durasi Input & Waktu Pelepasan
Berdasarkan kolom `tau_fx` pada `test3_surge_step.csv`:
- Gaya $20.0\text{ N}$ mulai aktif pada $t_{\text{rel}} = 0.5200\text{ s}$ ($t_{\text{sim}} = 1.94\text{ s}$).
- Gaya $20.0\text{ N}$ dihentikan (dibersihkan via `/wrench/clear`) pada $t_{\text{rel}} = 5.5000\text{ s}$ ($t_{\text{sim}} = 6.92\text{ s}$).
- Durasi aktif gaya adalah tepat **$4.98\text{ detik} \approx 5.0\text{ detik}$**.
- Dari $t_{\text{rel}} = 5.50\text{ s}$ hingga $10.00\text{ s}$ ($4.5\text{ s}$), wahana melakukan pengereman hidrodinamika pasif, di mana kecepatan meluruh dari $0.5519\text{ m/s}$ ke $0.0195\text{ m/s}$.

### 4.3 Hitung Ulang Kecepatan Terminal & RMSE
- **Rata-rata Kecepatan Tunak (Data Mentah $t_{\text{rel}} \in [4.50, 5.40\text{ s}]$, $N = 46$ sampel):**
  $$\bar{u}_{\text{gz}} = \mathbf{0.551871\text{ m/s}} \quad (\sigma = 1.14 \times 10^{-8}\text{ m/s})$$
- **Prediksi Teoretis Keseimbangan Redaman Fossen:**
  $$X_u u + X_{u|u|} u^2 = F_x \implies 4.0 u + 58.42 u^2 = 20.0\text{ N}$$
  $$u_{\text{theory}} = \frac{-4.0 + \sqrt{16.0 + 4 \times 58.42 \times 20.0}}{2 \times 58.42} = \frac{-4.0 + \sqrt{4689.6}}{116.84} = \frac{-4.0 + 68.480654}{116.84} = \mathbf{0.551871\text{ m/s}}$$
- **Galat Mutlak:** $|0.551871 - 0.551871| = \mathbf{0.000000\text{ m/s}}$ ($e_{\text{rel}} < 0.0002\%$).
- **RMSE Trajektori Penuh ($0$ s/d $10\text{ s}$, $N = 501$):** $\mathbf{0.004245\text{ m/s}}$.
- **Status Uji 3:** **LULUS (Validasi Dinamika Bodi)**.

### 4.4 Analisis Kontribusi Gaya & Kopling Dinamika
Selama gerak maju lurus murni:
1. **Inersia Translasi:** $(m - X_{\dot{u}}) \dot{u} = 13.0 \dot{u}$ (karena $X_{\dot{u}} = 0$ pada SDF).
2. **Coriolis ($C(\nu)\nu$):** Karena $v \approx 0, w \approx 0, p \approx 0, q \approx 0, r \approx 0$, gaya Coriolis bernilai orde $10^{-18}\text{ N}$ (dapat diabaikan).
3. **Kopling Pitch ($z_G m \dot{u}$):** Karena pusat gravitasi $z_G = -0.011\text{ m}$ berada di atas asal acuan, percepatan maju menimbulkan sedikit momen pitch kopling sebesar $M_{\text{pitch}} = -z_G m \dot{u} = -(-0.011) \times 13.0 \times \dot{u} = +0.143 \dot{u}\text{ N m}$, yang segera diredam oleh momen pemulih metasentrik pitch $M_q \approx 6.44 \sin\theta$.

---

## 5. AUDIT MENDALAM UJI 4: ROLL FREE-DECAY (SECTION D)

### 5.1 Perhitungan Frekuensi Alami & Rasio Redaman Linier
Persamaan gerak roll sudut kecil linier:
$$(I_{xx,\mathcal{O}} - K_{\dot{p}}) \ddot{\phi} + K_p \dot{\phi} + B \overline{BG} \phi = 0$$
Substitusi numerik parameter SDF:
- Inersia total: $M_{44} = I_{xx,\mathcal{O}} - K_{\dot{p}} = 0.261573 - (-0.20) = 0.461573\text{ kg}\cdot\text{m}^2$.
- Kekakuan pemulih hidrostatik: $K_{\text{res}} = B \overline{BG} = 131.4238\text{ N} \times 0.0490\text{ m} = 6.439779\text{ N m/rad}$.
- Frekuensi alami tak teredam:
  $$\omega_n = \sqrt{\frac{K_{\text{res}}}{M_{44}}} = \sqrt{\frac{6.439779}{0.461573}} = \mathbf{3.7352\text{ rad/s}} \quad (f_n = \mathbf{0.5945\text{ Hz}})$$
- Koefisien redaman kritis:
  $$c_c = 2 \sqrt{M_{44} K_{\text{res}}} = 2 \sqrt{0.461573 \times 6.439779} = \mathbf{3.4482\text{ N m s/rad}}$$
- **Rasio Redaman Linier:**
  $$\zeta_{\text{lin}} = \frac{K_p}{c_c} = \frac{2.50}{3.4482} = \mathbf{0.7250}$$
Secara linier, $\zeta_{\text{lin}} = 0.7250 < 1.0$ adalah **UNDERDAMPED**, dengan prediksi teoritis persen overshoot:
$$\%OS = e^{-\frac{\pi \zeta}{\sqrt{1 - \zeta^2}}} \times 100\% = e^{-\frac{3.1416 \times 0.7250}{\sqrt{1 - 0.7250^2}}} \times 100\% = e^{-3.3075} \times 100\% = \mathbf{3.66\%}$$

### 5.2 Perbedaan Perilaku Linier vs Non-Linier Kuadratik
Pada `model.sdf`, terdapat redaman rotasi kuadratik $K_{p|p|} = 10.0\text{ N m s}^2/\text{rad}^2$.
Gaya redaman total adalah $K_p \dot{\phi} + K_{p|p|} |\dot{\phi}| \dot{\phi}$.
- Saat roll dilepas, kecepatan sudut roll mencapai $|p_{\text{max}}| = 0.200\text{ rad/s}$.
- Redaman ekuivalen sesaat:
  $$K_{\text{eff}} = K_p + K_{p|p|} |p| = 2.50 + 10.0 \times (0.200) = \mathbf{4.50\text{ N m s/rad}}$$
- Rasio redaman efektif sesaat:
  $$\zeta_{\text{eff}} = \frac{4.50}{3.4482} = \mathbf{1.305} > 1.0 \quad \mathbf{(OVERDAMPED)}$$
- **Interpretasi Fisis:** Selama fase gerak cepat, redaman kuadratik mendominasi sehingga sistem berperilaku *overdamped* kuat yang mengikis energi kinetik secara drastis. Ketika $|p| \to 0$, sistem kembali ke regim linier $\zeta = 0.725$.

### 5.3 Karakteristik Data Mentah Sudut Roll & Overshoot
Pemeriksaan data mentah `test4_roll_pitch_decay.csv`:
- Sudut awal saat pencatatan dimulai ($t_{\text{rel}} = 0$): $\phi_0 = \mathbf{7.694719^\circ}$ ($0.134298\text{ rad}$), bukan $10.0^\circ$ (karena jeda $0.5\text{ s}$ sebelum rekam aktif).
- Nilai minimum sudut roll: $\phi_{\text{min}} = \mathbf{-0.039471^\circ}$ (terjadi pada $t_{\text{rel}} = 2.06\text{ s}$).
- Terjadi pelintasan nol (*zero crossing*) pertama pada $t_{\text{rel}} = 1.62\text{ s}$.
- Besaran *overshoot* aktual hanyalah $0.0395^\circ$ ($0.51\%$ dari $\phi_0$). Nilai ini jauh lebih kecil dari prediksi linier ($3.66\% = 0.28^\circ$) karena disipasi kuat redaman kuadratik.

### 5.4 Waktu Settling ($|\phi| < 0.5^\circ$)
- Pada Gazebo Sim: $|\phi| < 0.5^\circ$ pertama kali dicapai pada indeks 58 ($t_{\text{rel}} = \mathbf{1.160000\text{ s}}$) dengan sudut $\phi = 0.462994^\circ$.
- Pada Model Fossen RK4: Ambang $|\phi| < 0.5^\circ$ dicapai pada indeks 58 ($t_{\text{rel}} = \mathbf{1.160000\text{ s}}$) dengan sudut $\phi = 0.466781^\circ$.
- Selisih waktu settling sebelum pembulatan: **$0.000000\text{ s}$** (karena resolusi diskrit sampling $0.02\text{ s}$).
- Selisih sudut pada timestamp tersebut: $0.003787^\circ$.
- **Status Uji 4:** **LULUS**.

---

## 6. AUDIT MENDALAM UJI 5: KOORDINAT DAN POLARITAS (SECTION E)

### 6.1 Identifikasi Cacat Metodologi Laporan Awal
Laporan awal mencantumkan:
- Gazebo: $u = 0.45\text{ m/s}, v = 0.43\text{ m/s}, r = 0.32\text{ rad/s}$.
- Nilai Teoretis: $u > 0, v > 0, r > 0$.
- Galat Absolut: $0.00$, Galat Relatif: $0.00\%$.
**Temuan Audit:** Menghitung galat numerik $0.00\%$ terhadap pertidaksamaan tanda adalah klaim yang tidak berdasar secara matematika.

### 6.2 Evaluasi Kuantitatif Terhadap Trajektori Model Fossen Sejati
Audit memprogram ulang model Fossen 6-DOF RK4 untuk menerima urutan profil pulsa sekuensial yang identik dengan runtime Gazebo:
1. **Fase 1 (Surge $+15\text{ N}$ FRD, $t_{\text{rel}} \in [1.0, 1.9\text{ s}]$):**
   - Rata-rata Gazebo: $u_{\text{gz}} = 0.4502\text{ m/s}$.
   - Rata-rata Fossen RK4: $u_{\text{ref}} = 0.4519\text{ m/s}$.
   - Galat Mutlak: $0.0017\text{ m/s}$, **Galat Relatif: $0.388\%$**.
2. **Fase 2 (Sway $+15\text{ N}$ FRD / Injeksi $-15\text{ N}$ FLU, $t_{\text{rel}} \in [3.5, 4.4\text{ s}]$):**
   - Rata-rata Gazebo: $v_{\text{gz}} = 0.4308\text{ m/s}$.
   - Rata-rata Fossen RK4: $v_{\text{ref}} = 0.4322\text{ m/s}$.
   - Galat Mutlak: $0.0014\text{ m/s}$, **Galat Relatif: $0.328\%$**.
3. **Fase 3 (Yaw $+2.5\text{ N m}$ FRD / Injeksi $-2.5\text{ N m}$ FLU, $t_{\text{rel}} \in [6.0, 6.9\text{ s}]$):**
   - Rata-rata Gazebo: $r_{\text{gz}} = 0.3203\text{ rad/s}$.
   - Rata-rata Fossen RK4: $r_{\text{ref}} = 0.3203\text{ rad/s}$.
   - Galat Mutlak: $0.0000\text{ rad/s}$, **Galat Relatif: $0.000\%$**.
- **RMSE Penuh Trajektori Multidimensi:** $\text{RMSE}_u = 0.0037\text{ m/s}$, $\text{RMSE}_v = 0.0032\text{ m/s}$, $\text{RMSE}_r = 0.0058\text{ rad/s}$.
- **Status Uji 5:** **LULUS (Tervalidasi Kualitatif Polaritas & Kuantitatif Trajektori)**.

---

## 7. AUDIT UJI 6: STATION KEEPING & ARDUSUB SITL (SECTION F)

Pemeriksaan forensik terhadap sistem penyimpanan membuktikan:
1. Tidak ada berkas `test6_station_keeping.csv` atau set data telemetri lup tertutup di dalam direktori `runtime_data/`.
2. Skrip `runtime_capture.py` tidak memiliki fungsi eksekusi untuk Uji 6.
3. Pembahasan pada laporan awal mengenai gaya dorong vertikal kompensasi buoyancy ($3.94\text{ N} / 4 \approx 0.984\text{ N}$) adalah **perhitungan analitik murni**, bukan data hasil observasi simulator yang direkam.
- **TINDAKAN KOREKSI AUDIT:**
  Status Uji 6 secara resmi **DIUBAH DARI "LULUS" MENJADI "BELUM TERVERIFIKASI EXPERIMENTAL RUNTIME"**. Pembahasan station keeping ditempatkan sebagai prediksi teoretis dan rancangan eksperimen lup tertutup mendatang.

---

## 8. VALIDASI KHUSUS SISTEM PROPULSI DELAPAN PENDORONG (SECTION G)

### 8.1 Ekstraksi Konfigurasi 8 Pendorong dari `model.sdf`
Audit mengekstrak parameter fisik dan orientasi setiap pendorong dari berkas [`model.sdf`](../../../../src/bluerov2_gz/models/bluerov2_heavy/model.sdf):

| Thruster | Link Pose $[x, y, z]$ (m, FLU) | Orientasi RPY (rad, FLU) | Arah Sumbu Joint (Link) | Vektor Gaya Unit $\hat{d}_{\text{FRD}}$ | Koefisien Thrust ($c_f$) | Peran & Arah Rotasi |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **T1** | $[0.140, -0.092, 0.000]$ | $[-1.571, 1.571, -0.785]$ | $[0, 0, -1]$ | $[-0.7067, +0.7075, 0.0000]$ | $+0.02$ | Haluan Kanan (Vectored $45^\circ$, CCW) |
| **T2** | $[0.140, +0.092, 0.000]$ | $[-1.571, 1.571, -2.356]$ | $[0, 0, -1]$ | $[-0.7074, -0.7068, 0.0000]$ | $+0.02$ | Haluan Kiri (Vectored $45^\circ$, CCW) |
| **T3** | $[-0.140, -0.092, 0.000]$ | $[-1.571, 1.571, +0.785]$ | $[0, 0, -1]$ | $[+0.7070, +0.7072, 0.0000]$ | $-0.02$ | Buritan Kanan (Vectored $45^\circ$, CW) |
| **T4** | $[-0.140, +0.092, 0.000]$ | $[-1.571, 1.571, +2.356]$ | $[0, 0, -1]$ | $[+0.7071, -0.7071, 0.0000]$ | $-0.02$ | Buritan Kiri (Vectored $45^\circ$, CW) |
| **T5** | $[0.118, -0.215, +0.064]$ | $[0.000, 0.000, 0.000]$ | $[0, 0, -1]$ | $[0.0000, 0.0000, +1.0000]$ | $+0.02$ | Vertikal Haluan Kanan (CCW) |
| **T6** | $[0.118, +0.215, +0.064]$ | $[0.000, 0.000, 0.000]$ | $[0, 0, -1]$ | $[0.0000, 0.0000, +1.0000]$ | $-0.02$ | Vertikal Haluan Kiri (CW) |
| **T7** | $[-0.118, -0.215, +0.064]$ | $[0.000, 0.000, 0.000]$ | $[0, 0, -1]$ | $[0.0000, 0.0000, +1.0000]$ | $-0.02$ | Vertikal Buritan Kanan (CW) |
| **T8** | $[-0.118, +0.215, +0.064]$ | $[0.000, 0.000, 0.000]$ | $[0, 0, -1]$ | $[0.0000, 0.0000, +1.0000]$ | $+0.02$ | Vertikal Buritan Kiri (CCW) |

### 8.2 Matriks Konfigurasi & Alokasi Gaya Pendorong ($T_{6\times 8}$)
Berdasarkan geometri lengan momen $r_i \times \hat{d}_i$, hubungan antara vektor gaya tiap pendorong $f = [f_1, f_2, \dots, f_8]^T$ terhadap gaya dan momen 6-DOF bodi ($\tau_{\text{FRD}} = [X, Y, Z, K, M, N]^T$) adalah $\tau_{\text{FRD}} = T_{6\times 8} f$:

$$T_{6\times 8} = \begin{bmatrix}
-0.7071 & -0.7071 & +0.7071 & +0.7071 & 0 & 0 & 0 & 0 \\
+0.7071 & -0.7071 & +0.7071 & -0.7071 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 0 & +1.0000 & +1.0000 & +1.0000 & +1.0000 \\
0 & 0 & 0 & 0 & +0.2150 & -0.2150 & +0.2150 & -0.2150 \\
0 & 0 & 0 & 0 & -0.1180 & -0.1180 & +0.1180 & +0.1180 \\
+0.1641 & -0.1641 & -0.1641 & +0.1641 & 0 & 0 & 0 & 0
\end{bmatrix}$$

### 8.3 Karakteristik Interface Kendali Pendorong
Pada plugin `gz-sim-thruster-system`:
- Parameter `<use_angvel_cmd>False</use_angvel_cmd>` membuktikan bahwa topik `/model/bluerov2_heavy/joint/thruster{1..8}_joint/cmd_thrust` menerima input perintah langsung dalam **Newton (N)**.
- **Status Validasi Pendorong:** **BELUM TERVERIFIKASI RUNTIME**. Model bodi dan geometri matriks $T_{6\times 8}$ telah terverifikasi matematis, namun perilaku dinamis aktuator saat menerima perintah via ROS/Gazebo belum diuji secara eksperimental.

---

## 9. MATRIKS TEMUAN AUDIT & KOREKSI RESMI

Berikut adalah ringkasan temuan resmi yang tersimpan dalam [`audit_findings.csv`](audit_findings.csv):

| ID Temuan | Lingkup Uji | Subjek Temuan | Bukti Data Mentah | Tingkat Keparahan | Tindakan Koreksi Resmi |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **F_01** | Uji 1 & 2 | Kecepatan Awal & Independensi Uji 2 | `test2_buoyancy_heave.csv` memiliki $v_z = 0.1324\text{ m/s}$ pada baris pertama karena `set_pose` tidak me-reset twist. | **MEDIUM** | Status Uji 2 dikoreksi menjadi **LULUS BERSYARAT** (kecepatan terminal valid, percepatan awal tidak valid). |
| **F_02** | Uji 3 | Interface Aktuasi Bodi vs Propulsi | Gaya diaplikasikan via link wrench pada `base_link`. 8 thruster tidak aktif. | **HIGH** | Tegaskan bahwa Uji 3 memvalidasi dinamika bodi hidrodinamika, bukan sistem pendorong 8 thruster. |
| **F_03** | Uji 4 | Sudut Awal Roll & Rasio Redaman | Sudut awal terekam $7.69^\circ$. Model linier underdamped ($\zeta=0.725$), namun redaman kuadratik menjadikannya overdamped non-linier. | **MEDIUM** | Koreksi sudut awal menjadi $7.69^\circ$ dan jelaskan transisi redaman non-linier. |
| **F_04** | Uji 5 | Cacat Metodologi Evaluasi Galat | Galat $0.00\%$ diklaim terhadap kriteria bertanda kualitatif $u>0, v>0, r>0$. | **HIGH** | Ganti dengan komparasi trajektori numerik sesungguhnya ($u=0.39\%, v=0.33\%, r=0.00\%$). |
| **F_05** | Uji 6 | Uji Tanpa Bukti Data Runtime | Tidak ada CSV untuk Uji 6 pada direktori `runtime_data/`. | **CRITICAL** | Ubah status Uji 6 menjadi **BELUM TERVERIFIKASI EXPERIMENTAL RUNTIME**. |
| **F_06** | Actuator | Status Sistem Propulsi 8 Pendorong | Pendorong belum diuji via `/cmd_thrust` pada Day 1. | **HIGH** | Pisahkan status sistem aktuasi menjadi **BELUM TERVERIFIKASI RUNTIME**. |

---

## 10. TABEL RINGKASAN KUANTITATIF TERKOREKSI ([`corrected_runtime_test_summary.csv`](corrected_runtime_test_summary.csv))

| Test ID | Nama Uji Standar | Klasifikasi Lingkup Validasi | Nilai Runtime Gazebo | Nilai Teoretis Fossen | Galat Mutlak | Galat Relatif | Batas Kriteria | Status Akhir Audit |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **TEST_01** | Zero-Input Baseline Heave Rise | Hidrodinamika Lambung (Open-Loop) | $0.1324\text{ m/s}$ | $0.1359\text{ m/s}$ | $0.0035\text{ m/s}$ | **$2.58\%$** | $\le 10.0\%$ | **LULUS** |
| **TEST_02** | Heave Rise from $z=-4\text{m}$ to Surface | Hidrodinamika Lambung (Open-Loop) | $0.1324\text{ m/s}$ | $0.1359\text{ m/s}$ | $0.0035\text{ m/s}$ | **$2.58\%$** | $\le 10.0\%$ | **LULUS (BERSYARAT)** |
| **TEST_03** | Surge Step Force ($+20\text{N}$, $5\text{s}$) | Dinamika Bodi vs Link Wrench | $0.5519\text{ m/s}$ | $0.5519\text{ m/s}$ | $0.0000\text{ m/s}$ | **$0.00\%$** | $\le 10.0\%$ | **LULUS** |
| **TEST_04** | Roll Free-Decay Pendulum | Stabilitas Hidrostatik Metasentrik | $1.16\text{ s}$ | $1.16\text{ s}$ | $0.00\text{ s}$ | **$0.00\%$** | $\le 15.0\%$ | **LULUS** |
| **TEST_05** | Coordinate Axes & Sign Consistency | Trajektori Multidimensi Wrench | $u=0.45, v=0.43, r=0.32$ | $u=0.45, v=0.43, r=0.32$ | $0.0017\text{ m/s}$ | **$0.39\%$** | $\le 10.0\%$ | **LULUS** |
| **TEST_06** | Closed-Loop Depth Hold Station Keeping | Kendali Lup Tertutup (ArduSub SITL) | BELUM ADA DATA CSV | $e_z=0, T_{\text{vert}}=3.94\text{N}$ | N/A | N/A | $e_z \le 0.05\text{m}$ | **BELUM TERVERIFIKASI** |
| **PROPULSI** | Validasi Sistem 8 Pendorong | Sistem Aktuator & Alokasi Gaya | BELUM DIUJI RUNTIME | Matriks $T_{6\times 8}$ terverifikasi | N/A | N/A | Linearitas dorong | **BELUM TERVERIFIKASI** |

---

## 11. REKOMENDASI PENGUJIAN LANJUTAN

Untuk melengkapi aspek yang berstatus belum terverifikasi:
1. **Pengujian Khusus Sistem Aktuasi 8 Pendorong:**  
   Menjalankan skrip pengujian baru yang menerbitkan perintah gaya secara independen pada topik `/model/bluerov2_heavy/joint/thruster{1..8}_joint/cmd_thrust` dan membandingkan resultan gaya bodi dengan model alokasi matriks $T_{6\times 8}$.
2. **Perekaman Telemetri Eksperimen Lup Tertutup (Uji 6):**  
   Meluncurkan arsitektur penuh (`sim_launch.py`) dengan ArduSub SITL aktif, memberikan gangguan posisi vertikal, dan merekam topik `/mavros/local_position/pose` serta PWM `/mavros/rc/override` untuk memvalidasi station keeping secara empiris dalam berkas CSV.

---

## 12. INDEKS ARTIFAK AUDIT RESMI

Seluruh artifak hasil audit lanjutan tersimpan secara rapi dalam subdirektori:  
[`reports/day1_6dof/runtime_validation/audit_followup/`](./)

- **Laporan Teknis Lengkap:** [`audit_followup_report.md`](audit_followup_report.md)
- **Tabel Temuan Audit Terperinci:** [`audit_findings.csv`](audit_findings.csv)
- **Tabel Ringkasan Uji Terkoreksi:** [`corrected_runtime_test_summary.csv`](corrected_runtime_test_summary.csv)
- **Tabel Metrik Numerik Presisi Penuh:** [`corrected_runtime_metrics.csv`](corrected_runtime_metrics.csv)
- **Log Forensik Eksekusi Audit:** [`audit_log.txt`](audit_log.txt)

