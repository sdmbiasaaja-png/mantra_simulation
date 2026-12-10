#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Assembles the complete, authoritative LaTeX source Naskah_Kendali_BlueROV2_Sadeng.tex
with 100% text fidelity to the reference PDF document.
"""

tex_content = r"""\documentclass[11pt,a4paper]{article}

\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage[indonesian]{babel}
\usepackage{amsmath,amssymb,amsfonts}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{geometry}
\usepackage{fancyhdr}
\usepackage{microtype}
\usepackage{array}
\usepackage{caption}
\usepackage[hidelinks]{hyperref}

\geometry{
  a4paper,
  left=25mm,
  right=25mm,
  top=25mm,
  bottom=25mm
}

\pagestyle{fancy}
\fancyhf{}
\fancyhead[L]{\small Naskah Kerja Teknis BlueROV2 Heavy}
\fancyhead[R]{\small Kendali Lintasan Sadeng}
\fancyfoot[C]{\thepage}
\renewcommand{\headrulewidth}{0.4pt}
\renewcommand{\footrulewidth}{0pt}

\graphicspath{{./}{figures/}}

\title{\textbf{Pemodelan dan Evaluasi Kendali Lintasan BlueROV2 Heavy 6-DOF pada Kedalaman 10 m dan Kecepatan 0,3 m/s di Lingkungan Arus Sadeng}}

\author{Muhammad Syaamil Robbani\\
\small Naskah kerja teknis untuk evaluasi mingguan}

\date{November 2026}

\begin{document}

\maketitle

\begin{abstract}
Penelitian kerja ini menyusun dasar pemodelan dan perancangan sistem kendali lintasan untuk wahana bawah air BlueROV2 Heavy dengan konfigurasi delapan thruster T200. Model dinamika enam derajat kebebasan (6-DOF) dirumuskan menggunakan notasi SNAME dan pendekatan dinamika kapal laut Fossen, sedangkan parameter awal massa, inersia, added mass, redaman, serta geometri thruster mengacu pada tesis Chu-Jou Wu (2018). Metodologi augmentasi keadaan integral untuk rancangan LQR-I ditelaah dari tesis Ridinta Nabila Fitria Susilo (2026), dengan batasan bahwa parameter CU-ROV pada tesis tersebut tidak dipindahkan ke BlueROV2 Heavy. Misi yang dikaji adalah pelacakan tiga segmen lintasan dengan dua belokan 90 derajat, pada kedalaman target 10 m dan kecepatan jelajah 0,3 m/s. Model arus dirumuskan sebagai kecepatan fluida relatif terhadap wahana; besar dan arah arus Sadeng harus diisi dari data pengukuran atau sumber oseanografi yang dapat ditelusuri. Naskah ini memuat penurunan model 6-DOF, reduksi model horizontal 3-DOF untuk analisis kendali, rancangan PID, formulasi pembanding LQR dan LQR-I, serta kerangka evaluasi nonlinear model-based PID dan SMC. Hasil numerik komparatif belum dicantumkan karena harus diambil dari log simulasi pada skenario misi yang sama. Dengan demikian, pemilihan pengendali terbaik ditetapkan sebagai keluaran evaluasi berbasis akurasi lintasan, kesalahan heading dan kedalaman, usaha kendali, saturasi, serta kehalusan aktuator, bukan sebagai klaim yang ditentukan sebelum simulasi.
\end{abstract}

\noindent\textbf{Kata kunci:} BlueROV2 Heavy; 6-DOF; Fossen; PID; LQR-I; arus laut; pelacakan lintasan; T200.

\section{Pendahuluan}

Wahana bawah air beroperasi dalam lingkungan fluida yang menghasilkan gaya hambat, inersia tambahan, gaya Coriolis, serta gangguan arus yang berubah terhadap orientasi dan kecepatan relatif wahana. Karena itu, perancangan kendali ROV tidak cukup hanya menggunakan model gerak benda tegar. Interaksi antara wahana dan fluida perlu dimasukkan ke dalam persamaan gerak agar kebutuhan gaya dan momen dapat dihitung secara konsisten [1, 2].

BlueROV2 Heavy dipilih karena konfigurasi delapan thruster, yang terdiri atas empat thruster horizontal berorientasi vektor dan empat thruster vertikal, memungkinkan pengendalian enam derajat kebebasan. Wu (2018) menyusun model 6-DOF dan rancangan kendali PID serta nonlinear model-based PID untuk platform ini. Namun, Wu menjelaskan bahwa pengujian identifikasi di tangki imersi yang direncanakan tidak terlaksana karena wahana belum tersedia pada waktu penelitian. Oleh sebab itu, parameter hidrodinamika yang digunakan dalam tesis tersebut perlu diperlakukan sebagai estimasi berbasis spesifikasi teknis dan literatur, bukan sebagai hasil pengukuran langsung pada wahana [2].

Misi pada naskah ini difokuskan pada pergerakan otonom di Perairan Sadeng, Gunungkidul, dengan kedalaman target 10 m dan kecepatan jelajah 0,3 m/s. Lintasan terdiri atas tiga segmen lurus dan dua belokan 90 derajat. Persoalan kendali utamanya adalah mempertahankan kecepatan dan kedalaman, mengikuti lintasan secara kontinu, menjaga orientasi saat berbelok, serta menolak gangguan arus tanpa menghasilkan gaya thruster yang berlebihan atau berubah terlalu cepat.

Tujuan naskah ini adalah: (1) menyusun model matematis BlueROV2 Heavy berdasarkan kerangka Fossen dan parameter referensi Wu; (2) menurunkan model horizontal 3-DOF yang relevan untuk gerak maju, gerak lateral, dan yaw; (3) merancang PID sebagai pengendali dasar serta menyiapkan LQR, LQR-I, SMC, dan nonlinear model-based PID sebagai pembanding; dan (4) menetapkan prosedur evaluasi yang dapat digunakan untuk menentukan pengendali paling sesuai berdasarkan hasil simulasi yang dapat direproduksi.

\section{Platform, Parameter, dan Status Data}

\subsection{Konfigurasi wahana}

BlueROV2 Heavy menggunakan delapan thruster T200. Empat thruster horizontal dipasang pada sudut sekitar 45 derajat terhadap sumbu longitudinal dan empat thruster vertikal digunakan untuk menghasilkan gaya heave serta momen roll dan pitch. Susunan tersebut menghasilkan sistem aktuasi berlebih (\textit{over-actuated}), karena enam komponen gaya dan momen dikendalikan oleh delapan masukan thruster [2, 4].

\begin{figure}[htbp]
\centering
\includegraphics[width=0.88\textwidth]{figures/01_platform_bluerov2_heavy.png}
\caption{Konfigurasi platform BlueROV2 Heavy.}
\label{fig:platform}
\end{figure}

\subsection{Parameter awal model}

Tabel~\ref{tab:params} merangkum parameter yang tersedia pada naskah teknis berbasis Wu (2018). Parameter hidrodinamika diberi status \textit{a priori}/reference; nilai tersebut belum dapat dianggap sebagai hasil identifikasi eksperimental pada wahana yang akan digunakan.

