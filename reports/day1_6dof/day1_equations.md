# PENURUNAN MATEMATIS PERSAMAAN GERAK 6-DOF BLUEROV2 HEAVY
**Berdasarkan Formulasi Thor I. Fossen (*Guidance and Control of Ocean Vehicles*)**
**Target Hari 1 (Senin): Penurunan Persamaan, Transformasi Koordinat, dan Formulasi State-Space**

---

## 1. Definisi Kerangka Koordinat & Vektor Keadaan (*State Vectors*)

Sesuai standar konvensi SNAME (1950) dan Thor I. Fossen (1994, 2011), pemodelan 6-DOF ROV menggunakan dua kerangka koordinat utama:
1. **Kerangka Acuan Bumi / Inersial $\{n\}$ (*North-East-Down / NED*):**
   * Sumbu $x_n$ mengarah ke Utara geografis.
   * Sumbu $y_n$ mengarah ke Timur geografis.
   * Sumbu $z_n$ mengarah ke Bawah (menuju pusat bumi / kedalaman laut).
2. **Kerangka Acuan Bodi $\{b\}$ (*Forward-Right-Down / FRD*):**
   * Sumbu $x_b$ membujur ke depan kendaraan (*Forward / Surge*).
   * Sumbu $y_b$ melintang ke kanan kendaraan (*Right / Starboard / Sway*).
   * Sumbu $z_b$ tegak lurus ke bawah kendaraan (*Down / Keel / Heave*).

> [!NOTE]
> **Transformasi dari Gazebo FLU ke Fossen FRD:**
> Gazebo Sim menggunakan kerangka bodi FLU (*Forward-Left-Up*). Hubungan linier antara variabel bodi Gazebo dan Fossen adalah:
> $$u_{\text{FRD}} = u_{\text{FLU}}, \quad v_{\text{FRD}} = -v_{\text{FLU}}, \quad w_{\text{FRD}} = -w_{\text{FLU}}$$
> $$p_{\text{FRD}} = p_{\text{FLU}}, \quad q_{\text{FRD}} = -q_{\text{FLU}}, \quad r_{\text{FRD}} = -r_{\text{FLU}}$$
> Vektor posisi Pusat Gravitasi (CG) di Gazebo adalah $\mathbf{r}_{G,\text{FLU}} = [0, 0, +0.011]^T\text{ m}$.
> Di dalam kerangka FRD Fossen, posisinya menjadi:
> $$\mathbf{r}_G = [x_G, y_G, z_G]^T = [0.0, 0.0, -0.011]^T\text{ m}$$
> Vektor Pusat Apung (CB) di Gazebo adalah $\mathbf{r}_{B,\text{FLU}} = [0, 0, +0.060]^T\text{ m}$.
> Di dalam kerangka FRD Fossen, posisinya menjadi:
> $$\mathbf{r}_B = [x_B, y_B, z_B]^T = [0.0, 0.0, -0.060]^T\text{ m}$$

### Vektor Keadaan 6-DOF
* **Vektor Posisi & Orientasi Bumi:**
  $$\boldsymbol{\eta} = [\boldsymbol{\eta}_1^T, \boldsymbol{\eta}_2^T]^T = [x, y, z, \phi, \theta, \psi]^T \in \mathbb{R}^6$$
  di mana $\boldsymbol{\eta}_1 = [x, y, z]^T$ adalah posisi translasi di $\{n\}$, dan $\boldsymbol{\eta}_2 = [\phi, \theta, \psi]^T$ adalah sudut Euler (Roll, Pitch, Yaw).
* **Vektor Kecepatan Bodi:**
  $$\boldsymbol{\nu} = [\boldsymbol{\nu}_1^T, \boldsymbol{\nu}_2^T]^T = [u, v, w, p, q, r]^T \in \mathbb{R}^6$$
  di mana $\boldsymbol{\nu}_1 = [u, v, w]^T$ adalah kecepatan linier bodi (*surge, sway, heave*), dan $\boldsymbol{\nu}_2 = [p, q, r]^T$ adalah kecepatan sudut bodi (*roll, pitch, yaw rate*).

Bentuk umum persamaan gerak nonlinier 6-DOF Fossen dinyatakan sebagai:
$$\mathbf{M} \dot{\boldsymbol{\nu}} + \mathbf{C}(\boldsymbol{\nu}) \boldsymbol{\nu} + \mathbf{D}(\boldsymbol{\nu}) \boldsymbol{\nu} + \mathbf{g}(\boldsymbol{\eta}) = \boldsymbol{\tau}$$
$$\dot{\boldsymbol{\eta}} = \mathbf{J}(\boldsymbol{\eta}) \boldsymbol{\nu}$$

