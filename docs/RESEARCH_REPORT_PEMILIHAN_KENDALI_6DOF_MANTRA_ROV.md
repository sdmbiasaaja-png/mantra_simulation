# LAPORAN PENELITIAN REKAYASA SISTEM KENDALI WAHANA BAWAH AIR
## Evaluasi Komparatif 6 Arsitektur Kendali 6-DOF (Protokol MIL S1–S9 & Validasi SIL 4-Waypoint Pantai Sadeng) pada Wahana MANTRA BlueROV2 Heavy

**Peneliti / Penyusun:** Muhammad Syaamil Robbani  
**Platform Wahana:** BlueROV2 Heavy Configuration (8 Thruster T200 Vectored + Vertikal, 6-DOF Penuh)  
**Rujukan Model Fisik Primer:** Chu-Jou Wu (Flinders University, 2018) & Thor I. Fossen (Wiley, 2021)  
**Tanggal Laporan:** 30 November 2026  

---

## BAB 1. PENDAHULUAN, PETA METODOLOGI 9 TAHAP & HIPOTESIS

### 1.1 Latar Belakang & Rumusan Masalah
Operasi survei dan inspeksi bawah air oleh wahana *Remotely Operated Vehicle* (ROV) kelas observasi-kerja ringan seperti **MANTRA BlueROV2 Heavy** di perairan pesisir selatan Jawa—khususnya **Perairan Pantai Sadeng, Gunungkidul**—menghadapi empat tantangan fisik utama yang saling terkait:
1. **Ketiadaan Sinyal GPS Bawah Air & Gangguan Arus Pesisir:** Arus bawah permukaan (*subsea current* sekitar $0{,}25	ext{–}0{,}40	ext{ m/s}$) serta fluktuasi orbital gelombang secara kontinu mendorong bodi wahana keluar dari lintasan survei.
2. **Gaya Apung Positif Pasif ($\Delta B = +2{,}0	ext{ N}$):** Dengan berat $W = 112{,}8	ext{ N}$ dan gaya apung $B = 114{,}8	ext{ N}$, wahana dirancang mengapung pasif saat darurat (*fail-safe*), namun menuntut dorongan vertikal tunak ke bawah agar mampu mengunci kedalaman secara presisi tanpa *steady-state offset*.
3. **Kopling Nonlinier Inersia–Coriolis & Efek Bandul Hidrostatik:** Jarak pusat gravitasi terhadap pusat apung ($z_g = +0{,}02	ext{ m}$) menciptakan momen pemulih pasif pada sumbu *roll* dan *pitch* dengan redaman hidrodinamika alami yang sangat tipis, serta kopling silang ketika wahana bermanuver serentak di 6 derajat kebebasan (*6-DOF*).
4. **Batas Fisik & Kesehatan Mekanikal 8 Thruster T200:** Setiap aktuator dibatasi pada rentang gaya $[-40{,}0, +40{,}0]	ext{ N}$ dengan konstanta waktu dinamika propulsi $	au_m = 0{,}05	ext{ s}$. Hukum kendali yang agresif namun kasar (memicu osilasi frekuensi tinggi atau *chattering*) berisiko memanaskan *Electronic Speed Controller* (Basic ESC 30A) dan mempercepat keausan segel mekanis motor bawah air.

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

Berdasarkan pengujian komparatif menyeluruh terhadap **6 arsitektur sistem kendali 6-DOF** pada wahana BlueROV2 Heavy melintasi **8 skenario deterministik (`S1`–`S8`)** dan **360 simulasi acak Monte Carlo (`S9`, 60 run berpasangan per kontroler)** di bawah standar keadilan ketat (*unmeasured blind current*, RK4 $50	ext{ Hz}$, saturasi $\pm 40	ext{ N}$, dinamika motor $	au_m = 0{,}05	ext{ s}$), diperoleh keputusan rekayasa utama berikut:

1. **Pengendali Utama Terpilih (Juara Umum Rekayasa): `Proposed Fossen Feedforward + 18-State LQR-I` (`proposed_ff_lqri`)**
   - **Status Optimasi Multi-Objektif:** Terbukti berada pada garis depan **Pareto-Optimal (`YA`)** antara ketelitian posisi dan kehalusan sinyal aktuator, serta mendominasi `Model-Based PID` secara langsung pada kedua sumbu tersebut sekaligus.
   - **Empat Bukti Kuantitatif Utama:**
     - **Akurasi Arus Pantai Sadeng (`S3`, $0{,}25	ext{ m/s}$):** Meraih `RMSE 3D = 0,0578 m` ($5{,}8	ext{ cm}$) dengan **galat tunak (*steady-state error*) nyaris nol mutlak `0,0001 m` (`0,1 mm`)**—memangkas galat `18-State LQR-I` murni sebesar **75,6%** (`0,2366 m` $ightarrow$ `0,0578 m`) dan lebih unggul **100× lipat** dalam ketepatan tunak dibanding `Model-Based PID` (`11,9 mm`).
     - **Respon Transien Cepat & Teredam (`S1`):** Menekan *overshoot* kedalaman dari `12,27%` (pada `LQR-I` murni) menjadi hanya **`1,13%`** dan memangkas waktu tunak (*settling time*) hampir separuhnya (`10,34 s` $ightarrow$ **`5,32 s`**).
     - **Ketahanan Statistik Monte Carlo 60-Run (`S9`):** Tingkat kelulusan **`100,0%`** dengan batas kasus terburuk persentil ke-95 terbaik di kelas aktuator aman (**`P95 = 0,2175 m`** vs `MB-PID 0,2482 m` dan `PID 0,3183 m`) serta rerata galat tunak hanya `5,8 mm`.
     - **Kesehatan Aktuator & Kekebalan Derau Sensor (`S8`):** Bebas saturasi (**`0,00%`**) dengan laju perubahan gaya yang sangat halus (**`RMS Slew Rate = 2,684 N/s`**)—**`10,7 kali lipat lebih halus`** daripada `Model-Based SMC` (`28,743 N/s`) dan `33%` lebih tenang dibanding `Model-Based PID` (`4,000 N/s`).

