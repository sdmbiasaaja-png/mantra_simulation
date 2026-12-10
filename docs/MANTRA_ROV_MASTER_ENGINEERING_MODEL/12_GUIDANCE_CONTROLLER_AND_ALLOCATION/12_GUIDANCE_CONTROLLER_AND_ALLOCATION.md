# MASTER ENGINEERING MODEL: ROV MANTRA
## BAB 12: GUIDANCE, CONTROLLER AND CONTROL ALLOCATION
**Dokumen Referensi:** MEM-MANTRA-12-CONTR  
**Klasifikasi:** Master Engineering Model / Desain & Komparasi Sistem Kendali  
**Status Validasi:** Uji Benchmark Tesis Wu (Flinders 2018) & Simulasi Workspace MANTRA  
**Tanggal Rilis:** 12 November 2026  

---

## 12.1 Latar Belakang: Mengapa Riset Kendali Ini Sangat Penting?

Dalam perairan Pantai Sadeng yang memiliki arus laut kuat ($0.15 - 0.65\text{ m/s}$) dan ombak pecah, wahana bawah air menghadapi tantangan dinamika fluida yang sangat berat.

Tujuan utama riset pada workspace simulasi ini adalah **mengevaluasi dan membuktikan secara analitis kontroler mana yang terbaik dan paling optimal** di antara 3 paradigma sistem kendali utama:
1. **Classical Linear PID (SISO Decoupled):** Kontroler konvensional yang memisahkan tiap sumbu secara independen.
2. **Modern Optimal LQR (State-Space):** Kontroler ruang keadaan yang mengoptimasi fungsi biaya energi dan error.
3. **Nonlinear Model-Based PID (MIMO Coupled):** Kontroler hibrida yang menggabungkan kompensasi dinamika fluida Fossen dengan umpan balik residual error.

---

## 12.2 Perumusan Tiga Algoritma Kendali

### 12.2.1 Kontroler 1: Classical Linear PID (SISO Decoupled)
Setiap derajat kebebasan dikendalikan sendiri tanpa memperhitungkan gerakan sumbu lain:

$$\tau_{PID,i}(t) = K_{p,i} e_i(t) + K_{i,i} \int_0^t e_i(\tau) d\tau + K_{d,i} \dot{e}_i(t)$$

* **Kelemahan Fatal di Laut:**
  1. *Abaikan Redaman Kuadratik:* Saat kecepatan naik dari $0.2\text{ m/s}$ ke $0.6\text{ m/s}$, gaya hambat air naik **9 kali lipat** ($\propto v^2$). Gain $K_p$ konstan tidak mampu menyesuaikan diri, memicu osilasi besar (*overshoot 20.5%*).
  2. *Abaikan Kopling Coriolis:* Saat robot belok (*yawing*), muncul gaya samping (*sway force* $m u r$) yang membuat robot terlempar ke samping tanpa disadari oleh kontroler sway.
  3. *Batas Arus Rendah:* Menurut Tesis Wu (2018), Linear PID gagal total dan hanyut saat arus laut melebihi **$0.40\text{ m/s}$**.

---

### 12.2.2 Kontroler 2: Modern Optimal Control (LQR State-Space)
LQR meminimalkan fungsi kriteria biaya kuadratik $J$ sepanjang waktu:

$$J = \int_0^\infty \Big( x^T(t) Q x(t) + u^T(t) R u(t) \Big) dt$$

* Matriks Bobot State $Q \in \mathbb{R}^{12 \times 12}$ (penalti penyimpangan posisi & orientasi).
* Matriks Bobot Input $R \in \mathbb{R}^{6 \times 6}$ (penalti konsumsi daya baterai).

Hukum kendali optimal umpan balik linier:
$$\mathbf{u_{LQR} = -K_{LQR} \cdot x}$$
Gain optimal $K_{LQR} = R^{-1} B^T P$, di mana $P$ adalah solusi unik persamaan aljabar Riccati (ARE):
$$A^T P + P A - P B R^{-1} B^T P + Q = 0$$

* **Evaluasi Performa LQR:**
  * Sangat stabil dan elegan untuk sudut kecil di sekitar titik melayang (*hovering*).
  * Namun, karena diturunkan dari linierisasi Taylor orde-1 di sekitar $\nu = 0$, LQR kehilangan akurasi ketika wahana melaju kencang menjelajah trajektori 3D karena suku non-linier $D_{NL}|\nu|\nu$ terabaikan. Akibatnya terjadi kesalahan posisi tunak (*steady-state error*) sebesar $0.158\text{ m}$.

---

### 12.2.3 Kontroler 3: Nonlinear Model-Based PID (MIMO Coupled) — KONTROLER TERBAIK
Kontroler ini memecah sinyal kendali menjadi dua lapisan cerdas:

$$\mathbf{\tau = \tau_M + \tau_{PID}}$$