\begin{table}[htbp]
\centering
\small
\caption{Parameter awal model BlueROV2 Heavy}
\label{tab:params}
\begin{tabular}{p{4.2cm}p{3.2cm}p{6.8cm}}
\toprule
\textbf{Parameter} & \textbf{Nilai awal} & \textbf{Status dan catatan} \\
\midrule
Massa kering, $m$ & $11{,}50\text{ kg}$ & Referensi Wu (2018); perlu ditimbang ulang pada konfigurasi aktual. \\
Berat, $W = mg$ & $112{,}815\text{ N}$ & Hasil hitung dari $m = 11{,}50\text{ kg}$ dan $g = 9{,}81\text{ m/s}^2$. \\
Gaya apung, $B$ & $114{,}800\text{ N}$ & Nilai referensi Wu; perlu direkonsiliasi dengan densitas air laut dan konfigurasi aktual. \\
Posisi CG terhadap CB, $\mathbf{r}_g$ & $[0,\, 0,\, 0{,}02]^T\text{ m}$ & Asumsi referensi dengan sumbu $z$ positif ke bawah. \\
Inersia benda tegar & $\text{diag}(0{,}16;\, 0{,}16;\, 0{,}16)\text{ kg m}^2$ & Asumsi simetri pada model referensi. \\
Added mass translasi & $[5{,}50;\, 12{,}70;\, 14{,}57]\text{ kg}$ & Nilai positif setelah tanda turunan hidrodinamika dibalik. \\
Added mass rotasi & $[0{,}12;\, 0{,}12;\, 0{,}12]\text{ kg m}^2$ & Nilai referensi. \\
Redaman linear translasi & $[4{,}03;\, 6{,}22;\, 5{,}18]$ & Koefisien referensi; satuan mengikuti DOF. \\
Redaman linear rotasi & $[0{,}07;\, 0{,}07;\, 0{,}07]$ & Koefisien referensi; satuan mengikuti DOF. \\
Redaman kuadratik translasi & $[18{,}18;\, 21{,}66;\, 36{,}99]$ & Koefisien referensi; satuan mengikuti DOF. \\
Redaman kuadratik rotasi & $[1{,}55;\, 1{,}55;\, 1{,}55]$ & Koefisien referensi; satuan mengikuti DOF. \\
Konstanta waktu aktuator, $\tau_m$ & $0{,}05\text{ s}$ & Asumsi model orde satu, bukan spesifikasi waktu respons resmi T200. \\
Batas gaya simulasi & $\pm 40\text{ N}$ & Batas desain konservatif simetris; bukan rating thrust simetris T200. \\
\bottomrule
\end{tabular}
\end{table}

Terdapat satu isu yang harus diselesaikan sebelum simulasi Sadeng dinyatakan final. Parameter gaya apung $B = 114{,}8\text{ N}$ pada tabel referensi digunakan bersama pendekatan densitas air tawar $\rho = 1000\text{ kg/m}^3$. Perairan Sadeng merupakan air laut. Karena itu, densitas air, volume benaman, dan gaya apung harus direkonsiliasi. Nilai $B$ tidak boleh dipertahankan bersamaan dengan densitas air laut baru tanpa memeriksa kembali hubungan $B = \rho g \nabla$. Untuk reproduksi model Wu, parameter referensi dapat dipertahankan sebagai baseline; untuk representasi kondisi laut, gunakan densitas dan volume benaman yang terukur atau terdokumentasi.

\subsection{Batas operasi dan aktuator}

Pada tegangan 16 V, dokumentasi T200 mencantumkan thrust maju dan mundur yang tidak simetris, masing-masing sekitar 51,49 N dan 40,20 N per unit. Arus maksimum yang tercantum sekitar 24 A pada 16 V. Konfigurasi Basic ESC 30 A harus diperiksa bersama tegangan suplai dan arus motor; spesifikasi thruster tidak dapat dipakai secara terpisah dari rating ESC [4]. Batas simulasi $\pm 40\text{ N}$ dapat digunakan sebagai pembatas konservatif, tetapi harus dinyatakan sebagai batas desain model. Kedalaman operasi misi sebesar 10 m berada di bawah rating enclosure yang tercantum pada dokumentasi konfigurasi BlueROV2, tetapi rating aktual tetap harus diperiksa pada tabung enclosure, penetrator, sambungan, dan konfigurasi wahana yang benar-benar digunakan.

\section{Kerangka Koordinat dan Geometri Misi}

\subsection{Konvensi BODY--NED}

Kerangka inersial menggunakan North--East--Down (NED): sumbu $x_n$ mengarah Utara, $y_n$ mengarah Timur, dan $z_n$ mengarah ke bawah. Kerangka BODY melekat pada wahana: $x_b$ ke depan, $y_b$ ke kanan, dan $z_b$ ke bawah. Dengan konvensi ini, kedalaman bertambah pada arah positif sumbu $z_n$.

Vektor pose, kecepatan BODY, dan gaya/momen ditulis:
\begin{align}
\boldsymbol{\eta} &= [x, y, z, \phi, \theta, \psi]^T, \label{eq:eta}\\
\boldsymbol{\nu} &= [u, v, w, p, q, r]^T, \label{eq:nu}\\
\boldsymbol{\tau} &= [X, Y, Z, K, M, N]^T. \label{eq:tau}
\end{align}

Matriks rotasi BODY ke NED menggunakan urutan Euler Z--Y--X:
\begin{equation}
R_b^n(\phi, \theta, \psi) = R_z(\psi) R_y(\theta) R_x(\phi). \label{eq:rot}
\end{equation}

Hubungan kinematika ditulis:
\begin{equation}
\dot{\boldsymbol{\eta}} = J(\boldsymbol{\eta})\boldsymbol{\nu}, \quad
J(\boldsymbol{\eta}) = \begin{bmatrix} R_b^n & 0_{3\times 3} \\ 0_{3\times 3} & T_\Theta \end{bmatrix}, \label{eq:kin}
\end{equation}
dengan
\begin{equation}
T_\Theta = \begin{bmatrix}
1 & \sin\phi \tan\theta & \cos\phi \tan\theta \\
0 & \cos\phi & -\sin\phi \\
0 & \sin\phi / \cos\theta & \cos\phi / \cos\theta
\end{bmatrix}. \label{eq:Ttheta}
\end{equation}

Formulasi Euler memiliki singularitas pada $\theta = \pm 90^\circ$. Untuk simulasi yang memerlukan orientasi umum, implementasi numerik disarankan menggunakan kuaternion satuan, sedangkan Euler dapat tetap digunakan untuk menyajikan heading dan sudut yang mudah dibaca.

\begin{figure}[htbp]
\centering
\includegraphics[width=0.85\textwidth]{figures/02_coordinate_frames.png}
\caption{Konvensi kerangka koordinat BODY dan NED.}
\label{fig:frames}
\end{figure}

\subsection{Waypoints dan bentuk lintasan}

Lintasan awal ditetapkan melalui empat waypoint lokal NED pada bidang horizontal:
\begin{equation}
P_0 = (0, 0), \quad P_1 = (4, 0), \quad P_2 = (4, 4), \quad P_3 = (8, 4)\text{ m}. \label{eq:waypoints}
\end{equation}

Lintasan tersebut terdiri atas tiga segmen lurus dengan dua perubahan arah masing-masing 90 derajat. Segmen pertama bergerak ke Utara, segmen kedua ke Timur, dan segmen ketiga kembali ke Utara. Kedalaman target dipertahankan pada $z_d = 10\text{ m}$. Heading referensi mengikuti arah garis singgung lintasan.

Waypoint merupakan titik acuan geometris, bukan hasil lintasan aktual. Peralihan pada kedua sudut harus dibuat kontinu menggunakan kurva yang sesuai, misalnya spline polinomial atau kurva berkelengkungan terbatas. Jari-jari belokan $R_t$ diperlakukan sebagai parameter desain yang ditentukan dari ruang operasi dan batas yaw rate wahana, bukan ditetapkan tanpa dasar.

Untuk kecepatan jelajah $v_d = 0{,}3\text{ m/s}$, batas yaw rate pada belokan melingkar secara kinematis adalah:
\begin{equation}
|\dot{\psi}_d| = \frac{v_d}{R_t} = \frac{0{,}3}{R_t}\text{ rad/s}. \label{eq:yaw_rate_lim}
\end{equation}

