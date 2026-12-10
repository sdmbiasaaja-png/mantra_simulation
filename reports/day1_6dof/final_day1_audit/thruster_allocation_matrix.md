# AUDIT TEKNIS DAN DERIVASI MATEMATIS SISTEM PROPULSI 8-THRUSTER BLUEROV2 HEAVY

**Dokumen**: MANTRA-ROV-AUDIT-2026-001-THRUSTERS  
**Subjek**: Konfigurasi Geometri, Matriks Alokasi $T_{6 \times 8}$, Dekomposisi SVD, Pseudo-Inverse, dan Pemetaan PWM ArduSub  
**Model Sumber**: `src/bluerov2_gz/models/bluerov2_heavy/model.sdf`  
**Standar Acuan**: Thor I. Fossen (1994, 2011, 2021), *Handbook of Marine Craft Hydrodynamics and Motion Control*  

---

## 1. Konfigurasi Geometri Fisik 8-Thruster

BlueROV2 Heavy menggunakan konfigurasi 8-thruster (T200 Brushless Thruster) yang terbagi menjadi dua subsistem independen:
1. **Subsistem Horizontal Vectored (Thruster 1–4)**: Ditempatkan pada bidang horizontal ($z = 0.0\text{ m}$), membentuk sudut azimut $\pm 45^\circ$ terhadap sumbu longitudinal ROV. Subsistem ini menghasilkan gaya translasi bidang horizontal (*Surge*, *Sway*) dan momen putar *Yaw*.
2. **Subsistem Vertikal (Thruster 5–8)**: Ditempatkan di empat sudut sasis pada ketinggian $z = +0.064\text{ m}$ (FLU), berorientasi vertikal tegak lurus ke bawah. Subsistem ini menghasilkan gaya translasi *Heave* serta momen penstabil/pemiring *Roll* dan *Pitch*.

### Tabel Parameter Geometri Thruster (Sumber: `model.sdf`)

| Thruster ID | Joint Name | Frame | Posisi $r = [x, y, z]^T$ (m) | Orientasi Euler $[\phi, \theta, \psi]$ (rad) | Axis Joint $[\hat{a}_x, \hat{a}_y, \hat{a}_z]$ | $C_T$ | Diam (m) | Peran Fungsional |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---|
| **T1** | `thruster1_joint` | FLU | $[+0.140, -0.092, 0.000]$ | $[-1.571, +1.571, -0.785]$ | $[0, 0, -1]$ | $+0.020$ | $0.10$ | Front-Right Horizontal (CW) |
| **T2** | `thruster2_joint` | FLU | $[+0.140, +0.092, 0.000]$ | $[-1.571, +1.571, -2.356]$ | $[0, 0, -1]$ | $+0.020$ | $0.10$ | Front-Left Horizontal (CW) |
| **T3** | `thruster3_joint` | FLU | $[-0.140, -0.092, 0.000]$ | $[-1.571, +1.571, +0.785]$ | $[0, 0, -1]$ | $-0.020$ | $0.10$ | Aft-Right Horizontal (CCW) |
| **T4** | `thruster4_joint` | FLU | $[-0.140, +0.092, 0.000]$ | $[-1.571, +1.571, +2.356]$ | $[0, 0, -1]$ | $-0.020$ | $0.10$ | Aft-Left Horizontal (CCW) |
| **T5** | `thruster5_joint` | FLU | $[+0.118, -0.215, +0.064]$ | $[0.000, 0.000, 0.000]$ | $[0, 0, -1]$ | $+0.020$ | $0.10$ | Front-Right Vertical (CW) |
| **T6** | `thruster6_joint` | FLU | $[+0.118, +0.215, +0.064]$ | $[0.000, 0.000, 0.000]$ | $[0, 0, -1]$ | $-0.020$ | $0.10$ | Front-Left Vertical (CCW) |
| **T7** | `thruster7_joint` | FLU | $[-0.118, -0.215, +0.064]$ | $[0.000, 0.000, 0.000]$ | $[0, 0, -1]$ | $-0.020$ | $0.10$ | Aft-Right Vertical (CCW) |
| **T8** | `thruster8_joint` | FLU | $[-0.118, +0.215, +0.064]$ | $[0.000, 0.000, 0.000]$ | $[0, 0, -1]$ | $+0.020$ | $0.10$ | Aft-Left Vertical (CW) |