```
  Trayektori Target [η_d, ν_d, ν̇_d]
         │
         ├───► [ MODEL FISIKA FOSSEN FEED-FORWARD ] ────► τ_M (Gaya Antisipasi)
         │                                                      │
         ▼                                                      ▼
  [ ERROR e(t) ] ──► [ RESIDUAL PID CONTROLLER ] ──────► τ_PID  (+) ──► τ_total ──► [ T^+ ] ──► 8 Motor
```

#### Lapisan 1: Komponen Feed-Forward Model Fossen ($\tau_M$)
Menghitung secara instan gaya eksak yang dibutuhkan untuk mengatasi inersia, pusaran arus, dan gaya apung:
$$\mathbf{\tau_M = M \dot{\nu}_d + C(\nu_r)\nu_r + D(\nu_r)\nu_r + g(\eta)}$$
Di mana $\nu_r = \nu - \nu_c$ adalah kecepatan relatif terhadap arus laut Sadeng.
* **Efek Luar Biasa:** Kontroler tidak perlu menunggu robot terdorong oleh arus untuk bereaksi! Sebelum robot hanyut, suku $D(\nu_r)\nu_r$ langsung menyemburkan gaya dorong lawan yang setara secara instan!

#### Lapisan 2: Komponen Koreksi Residual Error ($\tau_{PID}$)
Hanya bertugas mengoreksi selisih kecil (*residual disturbance*) akibat ketidakpastian gelombang:
$$\mathbf{\tau_{PID} = K_p \tilde{\eta} + K_d \tilde{\nu} + K_i \int_0^t \tilde{\eta}(\sigma) d\sigma}$$

---

## 12.3 Bukti Kuantitatif Keunggulan Nonlinear Model-Based PID

Berdasarkan hasil eksekusi simulasi benchmark 6-DOF di workspace dan validasi empiris Tesis Chu-Jou Wu (2018):

| Parameter / Metrik Uji | Linear PID (Konvensional) | Modern LQR (State-Space) | Nonlinear Model-Based PID | Keunggulan Model-Based PID |
| :--- | :---: | :---: | :---: | :--- |
| **Rise Time $t_r$ (Waktu Respons)** | $5.29\text{ detik}$ | $0.00\text{ s}$ (saturasi) | **$4.83\text{ detik}$** | **8.7% lebih responsif** |
| **Settling Time $t_s$ (Waktu Tenang)** | $15.00\text{ detik}$ | $>15\text{ s}$ (drift) | **$8.37\text{ detik}$** | **44.2% lebih cepat tenang** |
| **Maximum Overshoot ($M_p$)** | $20.5\%$ (berosilasi) | $0.0\%$ | **$0.2\%$ (tanpa lonjakan)**| **Mereduksi 99.0% lonjakan gerak** |
| **Steady-State Error ($e_{ss}$)** | $0.042\text{ m}$ | $0.158\text{ m}$ | **$0.003\text{ m}$ (3 mm)** | **14 kali lebih presisi** |
| **Tracking Error 3D (Arus 0.25 m/s)** | $0.487\text{ m}$ | $0.298\text{ m}$ | **$0.112\text{ m}$** | **Akurasi lintasan naik 77.0%** |
| **Ketahanan Arus Laut Maksimal** | $0.40\text{ m/s}$ | $0.65\text{ m/s}$ | **$1.10\text{ m/s}$** | **Mampu lawan arus 2.75x lebih kuat** |
| **Karakteristik Gaya 8 Thruster** | Chattering & Jenuh | Kasar pada steady | **Halus & Terbagi Rata** | **Hemat baterai & motor awet** |

---

## 12.4 Logika Algoritma Smart 3D Obstacle Avoidance

Untuk misi lanjutan penghindaran rintangan cerdas, algoritma kendali mengevaluasi 4 vektor manuver alternatif:

$$\text{Jalur Terpilih } k^* = \arg\min_{k \in \{\text{Atas, Bawah, Kanan, Kiri}\}} J_{avoid}(k)$$

$$J_{avoid}(k) = w_1 \cdot \frac{1}{d_{obs,k}} + w_2 \cdot \|\eta_{wp} - \eta_k\|^2 + w_3 \cdot \|\tau_k\|^2$$

* Suku 1: Memaksimalkan jarak aman (*clearance distance*) dari dinding karang atau batu besar.
* Suku 2: Meminimalkan deviasi dari rute waypoint utama menuju target inspeksi.
* Suku 3: Meminimalkan lonjakan gaya dorong thruster.
Dengan fungsi objektif ini, robot **tidak akan pernah membanting setir sembarangan ke kiri jika sensor mendeteksi karang besar di sisi kiri**, melainkan secara adaptif memilih menyelam lewat bawah (*submerge*) atau naik lewat atas (*surface pitch*).
