# MASTER ENGINEERING MODEL: ROV MANTRA
## BAB 01: MISSION AND SYSTEM SPECIFICATION
**Dokumen Referensi:** MEM-MANTRA-01-SPEC  
**Klasifikasi:** Master Engineering Model / Baseline Spesifikasi Teknis  
**Status Validasi:** Benchmark Terkalibrasi (BlueROV2 Heavy) & Model Simulasi Workspace (MANTRA ROV)  
**Tanggal Rilis:** 12 November 2026  

---

## 1.1 Visi Misi dan Karakteristik Operasional MANTRA ROV

Model Rekayasa Utama (*Master Engineering Model* / MEM) ini dibangun sebagai landasan matematis, fisika, dan algoritma kendali terpadu untuk wahana bawah air **MANTRA ROV** (*Maritime Autonomous & Navigation Tactical Robotic Apparatus*).

Sistem menggunakan **BlueROV2 Heavy (8-Thruster Configuration)** sebagai tolok ukur matematis (*benchmark baseline*). Seluruh struktur persamaan, kinematika, dan alokasi aktuator diturunkan secara analitis sehingga parameter fisik MANTRA dapat diganti secara modular (*plug-and-play*) begitu data empiris dari CAD, CFD, dan uji tangki (*towing tank*) MANTRA tersedia.

### 1.1.1 Profil Misi Operasional MANTRA ROV
* **Tujuan Pokok Sistem:** *Marine Sensor Testing Platform & Tactical Evaluation Testbed* (Wahana wahana uji coba sensor-sensor kelautan baru langsung di laut lepas).
* **Lokasi Operasi Primer:** Perairan Pantai Sadeng, Kabupaten Gunungkidul, D.I. Yogyakarta, Indonesia (serta perairan uji maritim terbuka lainnya).
* **Target Kedalaman Operasional:**
  * **Target Desain Sistem:** **$50.0\text{ m}$** (Kemampuan menyelam penuh hingga kedalaman $50\text{ meter}$).
  * **Kedalaman Uji Sadeng:** Menyesuaikan batimetri lokal paparan karang Sadeng ($\approx 30.0\text{ m}$).
* **Kemampuan Tahan Kedalaman (*Robust Depth Holding*):**
  * Wajib mampu mempertahankan kedalaman secara kokoh (*solid lock*) melawan arus pasang-surut dan gaya angkat ombak vertikal.
  * Aktif pada **Mode Manual Joystick (Assisted Depth-Hold)** maupun pada **Mode Autonomous (Auto-Depth / Waypoint Navigation)**.
* **Pengembangan Otonom Lanjutan (AUV Mode & Smart 3D Obstacle Avoidance):**
  1. **Navigasi Waypoint 3D:** Bergerak otomatis antar koordinat spasial tanpa hanyut oleh arus laut.
  2. **Penghindaran Rintangan Cerdas Multi-Arah (Smart 3D Avoidance):**
     * Algoritma tidak boleh melakukan penghindaran sembarangan (misal hanya belok kiri secara buta padahal di sisi kiri terdapat tebing karang besar).
     * Wajib mengevaluasi 4 arah manuver alternatif secara holistik: **Lewat Atas (*Over/Surface pitch*), Lewat Bawah (*Under/Submerge*), Lewat Kanan (*Starboard turn*), atau Lewat Kiri (*Port turn*)**.
     * Memilih jalur dengan biaya penalti terendah (*optimal cost function*) dengan mempertimbangkan jarak aman batimetri (*clearance distance*).

---

## 1.2 Identitas Sistem dan Konfigurasi Wahana

Wahana mengadopsi arsitektur 8 pendorong independen (*Eight-Thruster Heavy Configuration*) yang memberikan otoritas penuh pada enam derajat kebebasan (6-DOF) spasial.

### 1.2.1 Identitas Wahana
* **Nama Proyek:** MANTRA ROV System
* **Basis Platform Benchmark:** BlueROV2 Heavy Retrofit (Blue Robotics)
* **Kategori Wahana:** *Observation/Inspection Class Remotely Operated Vehicle* (ROV) dengan kapabilitas otonom hibrida (AUV-like behavior).
* **Derajat Kebebasan (DOF):** 6-DOF (Surge, Sway, Heave, Roll, Pitch, Yaw).

