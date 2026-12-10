# MASTER ENGINEERING MODEL: ROV MANTRA
## BAB 03: COORDINATE FRAMES AND KINEMATICS
**Dokumen Referensi:** MEM-MANTRA-03-KINEM  
**Klasifikasi:** Master Engineering Model / Kinematika 6-DOF  
**Status Validasi:** SNAME Standard & Model Simulasi Workspace MANTRA  
**Tanggal Rilis:** 12 November 2026  

---

## 3.1 Definisi Kerangka Koordinat (*Coordinate Frames*)

Untuk memodelkan gerak wahana bawah air 6-DOF, digunakan dua kerangka acuan utama sesuai konvensi internasional **SNAME (Society of Naval Architects and Marine Engineers, 1950)** dan **Fossen (2011)**:

```
                      KERANGKA ACUAN INERSIAL NED {n}
                               ▲ North (x_n)
                              /
                             /
                            /───────► East (y_n)
                            │
                            │
                            ▼ Down (z_n) (Menuju pusat bumi)

                                      ~ ~ ~ ~ ~ (Permukaan Air Laut)
                                            \
       KERANGKA ACUAN BODI FRD {b}           \
               ▲ Forward (x_b)                \
              /                                ▼ Posisi Robot (x, y, z)
             /
   Center of │───────► Right / Starboard (y_b)
    Gravity  │
       CG    ▼ Down (z_b)
```

1. **North-East-Down Frame $\{n\}$ (Inersial Bumi):**
   * Sumbu $x_n$: Mengarah ke Utara geografis (*North*).
   * Sumbu $y_n$: Mengarah ke Timur geografis (*East*).
   * Sumbu $z_n$: Mengarah tegak lurus ke bawah menuju pusat gravitasi bumi (*Down*).
   * Digunakan untuk mencatat posisi koordinat global wahana di laut Sadeng ($x, y, z$).

2. **Body-Fixed Frame $\{b\}$ (Bergerak Bersama Wahana):**
   * Titik Asal ($O_b$): Berada pada Pusat Gravitasi wahana (*Center of Gravity* / CG).
   * Sumbu $x_b$: Mengarah ke depan wahana (*Forward* / Longitudinal).
   * Sumbu $y_b$: Mengarah ke lambung kanan wahana (*Starboard* / Lateral / Right).
   * Sumbu $z_b$: Mengarah ke lunas/bawah wahana (*Down* / Normal).
   * Seluruh gaya dorong thruster ($\tau$) dan kecepatan fluida lokal ($\nu$) dihitung dalam kerangka ini.

---

## 3.2 Vektor Variabel Gerak 6-DOF (Notasi SNAME)

Sistem gerak wahana dibagi menjadi translasi linier dan rotasi sudut:

$$\text{Posisi dan Sudut Euler di Kerangka Bumi } \{n\}: \quad \eta = \begin{bmatrix} \eta_1 \\ \eta_2 \end{bmatrix} = \begin{bmatrix} x \\ y \\ z \\ \hline \phi \\ \theta \\ \psi \end{bmatrix} \begin{matrix} \text{(Surge Position / North)} \\ \text{(Sway Position / East)} \\ \text{(Heave Position / Depth)} \\ \hline \text{(Roll Angle)} \\ \text{(Pitch Angle)} \\ \text{(Yaw / Heading Angle)} \end{matrix}$$

$$\text{Kecepatan Linier dan Sudut di Kerangka Bodi } \{b\}: \quad \nu = \begin{bmatrix} \nu_1 \\ \nu_2 \end{bmatrix} = \begin{bmatrix} u \\ v \\ w \\ \hline p \\ q \\ r \end{bmatrix} \begin{matrix} \text{(Surge Velocity - Maju)} \\ \text{(Sway Velocity - Geser Kanan)} \\ \text{(Heave Velocity - Turun Bawah)} \\ \hline \text{(Roll Rate - Putar Sumbu X)} \\ \text{(Pitch Rate - Angguk Sumbu Y)} \\ \text{(Yaw Rate - Belok Sumbu Z)} \end{matrix}$$

$$\text{Gaya dan Momen Generalisasi di Kerangka Bodi } \{b\}: \quad \tau = \begin{bmatrix} \tau_1 \\ \tau_2 \end{bmatrix} = \begin{bmatrix} X \\ Y \\ Z \\ \hline K \\ M \\ N \end{bmatrix} \begin{matrix} \text{(Gaya Maju Surge)} \\ \text{(Gaya Samping Sway)} \\ \text{(Gaya Vertikal Heave)} \\ \hline \text{(Momen Guling Roll)} \\ \text{(Momen Angguk Pitch)} \\ \text{(Momen Kemudi Yaw)} \end{matrix}$$

---

## 3.3 Penurunan Rumus Kinematika Translasi: Matriks Rotasi $J_1(\eta_2)$

