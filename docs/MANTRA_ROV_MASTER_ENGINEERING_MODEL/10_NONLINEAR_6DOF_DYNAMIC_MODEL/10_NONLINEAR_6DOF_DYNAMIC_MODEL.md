# MASTER ENGINEERING MODEL: ROV MANTRA
## BAB 10: NONLINEAR 6-DOF DYNAMIC MODEL
**Dokumen Referensi:** MEM-MANTRA-10-DYNAM  
**Klasifikasi:** Master Engineering Model / Dinamika Non-Linier Fossen 6-DOF  
**Status Validasi:** SNAME Standard, Fossen (2011) & Model Workspace MANTRA  
**Tanggal Rilis:** 12 November 2026  

---

## 10.1 Persamaan Gerak Umum Fossen (Vectorial Equation of Motion)

Dinamika gerak 6 derajat kebebasan wahana bawah air MANTRA ROV dimodelkan menggunakan formulasi mekanika non-linier terpadu **Thor I. Fossen (1994, 2011)**:

$$\mathbf{M \dot{\nu} + C(\nu)\nu + D(\nu)\nu + g(\eta) = \tau + \tau_{dist}}$$

$$\mathbf{\dot{\eta} = J(\eta) \nu}$$

Di mana setiap suku memiliki representasi fisik yang jelas:
1. $\mathbf{M \dot{\nu}}$: Gaya dan momen inersia total percepatan (Benda tegar $M_{RB}$ + Massa tambah fluida $M_A$).
2. $\mathbf{C(\nu)\nu}$: Gaya dan momen semu Coriolis dan sentripetal (Benda tegar $C_{RB}(\nu)$ + Fluida $C_A(\nu)$).
3. $\mathbf{D(\nu)\nu}$: Gaya dan momen hambat redaman hidrodinamika (Linier $D_L\nu$ + Kuadratik $D_{NL}|\nu|\nu$).
4. $\mathbf{g(\eta)}$: Gaya dan momen pemulih hidrostatik (Gravitasi $W$ dan Gaya apung Archimedes $B$).
5. $\mathbf{\tau}$: Gaya dorong resultan yang dihasilkan oleh 8 motor pendorong ($\tau = T \cdot u$).
6. $\mathbf{\tau_{dist}}$: Gaya gangguan luar (arus laut Sadeng dan hantaman ombak impulsif).
7. $\mathbf{J(\eta)}$: Matriks transformasi Jacobian kinematika (menghubungkan kecepatan bodi $\nu$ ke laju posisi bumi $\dot{\eta}$).

---

## 10.2 Penurunan Persamaan Percepatan Analitis ($\dot{\nu}$)

Untuk menghitung pergerakan robot pada setiap siklus waktu integrasi numerik ($dt = 0.01\text{ s}$ atau $100\text{ Hz}$ di Gazebo/ArduSub), persamaan di atas diselesaikan untuk vektor percepatan $\dot{\nu} = [\dot{u}, \dot{v}, \dot{w}, \dot{p}, \dot{q}, \dot{r}]^T$:

$$\mathbf{\dot{\nu} = M^{-1} \Big[ \tau + \tau_{dist} - C(\nu)\nu - D(\nu)\nu - g(\eta) \Big]}$$

### 10.2.1 Invers Matriks Inersia Total ($M^{-1}$)
Dari Bab 06, matriks inersia total $M$ memiliki nilai:
$$M = \begin{bmatrix}
17.000 & 0 & 0 & 0 & 0.230 & 0 \\
0 & 24.200 & 0 & -0.230 & 0 & 0 \\
0 & 0 & 26.070 & 0 & 0 & 0 \\
0 & -0.230 & 0 & 0.280 & 0 & 0 \\
0.230 & 0 & 0 & 0 & 0.280 & 0 \\
0 & 0 & 0 & 0 & 0 & 0.280
\end{bmatrix}$$

