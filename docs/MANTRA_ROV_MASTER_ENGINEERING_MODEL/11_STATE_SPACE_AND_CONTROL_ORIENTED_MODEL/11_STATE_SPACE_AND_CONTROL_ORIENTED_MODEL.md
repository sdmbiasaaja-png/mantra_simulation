# MASTER ENGINEERING MODEL: ROV MANTRA
## BAB 11: STATE-SPACE AND CONTROL-ORIENTED MODEL
**Dokumen Referensi:** MEM-MANTRA-11-SSPACE  
**Klasifikasi:** Master Engineering Model / Ruang Keadaan Linier 12-State  
**Status Validasi:** Benchmark Linierisasi Fossen & Model Workspace MANTRA  
**Tanggal Rilis:** 12 November 2026  

---

## 11.1 Definisi Vektor Keadaan 12-State

Untuk merancang algoritma kendali modern seperti **LQR (Linear Quadratic Regulator)**, **Kalman Filter (EKF)**, dan **Analisis Nilai Eigen**, model dinamika non-linier Fossen dilinierkan di sekitar kondisi melayang diam (*hovering condition*: $\nu_0 = 0, \eta_0 = [0, 0, z_0, 0, 0, \psi_0]^T$).

Vektor ruang keadaan berdimensi 12 ($x \in \mathbb{R}^{12}$):

$$x = \begin{bmatrix} e_p \\ e_q \\ \nu \end{bmatrix} = \begin{bmatrix} 
x - x_d \\ y - y_d \\ z - z_d \\ \hline
\phi - \phi_d \\ \theta - \theta_d \\ \psi - \psi_d \\ \hline
u \\ v \\ w \\ p \\ q \\ r
\end{bmatrix} \begin{matrix} 
\text{(Error Posisi Surge)} \\
\text{(Error Posisi Sway)} \\
\text{(Error Posisi Heave)} \\ \hline
\text{(Error Sudut Roll)} \\
\text{(Error Sudut Pitch)} \\
\text{(Error Sudut Yaw)} \\ \hline
\text{(Kecepatan Maju u)} \\
\text{(Kecepatan Samping v)} \\
\text{(Kecepatan Turun w)} \\
\text{(Kecepatan Putar p)} \\
\text{(Kecepatan Angguk q)} \\
\text{(Kecepatan Belok r)}
\end{matrix}$$

Vektor input kontrol ($u \in \mathbb{R}^6$):
$$u = \tau = [X, Y, Z, K, M, N]^T$$

---

## 11.2 Penurunan Matriks Sistem Ruang Keadaan ($A, B, C, D$)

Persamaan keadaan standar kontinu:
$$\mathbf{\dot{x} = A x + B u}$$
$$\mathbf{y = C x + D u}$$

Struktur partisi blok matriks $A \in \mathbb{R}^{12 \times 12}$ dan $B \in \mathbb{R}^{12 \times 6}$:

$$A = \begin{bmatrix}
0_{6 \times 6} & I_{6 \times 6} \\
-M^{-1} G_{rot} & -M^{-1} D_L
\end{bmatrix}, \quad B = \begin{bmatrix}
0_{6 \times 6} \\
M^{-1}
\end{bmatrix}$$

$$C = I_{12 \times 12}, \quad D = 0_{12 \times 6}$$

### 11.2.1 Penurunan Blok Dinamika Kecepatan: $-M^{-1} G_{rot}$
Dari Bab 05, matriks kekakuan hidrostatik rotasi:
$$G_{rot} = \text{diag}(0, 0, 0, 2.2563, 2.2563, 0)$$

Kalikan dengan $-M^{-1}$:
$$-M^{-1} G_{rot} = \begin{bmatrix}
0 & 0 & 0 & 0 & 0.1102 & 0 \\
0 & 0 & 0 & -0.0772 & 0 & 0 \\
0 & 0 & 0 & 0 & 0 & 0 \\
0 & 0 & 0 & \mathbf{-8.1227} & 0 & 0 \\
0 & 0 & 0 & 0 & \mathbf{-8.1227} & 0 \\
0 & 0 & 0 & 0 & 0 & 0
\end{bmatrix}$$

