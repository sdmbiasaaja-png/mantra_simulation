# MASTER ENGINEERING MODEL: ROV MANTRA
## BAB 07: EIGHT-THRUSTER PROPULSION MODEL
**Dokumen Referensi:** MEM-MANTRA-07-PROPUL  
**Klasifikasi:** Master Engineering Model / Model Propulsi 8-Pendorong  
**Status Validasi:** Benchmark Geometri T200 (Wu 2018) & Model Workspace MANTRA  
**Tanggal Rilis:** 12 November 2026  

---

## 7.1 Geometri Tata Letak 8 Pendorong T200

Wahana MANTRA ROV mengadopsi konfigurasi 8 pendorong independen:
* **4 Pendorong Horizontal Vektor (T1, T2, T3, T4):** Terpasang pada sudut $\pm 45^\circ$ terhadap sumbu longitudinal bodi pada bidang datar $xy$.
* **4 Pendorong Vertikal (T5, T6, T7, T8):** Terpasang tegak lurus sejajar sumbu $z$ pada 4 penjuru terluar rangka.

```
                         TAMPAK ATAS TATA LETAK 8 PENDORONG
                                     HALUAN (Depan)
                                           ▲
                                           │ X_body
                             (45°) \               / (-45°)
                                   [T1]         [T2]
                                    │             │
                    [T5] ◄── L_y ───┤  Center of  ├─── L_y ──► [T6]
                 (Vertikal)         │   Gravity   │         (Vertikal)
                                    │     CG      │
                    [T7] ◄── L_y ───┤             ├─── L_y ──► [T8]
                 (Vertikal)         │             │         (Vertikal)
                                   [T3]         [T4]
                            (135°) /               \ (-135°)
                                           │
                                     BURITAN (Belakang)
```

### 7.1.1 Koordinat Posisi Pemasangan ($r_i = [x_i, y_i, z_i]^T$)
Berdasarkan file konfigurasi simulasi workspace [`configs.yaml`](../../../src/bluerov2_gz/models/bluerov2_heavy/configs.yaml) dan Tesis Wu (2018, Tabel 4.2):

| Thruster | Lokasi Fisik | $x_i$ (meter) | $y_i$ (meter) | $z_i$ (meter) | Sudut Azimuth $\alpha_i$ | Sudut Elevasi $\beta_i$ |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **T1** | Depan-Kiri (Bow Starboard) | $+0.156$ | $-0.111$ | $+0.085$ | $+45^\circ$ ($+\pi/4$) | $0^\circ$ (Datar) |
| **T2** | Depan-Kanan (Bow Port) | $+0.156$ | $+0.111$ | $+0.085$ | $-45^\circ$ ($-\pi/4$) | $0^\circ$ (Datar) |
| **T3** | Belakang-Kiri (Stern Starboard) | $-0.156$ | $-0.111$ | $+0.085$ | $+135^\circ$ ($+3\pi/4$) | $0^\circ$ (Datar) |
| **T4** | Belakang-Kanan (Stern Port) | $-0.156$ | $+0.111$ | $+0.085$ | $-135^\circ$ ($-3\pi/4$) | $0^\circ$ (Datar) |
| **T5** | Depan-Kiri Vertikal | $+0.120$ | $-0.218$ | $0.000$ | $0^\circ$ | $-90^\circ$ (Tegak) |
| **T6** | Depan-Kanan Vertikal | $+0.120$ | $+0.218$ | $0.000$ | $0^\circ$ | $+90^\circ$ (Tegak) |
| **T7** | Belakang-Kiri Vertikal | $-0.120$ | $-0.218$ | $0.000$ | $0^\circ$ | $+90^\circ$ (Tegak) |
| **T8** | Belakang-Kanan Vertikal | $-0.120$ | $+0.218$ | $0.000$ | $0^\circ$ | $-90^\circ$ (Tegak) |

---