---

## 2. Penurunan Matriks Massa Benda Kaku ($\mathbf{M}_{RB}$)

Matriks massa benda kaku dihitung terhadap titik acuan asal bodi $\mathcal{O}$ (*geometric origin*), di mana letak Pusat Gravitasi $\mathbf{r}_G = [x_G, y_G, z_G]^T \neq \mathbf{0}$.
Berdasarkan hukum gerak Newton-Euler:
$$\mathbf{M}_{RB} = \begin{bmatrix} m \mathbf{I}_{3\times 3} & -m \mathbf{S}(\mathbf{r}_G) \\ m \mathbf{S}(\mathbf{r}_G) & \mathbf{I}_{\mathcal{O}} \end{bmatrix} \in \mathbb{R}^{6 \times 6}$$

di mana operator perkalian silang matriks *skew-symmetric* $\mathbf{S}(\mathbf{r}_G)$ didefinisikan sebagai:
$$\mathbf{S}(\mathbf{r}_G) = \begin{bmatrix} 0 & -z_G & y_G \\ z_G & 0 & -x_G \\ -y_G & x_G & 0 \end{bmatrix}$$

Untuk BlueROV2 Heavy, karena $x_G = 0$ dan $y_G = 0$:
$$\mathbf{S}(\mathbf{r}_G) = \begin{bmatrix} 0 & -(-0.011) & 0 \\ -0.011 & 0 & 0 \\ 0 & 0 & 0 \end{bmatrix} = \begin{bmatrix} 0 & +0.011 & 0 \\ -0.011 & 0 & 0 \\ 0 & 0 & 0 \end{bmatrix}$$
$$-m \mathbf{S}(\mathbf{r}_G) = \begin{bmatrix} 0 & -m z_G & 0 \\ m z_G & 0 & 0 \\ 0 & 0 & 0 \end{bmatrix} = \begin{bmatrix} 0 & -0.143 & 0 \\ +0.143 & 0 & 0 \\ 0 & 0 & 0 \end{bmatrix}$$

### Teorema Sumbu Sejajar (*Parallel Axis / Huygens-Steiner Theorem*)
Inersia yang didefinisikan pada tag `<inertial><inertia>` di `model.sdf` adalah tensor inersia terhadap **Pusat Gravitasi (CG)**:
$$\mathbf{I}_G = \text{diag}(I_{xx,G}, I_{yy,G}, I_{zz,G}) = \text{diag}(0.26, 0.23, 0.37)\text{ kg m}^2$$
Tensor inersia terhadap titik acuan asal $\mathcal{O}$ diturunkan melalui:
$$\mathbf{I}_{\mathcal{O}} = \mathbf{I}_G + m \left[ (\mathbf{r}_G^T \mathbf{r}_G)\mathbf{I}_{3\times 3} - \mathbf{r}_G \mathbf{r}_G^T \right]$$

Substitusi numerik dengan $r_G^2 = z_G^2 = (-0.011)^2 = 0.000121\text{ m}^2$:
$$I_{xx,\mathcal{O}} = I_{xx,G} + m z_G^2 = 0.26 + 13.0 \times (0.000121) = 0.26 + 0.001573 = 0.261573\text{ kg m}^2$$
$$I_{yy,\mathcal{O}} = I_{yy,G} + m z_G^2 = 0.23 + 13.0 \times (0.000121) = 0.23 + 0.001573 = 0.231573\text{ kg m}^2$$
$$I_{zz,\mathcal{O}} = I_{zz,G} + m (x_G^2 + y_G^2) = 0.37 + 0 = 0.370000\text{ kg m}^2$$
Produk inersia luar diagonal bernilai nol karena simetri bodi ($I_{xy,\mathcal{O}} = I_{xz,\mathcal{O}} = I_{yz,\mathcal{O}} = 0$).

Maka matriks massa benda kaku numerik $\mathbf{M}_{RB}$ adalah:
$$\mathbf{M}_{RB} = \begin{bmatrix} 
13.0 & 0 & 0 & 0 & -0.143 & 0 \\
0 & 13.0 & 0 & 0.143 & 0 & 0 \\
0 & 0 & 13.0 & 0 & 0 & 0 \\
0 & 0.143 & 0 & 0.261573 & 0 & 0 \\
-0.143 & 0 & 0 & 0 & 0.231573 & 0 \\
0 & 0 & 0 & 0 & 0 & 0.370000 
\end{bmatrix}$$

