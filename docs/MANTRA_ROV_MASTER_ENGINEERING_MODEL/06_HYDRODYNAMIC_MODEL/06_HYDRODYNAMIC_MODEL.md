# MASTER ENGINEERING MODEL: ROV MANTRA
## BAB 06: HYDRODYNAMIC MODEL
**Dokumen Referensi:** MEM-MANTRA-06-HYDROD  
**Klasifikasi:** Master Engineering Model / Hidrodinamika 6-DOF  
**Status Validasi:** Benchmark Validasi Chu-Jou Wu (Flinders 2018) & Model Gazebo Workspace  
**Tanggal Rilis:** 12 November 2026  

---

## 6.1 Tiga Pilar Gaya Hidrodinamika Air Laut

Saat wahana bergerak di dalam perairan Pantai Sadeng, air laut memberikan tiga gaya reaksi dinamis terhadap lambung wahana:
1. **Massa Tambah Hidrodinamika (*Hydrodynamic Added Mass*, $M_A$):** Inersia fluida di sekitar wahana yang ikut terseret dan dipercepat saat robot berakselerasi.
2. **Gaya Hambat Redaman Fluida (*Hydrodynamic Damping*, $D(\nu)\nu$):** Gesekan viskositas permukaan laminer (*Linear Drag*) dan turbulensi pusaran ombak (*Quadratic Drag*).
3. **Gaya Coriolis dan Sentripetal Hidrodinamika ($C_A(\nu)\nu$):** Gaya semu akibat perputaran kerangka acuan bodi relatif terhadap air.

---

## 6.2 Matriks Massa Tambah (*Added Mass Matrix*, $M_A$)

Berdasarkan teori fluida potensial dan hasil pengujian osilasi PMM (*Planar Motion Mechanism*) tesis Chu-Jou Wu (2018, Tabel 5.2):

$$M_A = -\begin{bmatrix}
X_{\dot{u}} & X_{\dot{v}} & X_{\dot{w}} & X_{\dot{p}} & X_{\dot{q}} & X_{\dot{r}} \\
Y_{\dot{u}} & Y_{\dot{v}} & Y_{\dot{w}} & Y_{\dot{p}} & Y_{\dot{q}} & Y_{\dot{r}} \\
Z_{\dot{u}} & Z_{\dot{w}} & Z_{\dot{w}} & Z_{\dot{p}} & Z_{\dot{q}} & Z_{\dot{r}} \\
K_{\dot{u}} & K_{\dot{v}} & K_{\dot{w}} & K_{\dot{p}} & K_{\dot{q}} & K_{\dot{r}} \\
M_{\dot{u}} & M_{\dot{v}} & M_{\dot{w}} & M_{\dot{p}} & M_{\dot{q}} & M_{\dot{r}} \\
N_{\dot{u}} & N_{\dot{v}} & N_{\dot{w}} & N_{\dot{p}} & N_{\dot{q}} & N_{\dot{r}}
\end{bmatrix}$$

Untuk wahana berkecepatan rendah ($v < 2.0\text{ m/s}$) dengan tiga bidang simetri kuasi, suku non-diagonal bernilai sangat kecil dibanding suku diagonal utama, sehingga matriks $M_A$ disederhanakan menjadi matriks diagonal:

$$M_A = \text{diag}\left( -X_{\dot{u}}, -Y_{\dot{v}}, -Z_{\dot{w}}, -K_{\dot{p}}, -M_{\dot{q}}, -N_{\dot{r}} \right)$$

### 6.2.1 Nilai Parameter Added Mass Terkalibrasi
* $X_{\dot{u}} = -5.50\text{ kg}$ (Massa air terseret saat maju Surge)
* $Y_{\dot{v}} = -12.70\text{ kg}$ (Massa air terseret saat geser Sway)
* $Z_{\dot{w}} = -14.57\text{ kg}$ (Massa air terseret saat turun Heave — terbesar karena bentuk pelampung datar)
* $K_{\dot{p}} = -0.120\text{ kg}\cdot\text{m}^2$ (Kelembaman rotasi air Roll)
* $M_{\dot{q}} = -0.120\text{ kg}\cdot\text{m}^2$ (Kelembaman rotasi air Pitch)
* $N_{\dot{r}} = -0.120\text{ kg}\cdot\text{m}^2$ (Kelembaman rotasi air Yaw)