2. **Klasifikasi Kelayakan 5 Pengendali Pembanding:**
   - **Cadangan Terbaik Kedua:** `Nonlinear Model-Based PID (Wu 2018)` (`NOPI = 0,2511`, lulus Monte Carlo `100%`, unggul tipis pada lintasan heliks `S6 = 0,1311 m`), direkomendasikan sebagai kontroler cadangan berbasis struktur PID.
   - **Tidak Direkomendasikan untuk Operasi Harian (Risiko *Chattering*):** `Model-Based SMC` meskipun meraih RMSE terkecil (`0,0353 m`), mengalami ledakan *chattering* `28,743 N/s` saat terpapar derau sensor `S8`.
   - **Gugur Kelayakan Misi Berarus:** `Standard 12-State LQR` gagal menahan arus dan ketidakpastian parameter (`RMSE S7 = 1,6434 m`, hanya lulus `21,7%` pada Monte Carlo).
   - **Baseline Konvensional:** `Conventional 6-DOF PID` dan `18-State LQR-I` lulus `100%` uji kestabilan, namun memiliki galat transien 2 hingga 4 kali lebih besar dibandingkan `Proposed FF + LQR-I`.

3. **Kesiapan Integrasi SIL (Gazebo Harmonic + ArduSub + MOOS-IvP):**
   - Ketiga hukum kendali representatif (`CASCADED PID`, `LQR-I 18-ST`, dan `FF + LQR-I`) telah ditanamkan secara *live-selectable* pada jembatan kendali ROS 2 dan konsol industri `dashboard_control.py`, dilengkapi pembekuan memori integral otomatis saat *obstacle avoidance* serta stabilisasi sikap `STABILIZE` $400	ext{ Hz}$ pada mode `3D HOLD`.

---

## BAB 3. PEMODELAN FISIK, *STATE-SPACE* & AUDIT KESEHATAN SISTEM

### 3.1 Ringkasan Plant Nonlinier 6-DOF & Alokasi 8 Thruster (Tahap 1)
Dinamika wahana dirumuskan dalam konvensi SNAME menggunakan kerangka inersia **North-East-Down (NED)** untuk vektor posisi-sikap $oldsymbol{\eta} = [x, y, z, \phi, 	heta, \psi]^T$ dan kerangka bodi **Forward-Right-Down (FRD)** untuk kecepatan $oldsymbol{
u} = [u, v, w, p, q, r]^T$:
$$(\mathbf{M}_{RB} + \mathbf{M}_A)\dot{oldsymbol{
u}} + \mathbf{C}_{RB}(oldsymbol{
u})oldsymbol{
u} + \mathbf{C}_A(oldsymbol{
u}_r)oldsymbol{
u}_r + \mathbf{D}(oldsymbol{
u}_r)oldsymbol{
u}_r + \mathbf{g}(oldsymbol{\eta}) = oldsymbol{	au} + \mathbf{M}_A\dot{oldsymbol{
u}}_c^b$$
di mana $oldsymbol{
u}_r = oldsymbol{
u} - oldsymbol{
u}_c^b$ adalah kecepatan relatif terhadap arus laut irrotasional. Parameter fisik mengacu pada identifikasi eksperimental Chu-Jou Wu (2018) untuk konfigurasi **BlueROV2 Heavy**:
- ** Inersia & Hidrostatik:** $m = 11{,}5	ext{ kg}$, $W = 112{,}8	ext{ N}$, $B = 114{,}8	ext{ N}$ (apung bersih $+2{,}0	ext{ N}$ ke atas sehingga pada kondisi datar $g_z = -(W-B) = +2{,}0	ext{ N}$), $\mathbf{r}_g = [0, 0, 0{,}02]^T	ext{ m}$, $\mathbf{r}_b = \mathbf{0}$, dan momen inersia utama $I_x = I_y = I_z = 0{,}16	ext{ kg}\cdot	ext{m}^2$.
- **Massa Tambahan (*Added Mass*):** $	ext{diag}(5{,}5,\; 12{,}7,\; 14{,}57,\; 0{,}12,\; 0{,}12,\; 0{,}12)$ dalam satuan SI.
- **Redaman Hidrodinamika:** Kombinasi redaman viskos linier $\mathbf{D}_L = 	ext{diag}(4{,}03,\; 6{,}22,\; 5{,}18,\; 0{,}07,\; 0{,}07,\; 0{,}07)$ dan seret vorteks kuadratik $\mathbf{D}_{NL} = 	ext{diag}(18{,}18,\; 21{,}66,\; 36{,}99,\; 1{,}55,\; 1{,}55,\; 1{,}55)$.
- **Empat Asumsi Penyederhanaan Terukur:** (1) Bodi kaku simetris sehingga suku inersia silang diabaikan; (2) aliran arus laut diasumsikan irrotasional lokal; (3) kopling hidrodinamika off-diagonal orde tinggi diabaikan pada kecepatan jelajah rendah ($< 1	ext{ m/s}$); dan (4) gaya gangguan kabel *tether* dimodelkan melalui skenario gangguan eksternal (`S2`).
- **Alokasi 8 Thruster ($\mathbf{T}_{6	imes 8}$):** Empat thruster horizontal berkonfigurasi *vectored* $45^\circ$ (T1–T4) dan empat thruster vertikal (T5–T8) dipetakan memakai *Moore-Penrose pseudoinverse* $\mathbf{f}_{	ext{cmd}} = \mathbf{T}^+oldsymbol{	au}_{	ext{cmd}}$ dengan $	ext{rank}(\mathbf{T}) = 6$ penuh dan bilangan kondisi baik ($\kappa = 8{,}364$), sehingga wahana *fully-actuated* di seluruh 6 sumbu.

### 3.2 Linearisasi Kesetimbangan *Hover* 12-State & Augmentasi 18-State (Tahap 2)
Untuk perancangan kendali optimal berbasis ruang keadaan, persamaan nonlinier dilinearisasi di sekitar titik setimbang *hover* diam ($\phi_0 = 	heta_0 = 0$, $oldsymbol{
u}_0 = \mathbf{0}$) dengan kompensasi gaya apung statis $oldsymbol{	au}_0 = \mathbf{g}(oldsymbol{\eta}_0) = [0, 0, +2{,}0	ext{ N}, 0, 0, 0]^T$:
- **Konsekuensi Fisik Linearisasi:** Pada $oldsymbol{
u}_0 = \mathbf{0}$, turunan parsial suku Coriolis dan redaman kuadratik $\mathbf{D}_{NL}|oldsymbol{
u}_r|oldsymbol{
u}_r$ bernilai nol. Artinya, matriks dinamika linear $\mathbf{A}_{12	imes 12}$ hanya melihat redaman linier $\mathbf{D}_L$ dan kekakuan hidrostatik $\mathbf{G} = \partial\mathbf{g}/\partialoldsymbol{\eta}|_0$. Hal ini justru memberikan desain umpan balik yang aman (konservatif), karena di kecepatan nyata redaman kuadratik air menambah margin kestabilan pasif.
- **Kebutuhan Augmentasi 18-State (`LQR-I`):** Sistem 12-state ($\mathbf{x}_{12} = [\mathbf{e}_\eta^T, 	ilde{oldsymbol{
u}}^T]^T$) hanya menghasilkan kendali proporsional-derivatif multivariabel tanpa memori masa lalu. Dengan menambahkan 6 state integral galat posisi/sikap $\dot{\mathbf{z}} = \mathbf{e}_b$, terbentuk ruang keadaan **18-state** ($\mathbf{x}_{18} = [\mathbf{e}_b^T, \mathbf{z}^T, 	ilde{oldsymbol{
u}}^T]^T$) yang menjamin penolakan gangguan konstan secara asimtotik, dipadukan skema *back-calculation anti-windup* saat thruster menyentuh batas $\pm 40	ext{ N}$.

