# MASTER ENGINEERING MODEL: ROV MANTRA
## BAB 05: HYDROSTATIC MODEL
**Dokumen Referensi:** MEM-MANTRA-05-HYDROST  
**Klasifikasi:** Master Engineering Model / Hidrostatika & Gaya Pemulih  
**Status Validasi:** Benchmark Tesis Wu (Flinders 2018) & Model Workspace MANTRA  
**Tanggal Rilis:** 12 November 2026  

---

## 5.1 Gaya Gravitasi dan Gaya Apung Archimedes

Wahana bawah air dipengaruhi oleh dua gaya statis berlawanan arah vertikal:
1. **Gaya Berat Gravitasi ($W$):** Bekerja pada Pusat Gravitasi (*Center of Gravity* / CG, $r_G$).
   $$W = m \cdot g = 11.50\text{ kg} \times 9.80665\text{ m/s}^2 = \mathbf{112.7765\text{ N}}$$
   (Pada solver Gazebo workspace: $W = 11.50 \times 9.81 = \mathbf{112.8150\text{ N}}$)

2. **Gaya Apung Archimedes ($B$):** Bekerja pada Pusat Apung (*Center of Buoyancy* / CB, $r_B$).
   $$B = \rho_w \cdot g \cdot \nabla$$
   Di mana:
   * $\rho_w = 1025.0\text{ kg/m}^3$ (densitas air laut Sadeng).
   * $\nabla = 0.01141\text{ m}^3$ (volume displacement air tergusur).
   * $B = 1025.0 \times 9.80665 \times 0.01141 = \mathbf{114.7378\text{ N}}$  
     (Pada solver Gazebo workspace: $B = \mathbf{114.8150\text{ N}}$, daya apung positif netto $+2.0\text{ N}$).

---

## 5.2 Vektor Koordinat Pusat Gravitasi (CG) dan Pusat Apung (CB)

Dalam kerangka acuan bodi $\{b\}$ dengan origin di CB ($r_B = [0, 0, 0]^T$):
$$r_G = \begin{bmatrix} x_G \\ y_G \\ z_G \end{bmatrix} = \begin{bmatrix} 0.00 \\ 0.00 \\ +0.02 \end{bmatrix}\text{ meter}, \quad r_B = \begin{bmatrix} x_B \\ y_B \\ z_B \end{bmatrix} = \begin{bmatrix} 0.00 \\ 0.00 \\ 0.00 \end{bmatrix}\text{ meter}$$

Karena $z_G > z_B$ (CG berada $2\text{ cm}$ lebih rendah dari CB), wahana memiliki **stabilitas metasentrik alami (metacentric stability)** seperti bandul terbalik. Begitu wahana miring, pasangan gaya $W$ dan $B$ akan menghasilkan momen pemulih (*righting moment*) otomatis yang menegakkan kembali wahana tanpa perlu bantuan daya baterai.

---

## 5.3 Penurunan Rumus Vektor Gaya Pemulih Hidrostatik $g(\eta)$

Vektor gaya dan momen hidrostatik dalam kerangka bodi ditransformasikan melalui matriks rotasi $J_1^T(\eta_2)$:

$$f_G^b = J_1^T(\eta_2) \begin{bmatrix} 0 \\ 0 \\ W \end{bmatrix} = \begin{bmatrix} -W \sin\theta \\ W \cos\theta \sin\phi \\ W \cos\theta \cos\phi \end{bmatrix}$$

$$f_B^b = -J_1^T(\eta_2) \begin{bmatrix} 0 \\ 0 \\ B \end{bmatrix} = \begin{bmatrix} B \sin\theta \\ -B \cos\theta \sin\phi \\ -B \cos\theta \cos\phi \end{bmatrix}$$

Resultan gaya translasi hidrostatik:
$$f_{rest}^b = f_G^b + f_B^b = \begin{bmatrix} -(W - B) \sin\theta \\ (W - B) \cos\theta \sin\phi \\ (W - B) \cos\theta \cos\phi \end{bmatrix}$$

Momen pemulih rotasi dihitung dari perkalian silang lengan momen terhadap masing-masing titik tangkap:
$$m_{rest}^b = (r_G \times f_G^b) + (r_B \times f_B^b)$$

Karena $r_B = 0$ dan $r_G = [0, 0, z_G]^T$:
$$r_G \times f_G^b = \begin{bmatrix} 0 \\ 0 \\ z_G \end{bmatrix} \times \begin{bmatrix} -W \sin\theta \\ W \cos\theta \sin\phi \\ W \cos\theta \cos\phi \end{bmatrix} = \begin{bmatrix} -z_G W \cos\theta \sin\phi \\ -z_G W \sin\theta \\ 0 \end{bmatrix}$$

Vektor restorasi hidrostatik $g(\eta)$ berukuran $6 \times 1$ didefinisikan sebagai lawan gaya restorasi ($g(\eta) = - [f_{rest}^b ; m_{rest}^b]^T$):

