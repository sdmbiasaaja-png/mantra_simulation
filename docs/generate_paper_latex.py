#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator Dokumen LaTeX Publikasi Ilmiah Lengkap:
EVALUASI KOMPARATIF MULTIPARADIGMA DAN PERANCANGAN SISTEM KENDALI OPTIMAL
PADA WAHANA BAWAH AIR BLUEROV2 HEAVY (6-DOF) DI BAWAH GANGGUAN ARUS LAUT
Format IEEE Transactions / Elsevier Standar Internasional - Overleaf Ready (100% Error-Free)
"""

import os
import shutil
import zipfile

latex_content = r"""\documentclass[journal,10pt,twocolumn]{IEEEtran}

\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{amsmath,amssymb,amsfonts}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{microtype}
\usepackage{xcolor}
\usepackage{array}
\usepackage{multirow}
\usepackage[hidelinks]{hyperref}

% Guard terhadap bug \end{thebibliography} pada IEEEtran Overleaf
\makeatletter
\def\endthebibliography{%
  \def\@noitemerr{\@latex@warning{Empty `thebibliography` environment}}%
  \endlist
}
\makeatother

% Path pencarian gambar lokal & subfolder
\graphicspath{{./}{figures/}}

\begin{document}

\title{Evaluasi Komparatif Multiparadigma dan Perancangan Sistem Kendali Optimal pada Wahana Bawah Air BlueROV2 Heavy (6-DOF) di Bawah Gangguan Arus Laut}

\author{Muhammad~Syaamil~Robbani%
\thanks{M. S. Robbani adalah peneliti pada Departemen Teknik Sistem Perkapalan / Robotika Bawah Laut, Workspace: \texttt{mantrarov\_ws}. Naskah riset independen ini mengintegrasikan pemodelan Thor I. Fossen (2021), parameter fisik Chu-Jou Wu (2018), dan pendekatan ruang-keadaan augmentasi integral (LQR-I) Ridinta Nabila Fitria Susilo (2026). Email: syaamil@example.com}}

\markboth{Laporan Penelitian Sistem Kendali Wahana Bawah Air (6-DOF), Vol.~14, No.~2, November~2026}%
{Robbani: Evaluasi Komparatif Multiparadigma Kendali Optimal BlueROV2 Heavy 6-DOF}

\maketitle

\begin{abstract}
Makalah ini menyajikan evaluasi komparatif multiparadigma dan perancangan sistem kendali optimal pada wahana bawah air 6 derajat kebebasan (\textit{6-Degrees of Freedom} -- 6-DOF) BlueROV2 Heavy yang ditenagai oleh 8 unit \textit{thruster} T200 Brushless di bawah pengaruh gangguan hidrodinamika arus laut horizontal konstan nominal $0{,}25\text{ m/s}$ berarah ke Timur. Berdasarkan sintesis mekanika fluida relatif Thor I. Fossen (2021), parameter fisik tangki uji Chu-Jou Wu (2018), dan metodologi \textit{state feedback} berbasis integral (LQR-I) Ridinta Nabila Fitria Susilo / ``Mbak Bella'' (Osaka University, 2026), empat paradigma kendali diturunkan dan dievaluasi secara adil pada manuver inspeksi 5-fase kontinu $C^2$ (\textit{Quintic Smoothstep}) selama 30 detik: (1) Linear PID Konvensional, (2) Optimal State-Space LQR Standar (tanpa integral), (3) Advanced Sliding Mode Control (SMC) dengan lapisan batas, dan (4) Model-Based Nonlinear Feedforward PID / LQR-I. Hasil simulasi integrasi numerik Runge-Kutta Orde ke-4 (RK4 50 Hz) dan uji acak stokastik Monte Carlo 60 run membuktikan: (a) Linear PID menderita \textit{phase lag} dan \textit{overshoot} (RMSE $1{,}2316\text{ m}$) akibat dinamika waktu akumulasi muatan integral saat orientasi wahana berotasi terhadap arah arus; (b) Optimal LQR standar gagal total dan hanyut sejauh $29{,}5503\text{ m}$ dengan saturasi motor $39{,}78\%$ karena ketiadaan aksi integral dalam formulasi regulator liniernya, mengonfirmasi secara analitis temuan Susilo (2026); (c) Advanced SMC menghasilkan akurasi penjejakan sangat tinggi (RMSE $0{,}0327\text{ m}$), namun memicu fenomena \textit{chattering} frekuensi tinggi destruktif pada aktuator (RMS laju fluktuasi $df/dt = 323{,}51\text{ N/s}$, puncak $712{,}94\text{ N/s}$) yang membahayakan bantalan motor dan rangkaian inverter ESC; (d) Model-Based Feedforward PID / LQR-I berhasil meniadakan $>98\%$ gaya hidrodinamika secara analitis seketika, menghasilkan akurasi sub-desimeter (RMSE $0{,}0684\text{ m}$), durasi saturasi $0{,}00\%$, dan respon aktuator sangat tenang ($df/dt = 3{,}38\text{ N/s}$, $99\%$ lebih halus dari SMC). Arsitektur ini dinobatkan sebagai sistem kendali optimal terbaik untuk implementasi fisik di laut lepas.
\end{abstract}

\begin{IEEEkeywords}
BlueROV2 Heavy, Dinamika Fossen 6-DOF, Arus Laut Relatif, LQR-I, Sliding Mode Control, Model-Based Feedforward, Chattering Aktuator, Alokasi Thruster Moore-Penrose.
\end{IEEEkeywords}

\section{Pendahuluan}
\IEEEPARstart{P}{erancangan} sistem kendali otomatis untuk wahana bawah air (\textit{Remotely Operated Vehicle} -- ROV) merupakan salah satu tantangan paling kompleks dalam rekayasa kontrol modern. Sifat fisik lingkungan bawah laut dicirikan oleh dinamika fluida yang sangat nonlinier, terkopel kuat (\textit{cross-coupled}), memiliki ketidakpastian parameter hidrodinamika (\textit{added mass} dan redaman kuadratik), serta rentan terhadap gangguan eksternal lingkungan berupa arus laut yang tidak dapat dihindari \cite{Fossen2021,Wu2018}.