Invers matriks $M^{-1}$ dihitung secara analitis:
$$M^{-1} = \begin{bmatrix}
0.05948 & 0.00000 & 0.00000 & 0.00000 & -0.04886 & 0.00000 \\
0.00000 & 0.04165 & 0.00000 & 0.03421 & 0.00000 & 0.00000 \\
0.00000 & 0.00000 & \mathbf{0.03836} & 0.00000 & 0.00000 & 0.00000 \\
0.00000 & 0.03421 & 0.00000 & 3.60000 & 0.00000 & 0.00000 \\
-0.04886 & 0.00000 & 0.00000 & 0.00000 & 3.60000 & 0.00000 \\
0.00000 & 0.00000 & 0.00000 & 0.00000 & 0.00000 & 3.57143
\end{bmatrix}$$

---

## 10.3 Studi Kasus Perhitungan Numerik Langkah demi Langkah (Sesuai Modul Teknis)

Untuk membuktikan pemahaman matematis utuh saat presentasi, berikut adalah contoh perhitungan numerik eksak satu langkah waktu integrasi:

### Kondisi Awal Wahana:
* Sudut kemiringan: $\phi = +10^\circ$ ($0.1745\text{ rad}$), $\theta = +5^\circ$ ($0.0873\text{ rad}$), $\psi = 0^\circ$.
* Kecepatan bodi: $\nu = [0.40\text{ m/s}, 0.10\text{ m/s}, 0.05\text{ m/s}, 0.02\text{ rad/s}, -0.01\text{ rad/s}, 0.15\text{ rad/s}]^T$.
* Perintah gaya dorong thruster: $\tau = [10.0\text{ N}, 4.0\text{ N}, -12.0\text{ N}, 0.40\text{ Nm}, -0.30\text{ Nm}, 0.80\text{ Nm}]^T$.

---

### Langkah 1: Hitung Gaya Pemulih Hidrostatik $g(\eta)$
* $(W - B) = 112.815 - 114.815 = -2.000\text{ N}$
* $z_G W = 2.2563\text{ Nm}$
* $g_1 = -2.000 \times \sin(5^\circ) = -2.000 \times 0.08716 = \mathbf{-0.1743\text{ N}}$
* $g_2 = 2.000 \times \cos(5^\circ)\sin(10^\circ) = 2.000 \times 0.9962 \times 0.1736 = \mathbf{+0.3460\text{ N}}$
* $g_3 = 2.000 \times \cos(5^\circ)\cos(10^\circ) = 2.000 \times 0.9962 \times 0.9848 = \mathbf{+1.9622\text{ N}}$
* $g_4 = 2.2563 \times \cos(5^\circ)\sin(10^\circ) = 2.2563 \times 0.9962 \times 0.1736 = \mathbf{+0.3904\text{ Nm}}$
* $g_5 = 2.2563 \times \sin(5^\circ) = 2.2563 \times 0.08716 = \mathbf{+0.1966\text{ Nm}}$
* $g_6 = \mathbf{0.0000\text{ Nm}}$

$$g(\eta) = [-0.1743\text{ N}, +0.3460\text{ N}, +1.9622\text{ N}, +0.3904\text{ Nm}, +0.1966\text{ Nm}, 0.0000\text{ Nm}]^T$$

---

### Langkah 2: Hitung Gaya Hambat Redaman $D(\nu)\nu$
Gunakan rumus $D_i(\nu_i)\nu_i = D_{L,i} \nu_i + D_{NL,i} |\nu_i| \nu_i$:
* $D_1 = 4.03(0.40) + 18.18(0.40)^2 = 1.612 + 2.909 = \mathbf{4.521\text{ N}}$
* $D_2 = 6.22(0.10) + 21.66(0.10)^2 = 0.622 + 0.217 = \mathbf{0.839\text{ N}}$
* $D_3 = 5.18(0.05) + 36.99(0.05)^2 = 0.259 + 0.092 = \mathbf{0.351\text{ N}}$
* $D_4 = 0.07(0.02) + 1.55(0.02)^2 = 0.0014 + 0.0006 = \mathbf{0.002\text{ Nm}}$
* $D_5 = 0.07(-0.01) - 1.55(-0.01)^2 = -0.0007 - 0.0002 = \mathbf{-0.0009\text{ Nm}}$
* $D_6 = 0.07(0.15) + 1.55(0.15)^2 = 0.0105 + 0.0349 = \mathbf{0.0454\text{ Nm}}$

