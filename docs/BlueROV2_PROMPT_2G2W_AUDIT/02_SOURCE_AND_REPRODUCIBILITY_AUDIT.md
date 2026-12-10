# FINAL SOURCE CODE, REPOSITORY & DATASET REPRODUCIBILITY AUDIT (PROMPT 2G.2W)

**Project:** 6-DOF BlueROV2 Heavy Comparative Control Research Suite  
**Authoritative Baseline Commit:** `dce1ffe46c976997f795b80ed58aa45131529728`  
**Git Branch:** `main`  
**Working Repository Path:** `~/Documents/mantrarov_ws`  
**Classification:** READ-ONLY FORENSIC REPRODUCIBILITY AUDIT & DATASET INTEGRITY VERIFICATION  
**Audit File Location:** `~/Documents/BlueROV2_PROMPT_2G2W_AUDIT/02_SOURCE_AND_REPRODUCIBILITY_AUDIT.md`  

---

## EXECUTIVE SUMMARY

Laporan ini menyajikan hasil audit forensik menyeluruh terhadap repositori Git, pohon komit (*git tree*), modul kode sumber Python, berkas dataset historis, serta rangkaian pengujian otomatis (*automated test suite*).

Audit Prompt 2G.2W secara definitif menetapkan:
1. **Verifikasi Integritas Git Commit:**  
   Pohon repositori berakar pada komit resmi `dce1ffe46c976997f795b80ed58aa45131529728` pada cabang `main`. Status repositori terjaga dalam mode *read-only* tanpa perintah destruktif (`git reset`, `git clean`).
2. **Rekonsiliasi Modul Sumber yang Hilang pada Prompt 2G.2V:**  
   Modul [`control_benchmarks/trajectory_generator.py`](../../control_benchmarks/trajectory_generator.py) (5,125 B, SHA-256 `4f05ed63...`) dan [`control_benchmarks/benchmark_metrics.py`](../../control_benchmarks/benchmark_metrics.py) (10,119 B, SHA-256 `9370b1fb...`) yang sebelumnya tidak terdaftar pada tabel hash Prompt 2G.2V kini telah **direkonsiliasi dan dimasukkan kembali secara formal** ke dalam register sumber terverifikasi.
3. **Verifikasi Validitas Numerik 6 Dataset Tolok Ukur S1_v2:**  
   Keenam berkas CSV historis terbukti identik $100\%$ dengan hash SHA-256 resmi, memiliki dimensi seragam $1501 \times 62$, bebas dari nilai hilang (`NaN`), bebas dari nilai divergen (`Inf`), bebas dari stempel waktu ganda (*duplicate timestamps*), dan memiliki interval waktu konstan $\Delta t = 0.020000\text{ s}$ dari $t = 0.00\text{ s}$ hingga $t = 30.00\text{ s}$.
4. **Sertifikasi Suite Uji Regresi Matematis (76/76 PASS):**  
   Seluruh 10 berkas pengujian independen berhasil dieksekusi secara deterministik dengan hasil **76 passed in 1.96s**, memverifikasi keterbukaan dan integritas ilmiah repositori.

---

## 1. REPOSITORY & RUNTIME ENVIRONMENT SPECIFICATION

```
+--------------------------+------------------------------------------------------------+
| Parameter Sistem         | Nilai Terverifikasi Deterministik                          |
+--------------------------+------------------------------------------------------------+
| Operating System         | Linux (Ubuntu 22.04.5 LTS, x86_64, Kernel 6.8.0-49-generic)|
| Python Interpreter       | Python 3.10.12 (GCC 11.4.0, 64-bit)                       |
| NumPy Version            | 1.24.4                                                     |
| SciPy Version            | 1.8.0                                                      |
| Pytest Test Framework    | 6.2.5 (pluggy 0.13.0, py 1.10.0)                           |
| Colcon Core              | 0.21.3                                                     |
| Authoritative Git Commit | dce1ffe46c976997f795b80ed58aa45131529728                   |
| Authoritative Git Branch | main                                                       |
| Repository Root          | ~/Documents/mantrarov_ws                       |
| PYTHONPATH Standard      | ~/Documents/mantrarov_ws                       |
+--------------------------+------------------------------------------------------------+
```

---

