# MASTER ENGINEERING MODEL: ROV MANTRA
## BAB 08: SENSOR AND STATE ESTIMATION MODEL
**Dokumen Referensi:** MEM-MANTRA-08-SENEST  
**Klasifikasi:** Master Engineering Model / Sensor & Estimator Keadaan (EKF3)  
**Status Validasi:** ArduSub EKF3 & Sensor Suite Workspace MANTRA  
**Tanggal Rilis:** 12 November 2026  

---

## 8.1 Model Sensor Navigasi dan Kovarians Noise

Setiap sensor navigasi dimodelkan dengan karakteristik nilai nyata ($y$), bias perlahan ($b$), dan derau putih Gaussian ($w \sim \mathcal{N}(0, \sigma^2)$):

$$y(t) = x(t) + b(t) + w(t)$$

### 1. Sensor Kedalaman Bar30 (MS5837-30BA):
* Persamaan Hidrostatis Kedalaman: $P = \rho_w g z + P_{atm} \implies z = \frac{P - P_{atm}}{\rho_w g}$
* Kovarians Derau Pengukuran: $R_{bar30} = \sigma_z^2 = (0.005\text{ m})^2 = \mathbf{2.5 \times 10^{-5}\text{ m}^2}$

### 2. Sensor IMU 6-DOF (ICM-20602):
* Akselerometer: $\sigma_a = 0.05\text{ m/s}^2 \implies R_{acc} = \mathbf{2.5 \times 10^{-3}\text{ (m/s}^2)^2}$
* Gyroscope: $\sigma_g = 0.002\text{ rad/s} \implies R_{gyro} = \mathbf{4.0 \times 10^{-6}\text{ (rad/s)}^2}$

---

## 8.2 Arsitektur Extended Kalman Filter 3 (EKF3)

State estimator menggunakan EKF3 bawaan firmware autopilot ArduSub:
1. **Fase Prediksi (Predict Step):** Menggunakan data akselerometer dan gyro IMU dengan frekuensi $100\text{ Hz}$ untuk memprediksi posisi dan orientasi:
   $$\hat{x}_{k|k-1} = f(\hat{x}_{k-1|k-1}, u_{k-1})$$
   $$P_{k|k-1} = F_k P_{k-1|k-1} F_k^T + Q$$
2. **Fase Koreksi (Update Step):** Menggunakan data sensor tekanan Bar30 ($10\text{ Hz}$) dan kompas ($20\text{ Hz}$) untuk mengoreksi drift inersia:
   $$K_k = P_{k|k-1} H_k^T (H_k P_{k|k-1} H_k^T + R)^{-1}$$
   $$\hat{x}_{k|k} = \hat{x}_{k|k-1} + K_k (z_k - h(\hat{x}_{k|k-1}))$$
   $$P_{k|k} = (I - K_k H_k) P_{k|k-1}$$
