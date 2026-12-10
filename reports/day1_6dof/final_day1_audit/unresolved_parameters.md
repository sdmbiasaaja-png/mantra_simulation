# AUDIT PARAMETER MODEL: VERIFIKASI LOKAL, ASUMSI SIMULASI, DAN METODE VALIDASI FISIK

**Dokumen**: MANTRA-ROV-AUDIT-2026-001-PARAMS  
**Subjek**: Klasifikasi Integritas Parameter Pemodelan Dinamika 6-DOF BlueROV2 Heavy  
**Prinsip Audit**: Jangan mengasumsikan parameter yang tidak ditemukan dalam berkas lokal. Pisahkan secara tegas antara parameter terverifikasi lokal, simplifikasi simulasi numerik, dan parameter wahana fisik nyata.

---

## 1. Parameter Terverifikasi Eksak dalam Konfigurasi Lokal

Parameter-parameter berikut ditemukan, diverifikasi nomor barisnya, dan diekstrak langsung dari repositori lokal:

| Simbol Parameter | Nama Fisik | Nilai Lokal | Satuan | Lokasi Berkas Sumber | Bukti & Konteks Fisik |
|:---|:---|:---:|:---:|:---|:---|
| $m$ | Massa Bodi Kaku | $13.0$ | $\text{kg}$ | `model.sdf:28` | Tag `<mass>13.0</mass>` pada `base_link` |
| $\mathbf{r}_G$ (FLU) | Pusat Gravitasi (CG) | $[0.0, 0.0, 0.011]$ | $\text{m}$ | `model.sdf:29` | Di atas datum sasis sebesar $1.1\text{ cm}$ |
| $\mathbf{r}_G$ (FRD) | Pusat Gravitasi (CG) | $[0.0, 0.0, -0.011]$ | $\text{m}$ | Konversi Kerangka | FRD: $z$ ke bawah $\implies z_G = -0.011\text{ m}$ |
| $I_{xx}$ | Momen Inersia Roll | $0.26$ | $\text{kg}\cdot\text{m}^2$ | `model.sdf:31` | Matriks diagonal inersia |
| $I_{yy}$ | Momen Inersia Pitch | $0.23$ | $\text{kg}\cdot\text{m}^2$ | `model.sdf:31` | Matriks diagonal inersia |
| $I_{zz}$ | Momen Inersia Yaw | $0.37$ | $\text{kg}\cdot\text{m}^2$ | `model.sdf:31` | Matriks diagonal inersia |
| $\rho$ | Densitas Air | $1000.0$ | $\text{kg/m}^3$ | `model.sdf:391`, `.world:38` | Air tawar nominal simulasi |
| $V$ | Volume Disposisi Apung | $0.0134015$ | $\text{m}^3$ | `model.sdf:40` | Box collision $0.457 \times 0.575 \times 0.051\text{ m}^3$ |
| $\mathbf{r}_B$ (FLU) | Pusat Apung (CB) | $[0.0, 0.0, 0.060]$ | $\text{m}$ | `model.sdf:39` | Posisi pusat geometri box collision |
| $\mathbf{r}_B$ (FRD) | Pusat Apung (CB) | $[0.0, 0.0, -0.060]$ | $\text{m}$ | Konversi Kerangka | FRD: $z_B = -0.060\text{ m}$ |
| $D_{\text{lin}}$ | Redaman Hambat Linier | $[4, 8, 12, 2.5, 2.5, 3]$ | $\text{SI}$ | `model.sdf:389` | 6-DOF `<linear_damping>` |
| $D_{\text{quad}}$ | Redaman Hambat Kuadratis | $[58.42, 55.14, 124.82, 10, 10, 15]$ | $\text{SI}$ | `model.sdf:390` | 6-DOF `<quadratic_damping>` |
| $K_{\dot{p}}, M_{\dot{q}}, N_{\dot{r}}$ | Added Mass Rotasional | $0.20, 0.20, 0.20$ | $\text{kg}\cdot\text{m}^2$ | `model.sdf:388` | 3 parameter terakhir `<added_mass>` |
| $C_T$ | Koefisien Thrust | $\pm 0.020$ | $-$ | `model.sdf:408-500` | Plugin thruster joint 1–8 |
| $D_{\text{prop}}$ | Diameter Propeler | $0.10$ | $\text{m}$ | `model.sdf:410-498` | Propeler 3 bilah BlueRobotics |

---

## 2. Simplifikasi & Batasan Model Simulasi Gazebo

Audit ini mengidentifikasi penyederhanaan yang dilakukan dalam model simulasi lokal:

