# LAPORAN DEFISIT DATA VISUAL & KEBUTUHAN SIMULASI MISI SADENG (MISSING VISUAL DATA)

**Naskah Acuan:** `Naskah_Kendali_BlueROV2_Sadeng.tex` / `Naskah_Kendali_BlueROV2_Sadeng.pdf`  
**Wahana:** BlueROV2 Heavy (8-Thruster Over-Actuated AUV/ROV)  
**Tujuan Dokumen:** Mendokumentasikan secara transparan seluruh aset visual yang belum dapat diplot dari data empiris aktual, alasan penahanan demi integritas ilmiah, serta rincian data dan langkah komputasi yang dibutuhkan sebelum finalisasi publikasi.  

---

## 1. IKHTISAR DEFISIT DATA VISUAL

Sesuai dengan instruksi kerja naskah acuan (Bab 10, Lampiran A, dan Lampiran B), data hasil pengujian untuk skenario Misi Sadeng **sengaja ditahan dan belum diisi**. Hal ini dilakukan untuk mencegah penarikan kesimpulan sepihak (*pre-mature superiority claim*) sebelum seluruh kontroler diuji pada kondisi operasi laut yang seragam dan adil.

Terdapat lima aset visual yang saat ini berstatus **`PENDING DATA SIMULASI`** dan disajikan dalam bentuk kartu diagnostik berstandar IEEE:
1. `06_reference_profiles.png` (Profil Referensi Sadeng)
2. `07_tracking_trajectories.png` (Lintasan 3D & 2D Aktual vs Referensi)
3. `08_tracking_errors.png` (Respons Galat Along-Track, Cross-Track, Depth, Heading)
4. `09_thruster_forces.png` (Distribusi Gaya 8 Thruster Command vs Actual)
5. `10_controller_metrics.png` (Diagram Batang Evaluasi Metrik Kuantitatif Tabel 3)

---

## 2. RINCIAN DEFISIT PER ASSET DAN DATA YANG DIBUTUHKAN

### 2.1 Aset `06_reference_profiles.png` (Profil Setpoint Referensi Misi Sadeng)
* **Kebutuhan Visual Naskah:**  
  Plot runtun waktu 6-kanal referensi selama durasi misi ($t \in [0, T_f]$ detik):
  - Posisi inersial: $x_d(t)$ (Utara), $y_d(t)$ (Timur), $z_d(t) = 10.0\text{ m}$ (Kedalaman konstan).
  - Kecepatan inersial / BODY: $u_d(t), v_d(t)$ dengan syarat mutlak kecepatan jelajah $v_d(t) \le 0.30\text{ m/s}$.
  - Orientasi heading $\psi_d(t)$ dan laju yaw $\dot{\psi}_d(t)$ pada 2 sudut belokan $90^\circ$ ($P_1$ dan $P_2$).
* **Penyebab Defisit di Workspace:**  
  Modul `control_benchmarks/trajectory_generator.py` di repositori saat ini hanya memuat generator lintasan langkah halus tunggal (`smooth_step`) untuk jarak pendek $1.5\text{ m}$ (kecepatan puncak $0.35\text{ m/s}$) dan lintasan lingkaran (`circular`). Generator lintasan multi-segmen dengan batasan kelengkungan dan batas kecepatan $0.30\text{ m/s}$ untuk 3 segmen $P_0 \to P_1 \to P_2 \to P_3$ belum diimplementasikan.
* **Data yang Dibutuhkan untuk Mengisi:**  
  1. Script generator lintasan kontinu $C^2$ (misalnya quintic smoothstep bertahap atau polinomial spline dengan batas kelengkungan).
  2. Parameter waktu durasi per segmen: Untuk $L = 4\text{ m}$ dan profil quintic rest-to-rest ($v_{\max} = 1.875 L / T$), syarat $v_{\max} \le 0.30\text{ m/s}$ mensyaratkan durasi translasi $T \ge 25.0\text{ s}$ per segmen.
  3. Model transisi sudut belokan: Nilai jari-jari belokan $R_t$ atau durasi putar di tempat (*stop-and-pivot*) yang membatasi $|\dot{\psi}_d| \le 0.3 / R_t\text{ rad/s}$.

---

### 2.2 Aset `07_tracking_trajectories.png` (Lintasan 3D & 2D Komparatif)
* **Kebutuhan Visual Naskah:**  
  Visualisasi 3D dalam kerangka NED dan proyeksi 2D bidang North-East yang membandingkan lintasan referensi misi Sadeng terhadap lintasan aktual kelima kontroler:
  1. Linear PID Konvensional
  2. Linear Quadratic Regulator (LQR)
  3. LQR dengan Augmentasi Integral (LQR-I)
  4. Boundary-Layer Sliding Mode Control (SMC)
  5. Nonlinear Model-Based PID (MB-PID)