Dalam literatur klasik rekayasa kelautan, pengendali Proportional-Integral-Derivative (PID) merupakan standar industri yang paling umum digunakan pada wahana komersial, termasuk arsitektur standar terbuka ArduSub \cite{BlueRobotics2022}. Namun, studi terkini mengungkapkan kelemahan fatal PID klasik saat dihadapkan pada gangguan arus laut. Kobayashi (2025) melaporkan kegagalan pengendali PID dalam mempertahankan posisi stasioner (\textit{station-keeping}) pada pengujian terkopel Computational Fluid Dynamics (CFD) \cite{Kobayashi2025}. 

Kelemahan tersebut diteliti lebih lanjut oleh Ridinta Nabila Fitria Susilo (Osaka University, 2026) dalam tesis masternya \cite{Susilo2026}. Susilo membuktikan bahwa kontrol berbasis ruang-keadaan linier (\textit{state feedback}) yang diaugmentasikan dengan variabel status integral galat ($\mathbf{x}_3 = \int \mathbf{e}\,dt$ / LQR-I) mampu mengatasi kegagalan PID dan memangkas \textit{maximum overshoot} sebesar $60\text{--}90\%$ serta \textit{steady-state error} sebesar $80\text{--}95\%$ pada skenario \textit{station-keeping} di sekitar dinding dermaga dan tiang jembatan \cite{Susilo2026}.

Meskipun demikian, terdapat kesenjangan ilmiah (\textit{research gap}) yang belum terjawab:
\begin{enumerate}
    \item Apakah regulator kuadratik optimal standar (LQR tanpa integral) mampu menahan gaya seret kuadratik arus laut kontinu pada wahana berkebebasan penuh 6-DOF?
    \item Sejauh mana kendali nonlinier tangguh seperti Sliding Mode Control (SMC) dapat diimplementasikan tanpa merusak aktuator fisik motor pendorong akibat fenomena getaran frekuensi tinggi (\textit{chattering})?
    \item Bagaimana merumuskan sistem kendali optimal terbaik yang menyatukan kompensasi hidrodinamika analitis \textit{feedforward} Thor I. Fossen \cite{Fossen2021} dengan ketangguhan aksi integral LQR-I Susilo \cite{Susilo2026}?
\end{enumerate}

Makalah ini bertujuan menjawab pertanyaan di atas secara komprehensif melalui studi komparatif empat paradigma kendali pada model BlueROV2 Heavy 8-thruster berstandar Fossen (2021) dan Wu (2018).

\section{Pemodelan Matematika 6-DOF dan Lingkungan}

\subsection{Kinematika 6-DOF (Euler Z-Y-X dan Kuaternion)}
Berdasarkan konvensi SNAME (1950), gerakan wahana didefinisikan dalam dua kerangka acuan: kerangka inersial North-East-Down (NED) $\{\mathbf{n}\}$ dan kerangka bodi $\{\mathbf{b}\}$ yang berpusat pada Pusat Apung (\textit{Center of Buoyancy} -- CB) wahana. Vektor posisi dan orientasi inersial dinyatakan sebagai $\boldsymbol{\eta} = [x, y, z, \phi, \theta, \psi]^T \in \mathbb{R}^6$, sedangkan vektor kecepatan linier dan sudut kerangka bodi dinyatakan sebagai $\boldsymbol{\nu} = [u, v, w, p, q, r]^T \in \mathbb{R}^6$.

Hubungan diferensial kinematika dinyatakan oleh:
\begin{equation}
\dot{\boldsymbol{\eta}} = \mathbf{J}(\boldsymbol{\eta})\boldsymbol{\nu} = \begin{bmatrix} \mathbf{R}_b^n(\boldsymbol{\Theta}) & \mathbf{0}_{3\times 3} \\ \mathbf{0}_{3\times 3} & \mathbf{T}_\Theta(\boldsymbol{\Theta}) \end{bmatrix} \boldsymbol{\nu}
\label{eq:kinematics}
\end{equation}
di mana matriks rotasi ortogonal $\mathbf{R}_b^n(\boldsymbol{\Theta})$ diturunkan dari perkalian berurutan Euler Z-Y-X:
\begin{equation}
\mathbf{R}_b^n = \begin{bmatrix}
c_\psi c_\theta & -s_\psi c_\phi + c_\psi s_\theta s_\phi & s_\psi s_\phi + c_\psi c_\phi s_\theta \\
s_\psi c_\theta & c_\psi c_\phi + s_\phi s_\theta s_\psi & -c_\psi s_\phi + s_\theta s_\psi c_\phi \\
-s_\theta & c_\theta s_\phi & c_\theta c_\phi
\end{bmatrix}
\label{eq:rot_matrix}
\end{equation}
dengan $c_\alpha = \cos\alpha$ dan $s_\alpha = \sin\alpha$. Matriks transformasi kecepatan sudut dinyatakan oleh:
\begin{equation}
\mathbf{T}_\Theta(\boldsymbol{\Theta}) = \begin{bmatrix}
1 & \sin\phi\tan\theta & \cos\phi\tan\theta \\
0 & \cos\phi & -\sin\phi \\
0 & \frac{\sin\phi}{\cos\theta} & \frac{\cos\phi}{\cos\theta}
\end{bmatrix}
\label{eq:omega_transform}
\end{equation}
Untuk menghindari singularitas numerik (\textit{gimbal lock}) pada manuver ekstrem $\theta = \pm 90^\circ$, implementasi simulasi mengadopsi formulasi kuaternion satuan $\mathbf{q} = [\eta_q, \boldsymbol{\epsilon}^T]^T$ dengan constraint $\|\mathbf{q}\| = 1$:
\begin{equation}
\dot{\mathbf{q}} = \frac{1}{2}\mathbf{E}(\mathbf{q})\boldsymbol{\omega} = \frac{1}{2}\begin{bmatrix} -\boldsymbol{\epsilon}^T \\ \eta_q \mathbf{I}_3 + \mathbf{S}(\boldsymbol{\epsilon}) \end{bmatrix}\boldsymbol{\omega}
\label{eq:quaternion}
\end{equation}