---

## 3. Penurunan Matriks Massa Tambah Hidrodinamika ($\mathbf{M}_A$)

Massa tambah (*added mass*) merepresentasikan gaya inersia fluida yang ikut terakselerasi saat bodi bergerak di dalam air. Dalam notasi derivatif hidrodinamika:
$$\mathbf{M}_A = - \begin{bmatrix} 
X_{\dot{u}} & X_{\dot{v}} & X_{\dot{w}} & X_{\dot{p}} & X_{\dot{q}} & X_{\dot{r}} \\
Y_{\dot{u}} & Y_{\dot{v}} & Y_{\dot{w}} & Y_{\dot{p}} & Y_{\dot{q}} & Y_{\dot{r}} \\
Z_{\dot{u}} & Z_{\dot{v}} & Z_{\dot{w}} & Z_{\dot{p}} & Z_{\dot{q}} & Z_{\dot{r}} \\
K_{\dot{u}} & K_{\dot{v}} & K_{\dot{w}} & K_{\dot{p}} & K_{\dot{q}} & K_{\dot{r}} \\
M_{\dot{u}} & M_{\dot{v}} & M_{\dot{w}} & M_{\dot{p}} & M_{\dot{q}} & M_{\dot{r}} \\
N_{\dot{u}} & N_{\dot{v}} & N_{\dot{w}} & N_{\dot{p}} & N_{\dot{q}} & N_{\dot{r}}
\end{bmatrix}$$

Berdasarkan parameter aktif pada `model.sdf` baris 133–138:
* Massa tambah translasi: $X_{\dot{u}} = 0$, $Y_{\dot{v}} = 0$, $Z_{\dot{w}} = 0$
* Massa tambah rotasi: $K_{\dot{p}} = -0.2$, $M_{\dot{q}} = -0.2$, $N_{\dot{r}} = -0.2$
* Suku silang diabaikan (bodi memiliki tiga bidang simetri kuasi-ortotropik).

Maka matriks massa tambah numerik $\mathbf{M}_A$ adalah:
$$\mathbf{M}_A = \text{diag}(0.0, 0.0, 0.0, 0.20, 0.20, 0.20)$$

---

## 4. Matriks Massa Total ($\mathbf{M} = \mathbf{M}_{RB} + \mathbf{M}_A$)

Penjumlahan kedua komponen menghasilkan matriks inersia sistem total:
$$\mathbf{M} = \mathbf{M}_{RB} + \mathbf{M}_A = \begin{bmatrix} 
13.0 & 0 & 0 & 0 & -0.143 & 0 \\
0 & 13.0 & 0 & 0.143 & 0 & 0 \\
0 & 0 & 13.0 & 0 & 0 & 0 \\
0 & 0.143 & 0 & 0.461573 & 0 & 0 \\
-0.143 & 0 & 0 & 0 & 0.431573 & 0 \\
0 & 0 & 0 & 0 & 0 & 0.570000 
\end{bmatrix}$$

### Pembuktian Sifat Matematis $\mathbf{M}$:
1. **Simetri ($\mathbf{M} = \mathbf{M}^T$):**
   $$M_{15} = M_{51} = -0.143, \quad M_{24} = M_{42} = 0.143, \quad \|\mathbf{M} - \mathbf{M}^T\|_{\infty} = 0.00\text{e}+00$$
2. **Definit Positif ($\mathbf{M} > 0$):**
   Eigenvalue dari $\mathbf{M}$ dihitung secara numerik:
   $$\lambda(\mathbf{M}) = [13.0016, 13.0016, 13.0000, 0.5700, 0.4599, 0.4299]^T > 0$$
   Karena seluruh eigenvalue bernilai real positif ketat, matriks $\mathbf{M}$ **definit positif**, menjamin invers $\mathbf{M}^{-1}$ selalu ada dan berkinerja stabil.

---

## 5. Penurunan Matriks Coriolis & Sentripetal ($\mathbf{C}(\boldsymbol{\nu})$)

Matriks Coriolis diturunkan menggunakan formulasi Fossen yang menjamin sifat antisimetris (*skew-symmetric*):
$$\mathbf{C}(\boldsymbol{\nu}) = \mathbf{C}_{RB}(\boldsymbol{\nu}) + \mathbf{C}_A(\boldsymbol{\nu})$$

