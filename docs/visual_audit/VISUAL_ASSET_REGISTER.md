# VISUAL ASSET REGISTER & AUDIT PROVENANCE (PERAIRAN SADENG 10 M, 0.3 M/S)

**Naskah Acuan:** `Naskah_Kendali_BlueROV2_Sadeng.tex` / `Naskah_Kendali_BlueROV2_Sadeng.pdf`  
**Wahana:** BlueROV2 Heavy (8-Thruster Over-Actuated AUV/ROV)  
**Skenario Misi:** Perairan Sadeng, Kedalaman Target $z_d = 10.0\text{ m}$, Kecepatan Jelajah $v_d \le 0.30\text{ m/s}$, 3 Segmen Garis ($P_0 \to P_1 \to P_2 \to P_3$), 2 Belokan $90^\circ$  
**Standar Integritas:** Kepatuhan Ketat Aturan Integritas Visual (Tanpa Fabrikasi Data, Tanpa Kontaminasi Eksperimen Lama, Resolusi $\ge 300\text{ DPI}$)  

---

## 1. RINGKASAN STATUS EKSEKUTIF INVENTARIS ASET VISUAL

Seluruh 10 berkas visual telah dibuat, ditempatkan, dan diverifikasi integritasnya pada folder `figures/` dengan rincian status taksonomi ilmiah sebagai berikut:
- **5 Aset Model Fisik, Geometri & Arsitektur (`VERIFIED & GENERATED`):** Gambar 01 s.d. Gambar 05 berhasil dibuat langsung dari aset fisik resmi workspace (`src/bluerov2_gz/images/`), model matematika Fossen (2021), parameter hidrodinamika Wu (2018), matriks alokasi gaya Persamaan (39), dan geometri rencana misi Sadeng.
- **5 Aset Diagnostik Kebutuhan Simulasi (`DIAGNOSTIC STATUS CARD - PENDING SIMULATION`):** Gambar 06 s.d. Gambar 10 dibuat sebagai kartu status diagnostik resolusi tinggi (300 DPI) berlatar putih bersih dengan bingkai formal. Hal ini dilakukan demi mematuhi aturan integritas visual yang melarang keras membuat plot sintetis/tiruan atau mencampurkan dataset S1 air tenang / eksperimen lama ketika simulasi skenario Sadeng yang sebenarnya belum dieksekusi.

---

## 2. TABEL REGISTER LENGKAP ASET VISUAL (`figures/`)