### 2.1 Added Mass Translasi Ditetapkan Bernilai Nol
- **Kondisi Berkas**: `model.sdf` baris 388 mendefinisikan `<added_mass>0 0 0 0.2 0.2 0.2</added_mass>`.
- **Dampak Simulasi**: Translasi (*surge*, *sway*, *heave*) memiliki massa efektif sama persis dengan massa kering bodi kaku ($m = 13.0\text{ kg}$). Akibatnya, respons transien percepatan translasi pada simulasi berlangsung lebih cepat daripada kondisi hidrodinamis air riil.
- **Koreksi Fisik Riil**: Pada kendaraan bawah air berbentuk kotak atau sasis terbuka seperti BlueROV2 Heavy, massa tambah translasi riil berada pada kisaran $40\% - 100\%$ dari massa kering:
  - $X_{\dot{u}, \text{riil}} \approx 6 - 8\text{ kg}$
  - $Y_{\dot{v}, \text{riil}} \approx 8 - 12\text{ kg}$
  - $Z_{\dot{w}, \text{riil}} \approx 10 - 15\text{ kg}$

### 2.2 Pengabaian Inersia Luar Diagonal (*Off-Diagonal Inertia*)
- **Kondisi Berkas**: $I_{xy} = I_{xz} = I_{yz} = 0.0$.
- **Kondisi Fisik**: Karena sasis dan baterai BlueROV2 Heavy memiliki simetri cermin terhadap bidang $xz$ ($y \to -y$), nilai $I_{xy} \approx 0$ dan $I_{yz} \approx 0$ adalah representasi fisik yang sangat baik. Namun $I_{xz}$ mungkin bernilai kecil non-nol ($\approx 0.005 - 0.015\text{ kg}\cdot\text{m}^2$) akibat distribusi massa kamera miring ke depan.

### 2.3 Blok Apung Diidealkan sebagai Satu Balok Persegi
- **Kondisi Berkas**: Satu elemen `<collision name="collision">` berupa box berukuran $0.457 \times 0.575 \times 0.051\text{ m}^3$.
- **Kondisi Fisik**: Wahana fisik BlueROV2 Heavy memiliki empat elemen apung terpisah: dua silinder akrilik tertutup (tabung elektronik & tabung baterai) dan dua balok busa sintaktik di bagian atas. Pusat apung gabungan riil berada sangat dekat dengan $z_B \approx -0.060\text{ m}$, namun kurva stabilitas pada sudut kemiringan ekstrem ($> 30^\circ$) akan memiliki nonlinieritas geometri apung yang berbeda.

### 2.4 Respon Aktuasi Thruster Instan (Zero Time Delay)
- **Kondisi Berkas**: Plugin `Thruster` Gazebo Harmonic langsung menghasilkan gaya dorong sesaat ketika topik `/cmd_thrust` menerima pesan.
- **Kondisi Fisik**: Motor BLDC fisik memiliki konstanta waktu elektrik dan inersia rotor mekanik dengan waktu respon $\tau_m \approx 0.04 - 0.08\text{ s}$, serta histeresis transisi putaran CW/CCW.

---

## 3. Metodologi Validasi Eksperimental Terhadap Wahana ROV Fisik

Untuk meningkatkan fidensialitas model ke tingkat validasi eksperimental wahana fisik, prosedur uji berikut direkomendasikan:

1. **Uji Penentuan Momen Inersia ($I_{xx}, I_{yy}, I_{zz}$)**:
   - Gunakan metode *Bifilar Pendulum* atau *Trifilar Pendulum*. Gantung ROV dengan kawat paralel, simpangkan dengan sudut kecil, catat periode osilasi $T$, lalu hitung $I = \frac{m g d^2 T^2}{4 \pi^2 L}$.
2. **Uji Massa Tambah dan Redaman (Tow Tank / Planar Motion Mechanism)**:
   - Jalankan uji osilasi harmonik di kolam uji pada berbagai frekuensi untuk memisahkan gaya in-phase ($M_A \omega^2$) dari gaya out-of-phase ($D \omega$).
3. **Uji Pemulihan Roll Bebas di Kolam Air Tawar (Free-Decay Roll Test)**:
   - Pasang sensor IMU presisi tinggi pada sasis BlueROV2 fisik. Simpangkan sebesar $10^\circ$ secara manual, lepaskan, dan catat kurva osilasi bebas untuk mengekstrak $K_\phi$, $\zeta_{\text{lin}}$, dan $D_{\text{quad}, p}$ fisik.
4. **Uji Daya Dorong Thruster (Bollard Pull Dynamometer Test)**:
   - Pasang load cell pada sasis dalam kolam air untuk mengukur gaya dorong bersih 8-thruster pada berbagai input PWM ($1100 - 1900\mu\text{s}$).