### A. Komponen Benda Kaku $\mathbf{C}_{RB}(\boldsymbol{\nu})$
Dinyatakan dalam momentum linier $\mathbf{p}_{\text{lin}} = m(\boldsymbol{\nu}_1 - \mathbf{S}(\mathbf{r}_G)\boldsymbol{\nu}_2)$ dan momentum angular $\mathbf{p}_{\text{ang}} = m \mathbf{S}(\mathbf{r}_G)\boldsymbol{\nu}_1 + \mathbf{I}_{\mathcal{O}}\boldsymbol{\nu}_2$:
$$\mathbf{C}_{RB}(\boldsymbol{\nu}) = \begin{bmatrix} 
\mathbf{0}_{3\times 3} & -\mathbf{S}(\mathbf{p}_{\text{lin}}) \\
-\mathbf{S}(\mathbf{p}_{\text{lin}}) & -\mathbf{S}(\mathbf{p}_{\text{ang}})
\end{bmatrix}$$

### B. Komponen Massa Tambah $\mathbf{C}_A(\boldsymbol{\nu})$
Untuk matriks $\mathbf{M}_A$ diagonal:
$$\mathbf{a}_{\text{lin}} = \mathbf{M}_{A,11} \boldsymbol{\nu}_1 = [0, 0, 0]^T$$
$$\mathbf{a}_{\text{ang}} = \mathbf{M}_{A,22} \boldsymbol{\nu}_2 = [0.2p, 0.2q, 0.2r]^T$$
$$\mathbf{C}_A(\boldsymbol{\nu}) = \begin{bmatrix} 
\mathbf{0}_{3\times 3} & -\mathbf{S}(\mathbf{a}_{\text{lin}}) \\
-\mathbf{S}(\mathbf{a}_{\text{lin}}) & -\mathbf{S}(\mathbf{a}_{\text{ang}})
\end{bmatrix} = \begin{bmatrix}
\mathbf{0}_{3\times 3} & \mathbf{0}_{3\times 3} \\
\mathbf{0}_{3\times 3} & -\mathbf{S}(\mathbf{a}_{\text{ang}})
\end{bmatrix}$$

### Pembuktian Sifat Antisimetris & Konservasi Energi:
1. $\mathbf{C}(\boldsymbol{\nu}) = -\mathbf{C}^T(\boldsymbol{\nu}) \implies \|\mathbf{C} + \mathbf{C}^T\|_{\infty} = 0.00\text{e}+00$
2. $\boldsymbol{\nu}^T \mathbf{C}(\boldsymbol{\nu}) \boldsymbol{\nu} = 0 \quad \forall \boldsymbol{\nu} \in \mathbb{R}^6$ (Gaya Coriolis tidak melakukan kerja mekanis murni / tidak mendisipasi energi).

---

## 6. Penurunan Matriks Redaman Hidrodinamika ($\mathbf{D}(\boldsymbol{\nu})$)

Gaya hambat hidrodinamika merupakan superposisi redaman viskos linier (lapisan batas laminar) dan redaman drag kuadratik (turbulensi pusaran bangun / *vortex shedding*):
$$\mathbf{D}(\boldsymbol{\nu}) = \mathbf{D}_{\text{lin}} + \mathbf{D}_{\text{quad}}(\boldsymbol{\nu})$$

Substitusi numerik parameter aktif dari `model.sdf`:
$$\mathbf{D}_{\text{lin}} = \text{diag}(4.0, 8.0, 12.0, 2.5, 2.5, 3.0)$$
$$\mathbf{D}_{\text{quad}}(\boldsymbol{\nu}) = \text{diag}(58.42|u|, 55.137|v|, 124.818|w|, 10.0|p|, 10.0|q|, 15.0|r|)$$

### Pembuktian Disipasi Energi (*Strict Passivity*):
Untuk sembarang vektor kecepatan non-nol $\boldsymbol{\nu} \neq \mathbf{0}$:
$$P_{\text{diss}} = \boldsymbol{\nu}^T \mathbf{D}(\boldsymbol{\nu}) \boldsymbol{\nu} = \sum_{i=1}^6 \left( D_{\text{lin},ii} \nu_i^2 + D_{\text{quad},ii} |\nu_i| \nu_i^2 \right) > 0$$
Karena seluruh koefisien diagonal strictly positif, matriks $\mathbf{D}(\boldsymbol{\nu})$ strictly definit positif, membuktikan bahwa sistem hidrodinamika BlueROV2 Heavy selalu stabil pasif (*strictly dissipative*).