Panjang tiga segmen lurus pada waypoint awal adalah 12 m, belum termasuk tambahan panjang akibat pembulatan sudut. Dengan demikian, waktu tempuh ideal pada kecepatan konstan 0,3 m/s mempunyai batas bawah:
\begin{equation}
T_{\min} \ge \frac{12}{0{,}3} = 40\text{ s}. \label{eq:Tmin}
\end{equation}

Nilai tersebut belum memasukkan fase percepatan, perlambatan, dan tambahan panjang kurva belokan. Jika setiap segmen menggunakan profil quintic dari diam hingga diam, durasi harus dihitung ulang. Untuk perpindahan $L$ selama $T$, kecepatan maksimum profil quintic adalah $v_{\max} = 1{,}875 L / T$. Pada $L = 4\text{ m}$, syarat $v_{\max} \le 0{,}3\text{ m/s}$ memerlukan $T \ge 25\text{ s}$ untuk satu segmen rest-to-rest. Oleh karena itu, profil stop-and-turn enam detik pada dokumen lama tidak digunakan untuk misi ini.

\begin{figure}[htbp]
\centering
\includegraphics[width=0.82\textwidth]{figures/05_mission_waypoints.png}
\caption{Geometri lintasan misi yang direncanakan.}
\label{fig:waypoints}
\end{figure}

\section{Model Dinamika Nonlinear 6-DOF}

\subsection{Matriks massa benda tegar}

Matriks massa benda tegar ditulis berdasarkan massa $m$, tensor inersia $I_b$, dan posisi pusat gravitasi $\mathbf{r}_g$ terhadap titik asal BODY. Operator matriks skew-symmetric untuk perkalian silang didefinisikan sebagai:
\begin{equation}
S(\mathbf{a}) = \begin{bmatrix}
0 & -a_3 & a_2 \\
a_3 & 0 & -a_1 \\
-a_2 & a_1 & 0
\end{bmatrix}, \quad S(\mathbf{a})\mathbf{b} = \mathbf{a} \times \mathbf{b}. \label{eq:skew}
\end{equation}

Dengan titik asal BODY berada di pusat apung (CB), matriks massa benda tegar adalah:
\begin{equation}
M_{RB} = \begin{bmatrix} m I_3 & -m S(\mathbf{r}_g) \\ m S(\mathbf{r}_g) & I_b \end{bmatrix}. \label{eq:MRB}
\end{equation}

Untuk $m = 11{,}50\text{ kg}$ dan $\mathbf{r}_g = [0,\, 0,\, 0{,}02]^T\text{ m}$, diperoleh $m z_g = 0{,}23\text{ kg m}$. Matriks numeriknya:
\begin{equation}
M_{RB} = \begin{bmatrix}
11{,}5 & 0 & 0 & 0 & 0{,}23 & 0 \\
0 & 11{,}5 & 0 & -0{,}23 & 0 & 0 \\
0 & 0 & 11{,}5 & 0 & 0 & 0 \\
0 & -0{,}23 & 0 & 0{,}16 & 0 & 0 \\
0{,}23 & 0 & 0 & 0 & 0{,}16 & 0 \\
0 & 0 & 0 & 0 & 0 & 0{,}16
\end{bmatrix}. \label{eq:MRB_num}
\end{equation}

\subsection{Added mass dan matriks massa total}

Matriks added mass berdasarkan koefisien turunan hidrodinamika Wu disusun sebagai:
\begin{equation}
M_A = -\text{diag}(X_{\dot{u}},\, Y_{\dot{v}},\, Z_{\dot{w}},\, K_{\dot{p}},\, M_{\dot{q}},\, N_{\dot{r}}), \label{eq:MA}
\end{equation}
sehingga
\begin{equation}
M_A = \text{diag}(5{,}50;\, 12{,}70;\, 14{,}57;\, 0{,}12;\, 0{,}12;\, 0{,}12). \label{eq:MA_num}
\end{equation}

Matriks massa total adalah:
\begin{equation}
M = M_{RB} + M_A. \label{eq:Mtotal}
\end{equation}

Substitusi parameter menghasilkan:
\begin{equation}
M = \begin{bmatrix}
17 & 0 & 0 & 0 & 0{,}23 & 0 \\
0 & 24{,}2 & 0 & -0{,}23 & 0 & 0 \\
0 & 0 & 26{,}07 & 0 & 0 & 0 \\
0 & -0{,}23 & 0 & 0{,}28 & 0 & 0 \\
0{,}23 & 0 & 0 & 0 & 0{,}28 & 0 \\
0 & 0 & 0 & 0 & 0 & 0{,}28
\end{bmatrix}. \label{eq:M_num}
\end{equation}

Matriks tersebut simetris. Nilai eigen yang dilaporkan dari matriks parameter ini adalah sekitar $\{0{,}27684;\, 0{,}27779;\, 0{,}28000;\, 17{,}00316;\, 24{,}20221;\, 26{,}07000\}$. Seluruh nilai eigen positif sehingga matriks massa total definit positif pada parameter referensi ini. Pemeriksaan tersebut membuktikan sifat matematis matriks yang digunakan, tetapi tidak membuktikan bahwa parameter hidrodinamika telah tervalidasi secara eksperimental.

\subsection{Matriks Coriolis dan sentripetal}

Matriks Coriolis benda tegar dibentuk dari blok matriks massa:
\begin{equation}
M_{RB} = \begin{bmatrix} M_{11} & M_{12} \\ M_{21} & M_{22} \end{bmatrix}, \quad \boldsymbol{\nu} = \begin{bmatrix} \mathbf{v} \\ \boldsymbol{\omega} \end{bmatrix}. \label{eq:MRB_blocks}
\end{equation}

Bentuk blok yang digunakan adalah:
\begin{equation}
C_{RB}(\boldsymbol{\nu}) = \begin{bmatrix} 0 & -S(M_{11}\mathbf{v} + M_{12}\boldsymbol{\omega}) \\ -S(M_{11}\mathbf{v} + M_{12}\boldsymbol{\omega}) & -S(M_{21}\mathbf{v} + M_{22}\boldsymbol{\omega}) \end{bmatrix}. \label{eq:CRB}
\end{equation}

Untuk added mass diagonal, definisikan matriks translasi $A_t$ dan matriks rotasi $A_r$ sebagai berikut:
\begin{align}
A_t &= \text{diag}(5{,}50;\, 12{,}70;\, 14{,}57), \label{eq:At}\\
A_r &= \text{diag}(0{,}12;\, 0{,}12;\, 0{,}12). \label{eq:Ar}
\end{align}

Salah satu bentuk matriks Coriolis fluida yang konsisten dengan konstruksi skew-symmetric adalah:
\begin{equation}
C_A(\boldsymbol{\nu}_r) = \begin{bmatrix} 0 & -S(A_t \mathbf{v}_r) \\ -S(A_t \mathbf{v}_r) & -S(A_r \boldsymbol{\omega}_r) \end{bmatrix}. \label{eq:CA}
\end{equation}

Untuk implementasi, konstruksi matriks harus diuji dengan residu skew-symmetry dan sifat daya:
\begin{align}
C_{RB} + C_{RB}^T &= 0, \quad \boldsymbol{\nu}^T C_{RB}(\boldsymbol{\nu})\boldsymbol{\nu} = 0, \label{eq:CRB_skew}\\
C_A + C_A^T &= 0, \quad \boldsymbol{\nu}_r^T C_A(\boldsymbol{\nu}_r)\boldsymbol{\nu}_r = 0. \label{eq:CA_skew}
\end{align}

\subsection{Redaman hidrodinamika}

Redaman terdiri atas komponen linear dan kuadratik:
\begin{align}
D(\boldsymbol{\nu}_r) &= D_L + D_{NL}(\boldsymbol{\nu}_r), \label{eq:Damp}\\
D_L &= \text{diag}(4{,}03;\, 6{,}22;\, 5{,}18;\, 0{,}07;\, 0{,}07;\, 0{,}07), \label{eq:DL}\\
D_{NL}(\boldsymbol{\nu}_r) &= \text{diag}(18{,}18|u_r|,\, 21{,}66|v_r|,\, 36{,}99|w_r|,\, 1{,}55|p_r|,\, 1{,}55|q_r|,\, 1{,}55|r_r|). \label{eq:DNL}
\end{align}

