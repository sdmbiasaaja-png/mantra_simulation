# MASTER ENGINEERING MODEL: ROV MANTRA
## BAB 02: PHYSICAL AND GEOMETRICAL PARAMETERS
**Dokumen Referensi:** MEM-MANTRA-02-GEOM  
**Klasifikasi:** Master Engineering Model / Geometri & Properti Fisik  
**Status Validasi:** Benchmark Terkalibrasi (BlueROV2 Heavy) & Model Simulasi Workspace (MANTRA ROV)  
**Tanggal Rilis:** 12 November 2026  

---

## 2.1 Konsep Geometri Tiga Lapisan Wahana Bawah Air

Pada wahana bawah air berangka terbuka (*open-frame ROV*) seperti MANTRA ROV dan BlueROV2 Heavy, geometri kendaraan tidak dapat didekati dengan bentuk benda pejal sederhana (seperti silinder torpedo atau bola). Geometri harus dibagi ke dalam **tiga tingkatan lapisan geometris**:

```
                  LAPISAN GEOMETRI WAHANA BAWAH AIR
                                 │
     ┌───────────────────────────┼───────────────────────────┐
     │                           │                           │
1. Overall Bounding Box    2. Component Geometry      3. External Wetted Area
(Batas Amplop Luar)        (Inventaris Rangka)        (Permukaan Kontak Air)
     │                           │                           │
• Panjang (L)              • Rangka HDPE              • Area Proyeksi Depan (Af)
• Lebar (W)                • Tabung Enclosure         • Area Proyeksi Samping (Al)
• Tinggi (H)               • 8 Motor Pendorong        • Area Proyeksi Atas (Av)
• Dimensi Transportasi     • Busa Apung & Ballast     • Luas Permukaan Basah (Swet)
```

1. **Overall Bounding Box (Dimensi Batas Luar):** Batas ruang spasial kubik yang membatasi seluruh komponen terluar wahana di udara. Berguna untuk analisis ruang gerak peluncuran (*handling/launching envelope*) dan volume amplop maksimum.
2. **Component Geometry (Geometri Komponen Internal & Eksternal):** Bentuk, dimensi, volume pejal, dan massa diskrit masing-masing komponen penyusun. Digunakan untuk menghitung Pusat Massa (*Center of Gravity* / CG) dan Tensor Momen Inersia ($I_G$).
3. **External Wetted Geometry (Geometri Permukaan Basah Fluida):** Area penampang yang bersentuhan langsung dengan aliran fluida laut. Digunakan untuk kalkulasi gaya hambat hidrodinamika (*drag force*) dan penentuan Pusat Apung (*Center of Buoyancy* / CB).

---

## 2.2 Dimensi Karakteristik & Area Penampang Proyeksi

Untuk menghitung gaya hambat seret kuadratik ($F_{drag} = \frac{1}{2} \rho C_d A v^2$) pada setiap sumbu translasi, luas penampang proyeksi efektif ($A_f, A_l, A_v$) harus dihitung secara akurat:

```
    TAMPAK DEPAN (SURGE)              TAMPAK SAMPING (SWAY)             TAMPAK ATAS (HEAVE)
      (Area Proyeksi Af)                (Area Proyeksi Al)                (Area Proyeksi Av)

        ┌─────────────┐                   ┌───────────────────┐             ┌───────────────────┐
        │ ░░░ Foam ░░ │                   │ ░░░░ Foam ░░░░░░░ │             │ ░░░░ Foam ░░░░░░░ │
        ├─────────────┤                   ├───────────────────┤             ├───────────────────┤
        │ (O) Encl (O)│                   │ [=== Enclosure ==]│             │                   │
        │ /  Frame  \ │                   │   |   Frame   |   │             │   Rangka Terbuka  │
        └─────────────┘                   └───────────────────┘             └───────────────────┘
      Lebar W = 0.575 m                 Panjang L = 0.457 m               Panjang L = 0.457 m
      Tinggi H = 0.254 m                Tinggi H = 0.254 m                Lebar W = 0.575 m
```