## 2. SHA-256 REGISTRY: 8 MODUL SUMBER BENCHMARK LENGKAP

Tabel berikut merekonsiliasi seluruh 8 modul Python yang bertanggung jawab secara fungsional terhadap pembangkitan lintasan, pemodelan fisik Fossen, alokasi aktuator, eksekusi kontroler, pencatatan data, dan evaluasi metrik:

```
+----+-----------------------------------+----------+------------------------------------------------------------------+--------------------------------------------------------+
| No | Modul Kode Sumber                 | Ukuran   | SHA-256 Checksum Hash                                            | Tanggung Jawab Fungsional                              |
+----+-----------------------------------+----------+------------------------------------------------------------------+--------------------------------------------------------+
| 1  | fossen_benchmark_plant.py         | 14,984 B | acc29347b66b58b03566cd354d504d0d42689e3187fad821e57f72dc87cef370 | Model Fossen 6-DOF, Coriolis, Redaman, Restoring, RK4  |
| 2  | controllers_6dof_suite.py         | 25,846 B | 317e97744f92546b62b1a2525194f6874a5e4461a14c72dbeb59faab515fab52 | Implementasi 6 kontroler (PID, LQR, LQRI, SMC, MB, FF) |
| 3  | control_allocation.py             |  4,480 B | c96b8a12bbbf3b60c8b28e736b83587610666106b5460397c66192300f157d2d | Alokasi pendorong 8-kanal via Moore-Penrose T^dagger   |
| 4  | actuator_model.py                 |  3,468 B | 4030e59a95dd90642365984f82ee9f5e34cdcd735915d69a96b556271b09b304 | Model aktuator low-pass filter orde-1 (tau_m = 0.05 s) |
| 5  | benchmark_runner.py               | 11,021 B | 5a80c047dbe135d1f76644f3102a8011a5099cd49c316d2b62e04a60427241e4 | Runner simulasi loop tertutup dan integrasi komponen   |
| 6  | benchmark_logger_csv.py           |  7,265 B | 570696fc9c448c23e8fec3348a62f5c7865a476205677dcce907dae51da05e72 | Pencatat telemetri simulasi 62-kolom ke berkas CSV     |
| 7  | trajectory_generator.py           |  5,125 B | 4f05ed63bb3148fb3c7af958631fd53b61b73d3db40606b915af7a578351cf4c | Generator lintasan C2-kontinu quintic smoothstep (RECON)|
| 8  | benchmark_metrics.py              | 10,119 B | 9370b1fb4330757b4f9a53d3fb5dbef94fd29c2b0205282b3ed196190e5b9e99 | Evaluator metrik kuantitatif 4 kategori (RECONCILED)   |
+----+-----------------------------------+----------+------------------------------------------------------------------+--------------------------------------------------------+
```

---

## 3. SHA-256 & NUMERICAL INTEGRITY: 6 DATASET IMMUTABLE (S1_v2)

Setiap berkas CSV diinspeksi secara biner dan numerik:

```
+----------------------------+-------------+------------------------------------------------------------------+-----------+----------------+----------+------+------+
| Nama Berkas Dataset CSV    | Ukuran      | SHA-256 Checksum Hash                                            | Dimensi   | Rentang Waktu  | Dt Step  | NaNs | Infs |
+----------------------------+-------------+------------------------------------------------------------------+-----------+----------------+----------+------+------+
| S1_v2_pid.csv              | 1,641,908 B | 2f2cf18cceadba1605312e66507b9df5686498b558e861a84e7059048b2ede71 | 1501 x 62 | [0.00, 30.00] s| 0.0200 s | False| False|
| S1_v2_lqr.csv              | 1,666,406 B | 6b3baa31c3fde2cfad14a16ccf4b41f45dbf89e1f3f67a19318d7290596d3b51 | 1501 x 62 | [0.00, 30.00] s| 0.0200 s | False| False|
| S1_v2_lqri.csv             | 1,642,106 B | eb1a8e861d2098c8ca424a10d2e7d2e2e1e1fa0b8ddda21396e7d520d5805a61 | 1501 x 62 | [0.00, 30.00] s| 0.0200 s | False| False|
| S1_v2_smc.csv              | 1,683,406 B | 0482fdb7c8718d257df2fad0bfb8eeebed92341cdda2dc53a5f5cae7c5199422 | 1501 x 62 | [0.00, 30.00] s| 0.0200 s | False| False|
| S1_v2_mb_pid.csv           | 1,683,604 B | 9b6e20aa283c1f0c808b461508370051ad46c7bcb4fc29628dac18bda960702e | 1501 x 62 | [0.00, 30.00] s| 0.0200 s | False| False|
| S1_v2_proposed_ff_lqri.csv | 1,680,461 B | 600a09807b4842d7807d0802dc25538dc03a14585e60fcd7876f299bebf6d8dd | 1501 x 62 | [0.00, 30.00] s| 0.0200 s | False| False|
+----------------------------+-------------+------------------------------------------------------------------+-----------+----------------+----------+------+------+
```