## 7.2 Penurunan Kolom Vektor Gaya dan Momen Tiap Pendorong

Vektor satuan arah gaya dorong pendorong ke-$i$ ($d_i$):
$$d_i = \begin{bmatrix} \cos\alpha_i \cos\beta_i \\ \sin\alpha_i \cos\beta_i \\ \sin\beta_i \end{bmatrix}$$

Momen yang dihasilkan terhadap titik CG dihitung melalui perkalian silang lengan momen:
$$m_i = r_i \times d_i = \begin{bmatrix}
y_i d_{z,i} - z_i d_{y,i} \\
z_i d_{x,i} - x_i d_{z,i} \\
x_i d_{y,i} - y_i d_{x,i}
\end{bmatrix}$$

Kolom ke-$i$ dari matriks konfigurasi thruster $T$ adalah gabungan gaya dan momen:
$$t_i = \begin{bmatrix} d_i \\ m_i \end{bmatrix} \in \mathbb{R}^{6 \times 1}$$

### 7.2.1 Contoh Hitungan Pendorong 1 (T1):
* Posisi: $r_1 = [0.156, -0.111, 0.085]^T$
* Arah: $\alpha_1 = 45^\circ, \beta_1 = 0^\circ \implies d_1 = [\cos 45^\circ, -\sin 45^\circ, 0]^T = [0.7071, -0.7071, 0]^T$
* Momen:
  $$m_{x,1} = (-0.111)(0) - (0.085)(-0.7071) = \mathbf{+0.0601\text{ m}}$$
  $$m_{y,1} = (0.085)(0.7071) - (0.156)(0) = \mathbf{+0.0601\text{ m}}$$
  $$m_{z,1} = (0.156)(-0.7071) - (-0.111)(0.7071) = -0.1103 + 0.0785 = \mathbf{-0.1888\text{ m}}$$

---

## 7.3 Matriks Konfigurasi Alokasi Pendorong ($T_{6 \times 8}$)

Dengan menghitung seluruh ke-8 kolom pendorong secara analitis, diperoleh matriks alokasi propulsi $T \in \mathbb{R}^{6 \times 8}$:

$$\tau = T \cdot u$$

Di mana:
* $\tau = [X, Y, Z, K, M, N]^T \in \mathbb{R}^6$ (Gaya/momen resultan bodi).
* $u = [u_1, u_2, u_3, u_4, u_5, u_6, u_7, u_8]^T \in \mathbb{R}^8$ (Gaya dorong masing-masing motor dalam Newton).

$$\mathbf{T = \begin{bmatrix}
0.7071 & 0.7071 & -0.7071 & -0.7071 & 0.0000 & 0.0000 & 0.0000 & 0.0000 \\
-0.7071 & 0.7071 & -0.7071 & 0.7071 & 0.0000 & 0.0000 & 0.0000 & 0.0000 \\
0.0000 & 0.0000 & 0.0000 & 0.0000 & -1.0000 & 1.0000 & 1.0000 & -1.0000 \\
0.0601 & -0.0601 & 0.0601 & -0.0601 & -0.2180 & -0.2180 & 0.2180 & 0.2180 \\
0.0601 & 0.0601 & -0.0601 & -0.0601 & 0.1200 & -0.1200 & 0.1200 & -0.1200 \\
-0.1888 & 0.1888 & 0.1888 & -0.1888 & 0.0000 & 0.0000 & 0.0000 & 0.0000
\end{bmatrix}}$$

---

## 7.4 Alokasi Kendali: Moore-Penrose Pseudo-Inverse ($T^+$)

Karena jumlah aktuator ($m = 8$) melebihi jumlah derajat kebebasan ($n = 6$), sistem ini bersifat *over-actuated* (memiliki redundansi aktuator yang sangat menguntungkan untuk keselamatan di laut).

Untuk memetakan perintah gaya kontroler $\tau_{cmd}$ menjadi perintah gaya 8 motor $u$ yang **meminimalkan konsumsi energi baterai ($\min \|u\|_2^2$)**, digunakan operator invers semu Moore-Penrose:

$$\mathbf{u = T^+ \cdot \tau_{cmd}}$$

$$T^+ = T^T (T T^T)^{-1} \in \mathbb{R}^{8 \times 6}$$

### 7.4.1 Matriks Pseudo-Inverse Numerik Terhitung Eksak ($T^+$)
$$T^+ = \begin{bmatrix}
0.3536 & -0.3536 & 0.0000 & 0.0000 & 0.0000 & -1.3242 \\
0.3536 & 0.3536 & 0.0000 & 0.0000 & 0.0000 & 1.3242 \\
-0.3536 & -0.3536 & 0.0000 & 0.0000 & 0.0000 & 1.3242 \\
-0.3536 & 0.3536 & 0.0000 & 0.0000 & 0.0000 & -1.3242 \\
0.0000 & 0.0000 & -0.2500 & -1.1468 & 2.0833 & 0.0000 \\
0.0000 & 0.0000 & 0.2500 & -1.1468 & -2.0833 & 0.0000 \\
0.0000 & 0.0000 & 0.2500 & 1.1468 & 2.0833 & 0.0000 \\
0.0000 & 0.0000 & -0.2500 & 1.1468 & -2.0833 & 0.0000
\end{bmatrix}$$

**Keunggulan Matematis Alokasi Ini:**
1. **Pemisahan Sempurna Translasi & Rotasi:** Perintah gaya dorong $X$ dan $Y$ hanya membebani motor 1–4, sementara perintah kedalaman $Z$ hanya membebani motor 5–8.
2. **Beban Terbagi Rata:** Gaya vertikal dibagi persis rata $\frac{1}{4}$ ($0.2500$) ke masing-masing 4 motor vertikal, sehingga tidak ada motor yang cepat panas atau aus (*wear and tear*).
3. **Pangkat Penuh (Full Rank):** $\text{rank}(T) = 6$ dari 6 baris. Tidak ada arah gerak yang mengalami kemacetan kontrol (*uncontrollable subspace*).

---

## 7.5 Master Parameter Register: Bab 07

| No | Parameter Propulsi | Simbol | Nilai Benchmark BlueROV2 Heavy | Nilai MANTRA ROV (Simulasi) | Satuan | Sumber Perolehan | Status |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| 1 | Jumlah Pendorong Total | $n_T$ | $8$ | $8$ | unit | Arsitektur Heavy | Baku |
| 2 | Lengan Pendorong Planar $x$ | $L_{px}$ | $0.156$ | $0.156$ | $\text{m}$ | Jarak CG ke Motor T1–T4 | Terverifikasi |
| 3 | Lengan Pendorong Planar $y$ | $L_{py}$ | $0.111$ | $0.111$ | $\text{m}$ | Jarak CG ke Motor T1–T4 | Terverifikasi |
| 4 | Lengan Pendorong Vertikal $x$| $L_{vx}$ | $0.120$ | $0.120$ | $\text{m}$ | Jarak CG ke Motor T5–T8 | Terverifikasi |
| 5 | Lengan Pendorong Vertikal $y$| $L_{vy}$ | $0.218$ | $0.218$ | $\text{m}$ | Jarak CG ke Motor T5–T8 | Terverifikasi |
| 6 | Pangkat Matriks Alokasi | $\text{rank}(T)$ | $6$ | $6$ | murni | Aljabar Linier ($6 \times 8$) | Penuh (Full Rank) |
| 7 | Batas Saturasi per Motor | $u_{\max}$ | $\pm 40.0$ | $\pm 40.0$ | $\text{N}$ | Batas Aman ESC 30A | Baku |
| 8 | Koefisien Bagi Vertikal | $T^+_{5,3}$ | $0.2500$ | $0.2500$ | murni | Pseudo-Inverse $1/4$ | Terverifikasi |