---

## 7. Penurunan Gaya & Momen Pemulih Hidrostatik ($\mathbf{g}(\boldsymbol{\eta})$)

Gaya berat $W = mg$ bekerja di $\mathbf{r}_G = [0, 0, z_G]^T$, dan gaya apung $B = \rho g V$ bekerja di $\mathbf{r}_B = [0, 0, z_B]^T$.
Dengan $W = 127.486\text{ N}$ dan $B = 131.424\text{ N}$:
$$\mathbf{g}(\boldsymbol{\eta}) = \begin{bmatrix}
(W - B) \sin\theta \\
-(W - B) \cos\theta \sin\phi \\
-(W - B) \cos\theta \cos\phi \\
(z_G W - z_B B) \cos\theta \sin\phi \\
(z_G W - z_B B) \sin\theta \\
0
\end{bmatrix}$$

Substitusi numerik parameter lengan pemulih:
$$z_G W - z_B B = (-0.011\text{ m} \times 127.486\text{ N}) - (-0.060\text{ m} \times 131.424\text{ N})$$
$$= -1.4023 + 7.8854 = +6.4831\text{ N m}$$

Substitusi nilai gaya bersih:
$$W - B = 127.486 - 131.424 = -3.938\text{ N}$$

Maka vektor hidrostatik eksplisit:
$$\mathbf{g}(\boldsymbol{\eta}) = \begin{bmatrix}
-3.938 \sin\theta \\
+3.938 \cos\theta \sin\phi \\
+3.938 \cos\theta \cos\phi \\
+6.4831 \cos\theta \sin\phi \\
+6.4831 \sin\theta \\
0
\end{bmatrix}$$

### Pembuktian Momen Pemulih (*Righting Stability*):
Pada kondisi trim datar ($\theta \approx 0$):
* Jika ROV mengalami gangguan roll positif ($\phi > 0$):
  $$g_4(\boldsymbol{\eta}) = +6.4831 \sin\phi > 0$$
  Dalam persamaan gerak $\mathbf{M}\dot{\boldsymbol{\nu}} = \boldsymbol{\tau} - \mathbf{g}(\boldsymbol{\eta})$, gaya pemulih muncul dengan tanda minus:
  $$\tau_{\text{roll,net}} = -g_4(\boldsymbol{\eta}) = -6.4831 \sin\phi < 0$$
  Torsi pemulih bernilai negatif, mengembalikan orientasi ROV kembali tegak ($\phi \to 0$).
* Demikian pula pada pitch ($\theta > 0$), torsi pemulih $-g_5(\boldsymbol{\eta}) = -6.4831 \sin\theta < 0$ mengembalikan ROV ke posisi horisontal datar.

---

## 8. Enam Persamaan Skalar Gerak (*6-DOF Scalar Equations*)

Dengan menjabarkan persamaan matriks baris demi baris, diperoleh enam persamaan diferensial skalar:

$$\begin{aligned}
\text{\textbf{1. Surge (u):}} \quad & 13.0 \dot{u} - 0.143 \dot{q} + c_1(\boldsymbol{\nu}) + (4.0 + 58.42|u|)u - 3.938 \sin\theta = \tau_X \\
\text{\textbf{2. Sway (v):}} \quad & 13.0 \dot{v} + 0.143 \dot{p} + c_2(\boldsymbol{\nu}) + (8.0 + 55.137|v|)v + 3.938 \cos\theta \sin\phi = \tau_Y \\
\text{\textbf{3. Heave (w):}} \quad & 13.0 \dot{w} + c_3(\boldsymbol{\nu}) + (12.0 + 124.818|w|)w + 3.938 \cos\theta \cos\phi = \tau_Z \\
\text{\textbf{4. Roll (p):}} \quad & 0.143 \dot{v} + 0.461573 \dot{p} + c_4(\boldsymbol{\nu}) + (2.5 + 10.0|p|)p + 6.4831 \cos\theta \sin\phi = \tau_K \\
\text{\textbf{5. Pitch (q):}} \quad & -0.143 \dot{u} + 0.431573 \dot{q} + c_5(\boldsymbol{\nu}) + (2.5 + 10.0|q|)q + 6.4831 \sin\theta = \tau_M \\
\text{\textbf{6. Yaw (r):}} \quad & 0.570000 \dot{r} + c_6(\boldsymbol{\nu}) + (3.0 + 15.0|r|)r = \tau_N
\end{aligned}$$