**Temuan Forensik Integritas Data:**
- Seluruh 6 dataset cocok $100\%$ dengan hash otoritatif yang ditetapkan pada Master Execution Prompt.
- Seluruh stempel waktu bersifat monoton naik secara tegas ($t_{k} - t_{k-1} = 0.020000\text{ s} \pm 10^{-12}\text{ s}$).
- Tidak ditemukan baris ganda (*duplicate rows*), rekaman tidak lengkap, atau diskontinuitas numerik.

---

## 4. SHA-256 REGISTRY: 10 BERKAS UJI REGRESI PYTEST

```
+----+-----------------------------------+----------+------------------------------------------------------------------+------------------+
| No | Nama Berkas Pengujian Pytest      | Ukuran   | SHA-256 Checksum Hash                                            | Status Eksekusi  |
+----+-----------------------------------+----------+------------------------------------------------------------------+------------------+
| 1  | test_benchmark_readiness.py       | 12,835 B | 3657814643c4b52ed89b08cace011339f14601e8d23c8771ceac248c190d198f | 9/9 PASSED       |
| 2  | test_control_suite.py             |  7,804 B | 577c332d4f9815fc4782a0ec31a07b2b39d8ba28da6aa67c2ed1282752d6e336 | 6/6 PASSED       |
| 3  | test_controllers.py               |  3,420 B | cf6e4a7cd0c4186c14104215acf6493c8d7a0a8cf705c73a80617b11c80da5ec | 12/12 PASSED     |
| 4  | test_final_mathematical_gate.py   | 18,478 B | 557187057cb2ad072be2fd3ff1e1296b3ef9ff7fec8c28bb096f9109926a658c | 10/10 PASSED     |
| 5  | test_fossen_model.py              |  6,516 B | 1e5f94239dd7abcb28a72b0b253a6c7745aed0ab512bbf591ac50ff158eba0f0 | 7/7 PASSED       |
| 6  | test_frames.py                    |  5,186 B | 221618949443a000f220d90686536119f6eb2fd29fe62c060f024407a4c8a174 | 5/5 PASSED       |
| 7  | test_lqr.py                       |  3,537 B | 129e916eaa18473943ae7ccb402b24b1a26408aa793b573576c7e9fabaab5b73 | 2/2 PASSED       |
| 8  | test_prompt2d_regression.py       | 17,774 B | 6d1dfec132208a274510c16f6f02b49553415d644432191cf10e99fdc4167e2e | 11/11 PASSED     |
| 9  | test_prompt2g_regression.py       |  3,388 B | 4f313f75e2407e5393ca92fec9a2744bdfa8c908ec66bfe1916e8abed09b0aa3 | 9/9 PASSED       |
| 10 | test_thruster_allocation.py       |  4,295 B | 865173685bc5ce1ec39a2f409e56c05214f92fbf69d7db30a31d24ba8878423e | 5/5 PASSED       |
+----+-----------------------------------+----------+------------------------------------------------------------------+------------------+
```

Hasil verifikasi eksekusi pytest: **`76 passed in 1.96s`** (Log mentah tersimpan pada [`08_TEST_EXECUTION_LOG_2G2W.txt`](08_TEST_EXECUTION_LOG_2G2W.txt)).

---

## 5. KESIMPULAN REPRODUSIBILITAS

Integritas repositori, keterlacakan data historis S1_v2, dan validitas seluruh modul sumber telah tersertifikasi $100\%$ tanpa ada anomali atau modifikasi ilegal.