### 1.2.2 Pembagian Sub-Sistem Propulsi 8-Thruster
| Sub-Sistem | Jumlah Unit | Model Motor | Konfigurasi Orientasi | Fungsi Kendali Utama |
| :--- | :---: | :---: | :---: | :--- |
| **Horizontal Planar** | 4 Unit | T200 Brushless | Vektor Planar $45^\circ$ (*Vectored*) | Translasi bidang datar: *Surge* ($x$), *Sway* ($y$), dan rotasi kemudi *Yaw* ($\psi$) |
| **Vertical Propulsor** | 4 Unit | T200 Brushless | Vertikal Murni ($90^\circ$ tegak) | Translasi vertikal *Heave* ($z$), serta kestabilan aktif sudut *Roll* ($\phi$) dan *Pitch* ($\theta$) |
| **Total Sistem** | **8 Unit** | **T200** | **Heavy 6-DOF Configuration** | **Kendali penuh 6 derajat kebebasan tanpa kopling singular** |

---

## 1.3 Spesifikasi Geometris & Dimensi Batas Keseluruhan

Dimensi amplop batas (*bounding box*) merupakan batas terluar wahana di udara, diukur dari ujung fairing depan hingga pelindung thruster belakang, serta dari ujung pelampung busa terluar.

```
       ▲ Z_body (Down)
       │
       │        ┌─────────────────────────┐  ▲
       │        │  Buoyancy Foam Block    │  │ Tinggi H = 0.254 m
       │        ├─────────────────────────┤  │
       │        │  Electronic Enclosure   │  ▼
       │        └─────────────────────────┘
       │            /                 \
       │         [T1]                 [T2]    (Thruster Vektor 45°)
       │           │                   │
       │           │                   │
       │         [T3]                 [T4]
       │            \                 /
       └────────────────────────────────────────► X_body (Forward)
                 Lebar W = 0.575 m (ke arah Y)
                 Panjang L = 0.457 m (ke arah X)
```

### Parameter Geometris Utama
| Parameter | Simbol | Nilai Benchmark | Nilai Simulasi MANTRA | Satuan | Sumber / Metode | Status Validasi |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| **Panjang Total** | $L$ | $0.457$ | $0.457$ | $\text{m}$ | Dimensi Bounding Box CAD | Resmi / Valid |
| **Lebar Total** | $W$ | $0.575$ | $0.575$ | $\text{m}$ | Dimensi Bounding Box CAD | Resmi / Valid |
| **Tinggi Total** | $H$ | $0.254$ | $0.254$ | $\text{m}$ | Dimensi Bounding Box CAD | Resmi / Valid |
| **Volume Kotak Batas** | $V_{box}$ | $0.0667$ | $0.0667$ | $\text{m}^3$ | Perhitungan $L \times W \times H$ | Geometris |

> [!NOTE]
> Dimensi $L, W, H$ di atas adalah batas amplop mekanis (*enclosure envelope*). Volume perpindahan air aktual ($\nabla$) bernilai jauh lebih kecil ($\approx 0.0115 - 0.0118\text{ m}^3$) karena struktur wahana berupa rangka terbuka (*open-frame skeleton*) yang tembus air.

---

## 1.4 Karakteristik Massa & Bobot Kerja di Udara

Massa operasional wahana mencakup rangka HDPE, tabung baterai, tabung elektronik, 8 motor pendorong T200, pelampung busa *buoyancy foam*, ballast timbal penyeimbang, kamera, dan komputer pemroses onboard.

### 1.4.1 Perhitungan Berat Nominal di Udara
Menggunakan konstanta percepatan gravitasi standar internasional:
$$g_0 = 9.80665\text{ m/s}^2$$

Berat total wahana di udara ($W_g$):
$$W_g = m \cdot g_0$$
$$W_g = 11.5\text{ kg} \times 9.80665\text{ m/s}^2$$
$$\mathbf{W_g = 112.7765\text{ N}}$$

Pada model komputasi Gazebo workspace MANTRA (menggunakan pendekatan pembulatan standar $g = 9.81\text{ m/s}^2$):
$$W_{g,\text{sim}} = 11.5 \times 9.81 = \mathbf{112.8150\text{ N}}$$

### 1.4.2 Kondisi Daya Apung Bersih (*Net Buoyancy*)
Wahana dirancang dengan daya apung positif ringan (*slightly positively buoyant*) demi keselamatan (*fail-safe passive surfacing*). Jika seluruh daya listrik padam, wahana akan perlahan mengapung ke permukaan air laut.