---

## 9. Persamaan Kinematika Posisi & Orientasi ($\dot{\boldsymbol{\eta}} = \mathbf{J}(\boldsymbol{\eta}) \boldsymbol{\nu}$)

Transformasi kinematika menghubungkan laju bodi $\boldsymbol{\nu}$ dengan laju koordinat bumi $\dot{\boldsymbol{\eta}}$:
$$\begin{bmatrix} \dot{\boldsymbol{\eta}}_1 \\ \dot{\boldsymbol{\eta}}_2 \end{bmatrix} = \begin{bmatrix} \mathbf{R}_b^n(\boldsymbol{\eta}_2) & \mathbf{0}_{3\times 3} \\ \mathbf{0}_{3\times 3} & \mathbf{T}_{\Theta}(\boldsymbol{\eta}_2) \end{bmatrix} \begin{bmatrix} \boldsymbol{\nu}_1 \\ \boldsymbol{\nu}_2 \end{bmatrix}$$

1. **Matriks Rotasi Posisi $\mathbf{R}_b^n(\boldsymbol{\eta}_2) \in SO(3)$ (Urutan Euler ZYX / Yaw-Pitch-Roll):**
   $$\mathbf{R}_b^n = \begin{bmatrix}
   \cos\psi\cos\theta & -\sin\psi\cos\phi + \cos\psi\sin\theta\sin\phi & \sin\psi\sin\phi + \cos\psi\sin\theta\cos\phi \\
   \sin\psi\cos\theta & \cos\psi\cos\phi + \sin\psi\sin\theta\sin\phi & -\cos\psi\sin\phi + \sin\psi\sin\theta\cos\phi \\
   -\sin\theta & \cos\theta\sin\phi & \cos\theta\cos\phi
   \end{bmatrix}$$
2. **Matriks Transformasi Kecepatan Sudut Euler $\mathbf{T}_{\Theta}(\boldsymbol{\eta}_2)$:**
   $$\begin{bmatrix} \dot{\phi} \\ \dot{\theta} \\ \dot{\psi} \end{bmatrix} = \begin{bmatrix}
   1 & \sin\phi\tan\theta & \cos\phi\tan\theta \\
   0 & \cos\phi & -\sin\phi \\
   0 & \sin\phi\sec\theta & \cos\phi\sec\theta
   \end{bmatrix} \begin{bmatrix} p \\ q \\ r \end{bmatrix}$$

---

## 10. Formulasi State-Space untuk Integrasi Numerik

Untuk keperluan simulasi, estimator Kalman (*EKF/UKF*), dan kendali prediktif (*MPC*), sistem 12-state $\mathbf{x} = [\boldsymbol{\eta}^T, \boldsymbol{\nu}^T]^T \in \mathbb{R}^{12}$ dirumuskan sebagai:

$$\dot{\mathbf{x}} = \begin{bmatrix} \dot{\boldsymbol{\eta}} \\ \dot{\boldsymbol{\nu}} \end{bmatrix} = \begin{bmatrix} 
\mathbf{J}(\boldsymbol{\eta}) \boldsymbol{\nu} \\
\mathbf{M}^{-1} \left( \boldsymbol{\tau} - \mathbf{C}(\boldsymbol{\nu})\boldsymbol{\nu} - \mathbf{D}(\boldsymbol{\nu})\boldsymbol{\nu} - \mathbf{g}(\boldsymbol{\eta}) \right)
\end{bmatrix}$$

Vektor gaya kendali $\boldsymbol{\tau} \in \mathbb{R}^6$ dihasilkan oleh delapan pendorong T200 melalui Matriks Alokasi Pendorong (*Thruster Allocation Matrix* $\mathbf{B} \in \mathbb{R}^{6 \times 8}$):
$$\boldsymbol{\tau} = \mathbf{B} \mathbf{u}_{\text{thrust}} = \sum_{i=1}^8 \begin{bmatrix} \hat{\mathbf{t}}_i \\ \mathbf{r}_{t,i} \times \hat{\mathbf{t}}_i \end{bmatrix} T_i$$
di mana $\hat{\mathbf{t}}_i$ adalah vektor arah dorong satuan dan $\mathbf{r}_{t,i}$ adalah posisi pendorong ke-$i$.
Formulasi ini 100% konsisten dengan implementasi Gazebo Sim, arsitektur MOOS-IvP, dan buku pegangan Thor I. Fossen.