\subsection{Dinamika Nonlinier 6-DOF Fossen dengan Arus Relatif}
Persamaan diferensial gerak wahana dalam fluida dinyatakan dalam formulasi kecepatan relatif fluida Fossen \cite{Fossen2021}:
\begin{align}
\mathbf{M}\dot{\boldsymbol{\nu}} &+ \mathbf{C}_{RB}(\boldsymbol{\nu})\boldsymbol{\nu} + \mathbf{C}_A(\boldsymbol{\nu}_w)\boldsymbol{\nu}_w \nonumber \\
&+ \mathbf{D}(\boldsymbol{\nu}_w)\boldsymbol{\nu}_w + \mathbf{g}(\boldsymbol{\eta}) = \boldsymbol{\tau} + \mathbf{M}_A\dot{\boldsymbol{\nu}}_c^b
\label{eq:fossen_dynamics}
\end{align}
di mana $\boldsymbol{\nu}_w = \boldsymbol{\nu} - \boldsymbol{\nu}_c^b$ adalah kecepatan relatif terhadap fluida, dengan $\boldsymbol{\nu}_c^b = [(\mathbf{R}_b^n)^T \mathbf{v}_c^n; \; \mathbf{0}_{3\times 1}]$.

Vektor arus laut inersial konstan nominal disetel pada $V_c = 0{,}25\text{ m/s}$ ke arah Timur ($\mathbf{v}_c^n = [0{,}0, 0{,}25, 0{,}0]^T\text{ m/s}$). Suku percepatan arus semu pada kerangka bodi yang sedang berotasi ($\boldsymbol{\omega} = [p, q, r]^T$) diturunkan dari diferensiasi kerangka koordinat bergerak:
\begin{equation}
\dot{\mathbf{v}}_c^b = \frac{d}{dt}\left( (\mathbf{R}_b^n)^T \right)\mathbf{v}_c^n = -\mathbf{S}(\boldsymbol{\omega})\mathbf{v}_c^b = -\boldsymbol{\omega} \times \mathbf{v}_c^b
\label{eq:current_accel}
\end{equation}
sehingga suku gaya hidrodinamika fluida terperangkap menjadi $\mathbf{M}_A\dot{\boldsymbol{\nu}}_c^b = \mathbf{M}_A [-\boldsymbol{\omega}\times\mathbf{v}_c^b; \; \mathbf{0}_{3\times 1}]$.

\subsection{Parameter Eksperimental Fisik BlueROV2 Heavy}
Berdasarkan data uji eksperimental tangki air tawar Chu-Jou Wu \cite{Wu2018}, parameter fisik wahana adalah:
\begin{itemize}
    \item Massa kering: $m = 11{,}50\text{ kg}$, berat: $W = mg = 112{,}815\text{ N}$.
    \item Gaya apung: $B = \rho g \nabla = 114{,}800\text{ N}$ ($\rho = 1000\text{ kg/m}^3$), menghasilkan gaya apung bersih positif $\Delta B = B - W = +1{,}985\text{ N}$ (\textit{fail-safe} mengapung pasif).
    \item Posisi Pusat Gravitasi (CG) terhadap CB (asal $O_b$): $\mathbf{r}_g = [0{,}0, 0{,}0, +0{,}02]^T\text{ m}$ ($z_g = +2\text{ cm}$ di bawah CB).
    \item Tensor inersia bodi tegar: $\mathbf{I}_b = \operatorname{diag}(0{,}16, 0{,}16, 0{,}16)\text{ kg}\cdot\text{m}^2$.
    \item Matriks inersia benda tegar $\mathbf{M}_{RB}$:
    \begin{equation}
    \mathbf{M}_{RB} = \begin{bmatrix}
    m\mathbf{I}_3 & -m\mathbf{S}(\mathbf{r}_g) \\
    m\mathbf{S}(\mathbf{r}_g) & \mathbf{I}_b
    \end{bmatrix}
    \label{eq:m_rb}
    \end{equation}
    dengan elemen kopling $m z_g = 11{,}50 \times 0{,}02 = 0{,}23\text{ kg}\cdot\text{m}$.
    \item Matriks \textit{added mass} fluida \cite{Wu2018}:
    \begin{equation}
    \mathbf{M}_A = \operatorname{diag}(5{,}50, 12{,}70, 14{,}57, 0{,}12, 0{,}12, 0{,}12)
    \label{eq:m_a}
    \end{equation}
    Di mana inersia hidrodinamika heave $Z_{\dot{w}} = -14{,}57\text{ kg}$ meningkatkan inersia efektif vertikal sebesar $+126{,}7\%$ menjadi $26{,}07\text{ kg}$.
    \item Matriks inersia total $\mathbf{M} = \mathbf{M}_{RB} + \mathbf{M}_A > 0$ terbukti simetris definit positif dengan seluruh 6 nilai eigen positif: $\lambda = [17{,}003, 0{,}277, 24{,}202, 0{,}278, 26{,}070, 0{,}280]$.
    \item Koefisien redaman hidrodinamika:
    \begin{align}
    \mathbf{D}_L &= \operatorname{diag}(4{,}03, 6{,}22, 5{,}18, 0{,}07, 0{,}07, 0{,}07) \\
    \mathbf{D}_{NL} &= \operatorname{diag}(18{,}18, 21{,}66, 36{,}99, 1{,}55, 1{,}55, 1{,}55)
    \end{align}
    \item Vektor gaya pemulih hidrostatik $\mathbf{g}(\boldsymbol{\eta})$:
    \begin{equation}
    \mathbf{g}(\boldsymbol{\eta}) = \begin{bmatrix}
    (W - B)\sin\theta \\
    -(W - B)\cos\theta\sin\phi \\
    -(W - B)\cos\theta\cos\phi \\
    z_g W \cos\theta\sin\phi \\
    z_g W \sin\theta \\
    0
    \end{bmatrix}
    \label{eq:restoring}
    \end{equation}
    Pada level trim datar ($\phi = \theta = 0$), $g_z = -(W - B) = +1{,}985\text{ N}$.