Gaya redaman muncul pada ruas kiri persamaan dinamika sebagai $D(\boldsymbol{\nu}_r)\boldsymbol{\nu}_r$, sehingga arah gaya redaman berlawanan dengan kecepatan relatif fluida. Dengan koefisien diagonal positif, daya disipatif memenuhi:
\begin{equation}
\boldsymbol{\nu}_r^T D(\boldsymbol{\nu}_r)\boldsymbol{\nu}_r > 0 \quad \text{untuk } \boldsymbol{\nu}_r \ne 0. \label{eq:dissipative}
\end{equation}

\subsection{Gaya pemulih hidrostatik}

Berat dan gaya apung dihitung dari:
\begin{equation}
W = mg, \quad B = \rho g \nabla. \label{eq:WB}
\end{equation}

Dengan titik asal pada CB dan $\mathbf{r}_g = [0,\, 0,\, z_g]^T$, vektor gaya dan momen pemulih pada konvensi NED--BODY yang digunakan adalah:
\begin{equation}
\mathbf{g}(\boldsymbol{\eta}) = \begin{bmatrix}
(W - B)\sin\theta \\
-(W - B)\cos\theta \sin\phi \\
-(W - B)\cos\theta \cos\phi \\
z_g W \cos\theta \sin\phi \\
z_g W \sin\theta \\
0
\end{bmatrix}. \label{eq:restoring}
\end{equation}

Pada kondisi level, $\phi = \theta = 0$, komponen heave menjadi:
\begin{equation}
g_3 = -(W - B) = B - W = 1{,}985\text{ N}. \label{eq:g3}
\end{equation}

Artinya, dengan konvensi sumbu $z$ positif ke bawah, gaya thruster ke bawah sebesar 1,985 N diperlukan untuk menahan kecenderungan wahana mengapung pada parameter referensi tersebut. Nilai ini berubah apabila gaya apung diperbarui untuk densitas air laut atau konfigurasi payload aktual.

\subsection{Model arus laut relatif}

Arus harus dimodelkan sebagai kecepatan fluida terhadap kerangka inersial, kemudian ditransformasikan ke BODY. Jika arah arus $\beta_c$ diukur searah jarum jam dari Utara, maka:
\begin{equation}
\mathbf{v}_c^n = \begin{bmatrix} V_c \cos\beta_c \\ V_c \sin\beta_c \\ 0 \end{bmatrix}. \label{eq:current_ned}
\end{equation}

Kecepatan arus pada BODY:
\begin{equation}
\mathbf{v}_c^b = (R_b^n)^T \mathbf{v}_c^n, \quad \boldsymbol{\nu}_{cb} = \begin{bmatrix} \mathbf{v}_c^b \\ 0_{3\times 1} \end{bmatrix}. \label{eq:current_body}
\end{equation}

Kecepatan relatif wahana terhadap air adalah:
\begin{equation}
\boldsymbol{\nu}_r = \boldsymbol{\nu} - \boldsymbol{\nu}_{cb}. \label{eq:nu_r}
\end{equation}

Untuk arus yang dapat berubah terhadap waktu:
\begin{equation}
\dot{\mathbf{v}}_c^b = (R_b^n)^T \dot{\mathbf{v}}_c^n - S(\boldsymbol{\omega})\mathbf{v}_c^b, \quad \dot{\boldsymbol{\nu}}_{cb} = \begin{bmatrix} \dot{\mathbf{v}}_c^b \\ 0_{3\times 1} \end{bmatrix}. \label{eq:current_accel}
\end{equation}

Jika arus konstan pada NED, $\dot{\mathbf{v}}_c^n = 0$, tetapi komponen arus BODY tetap berubah ketika wahana berotasi. Oleh karena itu, suku $-S(\boldsymbol{\omega})\mathbf{v}_c^b$ tidak boleh dihilangkan selama manuver yaw.

Persamaan dinamika relatif yang digunakan adalah:
\begin{equation}
M \dot{\boldsymbol{\nu}} + C_{RB}(\boldsymbol{\nu})\boldsymbol{\nu} + C_A(\boldsymbol{\nu}_r)\boldsymbol{\nu}_r + D(\boldsymbol{\nu}_r)\boldsymbol{\nu}_r + \mathbf{g}(\boldsymbol{\eta}) = \boldsymbol{\tau} + M_A \dot{\boldsymbol{\nu}}_{cb} \label{eq:fossen_dynamics}
\end{equation}
atau dalam bentuk percepatan:
\begin{equation}
\dot{\boldsymbol{\nu}} = M^{-1} \left[ \boldsymbol{\tau} + M_A \dot{\boldsymbol{\nu}}_{cb} - C_{RB}\boldsymbol{\nu} - C_A\boldsymbol{\nu}_r - D\boldsymbol{\nu}_r - \mathbf{g}(\boldsymbol{\eta}) \right]. \label{eq:fossen_accel}
\end{equation}

Naskah PDF sebelumnya menggunakan arus 0,25 m/s ke Timur. Angka tersebut dipertahankan hanya sebagai kasus pembanding historis, bukan sebagai hasil pengukuran arus aktual pada kedalaman 10 m di Sadeng. Besar dan arah arus untuk skenario Sadeng harus diisi dari data terukur atau sumber oseanografi yang dapat ditelusuri. Nilai arus tidak boleh dipilih hanya agar pengendali tertentu terlihat unggul.

\section{Model Thruster dan Alokasi Gaya}

\subsection{Geometri delapan thruster}

Kontribusi thruster ke-$i$ terhadap gaya dan momen ditentukan oleh arah gaya satuan $\mathbf{d}_i$ dan posisi relatif $\mathbf{r}_i$ terhadap titik acuan:
\begin{equation}
\mathbf{t}_i = \begin{bmatrix} \mathbf{d}_i \\ \mathbf{r}_i \times \mathbf{d}_i \end{bmatrix}. \label{eq:ti}
\end{equation}

Dengan menggabungkan delapan kolom, diperoleh:
\begin{equation}
T \in \mathbb{R}^{6\times 8}, \quad \boldsymbol{\tau} = T \mathbf{f}, \quad \mathbf{f} = [f_1, \dots, f_8]^T. \label{eq:TAM_def}
\end{equation}

Matriks alokasi referensi Wu adalah:
\begin{equation}
T = \begin{bmatrix}
0{,}7071 & 0{,}7071 & -0{,}7071 & -0{,}7071 & 0 & 0 & 0 & 0 \\
-0{,}7071 & 0{,}7071 & -0{,}7071 & 0{,}7071 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 0 & -1 & 1 & 1 & -1 \\
0{,}0601 & -0{,}0601 & 0{,}0601 & -0{,}0601 & -0{,}218 & -0{,}218 & 0{,}218 & 0{,}218 \\
0{,}0601 & 0{,}0601 & -0{,}0601 & -0{,}0601 & 0{,}120 & -0{,}120 & 0{,}120 & -0{,}120 \\
-0{,}1888 & 0{,}1888 & 0{,}1888 & -0{,}1888 & 0 & 0 & 0 & 0
\end{bmatrix}. \label{eq:allocation}
\end{equation}

\begin{figure}[htbp]
\centering
\includegraphics[width=0.92\textwidth]{figures/03_thruster_geometry.png}
\caption{Geometri dan arah dorong delapan thruster T200.}
\label{fig:thrusters}
\end{figure}