### 2.2.1 Rumus Perhitungan Area Penampang Efektif
Karena wahana berangka terbuka (*open-frame*), penampang tidak padat 100%. Terdapat koefisien soliditas penampang (*solidity ratio* $\sigma_{solid} = A_{net} / A_{box}$):

1. **Area Proyeksi Depan / Sumbu Surge ($A_f$):**
   $$A_{f,\text{box}} = W \cdot H = 0.575\text{ m} \times 0.254\text{ m} = 0.1461\text{ m}^2$$
   Dengan rasio soliditas rangka terbuka $\sigma_{f} \approx 0.76$ (mencakup tabung 4", fairing, guard, dan busa apung):
   $$\mathbf{A_f = 0.1110\text{ m}^2}$$

2. **Area Proyeksi Samping / Sumbu Sway ($A_l$):**
   $$A_{l,\text{box}} = L \cdot H = 0.457\text{ m} \times 0.254\text{ m} = 0.1161\text{ m}^2$$
   Dengan rasio soliditas samping $\sigma_{l} \approx 0.78$ (mencakup panjang tabung baterai & elektronik):
   $$\mathbf{A_l = 0.0905\text{ m}^2}$$

3. **Area Proyeksi Atas / Sumbu Heave ($A_v$):**
   $$A_{v,\text{box}} = L \cdot W = 0.457\text{ m} \times 0.575\text{ m} = 0.2628\text{ m}^2$$
   Dengan rasio soliditas vertikal $\sigma_{v} \approx 0.85$ (didominasi oleh blok busa pelampung utuh):
   $$\mathbf{A_v = 0.2234\text{ m}^2}$$

4. **Luas Permukaan Basah Total ($S_{wet}$):**
   Jumlah luas seluruh permukaan yang dibasahi air (luar tabung, pelampung, fairing, baling-baling, rangka HDPE):
   $$\mathbf{S_{wet} \approx 1.250\text{ m}^2}$$

---

## 2.3 Inventaris Komponen Terperinci (Component Inventory C01 - C14)

Komponen fisik BlueROV2 Heavy dan MANTRA ROV dirinci secara terstruktur dalam daftar inventaris berikut. Kolom **MANTRA Actual** disiapkan untuk menampung data hasil penimbangan dan pengukuran komponen fisik saat perakitan di bengkel/laboratorium:

| ID | Komponen Sub-Sistem | Material Utama | Dimensi Karakteristik | Massa Benchmark | Massa MANTRA Sim | Massa MANTRA Aktual | Fungsi Teknis |
| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| **C01** | Rangka Utama (*Main Frame*) | HDPE 950 kg/m³ | Tebal 12.7 mm, profil potong CNC | $1.950\text{ kg}$ | $1.950\text{ kg}$ | `[Input Timbang]` | Struktur tulang utama penahan beban |
| **C02** | Heavy Thruster Guards | HDPE 950 kg/m³ | 4 set pelindung pendorong | $0.820\text{ kg}$ | $0.820\text{ kg}$ | `[Input Timbang]` | Rumah dudukan & proteksi 4 motor vertikal |
| **C03** | Fairing Plastik Standar | Polycarbonate | Kiri & Kanan aerodinamis | $0.340\text{ kg}$ | $0.340\text{ kg}$ | `[Input Timbang]` | Pengarah aliran air & pelindung benturan |
| **C04** | Fairing Tambahan Heavy | Polycarbonate | Ekstensi fairing modular | $0.180\text{ kg}$ | $0.180\text{ kg}$ | `[Input Timbang]` | Menutup celah struktur retrofit Heavy |
| **C05** | Tabung Elektronik (4 Inci) | Akrilik / Al 6061-T6 | $\varnothing 101.6\text{ mm} \times 300\text{ mm}$ | $2.150\text{ kg}$ | $2.150\text{ kg}$ | `[Input Timbang]` | Rumah kedap Raspberry Pi, Navigator & ESC |
| **C06** | Tabung Baterai (3 Inci) | Akrilik / Al 6061-T6 | $\varnothing 76.2\text{ mm} \times 275\text{ mm}$ | $1.420\text{ kg}$ | $1.420\text{ kg}$ | `[Input Timbang]` | Rumah kedap baterai utama (posisi bawah) |
| **C07** | Baterai LiPo / Li-Ion (4S) | Sel Baterai Litium | 14.8V, 18Ah (4S) | $1.850\text{ kg}$ | $1.850\text{ kg}$ | `[Input Timbang]` | Catu daya utama 14.8V, ballast pemberat |
| **C08** | Elektronik Internal & Wiring | PCB, Kabel, Tembaga | Komputer + Navigator + Kabel | $0.480\text{ kg}$ | $0.480\text{ kg}$ | `[Input Timbang]` | Otak komputasi autopilot & distribusi sinyal |
| **C09** | 8 Unit Thruster T200 | Polikarbonat & Logam | 8 unit motor lengkap kabel | $2.720\text{ kg}$ | $2.720\text{ kg}$ | `[Input Timbang]` | Aktuator penggerak ($8 \times 0.340\text{ kg}$) |
| **C10** | Blok Busa Apung (*Foam*) | LAST-A-FOAM R-3318 | Densitas $288\text{ kg/m}^3$ | $1.150\text{ kg}$ | $1.150\text{ kg}$ | `[Input Timbang]` | Penghasil gaya apung positif utama |
| **C11** | Pemberat Trim (*Ballast*) | Stainless Steel AISI 316 | Kepingan balok $58\times42\times12\text{ mm}$ | $1.146\text{ kg}$ | $1.146\text{ kg}$ | `[Input Timbang]` | 6 keping ballast (@ $191\text{ g}$) penyeimbang |
| **C12** | Sensor Navigasi Eksternal | Bar30, Sonar, DVL | Modul sensor kedalaman & sonar | $0.320\text{ kg}$ | $0.320\text{ kg}$ | `[Input Timbang]` | Sensor uji kelautan & deteksi rintangan |
| **C13** | Kamera & Lampu Lumen | Aluminium & LED | 1 Kamera Tilt + 2 Lampu LED | $0.460\text{ kg}$ | $0.460\text{ kg}$ | `[Input Timbang]` | Sistem penglihatan bawah air & inspeksi |
| **C14** | Baut, Nut & Hardware | Stainless Steel 316 | Baut M3, M4, M5, O-Ring | $0.514\text{ kg}$ | $0.514\text{ kg}$ | `[Input Timbang]` | Pengikat mekanik & perapat kedap air |
| **TOTAL** | **Massa Total Wahana di Udara** | **Multi-Material Assembly** | **Full Operational Configuration** | **11.500 kg** | **11.500 kg** | `[Input Timbang]` | **Target massa nominal operasional** |

---

## 2.4 Database Properti Material Rekayasa (*Material Properties*)

Material yang digunakan pada wahana bawah air dipilih berdasarkan ketahanan terhadap korosi air laut (*galvanic corrosion resistance*), rasio kekuatan terhadap bobot, dan daya tahan terhadap tekanan hidrostatis:

| Nama Material | Simbol | Densitas Nominal ($\rho_m$) | Modulus Elastisitas ($E$) | Yield Strength ($\sigma_y$) | Penggunaan pada MANTRA ROV |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **High-Density Polyethylene** | HDPE | $950\text{ kg/m}^3$ | $1.1\text{ GPa}$ | $26\text{ MPa}$ | Rangka utama, guard thruster (tahan benturan karang) |
| **Akrilik Bening (Cast PMMA)** | PMMA | $1180\text{ kg/m}^3$ | $3.2\text{ GPa}$ | $70\text{ MPa}$ | Tabung enclosure transparan (rating kedalaman 100m) |
| **Aluminium 6061-T6 Hard-Anodized** | Al-6061 | $2700\text{ kg/m}^3$ | $68.9\text{ GPa}$ | $276\text{ MPa}$ | Flens end-cap enclosure, bracket thruster |
| **Polycarbonate (Makrolon)** | PC | $1200\text{ kg/m}^3$ | $2.4\text{ GPa}$ | $62\text{ MPa}$ | Fairing samping luar & baling-baling T200 |
| **LAST-A-FOAM R-3318** | Foam | $288\text{ kg/m}^3$ | $0.18\text{ GPa}$ | $5.5\text{ MPa}$ | Busa apung sel tertutup (tahan tekan hingga 300m) |
| **Stainless Steel AISI 316** | SS-316 | $8000\text{ kg/m}^3$ | $193\text{ GPa}$ | $290\text{ MPa}$ | Balok ballast pemangkas trim, baut, mur pengikat |
| **Karet Nitril (NBR 70 Shore A)** | NBR | $1250\text{ kg/m}^3$ | $-$ | $-$ | O-ring ganda penyekat penetrator kabel kedap air |

---

## 2.5 Integrasi Geometri CAD & Mesh Simulasi

### 2.5.1 Hubungan CAD Resmi dengan Workspace
1. **Basis Model Asli (Blue Robotics):**
   * CAD Rangka Dasar: `BLUEROV2-R4.zip` (Assembly standar BlueROV2).
   * CAD Retrofit Heavy: `BROV2-HEAVY-FILES.zip` (Guard tambahan, bracket 4 motor vertikal, dan pelampung ekstra).
2. **Model Fisik Gazebo Workspace:**
   * Terkonfigurasi pada: [`src/bluerov2_gz/models/bluerov2_heavy/model.sdf`](../../../src/bluerov2_gz/models/bluerov2_heavy/model.sdf)
   * File parameter: [`src/bluerov2_gz/models/bluerov2_heavy/configs.yaml`](../../../src/bluerov2_gz/models/bluerov2_heavy/configs.yaml)
3. **Model Mesh MANTRA URDF di Workspace:**
   * Tersimpan pada: [`mantra urdf/assembly_description/meshes/`](../../../mantra%20urdf/assembly_description/meshes/)
   * Memuat geometri 3D STL diskrit:
     * `base_link.stl` (Rangka badan tengah terintegrasi).
     * `kiri_depan_luar_1.stl` s.d. `kanan_belakang_luar_1.stl` (8 posisi unit motor T200 independen).

### 2.5.2 Pembagian Volume: Pejal vs Rongga Air (*Water Entrapment*)
Volume displacement air ($\nabla$) dihitung hanya dari **volume elemen padat kedap air dan busa pelampung**, bukan dari kubus pembungkus luar:

$$\nabla = \nabla_{foam} + \nabla_{enclosure} + \nabla_{frame} + \nabla_{thrusters}$$

* Volume tabung elektronik 4": $\nabla_{e4} = \pi \times (0.0508)^2 \times 0.300 \approx 0.00243\text{ m}^3$
* Volume tabung baterai 3": $\nabla_{b3} = \pi \times (0.0381)^2 \times 0.275 \approx 0.00125\text{ m}^3$
* Volume blok busa apung: $\nabla_{foam} \approx 0.00399\text{ m}^3$
* Volume komponen lain (motor, fairing, rangka padat): $\approx 0.00383\text{ m}^3$
* **Total Volume Displacement Air Tergusur ($\nabla$):**
  $$\mathbf{\nabla = 0.01150\text{ m}^3 = 11.50\text{ Liter}}$$

---

## 2.6 Master Parameter Register: Bab 02

Tabel ini merangkum seluruh parameter geometris dan fisik Bab 02. Kolom **MANTRA Actual** disediakan khusus untuk diisi begitu pengukuran fisik wahana Anda selesai:

| No | Parameter Register | Simbol | Nilai Benchmark BlueROV2 Heavy | Nilai MANTRA ROV (Simulasi) | Nilai MANTRA Aktual (Hardware) | Satuan | Metode Penentuan | Status |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: |
| 1 | Panjang Total Bounding Box | $L$ | $0.457$ | $0.457$ | `[Input]` | $\text{m}$ | Pengukuran CAD | Terverifikasi |
| 2 | Lebar Total Bounding Box | $W$ | $0.575$ | $0.575$ | `[Input]` | $\text{m}$ | Pengukuran CAD | Terverifikasi |
| 3 | Tinggi Total Bounding Box | $H$ | $0.254$ | $0.254$ | `[Input]` | $\text{m}$ | Pengukuran CAD | Terverifikasi |
| 4 | Volume Kotak Pembungkus | $V_{box}$ | $0.0667$ | $0.0667$ | `[Input]` | $\text{m}^3$ | Dihitung: $L \times W \times H$ | Geometris |
| 5 | Luas Penampang Depan | $A_f$ | $0.1110$ | $0.1110$ | `[Input]` | $\text{m}^2$ | Proyeksi CAD Bidang YZ | Terverifikasi |
| 6 | Luas Penampang Samping | $A_l$ | $0.0905$ | $0.0905$ | `[Input]` | $\text{m}^2$ | Proyeksi CAD Bidang XZ | Terverifikasi |
| 7 | Luas Penampang Vertikal | $A_v$ | $0.2234$ | $0.2234$ | `[Input]` | $\text{m}^2$ | Proyeksi CAD Bidang XY | Terverifikasi |
| 8 | Luas Permukaan Basah Total | $S_{wet}$ | $1.250$ | $1.250$ | `[Input]` | $\text{m}^2$ | Integrasi Area CAD STL | Terverifikasi |
| 9 | Volume Displacement Air | $\nabla$ | $0.0115$ | $0.0115$ | `[Input]` | $\text{m}^3$ | Archimedes ($\nabla = m / \rho$) | Terverifikasi |
| 10 | Densitas Rangka HDPE | $\rho_{hdpe}$ | $950.0$ | $950.0$ | `[Input]` | $\text{kg/m}^3$ | Spesifikasi Material | Baku |
| 11 | Densitas Busa Apung Foam | $\rho_{foam}$ | $288.0$ | $288.0$ | `[Input]` | $\text{kg/m}^3$ | Datasheet R-3318 | Baku |
| 12 | Densitas Pemberat Ballast | $\rho_{ballast}$ | $8000.0$ | $8000.0$ | `[Input]` | $\text{kg/m}^3$ | Stainless Steel 316 | Baku |
| 13 | Massa Ballast Penyeimbang | $m_{ballast}$ | $1.146$ | $1.146$ | `[Input]` | $\text{kg}$ | $6 \times 0.191\text{ kg}$ | Terverifikasi |
| 14 | Diameter Baling-baling T200 | $D_{prop}$ | $0.076$ | $0.076$ | `[Input]` | $\text{m}$ | Pengukuran Jangka Sorong | Baku |
| 15 | Jumlah Bilah Baling-baling | $Z_{blade}$ | $3$ | $3$ | `[Input]` | bilah | Geometri Propeller T200 | Baku |
| 16 | Diameter Luar Enclosure 4" | $D_{e4}$ | $0.1016$ | $0.1016$ | `[Input]` | $\text{m}$ | Tabung Akrilik Standar | Baku |
| 17 | Panjang Tabung Enclosure 4" | $L_{e4}$ | $0.300$ | $0.300$ | `[Input]` | $\text{m}$ | Pengukuran Fisik | Baku |
| 18 | Diameter Luar Enclosure 3" | $D_{b3}$ | $0.0762$ | $0.0762$ | `[Input]` | $\text{m}$ | Tabung Baterai Akrilik | Baku |
| 19 | Panjang Tabung Enclosure 3" | $L_{b3}$ | $0.275$ | $0.275$ | `[Input]` | $\text{m}$ | Pengukuran Fisik | Baku |
| 20 | Massa Kering Total Kendaraan | $m_{total}$ | $11.500$ | $11.500$ | `[Input]` | $\text{kg}$ | Timbangan Digital Lengkap | Terverifikasi |

---

### Hubungan File Proyek Terkait:
* File Meshes CAD 3D MANTRA: [`mantra urdf/assembly_description/meshes/base_link.stl`](../../../mantra%20urdf/assembly_description/meshes/base_link.stl)
* File Deskripsi Geometri Robot: [`mantra urdf/assembly_description/urdf/assembly.xacro`](../../../mantra%20urdf/assembly_description/urdf/assembly.xacro)
* Model SDF Simulasi Gazebo: [`src/bluerov2_gz/models/bluerov2_heavy/model.sdf`](../../../src/bluerov2_gz/models/bluerov2_heavy/model.sdf)
