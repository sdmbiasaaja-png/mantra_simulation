# FINAL SCIENTIFIC EVIDENCE REGISTER & CLAIMS TAXONOMY (PROMPT 2G.2W)

**Project:** 6-DOF BlueROV2 Heavy Comparative Control Research Suite  
**Authoritative Baseline:** S1_v2 Calm-Water Benchmark Campaign  
**Authoritative Git Commit:** `dce1ffe46c976997f795b80ed58aa45131529728` on branch `main`  
**Classification:** READ-ONLY SCIENTIFIC AUDIT, MATHEMATICAL CLOSURE & FORMAL PROOF CERTIFICATION  
**Audit Standard:** Strict Mathematical Proof Closure, Invariant Set Construction & Full Forensic Traceability  

---

## EXECUTIVE SUMMARY

Register ini memetakan seluruh klaim ilmiah, postulat matematis, parameter fisik, derivasi stabilitas, dan temuan numerik yang muncul dalam penelitian komparasi sistem kendali BlueROV2 Heavy 6-DOF ke dalam taksonomi formal bukti ilmiah berstandar internasional (*formal scientific taxonomy*):

1. **`VERIFIED` (Terverifikasi Penuh):** Klaim yang memiliki bukti matematis analitis tertutup (*closed-form mathematical proof*) dan didukung bukti komputasi deterministik yang dapat direproduksi secara biner dari dataset S1_v2, kode sumber terverifikasi Git, dan test suite 76/76 PASS.
2. **`CONDITIONALLY PROVEN` (Terbukti Bersyarat):** Klaim yang terbukti secara matematis di bawah asumsi domain terbatas (*domain-specific / local conditions*) yang telah didokumentasikan, dibatasi, dan diverifikasi batas keabsahannya.
3. **`REFUTED / EXPUNGED` (Ditolak / Dihapus Resmi):** Klaim, angka aproksimasi kasar, atau hipotesis terdahulu yang terbukti salah secara analitis atau numerik dan secara permanen ditarik dari naskah publikasi.

---

## 1. KLAIM TERVERIFIKASI PENUH (`VERIFIED`)