Jika $T$ memiliki rank baris penuh, solusi least-norm Moore--Penrose adalah:
\begin{equation}
T^\dagger = T^T (T T^T)^{-1}, \quad \mathbf{f}_{cmd} = T^\dagger \boldsymbol{\tau}_d. \label{eq:pinv}
\end{equation}

Pseudoinvers menghasilkan solusi minimum-norma tanpa batas aktuator. Setelah saturasi, gaya aktual harus dihitung ulang:
\begin{equation}
\mathbf{f}_{act} = \text{clip}(\mathbf{f}_{cmd}, f_{\min}, f_{\max}), \quad \boldsymbol{\tau}_{act} = T \mathbf{f}_{act}. \label{eq:clip}
\end{equation}

Jika saturasi terjadi, $\boldsymbol{\tau}_{act}$ dapat berbeda dari $\boldsymbol{\tau}_d$. Untuk operasi dengan batas gaya yang aktif, alokasi berbasis optimasi kuadratik dengan kendala batas setiap thruster lebih tepat dibandingkan pseudoinvers yang diikuti clipping independen.

\subsection{Dinamika aktuator}

Model respons aktuator orde satu ditulis:
\begin{equation}
\tau_m \dot{f}_i + f_i = f_{i,cmd}, \quad \dot{f}_i = \frac{f_{i,cmd} - f_i}{\tau_m}. \label{eq:actuator_dyn}
\end{equation}

Nilai $\tau_m = 0{,}05\text{ s}$ merupakan asumsi model awal. Untuk $\Delta t = 0{,}02\text{ s}$, diskretisasi eksak memberikan:
\begin{align}
f_i[k+1] &= e^{-\Delta t / \tau_m} f_i[k] + (1 - e^{-\Delta t / \tau_m}) f_{i,cmd}[k], \label{eq:act_exact}\\
f_i[k+1] &\approx 0{,}67032 f_i[k] + 0{,}32968 f_{i,cmd}[k]. \label{eq:act_disc}
\end{align}

Nilai tersebut hanya berlaku untuk model orde satu dengan konstanta waktu yang diasumsikan. Identifikasi respons aktual membutuhkan pengukuran gaya, tegangan, arus, dan sinyal kendali pada konfigurasi motor--ESC yang digunakan.

\section{Reduksi Model Horizontal 3-DOF}

Misi maju--belok--maju terutama memerlukan kendali surge, sway, dan yaw. Untuk analisis kendali horizontal, digunakan vektor:
\begin{equation}
\boldsymbol{\eta}_h = [N, E, \psi]^T, \quad \boldsymbol{\nu}_h = [u, v, r]^T. \label{eq:horizontal_state}
\end{equation}

Kinematika horizontal adalah:
\begin{equation}
\begin{bmatrix} \dot{N} \\ \dot{E} \\ \dot{\psi} \end{bmatrix} = \begin{bmatrix} \cos\psi & -\sin\psi & 0 \\ \sin\psi & \cos\psi & 0 \\ 0 & 0 & 1 \end{bmatrix} \begin{bmatrix} u \\ v \\ r \end{bmatrix}. \label{eq:kin_3dof}
\end{equation}

Dengan mengambil subruang surge--sway--yaw dari parameter diagonal referensi, diperoleh pendekatan:
\begin{align}
M_3 &= \text{diag}(17{,}0;\, 24{,}2;\, 0{,}28), \label{eq:M3}\\
D_{L3} &= \text{diag}(4{,}03;\, 6{,}22;\, 0{,}07), \label{eq:DL3}\\
D_{NL3} &= \text{diag}(18{,}18;\, 21{,}66;\, 1{,}55). \label{eq:DNL3}
\end{align}

Nilai tersebut merupakan reduksi dari model referensi. Penggunaan model 3-DOF tidak menghapus kewajiban memeriksa heave, roll, dan pitch pada simulasi penuh, khususnya karena misi memiliki kedalaman tetap 10 m dan aktuator vertikal tetap diperlukan untuk menjaga kedalaman serta sikap wahana.

Untuk gerak horizontal, matriks Coriolis benda tegar pada pendekatan diagonal dapat ditulis:
\begin{equation}
C_{RB,3}(\boldsymbol{\nu}_h) = \begin{bmatrix}
0 & 0 & -m v \\
0 & 0 & m u \\
m v & -m u & 0
\end{bmatrix}. \label{eq:CRB3}
\end{equation}

Dengan added mass surge $a_u = 5{,}50\text{ kg}$ dan sway $a_v = 12{,}70\text{ kg}$, bentuk Coriolis added mass planar adalah:
\begin{equation}
C_{A,3}(\boldsymbol{\nu}_{r,h}) = \begin{bmatrix}
0 & 0 & -a_v v_r \\
0 & 0 & a_u u_r \\
a_v v_r & -a_u u_r & 0
\end{bmatrix}. \label{eq:CA3}
\end{equation}

Redaman horizontal adalah:
\begin{equation}
D_3(\boldsymbol{\nu}_{r,h}) = \text{diag}(4{,}03 + 18{,}18|u_r|,\, 6{,}22 + 21{,}66|v_r|,\, 0{,}07 + 1{,}55|r|). \label{eq:D3}
\end{equation}

Model horizontal ini digunakan untuk memahami dinamika utama lintasan. Simulasi final tetap perlu menggunakan plant 6-DOF atau membuktikan bahwa pengaruh sumbu vertikal dan sikap dapat diabaikan pada kondisi misi yang diuji.

\section{Model Ruang-Keadaan untuk Perancangan Kendali}

\subsection{Linearisasi lokal}

Untuk sintesis kendali linear, sistem nonlinear ditulis dalam bentuk umum:
\begin{equation}
\dot{\mathbf{x}} = \mathbf{f}(\mathbf{x}, \mathbf{u}, \mathbf{d}), \label{eq:general_ss}
\end{equation}
dengan $\mathbf{x}$ berisi pose, kecepatan, dan bila diperlukan state aktuator. Linearisasi dilakukan pada titik kerja $(\mathbf{x}_0, \mathbf{u}_0, \mathbf{d}_0)$:
\begin{equation}
\delta\dot{\mathbf{x}} = A \delta\mathbf{x} + B \delta\mathbf{u} + E \delta\mathbf{d}, \quad
A = \left.\frac{\partial\mathbf{f}}{\partial\mathbf{x}}\right|_0, \quad
B = \left.\frac{\partial\mathbf{f}}{\partial\mathbf{u}}\right|_0, \quad
E = \left.\frac{\partial\mathbf{f}}{\partial\mathbf{d}}\right|_0. \label{eq:linearization}
\end{equation}

Untuk model horizontal lokal, state dapat dipilih:
\begin{equation}
\mathbf{x}_h = [\delta N, \delta E, \delta\psi, \delta u, \delta v, \delta r]^T. \label{eq:xh}
\end{equation}

Pada kondisi air tenang, kecepatan kecil, heading lokal $\psi_0 = 0$, dan tanpa kopling Coriolis pada titik hover, bentuk pendekatan adalah:
\begin{equation}
A_0 = \begin{bmatrix} 0_{3\times 3} & I_3 \\ 0_{3\times 3} & -M_3^{-1} D_{L3} \end{bmatrix}, \quad
B_{\tau,0} = \begin{bmatrix} 0_{3\times 3} \\ M_3^{-1} \end{bmatrix}. \label{eq:A0_B0}
\end{equation}

Jika input adalah gaya delapan thruster, gunakan matriks alokasi yang sesuai dan susun $B_f$ berdasarkan pemetaan gaya. Untuk kondisi arus, titik kerja harus merupakan kondisi trim yang menyeimbangkan gaya arus dan gaya apung. Matriks Jacobian pada kondisi tersebut harus dihitung ulang dari fungsi nonlinear; jangan menggunakan matriks air tenang tanpa memeriksa pengaruh arus pada titik linearisasi.

\subsection{Keterkendalian}