Hubungan antara kecepatan di kerangka bodi ($\nu_1 = [u, v, w]^T$) dengan perubahan posisi di bumi ($\dot{\eta}_1 = [\dot{x}, \dot{y}, \dot{z}]^T$) ditransformasikan melalui matriks rotasi $R_b^n(\Theta) = J_1(\eta_2)$:

$$\dot{\eta}_1 = J_1(\eta_2) \cdot \nu_1$$

Matriks rotasi dibentuk dari perkalian tiga rotasi dasar sumbu (*Principal Rotation Matrices*):
1. Rotasi Yaw ($\psi$) terhadap sumbu $z$: $R_{z,\psi}$
2. Rotasi Pitch ($\theta$) terhadap sumbu $y$: $R_{y,\theta}$
3. Rotasi Roll ($\phi$) terhadap sumbu $x$: $R_{x,\phi}$

$$R_b^n(\Theta) = R_{z,\psi} \cdot R_{y,\theta} \cdot R_{x,\phi}$$

### 3.3.1 Matriks Rotasi Dasar
$$R_{z,\psi} = \begin{bmatrix} \cos\psi & -\sin\psi & 0 \\ \sin\psi & \cos\psi & 0 \\ 0 & 0 & 1 \end{bmatrix}, \quad R_{y,\theta} = \begin{bmatrix} \cos\theta & 0 & \sin\theta \\ 0 & 1 & 0 \\ -\sin\theta & 0 & \cos\theta \end{bmatrix}, \quad R_{x,\phi} = \begin{bmatrix} 1 & 0 & 0 \\ 0 & \cos\phi & -\sin\phi \\ 0 & \sin\phi & \cos\phi \end{bmatrix}$$

### 3.3.2 Perkalian Matriks Lengkap Langkah demi Langkah
Kalikan terlebih dahulu $R_{z,\psi} \cdot R_{y,\theta}$:
$$R_{z,\psi} R_{y,\theta} = \begin{bmatrix} \cos\psi\cos\theta & -\sin\psi & \cos\psi\sin\theta \\ \sin\psi\cos\theta & \cos\psi & \sin\psi\sin\theta \\ -\sin\theta & 0 & \cos\theta \end{bmatrix}$$

Kemudian kalikan dengan $R_{x,\phi}$, sehingga diperoleh hasil akhir eksak matriks transformasi translasi $J_1(\eta_2)$:

$$J_1(\eta_2) = \begin{bmatrix} 
\cos\psi\cos\theta & -\sin\psi\cos\phi + \cos\psi\sin\theta\sin\phi & \sin\psi\sin\phi + \cos\psi\cos\phi\sin\theta \\
\sin\psi\cos\theta & \cos\psi\cos\phi + \sin\psi\sin\theta\sin\phi & -\cos\psi\sin\phi + \sin\psi\cos\phi\sin\theta \\
-\sin\theta & \cos\theta\sin\phi & \cos\theta\cos\phi
\end{bmatrix}$$

**Sifat Ortogonal Khusus:**
$$J_1^{-1}(\eta_2) = J_1^T(\eta_2) \implies J_1(\eta_2) \cdot J_1^T(\eta_2) = I_{3\times3}$$
Determinan rotasi selalu murni bernilai satu: $\det(J_1(\eta_2)) = 1$.

---

## 3.4 Penurunan Rumus Kinematika Rotasi: Matriks Transformasi Sudut $J_2(\eta_2)$

Hubungan antara laju putar bodi ($\nu_2 = [p, q, r]^T$) dengan laju perubahan sudut Euler ($\dot{\eta}_2 = [\dot{\phi}, \dot{\theta}, \dot{\psi}]^T$):

$$\dot{\eta}_2 = J_2(\eta_2) \cdot \nu_2$$

Kecepatan sudut bodi $\nu_2$ tersusun dari proyeksi masing-masing turunan sudut:
$$\nu_2 = \begin{bmatrix} \dot{\phi} \\ 0 \\ 0 \end{bmatrix} + R_{x,\phi}^T \begin{bmatrix} 0 \\ \dot{\theta} \\ 0 \end{bmatrix} + R_{x,\phi}^T R_{y,\theta}^T \begin{bmatrix} 0 \\ 0 \\ \dot{\psi} \end{bmatrix}$$

Substitusikan matriks rotasi:
$$\begin{bmatrix} p \\ q \\ r \end{bmatrix} = \begin{bmatrix} 1 & 0 & -\sin\theta \\ 0 & \cos\phi & \cos\theta\sin\phi \\ 0 & -\sin\phi & \cos\theta\cos\phi \end{bmatrix} \begin{bmatrix} \dot{\phi} \\ \dot{\theta} \\ \dot{\psi} \end{bmatrix}$$

Lakukan inversi matriks analitis untuk memperoleh $J_2(\eta_2)$:
$$J_2(\eta_2) = \begin{bmatrix} 1 & 0 & -\sin\theta \\ 0 & \cos\phi & \cos\theta\sin\phi \\ 0 & -\sin\phi & \cos\theta\cos\phi \end{bmatrix}^{-1}$$