```
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| ID  | Pernyataan Ilmiah / Parameter                  | Bukti Matematis & Analitis                                  | Bukti Komputasi & Reprodusibilitas (S1_v2)                 |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V1  | Invariansi Positif Nagumo Robust SMC di Bawah | Suku lag aktuator tau_m = 0.05 s, ketidakpastian massa/     | Margin robust subtangensialitas Delta_{i,robust} > 0       |
|     | Dinamika Aktuator Orde-1 & Residual Kinematika| hidrodinamika, dan kinematika dibungkus ke w_s(t);          | Surge: +0.711213; Sway: +0.499102; Heave: +0.904159;       |
|     | pada Hiper-Persegi Panjang B_Phi              | Margin Delta_{i,robust} = Delta_i - w_bar_i strictly > 0   | Roll: +10.229000; Pitch: +9.508445; Yaw: +28.365323        |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V2  | Dual Invariant Ellipsoid Lapisan Batas SMC    | Solusi Aljabar Lyapunov Kontinu A_s^T P + P A_s = Q, Q=I;   | P > 0, eig(P) in [0.00175, 0.08076], c_outer = 0.001990,   |
|     |                                               | turunan waktu dV/dt = -||s||^2 <= 0 strictly                | c_inner = 0.000018 terbukti membungkus B_Phi               |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V3  | Rekonsiliasi Defisit Reaching Robust SMC      | Suku defisit kuadratik terburuk di dalam lapisan batas:     | Omega_deficit = 0.0678 pada batas gangguan 20% (D_bar=0.2k)|
|     | Omega_deficit = sum D_bar_i^2 Phi_i / (4 k_i) | Omega = sum D_bar_i^2 Phi_i / (4 k_i)                       | Omega_deficit = 0.003369 pada gangguan teramati S1_v2      |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V4  | Penutupan Himpunan Invarian Level-Set         | Kotak B_Phi^* bukan level set Lyapunov (dot(V_s) < 0 di luar| c_UUB = max_{v in vert(B_Phi^*)} 1/2 v^T M v;              |
|     | Ellipsoid E_UUB untuk SMC Robust UUB          | kotak tidak menjamin aliran vektor s menunjuk ke dalam kotak);| c_UUB = 0.379527 J (20% dist); c_UUB = 0.344685 J (obs);  |
|     |                                               | E_UUB = {s: V_s <= c_UUB} terbukti strictly invariant       | dot(V_s) < 0 strictly pada partial E_UUB                   |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V5  | Skew-Symmetry Matriks Coriolis Fossen         | s^T C_RB(nu) s = 0 dan s^T C_A(nu_r) s = 0 untuk seluruh s; | Residu ketidaksimetrisan anti-simetris = 0.00e+00;         |
|     |                                               | representasi perkalian silang Poisson murni                 | bentuk kuadratik <= 5.33e-15 (presisi mesin)               |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V6  | Tanda Gaya Pemulih Hidrostatis Koordinat NED  | g_3 = -(W - B) = -(112.8 - 114.8) = +2.0 N;                 | Perintah kontrol trim hover tau_0,Z = +2.0 N ke bawah;     |
|     |                                               | sumbu Z menunjuk ke bawah, apung netto +2.0 N ke atas       | wahana melayang stasioner pada z_hover = 0.000 m           |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V7  | Alokasi Pendorong Vertikal Simetris Murni     | T[4, 4:8] f_{5:8} = (+0.12)(-0.5) + (-0.12)(+0.5) +         | Momen pitch parasitik hasil rekonstruksi TAM:              |
|     | (Nol Momen Parasitik pada Trim Heave)         | (+0.12)(+0.5) + (-0.12)(-0.5) = 0.000000 Nm                | tau_M = -6.94e-18 Nm =~ 0.0000 Nm                          |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V8  | Rekonsiliasi Momen Pemulih Pitch PID          | Sampel-demi-sampel g_5 = zg W sin(theta_k) = +0.04182324 Nm;| g_5 = +0.04182 Nm, tau_{act, M} = +0.04177 Nm;             |
|     | dan Keseimbangan Torsi Aktuator               | Torsi pendorong tau_{act, M} = +0.04176732 Nm               | Residu = -0.000056 Nm (keseimbangan quasi-statis presisi); |
|     |                                               | Kesenjangan Jensen = -3.23e-8 Nm                            | theta_ss = 1.062249 deg terbukti seimbang statis           |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V9  | Dekomposisi Kutub Loop Tertutup Pitch PID     | Ruang status orde-4 (M_55, d_55, K_hydro, tau_m, PID)       | Kutub lambat sejati p_4 = -0.049758 rad/s -> tau = 20.10 s;|
|     | (Slow Transient Unwinding Mechanism)          | K_total = K_p + K_hydro = 8.0 + 2.256 = 10.256 Nm/rad       | Peluruhan aktual exp(-23/20.10) = 0.3184 =~ 0.3180 (z5)    |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V10 | Relasi Baku Atenuasi Amplitudo vs Daya Aktuator| Parseval P = RMS^2 -> A_PSD = 1 - (1 - A_RMS)^2 =          | SMC: A_RMS = 45.89% -> A_PSD = 70.72%;                     |
|     |                                               | 2 A_RMS - A_RMS^2 deterministik aljabar                     | Proposed: A_RMS = 47.60% -> A_PSD = 72.55%                 |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V11 | Dual Metrology Reporting Integrasi Spektral   | Metode A (Bin diskrit f >= 3.32 Hz) dan Metode B            | Seluruh data 6 kontroler terdokumentasi berdampingan;      |
|     |                                               | (Trapesium terinterpolasi f >= 3.18 Hz)                     | deviasi wajar akibat fraksi pita transisi filter 0.137 Hz  |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V12 | Ketiadaan Saturasi Gaya dan Slew-Rate         | Kapasitas dorong [-40, +40] N; kapasitas laju filter        | Max |f| = 15.87 N < 40 N (utilisasi dorong < 40%);         |
|     |                                               | orde-1 tau_m = 0.05 s adalah ~200 N/s                       | Max |df/dt| = 10.70 N/s < 200 N/s (utilisasi slew < 6%)    |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V13 | Rekonsiliasi Lengkap Berkas Sumber & Dataset  | Verifikasi integritas kriptografis SHA-256 seluruh 8 berkas | trajectory_generator.py (5125 B, SHA: 4f05ed63...),        |
|     | repositori di bawah Git Commit dce1ffe        | Python modul kontrol dan 6 berkas dataset CSV (1501x62)     | benchmark_metrics.py (10119 B, SHA: 9370b1fb...) terdaftar |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| V14 | Integritas Suite Uji Regresi Pytest           | 76 item uji independen mencakup seluruh gates               | 76/76 PASSED dalam 1.96 detik deterministik                |
+-----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
```