Untuk sistem linear $\dot{\mathbf{x}} = A\mathbf{x} + B\mathbf{u}$, matriks keterkendalian Kalman adalah:
\begin{equation}
\mathcal{C} = [B, AB, A^2 B, \dots, A^{n-1} B]. \label{eq:kalman_c}
\end{equation}
Sistem linear terkontrol penuh secara lokal jika:
\begin{equation}
\text{rank}(\mathcal{C}) = n. \label{eq:controllability_rank}
\end{equation}

Jika $B_f$ berukuran $12 \times 8$, rank $B_f$ sendiri tidak mungkin melebihi delapan. Karena itu, klaim rank 12 hanya dapat merujuk pada matriks keterkendalian Kalman berukuran $12 \times 96$, bukan pada $B_f$. Hasil rank harus dihitung dari matriks numerik yang benar-benar digunakan, dengan titik linearisasi dan skala state yang dinyatakan.

\section{Perancangan Sistem Kendali}

\subsection{Definisi galat}

Galat posisi translasi dari NED ditransformasikan ke BODY:
\begin{equation}
\mathbf{e}_b^p = (R_b^n)^T (\mathbf{p}^n - \mathbf{p}_d^n). \label{eq:pos_err}
\end{equation}

Galat yaw dihitung dengan pembungkusan sudut:
\begin{equation}
e_\psi = \text{wrap}(\psi - \psi_d) = \text{atan2}(\sin(\psi - \psi_d), \cos(\psi - \psi_d)). \label{eq:yaw_err}
\end{equation}

Untuk sudut kecil di sekitar titik kerja, galat roll dan pitch dapat didekati dengan selisih sudut. Pada manuver umum, representasi galat orientasi berbasis kuaternion lebih tepat.

\subsection{PID konvensional}

Dengan konvensi galat aktual dikurangi referensi, gaya koreksi PID diberi tanda negatif:
\begin{equation}
\boldsymbol{\tau}_{PID} = -K_P \mathbf{e} - K_I \boldsymbol{\xi} - K_D \dot{\mathbf{e}}, \quad \dot{\boldsymbol{\xi}} = \mathbf{e}. \label{eq:pid}
\end{equation}

Matriks gain dapat dibuat diagonal untuk tuning awal per DOF:
\begin{equation}
K_P = \text{diag}(k_{p,1}, \dots, k_{p,6}), \quad
K_I = \text{diag}(k_{i,1}, \dots, k_{i,6}), \quad
K_D = \text{diag}(k_{d,1}, \dots, k_{d,6}). \label{eq:pid_gains}
\end{equation}

Nilai gain numerik tidak ditetapkan dalam naskah ini karena gain harus dituning pada plant, sampling, batas thruster, dan lintasan misi yang sama. Gain PID yang dicantumkan Wu untuk konfigurasi dan tujuan simulasi tesisnya hanya dapat digunakan sebagai titik awal literatur, bukan sebagai gain final tanpa pengujian ulang. Derivatif perlu difilter dan integrator perlu dilengkapi anti-windup.

\subsection{LQR standar}

Untuk model linear:
\begin{equation}
\dot{\mathbf{x}} = A\mathbf{x} + B\mathbf{u}, \label{eq:lqr_sys}
\end{equation}
LQR meminimalkan indeks biaya:
\begin{equation}
J = \int_0^\infty (\mathbf{x}^T Q \mathbf{x} + \mathbf{u}^T R \mathbf{u})\, dt, \label{eq:lqr_cost}
\end{equation}
dengan $Q \succeq 0$ dan $R \succ 0$. Solusi CARE adalah:
\begin{equation}
A^T P + P A - P B R^{-1} B^T P + Q = 0. \label{eq:care}
\end{equation}

Gain optimal dan hukum kendali:
\begin{equation}
K = R^{-1} B^T P, \quad \mathbf{u} = -K\mathbf{x}. \label{eq:lqr_law}
\end{equation}

LQR tanpa integral dapat menghasilkan offset tunak pada gangguan konstan atau ketidakcocokan model. Hal ini tidak berarti semua implementasi LQR pasti hanyut tanpa batas. Besar galat, stabilitas, dan saturasi harus ditentukan dari gain aktual, model gangguan, serta simulasi nonlinear.

\subsection{LQR dengan aksi integral}

Metodologi LQR-I pada tesis Susilo (2026) menggunakan augmentasi state integral untuk mengurangi galat tunak akibat gangguan tetap. Tesis tersebut membahas CU-ROV dan konfigurasi hidrodinamika yang berbeda; nilai massa, added mass, redaman, serta gain numeriknya tidak dipindahkan ke BlueROV2 Heavy [3].

Untuk keluaran $\mathbf{y} = C\mathbf{x}$ dan referensi konstan, definisikan state integral:
\begin{equation}
\dot{\boldsymbol{\xi}} = \mathbf{r} - \mathbf{y}. \label{eq:lqri_xi}
\end{equation}

Untuk model deviasi terhadap referensi, sistem augmented dapat ditulis:
\begin{equation}
\mathbf{x}_a = \begin{bmatrix} \mathbf{x} \\ \boldsymbol{\xi} \end{bmatrix}, \quad
A_a = \begin{bmatrix} A & 0 \\ -C & 0 \end{bmatrix}, \quad
B_a = \begin{bmatrix} B \\ 0 \end{bmatrix}. \label{eq:lqri_aug}
\end{equation}

LQR kemudian dirancang pada pasangan $(A_a, B_a)$ dengan matriks bobot $Q_a$ dan $R$. Gain LQR-I harus dihitung ulang dari model BlueROV2 Heavy, bukan diambil dari tabel gain tesis CU-ROV.

\subsection{Sliding Mode Control sebagai pembanding}

Untuk galat $\mathbf{e} = \mathbf{x} - \mathbf{x}_d$, permukaan luncur dapat didefinisikan:
\begin{equation}
\mathbf{s} = \dot{\mathbf{e}} + \Lambda \mathbf{e}, \quad \Lambda \succ 0. \label{eq:smc_surface}
\end{equation}

Pada permukaan $\mathbf{s} = 0$, dinamika galat ideal memenuhi $\dot{\mathbf{e}} = -\Lambda \mathbf{e}$. Hukum kendali SMC dapat menggunakan fungsi switching atau pendekatan lapisan batas:
\begin{equation}
\boldsymbol{\tau}_{SMC} = \boldsymbol{\tau}_{eq} - K_s \text{sat}\left(\frac{\mathbf{s}}{\boldsymbol{\Phi}}\right). \label{eq:smc_law}
\end{equation}

Penggantian fungsi sign dengan saturasi mengurangi diskontinuitas, tetapi dapat menghasilkan galat residual di dalam lapisan batas. Klaim kestabilan dan batas galat harus diturunkan untuk model, gangguan, dan batas aktuator yang benar-benar digunakan. Chattering harus dinilai pada gaya perintah dan gaya aktual setelah model aktuator, bukan hanya dari satu sinyal.

\subsection{Nonlinear model-based PID}

Pendekatan nonlinear model-based PID menggunakan model Fossen untuk menghitung gaya feedforward dan PID untuk mengoreksi residual model. Dengan definisi $\mathbf{e} = \boldsymbol{\eta} - \boldsymbol{\eta}_d$, kecepatan virtual dapat dipilih:
\begin{equation}
\boldsymbol{\nu}_v = \boldsymbol{\nu}_d - \Lambda \mathbf{e}, \quad \dot{\boldsymbol{\nu}}_v = \dot{\boldsymbol{\nu}}_d - \Lambda \dot{\mathbf{e}}. \label{eq:virtual_vel}
\end{equation}

