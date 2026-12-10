#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator Otomatis Research Report Pemilihan Kendali 6-DOF MANTRA ROV (Bab 1 - Bab 8)
Menghasilkan (tanpa menimpa dokumen lama):
  1. ./docs/RESEARCH_REPORT_PEMILIHAN_KENDALI_6DOF_MANTRA_ROV.md
  2. ./docs/RESEARCH_REPORT_PEMILIHAN_KENDALI_6DOF_MANTRA_ROV.docx
  3. ./docs/RESEARCH_REPORT_PEMILIHAN_KENDALI_6DOF_MANTRA_ROV.pdf (via LibreOffice headless)

Catatan: Jika 3 screenshot SIL 4-Waypoint sudah disimpan di ./control_benchmarks/figures/ dengan nama:
  - sil_01_cascaded_pid.png
  - sil_02_lqri_18st.png
  - sil_03_proposed_ff_lqri.png
jalankan ulang skrip ini untuk menyematkan ketiganya secara otomatis ke Subbab 5.3!
"""

import csv
import json
import os
import subprocess
import docx
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

DOCS_DIR = os.path.dirname(os.path.abspath(__file__))
WS_DIR = os.path.abspath(os.path.join(DOCS_DIR, ".."))
FIG_DIR = os.path.join(WS_DIR, "control_benchmarks", "figures")
DATA_DIR = os.path.join(WS_DIR, "control_benchmarks", "data", "six_controllers_full")

MD_OUT = os.path.join(DOCS_DIR, "RESEARCH_REPORT_PEMILIHAN_KENDALI_6DOF_MANTRA_ROV.md")
DOCX_OUT = os.path.join(DOCS_DIR, "RESEARCH_REPORT_PEMILIHAN_KENDALI_6DOF_MANTRA_ROV.docx")
PDF_OUT = os.path.join(DOCS_DIR, "RESEARCH_REPORT_PEMILIHAN_KENDALI_6DOF_MANTRA_ROV.pdf")


def load_sil_metrics():
    sil_json = os.path.join(DATA_DIR, "sil_3modes_sadeng_metrics.json")
    if os.path.isfile(sil_json):
        try:
            with open(sil_json, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None
    return None


def build_markdown_content():
    sil_data = load_sil_metrics()
    sil_md_block = ""
    if sil_data and "runs" in sil_data:
        rows_md = []
        for r in sil_data["runs"]:
            rows_md.append(
                f"| **{r['label']}** | {r['lap_duration_s']:.1f} s | {r['cte_cruise_rmse_m']:.3f} m | "
                f"{r['depth_rmse_m']:.3f} m | {r['hold_depth_mean_m']:.3f} m | "
                f"{r['hold_roll_mean_deg']:+.2f}° / {r['hold_pitch_mean_deg']:+.2f}° | {r['avoidance_note']} |"
            )
        sil_md_block = (
            "\n**Tabel 5.2 — Rekapitulasi Telemetri Uji SIL 4-Waypoint Pantai Sadeng (`Fx = 2,0 N, Fy = 6,0 N`):**\n\n"
            "| Hukum Kendali (`LAW`) | Durasi 1 Putaran | RMSE Lintas Jalur Lurus | RMSE Kedalaman (`3,0 m`) | Kedalaman Saat `3D HOLD` | Sikap `ROL / PIT` Saat `3D HOLD` | Perilaku Hindar `Kapal_Selam` |\n"
            "| :--- | :---: | :---: | :---: | :---: | :---: | :--- |\n"
            + "\n".join(rows_md)
            + "\n\n"
            "![SIL 1 Cascaded PID](../control_benchmarks/figures/sil_01_cascaded_pid.png)\n\n"
            "![SIL 2 LQR-I 18-State](../control_benchmarks/figures/sil_02_lqri_18st.png)\n\n"
            "![SIL 3 Proposed FF + LQR-I](../control_benchmarks/figures/sil_03_proposed_ff_lqri.png)\n"
        )
    else:
        sil_md_block = (
            "\n> **[SLOT SCREENSHOT SIL 1 — BASELINE `CASCADED PID`]**  \n"
            "> *Berkas target:* `./control_benchmarks/figures/sil_01_cascaded_pid.png`\n\n"
            "> **[SLOT SCREENSHOT SIL 2 — `LQR-I (18-ST)`]**  \n"
            "> *Berkas target:* `./control_benchmarks/figures/sil_02_lqri_18st.png`\n\n"
            "> **[SLOT SCREENSHOT SIL 3 — PENGENDALI JUARA `FF + LQR-I`]**  \n"
            "> *Berkas target:* `./control_benchmarks/figures/sil_03_proposed_ff_lqri.png`\n"
        )
    return """# LAPORAN PENELITIAN REKAYASA SISTEM KENDALI WAHANA BAWAH AIR
## Evaluasi Komparatif 6 Arsitektur Kendali 6-DOF (Protokol MIL S1–S9 & Validasi SIL 4-Waypoint Pantai Sadeng) pada Wahana MANTRA BlueROV2 Heavy

**Peneliti / Penyusun:** Muhammad Syaamil Robbani  
**Platform Wahana:** BlueROV2 Heavy Configuration (8 Thruster T200 Vectored + Vertikal, 6-DOF Penuh)  
**Rujukan Model Fisik Primer:** Chu-Jou Wu (Flinders University, 2018) & Thor I. Fossen (Wiley, 2021)  
**Tanggal Laporan:** 30 November 2026  

---

## BAB 1. PENDAHULUAN, PETA METODOLOGI 9 TAHAP & HIPOTESIS

### 1.1 Latar Belakang & Rumusan Masalah
Operasi survei dan inspeksi bawah air oleh wahana *Remotely Operated Vehicle* (ROV) kelas observasi-kerja ringan seperti **MANTRA BlueROV2 Heavy** di perairan pesisir selatan Jawa—khususnya **Perairan Pantai Sadeng, Gunungkidul**—menghadapi empat tantangan fisik utama yang saling terkait:
1. **Ketiadaan Sinyal GPS Bawah Air & Gangguan Arus Pesisir:** Arus bawah permukaan (*subsea current* sekitar $0{,}25\text{–}0{,}40\text{ m/s}$) serta fluktuasi orbital gelombang secara kontinu mendorong bodi wahana keluar dari lintasan survei.
2. **Gaya Apung Positif Pasif ($\Delta B = +2{,}0\text{ N}$):** Dengan berat $W = 112{,}8\text{ N}$ dan gaya apung $B = 114{,}8\text{ N}$, wahana dirancang mengapung pasif saat darurat (*fail-safe*), namun menuntut dorongan vertikal tunak ke bawah agar mampu mengunci kedalaman secara presisi tanpa *steady-state offset*.
3. **Kopling Nonlinier Inersia–Coriolis & Efek Bandul Hidrostatik:** Jarak pusat gravitasi terhadap pusat apung ($z_g = +0{,}02\text{ m}$) menciptakan momen pemulih pasif pada sumbu *roll* dan *pitch* dengan redaman hidrodinamika alami yang sangat tipis, serta kopling silang ketika wahana bermanuver serentak di 6 derajat kebebasan (*6-DOF*).
4. **Batas Fisik & Kesehatan Mekanikal 8 Thruster T200:** Setiap aktuator dibatasi pada rentang gaya $[-40{,}0, +40{,}0]\text{ N}$ dengan konstanta waktu dinamika propulsi $\tau_m = 0{,}05\text{ s}$. Hukum kendali yang agresif namun kasar (memicu osilasi frekuensi tinggi atau *chattering*) berisiko memanaskan *Electronic Speed Controller* (Basic ESC 30A) dan mempercepat keausan segel mekanis motor bawah air.

Oleh sebab itu, pemilihan arsitektur kendali untuk MANTRA ROV tidak boleh didasarkan pada akurasi jejak matematis semata, melainkan harus dievaluasi secara adil antara **ketepatan pelacakan arus, ketahanan terhadap ketidakpastian parameter, dan kehalusan kerja aktuator**.

### 1.2 Peta Metodologi 9 Tahap (Kerangka Verifikasi *X-in-the-Loop*)
Riset kendali ini disusun dalam satu pipa verifikasi bertingkat dari ranah matematika murni hingga kesiapan uji kolam:

