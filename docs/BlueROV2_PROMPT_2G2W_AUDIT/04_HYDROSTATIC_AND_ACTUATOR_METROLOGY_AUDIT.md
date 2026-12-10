# FINAL PHYSICAL MODEL, HYDROSTATIC HOVER TRIM & ACTUATOR SPECTRAL AUDIT (PROMPT 2G.2W)

**Project:** 6-DOF BlueROV2 Heavy Comparative Control Research Suite  
**Authoritative Baseline:** S1_v2 Benchmark Campaign  
**Reference Commit:** `dce1ffe46c976997f795b80ed58aa45131529728`  
**Classification:** READ-ONLY PHYSICAL AUDIT & DIGITAL SIGNAL PROCESSING METROLOGY  
**Audit File Location:** `~/Documents/BlueROV2_PROMPT_2G2W_AUDIT/04_HYDROSTATIC_AND_ACTUATOR_METROLOGY_AUDIT.md`  

---

## EXECUTIVE SUMMARY

Laporan ini menyajikan rekonsiliasi tuntas terhadap parameter hidrostatis fisik wahana BlueROV2 Heavy, kesetimbangan trim hover, serta metrologi spektral frekuensi tinggi aktuator untuk seluruh 6 arsitektur kontroler pada tolok ukur S1_v2.

Audit independen Prompt 2G.2W secara definitif menetapkan:
1. **Rekonsiliasi Parameter Hidrostatis Fossen:**  
   Massa kering wahana adalah $m = \mathbf{11.5\text{ kg}}$. Gaya berat terpasang pada model Fossen adalah $W = \mathbf{112.8\text{ N}}$ (percepatan gravitasi efektif $g_{\text{eff}} = \mathbf{9.8087\text{ m/s}^2}$, berselisih hanya $0.02\%$ dari gravitasi standar $g_0 = 9.80665\text{ m/s}^2$ dengan $W_{\text{std}} = 112.7765\text{ N}$). Gaya apung terpasang adalah $B = \mathbf{114.8\text{ N}}$, menghasilkan daya apung netto positif $B - W = \mathbf{+2.0\text{ N}}$.
2. **Kesesuaian Tanda Gaya Pemulih Koordinat NED:**  
   Dalam koordinat NED, sumbu $Z$ menunjuk ke bawah. Daya apung netto $+2.0\text{ N}$ mengangkat wahana ke atas (arah $-Z$). Vektor gaya pemulih pada hover adalah $\mathbf{g}(\boldsymbol{\eta}_0) = [0, 0, \mathbf{+2.0\text{ N}}, 0, 0, 0]^T$. Maka kesetimbangan melayang stasioner mensyaratkan gaya kontrol pendorong ke bawah sebesar $\boldsymbol{\tau}_0 = \mathbf{g}(\boldsymbol{\eta}_0) = [0, 0, \mathbf{+2.0\text{ N}}, 0, 0, 0]^T$. Alokasi melalui pseudoinverse TAM menghasilkan gaya pendorong vertikal simetris $f_{5:8} = [-0.5, +0.5, +0.5, -0.5]^T\text{ N}$ dengan momen pitch parasitik tepat $\tau_M = -6.94 \times 10^{-18}\text{ Nm} \approx \mathbf{0.0000\text{ Nm}}$.
3. **Dual Welch High-Frequency Spectral Metrology:**  
   Menyajikan perbandingan berdampingan dua metode integrasi spektral Welch ($f_s = 50\text{ Hz}, n_{\text{perseg}} = 256$, Hann window):
   - **Metode A (Bin Diskrit, $f \ge 3.3203\text{ Hz}$):** Atenuasi amplitudo $A_{\text{RMS}} = \mathbf{45.89\%}$ dan daya $A_{\text{PSD}} = \mathbf{70.72\%}$ untuk SMC; $A_{\text{RMS}} = \mathbf{47.60\%}$ dan $A_{\text{PSD}} = \mathbf{72.55\%}$ untuk Proposed FF+LQR-I.
   - **Metode B (Trapesium Terinterpolasi Eksak dari $f_c = 3.1831\text{ Hz}$):** Atenuasi amplitudo $A_{\text{RMS}} = \mathbf{44.40\%}$ dan daya $A_{\text{PSD}} = \mathbf{69.08\%}$ untuk SMC; $A_{\text{RMS}} = \mathbf{46.28\%}$ dan $A_{\text{PSD}} = \mathbf{71.14\%}$ untuk Proposed FF+LQR-I.