---

## 2. Derivasi Vektor Arah Gaya dan Lengan Momen

Gaya dorong per thruster dinyatakan sebagai:
$$\mathbf{f}_i = f_i \hat{\mathbf{u}}_i$$

di mana $f_i$ adalah magnitudo gaya dorong (Newton), dan $\hat{\mathbf{u}}_i \in \mathbb{R}^3$ adalah vektor satuan arah dorong pada kerangka bodi wahana:
$$\hat{\mathbf{u}}_i = \mathbf{R}_i \hat{\mathbf{a}}_i$$
dengan $\mathbf{R}_i = \mathbf{R}_z(\psi_i) \mathbf{R}_y(\theta_i) \mathbf{R}_x(\phi_i)$ adalah matriks rotasi link thruster terhadap `base_link`, dan $\hat{\mathbf{a}}_i = [0, 0, -1]^T$ adalah vektor sumbu putar joint.

Lengan momen terhadap pusat koordinat `base_link` adalah:
$$\boldsymbol{\tau}_i = \mathbf{r}_i \times \hat{\mathbf{u}}_i$$

Sehingga kolom ke-$i$ dari matriks alokasi $\mathbf{T}$ adalah:
$$\mathbf{t}_i = \begin{bmatrix} \hat{\mathbf{u}}_i \\ \mathbf{r}_i \times \hat{\mathbf{u}}_i \end{bmatrix} \in \mathbb{R}^6$$

---

## 3. Matriks Alokasi Gaya $\mathbf{T}_{6 \times 8}$

### A. Dalam Kerangka Gazebo Body FLU (Forward-Left-Up)
$$\boldsymbol{\tau}_{FLU} = \mathbf{T}_{FLU} \mathbf{f}$$

$$\mathbf{T}_{FLU} = \begin{bmatrix}
-0.7067 & -0.7074 & +0.7070 & +0.7071 &  0.0000 &  0.0000 &  0.0000 &  0.0000 \\
-0.7075 & +0.7068 & -0.7072 & +0.7071 &  0.0000 &  0.0000 &  0.0000 &  0.0000 \\
 0.0000 &  0.0000 &  0.0000 &  0.0000 & -1.0000 & -1.0000 & -1.0000 & -1.0000 \\
 0.0000 &  0.0000 &  0.0000 &  0.0000 & +0.2150 & -0.2150 & +0.2150 & -0.2150 \\
 0.0000 &  0.0000 &  0.0000 &  0.0000 & +0.1180 & +0.1180 & -0.1180 & -0.1180 \\
-0.1641 & +0.1640 & +0.1641 & -0.1640 &  0.0000 &  0.0000 &  0.0000 &  0.0000
\end{bmatrix}$$

### B. Dalam Kerangka Fossen / ArduSub FRD (Forward-Right-Down)
Transformasi dari FLU ke FRD dilakukan melalui matriks diagonal paritas:
$$\mathbf{R}_{FLU \to FRD} = \operatorname{diag}(+1, -1, -1, +1, -1, -1)$$
$$\mathbf{T}_{FRD} = \mathbf{R}_{FLU \to FRD} \mathbf{T}_{FLU}$$

$$\mathbf{T}_{FRD} = \begin{bmatrix}
-0.7067 & -0.7074 & +0.7070 & +0.7071 &  0.0000 &  0.0000 &  0.0000 &  0.0000 \\
+0.7075 & -0.7068 & +0.7072 & -0.7071 &  0.0000 &  0.0000 &  0.0000 &  0.0000 \\
 0.0000 &  0.0000 &  0.0000 &  0.0000 & +1.0000 & +1.0000 & +1.0000 & +1.0000 \\
 0.0000 &  0.0000 &  0.0000 &  0.0000 & +0.2150 & -0.2150 & +0.2150 & -0.2150 \\
 0.0000 &  0.0000 &  0.0000 &  0.0000 & -0.1180 & -0.1180 & +0.1180 & +0.1180 \\
+0.1641 & -0.1640 & -0.1641 & +0.1640 &  0.0000 &  0.0000 &  0.0000 &  0.0000
\end{bmatrix}$$

---

## 4. Karakteristik Struktural dan Bukti Dekopling