$$\mathbf{g(\eta) = \begin{bmatrix}
(W - B) \sin\theta \\
-(W - B) \cos\theta \sin\phi \\
-(W - B) \cos\theta \cos\phi \\
z_G W \cos\theta \sin\phi \\
z_G W \sin\theta \\
0
\end{bmatrix}}$$

---

## 5.4 Substitusi Angka Numerik Spesifik Workspace MANTRA

Gunakan parameter aktual:
* $W - B = 112.815 - 114.815 = \mathbf{-2.000\text{ N}}$ (Gaya apung positif netto)
* $z_G \cdot W = 0.02\text{ m} \times 112.815\text{ N} = \mathbf{2.2563\text{ Nm}}$

Substitusikan ke dalam $g(\eta)$:
$$g(\eta) = \begin{bmatrix}
-2.000 \cdot \sin\theta \\
+2.000 \cdot \cos\theta \sin\phi \\
+2.000 \cdot \cos\theta \cos\phi \\
2.2563 \cdot \cos\theta \sin\phi \\
2.2563 \cdot \sin\theta \\
0
\end{bmatrix}$$

### 5.4.1 Linierisasi untuk Analisis Kestabilan Sudut Kecil ($\phi \approx 0, \theta \approx 0$)
Untuk simpangan sudut kecil ($\sin\phi \approx \phi$, $\sin\theta \approx \theta$, $\cos\phi \approx 1$, $\cos\theta \approx 1$):

$$g_{lin}(\eta) \approx \begin{bmatrix} 0 \\ 0 \\ -2.000 \\ 0 \\ 0 \\ 0 \end{bmatrix} + \begin{bmatrix}
0 & 0 & 0 & 0 & -2.000 & 0 \\
0 & 0 & 0 & 2.000 & 0 & 0 \\
0 & 0 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 2.2563 & 0 & 0 \\
0 & 0 & 0 & 0 & 2.2563 & 0 \\
0 & 0 & 0 & 0 & 0 & 0
\end{bmatrix} \begin{bmatrix} x \\ y \\ z \\ \phi \\ \theta \\ \psi \end{bmatrix}$$

**Kekakuan Pegas Hidrostatik Alami (*Hydrostatic Stiffness*):**
* **Kekakuan Roll Pasif ($G_{44}$):** $z_G W = \mathbf{2.2563\text{ Nm/rad}}$
* **Kekakuan Pitch Pasif ($G_{55}$):** $z_G W = \mathbf{2.2563\text{ Nm/rad}}$
* **Kekakuan Yaw ($G_{66}$):** $0\text{ Nm/rad}$ (bebas berputar ke segala arah mata angin)

Matriks kekakuan hidrostatik $G_{rot}$ berukuran $6 \times 6$:
$$G_{rot} = \begin{bmatrix}
0 & 0 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 2.2563 & 0 & 0 \\
0 & 0 & 0 & 0 & 2.2563 & 0 \\
0 & 0 & 0 & 0 & 0 & 0
\end{bmatrix}$$

---

## 5.5 Master Parameter Register: Bab 05

| No | Parameter Register | Simbol | Nilai Benchmark BlueROV2 Heavy | Nilai MANTRA ROV (Simulasi) | Satuan | Sumber Perolehan | Status |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| 1 | Gaya Berat Gravitasi | $W$ | $112.776$ | $112.815$ | $\text{N}$ | $m \cdot g$ | Terverifikasi |
| 2 | Gaya Apung Archimedes | $B$ | $114.738$ | $114.815$ | $\text{N}$ | $\rho_w g \nabla$ | Terverifikasi |
| 3 | Net Buoyancy | $B - W$ | $+1.961$ | $+2.000$ | $\text{N}$ | Trim Ballast | Terverifikasi |
| 4 | Lengan Metasentrik Vertikal | $z_G - z_B$ | $+0.020$ | $+0.020$ | $\text{m}$ | Jarak Vertikal CG ke CB | Terverifikasi |
| 5 | Kekakuan Roll Pasif | $K_{roll}$ | $2.256$ | $2.256$ | $\text{Nm/rad}$ | $z_G \cdot W$ | Terverifikasi |
| 6 | Kekakuan Pitch Pasif | $K_{pitch}$ | $2.256$ | $2.256$ | $\text{Nm/rad}$ | $z_G \cdot W$ | Terverifikasi |
| 7 | Frekuensi Alami Roll | $\omega_{n,\phi}$ | $2.854$ | $2.854$ | $\text{rad/s}$ | $\sqrt{K_{roll} / m_{44}}$ | Terverifikasi |
| 8 | Frekuensi Alami Pitch | $\omega_{n,\theta}$ | $2.850$ | $2.850$ | $\text{rad/s}$ | $\sqrt{K_{pitch} / m_{55}}$ | Terverifikasi |