Gaya feedforward yang konsisten dengan Persamaan (\ref{eq:fossen_dynamics}) adalah:
\begin{equation}
\boldsymbol{\tau}_{ff} = M \dot{\boldsymbol{\nu}}_v - M_A \dot{\boldsymbol{\nu}}_{cb} + C_{RB}(\boldsymbol{\nu})\boldsymbol{\nu} + C_A(\boldsymbol{\nu}_r)\boldsymbol{\nu}_r + D(\boldsymbol{\nu}_r)\boldsymbol{\nu}_r + \mathbf{g}(\boldsymbol{\eta}). \label{eq:tau_ff}
\end{equation}

Koreksi residual PID ditambahkan sebagai:
\begin{equation}
\boldsymbol{\tau}_{MBPID} = \boldsymbol{\tau}_{ff} - K_P \mathbf{e} - K_I \boldsymbol{\xi} - K_D \dot{\mathbf{e}}. \label{eq:mbpid}
\end{equation}

Keunggulan potensial arsitektur ini adalah sebagian kebutuhan gaya diperkirakan melalui model, sedangkan umpan balik memperbaiki kesalahan model. Kinerjanya sangat bergantung pada ketepatan parameter, estimasi arus, dan konsistensi frame. Keunggulan tersebut harus dibuktikan melalui hasil simulasi, bukan diasumsikan.

\begin{figure}[htbp]
\centering
\includegraphics[width=0.92\textwidth]{figures/04_control_architecture.png}
\caption{Arsitektur umum sistem kendali dan plant BlueROV2 Heavy.}
\label{fig:architecture}
\end{figure}

\section{Metodologi Simulasi dan Evaluasi}

\subsection{Kondisi pembanding}

Seluruh pengendali harus diuji menggunakan plant, parameter, kondisi awal, lintasan, arus, aktuator, batas gaya, dan waktu sampling yang identik. Perbandingan minimal mencakup PID konvensional, LQR, LQR-I, SMC, dan nonlinear model-based PID. Apabila workspace telah memiliki implementasi pengendali lain, nama dan konfigurasi tersebut dapat ditambahkan setelah diverifikasi.

Baseline integrasi matematis yang tersedia menggunakan RK4 dengan $\Delta t = 0{,}02\text{ s}$ atau 50 Hz. Untuk durasi simulasi $T_f$, jumlah interval adalah $N = T_f / \Delta t$ dan jumlah titik sampel, apabila sampel awal $t = 0$ disimpan, adalah $N + 1$. Pada integrasi ROS 2/Gazebo, frekuensi aktual harus dicatat dari timestamp log dan tidak boleh diasumsikan selalu sama dengan frekuensi yang diminta.

\subsection{Metrik evaluasi}

Metrik yang digunakan harus dihitung dari data time-series dengan definisi yang sama untuk seluruh pengendali:
\begin{align}
\text{RMSE}_{3D} &= \sqrt{\frac{1}{N}\sum_{k=1}^N \left[(N_k - N_{d,k})^2 + (E_k - E_{d,k})^2 + (z_k - z_{d,k})^2\right]}, \label{eq:rmse3d}\\
\text{MAE}_{3D} &= \frac{1}{N}\sum_{k=1}^N \|\mathbf{p}_k - \mathbf{p}_{d,k}\|, \label{eq:mae3d}\\
\text{RMSE}_\psi &= \sqrt{\frac{1}{N}\sum_{k=1}^N e_{\psi,k}^2}. \label{eq:rmse_psi}
\end{align}

Untuk gaya thruster aktual, slew rate diskrit dihitung dengan:
\begin{equation}
\dot{f}_i[k] \approx \frac{f_i[k] - f_i[k-1]}{\Delta t}. \label{eq:slew_rate}
\end{equation}

Persentase saturasi dihitung dari gaya perintah sebelum clipping dan gaya aktual setelah pembatasan. Definisi saturasi harus menyebutkan apakah dihitung per thruster atau berdasarkan kondisi ketika sekurang-kurangnya satu thruster jenuh. Jika estimasi energi listrik digunakan, model daya harus dibedakan dari telemetri baterai aktual.

\begin{table}[htbp]
\centering
\small
\caption{Metrik evaluasi yang harus dilaporkan}
\label{tab:metrics_def}
\begin{tabular}{p{4.0cm}p{7.5cm}p{2.5cm}}
\toprule
\textbf{Metrik} & \textbf{Makna evaluasi} & \textbf{Satuan} \\
\midrule
RMSE posisi 3D & Akurasi lintasan keseluruhan & m \\
MAE posisi 3D & Rata-rata besar galat posisi & m \\
RMSE cross-track & Penyimpangan tegak lurus lintasan & m \\
RMSE along-track & Kesalahan posisi sepanjang lintasan & m \\
RMSE kedalaman & Ketepatan menjaga kedalaman 10 m & m \\
RMSE heading & Ketepatan orientasi saat lurus dan belok & derajat \\
Settling time & Waktu masuk dan bertahan pada pita toleransi & s \\
RMS slew rate & Kehalusan perubahan gaya thruster & N/s \\
Peak slew rate & Perubahan gaya maksimum & N/s \\
Saturation ratio & Proporsi sampel thruster jenuh & \% \\
Control effort & Besar usaha kendali terintegrasi & definisi harus dinyatakan \\
\bottomrule
\end{tabular}
\end{table}

\subsection{Rencana pengujian}

Pengujian dilakukan bertahap agar penyebab kegagalan dapat diidentifikasi:
\begin{enumerate}
\item Uji dasar tanpa arus: memeriksa tracking lintasan dan kestabilan kedalaman pada plant nominal.
\item Uji arus konstan: menggunakan besar dan arah arus yang telah diverifikasi untuk kedalaman operasi atau skenario yang dinyatakan sebagai asumsi.
\item Uji perubahan heading: mengevaluasi respons ketika wahana melewati dua belokan 90 derajat.
\item Uji batas aktuator: memeriksa saturasi, tracking error, dan gaya aktual setelah dinamika aktuator.
\item Uji sensitivitas parameter: mengubah massa, added mass, dan redaman dalam rentang yang dinyatakan secara eksplisit.
\item Uji integrasi ROS 2/Gazebo: setelah benchmark matematis stabil, memeriksa implementasi guidance dan kendali pada lingkungan simulasi 3D. MOOS-IvP dapat digunakan pada lapisan misi/guidance apabila integrasinya memang aktif di workspace.
\end{enumerate}

\begin{figure}[htbp]
\centering
\includegraphics[width=0.88\textwidth]{figures/06_reference_profiles.png}
\caption{Profil referensi lintasan dan kecepatan.}
\label{fig:ref_profiles}
\end{figure}

\section{Hasil Simulasi dan Pembahasan}

Bagian ini sengaja belum diisi dengan angka hasil. Hasil dari skenario lama berupa arus 0,25 m/s ke Timur, kedalaman 1,5 m, lintasan lima fase, atau benchmark station-keeping tidak boleh dipindahkan sebagai hasil misi Sadeng karena kondisi pengujiannya berbeda.

\begin{table}[htbp]
\centering
\small
\caption{Tabel hasil komparasi yang diisi dari log simulasi misi Sadeng}
\label{tab:results}
\begin{tabular}{p{5.5cm}ccccc}
\toprule
\textbf{Metrik} & \textbf{PID} & \textbf{LQR} & \textbf{LQR-I} & \textbf{SMC} & \textbf{MB-PID} \\
\midrule
RMSE posisi 3D (m) & -- & -- & -- & -- & -- \\
MAE posisi 3D (m) & -- & -- & -- & -- & -- \\
RMSE kedalaman (m) & -- & -- & -- & -- & -- \\
RMSE heading (derajat) & -- & -- & -- & -- & -- \\
RMSE cross-track (m) & -- & -- & -- & -- & -- \\
RMSE along-track (m) & -- & -- & -- & -- & -- \\
Settling time (s) & -- & -- & -- & -- & -- \\
RMS slew rate (N/s) & -- & -- & -- & -- & -- \\
Peak slew rate (N/s) & -- & -- & -- & -- & -- \\
Saturation ratio (\%) & -- & -- & -- & -- & -- \\
Control effort index & -- & -- & -- & -- & -- \\
\bottomrule
\end{tabular}
\end{table}