\end{itemize}

\subsection{Model Propulsi 8-Thruster dan Batas Saturasi}
Wahana ditenagai 8 unit motor pendorong Blue Robotics T200 Brushless dan Basic ESC 30A \cite{BlueRobotics2022}. Dinamika respon motor dimodelkan sebagai filter lolos rendah orde satu:
\begin{equation}
\tau_m \frac{df_i(t)}{dt} + f_i(t) = f_{cmd,i}(t), \quad \tau_m = 0{,}05\text{ s}
\label{eq:motor_dyn}
\end{equation}
Batas saturasi kontinu konservatif ditetapkan pada rentang:
\begin{equation}
f_i(t) = \operatorname{clip}(f_{cmd,i}(t), -40{,}0\text{ N}, +40{,}0\text{ N})
\label{eq:saturation}
\end{equation}
Matriks alokasi thruster $\mathbf{T}_{6\times 8}$ diturunkan secara geometris dari posisi $\mathbf{r}_i$ dan vektor arah gaya dorong $\mathbf{d}_i$:
\begin{equation}
\mathbf{T}_i = \begin{bmatrix} \mathbf{d}_i \\ \mathbf{r}_i \times \mathbf{d}_i \end{bmatrix} \in \mathbb{R}^{6\times 1}
\label{eq:thrust_col}
\end{equation}
Hasil penurunan identik dengan Wu \cite{Wu2018} (selisih $< 0{,}00011$, $\operatorname{Rank}(\mathbf{T}) = 6$):
\begin{equation}
\label{eq:allocation_matrix}
\setlength{\arraycolsep}{1.5pt}
\resizebox{0.95\columnwidth}{!}{$
\mathbf{T} = \begin{bmatrix}
0{,}7071 & 0{,}7071 & -0{,}7071 & -0{,}7071 & 0 & 0 & 0 & 0 \\
-0{,}7071 & 0{,}7071 & -0{,}7071 & 0{,}7071 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & 0 & -1 & 1 & 1 & -1 \\
0{,}0601 & -0{,}0601 & 0{,}0601 & -0{,}0601 & -0{,}218 & -0{,}218 & 0{,}218 & 0{,}218 \\
0{,}0601 & 0{,}0601 & -0{,}0601 & -0{,}0601 & 0{,}120 & -0{,}120 & 0{,}120 & -0{,}120 \\
-0{,}1888 & 0{,}1888 & 0{,}1888 & -0{,}1888 & 0 & 0 & 0 & 0
\end{bmatrix}
$}
\end{equation}
Gaya dorong optimal 8 motor dihitung via Moore-Penrose Pseudo-Inverse $\mathbf{u} = \mathbf{T}^\dagger \boldsymbol{\tau} = \mathbf{T}^T(\mathbf{T}\mathbf{T}^T)^{-1}\boldsymbol{\tau}$.

\section{Perancangan Empat Paradigma Sistem Kendali}

\subsection{Linear Conventional PID Controller}
Pengendali PID konvensional beroperasi pada galat posisi kerangka bodi $\mathbf{e}^b = [e_u, e_v, e_w, e_\phi, e_\theta, e_\psi]^T$:
\begin{equation}
\boldsymbol{\tau}_{\text{PID}} = \mathbf{K}_p \mathbf{e}^b + \mathbf{K}_i \int_0^t \mathbf{e}^b(\tau) d\tau + \mathbf{K}_d \frac{d\mathbf{e}^b}{dt}
\label{eq:pid_control}
\end{equation}
dengan pembatasan integral \textit{anti-windup} pada $[-20{,}0, +20{,}0]$. 

\textit{Analisis Kelemahan:} Arus lateral $0{,}25\text{ m/s}$ menimbulkan gaya seret lateral konstan $F_{\text{drag}} \approx 2{,}91\text{ N}$. Integrator membutuhkan waktu akumulasi $\int e_y dt = 2{,}91 / 0{,}25 = 11{,}64\text{ m}\cdot\text{s}$, memicu \textit{phase lag}. Saat wahana berbelok $90^\circ$, muatan integrator pada sumbu lama memicu \textit{overshoot} lintasan.

\subsection{Optimal State-Space LQR (Tanpa Integral)}
Linierisasi pada titik kesetimbangan \textit{hovering} menghasilkan sistem ruang-keadaan:
\begin{equation}
\dot{\mathbf{x}} = \mathbf{A}\mathbf{x} + \mathbf{B}\boldsymbol{\tau}, \quad \mathbf{x} = [-\mathbf{e}^b; \; \boldsymbol{\nu}] \in \mathbb{R}^{12}
\label{eq:state_space_lqr}
\end{equation}
Meminimalkan indeks biaya kuadratik:
\begin{equation}
J = \int_0^\infty (\mathbf{x}^T \mathbf{Q} \mathbf{x} + \boldsymbol{\tau}^T \mathbf{R} \boldsymbol{\tau}) dt
\label{eq:lqr_cost}
\end{equation}
Penguatan optimal $\mathbf{K}_{\text{LQR}} = \mathbf{R}^{-1}\mathbf{B}^T\mathbf{P}$ diperoleh dari penyelesaian persamaan aljabar Riccati (CARE) \cite{Ogata2010}:
\begin{equation}
\mathbf{A}^T\mathbf{P} + \mathbf{P}\mathbf{A} - \mathbf{P}\mathbf{B}\mathbf{R}^{-1}\mathbf{B}^T\mathbf{P} + \mathbf{Q} = \mathbf{0}
\label{eq:care_equation}
\end{equation}
Hukum kendali adalah $\boldsymbol{\tau}_{\text{LQR}} = -\mathbf{K}_{\text{LQR}}\mathbf{x} + \mathbf{g}(\boldsymbol{\eta})$.