Bentuk analitis matriks $\mathbf{T}_{FRD}$ membuktikan sifat **Block-Diagonal Decoupling** sempurna:
$$\mathbf{T} = \begin{bmatrix} \mathbf{T}_H & \mathbf{0}_{3 \times 4} \\ \mathbf{0}_{3 \times 4} & \mathbf{T}_V \end{bmatrix}$$

di mana:
1. **Blok Horizontal** $\mathbf{T}_H \in \mathbb{R}^{3 \times 4}$ mengontrol $(X, Y, N)$ (*Surge, Sway, Yaw*) murni menggunakan Thruster 1–4:
   $$\mathbf{T}_H = \begin{bmatrix}
   -\frac{\sqrt{2}}{2} & -\frac{\sqrt{2}}{2} & +\frac{\sqrt{2}}{2} & +\frac{\sqrt{2}}{2} \\
   +\frac{\sqrt{2}}{2} & -\frac{\sqrt{2}}{2} & +\frac{\sqrt{2}}{2} & -\frac{\sqrt{2}}{2} \\
   +0.1641 & -0.1640 & -0.1641 & +0.1640
   \end{bmatrix}$$
   $\operatorname{rank}(\mathbf{T}_H) = 3$.

2. **Blok Vertikal** $\mathbf{T}_V \in \mathbb{R}^{3 \times 4}$ mengontrol $(Z, K, M)$ (*Heave, Roll, Pitch*) murni menggunakan Thruster 5–8:
   $$\mathbf{T}_V = \begin{bmatrix}
   +1.0000 & +1.0000 & +1.0000 & +1.0000 \\
   +0.2150 & -0.2150 & +0.2150 & -0.2150 \\
   -0.1180 & -0.1180 & +0.1180 & +0.1180
   \end{bmatrix}$$
   $\operatorname{rank}(\mathbf{T}_V) = 3$.

3. **Blok Kopling Silang**:
   $$\mathbf{T}_{HV} = \mathbf{0}_{3 \times 4}, \quad \mathbf{T}_{VH} = \mathbf{0}_{3 \times 4}$$
   Artinya, manuver horizontal (maju/belok) sama sekali tidak menginduksi momen guling (*roll*), angguk (*pitch*), atau gaya apung (*heave*), dan sebaliknya manuver vertikal tidak membelokkan atau mendorong ROV secara horizontal.

---

## 5. Analisis Nilai Singular (SVD) dan Pengkondisian Matriks

Dekomposisi nilai singular dari $\mathbf{T}_{FRD}$:
$$\mathbf{T} = \mathbf{U} \boldsymbol{\Sigma} \mathbf{V}^T$$

Nilai singular dihitung secara analitis dan numerik:
$$\sigma_1 = 2.0000 \quad (\text{Heave force capacity})$$
$$\sigma_2 = 1.4144 \quad (\text{Surge force capacity})$$
$$\sigma_3 = 1.4141 \quad (\text{Sway force capacity})$$
$$\sigma_4 = 0.4300 \quad (\text{Roll moment capacity } = 2 \times 0.215)$$
$$\sigma_5 = 0.3281 \quad (\text{Yaw moment capacity } = 2 \times 0.164)$$
$$\sigma_6 = 0.2360 \quad (\text{Pitch moment capacity } = 2 \times 0.118)$$

### Parameter Matriks:
- **Rank Matriks**: $\operatorname{rank}(\mathbf{T}) = 6$ (Full row rank $\implies$ *Fully Actuated 6-DOF System*).
- **Bilangan Kondisi (Condition Number)**:
  $$\kappa(\mathbf{T}) = \frac{\sigma_{\max}}{\sigma_{\min}} = \frac{2.0000}{0.2360} = 8.4746$$
  Nilai $\kappa < 10$ menandakan matriks alokasi **well-conditioned** dan memiliki sensitivitas numerik yang sangat rendah terhadap galat inversi kendali.

---

## 6. Moore-Penrose Pseudo-Inverse $\mathbf{T}^\dagger$

Solusi kuadrat terkecil untuk meminimalkan norma energi dorong $\|\mathbf{f}\|_2$:
$$\mathbf{f}^* = \mathbf{T}^\dagger \boldsymbol{\tau} = \mathbf{T}^T (\mathbf{T} \mathbf{T}^T)^{-1} \boldsymbol{\tau}$$