4. **Relasi Deterministik $A_{\text{PSD}} = 2 A_{\text{RMS}} - A_{\text{RMS}}^2$:**  
   Membuktikan secara aljabar bahwa kedua metrik persentase tersebut konsisten dan merefleksikan peredaman linier (amplitudo) versus kuadratik (energi/daya).
5. **Investigasi Artefak Titik Batas Butterworth (*Endpoint Step Ringing*):**  
   Membuktikan bahwa kenaikan semu sinyal aktuator LQR menjadi $0.0015\text{ N}$ pada domain waktu adalah artefak batas numerik fungsi penapis `filtfilt` saat merespons lompatan Heaviside pada $t = 0\text{ s}$ dari $0\text{ N}$ ke $-0.5\text{ N}$. Penapisan spektral Welch membuktikan daya fisik frekuensi tinggi LQR diredam $33.78\%$.
6. **Margin Gaya Dorong dan Laju Slew-Rate:**  
   Dorongan maksimum seluruh kontroler adalah $\le 15.87\text{ N} \ll 40.0\text{ N}$ (margin keselamatan $> 60\%$), dan laju perubahan dorong maksimum adalah $\le 10.70\text{ N/s} \ll 200.0\text{ N/s}$ (margin laju $> 94\%$).

---

## 1. FORMULASI HIDROSTATIS DAN MASTER PARAMETER BLUE ROV2 HEAVY

### 1.1 Model Gaya dan Momen Pemulih Fossen
Gaya berat $\mathbf{f}_G^b$ dan apung $\mathbf{f}_B^b$ dalam kerangka bodi (CG pada $\mathbf{r}_g = [0, 0, 0.02]^T\text{ m}$, CB pada $\mathbf{r}_b = [0, 0, 0]^T\text{ m}$):
$$\mathbf{g}(\boldsymbol{\eta}) = \begin{bmatrix}
(W - B) \sin\theta \\
-(W - B) \cos\theta \sin\phi \\
-(W - B) \cos\theta \cos\phi \\
z_g W \cos\theta \sin\phi \\
z_g W \sin\theta \\
0
\end{bmatrix}$$

Pada hover tenang mendatar ($\phi = 0, \theta = 0$):
$$\mathbf{g}(\boldsymbol{\eta}_0) = [0, 0, -(W - B), 0, 0, 0]^T = [0, 0, -(112.8 - 114.8), 0, 0, 0]^T = [0, 0, \mathbf{+2.0\text{ N}}, 0, 0, 0]^T$$

### 1.2 Master Engineering Parameter Table

```
+-----------------------------------+----------+---------------+----------------+-------------------------------------------------------+
| Kategori Parameter                | Simbol   | Nilai Numerik | Satuan SI      | Sumber Acuan / Keterangan                             |
+-----------------------------------+----------+---------------+----------------+-------------------------------------------------------+
| Massa Kering                      | m        | 11.5000       | kg             | Model Chu-Jou Wu (2018)                               |
| Momen Inersia Kering              | Ix, Iy,Iz| 0.1600        | kg*m^2         | Simetris bodi                                         |
| Posisi Pusat Gravitasi            | r_g      | [0, 0, 0.02]  | m              | zg = +2.0 cm di bawah CB                              |
| Posisi Pusat Apung                | r_b      | [0, 0, 0.00]  | m              | Datum pusat bodi                                      |
| Gaya Berat Terpasang              | W        | 112.8000      | N              | g_eff = 9.8087 m/s^2 (deviasi 0.02% dari g_0)         |
| Gaya Apung Terpasang              | B        | 114.8000      | N              | Daya apung positif netto +2.0 N                       |
| Gaya Trim Hover NED               | tau_0,Z  | +2.0000       | N              | Perintah gaya dorong ke bawah menahan gaya apung      |
| Kekakuan Metasentrik Pitch        | K_hydro  | 2.2560        | Nm/rad         | zg * W = 0.02 * 112.8                                 |
| Massa Tambah (Added Mass)         | -X_udot  | 5.5000        | kg             | Inersia hidrodinamika surge                           |
| Massa Tambah                      | -Y_vdot  | 12.7000       | kg             | Inersia hidrodinamika sway                            |
| Massa Tambah                      | -Z_wdot  | 14.5700       | kg             | Inersia hidrodinamika heave                           |
| Momen Inersia Tambah              | -K_pdot  | 0.1200        | kg*m^2         | Inersia hidrodinamika roll, pitch, yaw                |
| Inersia Total Tertutup            | M_11 (u) | 17.0000       | kg             | m - X_udot = 11.5 + 5.5                               |
| Inersia Total Tertutup            | M_22 (v) | 24.2000       | kg             | m - Y_vdot = 11.5 + 12.7                              |
| Inersia Total Tertutup            | M_33 (w) | 26.0700       | kg             | m - Z_wdot = 11.5 + 14.57                             |
| Inersia Total Tertutup            | M_44..66 | 0.2800        | kg*m^2         | I + I_A = 0.16 + 0.12                                 |
| Inersia Kopling Surge-Pitch       | M_15,M_51| +0.2300       | kg*m           | m * zg = 11.5 * 0.02                                  |
| Inersia Kopling Sway-Roll         | M_24,M_42| -0.2300       | kg*m           | -m * zg = -11.5 * 0.02                                |
| Redaman Linier (D_L)              | Xu..Nr   | [4.03, 6.22, 5.18, 0.07, 0.07, 0.07] | Ns/m, Nms/rad                                 |
| Redaman Nonlinier Kuadratik (D_NL)| Xuu..Nrr | [18.18, 21.66, 36.99, 1.55, 1.55, 1.55] | Ns^2/m^2, Nms^2/rad^2                         |
| Jumlah Pendorong                  | n_thr    | 8             | unit           | 4 Horisontal, 4 Vertikal                              |
| Batas Gaya Dorong                 | f_limits | [-40, +40]    | N              | Batas saturasi keras pendorong T200                    |
| Konstanta Waktu Aktuator          | tau_m    | 0.0500        | s              | Filter lolos-rendah orde-1 (fc = 3.1831 Hz)            |
+-----------------------------------+----------+---------------+----------------+-------------------------------------------------------+
```