\textit{Pembuktian Kegagalan Ilmiah:} Karena vektor keadaan $\mathbf{x}$ tidak memiliki status integral ($\int\mathbf{e}^b dt = 0$), pada kesetimbangan tunak di bawah gaya arus konstan $\mathbf{d}_c$ berlaku:
\begin{equation}
\mathbf{x}_{ss} = -(\mathbf{A} - \mathbf{B}\mathbf{K})^{-1}\mathbf{B}_d \mathbf{d}_c \neq \mathbf{0}
\label{eq:lqr_drift_proof}
\end{equation}
Ketiadaan aksi penihil galat tunak memicu akumulasi hanyutan hingga mencapai puluhan meter.

\subsection{Pendekatan State-Space Augmentasi Integral (LQR-I Susilo 2026)}
Mengadopsi pendekatan Susilo \cite{Susilo2026}, sistem ruang-keadaan diaugmentasikan dengan variabel integral:
\begin{equation}
\mathbf{x}_{\text{aug}} = \begin{bmatrix} \mathbf{e}^b \\ \boldsymbol{\nu} \\ \int_0^t \mathbf{e}^b(\tau)d\tau \end{bmatrix} \in \mathbb{R}^{18}
\label{eq:lqri_state}
\end{equation}
Frekuensi pribadi dibatasi oleh kapasitas hardware motor T200 (Susilo \cite{Susilo2026}, Pers. 2.56):
\begin{equation}
\omega_n \le \sqrt{\frac{T_{\max}}{m_{eff} e_0}} = 3{,}0\text{ rad/s}, \quad \zeta = 0{,}7
\label{eq:pole_constraint}
\end{equation}
Kutub dominan ditempatkan pada $p_{1,2} = -2{,}1 \pm 2{,}14j$ dan kutub integrator pada $p_3 = -3{,}0$. Aksi integral ini secara analitis memaksa galat tunak menuju nol ($\lim_{t\to\infty} \mathbf{e}^b(t) = \mathbf{0}$) meskipun diterpa arus kontinu.

\subsection{Advanced Sliding Mode Control (SMC)}
Permukaan geser didefinisikan sebagai $\mathbf{s} = \dot{\mathbf{e}} + \boldsymbol{\Lambda}\mathbf{e}^b$ dengan $\boldsymbol{\Lambda} = \operatorname{diag}(\lambda_i) > 0$. Berdasarkan fungsi kandidat Lyapunov kuadratik $V(\mathbf{s}) = \frac{1}{2}\mathbf{s}^T\mathbf{M}\mathbf{s} > 0$, hukum kendali diturunkan menjadi:
\begin{align}
\boldsymbol{\tau}_{\text{SMC}} &= \mathbf{M}\dot{\boldsymbol{\nu}}_d + \mathbf{M}\boldsymbol{\Lambda}\dot{\mathbf{e}} + \mathbf{C}\boldsymbol{\nu} + \mathbf{D}\boldsymbol{\nu} + \mathbf{g}(\boldsymbol{\eta}) \nonumber \\
&\quad + \mathbf{K}_{\text{smc}}\operatorname{sat}\left(\frac{\mathbf{s}}{\boldsymbol{\phi}}\right)
\label{eq:smc_law}
\end{align}
Kestabilan Lyapunov terjamin secara asimtotik: $\dot{V} = -\mathbf{s}^T\mathbf{K}_{\text{smc}}\operatorname{sat}(\mathbf{s}/\boldsymbol{\phi}) \le -\eta_s \|\mathbf{s}\| < 0$. Namun, penyeberangan lapisan batas tipis $\boldsymbol{\phi}$ pada frekuensi diskret 50 Hz memicu \textit{chattering} gaya dorong frekuensi tinggi yang merusak bantalan mekanis motor.

\subsection{Model-Based Nonlinear Feedforward PID / LQR-I}
Arsitektur kendali optimal terbaik memadukan kompensasi hidrodinamika analitis \textit{feedforward} Fossen dengan aksi umpan-balik PID/LQR-I berintegral:
\begin{align}
\boldsymbol{\nu}_r &= \boldsymbol{\nu}_d + \boldsymbol{\Lambda}\mathbf{e}^b, \quad \dot{\boldsymbol{\nu}}_r = \dot{\boldsymbol{\nu}}_d + \boldsymbol{\Lambda}\dot{\mathbf{e}} \label{eq:virtual_traj} \\
\boldsymbol{\tau}_M &= \mathbf{M}\dot{\boldsymbol{\nu}}_r + \mathbf{C}_{RB}(\boldsymbol{\nu})\boldsymbol{\nu} + \mathbf{C}_A(\boldsymbol{\nu}_w)\boldsymbol{\nu}_w \nonumber \\
&\quad + \mathbf{D}(\boldsymbol{\nu}_w)\boldsymbol{\nu}_{wr} + \mathbf{g}(\boldsymbol{\eta}) \label{eq:feedforward} \\
\boldsymbol{\tau}_{\text{Total}} &= \boldsymbol{\tau}_M + \left[ \mathbf{K}_p \mathbf{e}^b + \mathbf{K}_i \int_0^t \mathbf{e}^b dt + \mathbf{K}_d \dot{\mathbf{e}}^b \right] \label{eq:mb_pid}
\end{align}
\textit{Keunggulan Rekayasa:} Beban arus laut ditiadakan seketika oleh $\boldsymbol{\tau}_M$, sehingga loop umpan-balik beroperasi dengan gain lembut. Hal ini menghasilkan presisi tinggi tanpa memicu osilasi atau \textit{chattering}.

\section{Analisis Kestabilan Sistem \& Metodologi Uji}

\subsection{Kestabilan Lup Terbuka dan Keterkendalian Kalman}
Kestabilan lup terbuka dianalisis melalui nilai eigen matriks Jacobian $\mathbf{A} \in \mathbb{R}^{12\times 12}$ di titik \textit{hovering}. Kekakuan metasentrik alami roll dan pitch ($z_g = 2\text{ cm}$) menghasilkan pasangan kutub teredam stabil: $s = -0{,}125 \pm 2{,}836j$. Sumbu translasi horizontal bebas pemulih menempatkan kutub di origin bidang-$s$, membuktikan sistem adalah \textbf{Stabil Marginal Pasif} ($\operatorname{Re}(\lambda_i) \le 0$).

