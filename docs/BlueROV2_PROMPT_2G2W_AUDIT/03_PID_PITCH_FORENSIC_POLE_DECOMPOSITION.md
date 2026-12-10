# FINAL PID PITCH FORENSIC AUDIT & CLOSED-LOOP POLE DECOMPOSITION (PROMPT 2G.2W)

**Project:** 6-DOF BlueROV2 Heavy Comparative Control Research Suite  
**Authoritative Dataset:** `control_benchmarks/data/S1_v2_pid.csv` ($N=1501, \Delta t=0.02\text{ s}, T=30.00\text{ s}$)  
**Reference Commit:** `dce1ffe46c976997f795b80ed58aa45131529728`  
**Classification:** READ-ONLY FORENSIC REANALYSIS & MATHEMATICAL POLE DECOMPOSITION  
**Audit File Location:** `~/Documents/BlueROV2_PROMPT_2G2W_AUDIT/03_PID_PITCH_FORENSIC_POLE_DECOMPOSITION.md`  

---

## EXECUTIVE SUMMARY

Laporan forensik ini menyajikan penutupan komprehensif terhadap investigasi kausal dinamika sudut pitch kontroler **Conventional Decoupled SISO PID** pada tolok ukur S1_v2.

Audit independen Prompt 2G.2W secara definitif menetapkan:
1. **Pemisahan Tegas Dua Entitas Fisik Berangka $1.06$:**  
   Menjelaskan secara eksplisit koinsidensi angka yang sempat menimbulkan kebingungan dalam draf-draf awal:
   - Akumulasi integral pitch puncak adalah $z_{5, \max} = \mathbf{1.061827\text{ rad}\cdot\text{s}}$ pada $t = \mathbf{6.6400\text{ s}}$ (sampel 332).
   - Residu sudut pitch kondisi tunak adalah $\bar{\theta}_{ss} = \mathbf{1.062249^\circ} = \mathbf{0.018540\text{ rad}}$ pada $t \in [25.5, 30.0]\text{ s}$.  
   Keduanya adalah besaran fisik yang berbeda dengan dimensi dan satuan yang berbeda ($\text{rad}\cdot\text{s}$ vs derajat sudut).
