# MASTER ENGINEERING MODEL: ROV MANTRA
## BAB 04: RIGID-BODY MASS PROPERTIES
**Dokumen Referensi:** MEM-MANTRA-04-MASS  
**Klasifikasi:** Master Engineering Model / Inersia Benda Tegar  
**Status Validasi:** Benchmark Tesis Wu (Flinders 2018) & Model Workspace MANTRA  
**Tanggal Rilis:** 12 November 2026  

---

## 4.1 Formulasi Umum Matriks Inersia Benda Tegar $M_{RB}$

Dalam mekanika wahana bawah air Fossen (1994, 2011), matriks massa dan inersia benda tegar $M_{RB} \in \mathbb{R}^{6 \times 6}$ merepresentasikan kelembaman translasi dan rotasi struktur padat di udara.

Jika pusat koordinat bodi $O_b$ dipilih berimpit dengan titik referensi acuan geometris, dan Pusat Gravitasi (CG) berada pada posisi $r_G = [x_G, y_G, z_G]^T$, maka formulasi matriks inersia $M_{RB}$ diturunkan dari Hukum Newton-Euler:

$$M_{RB} = \begin{bmatrix}
m I_{3\times3} & -m S(r_G) \\
m S(r_G) & I_G - m S^2(r_G)
\end{bmatrix}$$

Di mana:
* $m = 11.50\text{ kg}$ adalah massa total wahana.
* $I_{3\times3}$ adalah matriks identitas berukuran $3 \times 3$.
* $S(r_G)$ adalah operator matriks *skew-symmetric* (perkalian silang vektor $r_G \times$):

$$S(r_G) = \begin{bmatrix} 
0 & -z_G & y_G \\
z_G & 0 & -x_G \\
-y_G & x_G & 0
\end{bmatrix}$$

---

## 4.2 Penurunan Matriks Inersia Sumbu Simetri MANTRA ROV

Pada konfigurasi wahana BlueROV2 Heavy dan MANTRA ROV:
1. **Simetri Bidang Port-Starboard (Kiri-Kanan):** Komponen elektronik, rangka, dan pendorong simetris terhadap bidang $xz$, sehingga koordinat lateral $y_G = 0.00\text{ m}$.
2. **Keseimbangan Longitudinal (Maju-Mundur):** Penataan baterai dan ballast diatur tepat seimbang sehingga posisi longitudinal $x_G = 0.00\text{ m}$.
3. **Pemberat di Bawah (Lengan Metasentrik):** Baterai dan ballast dipasang di bagian bawah rangka, sementara busa apung di bagian atas. Akibatnya, Pusat Gravitasi berada **$0.02\text{ m}$ ($2\text{ cm}$) di bawah Pusat Apung** (pada sumbu $z$ koordinat SNAME bernilai positif ke bawah):
   $$\mathbf{r_G = \begin{bmatrix} 0.00 \\ 0.00 \\ +0.02 \end{bmatrix}\text{ meter}}$$

### 4.2.1 Evaluasi Operator Skew-Symmetric $S(r_G)$
Substitusikan $x_G = 0, y_G = 0, z_G = 0.02$:
$$S(r_G) = \begin{bmatrix} 0 & -0.02 & 0 \\ 0.02 & 0 & 0 \\ 0 & 0 & 0 \end{bmatrix}$$

Kalikan dengan massa $m = 11.50\text{ kg}$:
$$m S(r_G) = 11.50 \times \begin{bmatrix} 0 & -0.02 & 0 \\ 0.02 & 0 & 0 \\ 0 & 0 & 0 \end{bmatrix} = \begin{bmatrix} 0 & -0.230 & 0 \\ 0.230 & 0 & 0 \\ 0 & 0 & 0 \end{bmatrix}$$

$$-m S(r_G) = \begin{bmatrix} 0 & 0.230 & 0 \\ -0.230 & 0 & 0 \\ 0 & 0 & 0 \end{bmatrix}$$

---

## 4.3 Tensor Momen Inersia Rotasi ($I_G$)

Berdasarkan hasil identifikasi osilasi pendulum bifilar dan data eksperimen Chu-Jou Wu (2018, Tabel 5.1), momen inersia rotasi utama wahana bernilai:
* Inersia Roll: $I_{xx} = 0.160\text{ kg}\cdot\text{m}^2$
* Inersia Pitch: $I_{yy} = 0.160\text{ kg}\cdot\text{m}^2$
* Inersia Yaw: $I_{zz} = 0.160\text{ kg}\cdot\text{m}^2$
* Produk inersia silang ($I_{xy}, I_{xz}, I_{yz}$) terabaikan ($\approx 0$) karena simetri geometri wahana.