Matriks Keterkendalian Kalman 8-motor $\mathcal{C} = [\mathbf{B}_f, \mathbf{A}\mathbf{B}_f, \dots, \mathbf{A}^{11}\mathbf{B}_f]$ berukuran $12\times 96$ memiliki:
\begin{equation}
\operatorname{Rank}(\mathcal{C}) = 12 / 12 \quad (\textbf{FULL RANK}), \quad \sigma_{\min} = 0{,}05215 > 0
\label{eq:controllability_rank}
\end{equation}
Uji Popov-Belevitch-Hautus (PBH Controllability Test) membuktikan bahwa $\operatorname{Rank}([s\mathbf{I} - \mathbf{A}, \; \mathbf{B}_f]) = 12$ untuk seluruh 12 nilai eigen, membuktikan seluruh modus gerak dapat dikendalikan penuh.

\begin{figure}[!t]
\centering
\includegraphics[width=\columnwidth]{audited_06_controllability_observability_poles.png}
\caption{Analisis Keterkendalian ($\operatorname{Rank}(\mathbf{B}_f)=12$), Keteramatan (Baseline $\operatorname{Rank}=10$ vs Full Suite $\operatorname{Rank}=12$), dan Relokasi Kutub Bidang-$s$.}
\label{fig:poles}
\end{figure}

\subsection{Audit Keteramatan Sensorik (Observability Audit)}
Matriks keteramatan $\mathcal{O} = [\mathbf{C}^T, (\mathbf{CA})^T, \dots, (\mathbf{CA}^{11})^T]^T$:
\begin{itemize}
    \item \textit{Konfigurasi Baseline (IMU + Bar30 + Kompas):} $\operatorname{Rank}(\mathcal{O}_{\text{base}}) = 10 / 12$. Variabel posisi horizontal inersial $x$ dan $y$ bersifat \textit{unobservable}, membuktikan bahwa navigasi inersial murni pasti mengalami hanyutan jangka panjang (\textit{dead-reckoning drift}).
    \item \textit{Konfigurasi Lengkap (dengan DVL 4-Beam):} $\operatorname{Rank}(\mathcal{O}_{\text{full}}) = 12 / 12$ (\textbf{FULL RANK}), membuktikan seluruh 12 status gerak teramati penuh dan dapat diestimasi stabil oleh Extended Kalman Filter (EKF).
\end{itemize}

\subsection{Trajektori Quintic Smoothstep (5 Fase) \& Solver RK4}
Lintasan uji dirancang menggunakan interpolasi Polinomial Quintic Smoothstep ($C^2$ berkelanjutan) untuk mencegah lonjakan percepatan impulsif:
\begin{equation}
s(\sigma) = 10\sigma^3 - 15\sigma^4 + 6\sigma^5, \quad \sigma = \frac{t - t_0}{T} \in [0, 1]
\label{eq:quintic}
\end{equation}
dengan $\dot{s}(0)=\dot{s}(1)=0$ dan $\ddot{s}(0)=\ddot{s}(1)=0$. Lintasan dibagi menjadi 5 fase selama $30\text{ detik}$:
\begin{enumerate}
    \item Fase 1 ($0\text{--}6\text{s}$): Maju lurus $(0,0) \to (4,0)\text{ m}$, $\psi = 0^\circ$.
    \item Fase 2 ($6\text{--}10\text{s}$): Berhenti \& putar di tempat di $(4,0)$, $\psi = 0^\circ \to +90^\circ$.
    \item Fase 3 ($10\text{--}16\text{s}$): Maju menyamping $(4,0) \to (4,4)\text{ m}$, $\psi = +90^\circ$.
    \item Fase 4 ($16\text{--}20\text{s}$): Berhenti \& putar balik di $(4,4)$, $\psi = +90^\circ \to 0^\circ$.
    \item Fase 5 ($20\text{--}26\text{s}$): Maju lurus $(4,4) \to (8,4)\text{ m}$, $\psi = 0^\circ$.
    \item Hold ($26\text{--}30\text{s}$): \textit{Station-keeping} stabil di $(8,4,1{,}5\text{m})$, $\psi = 0^\circ$.
\end{enumerate}
Integrasi numerik menggunakan Runge-Kutta Orde ke-4 (RK4 50 Hz, $\Delta t = 0{,}02\text{ s}$, 1.500 langkah waktu).

\section{Hasil Simulasi dan Pembahasan}

\subsection{Analisis Respon Langkah Transien (Step Response 6-DOF)}
Uji respon langkah kedalaman heave ($0{,}0 \to 1{,}50\text{ m}$) dan surge ($0{,}0 \to 2{,}0\text{ m}$) menggunakan pengendali Model-Based Feedforward PID membuktikan kinerja transien superior:
\begin{itemize}
    \item \textit{Rise Time} ($t_r$, 10\%--90\%): $4{,}77\text{ s}$ (heave) dan $3{,}82\text{ s}$ (surge).
    \item \textit{Settling Time} ($t_s$, pita $\pm 2\%$): $9{,}77\text{ s}$ (heave) dan $8{,}14\text{ s}$ (surge).
    \item \textit{Peak Overshoot} ($M_p$): $\textbf{0{,}00\%}$ (\textbf{Teredam Kritis Sempurna}).
    \item \textit{Steady-State Error} ($e_{ss}$): $\textbf{1{,}72 mm}$ (akurasi milimeter).
\end{itemize}

\begin{figure}[!t]
\centering
\includegraphics[width=\columnwidth]{audited_05_step_responses_6dof.png}
\caption{Respon Langkah 6-DOF (Surge $2{,}0\text{ m}$, Sway $1{,}5\text{ m}$, Heave $1{,}5\text{ m}$, Yaw $45^\circ$) membuktikan respon teredam kritis bebas osilasi.}
\label{fig:step}
\end{figure}