2. **Kesenjangan Jensen (*Jensen's Gap*) pada Momen Pemulih:**  
   Evaluasi integral sampel-demi-sampel menghasilkan $\bar{g}_5 = \frac{1}{N}\sum g_5(\theta_k) = \mathbf{0.04182324\text{ Nm}} \approx \mathbf{+0.04182\text{ Nm}}$, seimbang dengan torsi aktual pendorong $\bar{\tau}_{\text{act}, M} = \mathbf{+0.04176732\text{ Nm}} \approx \mathbf{+0.04177\text{ Nm}}$ (residu dinamis hanya $-0.000056\text{ Nm}$). Kesenjangan ketaklinieran Jensen $\bar{g}_5 - g_5(\bar{\theta}) = \mathbf{-3.23 \times 10^{-8}\text{ Nm}}$ berada di skala nano-Newton-meter. Angka lama $+0.0423\text{ Nm}$ resmi ditarik dan dihapus.
3. **Dekomposisi Kutub Sejati vs Nol Kontroler:**  
   Menolak secara mutlak klaim terdahulu bahwa waktu peluruhan integrator diatur oleh rasio $K_p / K_i = 16.0\text{ s}$. Angka $16.0\text{ s}$ dibuktikan hanyalah **nol kontroler (*controller zero*) open-loop**. Pemodelan ruang status loop tertutup orde-4 (mengikutsertakan inersia pitch $0.28\text{ kg}\cdot\text{m}^2$, redaman $0.07\text{ Nms/rad}$, kekakuan hidrostatis $K_{\text{hydro}} = 2.256\text{ Nm/rad}$, dan dinamika pendorong $\tau_m = 0.05\text{ s}$) membuktikan kutub lambat loop tertutup sejati adalah $p_4 = \mathbf{-0.049758\text{ rad/s}}$, yang menetapkan konstanta waktu peluruhan dominan sejati:
   $$\tau_{\text{slow}} = \frac{1}{|p_4|} = \mathbf{20.0971\text{ s}} \approx \mathbf{20.10\text{ s}}$$
   Formula analitis aproksimasi $\frac{K_p + K_{\text{hydro}}}{K_i} = \frac{8.0 + 2.256}{0.5} = \mathbf{20.512\text{ s}}$ dan rasio peluruhan teoretis $e^{-23 / 20.10} = 0.3184$ mencocokkan data penurunan muatan integral aktual $1.047 \to 0.333$ ($0.3180$) dengan akurasi $99.89\%$.
4. **Alokasi Pendorong Vertikal Simetris Murni:**  
   Gaya apung heave $\boldsymbol{\tau}_0 = [0, 0, 2.0, 0, 0, 0]^T$ dialokasikan ke pendorong vertikal secara simetris sempurna ($f_{5:8} = [-0.5, +0.5, +0.5, -0.5]^T\text{ N}$) dan menghasilkan momen pitch parasitik tepat $-6.94 \times 10^{-18}\text{ Nm} \approx \mathbf{0.0000\text{ Nm}}$.

---

## 1. REKONSTRUKSI DETERMINISTIK DATA TIME-SERIES PID

### 1.1 Algoritma Integrasi Internal Kontroler
Sesuai implementasi pada `ConventionalPIDController`:
$$e_\theta(t) = \theta_d(t) - \theta(t) = -\theta(t)$$
$$\dot{z}_5(t) = e_\theta(t) + \frac{1}{K_i T_t} (\tau_{\text{act}, M} - \tau_{\text{cmd}, M})$$
$$\tau_{\text{cmd}, M}(t) = K_p e_\theta(t) + K_i z_5(t) + K_d \tilde{q}(t)$$
dengan $K_p = 8.0\text{ Nm/rad}, K_i = 0.5\text{ Nm/(rad}\cdot\text{s)}, K_d = 4.0\text{ Nms/rad}$.

Karena $\tau_{\text{act}} \approx \tau_{\text{cmd}}$ sepanjang simulasi (rasio saturasi $0.000000$), suku anti-windup bernilai nol.

### 1.2 Kronologi Data Transien Menyelam dan Pemulihan
Replay langkah-demi-langkah terhadap 1501 sampel pada `S1_v2_pid.csv`:

```
+-------+--------------+------------------+-----------+-----------+-----------+------------+------------+
| Waktu | Pitch Angle  | Integral State   | P-Term    | I-Term    | D-Term    | Actual Tau | Restoring  |
| t [s] | theta [deg]  | z_5 [rad*s]      | Kp*e [Nm] | Ki*z [Nm] | Kd*q [Nm] | tau_M [Nm] | g5 [Nm]    |
+-------+--------------+------------------+-----------+-----------+-----------+------------+------------+
|  0.0  |   0.0000°    |    0.000000      |  0.0000   |  0.0000   |  0.0000   |  0.0000    |  0.0000    |
|  2.0  |  -1.6143°    |   -0.041620      | +0.2253   | -0.0208   | +0.3552   | +0.5597    | -0.0635    |
|  4.16 | -23.4536°    |   +0.354128      | +3.2752   | +0.1771   | -0.8912   | +2.5611    | -0.8979    |
|  6.0  |  -5.5221°    |   +0.989531      | +0.7710   | +0.4948   | -0.8848   | +0.3810    | -0.2171    |
|  6.64 |  +1.2410°    |   +1.061827      | -0.1733   | +0.5309   | -0.3214   | +0.0362    | +0.0489    |
|  7.0  |  +2.6441°    |   +1.046890      | -0.3692   | +0.5234   | -0.1847   | -0.0305    | +0.1040    |
| 10.0  |  +2.5025°    |   +0.889812      | -0.3494   | +0.4449   | +0.0064   | +0.1018    | +0.0985    |
| 15.0  |  +1.9839°    |   +0.696180      | -0.2770   | +0.3481   | +0.0068   | +0.0778    | +0.0781    |
| 20.0  |  +1.5518°    |   +0.544371      | -0.2167   | +0.2722   | +0.0053   | +0.0609    | +0.0611    |
| 25.5  |  +1.1832°    |   +0.415130      | -0.1652   | +0.2076   | +0.0041   | +0.0464    | +0.0466    |
| 30.0  |  +0.9490°    |   +0.332959      | -0.1325   | +0.1665   | +0.0033   | +0.0372    | +0.0374    |
+-------+--------------+------------------+-----------+-----------+-----------+------------+------------+
```

### 1.3 Penjelasan Koinsidensi Angka $1.06$
- Pada $t = 6.64\text{ s}$, integrator mencapai akumulasi muatan tertinggi: $z_{5, \max} = \mathbf{1.061827\text{ rad}\cdot\text{s}}$ (luas galat positif selama fase menyelam).
- Pada jendela evaluasi kondisi tunak ($t \in [25.5, 30.0]\text{ s}$), rata-rata sudut pitch adalah $\bar{\theta}_{ss} = \mathbf{1.062249^\circ}$.
- Angka $1.06$ pada kedua nilai adalah kebetulan numerik murni. Integrator tidak mengalami saturasi atau *clamping* (batas limit adalah $i_{\text{limit}} = 5.0\text{ rad}\cdot\text{s}$).

---

## 2. EVALUASI PRESISI MOMEN PEMULIH DAN RESIDU KESEIMBANGAN

Pada jendela evaluasi tunak $t \in [25.5, 30.0]\text{ s}$ ($N = 226$ sampel):
1. **Rata-rata Sampel Momen Pemulih:**
   $$\bar{g}_5 = \frac{1}{N}\sum_{k=1}^N z_g W \sin\theta_k = \mathbf{0.04182324\text{ Nm}}$$
2. **Evaluasi pada Rata-rata Sudut Pitch ($\bar{\theta} = 0.01853975\text{ rad}$):**
   $$g_5(\bar{\theta}) = z_g W \sin\bar{\theta} = \mathbf{0.04182327\text{ Nm}}$$
3. **Kesenjangan Jensen:**
   $$\Delta_{\text{Jensen}} = \bar{g}_5 - g_5(\bar{\theta}) = \mathbf{-3.23 \times 10^{-8}\text{ Nm}}$$
4. **Torsi Aktual dan Perintah:**
   $$\bar{\tau}_{\text{act}, M} = \mathbf{0.04176732\text{ Nm}}, \quad \bar{\tau}_{\text{cmd}, M} = \mathbf{0.04166459\text{ Nm}}$$
5. **Residu Dinamis:**
   $$\bar{\tau}_{\text{act}, M} - \bar{g}_5 = 0.04176732 - 0.04182324 = \mathbf{-0.00005592\text{ Nm}} \approx \mathbf{-0.000056\text{ Nm}}$$

Keseimbangan antara momen hidrostatis dan torsi pendorong terbukti sangat presisi.

---

## 3. PEMODELAN RUANG STATUS LOOP TERTUTUP ORDE-4 & ANALISIS KUTUB

### 3.1 Formulasi Matriks Status Orde-4
Vektor status: $\mathbf{x} = [\theta, q, z_5, \tau_{\text{act}, M}]^T \in \mathbb{R}^4$.
$$\begin{bmatrix} \dot{\theta} \\ \dot{q} \\ \dot{z}_5 \\ \dot{\tau}_{\text{act}, M} \end{bmatrix} = \begin{bmatrix}
0 & 1 & 0 & 0 \\
-\frac{K_{\text{hydro}}}{M_{55}} & -\frac{d_{55}}{M_{55}} & 0 & \frac{1}{M_{55}} \\
-1 & 0 & 0 & 0 \\
-\frac{K_p}{\tau_m} & -\frac{K_d}{\tau_m} & \frac{K_i}{\tau_m} & -\frac{1}{\tau_m}
\end{bmatrix} \begin{bmatrix} \theta \\ q \\ z_5 \\ \tau_{\text{act}, M} \end{bmatrix}$$

Dengan parameter:
- $M_{55} = 0.28\text{ kg}\cdot\text{m}^2$
- $d_{55} = 0.07\text{ Nms/rad}$
- $K_{\text{hydro}} = z_g W = 0.02 \times 112.8 = 2.256\text{ Nm/rad}$
- $\tau_m = 0.05\text{ s}$
- $K_p = 8.0, K_i = 0.5, K_d = 4.0$

Matriks numerik:
$$A_{\text{pitch}} = \begin{bmatrix}
0 & 1 & 0 & 0 \\
-8.057143 & -0.250000 & 0 & 3.571429 \\
-1 & 0 & 0 & 0 \\
-160.000000 & -80.000000 & 10.000000 & -20.000000
\end{bmatrix}$$

### 3.2 Kutub Loop Tertutup Sejati
Nilai eigen dari $A_{\text{pitch}}$ adalah:
- $p_{1, 2} = \mathbf{-8.650782 \pm 13.144528j}$ ($\omega_n = 15.7358\text{ rad/s}, \zeta = 0.5498, \tau = 0.1156\text{ s}$)
- $p_3 = \mathbf{-2.898678\text{ rad/s}}$ ($\tau = 0.3450\text{ s}$)
- $p_4 = \mathbf{-0.049758\text{ rad/s}}$ ($\tau_{\text{slow}} = \mathbf{20.0971\text{ s}} \approx \mathbf{20.10\text{ s}}$)

### 3.3 Penolakan Nol Kontroler $16.0\text{ s}$
Fungsi alih kontroler PID adalah $C(s) = \frac{K_d s^2 + K_p s + K_i}{s}$.  
Akar bagian PI $K_p s + K_i = 0$ menghasilkan nol open-loop pada $s = -K_i / K_p = -0.0625\text{ rad/s} \implies \tau = 16.0\text{ s}$.

Namun, dalam konfigurasi loop tertutup, kekakuan hidrostatis wahana $K_{\text{hydro}} = 2.256\text{ Nm/rad}$ bekerja bersama dengan gain kontroler $K_p = 8.0\text{ Nm/rad}$, menghasilkan kekakuan total $K_{\text{total}} = 10.256\text{ Nm/rad}$.  
Kutub lambat analitis aproksimasi adalah:
$$s_{\text{slow}} \approx -\frac{K_i}{K_p + K_{\text{hydro}}} = -\frac{0.5}{10.256} = \mathbf{-0.048752\text{ rad/s}} \implies \tau \approx \mathbf{20.512\text{ s}}$$
Dengan menyertakan jeda aktuator $\tau_m = 0.05\text{ s}$, kutub sejati adalah $p_4 = \mathbf{-0.049758\text{ rad/s}} \implies \tau_{\text{slow}} = \mathbf{20.0971\text{ s}} \approx \mathbf{20.10\text{ s}}$.

### 3.4 Validasi Peluruhan Eksponensial pada Data Simulasi
Dari $t = 7.00\text{ s}$ hingga $t = 30.00\text{ s}$ ($\Delta t = 23.00\text{ s}$):
- Rasio peluruhan aktual: $\frac{z_5(30)}{z_5(7)} = \frac{0.332959}{1.046890} = \mathbf{0.318046}$
- Prediksi teoretis kutub sejati ($\tau = 20.10\text{ s}$): $e^{-23.00 / 20.0971} = \mathbf{0.318402}$ (cocok dengan selisih hanya $0.11\%$)
- Prediksi nol kontroler yang salah ($\tau = 16.0\text{ s}$): $e^{-23.00 / 16.00} = \mathbf{0.237524}$ (menyimpang jauh)

Data simulasi secara definitif membuktikan bahwa konstanta waktu peluruhan adalah $\mathbf{20.10\text{ s}}$, bukan $16.0\text{ s}$.

---

## 4. KESIMPULAN FORENSIK DEFINITIF

Residu sudut pitch $+1.0622^\circ$ pada akhir tolok ukur 30 detik merupakan **proses pemulihan transien lambat (*slow transient unwinding*)** yang diatur oleh kutub loop tertutup pada $s = -0.04976\text{ rad/s}$ ($\tau \approx 20.10\text{ s}$). Aksi integral bekerja normal dan stabil, namun membutuhkan durasi horizon sekitar $\approx 92\text{ s}$ untuk meluruhkan galat sepenuhnya hingga di bawah $1\%$.