$$M_A = \begin{bmatrix}
5.500 & 0 & 0 & 0 & 0 & 0 \\
0 & 12.700 & 0 & 0 & 0 & 0 \\
0 & 0 & 14.570 & 0 & 0 & 0 \\
0 & 0 & 0 & 0.120 & 0 & 0 \\
0 & 0 & 0 & 0 & 0.120 & 0 \\
0 & 0 & 0 & 0 & 0 & 0.120
\end{bmatrix}$$

### 6.2.2 Matriks Inersia Total Wahana ($M = M_{RB} + M_A$)
Gabungan inersia padat dan air:
$$M = M_{RB} + M_A$$

$$M = \begin{bmatrix}
11.5 + 5.5 & 0 & 0 & 0 & 0.23 & 0 \\
0 & 11.5 + 12.7 & 0 & -0.23 & 0 & 0 \\
0 & 0 & 11.5 + 14.57 & 0 & 0 & 0 \\
0 & -0.23 & 0 & 0.16 + 0.12 & 0 & 0 \\
0.23 & 0 & 0 & 0 & 0.16 + 0.12 & 0 \\
0 & 0 & 0 & 0 & 0 & 0.16 + 0.12
\end{bmatrix}$$

$$\mathbf{M = \begin{bmatrix}
17.000 & 0.000 & 0.000 & 0.000 & 0.230 & 0.000 \\
0.000 & 24.200 & 0.000 & -0.230 & 0.000 & 0.000 \\
0.000 & 0.000 & \mathbf{26.070} & 0.000 & 0.000 & 0.000 \\
0.000 & -0.230 & 0.000 & 0.280 & 0.000 & 0.000 \\
0.230 & 0.000 & 0.000 & 0.000 & 0.280 & 0.000 \\
0.000 & 0.000 & 0.000 & 0.000 & 0.000 & 0.280
\end{bmatrix}}$$

> [!IMPORTANT]
> Perhatikan elemen baris ke-3 kolom ke-3: **$m_{33} = 26.070\text{ kg}$**!  
> Inilah asal mula angka massa vertikal yang menjadi dasar perhitungan seluruh kurva dinamika Heave, respon step, dan frekuensi potong Bode pada simulasi workspace Anda!

---

## 6.3 Matriks Redaman Hidrodinamika ($D(\nu)$)

Total gaya hambat fluida merupakan penjumlahan suku linier viskositas lapisan batas (*boundary layer skin friction*) dan suku kuadratik pelepasan pusaran aliran (*vortex shedding form drag*):

$$D(\nu) = D_L + D_{NL}(\nu)$$

$$D_L = \text{diag}\left( X_u, Y_v, Z_w, K_p, M_q, N_r \right)$$
$$D_{NL}(\nu) = \text{diag}\left( X_{u|u|}|u|, Y_{v|v|}|v|, Z_{w|w|}|w|, K_{p|p|}|p|, M_{q|q|}|q|, N_{r|r|}|r| \right)$$