### 3.3 Hasil Audit Kesehatan Sistem & Penapis EKF (Tahap 3 & Tahap 4)
Verifikasi numerik pada matriks ruang keadaan menghasilkan empat kesimpulan fondasi desain:
1. **Spektrum 12 *Open-Loop Poles* ($\lambda(\mathbf{A}_{12})$):**
   - Terdapat **4 nilai eigen tepat di titik asal ($\lambda = 0$)** yang bersesuaian dengan posisi translasi $(x, y, z)$ dan sudut hadap $(\psi)$—membuktikan secara matematis bahwa wahana tidak memiliki gaya pemulih posisi/kompas alami dan pasti hanyut tanpa lup tertutup.
   - Terdapat **4 nilai eigen riil negatif murni** dari redaman viskos translasi dan *yaw* ($\lambda_u = -0{,}237$, $\lambda_v = -0{,}257$, $\lambda_w = -0{,}199$, $\lambda_r = -0{,}250	ext{ s}^{-1}$).
   - Terdapat **2 pasang kutub kompleks konjugat beredaman sangat rendah** pada dinamika terkopel *roll* ($\lambda_{\phi} = -0{,}128 \pm j\,2{,}86	ext{ rad/s}$) dan *pitch* ($\lambda_{	heta} = -0{,}129 \pm j\,2{,}87	ext{ rad/s}$, rasio redaman $\zeta pprox 4{,}5\%$) akibat efek bandul pusat berat $z_g = 2	ext{ cm}$ di bawah pusat apung—menjelaskan mengapa wahana mudah mengayun miring bila *roll/pitch* tidak diredam aktif.
2. **Keterkendalian (*Controllability*):** Matriks keterkendalian Kalman mencapai pangkat penuh **`Rank = 12 / 12`** untuk sistem dasar dan **`Rank = 18 / 18`** untuk sistem teraugmentasi integral (lulus uji Popov-Belevitch-Hautus di seluruh mode).
3. **Keteramatan Sensor (*Observability*):**
   - Konfigurasi sensor **tanpa USBL** (hanya IMU + barometer kedalaman Bar30 + magnetometer + DVL) menghasilkan **`Rank = 10 / 12`**, karena DVL hanya mengukur kecepatan bodi $(u, v, w)$ sedangkan posisi absolut horizontal $(x, y)$ tetap tidak teramati (*unobservable*) sehingga integrasi kecepatan semata pasti mengalami *dead-reckoning drift*.
   - Penambahan referensi posisi absolut akustik **USBL** (atau lokalisasi visual/SLAM) memulihkan keteramatan penuh menjadi **`Rank = 12 / 12`**.
4. **Peran EKF pada Lup Tertutup:** Pada ranah MIL, EKF menyaring derau pengukuran sebelum masuk ke pengali matriks gain kontroler; sedangkan pada arsitektur SIL Gazebo/ArduSub, fungsi fusi keadaan didelegasikan langsung ke estimator industri **ArduSub `NavEKF3` (24-state)** yang menggabungkan IMU cepat $400	ext{ Hz}$, barometer, kompas, dan *external vision/acoustic pose*.

---

## BAB 4. RANCANGAN 6 PENGENDALI, STRATEGI *TUNING* & PROTOKOL UJI

### 4.1 Perencana Jalur Gerak Halus (*Quintic Smoothstep*)
Memberikan perubahan target tangga (*hard step*) secara mendadak memaksa galat awal besar yang langsung menjenuhkan ke-8 thruster pada batas $\pm 40	ext{ N}$. Oleh karena itu, modul `trajectory_generator.py` membangkitkan profil transisi polinomial orde lima (*Quintic Smoothstep*) terparameterisasi waktu ternormalisasi $	au = (t - t_0)/T \in [0, 1]$:
$$s(	au) = 10	au^3 - 15	au^4 + 6	au^5, \quad \dot{s}(	au) = rac{30	au^2 - 60	au^3 + 30	au^4}{T}, \quad \ddot{s}(	au) = rac{60	au - 180	au^2 + 120	au^3}{T^2}$$
Polinomial ini menjamin kontinuitas kelas $C^2$ ($\dot{s}(0)=\dot{s}(1)=0$ dan $\ddot{s}(0)=\ddot{s}(1)=0$), sehingga aktuator berakselerasi lembut tanpa sentakan (*infinite jerk*) dan menyuplai tripel referensi konsisten $(oldsymbol{\eta}_d, oldsymbol{
u}_d, \dot{oldsymbol{
u}}_d)$ bagi kontroler berbasis model.