* **Penyebab Defisit di Workspace:**  
  Dataset CSV yang tersimpan di `control_benchmarks/data/`:
  - `S1_v2_*.csv`: Merupakan hasil uji air tenang (*calm water*, arus nol) translasi lurus $1.5\text{ m}$ pada kedalaman $z=0\text{ m}$ (hover). **Dilarang keras digunakan oleh naskah acuan.**
  - `audited_maneuver_*.csv`: Merupakan simulasi lama dengan arus $0.25\text{ m/s}$ ke Timur, kedalaman $1.5\text{ m}$, dan kecepatan puncak $1.25\text{ m/s}$. **Tidak sesuai dengan spesifikasi misi Sadeng ($10\text{ m}, 0.3\text{ m/s}$).**
* **Data yang Dibutuhkan untuk Mengisi:**  
  File CSV hasil simulasi 6-DOF integrasi numerik RK4 (50 Hz, $\Delta t = 0.02\text{ s}$) untuk kelima kontroler pada skenario Sadeng yang sama, memuat kolom:
  `time`, `x`, `y`, `z`, `x_d`, `y_d`, `z_d`.

---

### 2.3 Aset `08_tracking_errors.png` (Respons Galat Pelacakan Runtun Waktu)
* **Kebutuhan Visual Naskah:**  
  Empat subplot runtun waktu yang merekam evolusi galat sepanjang misi:
  1. *Along-track error*: $\Delta s_{along}(t) = \mathbf{t}_d^T (\mathbf{p}^n(t) - \mathbf{p}_d^n(t))$
  2. *Cross-track error*: $\Delta s_{cross}(t) = \mathbf{n}_d^T (\mathbf{p}^n(t) - \mathbf{p}_d^n(t))$
  3. *Depth error*: $e_z(t) = z(t) - 10.0\text{ m}$
  4. *Heading error*: $e_\psi(t) = \operatorname{wrap}(\psi(t) - \psi_d(t)) \in [-\pi, +\pi)$
* **Penyebab Defisit di Workspace:**  
  Data runtun waktu galat belum dapat dihitung karena bergantung langsung pada ketersediaan log simulasi skenario Sadeng pada Gambar 07.
* **Data yang Dibutuhkan untuk Mengisi:**  
  Log telemetri state posisi dan orientasi wahana terhadap waktu dari simulasi Sadeng untuk seluruh pengendali pada basis waktu seragam.

---

### 2.4 Aset `09_thruster_forces.png` (Distribusi Gaya Delapan Thruster)
* **Kebutuhan Visual Naskah:**  
  Plot 8 kanal gaya pendorong T200 ($f_1$ s.d. $f_8$) yang membedakan:
  - Gaya perintah alokasi: $\mathbf{f}_{cmd}(t) = T^\dagger \boldsymbol{\tau}_{cmd}(t)$
  - Gaya dorong aktual setelah dinamika aktuator: $\tau_m \dot{\mathbf{f}}_{act} + \mathbf{f}_{act} = \mathbf{f}_{cmd}$ ($\tau_m = 0.05\text{ s}$)
  - Garis batas saturasi motor: $f_{\min} = -40\text{ N}$ dan $f_{\max} = +40\text{ N}$.
  - Profil laju perubahan gaya (*slew rate*): $\dot{f}_i(t) \approx \frac{f_i[k] - f_i[k-1]}{\Delta t}$.
* **Penyebab Defisit di Workspace:**  
  Log gaya 8 pendorong yang ada saat ini hanya mencatat kondisi air tenang hover $z=0\text{ m}$ (di mana motor vertikal T5--T8 hanya menghasilkan gaya statis $-0.5\text{ N}$ per unit untuk menahan gaya apung). Profil gaya dinamis saat bermanuver dan menolak arus Sadeng pada kedalaman 10 m belum terekam.
* **Data yang Dibutuhkan untuk Mengisi:**  
  Log gaya pendorong 8 kanal (`f1` s.d. `f8` dan `f1_cmd` s.d. `f8_cmd`) dari hasil simulasi Sadeng.

---

### 2.5 Aset `10_controller_metrics.png` (Komparasi Kuantitatif Metrik Kinerja)
* **Kebutuhan Visual Naskah:**  
  Diagram batang komparatif yang merangkum nilai numerik dari Tabel 3 naskah acuan:
  - $\text{RMSE}_{3D}$ (m), $\text{MAE}_{3D}$ (m)
  - $\text{RMSE}_{cross-track}$ (m), $\text{RMSE}_{along-track}$ (m)
  - $\text{RMSE}_{depth}$ (m), $\text{RMSE}_\psi$ (derajat)
  - *Settling Time* (detik)
  - *RMS Slew Rate* (N/s), *Peak Slew Rate* (N/s)
  - *Saturation Ratio* (%)
  - *Control Effort Index* ($\int \|\boldsymbol{\tau}\|^2 dt$)
* **Penyebab Defisit di Workspace:**  
  Tabel 3 pada naskah acuan secara eksplisit berstatus **kosong (*held empty*)** karena penulis naskah menetapkan bahwa pemenang kendali tidak boleh diklaim secara apriori sebelum uji simulasi skenario Sadeng selesai dieksekusi secara lengkap.