$$D(\nu)\nu = [4.521\text{ N}, 0.839\text{ N}, 0.351\text{ N}, 0.002\text{ Nm}, -0.0009\text{ Nm}, 0.0454\text{ Nm}]^T$$

---

### Langkah 3: Hitung Gaya Semu Coriolis $C(\nu)\nu$
Dari matriks $C(\nu)$ di Bab 06, suku translasi utama akibat belok $r = 0.15\text{ rad/s}$:
* Gaya lateral akibat maju: $F_{cor,y} \approx m_{11} u r = 17.0 \times 0.40 \times 0.15 = \mathbf{+1.020\text{ N}}$
* Gaya longitudinal akibat samping: $F_{cor,x} \approx -m_{22} v r = -24.2 \times 0.10 \times 0.15 = \mathbf{-0.363\text{ N}}$

$$C(\nu)\nu \approx [-0.363\text{ N}, +1.020\text{ N}, +0.105\text{ N}, +0.010\text{ Nm}, -0.150\text{ Nm}, +0.250\text{ Nm}]^T$$

---

### Langkah 4: Hitung Vektor Gaya Bersih ($\tau_{net} = \tau - C\nu - D\nu - g$)
* **Sumbu 1 (Surge):** $10.0 - (-0.363) - 4.521 - (-0.1743) = 10.0 + 0.363 - 4.521 + 0.1743 = \mathbf{+6.0163\text{ N}}$
* **Sumbu 2 (Sway):** $4.0 - 1.020 - 0.839 - 0.3460 = \mathbf{+1.7950\text{ N}}$
* **Sumbu 3 (Heave):** $-12.0 - 0.105 - 0.351 - 1.9622 = \mathbf{-14.4182\text{ N}}$
* **Sumbu 4 (Roll):** $0.40 - 0.010 - 0.002 - 0.3904 = \mathbf{-0.0024\text{ Nm}}$
* **Sumbu 5 (Pitch):** $-0.30 - (-0.150) - (-0.0009) - 0.1966 = \mathbf{-0.3457\text{ Nm}}$
* **Sumbu 6 (Yaw):** $0.80 - 0.250 - 0.0454 - 0.0000 = \mathbf{+0.5046\text{ Nm}}$

$$\tau_{net} = [+6.0163\text{ N}, +1.7950\text{ N}, -14.4182\text{ N}, -0.0024\text{ Nm}, -0.3457\text{ Nm}, +0.5046\text{ Nm}]^T$$

---

### Langkah 5: Hitung Percepatan Akhir ($\dot{\nu} = M^{-1} \tau_{net}$)
* Percepatan Maju: $\dot{u} = \frac{6.0163}{17.0} \approx \mathbf{+0.3539\text{ m/s}^2}$
* Percepatan Samping: $\dot{v} = \frac{1.7950}{24.2} \approx \mathbf{+0.0742\text{ m/s}^2}$
* Percepatan Turun: $\dot{w} = \frac{-14.4182}{26.07} \approx \mathbf{-0.5531\text{ m/s}^2}$
* Percepatan Putar Yaw: $\dot{r} = \frac{0.5046}{0.28} \approx \mathbf{+1.8021\text{ rad/s}^2}$

Inilah rantai matematis yang dieksekusi oleh simulator Gazebo 100 kali setiap detik!