$$\mathbf{J_2(\eta_2) = \begin{bmatrix} 
1 & \sin\phi\tan\theta & \cos\phi\tan\theta \\
0 & \cos\phi & -\sin\phi \\
0 & \frac{\sin\phi}{\cos\theta} & \frac{\cos\phi}{\cos\theta}
\end{bmatrix}}$$

> [!WARNING]
> **Singularitas Gimbal Lock:**  
> Matriks $J_2(\eta_2)$ memiliki penyebut $\cos\theta$. Ketika robot mengangguk tegak lurus ke bawah atau ke atas ($\theta = \pm 90^\circ = \pm \frac{\pi}{2}$), nilai $\cos(90^\circ) = 0$, sehingga $\tan(90^\circ) \to \infty$ dan $\frac{1}{\cos(90^\circ)} \to \infty$ (pembagian dengan nol).  
> Untuk operasi manuver akrobatik ekstrem, digunakan representasi **Kuaternion (Unit Quaternion $\mathbf{q} = [\eta_q, \epsilon_1, \epsilon_2, \epsilon_3]^T$)** yang bebas singularitas. Namun, untuk profil misi jelajah dan inspeksi MANTRA ROV di laut Sadeng, sudut pitch berada pada rentang aman $-25^\circ \le \theta \le +25^\circ$, sehingga formulasi sudut Euler ini terbukti sangat stabil dan efisien secara komputasi.

---

## 3.5 Matriks Kinematika 6-DOF Terpadu $J(\eta)$

Dengan menggabungkan translasi dan rotasi, persamaan diferensial kinematika lengkap wahana MANTRA ROV:

$$\begin{bmatrix} \dot{\eta}_1 \\ \dot{\eta}_2 \end{bmatrix} = \begin{bmatrix} J_1(\eta_2) & 0_{3\times3} \\ 0_{3\times3} & J_2(\eta_2) \end{bmatrix} \begin{bmatrix} \nu_1 \\ \nu_2 \end{bmatrix}$$

$$\mathbf{\dot{\eta} = J(\eta) \cdot \nu}$$

Matriks Jacobian kinematika $J(\eta)$ berukuran $6 \times 6$:
$$J(\eta) = \begin{bmatrix}
\cos\psi\cos\theta & -\sin\psi\cos\phi+\cos\psi\sin\theta\sin\phi & \sin\psi\sin\phi+\cos\psi\cos\phi\sin\theta & 0 & 0 & 0 \\
\sin\psi\cos\theta & \cos\psi\cos\phi+\sin\psi\sin\theta\sin\phi & -\cos\psi\sin\phi+\sin\psi\cos\phi\sin\theta & 0 & 0 & 0 \\
-\sin\theta & \cos\theta\sin\phi & \cos\theta\cos\phi & 0 & 0 & 0 \\
0 & 0 & 0 & 1 & \sin\phi\tan\theta & \cos\phi\tan\theta \\
0 & 0 & 0 & 0 & \cos\phi & -\sin\phi \\
0 & 0 & 0 & 0 & \frac{\sin\phi}{\cos\theta} & \frac{\cos\phi}{\cos\theta}
\end{bmatrix}$$

---

## 3.6 Master Parameter Register: Bab 03

| No | Parameter Kinematika | Notasi | Nilai Benchmark BlueROV2 Heavy | Nilai MANTRA ROV (Simulasi) | Satuan | Keterangan Matematis |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | Sudut Roll Operasional | $\phi$ | $-10^\circ \text{ s.d. } +10^\circ$ | $-10^\circ \text{ s.d. } +10^\circ$ | derajat | Terjaga oleh lengan metasentrik pasif |
| 2 | Sudut Pitch Operasional | $\theta$ | $-15^\circ \text{ s.d. } +15^\circ$ | $-15^\circ \text{ s.d. } +15^\circ$ | derajat | Jauh dari singularitas $90^\circ$ |
| 3 | Sudut Yaw / Heading | $\psi$ | $0^\circ \text{ s.d. } 360^\circ$ | $0^\circ \text{ s.d. } 360^\circ$ | derajat | Dikendalikan 4 thruster horizontal |
| 4 | Determinan Rotasi Translasi | $\det(J_1)$ | $1.0000$ | $1.0000$ | murni | Sifat ortogonal murni: $J_1^T J_1 = I$ |
| 5 | Determinan Rotasi Sudut | $\det(J_2)$ | $\frac{1}{\cos\theta}$ | $\frac{1}{\cos\theta}$ | murni | Teratur (*non-singular*) untuk $|\theta| < 85^\circ$ |
| 6 | Posisi Origin Bodi $O_b$ | $r_G$ | $[0, 0, 0.02]^T$ | $[0, 0, 0.02]^T$ | $\text{m}$ | Diukur relatif terhadap Center of Buoyancy |