### 6.3.1 Koefisien Numerik Terkalibrasi (Tesis Wu 2018, Tabel 5.3)
| Sumbu Gerak | Suku Linier $D_L$ | Satuan Linier | Suku Kuadratik $D_{NL}$ | Satuan Kuadratik | Karakteristik Redaman |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Surge ($u$)** | **$4.03$** | $\text{Ns/m}$ | **$18.18$** | $\text{Ns}^2/\text{m}^2$ | Paling ramping (area depan sempit) |
| **Sway ($v$)** | **$6.22$** | $\text{Ns/m}$ | **$21.66$** | $\text{Ns}^2/\text{m}^2$ | Terhambat tabung samping & fairing |
| **Heave ($w$)** | **$5.18$** | $\text{Ns/m}$ | **$36.99$** | $\text{Ns}^2/\text{m}^2$ | Sangat besar saat gerak turun/naik cepat |
| **Roll ($p$)** | **$0.07$** | $\text{Nms/rad}$ | **$1.55$** | $\text{Nms}^2/\text{rad}^2$ | Teredam oleh guard pendorong |
| **Pitch ($q$)** | **$0.07$** | $\text{Nms/rad}$ | **$1.55$** | $\text{Nms}^2/\text{rad}^2$ | Teredam oleh lengan pelampung panjang |
| **Yaw ($r$)** | **$0.07$** | $\text{Nms/rad}$ | **$1.55$** | $\text{Nms}^2/\text{rad}^2$ | Teredam oleh jarak motor horizontal |

---

## 6.4 Matriks Coriolis dan Sentripetal ($C(\nu) = C_{RB}(\nu) + C_A(\nu)$)

Saat robot bermanuver belok (*yawing*) sambil melaju maju (*surging*), timbul gaya semu Coriolis.

### 6.4.1 Matriks Coriolis Benda Tegar $C_{RB}(\nu)$
$$C_{RB}(\nu) = \begin{bmatrix}
0 & 0 & 0 & m(y_G q + z_G r) & -m(x_G q - w) & -m(x_G r + v) \\
0 & 0 & 0 & -m(y_G p + w) & m(z_G r + x_G p) & -m(y_G r - u) \\
0 & 0 & 0 & -m(z_G p - v) & -m(z_G q + u) & m(x_G p + y_G q) \\
-m(y_G q + z_G r) & m(y_G p + w) & m(z_G p - v) & 0 & -I_{yz}q - I_{xz}p + I_{zz}r & I_{yz}r + I_{xy}p - I_{yy}q \\
m(x_G q - w) & -m(z_G r + x_G p) & m(z_G q + u) & I_{yz}q + I_{xz}p - I_{zz}r & 0 & -I_{xz}r - I_{xy}q + I_{xx}p \\
m(x_G r + v) & m(y_G r - u) & -m(x_G p + y_G q) & -I_{yz}r - I_{xy}p + I_{yy}q & I_{xz}r + I_{xy}q - I_{xx}p & 0
\end{bmatrix}$$

Substitusikan $x_G = 0, y_G = 0, z_G = 0.02, I_{xx} = I_{yy} = I_{zz} = 0.16$:
$$C_{RB}(\nu) = \begin{bmatrix}
0 & 0 & 0 & 0.23 r & m w & -m v \\
0 & 0 & 0 & -m w & 0.23 r & m u \\
0 & 0 & 0 & -0.23 p + m v & -0.23 q - m u & 0 \\
-0.23 r & m w & 0.23 p - m v & 0 & 0.16 r & -0.16 q \\
-m w & -0.23 r & 0.23 q + m u & -0.16 r & 0 & 0.16 p \\
m v & -m u & 0 & 0.16 q & -0.16 p & 0
\end{bmatrix}$$

### 6.4.2 Matriks Coriolis Added Mass $C_A(\nu)$
$$C_A(\nu) = \begin{bmatrix}
0 & 0 & 0 & 0 & -Z_{\dot{w}} w & Y_{\dot{v}} v \\
0 & 0 & 0 & Z_{\dot{w}} w & 0 & -X_{\dot{u}} u \\
0 & 0 & 0 & -Y_{\dot{v}} v & X_{\dot{u}} u & 0 \\
0 & -Z_{\dot{w}} w & Y_{\dot{v}} v & 0 & -N_{\dot{r}} r & M_{\dot{q}} q \\
Z_{\dot{w}} w & 0 & -X_{\dot{u}} u & N_{\dot{r}} r & 0 & -K_{\dot{p}} p \\
-Y_{\dot{v}} v & X_{\dot{u}} u & 0 & -M_{\dot{q}} q & K_{\dot{p}} p & 0
\end{bmatrix}$$