```
+-----+----------------------------------+-----------------------------------------------+-----------------------------------------+----------------------+-----------------------------+
| No  | Nama Berkas Gambar               | Sumber Data / Aset Dasar                      | Metode Pembuatan / Perangkat            | Skenario Operasi     | Status Validasi Ilmiah      |
+-----+----------------------------------+-----------------------------------------------+-----------------------------------------+----------------------+-----------------------------+
| 01  | 01_platform_bluerov2_heavy.png   | src/bluerov2_gz/images/bluerov2_heavy.png     | Render teknis komposit 300 DPI dengan   | Model fisik wahana   | VERIFIED & COMPLETE         |
|     |                                  | dan model URDF resmi workspace                | anotasi komponen dan parameter acuan    | BlueROV2 Heavy 8-T   | (Aset Resmi Repositori)     |
+-----+----------------------------------+-----------------------------------------------+-----------------------------------------+----------------------+-----------------------------+
| 02  | 02_coordinate_frames.png         | Persamaan (1)--(6) naskah, notasi SNAME       | Diagram vektor 3D isometrik matplotlib, | Kerangka inersial    | VERIFIED & COMPLETE         |
|     |                                  | Fossen (2021) kerangka inersial NED & BODY    | sumbu x_n, y_n, z_n dan rotasi Euler    | NED dan BODY wahana  | (Konsisten 100% Persamaan)  |
+-----+----------------------------------+-----------------------------------------------+-----------------------------------------+----------------------+-----------------------------+
| 03  | 03_thruster_geometry.png         | Persamaan (39) matriks alokasi gaya T,        | Diagram teknis dual-panel 300 DPI:      | Konfigurasi 8 motor  | VERIFIED & COMPLETE         |
|     |                                  | control_allocation.py, Chu-Jou Wu (2018)      | Top View (T1-T4, T5-T8) & Side View     | T200 Brushless       | (Konsisten Matriks Alokasi) |
+-----+----------------------------------+-----------------------------------------------+-----------------------------------------+----------------------+-----------------------------+
| 04  | 04_control_architecture.png      | Bab 4, Bab 5, Bab 8, Persamaan (35), (42),    | Diagram blok modular arsitektur kendali | Sistem kendali MIMO  | VERIFIED & COMPLETE         |
|     |                                  | model arus relatif, plant Fossen, alokasi TAM | 8-blok dengan jalur umpan balik lengkap | 6-DOF Fossen         | (Sesuai Struktur Naskah)    |
+-----+----------------------------------+-----------------------------------------------+-----------------------------------------+----------------------+-----------------------------+
| 05  | 05_mission_waypoints.png         | Persamaan (7)--(9) naskah, waypoint P0--P3,   | Plot 2D bidang North-East, polyline     | Misi Sadeng 10 m,    | VERIFIED & COMPLETE         |
|     |                                  | kendala laju belokan dan durasi rest-to-rest  | waypoint, busur belok 90°, catatan z=10m| v_d <= 0.3 m/s       | (Geometri Acuan Desain)     |
+-----+----------------------------------+-----------------------------------------------+-----------------------------------------+----------------------+-----------------------------+
| 06  | 06_reference_profiles.png        | Spesifikasi profil Bab 9; modul acuan         | Kartu diagnostik ilmiah resolusi tinggi | 6-kanal setpoint:    | PENDING IMPLEMENTATION      |
|     |                                  | control_benchmarks/trajectory_generator.py    | merinci kebutuhan generator profil C^2  | pos, vel, psi, depth | (Data Generator Belum Ada)  |
+-----+----------------------------------+-----------------------------------------------+-----------------------------------------+----------------------+-----------------------------+
| 07  | 07_tracking_trajectories.png     | Log runtun waktu CSV simulasi Sadeng          | Kartu diagnostik ilmiah merinci skema   | 3D tracking & 2D NE  | PENDING SIMULATION RUN      |
|     |                                  | (Dataset S1 air tenang dilarang digunakan)    | proyeksi lintasan komparatif 5 kontroler| arus relatif Sadeng  | (Simulasi Belum Dijalankan) |
+-----+----------------------------------+-----------------------------------------------+-----------------------------------------+----------------------+-----------------------------+
| 08  | 08_tracking_errors.png           | Persamaan (59)--(60) dan Tabel 2 naskah       | Kartu diagnostik ilmiah merinci 4-kanal | Galat along-track,   | PENDING SIMULATION RUN      |
|     |                                  | untuk galat koordinat BODY dan heading wrap   | galat pelacakan sinkron runtun waktu    | cross-track, z, psi  | (Time-Series Belum Terekam) |
+-----+----------------------------------+-----------------------------------------------+-----------------------------------------+----------------------+-----------------------------+
| 09  | 09_thruster_forces.png           | Persamaan (42)--(44) model aktuator orde-1    | Kartu diagnostik ilmiah merinci batas   | 8-kanal gaya dorong  | PENDING SIMULATION RUN      |
|     |                                  | tau_m = 0.05 s dan batas saturasi +/-40 N     | saturasi +/-40 N dan respons dinamis    | command vs actual    | (Telemetri Belum Terekam)   |
+-----+----------------------------------+-----------------------------------------------+-----------------------------------------+----------------------+-----------------------------+
| 10  | 10_controller_metrics.png        | Tabel 2 & Tabel 3 naskah acuan                | Kartu diagnostik ilmiah merinci 11      | Komparasi 5 kontroler| PENDING SIMULATION RUN      |
|     |                                  | (Tabel hasil sengaja dikosongkan di naskah)   | parameter evaluasi kuantitatif seragam  | metrik terstandar    | (Menunggu Pengisian Tabel 3)|
+-----+----------------------------------+-----------------------------------------------+-----------------------------------------+----------------------+-----------------------------+
```

---

## 3. LOKASI PENYIMPANAN DAN SINKRONISASI BERKAS

Seluruh 10 berkas gambar di atas telah disinkronkan secara identik ke 5 lokasi sistem:
1. **Workspace Mantra ROV:** `~/Documents/mantrarov_ws/figures/`
2. **Workspace BlueROV1:** `~/Documents/mantrarov_ws/bluerov_ws/figures/`
3. **Dokumentasi LaTeX:** `~/Documents/mantrarov_ws/docs/figures/`
4. **Folder Unduhan User:** `~/Downloads/figures/`
5. **Artifact Brain:** `artifacts/figures/`

---

## 4. PERNYATAAN INTEGRITAS AKADEMIK

Penyusunan aset visual ini mematuhi prinsip integritas akademik:
1. **Zero Data Hallucination:** Tidak ada kurva lintasan, respons galat, gaya aktuator, atau nilai metrik performa yang direkayasa secara buatan tanpa rekaman komputasi nyata.
2. **Pemisahan Domain Eksperimen:** Dataset tolok ukur S1_v2 air tenang ($1.5\text{ m}, z=0\text{ m}$) dan run lama ($1.5\text{ m}, v=1.25\text{ m/s}$) secara tegas dikarantina dan tidak disusupkan ke dalam publikasi skenario Sadeng ($10\text{ m}, 0.3\text{ m/s}$).
3. **Kesiapan Kompilasi Bebas Error:** Format berkas PNG dengan nama persis sesuai naskah menjamin naskah LaTeX dapat dikompilasi secara penuh tanpa kendala `File not found`.