$$I_G = \begin{bmatrix} 0.160 & 0 & 0 \\ 0 & 0.160 & 0 \\ 0 & 0 & 0.160 \end{bmatrix}\text{ kg}\cdot\text{m}^2$$

---

## 4.4 Matriks Inersia Benda Tegar Lengkap $M_{RB}$

Dengan menggabungkan seluruh blok matriks ke dalam ukuran $6 \times 6$:

$$M_{RB} = \begin{bmatrix}
m & 0 & 0 & 0 & m z_G & -m y_G \\
0 & m & 0 & -m z_G & 0 & m x_G \\
0 & 0 & m & m y_G & -m x_G & 0 \\
0 & -m z_G & m y_G & I_{xx} & 0 & 0 \\
m z_G & 0 & -m x_G & 0 & I_{yy} & 0 \\
-m y_G & m x_G & 0 & 0 & 0 & I_{zz}
\end{bmatrix}$$

Substitusikan nilai numerik fisik:
$$M_{RB} = \begin{bmatrix}
11.500 & 0.000 & 0.000 & 0.000 & 0.230 & 0.000 \\
0.000 & 11.500 & 0.000 & -0.230 & 0.000 & 0.000 \\
0.000 & 0.000 & 11.500 & 0.000 & 0.000 & 0.000 \\
0.000 & -0.230 & 0.000 & 0.160 & 0.000 & 0.000 \\
0.230 & 0.000 & 0.000 & 0.000 & 0.160 & 0.000 \\
0.000 & 0.000 & 0.000 & 0.000 & 0.000 & 0.160
\end{bmatrix}$$

**Analisis Sifat Matriks:**
1. **Simetris Murni:** $M_{RB} = M_{RB}^T$.
2. **Positif Definit:** Seluruh nilai eigen bernilai riil positif ($\lambda_i > 0$).
3. **Kopling Gerak:** Suku kopling $m z_G = 0.230\text{ kg}\cdot\text{m}$ menghubungkan gerak maju (*Surge*) dengan gerak angguk (*Pitch*), serta gerak samping (*Sway*) dengan gerak guling (*Roll*). Inilah alasan mengapa kontroler PID sederhana yang terpisah (*decoupled*) sering oleng jika tidak menggunakan kompensasi model!

---

## 4.5 Master Parameter Register: Bab 04

| No | Parameter Register | Simbol | Nilai Benchmark BlueROV2 Heavy | Nilai MANTRA ROV (Simulasi) | Satuan | Sumber Perolehan | Status |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| 1 | Massa Total Benda Tegar | $m$ | $11.500$ | $11.500$ | $\text{kg}$ | Tesis Wu 2018 | Terverifikasi |
| 2 | Posisi CG Sumbu X | $x_G$ | $0.000$ | $0.000$ | $\text{m}$ | Simetri Bodi | Terverifikasi |
| 3 | Posisi CG Sumbu Y | $y_G$ | $0.000$ | $0.000$ | $\text{m}$ | Simetri Bodi | Terverifikasi |
| 4 | Posisi CG Sumbu Z | $z_G$ | $+0.020$ | $+0.020$ | $\text{m}$ | Lengan Metasentrik Bawah | Terverifikasi |
| 5 | Momen Inersia Roll | $I_{xx}$ | $0.160$ | $0.160$ | $\text{kg}\cdot\text{m}^2$ | Pendulum Bifilar | Terverifikasi |
| 6 | Momen Inersia Pitch | $I_{yy}$ | $0.160$ | $0.160$ | $\text{kg}\cdot\text{m}^2$ | Pendulum Bifilar | Terverifikasi |
| 7 | Momen Inersia Yaw | $I_{zz}$ | $0.160$ | $0.160$ | $\text{kg}\cdot\text{m}^2$ | Pendulum Bifilar | Terverifikasi |
| 8 | Koefisien Kopling Surge-Pitch | $m z_G$ | $0.230$ | $0.230$ | $\text{kg}\cdot\text{m}$ | Dihitung: $m \cdot z_G$ | Terverifikasi |
| 9 | Koefisien Kopling Sway-Roll | $-m z_G$ | $-0.230$ | $-0.230$ | $\text{kg}\cdot\text{m}$ | Dihitung: $-m \cdot z_G$ | Terverifikasi |