Substitusikan nilai added mass:
$$C_A(\nu) = \begin{bmatrix}
0 & 0 & 0 & 0 & 14.57 w & -12.70 v \\
0 & 0 & 0 & -14.57 w & 0 & 5.50 u \\
0 & 0 & 0 & 12.70 v & -5.50 u & 0 \\
0 & 14.57 w & -12.70 v & 0 & 0.12 r & -0.12 q \\
-14.57 w & 0 & 5.50 u & -0.12 r & 0 & 0.12 p \\
12.70 v & -5.50 u & 0 & 0.12 q & -0.12 p & 0
\end{bmatrix}$$

**Sifat Matematika Kunci:**
Matriks Coriolis total selalu bersifat *skew-symmetric* ($C(\nu) = -C^T(\nu)$), sehingga tidak pernah menyerap maupun menambah energi kinetik ke dalam sistem:
$$\nu^T C(\nu) \nu = 0$$

---

## 6.5 Master Parameter Register: Bab 06

| No | Parameter Hidrodinamika | Simbol | Nilai Benchmark | Nilai Workspace Simulasi | Satuan | Sumber Perolehan | Status |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| 1 | Added Mass Surge | $-X_{\dot{u}}$ | $5.500$ | $5.500$ | $\text{kg}$ | Uji PMM (Wu 2018) | Terverifikasi |
| 2 | Added Mass Sway | $-Y_{\dot{v}}$ | $12.700$ | $12.700$ | $\text{kg}$ | Uji PMM (Wu 2018) | Terverifikasi |
| 3 | Added Mass Heave | $-Z_{\dot{w}}$ | $14.570$ | $14.570$ | $\text{kg}$ | Uji PMM (Wu 2018) | Terverifikasi |
| 4 | Added Mass Roll | $-K_{\dot{p}}$ | $0.120$ | $0.120$ | $\text{kg}\cdot\text{m}^2$ | Uji PMM (Wu 2018) | Terverifikasi |
| 5 | Added Mass Pitch | $-M_{\dot{q}}$ | $0.120$ | $0.120$ | $\text{kg}\cdot\text{m}^2$ | Uji PMM (Wu 2018) | Terverifikasi |
| 6 | Added Mass Yaw | $-N_{\dot{r}}$ | $0.120$ | $0.120$ | $\text{kg}\cdot\text{m}^2$ | Uji PMM (Wu 2018) | Terverifikasi |
| 7 | Total Inersia Heave $m_{33}$ | $m - Z_{\dot{w}}$ | $26.070$ | $26.070$ | $\text{kg}$ | $11.5 + 14.57$ | Baku |
| 8 | Redaman Linier Surge | $X_u$ | $4.030$ | $4.030$ | $\text{Ns/m}$ | Towing Tank (Wu 2018) | Terverifikasi |
| 9 | Redaman Linier Sway | $Y_v$ | $6.220$ | $6.220$ | $\text{Ns/m}$ | Towing Tank (Wu 2018) | Terverifikasi |
| 10 | Redaman Linier Heave | $Z_w$ | $5.180$ | $5.180$ | $\text{Ns/m}$ | Towing Tank (Wu 2018) | Terverifikasi |
| 11 | Redaman Kuadratik Surge | $X_{u\|u\|}$ | $18.180$ | $18.180$ | $\text{Ns}^2/\text{m}^2$ | Towing Tank (Wu 2018) | Terverifikasi |
| 12 | Redaman Kuadratik Sway | $Y_{v\|v\|}$ | $21.660$ | $21.660$ | $\text{Ns}^2/\text{m}^2$ | Towing Tank (Wu 2018) | Terverifikasi |
| 13 | Redaman Kuadratik Heave | $Z_{w\|w\|}$ | $36.990$ | $36.990$ | $\text{Ns}^2/\text{m}^2$ | Towing Tank (Wu 2018) | Terverifikasi |