---

## 2. DUAL INTEGRATION HIGH-FREQUENCY SPECTRAL METROLOGY

### 2.1 Metodologi Integrasi Welch
Integrasi Rapat Spektrum Daya (PSD) Welch dieksekusi dengan parameter baku: $f_s = 50.0\text{ Hz}$, $n_{\text{perseg}} = 256$, $n_{\text{overlap}} = 128$, jendela Hann, detrending konstanta.  
Resolusi frekuensi: $\Delta f = 50.0 / 256 = \mathbf{0.1953125\text{ Hz}}$.  
Frekuensi cutoff fisik aktuator: $f_c = 1 / (2\pi \times 0.05) = \mathbf{3.18309886\text{ Hz}}$.
- **Metode A (Integrasi Bin Diskrit):** Mengintegrasikan dari bin pertama $\ge f_c$ (Bin 17, $f = 3.3203125\text{ Hz}$) hingga Bin 128 ($25.0\text{ Hz}$).
- **Metode B (Integrasi Trapesium Terinterpolasi):** Mengintegrasikan kurva spektral mulai dari nilai terinterpolasi pada frekuensi eksak $f_c = 3.18309886\text{ Hz}$ hingga $25.0\text{ Hz}$.

### 2.2 Tabel Hasil Evaluasi Spektral Seluruh 6 Kontroler

```
+--------------------+-------------------------------------------+--------------------------------------------------------------+
| Controller         | METODE A: DISCRETE BIN (f >= 3.3203 Hz)   | METODE B: INTERPOLATED TRAPEZOIDAL (f >= 3.1831 Hz)          |
| Architecture       | P_cmd [N^2]  | P_act [N^2]  | A_RMS | A_PSD  | P_cmd [N^2]  | P_act [N^2]  | A_RMS | A_PSD  |
+--------------------+--------------+--------------+-------+--------+--------------+--------------+-------+--------+
| Conventional PID   | 4.1832e-08   | 2.8112e-08   | 18.02%| 32.80% | 5.1801e-08   | 3.6376e-08   | 16.20%| 29.78% |
| Standard LQR       | 2.5275e-08   | 1.6737e-08   | 18.62%| 33.78% | 3.3117e-08   | 2.2426e-08   | 17.71%| 32.28% |
| Augmented LQR-I    | 5.2048e-08   | 3.8338e-08   | 14.18%| 26.34% | 6.7078e-08   | 5.0506e-08   | 13.23%| 24.71% |
| Model-Based SMC    | 1.1849e-05   | 3.4692e-06   | 45.89%| 70.72% | 1.3791e-05   | 4.2640e-06   | 44.40%| 69.08% |
| Nonlinear MB-PID   | 7.7341e-06   | 2.1393e-06   | 47.41%| 72.34% | 8.7221e-06   | 2.5368e-06   | 46.07%| 70.92% |
| Proposed FF+LQR-I  | 7.3230e-06   | 2.0105e-06   | 47.60%| 72.55% | 8.2314e-06   | 2.3757e-06   | 46.28%| 71.14% |
+--------------------+--------------+--------------+-------+--------+--------------+--------------+-------+--------+
```