\begin{figure}[htbp]
\centering
\includegraphics[width=0.88\textwidth]{figures/07_tracking_trajectories.png}
\caption{Perbandingan lintasan aktual terhadap lintasan referensi.}
\label{fig:tracking_trajectories}
\end{figure}

\begin{figure}[htbp]
\centering
\includegraphics[width=0.88\textwidth]{figures/08_tracking_errors.png}
\caption{Respons galat pelacakan lintasan.}
\label{fig:tracking_errors}
\end{figure}

\begin{figure}[htbp]
\centering
\includegraphics[width=0.88\textwidth]{figures/09_thruster_forces.png}
\caption{Distribusi gaya delapan thruster selama misi.}
\label{fig:thruster_forces}
\end{figure}

\begin{figure}[htbp]
\centering
\includegraphics[width=0.88\textwidth]{figures/10_controller_metrics.png}
\caption{Perbandingan kuantitatif kinerja pengendali.}
\label{fig:controller_metrics}
\end{figure}

Pembahasan akhir harus mengidentifikasi pengendali yang paling sesuai berdasarkan trade-off. Pengendali paling akurat belum tentu terbaik apabila gaya aktuator berfluktuasi terlalu tajam; sebaliknya, pengendali paling halus belum tentu terbaik apabila galat lintasannya besar. Penentuan pemenang harus didasarkan pada kriteria yang dinyatakan sebelum evaluasi, dan seluruh metrik harus berasal dari skenario serta data yang sama.

\section{Keterbatasan dan Kebutuhan Validasi}

Pertama, parameter hidrodinamika yang diadopsi dari Wu (2018) merupakan parameter referensi atau estimasi \textit{a priori}, bukan hasil pengujian identifikasi langsung pada wahana yang digunakan. Kedua, densitas air tawar dan gaya apung referensi perlu disesuaikan sebelum model diklaim mewakili air laut Sadeng. Ketiga, besar dan arah arus pada kedalaman 10 m belum ditetapkan dalam naskah ini karena diperlukan data pengukuran atau sumber oseanografi yang dapat ditelusuri. Keempat, konstanta waktu aktuator 0,05 s masih merupakan asumsi model dan perlu identifikasi. Kelima, hasil simulasi tidak dapat dianggap sebagai validasi eksperimental tanpa pengukuran fisik.

Keteramatan posisi horizontal juga bergantung pada konfigurasi sensor. IMU, magnetometer, dan sensor tekanan tidak dengan sendirinya menyediakan posisi horizontal absolut. DVL dapat memberikan kecepatan relatif terhadap dasar atau air, sedangkan USBL dapat memberikan referensi posisi akustik. Klaim rank observabilitas harus dihitung dari model pengukuran dan Jacobian yang eksplisit, bukan hanya dari daftar sensor.

\section{Kesimpulan Sementara}

Naskah ini telah menyusun fondasi model 6-DOF BlueROV2 Heavy berdasarkan kerangka Fossen dan parameter referensi Wu, serta merumuskan reduksi horizontal 3-DOF yang relevan untuk gerak surge, sway, dan yaw. Misi yang ditetapkan terdiri atas tiga segmen lintasan dengan dua belokan 90 derajat, kedalaman target 10 m, dan kecepatan jelajah 0,3 m/s. Model arus menggunakan formulasi kecepatan relatif sehingga arah arus terhadap BODY berubah mengikuti heading wahana.

PID disiapkan sebagai pengendali dasar, sedangkan LQR, LQR-I, SMC, dan nonlinear model-based PID menjadi pembanding. Pada tahap ini belum ada dasar untuk menyatakan satu pengendali sebagai pemenang. Penentuan pengendali paling sesuai baru dapat dilakukan setelah seluruh metode diuji pada plant, lintasan, arus, batas aktuator, dan kondisi awal yang sama serta hasilnya dievaluasi menggunakan metrik akurasi, kedalaman, heading, usaha kendali, saturasi, dan slew rate.

\begin{thebibliography}{99}
\bibitem{fossen2021}
T.~I. Fossen, \emph{Handbook of Marine Craft Hydrodynamics and Motion Control}, 2nd~ed. Chichester, UK: John Wiley \& Sons, 2021.

\bibitem{wu2018}
C.-J. Wu, ``6-DoF Modelling and Control of a Remotely Operated Vehicle,'' Master's thesis, College of Science and Engineering, Flinders University, Adelaide, Australia, 2018. [Online]. Available: \url{https://flex.flinders.edu.au/file/27aa0064-9de2-441c-8a17-655405d5fc2e/1/ThesisWu2018.pdf}

\bibitem{susilo2026}
R.~N.~F. Susilo, ``Position-Based Control Strategies Applied to CU-ROV Station-Keeping Under Current: A Comparative Control and CFD Study,'' Master's thesis, Department of Naval Architecture and Ocean Engineering, The University of Osaka, Japan, Aug. 2026. Parameter CU-ROV pada tesis ini tidak digunakan sebagai parameter BlueROV2 Heavy.

\bibitem{bluerobotics}
Blue Robotics, ``T200 Thruster Technical Reference and Performance Charts,'' Blue Robotics Inc. [Online]. Available: \url{https://bluerobotics.com/learn/technical-reference/}

\bibitem{sname1950}
Society of Naval Architects and Marine Engineers, ``Nomenclature for Treating the Motion of a Submerged Body Through a Fluid,'' \emph{Technical and Research Bulletin}, 1950.

\bibitem{ogata2010}
K.~Ogata, \emph{Modern Control Engineering}, 5th~ed. Upper Saddle River, NJ: Prentice Hall, 2010.
\end{thebibliography}

\appendix

\section{Checklist Data yang Harus Diisi Sebelum Hasil Final}

\begin{enumerate}
\item Data arus Sadeng yang dapat ditelusuri: besar, arah, waktu pengukuran, kedalaman pengukuran, dan sumber.
\item Densitas air laut yang digunakan serta dasar penentuan gaya apung aktual.
\item Konfigurasi fisik wahana: massa aktual, payload, posisi CG, posisi CB, enclosure, dan rating kedalaman.
\item Nilai gain PID, LQR, LQR-I, SMC, dan nonlinear model-based PID yang benar-benar digunakan.
\item Matriks $Q$, $R$, solusi CARE, dan gain numerik untuk LQR/LQR-I.
\item Parameter batas thruster, tegangan suplai, rating ESC, dan model aktuator.
\item Data mentah time-series setiap pengendali untuk misi yang sama.
\item Seed, distribusi, dan jumlah run apabila dilakukan Monte Carlo.
\item Model sensor/estimator dan sumber state feedback yang digunakan pada simulasi.
\end{enumerate}

\section{Catatan Status Naskah}

Dokumen ini merupakan naskah kerja teknis untuk evaluasi mingguan. Persamaan dan parameter referensi disusun agar dapat ditelusuri, sedangkan nilai hasil simulasi, grafik respons, serta keputusan pengendali terbaik sengaja ditahan sampai log misi terbaru tersedia. Placeholder gambar akan diisi terpisah oleh AI agent workspace berdasarkan data dan visualisasi yang benar-benar tersedia.

\end{document}
"""

import os

_WS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
target_paths = [
    os.path.join(_WS_DIR, "docs", "manuscript_sadeng", "Naskah_Kendali_BlueROV2_Sadeng.tex"),
]

for p in target_paths:
    with open(p, "w", encoding="utf-8") as f:
        f.write(tex_content.strip() + "\n")
    print(f"[OK] Wrote {p}")