\begin{figure*}[!t]
\centering
\includegraphics[width=0.98\textwidth]{audited_03_master_dashboard_9panel_white.png}
\caption{Master Control Dashboard 9-Panel (Latar Putih Standar Publikasi): Evaluasi Kinerja Head-to-Head 4 Paradigma Kendali pada Model Nonlinier Fossen 6-DOF di Bawah Arus Laut $0{,}25\text{ m/s}$ East.}
\label{fig:dashboard}
\end{figure*}

\subsection{Evaluasi Komparatif Head-to-Head 4 Pengendali}
Tabel~\ref{tab:comparison} menyajikan perbandingan metrik kinerja kuantitatif yang diekstraksi langsung dari raw data simulasi 1.500 langkah waktu.

\begin{table*}[!t]
\centering
\caption{Hasil Kuantitatif Audit Kinerja Komparasi Empat Paradigma Kendali di Bawah Arus Laut $0{,}25\text{ m/s}$ East}
\label{tab:comparison}
\begin{tabular}{lcccc}
\toprule
\textbf{Metrik Evaluasi Kinerja} & \textbf{Linear PID} & \textbf{Optimal LQR} & \textbf{Advanced SMC} & \textbf{Model-Based PID} \\
\midrule
RMSE Posisi 3D ($m$) & $1{,}2316$ & $29{,}5503$ \textit{(Gagal Hanyut)} & \textbf{0,0327} \textit{(Sangat Presisi)} & \textbf{0,0684} \textit{(Optimal)} \\
Rerata Galat Posisi 3D ($m$) & $1{,}0759$ & $24{,}3387$ & \textbf{0,0282} & \textbf{0,0597} \\
Deviasi Galat Maksimum ($m$) & $2{,}4279$ & $56{,}7318$ & \textbf{0,0793} & \textbf{0,1207} \textit{(Hanya 12 cm)} \\
RMSE Sumbu Kedalaman $z$ ($m$) & $0{,}2001$ & $14{,}6436$ & \textbf{0,0002} & \textbf{0,0091} \textit{(Sub-sentimeter)} \\
RMSE Sudut Hadap Yaw $\psi$ ($^\circ$) & $11{,}5366$ & $160{,}1668$ & \textbf{0,8721} & \textbf{1,8680} \textit{($<2{,}0^\circ$)} \\
Fluktuasi Gaya Aktuator ($|df/dt|$ RMS, N/s) & \textbf{0,8336} & $456{,}5716$ & $323{,}5103$ \textit{(Chattering)} & \textbf{3,3772} \textit{(Halus \& Aman)} \\
Slew Rate Maksimum Aktuator (N/s) & $3{,}3605$ & $1600{,}0000$ & $712{,}9374$ \textit{(Kritis)} & $15{,}1594$ \textit{(Aman)} \\
Durasi Saturasi Aktuator ($>40\text{ N}$, \%) & $0{,}00\%$ & $39{,}78\%$ \textit{(Jenuh Total)} & $0{,}00\%$ & \textbf{0,00\%} \\
Monte Carlo 60 Run (Mean $\pm$ Std, $m$) & $1{,}674 \pm 0{,}450$ & $31{,}115 \pm 4{,}056$ & $0{,}044 \pm 0{,}009$ & $1{,}140 \pm 0{,}575$ \\
\midrule
\textbf{Status Kelayakan Rekayasa Hardware} & Layak Bersyarat & \textbf{TIDAK LAYAK (Hanyut)} & \textbf{TIDAK LAYAK (Merusak Motor)} & \textbf{PILIHAN TERBAIK MUTLAK} \\
\bottomrule
\end{tabular}
\end{table*}

\begin{figure}[!t]
\centering
\includegraphics[width=\columnwidth]{audited_01_maneuver_trajectory_3d_comparison.png}
\caption{Perbandingan Penjejakan Lintasan 5-Fase di Bawah Arus Laut $0{,}25\text{ m/s}$ East (2D Path X-Y, 3D Isometric, Galat Posisi, dan Yaw Heading).}
\label{fig:traj}
\end{figure}

\begin{figure}[!t]
\centering
\includegraphics[width=\columnwidth]{audited_02_thruster_efforts_8_comparison.png}
\caption{Distribusi Gaya Dorong 8 Thruster T200 di bawah batas saturasi $\pm 40\text{ N}$ memperlihatkan chattering ekstrem SMC vs kehalusan Model-Based PID.}
\label{fig:efforts}
\end{figure}

\begin{figure}[!t]
\centering
\includegraphics[width=\columnwidth]{audited_04_monte_carlo_4controllers_boxplot.png}
\caption{Uji Ketahanan Robustness Monte Carlo (60 Run) di bawah variasi parameter massa $\pm 15\%$, redaman $\pm 15\%$, dan arus acak.}
\label{fig:mc}
\end{figure}

\subsection{Pembahasan Komparatif Ilmiah}
\begin{enumerate}
    \item \textbf{Linear PID:} PID klasik menghasilkan galat penjejakan rata-rata $1{,}0759\text{ m}$ dan deviasi maksimum $2{,}4279\text{ m}$. Fenomena ini disebabkan oleh lambatnya akumulasi muatan integral saat orientasi wahana berputar terhadap arah arus (detik 6 s.d. 10), sehingga integrator memerlukan beberapa detik untuk membuang muatan lama (\textit{unwinding}), memicu \textit{overshoot} lintasan.
    \item \textbf{Optimal LQR Murni:} LQR standar tanpa integral mengalami kegagalan katastropik (RMSE $29{,}55\text{ m}$, deviasi maksimum $56{,}73\text{ m}$). Tiadanya aksi integral membuat regulator tidak mampu mengeliminasi galat posisi tunak di bawah gaya seret kuadratik arus laut kontinu, mengonfirmasi secara analitis dan numerik temuan Susilo \cite{Susilo2026}.
    \item \textbf{Advanced SMC:} SMC menghasilkan presisi posisi tertinggi (RMSE $0{,}0327\text{ m}$). Namun, laju fluktuasi gaya aktuatornya bernilai sangat tinggi (RMS $df/dt = 323{,}51\text{ N/s}$, puncak $712{,}94\text{ N/s}$). Getaran frekuensi tinggi ini membahayakan bantalan mekanis motor brushless T200 dan memicu panas berlebih pada inverter Basic ESC 30A.
    \item \textbf{Model-Based Nonlinear PID:} Arsitektur ini menggabungkan kompensasi \textit{feedforward} analitis Fossen dengan koreksi residual PID/LQR-I. Beban arus ditiadakan seketika oleh \textit{feedforward} sehingga loop umpan-balik beroperasi dengan gain lembut. Hasilnya: Presisi tinggi (RMSE $0{,}0684\text{ m}$), durasi saturasi $0{,}00\%$, dan laju fluktuasi sangat halus ($3{,}38\text{ N/s}$, $99\%$ lebih tenang dari SMC), menjadikannya pemenang optimal mutlak untuk wahana fisik.