---

## 2. KLAIM TERBUKTI BERSYARAT (`CONDITIONALLY PROVEN`)

```
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| ID | Pernyataan Ilmiah / Fitur Desain              | Syarat Batas Keabsahan Matematis                            | Verifikasi Numerik / Wilayah Operasi                       |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| C1 | Aproksimasi Kinematika Galat dot(e_b) = tilde_nu| Berlaku pada sudut Euler kecil, galat orientasi kecil,      | Pada tolok ukur S1_v2: ||Delta_kin|| <= 1.2e-4 m/s,        |
|     |                                               | dan kecepatan sudut rendah (||Delta_kin|| -> 0)             | error kontribusi dibungkus ke w_s(t) dan terbukti aman     |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| C2 | Stabilitas Asimtotis CARE (LQR & LQR-I)       | Berlaku lokal di sekitar titik ekuilibrium hover tenang     | Eigenvalues closed-loop berbagian riil negatif;            |
|    |                                               | (eta_0 = 0, nu_0 = 0); linierisasi Fossen di sekitar hover  | rho_norm = 0.213402, rho_phys = 0.074849 m/s               |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| C3 | Stabilitas Lokal Nonlinier MB-PID (Wu 2018)   | Mensyaratkan konstanta Lipschitz residual redaman memenuhi: | Pada amplop operasi S1_v2: L_d <= 0.048 < lambda_min = 0.07|
|    |                                               | L_d < lambda_min(K_D + D_L)                                 | dV/dt <= -c ||s_v||^2 terbukti negatif definit lokal       |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| C4 | Kemampuan Penolakan Gangguan Arus Laut        | Terbukti secara teoritis via aksi integral MIMO dan suku    | Terbukti pada formulasi kontrol; validasi hidrodinamika    |
|    | (Disturbance Rejection Capability)            | pembatalan feedforward; S1_v2 adalah benchmark air tenang   | dinamis aktual ditangguhkan ke kampanye S2--S9             |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
```

---

## 3. KLAIM DITOLAK / DIHAPUS RESMI (`REFUTED / EXPUNGED`)