* **Data yang Dibutuhkan untuk Mengisi:**  
  File ringkasan metrik kuantitatif seragam (`sadeng_metrics_summary.csv`) yang dihitung menggunakan modul `control_benchmarks/benchmark_metrics.py` dari log simulasi kelima pengendali.

---

## 3. CHECKLIST PRA-SIMULASI (LAMPIRAN A NASKAH ACUAN)

Sebelum simulasi skenario Sadeng dapat dijalankan secara valid untuk menghasilkan kelima grafik di atas, sembilan parameter berikut harus diverifikasi dan disepakati:

```
+----+-----------------------------------------------+-----------------------------------+-------------------------------------------------------------+
| No | Parameter Kunci Pra-Simulasi                  | Status di Workspace Saat Ini      | Tindakan yang Diperlukan Sebelum Simulasi                   |
+----+-----------------------------------------------+-----------------------------------+-------------------------------------------------------------+
| 1  | Kecepatan dan Arah Arus Sadeng (V_c, beta_c)  | Belum terdefinisi spesifik        | Ambil dari data BMKG Sadeng atau literatur oseanografi      |
|    | pada kedalaman 10 meter                       | (masih menggunakan teks acuan)    | kedalaman 10 m (bukan asumsi sepihak 0.25 m/s)              |
+----+-----------------------------------------------+-----------------------------------+-------------------------------------------------------------+
| 2  | Densitas Air Laut Sadeng & Gaya Apung B       | Model acuan rho = 1000 kg/m^3     | Rekonsiliasi B = rho_laut * g * nabla (~117.67 N) vs        |
|    |                                               | B = 114.800 N (air tawar)         | W = 112.815 N agar gaya apung netto sesuai kondisi laut riil|
+----+-----------------------------------------------+-----------------------------------+-------------------------------------------------------------+
| 3  | Konfigurasi Fisik Aktual Wahana               | Model Wu (2018): m = 11.50 kg     | Pastikan beban payload sensor (DVL/kamera) telah ditimbang  |
|    |                                               | r_g = [0, 0, 0.02] m              | dan posisi CG/CB diperbarui jika ada ballast tambahan       |
+----+-----------------------------------------------+-----------------------------------+-------------------------------------------------------------+
| 4  | Gain Kendali PID untuk Misi Sadeng            | Gain Wu (2018) untuk tangki uji   | Lakukan tuning ulang gain PID pada kedalaman 10 m           |
|    |                                               | K_p, K_i, K_d belum dituning      | dengan anti-windup dan filter derivatif aktif               |
+----+-----------------------------------------------+-----------------------------------+-------------------------------------------------------------+
| 5  | Matriks Bobot LQR / LQR-I (Q, R)              | Q, R lama berbasis CU-ROV Susilo  | Susun matriks Q dan R spesifik BlueROV2 Heavy 12-state      |
|    |                                               | dan draf lama air tenang          | serta selesaikan persamaan aljabar Riccati (CARE) lokal     |
+----+-----------------------------------------------+-----------------------------------+-------------------------------------------------------------+
| 6  | Batas Lapisan Batas SMC (Phi) & Gain Ks       | Phi = 0.05 / 0.10 pada uji lama   | Tetapkan Phi dan Ks yang memenuhi margin robust Nagumo      |
|    |                                               | untuk translasi 1.5 m             | di bawah kecepatan jelajah 0.30 m/s                         |
+----+-----------------------------------------------+-----------------------------------+-------------------------------------------------------------+
| 7  | Modul Trajectory Generator Misi Sadeng        | Hanya ada mode 1-segmen 1.5 m     | Kembangkan script generator lintasan 3 segmen dengan        |
|    |                                               | dan lingkaran horizontal          | durasi T >= 25 s per segmen (v_max <= 0.3 m/s)              |
+----+-----------------------------------------------+-----------------------------------+-------------------------------------------------------------+
| 8  | Waktu Eksekusi Simulasi Total                 | T_sim lama = 30.00 detik          | Sesuaikan durasi simulasi menjadi T >= 80--100 detik        |
|    |                                               |                                   | agar mencakup 3 segmen translasi dan 2 belokan 90 derajat   |
+----+-----------------------------------------------+-----------------------------------+-------------------------------------------------------------+
| 9  | Skema Logging Data CSV 50 Hz                  | Tersedia di benchmark_logger.py   | Terapkan logger pada runner baru skenario Sadeng            |
+----+-----------------------------------------------+-----------------------------------+-------------------------------------------------------------+
```

---

## 4. KESIMPULAN AUDIT

Langkah penahanan plot runtun waktu pada Gambar 06 s.d. Gambar 10 dan penggantiannya dengan kartu status diagnostik ilmiah adalah **tindakan metodologis yang benar dan menjunjung tinggi kejujuran akademik**. Dengan dokumentasi ini, pembaca naskah dan reviewer jurnal dapat melihat secara gamblang batas keabsahan data saat ini tanpa adanya fabrikasi grafik prematur.