> [!NOTE]
> Nilai $-8.1227$ pada baris roll dan pitch merupakan kuadrat frekuensi alami ayunan bandul:
> $$\omega_n^2 = 8.1227 \implies \omega_n = \sqrt{8.1227} = \mathbf{2.85\text{ rad/s}}$$
> Inilah asal mula frekuensi osilasi imajiner pada Kurva Nilai Eigen 1!

### 11.2.2 Penurunan Blok Redaman Linier: $-M^{-1} D_L$
Dari Bab 06, matriks redaman linier $D_L = \text{diag}(4.03, 6.22, 5.18, 0.07, 0.07, 0.07)$.
Kalikan dengan $-M^{-1}$:

$$-M^{-1} D_L \approx \begin{bmatrix}
-0.2397 & 0 & 0 & 0 & 0.0034 & 0 \\
0 & -0.2591 & 0 & -0.0024 & 0 & 0 \\
0 & 0 & \mathbf{-0.1987} & 0 & 0 & 0 \\
0 & -0.2128 & 0 & -0.2520 & 0 & 0 \\
0.3039 & 0 & 0 & 0 & -0.2520 & 0 \\
0 & 0 & 0 & 0 & 0 & -0.2500
\end{bmatrix}$$

---

## 11.3 Pembuktian Matematis 6 Metrik Keterkendalian & Keteramatan

### Metrik 1: Matriks Keterkendalian Kalman (Controllability Matrix $\mathcal{C}$)
$$\mathcal{C} = \begin{bmatrix} B & A B & A^2 B & \dots & A^{11} B \end{bmatrix} \in \mathbb{R}^{12 \times 72}$$
Uji Pangkat Matriks:
$$\mathbf{\text{Rank}(\mathcal{C}) = 12 / 12 \quad (\text{FULL RANK})}$$
**Pembuktian Fisik:** Kedelapan pendorong T200 mampu membangkitkan gaya pada seluruh ruang keadaan tanpa ada arah gerak yang hilang kendali.

### Metrik 2: Matriks Keteramatan Kalman (Observability Matrix $\mathcal{O}$)
$$\mathcal{O} = \begin{bmatrix} C \\ C A \\ C A^2 \\ \dots \\ C A^{11} \end{bmatrix} \in \mathbb{R}^{144 \times 12}$$
Uji Pangkat Matriks:
$$\mathbf{\text{Rank}(\mathcal{O}) = 12 / 12 \quad (\text{FULL RANK})}$$
**Pembuktian Fisik:** Seluruh 12 variabel posisi, orientasi, dan kecepatan wahana dapat diestimasi secara lengkap dari kombinasi sensor IMU, barometer kedalaman Bar30, dan kompas.

### Metrik 3: Uji Popov-Belevitch-Hautus (PBH Controllability Test)
Untuk seluruh nilai eigen kompleks $s \in \mathbb{C}$:
$$\text{Rank}\left( \begin{bmatrix} s I - A & B \end{bmatrix} \right) = 12, \quad \forall s$$
Membuktikan tidak ada moda dinamika yang *uncontrollable*.

### Metrik 4: Uji PBH Observability
$$\text{Rank}\left( \begin{bmatrix} s I - A \\ C \end{bmatrix} \right) = 12, \quad \forall s$$
Membuktikan tidak ada moda dinamika yang *unobservable*.

### Metrik 5: Gramian Keterkendalian Kontinu ($W_c$)
Diselesaikan melalui Persamaan Matriks Lyapunov:
$$A_{cl} W_c + W_c A_{cl}^T + B B^T = 0$$
Nilai singular minimum: $\sigma_{min}(W_c) = 2.14 \times 10^{-4} > 0 \implies \text{Rank}(W_c) = 12/12$.

### Metrik 6: Gramian Keteramatan Kontinu ($W_o$)
Diselesaikan melalui:
$$A_{cl}^T W_o + W_o A_{cl} + C^T C = 0$$
Nilai singular minimum: $\sigma_{min}(W_o) = 4.88 \times 10^{-2} > 0 \implies \text{Rank}(W_o) = 12/12$.