| Fase V&V | Tahap | Fokus Rekayasa | Status Capaian |
| :--- | :---: | :--- | :---: |
| **Fase A — Model-in-the-Loop (MIL)** | **Tahap 1** | Pemodelan fisik nonlinier 6-DOF Fossen & matriks alokasi 8 thruster | **Tuntas (Terverifikasi)** |
| **Fase A — Model-in-the-Loop (MIL)** | **Tahap 2** | Linearisasi kesetimbangan *hover* menjadi ruang keadaan 12-state & 18-state | **Tuntas (Terverifikasi)** |
| **Fase A — Model-in-the-Loop (MIL)** | **Tahap 3** | Audit kesehatan bodi, aktuator & sensor (*poles*, *controllability*, *observability*) | **Tuntas (Terverifikasi)** |
| **Fase A — Model-in-the-Loop (MIL)** | **Tahap 4** | Penyiapan penapis *Extended Kalman Filter* (EKF) pada lup tertutup | **Tuntas (Terverifikasi)** |
| **Fase A — Model-in-the-Loop (MIL)** | **Tahap 5** | Generator trajektori *Quintic Smoothstep* & implementasi 6 kontroler + pengaman | **Tuntas (Laporan Ini)** |
| **Fase A — Model-in-the-Loop (MIL)** | **Tahap 6** | Penyetelan parameter adil (*Bryson's Rule*, *anti-windup*, *blind current*) | **Tuntas (Laporan Ini)** |
| **Fase A — Model-in-the-Loop (MIL)** | **Tahap 7** | Uji tanding protokol `S1`–`S9` (termasuk 360-run Monte Carlo) & pemilihan juara | **Tuntas (Laporan Ini)** |
| **Fase B — Validasi Realita XIL** | **Tahap 8** | Integrasi kendali juara ke SIL ROS 2 + Gazebo Harmonic + ArduSub + MOOS-IvP (4 Waypoint Sadeng) | **Tuntas (Bukti SIL Tertanam)** |
| **Fase B — Validasi Realita XIL** | **Tahap 9** | Pengujian *Hardware-in-the-Loop* Pixhawk/Navigator & SOP komisioning bertahap di kolam uji | **Rencana & SOP Siap (Bab 7)** |

### 1.3 Hipotesis Pengujian
1. **H1 (Kegagalan Kendali Tanpa Aksi Integral):** `Standard 12-State LQR` mampu menstabilkan wahana di air tenang dengan bantuan *trim* hidrostatik, tetapi akan mengalami galat posisi tunak (*steady-state drift*) yang besar ketika dikenai arus Pantai Sadeng maupun pergeseran massa/redaman wahana.
2. **H2 (Sinergi *Feedforward* Nonlinier + LQR-I 18-State):** Penambahan 6 state integral pada `18-State LQR-I` menghilangkan galat tunak, namun kombinasi *feedforward* dinamika invers Fossen di depan `LQR-I` (**`Proposed FF + LQR-I`**) akan memangkas galat transien dan *overshoot* secara drastis tanpa mengorbankan kehalusan aktuator.
3. **H3 (Dilema Akurasi vs *Chattering* pada SMC):** `Model-Based SMC` akan menghasilkan galat pelacakan paling kecil secara matematis pada kondisi ideal, tetapi sensitivitas *gain switching* terhadap derau sensor realistis (`S8`) akan melipatgandakan laju kejut gaya thruster (*slew rate*) dibandingkan arsitektur kontinu.

---

## BAB 2. RINGKASAN EKSEKUTIF

Berdasarkan pengujian komparatif menyeluruh terhadap **6 arsitektur sistem kendali 6-DOF** pada wahana BlueROV2 Heavy melintasi **8 skenario deterministik (`S1`–`S8`)** dan **360 simulasi acak Monte Carlo (`S9`, 60 run berpasangan per kontroler)** di bawah standar keadilan ketat (*unmeasured blind current*, RK4 $50\text{ Hz}$, saturasi $\pm 40\text{ N}$, dinamika motor $\tau_m = 0{,}05\text{ s}$), diperoleh keputusan rekayasa utama berikut:

1. **Pengendali Utama Terpilih (Juara Umum Rekayasa): `Proposed Fossen Feedforward + 18-State LQR-I` (`proposed_ff_lqri`)**
   - **Status Optimasi Multi-Objektif:** Terbukti berada pada garis depan **Pareto-Optimal (`YA`)** antara ketelitian posisi dan kehalusan sinyal aktuator, serta mendominasi `Model-Based PID` secara langsung pada kedua sumbu tersebut sekaligus.
   - **Empat Bukti Kuantitatif Utama:**
     - **Akurasi Arus Pantai Sadeng (`S3`, $0{,}25\text{ m/s}$):** Meraih `RMSE 3D = 0,0578 m` ($5{,}8\text{ cm}$) dengan **galat tunak (*steady-state error*) nyaris nol mutlak `0,0001 m` (`0,1 mm`)**—memangkas galat `18-State LQR-I` murni sebesar **75,6%** (`0,2366 m` $\rightarrow$ `0,0578 m`) dan lebih unggul **100× lipat** dalam ketepatan tunak dibanding `Model-Based PID` (`11,9 mm`).
     - **Respon Transien Cepat & Teredam (`S1`):** Menekan *overshoot* kedalaman dari `12,27%` (pada `LQR-I` murni) menjadi hanya **`1,13%`** dan memangkas waktu tunak (*settling time*) hampir separuhnya (`10,34 s` $\rightarrow$ **`5,32 s`**).
     - **Ketahanan Statistik Monte Carlo 60-Run (`S9`):** Tingkat kelulusan **`100,0%`** dengan batas kasus terburuk persentil ke-95 terbaik di kelas aktuator aman (**`P95 = 0,2175 m`** vs `MB-PID 0,2482 m` dan `PID 0,3183 m`) serta rerata galat tunak hanya `5,8 mm`.
     - **Kesehatan Aktuator & Kekebalan Derau Sensor (`S8`):** Bebas saturasi (**`0,00%`**) dengan laju perubahan gaya yang sangat halus (**`RMS Slew Rate = 2,684 N/s`**)—**`10,7 kali lipat lebih halus`** daripada `Model-Based SMC` (`28,743 N/s`) dan `33%` lebih tenang dibanding `Model-Based PID` (`4,000 N/s`).

2. **Klasifikasi Kelayakan 5 Pengendali Pembanding:**
   - **Cadangan Terbaik Kedua:** `Nonlinear Model-Based PID (Wu 2018)` (`NOPI = 0,2511`, lulus Monte Carlo `100%`, unggul tipis pada lintasan heliks `S6 = 0,1311 m`), direkomendasikan sebagai kontroler cadangan berbasis struktur PID.
   - **Tidak Direkomendasikan untuk Operasi Harian (Risiko *Chattering*):** `Model-Based SMC` meskipun meraih RMSE terkecil (`0,0353 m`), mengalami ledakan *chattering* `28,743 N/s` saat terpapar derau sensor `S8`.
   - **Gugur Kelayakan Misi Berarus:** `Standard 12-State LQR` gagal menahan arus dan ketidakpastian parameter (`RMSE S7 = 1,6434 m`, hanya lulus `21,7%` pada Monte Carlo).
   - **Baseline Konvensional:** `Conventional 6-DOF PID` dan `18-State LQR-I` lulus `100%` uji kestabilan, namun memiliki galat transien 2 hingga 4 kali lebih besar dibandingkan `Proposed FF + LQR-I`.

3. **Kesiapan Integrasi SIL (Gazebo Harmonic + ArduSub + MOOS-IvP):**
   - Ketiga hukum kendali representatif (`CASCADED PID`, `LQR-I 18-ST`, dan `FF + LQR-I`) telah ditanamkan secara *live-selectable* pada jembatan kendali ROS 2 dan konsol industri `dashboard_control.py`, dilengkapi pembekuan memori integral otomatis saat *obstacle avoidance* serta stabilisasi sikap `STABILIZE` $400\text{ Hz}$ pada mode `3D HOLD`.

---

## BAB 3. PEMODELAN FISIK, *STATE-SPACE* & AUDIT KESEHATAN SISTEM

### 3.1 Ringkasan Plant Nonlinier 6-DOF & Alokasi 8 Thruster (Tahap 1)
Dinamika wahana dirumuskan dalam konvensi SNAME menggunakan kerangka inersia **North-East-Down (NED)** untuk vektor posisi-sikap $\boldsymbol{\eta} = [x, y, z, \phi, \theta, \psi]^T$ dan kerangka bodi **Forward-Right-Down (FRD)** untuk kecepatan $\boldsymbol{\nu} = [u, v, w, p, q, r]^T$:
$$(\mathbf{M}_{RB} + \mathbf{M}_A)\dot{\boldsymbol{\nu}} + \mathbf{C}_{RB}(\boldsymbol{\nu})\boldsymbol{\nu} + \mathbf{C}_A(\boldsymbol{\nu}_r)\boldsymbol{\nu}_r + \mathbf{D}(\boldsymbol{\nu}_r)\boldsymbol{\nu}_r + \mathbf{g}(\boldsymbol{\eta}) = \boldsymbol{\tau} + \mathbf{M}_A\dot{\boldsymbol{\nu}}_c^b$$
di mana $\boldsymbol{\nu}_r = \boldsymbol{\nu} - \boldsymbol{\nu}_c^b$ adalah kecepatan relatif terhadap arus laut irrotasional. Parameter fisik mengacu pada identifikasi eksperimental Chu-Jou Wu (2018) untuk konfigurasi **BlueROV2 Heavy**:
- ** Inersia & Hidrostatik:** $m = 11{,}5\text{ kg}$, $W = 112{,}8\text{ N}$, $B = 114{,}8\text{ N}$ (apung bersih $+2{,}0\text{ N}$ ke atas sehingga pada kondisi datar $g_z = -(W-B) = +2{,}0\text{ N}$), $\mathbf{r}_g = [0, 0, 0{,}02]^T\text{ m}$, $\mathbf{r}_b = \mathbf{0}$, dan momen inersia utama $I_x = I_y = I_z = 0{,}16\text{ kg}\cdot\text{m}^2$.
- **Massa Tambahan (*Added Mass*):** $\text{diag}(5{,}5,\; 12{,}7,\; 14{,}57,\; 0{,}12,\; 0{,}12,\; 0{,}12)$ dalam satuan SI.
- **Redaman Hidrodinamika:** Kombinasi redaman viskos linier $\mathbf{D}_L = \text{diag}(4{,}03,\; 6{,}22,\; 5{,}18,\; 0{,}07,\; 0{,}07,\; 0{,}07)$ dan seret vorteks kuadratik $\mathbf{D}_{NL} = \text{diag}(18{,}18,\; 21{,}66,\; 36{,}99,\; 1{,}55,\; 1{,}55,\; 1{,}55)$.
- **Empat Asumsi Penyederhanaan Terukur:** (1) Bodi kaku simetris sehingga suku inersia silang diabaikan; (2) aliran arus laut diasumsikan irrotasional lokal; (3) kopling hidrodinamika off-diagonal orde tinggi diabaikan pada kecepatan jelajah rendah ($< 1\text{ m/s}$); dan (4) gaya gangguan kabel *tether* dimodelkan melalui skenario gangguan eksternal (`S2`).
- **Alokasi 8 Thruster ($\mathbf{T}_{6\times 8}$):** Empat thruster horizontal berkonfigurasi *vectored* $45^\circ$ (T1–T4) dan empat thruster vertikal (T5–T8) dipetakan memakai *Moore-Penrose pseudoinverse* $\mathbf{f}_{\text{cmd}} = \mathbf{T}^+\boldsymbol{\tau}_{\text{cmd}}$ dengan $\text{rank}(\mathbf{T}) = 6$ penuh dan bilangan kondisi baik ($\kappa = 8{,}364$), sehingga wahana *fully-actuated* di seluruh 6 sumbu.

### 3.2 Linearisasi Kesetimbangan *Hover* 12-State & Augmentasi 18-State (Tahap 2)
Untuk perancangan kendali optimal berbasis ruang keadaan, persamaan nonlinier dilinearisasi di sekitar titik setimbang *hover* diam ($\phi_0 = \theta_0 = 0$, $\boldsymbol{\nu}_0 = \mathbf{0}$) dengan kompensasi gaya apung statis $\boldsymbol{\tau}_0 = \mathbf{g}(\boldsymbol{\eta}_0) = [0, 0, +2{,}0\text{ N}, 0, 0, 0]^T$:
- **Konsekuensi Fisik Linearisasi:** Pada $\boldsymbol{\nu}_0 = \mathbf{0}$, turunan parsial suku Coriolis dan redaman kuadratik $\mathbf{D}_{NL}|\boldsymbol{\nu}_r|\boldsymbol{\nu}_r$ bernilai nol. Artinya, matriks dinamika linear $\mathbf{A}_{12\times 12}$ hanya melihat redaman linier $\mathbf{D}_L$ dan kekakuan hidrostatik $\mathbf{G} = \partial\mathbf{g}/\partial\boldsymbol{\eta}|_0$. Hal ini justru memberikan desain umpan balik yang aman (konservatif), karena di kecepatan nyata redaman kuadratik air menambah margin kestabilan pasif.
- **Kebutuhan Augmentasi 18-State (`LQR-I`):** Sistem 12-state ($\mathbf{x}_{12} = [\mathbf{e}_\eta^T, \tilde{\boldsymbol{\nu}}^T]^T$) hanya menghasilkan kendali proporsional-derivatif multivariabel tanpa memori masa lalu. Dengan menambahkan 6 state integral galat posisi/sikap $\dot{\mathbf{z}} = \mathbf{e}_b$, terbentuk ruang keadaan **18-state** ($\mathbf{x}_{18} = [\mathbf{e}_b^T, \mathbf{z}^T, \tilde{\boldsymbol{\nu}}^T]^T$) yang menjamin penolakan gangguan konstan secara asimtotik, dipadukan skema *back-calculation anti-windup* saat thruster menyentuh batas $\pm 40\text{ N}$.

### 3.3 Hasil Audit Kesehatan Sistem & Penapis EKF (Tahap 3 & Tahap 4)
Verifikasi numerik pada matriks ruang keadaan menghasilkan empat kesimpulan fondasi desain:
1. **Spektrum 12 *Open-Loop Poles* ($\lambda(\mathbf{A}_{12})$):**
   - Terdapat **4 nilai eigen tepat di titik asal ($\lambda = 0$)** yang bersesuaian dengan posisi translasi $(x, y, z)$ dan sudut hadap $(\psi)$—membuktikan secara matematis bahwa wahana tidak memiliki gaya pemulih posisi/kompas alami dan pasti hanyut tanpa lup tertutup.
   - Terdapat **4 nilai eigen riil negatif murni** dari redaman viskos translasi dan *yaw* ($\lambda_u = -0{,}237$, $\lambda_v = -0{,}257$, $\lambda_w = -0{,}199$, $\lambda_r = -0{,}250\text{ s}^{-1}$).
   - Terdapat **2 pasang kutub kompleks konjugat beredaman sangat rendah** pada dinamika terkopel *roll* ($\lambda_{\phi} = -0{,}128 \pm j\,2{,}86\text{ rad/s}$) dan *pitch* ($\lambda_{\theta} = -0{,}129 \pm j\,2{,}87\text{ rad/s}$, rasio redaman $\zeta \approx 4{,}5\%$) akibat efek bandul pusat berat $z_g = 2\text{ cm}$ di bawah pusat apung—menjelaskan mengapa wahana mudah mengayun miring bila *roll/pitch* tidak diredam aktif.
2. **Keterkendalian (*Controllability*):** Matriks keterkendalian Kalman mencapai pangkat penuh **`Rank = 12 / 12`** untuk sistem dasar dan **`Rank = 18 / 18`** untuk sistem teraugmentasi integral (lulus uji Popov-Belevitch-Hautus di seluruh mode).
3. **Keteramatan Sensor (*Observability*):**
   - Konfigurasi sensor **tanpa USBL** (hanya IMU + barometer kedalaman Bar30 + magnetometer + DVL) menghasilkan **`Rank = 10 / 12`**, karena DVL hanya mengukur kecepatan bodi $(u, v, w)$ sedangkan posisi absolut horizontal $(x, y)$ tetap tidak teramati (*unobservable*) sehingga integrasi kecepatan semata pasti mengalami *dead-reckoning drift*.
   - Penambahan referensi posisi absolut akustik **USBL** (atau lokalisasi visual/SLAM) memulihkan keteramatan penuh menjadi **`Rank = 12 / 12`**.
4. **Peran EKF pada Lup Tertutup:** Pada ranah MIL, EKF menyaring derau pengukuran sebelum masuk ke pengali matriks gain kontroler; sedangkan pada arsitektur SIL Gazebo/ArduSub, fungsi fusi keadaan didelegasikan langsung ke estimator industri **ArduSub `NavEKF3` (24-state)** yang menggabungkan IMU cepat $400\text{ Hz}$, barometer, kompas, dan *external vision/acoustic pose*.

---

## BAB 4. RANCANGAN 6 PENGENDALI, STRATEGI *TUNING* & PROTOKOL UJI

### 4.1 Perencana Jalur Gerak Halus (*Quintic Smoothstep*)
Memberikan perubahan target tangga (*hard step*) secara mendadak memaksa galat awal besar yang langsung menjenuhkan ke-8 thruster pada batas $\pm 40\text{ N}$. Oleh karena itu, modul `trajectory_generator.py` membangkitkan profil transisi polinomial orde lima (*Quintic Smoothstep*) terparameterisasi waktu ternormalisasi $\tau = (t - t_0)/T \in [0, 1]$:
$$s(\tau) = 10\tau^3 - 15\tau^4 + 6\tau^5, \quad \dot{s}(\tau) = \frac{30\tau^2 - 60\tau^3 + 30\tau^4}{T}, \quad \ddot{s}(\tau) = \frac{60\tau - 180\tau^2 + 120\tau^3}{T^2}$$
Polinomial ini menjamin kontinuitas kelas $C^2$ ($\dot{s}(0)=\dot{s}(1)=0$ dan $\ddot{s}(0)=\ddot{s}(1)=0$), sehingga aktuator berakselerasi lembut tanpa sentakan (*infinite jerk*) dan menyuplai tripel referensi konsisten $(\boldsymbol{\eta}_d, \boldsymbol{\nu}_d, \dot{\boldsymbol{\nu}}_d)$ bagi kontroler berbasis model.

### 4.2 Enam Arsitektur Pengendali & Parameter *Tuning* Terkunci (`controller_config.yaml`)
Keenam pengendali disetel menggunakan skala fisik seragam **Aturan Bryson (*Bryson's Rule*)** pada skenario kalibrasi `S0`, lalu **dibekukan (*frozen*)** untuk seluruh pengujian `S1`–`S9`. Demi menjamin keadilan mutlak, diterapkan standar **Arus Buta (*Unmeasured Blind Current*, `enable_current_feedforward: false`)**, artinya tidak ada satu pun kontroler yang diberi bocoran vektor kecepatan arus laut.

| No | ID & Nama Kontroler | Prinsip Kerja Inti | Parameter Tuning Terkunci `[x, y, z, roll, pitch, yaw]` | Mekanisme Pengaman |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **`pid`**<br>Conventional 6-DOF PID | Kendali SISO terpisah 6 kanal murni dari galat posisi/sudut tanpa model hidrodinamika maupun kompensasi apung. | `Kp = [40, 40, 60, 8, 8, 15]`<br>`Ki = [2.0, 2.0, 5.0, 0.5, 0.5, 1.0]`<br>`Kd = [25, 25, 35, 4, 4, 8]` | Klip integral `i_limit = [30,30,40,5,5,10]` + *Back-calc anti-windup* ($T_t=1{,}0\text{ s}$) |
| **2** | **`lqr`**<br>Standard 12-State LQR | Kendali optimal MIMO hasil persamaan Riccati (`CARE`) pada model linear *hover* ditambah kompensasi *trim* statis $+2{,}0\text{ N}$. | `Q_pos = [100, 100, 150, 30, 30, 60]`<br>`Q_vel = [15, 15, 25, 5, 5, 10]`<br>`R = [1, 1, 1, 1, 1, 1]` | *Equilibrium trim* hidrostatik aktif; tanpa state integral |
| **3** | **`lqri`**<br>18-State MIMO LQR-I | Augmentasi LQR MIMO dengan 6 state integral galat kerangka bodi untuk menolak gangguan konstan hingga galat tunak nol. | `Q_eb = [100, 100, 180, 30, 30, 60]`<br>`Q_z = [40, 40, 80, 10, 10, 20]`<br>`Q_nu = [15, 15, 25, 5, 5, 10]`, `R = diag(1)` | `z_limit = [20,20,30,5,5,10]` + *Back-calc anti-windup* ($T_t=1{,}0\text{ s}$) |
| **4** | **`smc`**<br>Model-Based 6-DOF SMC | Kendali kokoh nonlinier berbasis permukaan luncur $\mathbf{s} = \tilde{\boldsymbol{\nu}} + \boldsymbol{\Lambda}\mathbf{e}_b$ untuk memaksa trajektori tetap di rel terlepas dari gangguan. | `lambda = [1.5, 1.5, 2.0, 1.2, 1.2, 1.5]`<br>`K_smc = [15, 15, 25, 3, 3, 8]`<br>`phi = [0.10, 0.10, 0.10, 0.08, 0.08, 0.10]` | Fungsi saturasi lapisan batas kontinu $\text{sat}(\mathbf{s}/\boldsymbol{\phi})$ peredam *chattering* |
| **5** | **`mb_pid`**<br>Nonlinear Model-Based PID | Struktur PID nonlinier referensi virtual (Wu 2018 Subbab 6.2) yang mengompensasi gaya hidrostatik, Coriolis, dan redaman nominal. | `lambda = [1.2, 1.2, 1.8, 1.0, 1.0, 1.2]`<br>`Kd = [20, 20, 30, 3.5, 3.5, 7.0]`<br>`Ki = [1.5, 1.5, 3.0, 0.4, 0.4, 0.8]` | `i_limit = [20,20,30,5,5,8]` + *Back-calc anti-windup* ($T_t=1{,}0\text{ s}$) |
| **6** | **`proposed_ff_lqri`**<br>**Proposed Fossen FF + LQR-I** | Menggabungkan *feedforward* dinamika invers Fossen $\boldsymbol{\tau}_{\text{FF}}(\boldsymbol{\eta}_d, \boldsymbol{\nu}_d, \dot{\boldsymbol{\nu}}_d)$ dengan umpan balik optimal `18-State LQR-I`. | `Q_eb = [120, 120, 200, 35, 35, 70]`<br>`Q_z = [50, 50, 100, 10, 10, 25]`<br>`Q_nu = [18, 18, 28, 6, 6, 12]`, `R = diag(1)` | `z_limit = [20,20,30,5,5,10]` + *Back-calc anti-windup* ($T_t=1{,}0\text{ s}$), *blind current* |

### 4.3 Diagram Blok Sistem Kendali Usulan (`Proposed Fossen FF + 18-State LQR-I`)
![Diagram Blok Proposed FF + 18-State LQR-I](../control_benchmarks/figures/six_ctrl_07_block_diagram_ff_lqri.png)  
*Gambar 4.1 — Diagram blok arsitektur kendali usulan `Proposed Nonlinear Fossen Feedforward (FF) + 18-State LQR-I` pada wahana 6-DOF MANTRA BlueROV2 Heavy (selaras konvensi Wu 2018 Gambar 6.4 dan terverifikasi 100% terhadap `controllers_6dof_suite.py`).*

Alur sinyal lup tertutup pada Gambar 4.1 bekerja melalui empat mekanisme terpadu:
1. **Percabangan Referensi Halus (*Quintic Smoothstep*):** Generator lintasan kelas $C^2$ menyuplai $(\boldsymbol{\eta}_d, \dot{\boldsymbol{\eta}}_d, \ddot{\boldsymbol{\eta}}_d)$ ke dua jalur: (a) ke atas menuju blok **Fossen Nonlinear Feedforward** untuk menghitung gaya proaktif $\boldsymbol{\tau}_{\text{FF}} = \mathbf{M}\dot{\boldsymbol{\nu}}_d + \mathbf{C}_{RB}(\boldsymbol{\nu}_d)\boldsymbol{\nu}_d + \mathbf{C}_A(\boldsymbol{\nu}_d)\boldsymbol{\nu}_d + \mathbf{D}(\boldsymbol{\nu}_d)\boldsymbol{\nu}_d + \mathbf{g}(\boldsymbol{\eta}_d)$ tanpa bocoran arus (*blind current*), dan (b) lurus menuju penjumlah pertama ($\mathbf{e} = \boldsymbol{\eta}_d - \boldsymbol{\eta}$) lalu dipetakan ke kerangka bodi ($\mathbf{e}_b$) melalui kinematika invers $\mathbf{J}^{-1}(\boldsymbol{\eta})$ / $\text{diag}(\mathbf{R}^T(\boldsymbol{\Theta}), \mathbf{I}_3)$.
2. **Umpan Balik Optimal `18-State LQR-I` (`CARE`) & *Back-Calculation Anti-Windup*:** Galat bodi $\mathbf{e}_b$, state integral $\mathbf{z}_I$, dan umpan balik kecepatan bodi $\boldsymbol{\nu}$ membentuk aksi koreksi MIMO $\boldsymbol{\tau}_{\text{LQRI}} = \mathbf{K}_P\mathbf{e}_b + \mathbf{K}_I\mathbf{z}_I + \mathbf{K}_D(\boldsymbol{\nu}_d - \boldsymbol{\nu})$. Saat salah satu thruster T200 menyentuh batas $\pm 40\text{ N}$, selisih wrench aktual terhadap komando ($\Delta\boldsymbol{\tau} = \boldsymbol{\tau}_A - \boldsymbol{\tau}_{\text{cmd}}$) diumpanbalikkan melalui suku $+\frac{1}{T_t}\mathbf{K}_I^{-1}\Delta\boldsymbol{\tau}$ ($T_t = 1{,}0\text{ s}$) **langsung ke turunan integrator** ($\dot{\mathbf{z}}_I = \mathbf{e}_b + \frac{1}{T_t}\mathbf{K}_I^{-1}\Delta\boldsymbol{\tau}$) agar memori integral tidak mengalami *windup*.
3. **Alokasi Propulsi & Plant 6-DOF Fossen:** Total komando $\boldsymbol{\tau}_{\text{cmd}} = \boldsymbol{\tau}_{\text{FF}} + \boldsymbol{\tau}_{\text{LQRI}}$ didistribusikan oleh *Moore-Penrose pseudoinverse* $\mathbf{f} = \mathbf{T}^+\boldsymbol{\tau}_{\text{cmd}} \in \mathbb{R}^8$ menuju 8 thruster T200 ($\pm 40\text{ N}$, jeda motor $\tau_m = 0{,}05\text{ s}$). Gaya aktual $\boldsymbol{\tau}_A = \mathbf{T}\mathbf{f}_{\text{act}}$ berjumlah dengan gangguan eksternal arus Pantai Sadeng ($\boldsymbol{\tau}_{\text{dist}}$) sebelum diintegrasikan oleh dinamika kinetika Fossen ($\dot{\boldsymbol{\nu}} \rightarrow \boldsymbol{\nu}$) dan kinematika Euler ($\dot{\boldsymbol{\eta}} = \mathbf{J}(\boldsymbol{\eta})\boldsymbol{\nu} \rightarrow \boldsymbol{\eta}$).

### 4.4 Matriks Protokol Pengujian Bertingkat (MIL `S1`–`S9` & SIL 4-Waypoint)
Pengujian dirancang meningkat dari kondisi nominal hingga penyiksaan stokastik gabungan:
1. **Protokol MIL (`experiment_protocol_s1_s9.yaml`):**
   - **`S1` (Air Tenang — 30 s):** Transisi *quintic* ke $[2{,}0,\; 1{,}5,\; 2{,}5\text{ m},\; \psi=30^\circ]$ tanpa arus ($V_c = 0$).
   - **`S2` (Gangguan Gaya/Momen Bodi — 30 s):** Transisi `S1` ditambah beban konstan tak terukur $\boldsymbol{\tau}_{\text{dist}} = [15, -10, 8\text{ N}, 1, -1, 2\text{ N}\cdot\text{m}]$ (representasi tarikan *tether*/muatan asimetris).
   - **`S3` (Arus Konstan Pantai Sadeng — 30 s):** Melawan arus bawah permukaan $V_c = 0{,}25\text{ m/s}$ arah $45^\circ$ horizontal NED.
   - **`S4` (Arus Fluktuatif Gelombang — 40 s):** Arus berdenyut sinusoidal $V_c(t) = 0{,}25 + 0{,}025\sin(2\pi \cdot 0{,}05 t)\text{ m/s}$.
   - **`S5` (Step Serentak 6-DOF — 30 s):** Perintah serentak $[3{,}0,\; 2{,}0,\; 4{,}0\text{ m},\; 10^\circ,\; 5^\circ,\; 45^\circ]$ di bawah arus $0{,}25\text{ m/s}$ untuk menguji kopling silang 6 sumbu.
   - **`S6` (Lintasan Heliks 3D Kontinu — 40 s):** Manuver spiral radius $2{,}0\text{ m}$ ($T=20\text{ s}$) sambil menyelam $v_z = 0{,}05\text{ m/s}$ di bawah arus $0{,}25\text{ m/s}$.
   - **`S7` (Ketidakpastian Parameter Plant — 30 s):** Massa & *added mass* fisik sesungguhnya diperberat $+20\%$ sedangkan redaman linier & kuadratik diperkecil $-20\%$ tanpa diketahui kontroler.
   - **`S8` (Derau Sensor Realistis — 30 s):** Injeksi Gaussian noise pada pengukuran ($\sigma_{\text{pos}}=1\text{ cm}$, $\sigma_{\text{att}}=0{,}2^\circ$, $\sigma_v=5\text{ mm/s}$, $\sigma_\omega=0{,}05^\circ/\text{s}$) untuk mengukur amplifikasi *chattering* thruster.
   - **`S9` (Monte Carlo 360 Run = 60 Run Berpasangan/Kontroler — 20 s/run):** Pengacakan simultan arus $[0{,}10, 0{,}40]\text{ m/s}$, arah $[0^\circ, 360^\circ]$, variasi massa $\pm 15\%$, variasi redaman $\pm 25\%$, *jitter* target $\pm 0{,}2\text{ m}$, dan derau sensor (`seed_base = 1000`).
2. **Protokol SIL 4-Waypoint Pantai Sadeng (Gazebo Harmonic + ArduSub + MOOS-IvP):**
   - Rute persegi panjang 4 titik survei: $(0,0) \rightarrow (24,0) \rightarrow (24,-8) \rightarrow (0,-8) \rightarrow (0,0)\text{ m}$ pada kedalaman konstan $3{,}0\text{ m}$ lengkap dengan penghindaran rintangan bawah air dan injeksi arus BMKG Pantai Sadeng (`Fx = 2,0 N, Fy = 6,0 N`), membandingkan secara identik `CASCADED PID`, `LQR-I (18-ST)`, dan `FF + LQR-I`.

---

## BAB 5. HASIL PENGUJIAN KUANTITATIF (MIL `S1`–`S9` & SIL 4-WAYPOINT)

### 5.1 Tabel Master Rapor Akhir 6 Kontroler (`S1`–`S9`)
Tabel berikut merangkum metrik kuantitatif hasil eksekusi penuh dari buku kerja `Rekap_Uji_6_Kontroler_MANTRA.xlsx`:

| Nama Kontroler | S1 Air Tenang RMSE (m) | S1 SSE (m) | S1 Heave OS (%) / $T_s$ (s) | S3 Arus Sadeng RMSE (m) | S3 Sadeng SSE (m) | S6 Heliks RMSE (m) | S7 Mismatch RMSE (m) | Rerata RMSE S1–S8 (m) | Rerata Yaw RMSE (°) | RMS Thrust (N) | Sat. (%) | S8 Noise Slew (N/s) | MC 60-Run Mean ± Std (m) | MC P95 (m) | MC Lulus (%) | Pareto Optimal | Skor NOPI |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Proposed FF + LQR-I** | 0,0263 | **0,0000** | 1,13% / **5,32** | **0,0578** | **0,0001** | 0,1816 | 0,2483 | **0,1162** | **1,157** | 3,362 | 0,00 | **2,684** | 0,1302 ± 0,0498 | **0,2175** | **100,0%** | **YA** | **0,2604** |
| **Model-Based PID (Wu)** | 0,0191 | 0,0032 | 0,24% / 5,34 | 0,0676 | 0,0119 | 0,1311 | 0,2077 | 0,1213 | 1,741 | 3,301 | 0,00 | 4,000 | 0,1276 ± 0,0578 | 0,2482 | **100,0%** | TIDAK | **0,2511** |
| **Conventional PID** | 0,1852 | 0,0286 | 3,44% / 5,52 | 0,1577 | 0,0347 | 0,1939 | 0,1999 | 0,2086 | 1,594 | 3,025 | 0,00 | 3,580 | 0,2517 ± 0,0423 | 0,3183 | **100,0%** | YA | 0,2824 |
| **18-State LQR-I** | 0,2652 | **0,0000** | 12,27% / 10,34 | 0,2366 | 0,0005 | 0,2465 | 0,2862 | 0,2729 | 1,328 | 3,102 | 0,00 | 2,287 | 0,3531 ± 0,0528 | 0,4427 | **100,0%** | YA | 0,3435 |
| **Model-Based SMC** | **0,0035** | **0,0000** | **0,00%** / 5,36 | **0,0147** | 0,0093 | **0,0367** | **0,0797** | **0,0353** | **0,252** | 3,330 | 0,00 | **28,743** | **0,0246 ± 0,0101** | **0,0403** | **100,0%** | YA | 0,3556 |
| **Standard 12-State LQR** | 0,3880 | **0,0000** | 0,36% / 8,58 | 0,3725 | 0,2051 | 0,7898 | 1,6434 | 0,7772 | 3,248 | **2,270** | 0,00 | **1,355** | 0,8271 ± 0,2758 | 1,2926 | **21,7%** | YA | 0,5500 |

### 5.2 Analisis Visual 5 Grafik Benchmark MIL (`300 DPI`)

1. **Komparasi Air Tenang (`S1`) vs Arus Pantai Sadeng (`S3`):**  
   ![Komparasi S1 vs S3](../control_benchmarks/figures/six_ctrl_01_calm_vs_sadeng_tracking.png)  
   *Makna Teknis:* Pada `S1` (kiri), `LQR-I` murni menunjukkan *overshoot* kedalaman `12,27%` akibat fase pengisian awal integrator terhadap gaya apung $+2{,}0\text{ N}$, sementara `Proposed FF + LQR-I` langsung menyuplai kompensasi hidrostatik & inersia sejak $t=0$ sehingga kurva kedalaman menempel ketat pada referensi ($T_s = 5{,}32\text{ s}$). Pada `S3` berarus Pantai Sadeng (kanan), `Standard LQR` menyisakan galat menetap `20,5 cm`, sedangkan `Proposed FF + LQR-I` meredam galat ke `0,1 mm`.

2. **Pelacakan Lintasan Heliks 3D Kontinu (`S6`):**  
   ![Lintasan Heliks 3D S6](../control_benchmarks/figures/six_ctrl_02_helical_3d_trajectory_S6.png)  
   *Makna Teknis:* Saat bermanuver melingkar sambil menyelam melawan arus `0,25 m/s`, lingkaran `Standard LQR` tergeser hanyut ke arah tenggara. Sebaliknya, `Proposed FF + LQR-I`, `MB-PID`, dan `SMC` menjaga geometri silinder heliks tetap simetris dengan akurasi sudut hadap tangensial tinggi (`Yaw RMSE = 2,68°` pada `Proposed FF + LQR-I` vs `4,45°` pada `MB-PID`).

3. **Sensitivitas Derau Sensor & Bukti *Chattering* Aktuator (`S8`):**  
   ![Uji Chattering Aktuator S8](../control_benchmarks/figures/six_ctrl_03_actuator_chattering_S8.png)  
   *Makna Teknis:* Grafik ini membongkar kelemahan kritis `Model-Based SMC` di perangkat keras nyata. Meskipun sudah memakai lapisan batas $\phi = 0{,}10$, derau sensor realistis ($\sigma_{\text{pos}}=1\text{ cm}$) diamplifikasi oleh gain permukaan luncur menjadi osilasi gaya thruster frekuensi tinggi dengan **`RMS Slew Rate = 28,743 N/s`**. Sebaliknya, `Proposed FF + LQR-I` menghasilkan profil gaya thruster yang bersih dan tenang (**`2,684 N/s`**), bahkan lebih halus daripada `MB-PID` (`4,000 N/s`) maupun `Conventional PID` (`3,580 N/s`).

4. **Ketahanan Statistik 60-Run Monte Carlo (`S9`):**  
   ![Boxplot Monte Carlo S9](../control_benchmarks/figures/six_ctrl_04_monte_carlo_60runs_boxplot_S9.png)  
   *Makna Teknis:* Di bawah variasi acak arus hingga `0,40 m/s` dari segala arah serta melesetnya massa $\pm 15\%$ dan redaman $\pm 25\%$, `Proposed FF + LQR-I` mempertahankan sebaran galat yang sempit (`0,1302 ± 0,0498 m`, `P95 = 0,2175 m`) dan pada panel kanan (*zoom steady-state error*) mencatat median galat akhir paling rapat ke nol (`5,8 mm`) dibanding seluruh kandidat lainnya.

5. **Peta *Trade-Off Pareto Frontier* & Skor Komposit `NOPI`:**  
   ![Peta Pareto & Skor NOPI](../control_benchmarks/figures/six_ctrl_05_pareto_and_nopi_ranking.png)  
   *Makna Teknis:* Pada diagram pencar *Tracking RMSE vs Slew Rate* (kiri), `Proposed FF + LQR-I` menempati posisi bintang **Pareto-Optimal** di kuadran kiri-bawah (akurasi tinggi sekaligus sinyal aktuator paling tenang), mengungguli `MB-PID` pada kedua sumbu sekaligus.

### 5.3 Validasi *Software-in-the-Loop* (SIL) Misi 4-Waypoint Pantai Sadeng
Untuk memvalidasi kesiapan implementasi pada tumpukan perangkat lunak robotik sesungguhnya, ketiga arsitektur kendali representatif diuji pada simulator **Gazebo Harmonic + ArduSub SITL (`STABILIZE` 400 Hz) + MOOS-IvP + ROS 2 Humble** melintasi rute survei 4 waypoint Pantai Sadeng $(0,0) \rightarrow (24,0) \rightarrow (24,-8) \rightarrow (0,-8) \rightarrow (0,0)\text{ m}$ di kedalaman $3{,}0\text{ m}$ dengan gangguan arus bawah laut BMKG (`Fx = 2,0 N, Fy = 6,0 N`):
- **Penyempurnaan Integrasi SIL:** Telah diterapkan tiga pengaman praktis pada `ros2_moos_bridge.py` dan `control_arbiter.py`: (1) transformasi koordinat konsisten ENU/FLU $\leftrightarrow$ NED/FRD; (2) pembekuan memori integral horizontal otomatis selama *obstacle avoidance* aktif agar wahana tidak memutar di sekitar rintangan `Kapal_Selam`; serta (3) penyamaan mode FCU pada `3D HOLD` ke `STABILIZE` $400\text{ Hz}$ sehingga kemiringan *roll* terkunci rata $0^\circ$ saat finis di titik asal.
""" + sil_md_block + """
---

## BAB 6. PEMBAHASAN *TRADE-OFF*, KETERBATASAN & PEMETAAN METODE *TUNING*

### 6.1 Analisis *Trade-Off* Empat Dimensi & Alasan Pemilihan Juara
1. **Mengapa `Proposed FF + LQR-I` Mengungguli `Model-Based PID` Meskipun Skor `NOPI` Berselisih `0,009` (`0,2604` vs `0,2511`):**
   - Indeks komposit tunggal `NOPI` memberi bobot yang sama pada rata-rata *control effort* di mana `Standard LQR` memiliki angka semu sangat rendah (`1664 N²s`) karena membiarkan robot hanyut, ditambah keunggulan tipis `MB-PID` hanya pada satu skenario heliks (`S6`).
   - Sebaliknya, pengujian **dominasi Pareto** membuktikan bahwa **`Proposed FF + LQR-I` (`Pareto = YA`) mendominasi `MB-PID` (`Pareto = TIDAK`)**: rata-rata RMSE S1–S8 lebih rendah (`0,1162 m` vs `0,1213 m`), galat arus Pantai Sadeng `S3` & `S4` lebih kecil (`0,0578 m` vs `0,0676 m`) dengan galat tunak **100× lebih presisi** (`0,1 mm` vs `11,9 mm`), galat *Yaw* jauh lebih rapat (`1,157°` vs `1,741°`), batas terburuk `P95` Monte Carlo lebih aman (`0,2175 m` vs `0,2482 m`), dan guncangan gaya thruster saat ada derau sensor `33%` lebih halus (`2,684 N/s` vs `4,000 N/s`).
2. **Peran Krusial *Feedforward* Fossen terhadap `LQR-I` Murni:**
   - Pada `LQR-I` murni (`S3 RMSE = 0,2366 m`, `S1 Heave OS = 12,27%`), kontroler harus menunggu galat posisi muncul dan terakumulasi di integrator terlebih dahulu sebelum menghasilkan gaya lawan. Dengan menyuntikkan $\boldsymbol{\tau}_{\text{FF}}(\boldsymbol{\eta}_d, \boldsymbol{\nu}_d, \dot{\boldsymbol{\nu}}_d)$ di depan lup, beban inersia, Coriolis, drag trajektori, dan gaya apung $+2{,}0\text{ N}$ langsung ditangani secara proaktif, sehingga tugas integrator `LQR-I` tinggal membersihkan sisa gangguan arus tak terukur—memangkas galat di arus Sadeng sebesar **75,6%**.
3. **Alasan Diskualifikasi `Model-Based SMC` dan `Standard 12-State LQR`:**
   - Seluruh tiga hipotesis Bab 1 terbukti 100%: `Standard LQR` gagal akibat ketiadaan integrator (`21,7%` lulus Monte Carlo), sementara `SMC` memicu *chattering* `28,743 N/s` pada `S8` yang berisiko merusak perangkat keras ESC dan thruster T200 dalam operasi berdurasi panjang.

### 6.2 Keterbatasan Simulasi (Kejujuran Ilmiah)
1. **Dinamika Kabel *Tether* Kontinu:** Simulasi MIL merepresentasikan tarikan kabel melalui gaya bodi konstan (`S2`), belum memodelkan geometri katenari fleksibel kabel *tether* terhadap kedalaman dan panjang uluran.
2. **Keteramatan Posisi Horizontal (`Rank 10/12` Tanpa USBL):** Sesuai temuan audit Tahap 3, DVL hanya menekan laju hanyut kecepatan namun tidak mengobservasi posisi absolut $(x, y)$; oleh sebab itu operasi jangka panjang di Pantai Sadeng memerlukan referensi posisi absolut **USBL** (atau koreksi visual/permukaan berkala) agar kontroler 18-state bebas dari *dead-reckoning position drift*.
3. **Asumsi Karakteristik Aktuator Simetris:** Model MIL memakai batas simetris $\pm 40\text{ N}$, sedangkan propeler T200 fisik memiliki sedikit asimetri dorong maju terhadap mundur yang pada tahap SIL/HIL dikompensasi melalui kurva linearisasi PWM ESC.

### 6.3 Pemetaan Metode Optimasi *Tuning* & Pengembangan Lanjutan (*Future Work*)
Penting untuk membedakan antara **arsitektur hukum kendali *online*** (6 kontroler yang diadu di atas) dengan **metode pencarian parameter *tuning offline***:
- Dalam studi ini, *Bryson's Rule* dan persamaan aljabar Riccati (`CARE`) digunakan untuk penentuan matriks bobot $(\mathbf{Q}, \mathbf{R})$ secara analitis-fisik, sementara sintesis fungsi kandidat **Lyapunov** melandasi kestabilan `MB-PID` dan `SMC`. Metode klasik **Ziegler-Nichols** atau metaheuristik populasi seperti *Particle Swarm Optimization* (PSO), *Genetic Algorithm* (GA), dan *Bat Algorithm* (yang juga telah tersedia pada modul auto-tuner konsol) berperan sebagai pengoptimasi gain *offline* di atas struktur kontroler yang dipilih.
- Sebagai pengembangan tahap lanjut (*Future Work*), arsitektur **`Proposed FF + LQR-I`** dapat diperluas dengan **Pengamat Gangguan Adaptif (*Disturbance Observer* / DOB)** untuk mengestimasi arus lambat secara aman, atau ditingkatkan menuju **Nonlinear Model Predictive Control (NMPC)** apabila komputer pendamping (*companion computer*) memiliki kapasitas komputasi memadai untuk menyelesaikan optimasi terkendala saturasi thruster secara *real-time*.

---

## BAB 7. KESIMPULAN, KEPUTUSAN FINAL & PROSEDUR VALIDASI LAPANGAN (TAHAP 8–9)

### 7.1 Kesimpulan & Keputusan Pemilihan Kontroler
1. **`Proposed Fossen Feedforward + 18-State LQR-I`** resmi ditetapkan sebagai **Pengendali Utama MANTRA BlueROV2 Heavy** karena memberikan titik keseimbangan *Pareto-Optimal* terbaik: ketelitian sub-milimeter pada arus konstan Pantai Sadeng (`SSE = 0,1 mm`, `RMSE = 5,78 cm`), ketahanan `100%` pada 60 skenario acak Monte Carlo (`P95 = 21,75 cm`), nol saturasi thruster, dan kehalusan sinyal aktuator yang aman bagi perangkat keras (`2,684 N/s`).
2. **`Nonlinear Model-Based PID (Wu 2018)`** ditetapkan sebagai **Pengendali Cadangan Utama (*Primary Fallback*)** apabila diperlukan skema kendali berbasis PID yang lebih sederhana untuk penyesuaian cepat di lapangan, sedangkan **`Model-Based SMC`** hanya disimpan untuk skenario darurat bermuatan asimetris berat dengan syarat pelebaran lapisan batas $\boldsymbol{\phi} \ge 0{,}25$.

### 7.2 Peta Lanjutan HIL & SOP 5-Langkah *Troubleshooting* Uji Kolam (*Sim-to-Real Gap*)
Sebelum wahana diturunkan ke perairan terbuka Pantai Sadeng, transisi dari SIL ke perangkat keras fisik (Tahap 9: HIL Pixhawk/Navigator & Uji Kolam Terkendali) wajib mengikuti **Prosedur Operasional Standar (SOP) 5-Langkah Isolasi Masalah** berikut:

1. **Langkah 1 — Uji Urutan & Polaritas 8 Motor di Darat/Permukaan (*Dry & Wet Motor Test*):**  
   Aktifkan motor satu per satu (`T1` s.d. `T8`) pada bukaan rendah (`1550 PWM`). Pastikan nomor kanal fisik dan arah hembusan baling-baling (*CW/CCW*) persis menghasilkan tanda gaya sesuai matriks alokasi (`T1–T4` *vectored* horizontal, `T5–T8` vertikal `FR-V, FL-V, BR-V, BL-V`). Satu kabel fasa terbalik saja akan mengubah umpan balik negatif menjadi positif (wahana berputar liar).
2. **Langkah 2 — Verifikasi Kerangka Koordinat (NED/FRD vs ENU/FLU) & Kesehatan Sensor:**  
   Putar bodi wahana secara manual ke Timur ($90^\circ$), miringkan kanan (*roll* $+10^\circ$), dan tekan ke bawah. Pastikan pembacaan IMU, kompas (jauh dari gangguan besi/arus kabel daya besar), dan sensor tekanan `Bar30` tidak tertukar tanda positif-negatifnya sebelum motor di-*arm*.
3. **Langkah 3 — Uji Tanda Umpan Balik *P-Only* Satu Sumbu demi Satu Sumbu:**  
   Nolkan sementara suku integral dan derivatif, lalu aktifkan penguatan proporsional kecil pada satu sumbu di air dangkal dengan tali pengaman (*tethered safety line*). Dorong wahana menjauh dari target dan pastikan thruster melawan ke arah pengembalian yang benar (tidak membanting atau memiringkan *roll*).
4. **Langkah 4 — Perekaman Wajib 4 Sinyal Diagnostik Utama:**  
   Setiap sesi uji kolam wajib merekam *log* serempak 4 grup variabel: (a) keadaan terukur $\boldsymbol{\eta}, \boldsymbol{\nu}$, (b) referensi trajektori $\boldsymbol{\eta}_d, \boldsymbol{\nu}_d$, (c) gaya komando kontroler $\boldsymbol{\tau}_{\text{cmd}}$ beserta state integral $\mathbf{z}$, dan (d) sinyal keluaran aktual `PWM T1–T8` + tegangan baterai untuk mendeteksi dini saturasi maupun *chattering*.
5. **Langkah 5 — *De-Tuning* Terukur & Kalibrasi Ulang *Trim* Apung Fisik:**  
   Jika muncul getaran di kolam akibat jeda komunikasi atau kelenturan dudukan sensor, turunkan penalti kecepatan/gain derivatif sebesar `20–30%` dan sesuaikan pemberat timah (*ballast*) hingga gaya apung fisik berada di kisaran ideal $+1{,}5\text{ s.d. }+2{,}5\text{ N}$ sesuai model referensi.

---

## BAB 8. LAMPIRAN ARTEFAK REPRODUKSIBILITAS & DAFTAR PUSTAKA

### 8.1 Daftar Berkas Data, Kode & Visualisasi Ter-Audit
- **Buku Kerja Spreadsheet Utama:** `./control_benchmarks/data/Rekap_Uji_6_Kontroler_MANTRA.xlsx` (3 *Sheet*: Log Skenario `S1–S8`, Rapor Akhir 6 Kontroler, dan Data Mentah 360-Run Monte Carlo `S9`).
- **Konfigurasi Parameter & Protokol Terkunci:** `./control_benchmarks/config/controller_config.yaml` & `./control_benchmarks/config/experiment_protocol_s1_s9.yaml`.
- **Implementasi 6 Pengendali, Diagram Blok & Orchestrator:** `./control_benchmarks/controllers_6dof_suite.py`, `./control_benchmarks/generate_block_diagram_ff_lqri.py`, & `./control_benchmarks/run_s1_to_s9_full_6controllers.py`.
- **Integrasi SIL ROS 2 & Konsol Industri:** `./src/moos_bridge/moos_bridge/ros2_moos_bridge.py`, `./src/orca4/orca_bringup/scripts/control_arbiter.py`, dan `./dashboard_control.py`.

### 8.2 Daftar Pustaka
1. **Fossen, T. I.** (2021). *Handbook of Marine Craft Hydrodynamics and Motion Control* (2nd ed.). John Wiley & Sons. (Konvensi NED/FRD Bab 2, Pers. 3.44 $\mathbf{M}_{RB}$, Pers. 3.96 $\mathbf{g}(\boldsymbol{\eta})$, dan model kecepatan relatif arus Bab 8).
2. **Fossen, T. I.** (1994). *Guidance and Control of Ocean Vehicles*. John Wiley & Sons.
3. **Wu, C.-J.** (2018). *6-DoF Modelling and Control of a Remotely Operated Vehicle*. Master's Thesis, College of Science and Engineering, Flinders University, Australia. (Tabel 5.1–5.3 parameter fisik & hidrodinamika BlueROV2 Heavy, Pers. 4.39, 4.53, 4.62 alokasi 8 thruster, dan Subbab 6.2 *Model-Based Nonlinear PID*).
4. **Sandøy, S. S.** (2016). *System Identification and Control of BlueROV*. Master's Thesis, NTNU, Trondheim.
5. **Ogata, K.** (2010). *Modern Control Engineering* (5th ed.). Prentice Hall. (Analisis nilai eigen, keterkendalian/keteramatan Kalman, dan kendali optimal kuadratik linier).
6. **Slotine, J.-J. E., & Li, W.** (1991). *Applied Nonlinear Control*. Prentice Hall. (Sintesis kestabilan Lyapunov dan perancangan lapisan batas *Sliding Mode Control*).
7. **Nabila, dkk. & Tim Riset MANTRA ROV** (2026). *Seri Dokumen Teknis Pemodelan dan Kendali 12 Tahap Wahana Bawah Air BlueROV2 Heavy (Tahap 01–12)*, Proyek Riset MANTRA ROV — Studi Kasus Perairan Pantai Sadeng.
"""


def set_cell_background(cell, hex_color):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_table_borders(table, border_color="CBD5E1"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:left w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_styled_table(doc, headers, rows, highlight_row_idx=None, font_pt=8.5, col_widths_cm=None):
    t = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    if col_widths_cm is not None:
        t.autofit = False
        for j, w_cm in enumerate(col_widths_cm):
            t.columns[j].width = Cm(w_cm)
    set_table_borders(t)

    # Repeat header row on page breaks & prevent splitting any row across pages
    tr0Pr = t.rows[0]._tr.get_or_add_trPr()
    tr0Pr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    tr0Pr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

    for j, h in enumerate(headers):
        cell = t.cell(0, j)
        if col_widths_cm is not None and j < len(col_widths_cm):
            cell.width = Cm(col_widths_cm[j])
        set_cell_background(cell, "0F172A")
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2.5)
        p.paragraph_format.space_after = Pt(2.5)
        run = p.add_run(h)
        run.bold = True
        run.font.name = "Calibri"
        run.font.size = Pt(font_pt)
        run.font.color.rgb = RGBColor(255, 255, 255)

    for i, r in enumerate(rows):
        t.rows[i + 1]._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        is_hl = (highlight_row_idx is not None and i == highlight_row_idx)
        bg = "DCFCE7" if is_hl else ("F8FAFC" if i % 2 == 1 else "FFFFFF")
        for j, val in enumerate(r):
            cell = t.cell(i + 1, j)
            if col_widths_cm is not None and j < len(col_widths_cm):
                cell.width = Cm(col_widths_cm[j])
            set_cell_background(cell, bg)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2.5)
            p.paragraph_format.space_after = Pt(2.5)
            run = p.add_run(str(val))
            run.font.name = "Calibri"
            run.font.size = Pt(font_pt)
            if is_hl or j == 0:
                run.bold = True
            if is_hl:
                run.font.color.rgb = RGBColor(6, 95, 70)
            else:
                run.font.color.rgb = RGBColor(15, 23, 42)
    doc.add_paragraph("")
    return t


def add_heading(doc, text, level=1):
    h = doc.add_heading(text, level=level)
    h.paragraph_format.keep_with_next = True
    h.paragraph_format.keep_together = True
    for r in h.runs:
        r.font.name = "Calibri"
        r.font.color.rgb = RGBColor(15, 23, 42) if level == 1 else RGBColor(30, 58, 138)
    return h


def add_body(doc, text, bold_prefix=None, space_after=5):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
        rb.font.name = "Calibri"
        rb.font.size = Pt(10.5)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(10.5)
    return p


def add_bullet(doc, bold_prefix, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.12
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
        rb.font.name = "Calibri"
        rb.font.size = Pt(10.5)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(10.5)
    return p


def add_figure_or_slot(doc, img_path, caption_text, slot_title=None, slot_hint=None, width_inches=6.2):
    if os.path.isfile(img_path):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.keep_with_next = True
        p_img.add_run().add_picture(img_path, width=Inches(width_inches))
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_after = Pt(8)
        rc = p_cap.add_run(caption_text)
        rc.italic = True
        rc.font.name = "Calibri"
        rc.font.size = Pt(9.5)
        rc.font.color.rgb = RGBColor(71, 85, 105)
    else:
        # Clean bordered placeholder box for upcoming SIL screenshot
        tbl = doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_borders(tbl, border_color="0284C7")
        c = tbl.cell(0, 0)
        set_cell_background(c, "F0F9FF")
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(16)
        p.paragraph_format.space_after = Pt(16)
        r1 = p.add_run(f"[{slot_title or 'SLOT SCREENSHOT'}]\n")
        r1.bold = True
        r1.font.name = "Calibri"
        r1.font.size = Pt(10.5)
        r1.font.color.rgb = RGBColor(3, 105, 161)
        r2 = p.add_run(f"{slot_hint or ''}\nTarget file otomatis: {os.path.relpath(img_path, WS_DIR)}")
        r2.font.name = "Calibri"
        r2.font.size = Pt(9.5)
        r2.font.color.rgb = RGBColor(51, 65, 85)
        doc.add_paragraph("")


def build_docx_document():
    doc = docx.Document()
    for s in doc.sections:
        s.top_margin = Cm(2.0)
        s.bottom_margin = Cm(2.0)
        s.left_margin = Cm(2.1)
        s.right_margin = Cm(2.1)

    # Title Banner
    p_kicker = doc.add_paragraph()
    p_kicker.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rk = p_kicker.add_run("PROYEK RISET WAHANA BAWAH AIR MANTRA ROV — LAPORAN PENELITIAN KENDALI 6-DOF")
    rk.bold = True
    rk.font.name = "Calibri"
    rk.font.size = Pt(10)
    rk.font.color.rgb = RGBColor(2, 132, 199)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rt = p_title.add_run(
        "Evaluasi Komparatif 6 Arsitektur Kendali 6-DOF (Protokol MIL S1–S9 & Validasi SIL 4-Waypoint Pantai Sadeng) pada BlueROV2 Heavy"
    )
    rt.bold = True
    rt.font.name = "Calibri"
    rt.font.size = Pt(16)
    rt.font.color.rgb = RGBColor(15, 23, 42)

    p_meta = doc.add_paragraph()
    p_meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_meta.paragraph_format.space_after = Pt(12)
    rm = p_meta.add_run(
        "Peneliti: Muhammad Syaamil Robbani  |  Platform: BlueROV2 Heavy (8x T200)  |  Rujukan: Wu (2018) & Fossen (2021)  |  30 November 2026"
    )
    rm.font.name = "Calibri"
    rm.font.size = Pt(9.5)
    rm.font.color.rgb = RGBColor(71, 85, 105)

    # =========================================================================
    # BAB 1
    # =========================================================================
    add_heading(doc, "BAB 1. PENDAHULUAN, PETA METODOLOGI 9 TAHAP & HIPOTESIS", level=1)
    add_heading(doc, "1.1 Latar Belakang & Rumusan Masalah", level=2)
    add_body(
        doc,
        "Operasi survei bawah air oleh wahana MANTRA BlueROV2 Heavy di perairan pesisir Pantai Sadeng, Gunungkidul menghadapi empat tantangan kendali utama: (1) ketiadaan sinyal GPS bawah air di tengah arus bawah permukaan (0,25–0,40 m/s) dan fluktuasi gelombang; (2) gaya apung positif pasif (+2,0 N; W = 112,8 N, B = 114,8 N) yang wajib ditahan terus-menerus tanpa offset kedalaman; (3) kopling nonlinier inersia–Coriolis serta efek ayunan bandul hidrostatik roll–pitch (zg = 0,02 m) beredaman alami sangat tipis; serta (4) batas saturasi fisik 8 thruster T200 (±40 N, konstanta waktu 0,05 s) yang rentan rusak apabila kontroler memicu getaran frekuensi tinggi (chattering)."
    )

    add_heading(doc, "1.2 Peta Metodologi 9 Tahap (Kerangka V&V X-in-the-Loop)", level=2)
    add_styled_table(
        doc,
        ["Fase V&V", "Tahap", "Fokus Rekayasa Sistem Kendali", "Status"],
        [
            ["Fase A (MIL)", "Tahap 1–2", "Plant nonlinier 6-DOF Fossen, alokasi 8 thruster & linearisasi hover 12/18-state", "Tuntas"],
            ["Fase A (MIL)", "Tahap 3–4", "Audit poles, controllability (12/12 & 18/18), observability (12/12 vs 10/12) & EKF", "Tuntas"],
            ["Fase A (MIL)", "Tahap 5–6", "Quintic smoothstep, implementasi 6 kontroler, pengaman & penyetelan adil Bryson", "Tuntas (Laporan Ini)"],
            ["Fase A (MIL)", "Tahap 7", "Uji protokol bertingkat S1–S9 (termasuk 360-run Monte Carlo) & pemilihan juara", "Tuntas (Laporan Ini)"],
            ["Fase B (XIL)", "Tahap 8", "Validasi SIL ROS 2 + Gazebo Harmonic + ArduSub + MOOS-IvP (4 Waypoint Sadeng)", "Tuntas (Bukti SIL)"],
            ["Fase B (XIL)", "Tahap 9", "Uji Hardware-in-the-Loop Pixhawk/Navigator & SOP komisioning kolam uji", "Rencana & SOP (Bab 7)"],
        ],
        font_pt=9.0,
    )

    add_heading(doc, "1.3 Hipotesis Pengujian", level=2)
    add_bullet(doc, "Hipotesis 1 (Kegagalan Tanpa Integrator): ", "Standard 12-State LQR stabil di air tenang berkat trim statis +2,0 N, tetapi gagal menahan arus Pantai Sadeng dan ketidakpastian massa/redaman wahana.")
    add_bullet(doc, "Hipotesis 2 (Sinergi Feedforward + LQR-I): ", "Penambahan feedforward dinamika invers Fossen di depan 18-State LQR-I (Proposed FF + LQR-I) memangkas error transien dan overshoot secara drastis dibanding LQR-I murni tanpa mengorbankan kehalusan motor.")
    add_bullet(doc, "Hipotesis 3 (Akurasi vs Chattering SMC): ", "Model-Based SMC unggul akurasi matematis di kondisi bersih, namun sensitif mengamplifikasi derau sensor realistis (S8) menjadi kejut gaya thruster (slew rate) ekstrem.")

    # =========================================================================
    # BAB 2
    # =========================================================================
    add_heading(doc, "BAB 2. RINGKASAN EKSEKUTIF (KEPUTUSAN DESAIN INTI)", level=1)
    add_body(
        doc,
        "Berdasarkan pengujian terstandar atas 6 arsitektur kendali 6-DOF melintasi 8 skenario deterministik (S1–S8) dan 360 simulasi acak Monte Carlo (S9) dengan aturan adil blind current (tanpa bocoran kecepatan arus ke kontroler mana pun), ditetapkan keputusan desain berikut:"
    )
    add_bullet(
        doc,
        "Pengendali Juara Utama — Proposed Fossen FF + 18-State LQR-I (Pareto-Optimal = YA): ",
        "Meraih titik temu paling sehat antara ketelitian arus dan keamanan aktuator: RMSE arus Pantai Sadeng S3 = 0,0578 m dengan steady-state error 0,1 mm (memangkas error LQR-I murni sebesar 75,6% dan menekan overshoot heave dari 12,27% ke 1,13% dengan waktu tunak 5,32 s), lulus Monte Carlo 100,0% (P95 = 0,2175 m), nol saturasi (0,00%), serta sinyal motor 10,7x lebih halus terhadap derau sensor S8 (2,684 N/s) dibanding SMC (28,743 N/s)."
    )
    add_bullet(
        doc,
        "Cadangan Kedua — Nonlinear Model-Based PID (Wu 2018): ",
        "Kompetitif dan aman (lulus Monte Carlo 100%, NOPI = 0,2511), namun terdominasi secara Pareto oleh Proposed FF + LQR-I pada rerata RMSE S1–S8 (0,1213 m vs 0,1162 m), SSE arus Sadeng (11,9 mm vs 0,1 mm), Yaw RMSE (1,741° vs 1,157°), P95 Monte Carlo (0,2482 m vs 0,2175 m), dan derau S8 (4,000 N/s vs 2,684 N/s)."
    )
    add_bullet(
        doc,
        "Alasan Gugurnya Kandidat Lain: ",
        "Model-Based SMC gugur untuk operasi rutin akibat chattering 28,743 N/s saat terkena derau sensor S8; Standard 12-State LQR gugur total di arus dan mismatch parameter (lulus Monte Carlo hanya 21,7%); sedangkan Conventional PID memiliki error rata-rata hampir 2x lipat lebih besar (0,2086 m)."
    )

    # =========================================================================
    # BAB 3
    # =========================================================================
    add_heading(doc, "BAB 3. PEMODELAN FISIK, STATE-SPACE & AUDIT KESEHATAN SISTEM", level=1)
    add_heading(doc, "3.1 Ringkasan Plant Nonlinier 6-DOF & Alokasi 8 Thruster (Tahap 1)", level=2)
    add_body(
        doc,
        "Model matematika mengikuti formulasi Fossen (NED/FRD) dengan parameter terukur Chu-Jou Wu (2018): massa m = 11,5 kg, berat W = 112,8 N, gaya apung B = 114,8 N (+2,0 N positif), pusat berat zg = 0,02 m di bawah pusat apung, dan inersia utama diag(0,16, 0,16, 0,16) kg.m². Massa tambahan bernilai diag(5,5, 12,7, 14,57, 0,12, 0,12, 0,12), redaman linier diag(4,03, 6,22, 5,18, 0,07, 0,07, 0,07), dan redaman kuadratik diag(18,18, 21,66, 36,99, 1,55, 1,55, 1,55). Delapan thruster T200 (4 vectored horizontal 45° + 4 vertikal) dialokasikan melalui Moore-Penrose pseudoinverse T+ berperingkat penuh (rank = 6, condition number = 8,364)."
    )
    add_heading(doc, "3.2 Linearisasi Hover 12/18-State & Audit Sistem/EKF (Tahap 2–4)", level=2)
    add_bullet(doc, "Hilangnya Drag Kuadratik saat Linearisasi Hover: ", "Di titik diam v0 = 0, turunan suku Coriolis dan drag kuadratik bernilai nol sehingga matriks A hanya memuat redaman linier DL dan kekakuan hidrostatik G. Desain pada model ini bersifat konservatif-aman karena drag kuadratik nyata menambah peredaman pasif.")
    add_bullet(doc, "12 Nilai Eigen Lup Terbuka: ", "4 kutub integrator nol (x, y, z, yaw -> mudah hanyut tanpa kendali), 4 kutub riil negatif translasi/yaw (-0,20 s.d. -0,26 s⁻¹), serta 2 pasang kutub terkopel roll (-0,128 ± j2,86 rad/s) dan pitch (-0,129 ± j2,87 rad/s, rasio redaman ~4,5%).")
    add_bullet(doc, "Controllability & Observability: ", "Controllability mencapai pangkat penuh 12/12 (LQR) dan 18/18 (LQR-I). Observability mencapai 12/12 dengan referensi posisi absolut USBL, namun turun menjadi 10/12 tanpa USBL (hanya IMU + Bar30 + DVL, karena DVL hanya mengukur kecepatan bodi u-v-w bukan posisi absolut x-y). Di tahap SIL, estimasi keadaan dijalankan oleh ArduSub NavEKF3 (24-state).")

    # =========================================================================
    # BAB 4
    # =========================================================================
    add_heading(doc, "BAB 4. RANCANGAN 6 PENGENDALI, TUNING & PROTOKOL PENGUJIAN", level=1)
    add_heading(doc, "4.1 Enam Arsitektur Pengendali & Parameter Tuning Terkunci", level=2)
    add_body(
        doc,
        "Seluruh transisi setpoint dihaluskan menggunakan polinomial Quintic Smoothstep s(τ) = 10τ³ - 15τ⁴ + 6τ⁵ (kontinuitas C², kecepatan dan percepatan awal/akhir tepat nol) agar 8 thruster T200 tidak tersentak ke batas ±40 N. Keenam kontroler disetel berbasis normalisasi Bryson's Rule pada skenario S0 lalu dikunci penuh dengan aturan blind current (enable_current_feedforward: false):"
    )
    add_styled_table(
        doc,
        ["ID", "Arsitektur Pengendali", "Parameter Tuning Utama [x, y, z, roll, pitch, yaw]", "Pengaman Aktuator & Integral"],
        [
            ["pid", "Conventional 6-DOF PID (SISO)", "Kp=[40,40,60,8,8,15], Ki=[2,2,5,0.5,0.5,1], Kd=[25,25,35,4,4,8]", "i_limit=[30,30,40,5,5,10], Anti-windup Tt=1,0 s"],
            ["lqr", "Standard 12-State LQR (MIMO)", "Q_pos=[100,100,150,30,30,60], Q_vel=[15,15,25,5,5,10], R=diag(1)", "Trim apung +2,0 N; tanpa integral"],
            ["lqri", "18-State MIMO LQR-I (CARE)", "Q_eb=[100,100,180,30,30,60], Q_z=[40,40,80,10,10,20], Q_nu=[15,15,25,5,5,10]", "z_limit=[20,20,30,5,5,10], Anti-windup Tt=1,0 s"],
            ["smc", "Model-Based 6-DOF SMC", "lambda=[1.5,1.5,2,1.2,1.2,1.5], K=[15,15,25,3,3,8], phi=[0.1,0.1,0.1,0.08,0.08,0.1]", "Boundary layer kontinu sat(s/phi)"],
            ["mb_pid", "Nonlinear Model-Based PID (Wu)", "lambda=[1.2,1.2,1.8,1,1,1.2], Kd=[20,20,30,3.5,3.5,7], Ki=[1.5,1.5,3,0.4,0.4,0.8]", "i_limit=[20,20,30,5,5,8], Anti-windup Tt=1,0 s"],
            ["proposed_ff_lqri", "Proposed Fossen FF + 18-St LQR-I", "Q_eb=[120,120,200,35,35,70], Q_z=[50,50,100,10,10,25], Q_nu=[18,18,28,6,6,12]", "tau_FF nonlinier + z_limit + Anti-windup Tt=1,0 s"],
        ],
        highlight_row_idx=5,
        font_pt=8.2,
    )

    add_heading(doc, "4.2 Diagram Blok Sistem Kendali Usulan (Proposed Fossen FF + 18-State LQR-I)", level=2)
    add_figure_or_slot(
        doc,
        os.path.join(FIG_DIR, "six_ctrl_07_block_diagram_ff_lqri.png"),
        "Gambar 4.1 — Diagram blok sistem kendali usulan Proposed Nonlinear Fossen Feedforward (FF) + 18-State LQR-I pada plant 6-DOF MANTRA BlueROV2 Heavy (8x T200, blind-current standard, dan back-calculation anti-windup).",
        width_inches=6.50,
    )
    add_body(
        doc,
        "Alur sinyal Gambar 4.1 memadukan dua lengan kendali: (1) referensi halus Quintic Smoothstep (ηd, η̇d, η̈d) bercabang ke atas menuju Fossen Nonlinear Feedforward untuk menyuplai kompensasi inersia, Coriolis, redaman nominal, dan gaya apung +2,0 N (τFF) tanpa bocoran arus, sekaligus lurus ke penjumlah pertama (e = ηd − η) dan transformasi kinematika invers J⁻¹(η) menghasilkan galat kerangka bodi eb; (2) pengendali optimal 18-State LQR-I (CARE) menggabungkan eb, state integral zI, dan umpan balik kecepatan bodi ν menjadi τLQRI = KP eb + KI zI + KD(νd − ν), sementara informasi saturasi thruster (Δτ = τA − τcmd) dikoreksikan melalui back-calculation (+KI⁻¹Δτ / Tt, Tt = 1,0 s) langsung ke dalam blok Integral State. Total wrench τcmd = τFF + τLQRI dialokasikan melalui pseudoinverse f = T⁺τcmd ke 8 thruster T200 (±40 N, τm = 0,05 s) sebelum berinteraksi dengan gangguan arus Pantai Sadeng (τdist), kinetika 6-DOF Fossen, dan dua tahap integrasi plant (ν dan η)."
    )

    add_heading(doc, "4.3 Matriks Protokol Pengujian Bertingkat (S1–S9 & SIL 4-Waypoint)", level=2)
    add_styled_table(
        doc,
        ["Kode", "Skenario Uji", "Durasi & Gangguan Lingkungan", "Tujuan Pengujian Spesifik"],
        [
            ["S1", "Air Tenang (Baseline)", "30 s | Vc = 0,0 m/s", "Transien dasar, kompensasi apung +2 N & waktu tunak"],
            ["S2", "Gangguan Gaya Konstan", "30 s | Wrench [15,-10,8 N, 1,-1,2 Nm]", "Uji aksi integral terhadap tarikan kabel tether / muatan"],
            ["S3", "Arus Konstan Pantai Sadeng", "30 s | Vc = 0,25 m/s arah 45° NED", "Tolok ukur utama penolakan seret arus Pantai Sadeng"],
            ["S4", "Arus Fluktuatif Gelombang", "40 s | Vc(t) = 0,25 ± 10% sinusoidal", "Redaman gangguan dinamis berfrekuensi ombak 0,05 Hz"],
            ["S5", "Step Besar Serentak 6-DOF", "30 s | Target 6 sumbu + Vc = 0,25 m/s", "Uji kopling silang 6-DOF & pencegahan windup"],
            ["S6", "Lintasan Heliks 3D Kontinu", "40 s | Spiral R=2 m, vz=0,05 m/s + Arus", "Akurasi pelacakan kecepatan/percepatan lintasan kurva 3D"],
            ["S7", "Ketidakpastian Plant ±20%", "30 s | Massa +20%, Redaman -20% + Arus", "Kekokohan terhadap melesetnya model hidrodinamika"],
            ["S8", "Derau Sensor Realistis", "30 s | Noise pos 1 cm, sudut 0,2° + Arus", "Deteksi amplifikasi noise & risiko chattering thruster"],
            ["S9", "Monte Carlo 360 Run", "60x20 s/kontroler | Acak penuh (seed 1000)", "Validasi statistik Mean, Std, P95 & % kelulusan rekayasa"],
            ["SIL", "Misi 4-Waypoint Sadeng", "Gazebo + ArduSub + MOOS-IvP (Fx=2N, Fy=6N)", "Validasi sistem penuh PID vs LQR-I vs Proposed FF+LQR-I"],
        ],
        font_pt=8.3,
    )

    # =========================================================================
    # BAB 5
    # =========================================================================
    add_heading(doc, "BAB 5. HASIL PENGUJIAN KUANTITATIF (MIL S1–S9 & SIL 4-WAYPOINT)", level=1)
    add_heading(doc, "5.1 Tabel Master Rapor Akhir 6 Kontroler (S1–S9)", level=2)

    rapor_csv = os.path.join(DATA_DIR, "Rekap_Rapor_Akhir_6Kontroler.csv")
    short_names = {
        "proposed_ff_lqri": "FF + LQR-I (Usulan)",
        "mb_pid": "MB-PID (Wu)",
        "pid": "Conv. PID",
        "lqri": "18-St LQR-I",
        "smc": "SMC",
        "lqr": "12-St LQR",
    }
    master_headers = [
        "Kontroler", "S1 RMSE", "S3 RMSE", "S3 SSE",
        "OS% / Ts", "Mean S1–8", "Yaw (°)",
        "S8 Slew", "MC Mean±Std", "MC P95", "Lulus", "Pareto", "NOPI"
    ]
    master_widths_cm = [2.85, 1.15, 1.15, 1.10, 1.35, 1.20, 0.95, 1.10, 1.85, 1.05, 1.10, 1.05, 1.10]
    master_rows = []
    hl_idx = 0
    if os.path.isfile(rapor_csv):
        with open(rapor_csv, "r") as f:
            reader = list(csv.DictReader(f))
        ordered = sorted(reader, key=lambda x: (0 if x["Kontroler_ID"] == "proposed_ff_lqri" else int(x["Peringkat_Akhir"])))
        for idx, r in enumerate(ordered):
            cid = r["Kontroler_ID"]
            if cid == "proposed_ff_lqri":
                hl_idx = idx
            master_rows.append([
                short_names.get(cid, r["Nama_Kontroler"]),
                f"{float(r['S1_Air_Tenang_RMSE_m']):.4f}",
                f"{float(r['S3_Arus_Sadeng_RMSE_m']):.4f}",
                f"{float(r['S3_Arus_Sadeng_SSE_m']):.4f}",
                f"{float(r['S1_Overshoot_Heave_pct']):.1f}%/{float(r['S1_Settling_Time_Heave_s']):.1f}s",
                f"{float(r['Rerata_RMSE_Posisi_S1_S8_m']):.4f}",
                f"{float(r['Rerata_RMSE_Yaw_deg']):.2f}",
                f"{float(r['S8_Noise_Chattering_Ns']):.2f}",
                f"{float(r['MC_60Run_Mean_RMSE_m']):.3f}±{float(r['MC_60Run_Std_RMSE_m']):.3f}",
                f"{float(r['MC_60Run_P95_RMSE_m']):.3f}",
                f"{float(r['MC_Lulus_Rekayasa_Aman_pct']):.1f}%",
                r["Pareto_Optimal"],
                f"{float(r['Skor_Komposit_NOPI']):.4f}",
            ])
    add_styled_table(doc, master_headers, master_rows, highlight_row_idx=hl_idx, font_pt=7.2, col_widths_cm=master_widths_cm)

    add_heading(doc, "5.2 Analisis Visual 5 Grafik Benchmark MIL (300 DPI)", level=2)
    add_figure_or_slot(
        doc,
        os.path.join(FIG_DIR, "six_ctrl_01_calm_vs_sadeng_tracking.png"),
        "Gambar 5.1 — Perbandingan error posisi 3D dan pelacakan kedalaman ke-6 kontroler pada S1 (Air Tenang) vs S3 (Arus Pantai Sadeng 0,25 m/s).",
    )
    add_figure_or_slot(
        doc,
        os.path.join(FIG_DIR, "six_ctrl_02_helical_3d_trajectory_S6.png"),
        "Gambar 5.2 — Pelacakan lintasan spiral heliks 3D kontinu (S6) dan proyeksi horizontal East-North di bawah gangguan arus 0,25 m/s.",
    )
    add_figure_or_slot(
        doc,
        os.path.join(FIG_DIR, "six_ctrl_03_actuator_chattering_S8.png"),
        "Gambar 5.3 — Pengujian derau sensor S8: bukti chattering ekstrem pada SMC (28,7 N/s) dibandingkan kehalusan Proposed FF + LQR-I (2,7 N/s).",
    )
    add_figure_or_slot(
        doc,
        os.path.join(FIG_DIR, "six_ctrl_04_monte_carlo_60runs_boxplot_S9.png"),
        "Gambar 5.4 — Distribusi statistik 60-run Monte Carlo berpasangan (S9) untuk RMSE 3D dan perbesaran galat tunak (steady-state error).",
    )
    add_figure_or_slot(
        doc,
        os.path.join(FIG_DIR, "six_ctrl_05_pareto_and_nopi_ranking.png"),
        "Gambar 5.5 — Peta Trade-Off Pareto Frontier (Akurasi vs Kehalusan Aktuator) dan skor indeks komposit NOPI.",
    )

    add_heading(doc, "5.3 Hasil Validasi SIL 4-Waypoint Pantai Sadeng (Gazebo + MOOS-IvP + Konsol Industri)", level=2)
    add_body(
        doc,
        "Pengujian Software-in-the-Loop (SIL) dijalankan pada rute persegi 4 waypoint (24 m x 8 m, kedalaman 3,0 m) dengan arus bawah permukaan BMKG Pantai Sadeng (Fx = 2,0 N, Fy = 6,0 N). Integrasi SIL telah dilengkapi pembekuan memori integral otomatis selama penghindaran rintangan serta penguncian sikap STABILIZE 400 Hz pada mode 3D HOLD sehingga bodi tetap rata (roll ~ 0°) tanpa osilasi di titik akhir:"
    )
    sil_data = load_sil_metrics()
    if sil_data and "runs" in sil_data:
        sil_headers = [
            "Hukum Kendali (LAW)", "Durasi Putaran", "RMSE Lintas Jalur",
            "RMSE Kedalaman", "Depth 3D HOLD", "ROL / PIT 3D HOLD", "Status Hindar Rintangan"
        ]
        sil_rows = []
        sil_hl = None
        for idx, r in enumerate(sil_data["runs"]):
            if r.get("arch") == "FF_LQRI":
                sil_hl = idx
            sil_rows.append([
                r["label"],
                f"{r['lap_duration_s']:.1f} s",
                f"{r['cte_cruise_rmse_m']:.3f} m",
                f"{r['depth_rmse_m']:.3f} m",
                f"{r['hold_depth_mean_m']:.3f} m",
                f"{r['hold_roll_mean_deg']:+.2f}° / {r['hold_pitch_mean_deg']:+.2f}°",
                r["avoidance_note"],
            ])
        add_styled_table(doc, sil_headers, sil_rows, highlight_row_idx=sil_hl, font_pt=8.2)
    add_figure_or_slot(
        doc,
        os.path.join(FIG_DIR, "sil_01_cascaded_pid.png"),
        "Gambar 5.6 — Hasil uji SIL 4-Waypoint Pantai Sadeng menggunakan hukum kendali CASCADED PID.",
        slot_title="SLOT BUKTI SIL 1: CASCADED PID (4 WAYPOINT PANTAI SADENG)",
        slot_hint="Sisipkan screenshot layar pMarineViewer + Dashboard setelah 1 putaran penuh dengan tombol LAW: CASCADED PID.",
    )
    add_figure_or_slot(
        doc,
        os.path.join(FIG_DIR, "sil_02_lqri_18st.png"),
        "Gambar 5.7 — Hasil uji SIL 4-Waypoint Pantai Sadeng menggunakan hukum kendali LQR-I (18-ST).",
        slot_title="SLOT BUKTI SIL 2: LQR-I 18-STATE (4 WAYPOINT PANTAI SADENG)",
        slot_hint="Sisipkan screenshot layar pMarineViewer + Dashboard setelah 1 putaran penuh dengan tombol LAW: LQR-I (18-ST).",
    )
    add_figure_or_slot(
        doc,
        os.path.join(FIG_DIR, "sil_03_proposed_ff_lqri.png"),
        "Gambar 5.8 — Hasil uji SIL 4-Waypoint Pantai Sadeng menggunakan pengendali juara FF + LQR-I.",
        slot_title="SLOT BUKTI SIL 3: JUARA UTAMA PROPOSED FF + LQR-I (4 WAYPOINT PANTAI SADENG)",
        slot_hint="Sisipkan screenshot layar pMarineViewer + Dashboard setelah 1 putaran penuh dengan tombol LAW: FF + LQR-I.",
    )

    # =========================================================================
    # BAB 6
    # =========================================================================
    add_heading(doc, "BAB 6. PEMBAHASAN TRADE-OFF, KETERBATASAN & PEMETAAN TUNING", level=1)
    add_bullet(
        doc,
        "Mengapa Proposed FF + LQR-I Mengungguli MB-PID Walaupun Skor NOPI 0,2604 vs 0,2511: ",
        "Selisih tipis 0,009 pada indeks skalar NOPI semata-mata dipengaruhi oleh rendahnya angka effort Standard LQR (yang membiarkan wahana hanyut) dan keunggulan kecil MB-PID di satu skenario heliks S6. Secara Pareto Frontier multi-objektif, Proposed FF + LQR-I mendominasi MB-PID karena lebih unggul serentak pada rerata RMSE S1–S8 (0,1162 m vs 0,1213 m), presisi tunak arus Sadeng (0,1 mm vs 11,9 mm), akurasi Yaw (1,157° vs 1,741°), batas terburuk P95 Monte Carlo (0,2175 m vs 0,2482 m), dan kehalusan motor terhadap derau sensor (2,684 N/s vs 4,000 N/s)."
    )
    add_bullet(
        doc,
        "Efek Pengungkit Feedforward Fossen (+75,6% lebih akurat dari LQR-I murni): ",
        "Kompensasi dinamika invers Fossen menanggung langsung gaya apung +2,0 N, inersia, dan drag referensi sejak awal gerak sehingga integrator 18-state tidak mengalami windup transien dan fokus menolak sisa gangguan arus tak terukur."
    )
    add_bullet(
        doc,
        "Keterbatasan Simulasi & Kejujuran Ilmiah: ",
        "Model MIL belum menyertakan dinamika kabel tether katenari fleksibel dan perubahan densitas lokal, serta membuktikan bahwa tanpa referensi posisi absolut USBL (hanya IMU + Bar30 + DVL -> observability 10/12), posisi horizontal x-y tetap tidak teramati sehingga rawan mengalami drift jangka panjang."
    )
    add_bullet(
        doc,
        "Posisi Metode Tuning & Arah Riset Masa Depan (Future Work): ",
        "Ziegler-Nichols, Bryson's Rule, fungsi Lyapunov, hingga optimasi metaheuristik (PSO/GA/Bat Algorithm) merupakan metode penalaan parameter offline di atas struktur kendali yang dipilih. Untuk pengembangan lanjut, Proposed FF + LQR-I dapat dipadukan dengan Disturbance Observer (DOB) adaptif atau ditingkatkan ke Nonlinear MPC (NMPC)."
    )

    # =========================================================================
    # BAB 7
    # =========================================================================
    add_heading(doc, "BAB 7. KESIMPULAN, KEPUTUSAN FINAL & SOP VALIDASI LAPANGAN (TAHAP 8–9)", level=1)
    add_body(
        doc,
        "Proposed Fossen Feedforward + 18-State LQR-I ditetapkan sebagai pengendali utama MANTRA BlueROV2 Heavy, didampingi Nonlinear Model-Based PID sebagai cadangan berbasis PID. Untuk menjembatani Sim-to-Real Gap menuju pengujian HIL Pixhawk dan uji kolam (Tahap 9), ditetapkan SOP 5-Langkah Troubleshooting Lapangan:"
    )
    add_bullet(doc, "1. Uji Urutan & Polaritas 8 Motor (Dry/Wet Motor Test): ", "Uji T1–T8 satu per satu pada bukaan rendah (1550 PWM); pastikan pemetaan kanal dan arah putar propeler CW/CCW sesuai matriks alokasi (T1–T4 horizontal vectored, T5–T8 vertikal FR-V, FL-V, BR-V, BL-V).")
    add_bullet(doc, "2. Audit Kerangka Koordinat & Sensor: ", "Pastikan kesesuaian tanda konvensi NED/FRD terhadap ENU/FLU, kalibrasi barometer Bar30, dan periksa deviasi kompas akibat arus kabel daya.")
    add_bullet(doc, "3. Uji Tanda Umpan Balik P-Only Satu Sumbu: ", "Matikan sementara Ki dan Kd di kolam dangkal bertali pengaman; beri simpangan manual kecil pada yaw dan heave untuk memastikan gaya pemulih bekerja melawan arah simpangan.")
    add_bullet(doc, "4. Perekaman Wajib 4 Sinyal Diagnostik: ", "Rekam serempak state terukur, referensi trajektori, komando gaya/state integral kontroler, serta PWM aktual T1–T8 + tegangan baterai.")
    add_bullet(doc, "5. De-Tuning Terukur & Penyesuaian Ballast: ", "Turunkan gain kecepatan 20–30% bila muncul osilasi akibat latensi sensor nyata, dan setel timah pemberat agar apung fisik berada di +1,5 s.d. +2,5 N.")

    # =========================================================================
    # BAB 8
    # =========================================================================
    add_heading(doc, "BAB 8. LAMPIRAN ARTEFAK & DAFTAR PUSTAKA", level=1)
    add_bullet(doc, "Artefak Data & Kode: ", "Rekap_Uji_6_Kontroler_MANTRA.xlsx, controller_config.yaml, experiment_protocol_s1_s9.yaml, controllers_6dof_suite.py, generate_block_diagram_ff_lqri.py, run_s1_to_s9_full_6controllers.py, ros2_moos_bridge.py, control_arbiter.py, dan dashboard_control.py.")
    add_bullet(doc, "Fossen, T. I. (2021 & 1994): ", "Handbook of Marine Craft Hydrodynamics and Motion Control (2nd ed., Wiley) & Guidance and Control of Ocean Vehicles.")
    add_bullet(doc, "Wu, C.-J. (2018): ", "6-DoF Modelling and Control of a Remotely Operated Vehicle, Master's Thesis, Flinders University (Tabel 5.1–5.3, Pers. 4.39, 4.53, 4.62 & Subbab 6.2).")
    add_bullet(doc, "Sandøy, S. S. (2016): ", "System Identification and Control of BlueROV, Master's Thesis, NTNU.")
    add_bullet(doc, "Ogata, K. (2010) & Slotine, J.-J. E. & Li, W. (1991): ", "Modern Control Engineering (5th ed., Prentice Hall) & Applied Nonlinear Control (Prentice Hall).")
    add_bullet(doc, "Nabila, dkk. & Tim Riset MANTRA ROV (2026): ", "Seri Modul Teknis 12 Tahap Pemodelan dan Sistem Kendali BlueROV2 Heavy — Studi Kasus Perairan Pantai Sadeng.")

    doc.save(DOCX_OUT)


def main():
    os.makedirs(DOCS_DIR, exist_ok=True)
    with open(MD_OUT, "w", encoding="utf-8") as f:
        f.write(build_markdown_content())
    print(f"[OK] Markdown saved : {MD_OUT}")

    build_docx_document()
    print(f"[OK] DOCX saved     : {DOCX_OUT}")

    try:
        subprocess.run(
            ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", DOCS_DIR, DOCX_OUT],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=45,
        )
        if os.path.isfile(PDF_OUT):
            print(f"[OK] PDF saved      : {PDF_OUT}")
    except Exception as e:
        print(f"[WARN] PDF conversion skipped: {e}")


if __name__ == "__main__":
    main()