### 4.2 Enam Arsitektur Pengendali & Parameter *Tuning* Terkunci (`controller_config.yaml`)
Keenam pengendali disetel menggunakan skala fisik seragam **Aturan Bryson (*Bryson's Rule*)** pada skenario kalibrasi `S0`, lalu **dibekukan (*frozen*)** untuk seluruh pengujian `S1`–`S9`. Demi menjamin keadilan mutlak, diterapkan standar **Arus Buta (*Unmeasured Blind Current*, `enable_current_feedforward: false`)**, artinya tidak ada satu pun kontroler yang diberi bocoran vektor kecepatan arus laut.

| No | ID & Nama Kontroler | Prinsip Kerja Inti | Parameter Tuning Terkunci `[x, y, z, roll, pitch, yaw]` | Mekanisme Pengaman |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **`pid`**<br>Conventional 6-DOF PID | Kendali SISO terpisah 6 kanal murni dari galat posisi/sudut tanpa model hidrodinamika maupun kompensasi apung. | `Kp = [40, 40, 60, 8, 8, 15]`<br>`Ki = [2.0, 2.0, 5.0, 0.5, 0.5, 1.0]`<br>`Kd = [25, 25, 35, 4, 4, 8]` | Klip integral `i_limit = [30,30,40,5,5,10]` + *Back-calc anti-windup* ($T_t=1{,}0	ext{ s}$) |
| **2** | **`lqr`**<br>Standard 12-State LQR | Kendali optimal MIMO hasil persamaan Riccati (`CARE`) pada model linear *hover* ditambah kompensasi *trim* statis $+2{,}0	ext{ N}$. | `Q_pos = [100, 100, 150, 30, 30, 60]`<br>`Q_vel = [15, 15, 25, 5, 5, 10]`<br>`R = [1, 1, 1, 1, 1, 1]` | *Equilibrium trim* hidrostatik aktif; tanpa state integral |
| **3** | **`lqri`**<br>18-State MIMO LQR-I | Augmentasi LQR MIMO dengan 6 state integral galat kerangka bodi untuk menolak gangguan konstan hingga galat tunak nol. | `Q_eb = [100, 100, 180, 30, 30, 60]`<br>`Q_z = [40, 40, 80, 10, 10, 20]`<br>`Q_nu = [15, 15, 25, 5, 5, 10]`, `R = diag(1)` | `z_limit = [20,20,30,5,5,10]` + *Back-calc anti-windup* ($T_t=1{,}0	ext{ s}$) |
| **4** | **`smc`**<br>Model-Based 6-DOF SMC | Kendali kokoh nonlinier berbasis permukaan luncur $\mathbf{s} = 	ilde{oldsymbol{
u}} + oldsymbol{\Lambda}\mathbf{e}_b$ untuk memaksa trajektori tetap di rel terlepas dari gangguan. | `lambda = [1.5, 1.5, 2.0, 1.2, 1.2, 1.5]`<br>`K_smc = [15, 15, 25, 3, 3, 8]`<br>`phi = [0.10, 0.10, 0.10, 0.08, 0.08, 0.10]` | Fungsi saturasi lapisan batas kontinu $	ext{sat}(\mathbf{s}/oldsymbol{\phi})$ peredam *chattering* |
| **5** | **`mb_pid`**<br>Nonlinear Model-Based PID | Struktur PID nonlinier referensi virtual (Wu 2018 Subbab 6.2) yang mengompensasi gaya hidrostatik, Coriolis, dan redaman nominal. | `lambda = [1.2, 1.2, 1.8, 1.0, 1.0, 1.2]`<br>`Kd = [20, 20, 30, 3.5, 3.5, 7.0]`<br>`Ki = [1.5, 1.5, 3.0, 0.4, 0.4, 0.8]` | `i_limit = [20,20,30,5,5,8]` + *Back-calc anti-windup* ($T_t=1{,}0	ext{ s}$) |
| **6** | **`proposed_ff_lqri`**<br>**Proposed Fossen FF + LQR-I** | Menggabungkan *feedforward* dinamika invers Fossen $oldsymbol{	au}_{	ext{FF}}(oldsymbol{\eta}_d, oldsymbol{
u}_d, \dot{oldsymbol{
u}}_d)$ dengan umpan balik optimal `18-State LQR-I`. | `Q_eb = [120, 120, 200, 35, 35, 70]`<br>`Q_z = [50, 50, 100, 10, 10, 25]`<br>`Q_nu = [18, 18, 28, 6, 6, 12]`, `R = diag(1)` | `z_limit = [20,20,30,5,5,10]` + *Back-calc anti-windup* ($T_t=1{,}0	ext{ s}$), *blind current* |

### 4.3 Diagram Blok Sistem Kendali Usulan (`Proposed Fossen FF + 18-State LQR-I`)
![Diagram Blok Proposed FF + 18-State LQR-I](../control_benchmarks/figures/six_ctrl_07_block_diagram_ff_lqri.png)  
*Gambar 4.1 — Diagram blok arsitektur kendali usulan `Proposed Nonlinear Fossen Feedforward (FF) + 18-State LQR-I` pada wahana 6-DOF MANTRA BlueROV2 Heavy (selaras konvensi Wu 2018 Gambar 6.4 dan terverifikasi 100% terhadap `controllers_6dof_suite.py`).*

Alur sinyal lup tertutup pada Gambar 4.1 bekerja melalui empat mekanisme terpadu:
1. **Percabangan Referensi Halus (*Quintic Smoothstep*):** Generator lintasan kelas $C^2$ menyuplai $(oldsymbol{\eta}_d, \dot{oldsymbol{\eta}}_d, \ddot{oldsymbol{\eta}}_d)$ ke dua jalur: (a) ke atas menuju blok **Fossen Nonlinear Feedforward** untuk menghitung gaya proaktif $oldsymbol{	au}_{	ext{FF}} = \mathbf{M}\dot{oldsymbol{
u}}_d + \mathbf{C}_{RB}(oldsymbol{
u}_d)oldsymbol{
u}_d + \mathbf{C}_A(oldsymbol{
u}_d)oldsymbol{
u}_d + \mathbf{D}(oldsymbol{
u}_d)oldsymbol{
u}_d + \mathbf{g}(oldsymbol{\eta}_d)$ tanpa bocoran arus (*blind current*), dan (b) lurus menuju penjumlah pertama ($\mathbf{e} = oldsymbol{\eta}_d - oldsymbol{\eta}$) lalu dipetakan ke kerangka bodi ($\mathbf{e}_b$) melalui kinematika invers $\mathbf{J}^{-1}(oldsymbol{\eta})$ / $	ext{diag}(\mathbf{R}^T(oldsymbol{\Theta}), \mathbf{I}_3)$.
2. **Umpan Balik Optimal `18-State LQR-I` (`CARE`) & *Back-Calculation Anti-Windup*:** Galat bodi $\mathbf{e}_b$, state integral $\mathbf{z}_I$, dan umpan balik kecepatan bodi $oldsymbol{
u}$ membentuk aksi koreksi MIMO $oldsymbol{	au}_{	ext{LQRI}} = \mathbf{K}_P\mathbf{e}_b + \mathbf{K}_I\mathbf{z}_I + \mathbf{K}_D(oldsymbol{
u}_d - oldsymbol{
u})$. Saat salah satu thruster T200 menyentuh batas $\pm 40	ext{ N}$, selisih wrench aktual terhadap komando ($\Deltaoldsymbol{	au} = oldsymbol{	au}_A - oldsymbol{	au}_{	ext{cmd}}$) diumpanbalikkan melalui suku $+rac{1}{T_t}\mathbf{K}_I^{-1}\Deltaoldsymbol{	au}$ ($T_t = 1{,}0	ext{ s}$) **langsung ke turunan integrator** ($\dot{\mathbf{z}}_I = \mathbf{e}_b + rac{1}{T_t}\mathbf{K}_I^{-1}\Deltaoldsymbol{	au}$) agar memori integral tidak mengalami *windup*.
3. **Alokasi Propulsi & Plant 6-DOF Fossen:** Total komando $oldsymbol{	au}_{	ext{cmd}} = oldsymbol{	au}_{	ext{FF}} + oldsymbol{	au}_{	ext{LQRI}}$ didistribusikan oleh *Moore-Penrose pseudoinverse* $\mathbf{f} = \mathbf{T}^+oldsymbol{	au}_{	ext{cmd}} \in \mathbb{R}^8$ menuju 8 thruster T200 ($\pm 40	ext{ N}$, jeda motor $	au_m = 0{,}05	ext{ s}$). Gaya aktual $oldsymbol{	au}_A = \mathbf{T}\mathbf{f}_{	ext{act}}$ berjumlah dengan gangguan eksternal arus Pantai Sadeng ($oldsymbol{	au}_{	ext{dist}}$) sebelum diintegrasikan oleh dinamika kinetika Fossen ($\dot{oldsymbol{
u}} ightarrow oldsymbol{
u}$) dan kinematika Euler ($\dot{oldsymbol{\eta}} = \mathbf{J}(oldsymbol{\eta})oldsymbol{
u} ightarrow oldsymbol{\eta}$).

### 4.4 Matriks Protokol Pengujian Bertingkat (MIL `S1`–`S9` & SIL 4-Waypoint)
Pengujian dirancang meningkat dari kondisi nominal hingga penyiksaan stokastik gabungan:
1. **Protokol MIL (`experiment_protocol_s1_s9.yaml`):**
   - **`S1` (Air Tenang — 30 s):** Transisi *quintic* ke $[2{,}0,\; 1{,}5,\; 2{,}5	ext{ m},\; \psi=30^\circ]$ tanpa arus ($V_c = 0$).
   - **`S2` (Gangguan Gaya/Momen Bodi — 30 s):** Transisi `S1` ditambah beban konstan tak terukur $oldsymbol{	au}_{	ext{dist}} = [15, -10, 8	ext{ N}, 1, -1, 2	ext{ N}\cdot	ext{m}]$ (representasi tarikan *tether*/muatan asimetris).
   - **`S3` (Arus Konstan Pantai Sadeng — 30 s):** Melawan arus bawah permukaan $V_c = 0{,}25	ext{ m/s}$ arah $45^\circ$ horizontal NED.
   - **`S4` (Arus Fluktuatif Gelombang — 40 s):** Arus berdenyut sinusoidal $V_c(t) = 0{,}25 + 0{,}025\sin(2\pi \cdot 0{,}05 t)	ext{ m/s}$.
   - **`S5` (Step Serentak 6-DOF — 30 s):** Perintah serentak $[3{,}0,\; 2{,}0,\; 4{,}0	ext{ m},\; 10^\circ,\; 5^\circ,\; 45^\circ]$ di bawah arus $0{,}25	ext{ m/s}$ untuk menguji kopling silang 6 sumbu.
   - **`S6` (Lintasan Heliks 3D Kontinu — 40 s):** Manuver spiral radius $2{,}0	ext{ m}$ ($T=20	ext{ s}$) sambil menyelam $v_z = 0{,}05	ext{ m/s}$ di bawah arus $0{,}25	ext{ m/s}$.
   - **`S7` (Ketidakpastian Parameter Plant — 30 s):** Massa & *added mass* fisik sesungguhnya diperberat $+20\%$ sedangkan redaman linier & kuadratik diperkecil $-20\%$ tanpa diketahui kontroler.
   - **`S8` (Derau Sensor Realistis — 30 s):** Injeksi Gaussian noise pada pengukuran ($\sigma_{	ext{pos}}=1	ext{ cm}$, $\sigma_{	ext{att}}=0{,}2^\circ$, $\sigma_v=5	ext{ mm/s}$, $\sigma_\omega=0{,}05^\circ/	ext{s}$) untuk mengukur amplifikasi *chattering* thruster.
   - **`S9` (Monte Carlo 360 Run = 60 Run Berpasangan/Kontroler — 20 s/run):** Pengacakan simultan arus $[0{,}10, 0{,}40]	ext{ m/s}$, arah $[0^\circ, 360^\circ]$, variasi massa $\pm 15\%$, variasi redaman $\pm 25\%$, *jitter* target $\pm 0{,}2	ext{ m}$, dan derau sensor (`seed_base = 1000`).
2. **Protokol SIL 4-Waypoint Pantai Sadeng (Gazebo Harmonic + ArduSub + MOOS-IvP):**
   - Rute persegi panjang 4 titik survei: $(0,0) ightarrow (24,0) ightarrow (24,-8) ightarrow (0,-8) ightarrow (0,0)	ext{ m}$ pada kedalaman konstan $3{,}0	ext{ m}$ lengkap dengan penghindaran rintangan bawah air dan injeksi arus BMKG Pantai Sadeng (`Fx = 2,0 N, Fy = 6,0 N`), membandingkan secara identik `CASCADED PID`, `LQR-I (18-ST)`, dan `FF + LQR-I`.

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
   *Makna Teknis:* Pada `S1` (kiri), `LQR-I` murni menunjukkan *overshoot* kedalaman `12,27%` akibat fase pengisian awal integrator terhadap gaya apung $+2{,}0	ext{ N}$, sementara `Proposed FF + LQR-I` langsung menyuplai kompensasi hidrostatik & inersia sejak $t=0$ sehingga kurva kedalaman menempel ketat pada referensi ($T_s = 5{,}32	ext{ s}$). Pada `S3` berarus Pantai Sadeng (kanan), `Standard LQR` menyisakan galat menetap `20,5 cm`, sedangkan `Proposed FF + LQR-I` meredam galat ke `0,1 mm`.

2. **Pelacakan Lintasan Heliks 3D Kontinu (`S6`):**  
   ![Lintasan Heliks 3D S6](../control_benchmarks/figures/six_ctrl_02_helical_3d_trajectory_S6.png)  
   *Makna Teknis:* Saat bermanuver melingkar sambil menyelam melawan arus `0,25 m/s`, lingkaran `Standard LQR` tergeser hanyut ke arah tenggara. Sebaliknya, `Proposed FF + LQR-I`, `MB-PID`, dan `SMC` menjaga geometri silinder heliks tetap simetris dengan akurasi sudut hadap tangensial tinggi (`Yaw RMSE = 2,68°` pada `Proposed FF + LQR-I` vs `4,45°` pada `MB-PID`).

3. **Sensitivitas Derau Sensor & Bukti *Chattering* Aktuator (`S8`):**  
   ![Uji Chattering Aktuator S8](../control_benchmarks/figures/six_ctrl_03_actuator_chattering_S8.png)  
   *Makna Teknis:* Grafik ini membongkar kelemahan kritis `Model-Based SMC` di perangkat keras nyata. Meskipun sudah memakai lapisan batas $\phi = 0{,}10$, derau sensor realistis ($\sigma_{	ext{pos}}=1	ext{ cm}$) diamplifikasi oleh gain permukaan luncur menjadi osilasi gaya thruster frekuensi tinggi dengan **`RMS Slew Rate = 28,743 N/s`**. Sebaliknya, `Proposed FF + LQR-I` menghasilkan profil gaya thruster yang bersih dan tenang (**`2,684 N/s`**), bahkan lebih halus daripada `MB-PID` (`4,000 N/s`) maupun `Conventional PID` (`3,580 N/s`).

4. **Ketahanan Statistik 60-Run Monte Carlo (`S9`):**  
   ![Boxplot Monte Carlo S9](../control_benchmarks/figures/six_ctrl_04_monte_carlo_60runs_boxplot_S9.png)  
   *Makna Teknis:* Di bawah variasi acak arus hingga `0,40 m/s` dari segala arah serta melesetnya massa $\pm 15\%$ dan redaman $\pm 25\%$, `Proposed FF + LQR-I` mempertahankan sebaran galat yang sempit (`0,1302 ± 0,0498 m`, `P95 = 0,2175 m`) dan pada panel kanan (*zoom steady-state error*) mencatat median galat akhir paling rapat ke nol (`5,8 mm`) dibanding seluruh kandidat lainnya.

5. **Peta *Trade-Off Pareto Frontier* & Skor Komposit `NOPI`:**  
   ![Peta Pareto & Skor NOPI](../control_benchmarks/figures/six_ctrl_05_pareto_and_nopi_ranking.png)  
   *Makna Teknis:* Pada diagram pencar *Tracking RMSE vs Slew Rate* (kiri), `Proposed FF + LQR-I` menempati posisi bintang **Pareto-Optimal** di kuadran kiri-bawah (akurasi tinggi sekaligus sinyal aktuator paling tenang), mengungguli `MB-PID` pada kedua sumbu sekaligus.

### 5.3 Validasi *Software-in-the-Loop* (SIL) Misi 4-Waypoint Pantai Sadeng
Untuk memvalidasi kesiapan implementasi pada tumpukan perangkat lunak robotik sesungguhnya, ketiga arsitektur kendali representatif diuji pada simulator **Gazebo Harmonic + ArduSub SITL (`STABILIZE` 400 Hz) + MOOS-IvP + ROS 2 Humble** melintasi rute survei 4 waypoint Pantai Sadeng $(0,0) ightarrow (24,0) ightarrow (24,-8) ightarrow (0,-8) ightarrow (0,0)	ext{ m}$ di kedalaman $3{,}0	ext{ m}$ dengan gangguan arus bawah laut BMKG (`Fx = 2,0 N, Fy = 6,0 N`):
- **Penyempurnaan Integrasi SIL:** Telah diterapkan tiga pengaman praktis pada `ros2_moos_bridge.py` dan `control_arbiter.py`: (1) transformasi koordinat konsisten ENU/FLU $\leftrightarrow$ NED/FRD; (2) pembekuan memori integral horizontal otomatis selama *obstacle avoidance* aktif agar wahana tidak memutar di sekitar rintangan `Kapal_Selam`; serta (3) penyamaan mode FCU pada `3D HOLD` ke `STABILIZE` $400	ext{ Hz}$ sehingga kemiringan *roll* terkunci rata $0^\circ$ saat finis di titik asal.

**Tabel 5.2 — Rekapitulasi Telemetri Uji SIL 4-Waypoint Pantai Sadeng (`Fx = 2,0 N, Fy = 6,0 N`):**

| Hukum Kendali (`LAW`) | Durasi 1 Putaran | RMSE Lintas Jalur Lurus | RMSE Kedalaman (`3,0 m`) | Kedalaman Saat `3D HOLD` | Sikap `ROL / PIT` Saat `3D HOLD` | Perilaku Hindar `Kapal_Selam` |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **CASCADED PID** | 236.1 s | 7.030 m | 1.272 m | 2.990 m | -0.09° / +0.11° | Mulus melewati Paus_Biru & Kapal_Selam (0 putaran balik) |
| **LQR-I (18-ST)** | 78.4 s | 3.734 m | 1.527 m | 2.991 m | -0.06° / +0.17° | Mulus melewati Paus_Biru & Kapal_Selam (0 putaran balik) |
| **FF + LQR-I** | 79.7 s | 0.904 m | 0.013 m | 3.006 m | +0.74° / -0.33° | Mulus melewati Paus_Biru & Kapal_Selam (0 putaran balik) |

![SIL 1 Cascaded PID](../control_benchmarks/figures/sil_01_cascaded_pid.png)

![SIL 2 LQR-I 18-State](../control_benchmarks/figures/sil_02_lqri_18st.png)

![SIL 3 Proposed FF + LQR-I](../control_benchmarks/figures/sil_03_proposed_ff_lqri.png)

---

## BAB 6. PEMBAHASAN *TRADE-OFF*, KETERBATASAN & PEMETAAN METODE *TUNING*

### 6.1 Analisis *Trade-Off* Empat Dimensi & Alasan Pemilihan Juara
1. **Mengapa `Proposed FF + LQR-I` Mengungguli `Model-Based PID` Meskipun Skor `NOPI` Berselisih `0,009` (`0,2604` vs `0,2511`):**
   - Indeks komposit tunggal `NOPI` memberi bobot yang sama pada rata-rata *control effort* di mana `Standard LQR` memiliki angka semu sangat rendah (`1664 N²s`) karena membiarkan robot hanyut, ditambah keunggulan tipis `MB-PID` hanya pada satu skenario heliks (`S6`).
   - Sebaliknya, pengujian **dominasi Pareto** membuktikan bahwa **`Proposed FF + LQR-I` (`Pareto = YA`) mendominasi `MB-PID` (`Pareto = TIDAK`)**: rata-rata RMSE S1–S8 lebih rendah (`0,1162 m` vs `0,1213 m`), galat arus Pantai Sadeng `S3` & `S4` lebih kecil (`0,0578 m` vs `0,0676 m`) dengan galat tunak **100× lebih presisi** (`0,1 mm` vs `11,9 mm`), galat *Yaw* jauh lebih rapat (`1,157°` vs `1,741°`), batas terburuk `P95` Monte Carlo lebih aman (`0,2175 m` vs `0,2482 m`), dan guncangan gaya thruster saat ada derau sensor `33%` lebih halus (`2,684 N/s` vs `4,000 N/s`).
2. **Peran Krusial *Feedforward* Fossen terhadap `LQR-I` Murni:**
   - Pada `LQR-I` murni (`S3 RMSE = 0,2366 m`, `S1 Heave OS = 12,27%`), kontroler harus menunggu galat posisi muncul dan terakumulasi di integrator terlebih dahulu sebelum menghasilkan gaya lawan. Dengan menyuntikkan $oldsymbol{	au}_{	ext{FF}}(oldsymbol{\eta}_d, oldsymbol{
u}_d, \dot{oldsymbol{
u}}_d)$ di depan lup, beban inersia, Coriolis, drag trajektori, dan gaya apung $+2{,}0	ext{ N}$ langsung ditangani secara proaktif, sehingga tugas integrator `LQR-I` tinggal membersihkan sisa gangguan arus tak terukur—memangkas galat di arus Sadeng sebesar **75,6%**.
3. **Alasan Diskualifikasi `Model-Based SMC` dan `Standard 12-State LQR`:**
   - Seluruh tiga hipotesis Bab 1 terbukti 100%: `Standard LQR` gagal akibat ketiadaan integrator (`21,7%` lulus Monte Carlo), sementara `SMC` memicu *chattering* `28,743 N/s` pada `S8` yang berisiko merusak perangkat keras ESC dan thruster T200 dalam operasi berdurasi panjang.

### 6.2 Keterbatasan Simulasi (Kejujuran Ilmiah)
1. **Dinamika Kabel *Tether* Kontinu:** Simulasi MIL merepresentasikan tarikan kabel melalui gaya bodi konstan (`S2`), belum memodelkan geometri katenari fleksibel kabel *tether* terhadap kedalaman dan panjang uluran.
2. **Keteramatan Posisi Horizontal (`Rank 10/12` Tanpa USBL):** Sesuai temuan audit Tahap 3, DVL hanya menekan laju hanyut kecepatan namun tidak mengobservasi posisi absolut $(x, y)$; oleh sebab itu operasi jangka panjang di Pantai Sadeng memerlukan referensi posisi absolut **USBL** (atau koreksi visual/permukaan berkala) agar kontroler 18-state bebas dari *dead-reckoning position drift*.
3. **Asumsi Karakteristik Aktuator Simetris:** Model MIL memakai batas simetris $\pm 40	ext{ N}$, sedangkan propeler T200 fisik memiliki sedikit asimetri dorong maju terhadap mundur yang pada tahap SIL/HIL dikompensasi melalui kurva linearisasi PWM ESC.

### 6.3 Pemetaan Metode Optimasi *Tuning* & Pengembangan Lanjutan (*Future Work*)
Penting untuk membedakan antara **arsitektur hukum kendali *online*** (6 kontroler yang diadu di atas) dengan **metode pencarian parameter *tuning offline***:
- Dalam studi ini, *Bryson's Rule* dan persamaan aljabar Riccati (`CARE`) digunakan untuk penentuan matriks bobot $(\mathbf{Q}, \mathbf{R})$ secara analitis-fisik, sementara sintesis fungsi kandidat **Lyapunov** melandasi kestabilan `MB-PID` dan `SMC`. Metode klasik **Ziegler-Nichols** atau metaheuristik populasi seperti *Particle Swarm Optimization* (PSO), *Genetic Algorithm* (GA), dan *Bat Algorithm* (yang juga telah tersedia pada modul auto-tuner konsol) berperan sebagai pengoptimasi gain *offline* di atas struktur kontroler yang dipilih.
- Sebagai pengembangan tahap lanjut (*Future Work*), arsitektur **`Proposed FF + LQR-I`** dapat diperluas dengan **Pengamat Gangguan Adaptif (*Disturbance Observer* / DOB)** untuk mengestimasi arus lambat secara aman, atau ditingkatkan menuju **Nonlinear Model Predictive Control (NMPC)** apabila komputer pendamping (*companion computer*) memiliki kapasitas komputasi memadai untuk menyelesaikan optimasi terkendala saturasi thruster secara *real-time*.

---

## BAB 7. KESIMPULAN, KEPUTUSAN FINAL & PROSEDUR VALIDASI LAPANGAN (TAHAP 8–9)

### 7.1 Kesimpulan & Keputusan Pemilihan Kontroler
1. **`Proposed Fossen Feedforward + 18-State LQR-I`** resmi ditetapkan sebagai **Pengendali Utama MANTRA BlueROV2 Heavy** karena memberikan titik keseimbangan *Pareto-Optimal* terbaik: ketelitian sub-milimeter pada arus konstan Pantai Sadeng (`SSE = 0,1 mm`, `RMSE = 5,78 cm`), ketahanan `100%` pada 60 skenario acak Monte Carlo (`P95 = 21,75 cm`), nol saturasi thruster, dan kehalusan sinyal aktuator yang aman bagi perangkat keras (`2,684 N/s`).
2. **`Nonlinear Model-Based PID (Wu 2018)`** ditetapkan sebagai **Pengendali Cadangan Utama (*Primary Fallback*)** apabila diperlukan skema kendali berbasis PID yang lebih sederhana untuk penyesuaian cepat di lapangan, sedangkan **`Model-Based SMC`** hanya disimpan untuk skenario darurat bermuatan asimetris berat dengan syarat pelebaran lapisan batas $oldsymbol{\phi} \ge 0{,}25$.

### 7.2 Peta Lanjutan HIL & SOP 5-Langkah *Troubleshooting* Uji Kolam (*Sim-to-Real Gap*)
Sebelum wahana diturunkan ke perairan terbuka Pantai Sadeng, transisi dari SIL ke perangkat keras fisik (Tahap 9: HIL Pixhawk/Navigator & Uji Kolam Terkendali) wajib mengikuti **Prosedur Operasional Standar (SOP) 5-Langkah Isolasi Masalah** berikut:

1. **Langkah 1 — Uji Urutan & Polaritas 8 Motor di Darat/Permukaan (*Dry & Wet Motor Test*):**  
   Aktifkan motor satu per satu (`T1` s.d. `T8`) pada bukaan rendah (`1550 PWM`). Pastikan nomor kanal fisik dan arah hembusan baling-baling (*CW/CCW*) persis menghasilkan tanda gaya sesuai matriks alokasi (`T1–T4` *vectored* horizontal, `T5–T8` vertikal `FR-V, FL-V, BR-V, BL-V`). Satu kabel fasa terbalik saja akan mengubah umpan balik negatif menjadi positif (wahana berputar liar).
2. **Langkah 2 — Verifikasi Kerangka Koordinat (NED/FRD vs ENU/FLU) & Kesehatan Sensor:**  
   Putar bodi wahana secara manual ke Timur ($90^\circ$), miringkan kanan (*roll* $+10^\circ$), dan tekan ke bawah. Pastikan pembacaan IMU, kompas (jauh dari gangguan besi/arus kabel daya besar), dan sensor tekanan `Bar30` tidak tertukar tanda positif-negatifnya sebelum motor di-*arm*.
3. **Langkah 3 — Uji Tanda Umpan Balik *P-Only* Satu Sumbu demi Satu Sumbu:**  
   Nolkan sementara suku integral dan derivatif, lalu aktifkan penguatan proporsional kecil pada satu sumbu di air dangkal dengan tali pengaman (*tethered safety line*). Dorong wahana menjauh dari target dan pastikan thruster melawan ke arah pengembalian yang benar (tidak membanting atau memiringkan *roll*).
4. **Langkah 4 — Perekaman Wajib 4 Sinyal Diagnostik Utama:**  
   Setiap sesi uji kolam wajib merekam *log* serempak 4 grup variabel: (a) keadaan terukur $oldsymbol{\eta}, oldsymbol{
u}$, (b) referensi trajektori $oldsymbol{\eta}_d, oldsymbol{
u}_d$, (c) gaya komando kontroler $oldsymbol{	au}_{	ext{cmd}}$ beserta state integral $\mathbf{z}$, dan (d) sinyal keluaran aktual `PWM T1–T8` + tegangan baterai untuk mendeteksi dini saturasi maupun *chattering*.
5. **Langkah 5 — *De-Tuning* Terukur & Kalibrasi Ulang *Trim* Apung Fisik:**  
   Jika muncul getaran di kolam akibat jeda komunikasi atau kelenturan dudukan sensor, turunkan penalti kecepatan/gain derivatif sebesar `20–30%` dan sesuaikan pemberat timah (*ballast*) hingga gaya apung fisik berada di kisaran ideal $+1{,}5	ext{ s.d. }+2{,}5	ext{ N}$ sesuai model referensi.

---

## BAB 8. LAMPIRAN ARTEFAK REPRODUKSIBILITAS & DAFTAR PUSTAKA

### 8.1 Daftar Berkas Data, Kode & Visualisasi Ter-Audit
- **Buku Kerja Spreadsheet Utama:** `./control_benchmarks/data/Rekap_Uji_6_Kontroler_MANTRA.xlsx` (3 *Sheet*: Log Skenario `S1–S8`, Rapor Akhir 6 Kontroler, dan Data Mentah 360-Run Monte Carlo `S9`).
- **Konfigurasi Parameter & Protokol Terkunci:** `./control_benchmarks/config/controller_config.yaml` & `./control_benchmarks/config/experiment_protocol_s1_s9.yaml`.
- **Implementasi 6 Pengendali, Diagram Blok & Orchestrator:** `./control_benchmarks/controllers_6dof_suite.py`, `./control_benchmarks/generate_block_diagram_ff_lqri.py`, & `./control_benchmarks/run_s1_to_s9_full_6controllers.py`.
- **Integrasi SIL ROS 2 & Konsol Industri:** `./src/moos_bridge/moos_bridge/ros2_moos_bridge.py`, `./src/orca4/orca_bringup/scripts/control_arbiter.py`, dan `./dashboard_control.py`.

### 8.2 Daftar Pustaka
1. **Fossen, T. I.** (2021). *Handbook of Marine Craft Hydrodynamics and Motion Control* (2nd ed.). John Wiley & Sons. (Konvensi NED/FRD Bab 2, Pers. 3.44 $\mathbf{M}_{RB}$, Pers. 3.96 $\mathbf{g}(oldsymbol{\eta})$, dan model kecepatan relatif arus Bab 8).
2. **Fossen, T. I.** (1994). *Guidance and Control of Ocean Vehicles*. John Wiley & Sons.
3. **Wu, C.-J.** (2018). *6-DoF Modelling and Control of a Remotely Operated Vehicle*. Master's Thesis, College of Science and Engineering, Flinders University, Australia. (Tabel 5.1–5.3 parameter fisik & hidrodinamika BlueROV2 Heavy, Pers. 4.39, 4.53, 4.62 alokasi 8 thruster, dan Subbab 6.2 *Model-Based Nonlinear PID*).
4. **Sandøy, S. S.** (2016). *System Identification and Control of BlueROV*. Master's Thesis, NTNU, Trondheim.
5. **Ogata, K.** (2010). *Modern Control Engineering* (5th ed.). Prentice Hall. (Analisis nilai eigen, keterkendalian/keteramatan Kalman, dan kendali optimal kuadratik linier).
6. **Slotine, J.-J. E., & Li, W.** (1991). *Applied Nonlinear Control*. Prentice Hall. (Sintesis kestabilan Lyapunov dan perancangan lapisan batas *Sliding Mode Control*).
7. **Nabila, dkk. & Tim Riset MANTRA ROV** (2026). *Seri Dokumen Teknis Pemodelan dan Kendali 12 Tahap Wahana Bawah Air BlueROV2 Heavy (Tahap 01–12)*, Proyek Riset MANTRA ROV — Studi Kasus Perairan Pantai Sadeng.