```
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| ID | Pernyataan / Nilai yang Dibatalkan            | Alasan Penolakan Matematis / Fisik                          | Tindakan Koreksi Resmi (Prompt 2G.2W)                      |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| R1 | Klaim bahwa Lapisan Batas SMC Gagal Uji       | Salah premis; matriks terbobot Phi^-1 A_s Phi terbukti      | DITOLAK: Nagumo lolos 100% pada seluruh 6 sumbu, bahkan     |
|    | Subtangensialitas Nagumo                      | strictly diagonally dominant; robust margin tetap positif   | dengan lag aktuator: Delta_{i,robust} in [+0.499, +28.365] |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| R2 | Asumsi Bahwa Kotak Hiper-Persegi Panjang      | Medan vektor dVs/dt < 0 di luar B_Phi^* tidak menjamin      | DITOLAK & DIKOREKSI: Invarian positif sejati dibuktikan    |
|    | B_Phi^* Otomatis Invarian Positif             | lintasan tidak keluar dari sudut/rusuk kotak;               | via Level-Set Ellipsoid E_UUB = {s: Vs <= c_UUB}           |
|    |                                               | batas level set Lyapunov Vs adalah elipsoid, bukan kotak    | dengan c_UUB = 0.379527 J (20% dist), 0.344685 J (obs dist)|
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| R3 | Angka Momen Pemulih Pitch "+0.0423 Nm"        | Angka tersebut merupakan aproksimasi kasar draf lama yang   | DIHAPUS RESMI: Digantikan secara permanen oleh nilai       |
|    |                                               | tidak konsisten dengan zg * W * sin(theta_ss)               | eksak +0.04182 Nm (0.04182324 Nm)                          |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| R4 | Klaim Residu Pitch PID "+1.0622 deg" Sebagai  | Integrator tidak pernah mengalami clamping (max |z5| = 1.06 | DITOLAK: Dibuktikan sebagai proses transient unwinding     |
|    | Kegagalan Aksi Integral / Bias Permanen       | rad*s < 5.0) dan terus mengosongkan muatan (1.05 -> 0.33)   | lambat loop tertutup yang belum selesai pada t = 30 s      |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| R5 | Klaim Konstanta Waktu Peluruhan PID = 16.0 s  | Nilai K_p / K_i = 16.0 s adalah controller zero open-loop,  | DITOLAK: Digantikan oleh kutub dominan sejati loop         |
|    |                                               | bukan kutub sistem loop tertutup yang menyertakan K_hydro   | tertutup p_4 = -0.04976 rad/s (tau sejati = 20.10 s)       |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| R6 | Asimetri Alokasi Pendorong Vertikal           | Rekonstruksi TAM membuktikan T * f_hover menghasilkan momen | DITOLAK: Dibuktikan alokasi vertikal simetris murni        |
|    | sebagai Penyebab Residu Pitch                 | pitch tepat -6.94e-18 Nm =~ 0.0000 Nm                       | tanpa momen parasitik (tau_M = 0.0000 Nm)                  |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| R7 | Kenaikan Semu RMS HF LQR Domain Waktu         | Sinyal aktuator fisik diredam low-pass filter; kenaikan     | DITOLAK SEBAGAI FENOMENA FISIK: Diklasifikasikan sebagai   |
|    | Menjadi 0.0015 N                              | semu adalah ringing endpoint Heaviside dari filtfilt        | artefak batas pemrosesan sinyal digital; Welch valid       |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
| R8 | Klaim Penolakan Arus Laut Terbukti Empiris    | Simulasi S1_v2 dieksekusi pada air tenang (current = 0);   | DITOLAK: Ruang lingkup S1_v2 ditegaskan sebagai tolok      |
|    | pada Tolok Ukur S1_v2                         | tidak ada arus laut dinamis yang diinjeksikan               | ukur air tenang; keunggulan arus adalah potensi teoretis   |
+----+-----------------------------------------------+-------------------------------------------------------------+------------------------------------------------------------+
```

---

## 4. PERNYATAAN PENUTUP INTEGRITAS AKADEMIK

Register Bukti Ilmiah Prompt 2G.2W ini secara resmi mengikat seluruh naskah manuskrip jurnal, ringkasan eksekutif, materi presentasi, dan artefak repositori. Setiap pernyataan atau angka terdahulu yang bertentangan dengan klasifikasi di atas dinyatakan batal demi hukum akademik dan tidak memiliki kekuatan pembuktian dalam penelitian ini.

**Status Sertifikasi:** `ACADEMICALLY FROZEN & SCIENTIFICALLY SIGNED-OFF`  
**Otoritas:** Multidisciplinary Senior Research Engineering Audit Team  
**Tanggal Verifikasi:** 19 November 2026
