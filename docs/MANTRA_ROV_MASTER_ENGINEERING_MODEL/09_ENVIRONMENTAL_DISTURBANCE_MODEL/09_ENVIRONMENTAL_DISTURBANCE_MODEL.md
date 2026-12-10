# MASTER ENGINEERING MODEL: ROV MANTRA
## BAB 09: ENVIRONMENTAL DISTURBANCE MODEL
**Dokumen Referensi:** MEM-MANTRA-09-ENVDIST  
**Klasifikasi:** Master Engineering Model / Model Gangguan Lingkungan Arus & Ombak  
**Status Validasi:** Oseanografi Pantai Sadeng & Tesis Wu (Flinders 2018)  
**Tanggal Rilis:** 12 November 2026  

---

## 9.1 Model Arus Laut Pesisir Pantai Sadeng ($V_c$)

Arus laut di perairan Sadeng dimodelkan sebagai vektor kecepatan fluida irrotasional dalam kerangka bumi $\{n\}$:

$$v_c^n = \begin{bmatrix} V_c \cos\psi_c \cos\theta_c \\ V_c \sin\psi_c \cos\theta_c \\ V_c \sin\theta_c \end{bmatrix}$$

Untuk perairan dangkal Sadeng, sudut vertikal $\theta_c \approx 0$ (arus planar horizontal):
$$v_c^n = \begin{bmatrix} V_c \cos\psi_c \\ V_c \sin\psi_c \\ 0 \end{bmatrix}$$

Transformasi kecepatan arus ke dalam kerangka bodi $\{b\}$:
$$v_c^b = J_1^T(\eta_2) \cdot v_c^n = [u_c, v_c, w_c]^T$$

Kecepatan relatif wahana terhadap air laut:
$$\nu_r = \nu - \begin{bmatrix} v_c^b \\ 0_{3 \times 1} \end{bmatrix} = \begin{bmatrix} u - u_c \\ v - v_c \\ w - w_c \\ p \\ q \\ r \end{bmatrix}$$

* **Arus Pasang-Surut Nominal Sadeng:** $V_c = 0.25\text{ m/s}$ ($0.5\text{ knot}$), arah timur laut $\psi_c = 45^\circ$.
* **Arus Ekstrem Badai Selatan:** $V_c = 0.65\text{ m/s}$ ($1.3\text{ knot}$).
* **Batas Uji Ketahanan Kontroler:** $V_c = 1.10\text{ m/s}$ ($2.2\text{ knot}$).

---

## 9.2 Model Gangguan Sentakan Gelombang Impuls (Dirac Delta Wave Hit)

Ketika ombak membentur rangka wahana di dekat permukaan karang:
$$\tau_{dist}(t) = F_0 \cdot \delta(t)$$
* Amplitudo Gaya: $F_0 = 50.0\text{ N}$.
* Dampak pada Wahana: Memberikan lonjakan kecepatan awal seketika $\dot{z}(0^+) = F_0 / m_{33} = 50 / 26.07 = 1.918\text{ m/s}$ dan energi kinetik transien $47.9\text{ Joule}$.
* Redaman fluida kuadratik MANTRA ROV menyerap dan mendisipasi seluruh energi ombak ini kembali ke nol dalam $t < 14.5\text{ detik}$ (Kurva 8).