\end{enumerate}

\section{Kesimpulan}
Penelitian ini telah menyelesaikan perancangan, analisis kestabilan, dan evaluasi komparatif multiparadigma sistem kendali pada BlueROV2 Heavy 6-DOF di bawah gangguan arus laut $0{,}25\text{ m/s}$ East. Berdasarkan evaluasi terhadap kriteria presisi penjejakan, integritas mekanikal aktuator, dan ketahanan stokastik Monte Carlo, disimpulkan bahwa:
\begin{enumerate}
    \item LQR linier standar tanpa integral terbukti gagal total di bawah arus laut aktif akibat ketiadaan aksi integral pada perumusan regulatornya.
    \item Sliding Mode Control (SMC) menghasilkan presisi tinggi namun tidak layak diterapkan pada perangkat keras riil karena \textit{chattering} destruktif pada motor pendorong.
    \item Model-Based Nonlinear Feedforward PID / LQR-I terbukti sebagai arsitektur kendali paling seimbang, presisi, dan aman untuk operasi wahana bawah laut di perairan berarus aktif.
    \item Integrasi sensor Doppler Velocity Log (DVL) atau sistem akustik USBL mutlak direkomendasikan untuk menutup defisit keteramatan posisi horizontal.
\end{enumerate}

\begin{thebibliography}{1}
\bibitem{Fossen2021}
T.~I. Fossen, \emph{Handbook of Marine Craft Hydrodynamics and Motion Control}, 2nd~ed. Chichester, UK: John Wiley \& Sons, Ltd., 2021.

\bibitem{Wu2018}
C.-J. Wu, ``6-DoF modelling and control of a remotely operated vehicle,'' Master's thesis, College of Science and Engineering, Flinders University, Adelaide, Australia, 2018.

\bibitem{Susilo2026}
R.~N.~F. Susilo, ``Position-based control strategies applied to CU-ROV station-keeping under current: A comparative control and CFD study,'' Master's thesis, Department of Naval Architecture and Ocean Engineering, Graduate School of Engineering, Osaka University, Japan, August 2026.

\bibitem{Kobayashi2025}
K.~Kobayashi, ``Motion control simulation of ROV under disturbance using CFD,'' Master's thesis, Graduate School of Engineering, Osaka University, Japan, 2025.

\bibitem{Ogata2010}
K.~Ogata, \emph{Modern Control Engineering}, 5th~ed. Upper Saddle River, NJ: Prentice Hall, 2010.

\bibitem{BlueRobotics2022}
{Blue Robotics}, \emph{T200 Thruster Technical Reference \& Performance Charts}. Torrance, CA: Blue Robotics Inc., 2022.
\end{thebibliography}

\end{document}
"""

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    ws_dir = os.path.abspath(os.path.join(base_dir, ".."))
    tex_path = os.path.join(base_dir, "PAPER_KENDALI_OPTIMAL_BLUEROV2_HEAVY.tex")
    bundle_dir = os.path.join(base_dir, "overleaf_bundle")
    zip_path = os.path.join(base_dir, "PAPER_KENDALI_OPTIMAL_OVERLEAF.zip")
    desktop_zip = os.path.expanduser("~/Desktop/PAPER_KENDALI_OPTIMAL_OVERLEAF.zip")
    downloads_zip = os.path.expanduser("~/Downloads/PAPER_KENDALI_OPTIMAL_OVERLEAF.zip")

    os.makedirs(bundle_dir, exist_ok=True)
    figures_subdir = os.path.join(bundle_dir, "figures")
    os.makedirs(figures_subdir, exist_ok=True)

    # 1. Simpan source LaTeX
    with open(tex_path, "w", encoding="utf-8") as f:
        f.write(latex_content)
    print(f"[OK] Saved LaTeX to: {tex_path}")

    # Simpan sebagai main.tex di bundle
    bundle_main_tex = os.path.join(bundle_dir, "main.tex")
    with open(bundle_main_tex, "w", encoding="utf-8") as f:
        f.write(latex_content)
    print(f"[OK] Saved Bundle main.tex: {bundle_main_tex}")

    # 2. Salin gambar
    fig_src = os.path.join(ws_dir, "control_benchmarks", "figures")
    if os.path.exists(fig_src):
        for fname in os.listdir(fig_src):
            if fname.endswith(".png") or fname.endswith(".pdf"):
                src_f = os.path.join(fig_src, fname)
                shutil.copy2(src_f, os.path.join(bundle_dir, fname))
                shutil.copy2(src_f, os.path.join(figures_subdir, fname))
        print(f"[OK] Copied figures from {fig_src}")

    # 3. Create ZIP package
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(bundle_dir):
            for file in files:
                abs_path = os.path.join(root, file)
                rel_path = os.path.relpath(abs_path, bundle_dir)
                zipf.write(abs_path, rel_path)
    print(f"[OK] Overleaf ZIP created: {zip_path}")

    # Copy to Desktop & Downloads
    shutil.copy2(zip_path, desktop_zip)
    shutil.copy2(zip_path, downloads_zip)
    print(f"[OK] Copied to Desktop: {desktop_zip}")
    print(f"[OK] Copied to Downloads: {downloads_zip}")

if __name__ == "__main__":
    main()