### 2.3 Pembuktian Aljabar Relasi $A_{\text{PSD}} = 2 A_{\text{RMS}} - A_{\text{RMS}}^2$
Berdasarkan Teorema Parseval, daya sinyal zero-mean adalah $P = \text{RMS}^2$.  
Maka:
$$A_{\text{PSD}} = 1 - \frac{P_{\text{act}}}{P_{\text{cmd}}} = 1 - \left( \frac{\text{RMS}_{\text{act}}}{\text{RMS}_{\text{cmd}}} \right)^2$$
Karena $A_{\text{RMS}} = 1 - \frac{\text{RMS}_{\text{act}}}{\text{RMS}_{\text{cmd}}} \implies \frac{\text{RMS}_{\text{act}}}{\text{RMS}_{\text{cmd}}} = 1 - A_{\text{RMS}}$, substitusi menghasilkan:
$$A_{\text{PSD}} = 1 - (1 - A_{\text{RMS}})^2 = 1 - (1 - 2 A_{\text{RMS}} + A_{\text{RMS}}^2) = \mathbf{2 A_{\text{RMS}} - A_{\text{RMS}}^2}$$

Verifikasi numerik:
- SMC: $A_{\text{RMS}} = 0.458905 \implies A_{\text{PSD}} = 2(0.458905) - (0.458905)^2 = \mathbf{0.707216} = \mathbf{70.72\%}$.
- Proposed: $A_{\text{RMS}} = 0.475960 \implies A_{\text{PSD}} = 2(0.475960) - (0.475960)^2 = \mathbf{0.725382} = \mathbf{72.55\%}$.

Formula ini membuktikan konsistensi matematis sempurna antara kedua metrik.

---

## 3. ARTEFAK TITIK BATAS BUTTERWORTH & MARGIN SLEW-RATE

### 3.1 Resolusi Kenaikan Semu $0.0015\text{ N}$ pada LQR
Pada penapisan domain waktu menggunakan fungsi IIR `filtfilt`, teramati lonjakan semu dari $0.000194\text{ N} \to 0.001529\text{ N}$ pada Standard LQR.  
**Penyebab Kausal:** Kontroler LQR melompat dari $0\text{ N}$ ke bias hover $-0.5\text{ N}$ pada $t = 0.0\text{ s}$ untuk menahan gaya apung. Respons eksponensial transien motor pendorong melanggar asumsi kondisi batas refleksi `filtfilt`, memicu dering transien (*transient Gibbs ringing*).  
Penapisan Welch PSD yang menggunakan jendela Hann (meluruh ke nol di kedua ujung) membuktikan bahwa daya pendorong fisik LQR diredam murni sebesar $33.78\%$ tanpa osilasi semu.

### 3.2 Audit Slew-Rate dan Utilisasi Aktuator
Berdasarkan beda hingga $\dot{f}(k) = (f(k) - f(k-1))/\Delta t$:

```
+--------------------+---------------------+---------------------+----------------------+
| Controller         | Max Force |f_act|   | Max Slew Rate       | Utilisasi Slew Rate  |
| Architecture       | [N] (Batas 40 N)    | [N/s] (Kapasitas 200)| (Relatif Kapasitas)  |
+--------------------+---------------------+---------------------+----------------------+
| Conventional PID   | 10.2794 N (25.70%)  | 7.09 N/s            | 3.55%                |
| Standard LQR       |  8.3124 N (20.78%)  | 5.18 N/s            | 2.59%                |
| Augmented LQR-I    | 11.3486 N (28.37%)  | 5.64 N/s            | 2.82%                |
| Model-Based SMC    | 15.8732 N (39.68%)  | 10.66 N/s           | 5.33%                |
| Nonlinear MB-PID   | 15.8071 N (39.52%)  | 10.63 N/s           | 5.32%                |
| Proposed FF+LQR-I  | 15.7084 N (39.27%)  | 10.46 N/s           | 5.23%                |
+--------------------+---------------------+---------------------+----------------------+
```

Semua kontroler beroperasi jauh di bawah kapasitas maksimum gaya dorong ($< 40\%$) dan laju perubahan gaya ($< 6\%$), membuktikan ketiadaan saturasi dan distorsi nonlinier aktuator.