Nilai matriks pseudo-inverse $\mathbf{T}_{FRD}^\dagger \in \mathbb{R}^{8 \times 6}$:
$$\mathbf{T}_{FRD}^\dagger = \begin{bmatrix}
-0.3534 & +0.3537 &  0.0000 &  0.0000 &  0.0000 & +1.5244 \\
-0.3538 & -0.3534 &  0.0000 &  0.0000 &  0.0000 & -1.5235 \\
+0.3535 & +0.3536 &  0.0000 &  0.0000 &  0.0000 & -1.5244 \\
+0.3536 & -0.3535 &  0.0000 &  0.0000 &  0.0000 & +1.5235 \\
 0.0000 &  0.0000 & +0.2500 & +1.1628 & -2.1186 &  0.0000 \\
 0.0000 &  0.0000 & +0.2500 & -1.1628 & -2.1186 &  0.0000 \\
 0.0000 &  0.0000 & +0.2500 & +1.1628 & +2.1186 &  0.0000 \\
 0.0000 &  0.0000 & +0.2500 & -1.1628 & +2.1186 &  0.0000
\end{bmatrix}$$

### Ruang Nol (Null-Space Analysis)
Karena $\mathbf{T} \in \mathbb{R}^{6 \times 8}$, dimensi ruang nol adalah $8 - 6 = 2$:
$$\operatorname{null}(\mathbf{T}) = \operatorname{span}\{\mathbf{v}_7, \mathbf{v}_8\}$$
Vektor basis ruang nol merepresentasikan mode "internal co-contraction":
1. $\mathbf{n}_H = [1, -1, -1, 1, 0, 0, 0, 0]^T$ (Thruster horizontal saling berlawanan arah, menghasilkan resultan gaya dan torsi nol).
2. $\mathbf{n}_V = [0, 0, 0, 0, 1, -1, -1, 1]^T$ (Thruster vertikal berlawanan diagonal, menghasilkan resultan gaya dan torsi nol).
Mode ruang nol ini dapat digunakan untuk optimasi anti-backlash atau pencegahan kavitasi thruster tanpa memengaruhi gerak kendaraan.

---

## 7. Pemetaan Sinyal PWM ArduSub ke Perintah Dorong Gazebo

Pada berkas `model.sdf` blok plugin `ArduPilotPlugin`:
```xml
<control channel="i">
  <jointName>thruster{i+1}_joint</jointName>
  <servo_min>1100</servo_min>
  <servo_max>1900</servo_max>
  <type>COMMAND</type>
  <cmd_topic>/model/bluerov2_heavy/joint/thruster{i+1}_joint/cmd_thrust</cmd_topic>
  <offset>-0.5</offset>
  <multiplier>250</multiplier>
</control>
```

Rumus konversi linier:
$$\text{norm} = \frac{\text{PWM}_i - \text{servo\_min}}{\text{servo\_max} - \text{servo\_min}} = \frac{\text{PWM}_i - 1100}{800}$$
$$\text{cmd}_i = \text{multiplier} \times (\text{norm} + \text{offset}) = 250 \times \left( \frac{\text{PWM}_i - 1100}{800} - 0.5 \right)$$

Evaluasi titik kendali:
- **PWM = 1100 $\mu$s (Max Reverse)**: $\text{norm} = 0.0 \implies \text{cmd} = 250 \times (-0.5) = -125.0\text{ N}$.
- **PWM = 1500 $\mu$s (Neutral/Stop)**: $\text{norm} = 0.5 \implies \text{cmd} = 250 \times (0.0) = 0.0\text{ N}$.
- **PWM = 1900 $\mu$s (Max Forward)**: $\text{norm} = 1.0 \implies \text{cmd} = 250 \times (+0.5) = +125.0\text{ N}$.

Catatan teknis: Thruster T200 fisik memiliki batas saturasi hidrodinamis nyata sekitar $+51.5\text{ N}$ (maju) dan $-40.2\text{ N}$ (mundur) pada tegangan 16 V. Skala $\pm 125\text{ N}$ pada plugin merupakan batas linierisasi virtual simulator sebelum saturasi diterapkan oleh pengendali tingkat tinggi.