* **Massa Apung Bersih Target:** $+0.20\text{ kg}$ ($+200\text{ gram}$)
* **Gaya Apung Bersih Nominal ($F_{net}$):**
  $$F_{net} = B - W_g = +0.20\text{ kg} \times 9.80665\text{ m/s}^2 = \mathbf{+1.9613\text{ N}}$$
* **Gaya Angkat Total Fluida ($B$):**
  $$B = W_g + F_{net} = 112.7765\text{ N} + 1.9613\text{ N} = \mathbf{114.7378\text{ N}}$$

---

## 1.5 Spesifikasi Propulsi & Performa Pendorong T200

BlueROV2 Heavy dan MANTRA ROV ditenagai oleh delapan unit pendorong bawah air **Blue Robotics T200**.

### 1.5.1 Spesifikasi Teknis Satu Unit Pendorong T200
* **Diameter Propeller:** $76\text{ mm}$ (3-bladed polycarbonate)
* **Tipe Motor:** Brushless DC Outrunner (sensorless, magnetic coupling)
* **Tegangan Operasional:** $7.0 - 20.0\text{ V}$ (Nominal $16.0\text{ V}$, 4S LiPo/Li-Ion)
* **Arus Maksimum (pada 16V):** $24.0\text{ A}$ per motor
* **Daya Maksimum (pada 16V):** $\approx 380\text{ W}$ per motor
* **Gaya Dorong Maju Maksimum (Forward at 16V):**
  $$T_{fwd} = 5.25\text{ kgf} \times 9.80665 = \mathbf{51.4849\text{ N}}$$
* **Gaya Dorong Mundur Maksimum (Reverse at 16V):**
  $$T_{rev} = 4.10\text{ kgf} \times 9.80665 = \mathbf{40.2073\text{ N}}$$

### 1.5.2 Gaya Dorong Statis Total Kendaraan (*Bollard Thrust*)
Karena 4 motor horizontal dipasang miring $45^\circ$, gaya dorong total kendaraan bukan merupakan penjumlahan aljabar langsung, melainkan proyeksi vektor:
$$\cos(45^\circ) = \sin(45^\circ) = \frac{\sqrt{2}}{2} \approx 0.7071$$

| Arah Gerak | Perhitungan Analitis Vektor | Bollard Thrust Benchmark (Wu 2018) | Bollard Thrust Simulasi MANTRA | Satuan |
| :--- | :--- | :---: | :---: | :---: |
| **Maju (*Surge Forward*)** | $4 \times T_{fwd} \times \cos(45^\circ) \times \eta_{eff}$ | $9.0\text{ kgf} = \mathbf{88.26\text{ N}}$ | $\mathbf{88.26\text{ N}}$ | $\text{N}$ |
| **Mundur (*Surge Reverse*)** | $4 \times T_{rev} \times \cos(45^\circ) \times \eta_{eff}$ | $7.0\text{ kgf} = \mathbf{68.65\text{ N}}$ | $\mathbf{68.65\text{ N}}$ | $\text{N}$ |
| **Samping (*Sway Lateral*)** | $4 \times T_{fwd} \times \sin(45^\circ) \times \eta_{eff}$ | $9.0\text{ kgf} = \mathbf{88.26\text{ N}}$ | $\mathbf{88.26\text{ N}}$ | $\text{N}$ |
| **Vertikal (*Heave Up/Down*)** | $4 \times T_{fwd} \times 1.0 \times \eta_{eff}$ | $14.0\text{ kgf} = \mathbf{137.29\text{ N}}$ | $\mathbf{137.29\text{ N}}$ | $\text{N}$ |

*(Catatan: $\eta_{eff} \approx 0.60 - 0.70$ merupakan faktor interferensi aliran fluida lambung/duct wake efficiency).*

---

## 1.6 Batas Operasi Lingkungan (*Operating Envelope*)

Kondisi batas operasional dirancang untuk memenuhi kondisi oseanografi Pantai Sadeng, DIY:

| Parameter Lingkungan | Batas Operasional Benchmark | Target Operasional MANTRA | Keterangan Teknis |
| :--- | :---: | :---: | :--- |
| **Kedalaman Maksimum Enclosure** | $100\text{ m}$ (Akrilik) / $300\text{ m}$ (Alu) | $30.0\text{ m}$ | Target operasional pesisir Sadeng |
| **Kecepatan Arus Laut Nominal ($V_c$)** | $0.25\text{ m/s}$ ($0.5\text{ knot}$) | $0.15 - 0.45\text{ m/s}$ | Arus pasang-surut pantai selatan |
| **Kecepatan Arus Laut Kritis ($V_{c,\max}$)** | $0.40\text{ m/s}$ (Linear PID) | **$1.10\text{ m/s}$** (Model-Based) | Batas uji ketahanan Tesis Wu 2018 |
| **Temperatur Air Laut** | $0^\circ\text{C} - 30^\circ\text{C}$ | $24^\circ\text{C} - 29^\circ\text{C}$ | Suhu permukaan laut tropis |
| **Densitas Fluida Air Laut ($\rho_w$)** | $1025.0\text{ kg/m}^3$ | $1025.0\text{ kg/m}^3$ | Salinitas $\approx 34 - 35\text{ PSU}$ |
| **Panjang Kabel Tether** | $100\text{ m} - 300\text{ m}$ | $150\text{ m}$ (Fathom Neutrally Buoyant) | Kabel 4-twisted pair + Fathom-X |

---

## 1.7 Arsitektur Elektronika, Komputasi Onboard, & Sensor

### 1.7.1 Unit Komputasi & Perangkat Keras Kendali
* **Companion Computer:** Raspberry Pi 4 Model B (Broadcom BCM2711, Quad-core Cortex-A72 @ 1.5GHz, 2GB LPDDR4).
* **Sistem Operasi:** BlueOS (Linux Yocto-based containerized environment).
* **Autopilot Controller:** Blue Robotics Navigator Flight Controller PCB (terpasang langsung di atas header GPIO 40-pin Raspberry Pi).
* **Firmware Autopilot:** ArduSub v4.1+ (Submersible mode).
* **Electronic Speed Controllers (ESC):** 8 $\times$ Basic 30A ESC (PWM interface, $400\text{ Hz}$ update rate).

### 1.7.2 Instrumen Sensor Navigasi
| Sensor | Tipe / IC | Antarmuka | Data yang Dihasilkan | Resolusi / Akurasi |
| :--- | :--- | :---: | :--- | :--- |
| **IMU Primer** | ICM-20602 (6-DOF) | SPI | Percepatan linier ($a_x, a_y, a_z$) & Laju rotasi ($p, q, r$) | 16-bit, gyro noise $0.004\text{ dps}/\sqrt{\text{Hz}}$ |
| **IMU Sekunder** | ICM-20948 (9-DOF) | I2C | Redundant IMU & Magnetometer triaksial | Redundansi fusi sensor EKF3 |
| **Sensor Kedalaman** | Bar30 (MS5837-30BA) | I2C | Tekanan eksternal absolut & Temperatur air | Resolusi $0.2\text{ mbar}$ ($2\text{ mm}$ kedalaman) |
| **Detektor Kebocoran** | SOS Leak Sensor | Digital GPIO | Sinyal peringatan intrusi air di enclosure | Biner (Aman / Bocor) |
| **Monitor Daya** | Navigator ADC | Analog/I2C | Tegangan baterai ($V$) dan arus total ($A$) | Akurasi $\pm 0.1\text{ V}, \pm 0.2\text{ A}$ |
| **Sonar Pemindai** | Ping360 / FLS Sonar | Ethernet/Serial | Peta akustik 3D rintangan bawah air | Resolusi rentang hingga $50\text{ m}$ |

---

## 1.8 Master Parameter Register: Bab 01

Berikut adalah tabel register parameter induk untuk Bab 01 yang menghubungkan tolok ukur resmi BlueROV2 Heavy dengan konfigurasi aktual yang diterapkan pada simulasi workspace MANTRA ROV:

| No | Parameter Register | Simbol | Nilai Benchmark BlueROV2 Heavy | Nilai MANTRA ROV (Workspace Sim) | Satuan | Sumber Perolehan | Status Verifikasi |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| 1 | Massa Kering di Udara | $m$ | $11.50$ | $11.50$ | $\text{kg}$ | Timbangan Digital / CAD | Terverifikasi |
| 2 | Percepatan Gravitasi | $g_0$ | $9.80665$ | $9.81000$ | $\text{m/s}^2$ | Standar ISO / Solver Gazebo | Baku |
| 3 | Berat Nominal di Udara | $W_g$ | $112.776$ | $112.815$ | $\text{N}$ | Dihitung: $m \cdot g$ | Terverifikasi |
| 4 | Gaya Apung Bersih | $F_{net}$ | $+1.961$ | $+1.962$ | $\text{N}$ | Ballast Tuning / $0.2\text{ kg}$ | Terverifikasi |
| 5 | Gaya Apung Total | $B$ | $114.738$ | $114.777$ | $\text{N}$ | Dihitung: $W_g + F_{net}$ | Terverifikasi |
| 6 | Panjang Bounding Box | $L$ | $0.457$ | $0.457$ | $\text{m}$ | Spesifikasi Pabrikan | Terverifikasi |
| 7 | Lebar Bounding Box | $W$ | $0.575$ | $0.575$ | $\text{m}$ | Spesifikasi Pabrikan | Terverifikasi |
| 8 | Tinggi Bounding Box | $H$ | $0.254$ | $0.254$ | $\text{m}$ | Spesifikasi Pabrikan | Terverifikasi |
| 9 | Jumlah Thruster Total | $n_T$ | $8$ | $8$ | unit | Arsitektur Sistem | Baku |
| 10 | Jumlah Thruster Horizontal | $n_H$ | $4$ | $4$ | unit | Vektor $45^\circ$ Planar | Baku |
| 11 | Jumlah Thruster Vertikal | $n_V$ | $4$ | $4$ | unit | Vektor $90^\circ$ Tegak | Baku |
| 12 | Derajat Kebebasan Aktif | $n_{DOF}$ | $6$ | $6$ | DOF | Surge, Sway, Heave, Roll, Pitch, Yaw | Baku |
| 13 | Thrust Maks Maju per Motor | $T_{fwd}$ | $51.485$ | $51.485$ | $\text{N}$ | Datasheet T200 @ 16V | Terverifikasi |
| 14 | Thrust Maks Mundur per Motor | $T_{rev}$ | $40.207$ | $40.207$ | $\text{N}$ | Datasheet T200 @ 16V | Terverifikasi |
| 15 | Bollard Thrust Surge Maju | $T_{surge}$ | $88.260$ | $88.260$ | $\text{N}$ | Uji Tarik Tambat (Wu 2018) | Terverifikasi |
| 16 | Bollard Thrust Sway Samping | $T_{sway}$ | $88.260$ | $88.260$ | $\text{N}$ | Uji Tarik Tambat (Wu 2018) | Terverifikasi |
| 17 | Bollard Thrust Heave Angkat | $T_{heave}$ | $137.293$ | $137.293$ | $\text{N}$ | Uji Tarik Tambat (Wu 2018) | Terverifikasi |
| 18 | Densitas Air Laut Operasi | $\rho_w$ | $1025.0$ | $1025.0$ | $\text{kg/m}^3$ | Oseanografi Pantai Sadeng | Terverifikasi |
| 19 | Batas Arus Robustness | $V_{c,\max}$ | $0.40$ | $1.10$ | $\text{m/s}$ | Simulasi Benchmark Tesis Wu | Tervalidasi |
| 20 | Kedalaman Misi Nominal | $z_{oper}$ | $100.0$ | $50.0\text{ (30m Sadeng)}$ | $\text{m}$ | Target Sensor Testbed / Batimetri | Terverifikasi |

---

### Hubungan File Proyek di Workspace:
* Model Geometri & Fisika Simulasi: [`src/bluerov2_gz/models/bluerov2_heavy/configs.yaml`](../../../src/bluerov2_gz/models/bluerov2_heavy/configs.yaml)
* Deskripsi SDF Gazebo Sim: [`src/bluerov2_gz/models/bluerov2_heavy/model.sdf`](../../../src/bluerov2_gz/models/bluerov2_heavy/model.sdf)
* Skrip Validasi Dinamika Python: [`control_benchmarks/bluerov2_heavy_model.py`](../../../control_benchmarks/bluerov2_heavy_model.py)
* Dokumen Acuan Primer: `6-DoF_Modelling_and_Control_of_aRemotely_Operated_Vehicle.pdf` (Chu-Jou Wu, Flinders University, 2018).
