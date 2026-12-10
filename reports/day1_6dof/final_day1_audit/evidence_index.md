# MATRIKS KETERTELUSURAN BUKTI TEKNIS (EVIDENCE TRACEABILITY MATRIX)

**Dokumen**: MANTRA-ROV-AUDIT-2026-001-INDEX  
**Subjek**: Pemetaan Sumber Berkas, Baris Kode, Artefak Data Mentah, dan Gambar Validasi Hari 1  

---

| No | Komponen / Klaim Audit | Berkas Sumber Lokal | Nomor Baris / Fungsi | Artefak Bukti Runtime | Catatan Verifikasi |
|:---:|:---|:---|:---|:---|:---|
| 1 | Massa Kering Bodi Kaku ($13.0\text{ kg}$) | `src/bluerov2_gz/models/bluerov2_heavy/model.sdf` | Baris 28 | `test1_baseline.csv` | Tag `<mass>13.0</mass>` pada `base_link` |
| 2 | Posisi Pusat Gravitasi CG ($z_G = 0.011\text{ m}$ FLU) | `src/bluerov2_gz/models/bluerov2_heavy/model.sdf` | Baris 29 | `model.sdf` | Tag `<pose>0 0 0.011 0 0 0</pose>` |
| 3 | Momen Inersia ($I_{xx}=0.26, I_{yy}=0.23, I_{zz}=0.37$) | `src/bluerov2_gz/models/bluerov2_heavy/model.sdf` | Baris 31 | `model.sdf` | Matriks diagonal inersia |
| 4 | Geometri Box Collision Apung | `src/bluerov2_gz/models/bluerov2_heavy/model.sdf` | Baris 38–41 | `model.sdf` | $0.457 \times 0.575 \times 0.051\text{ m}^3$ pada $z = +0.06\text{ m}$ |
| 5 | Densitas Fluida Air ($1000.0\text{ kg/m}^3$) | `src/bluerov2_gz/worlds/bluerov2_heavy_underwater.world` | Baris 38 | `bluerov2_heavy_underwater.world` | `<density>1000.0</density>` pada plugin Buoyancy |
| 6 | Gaya Apung Bersih ($B - W = +3.9376\text{ N}$) | Perhitungan Fisik Archimedes | Derivasi Analitis | `test1_baseline.csv`, `fig1_test1_baseline.png` | Kecepatan terminal naik $+0.1324\text{ m/s}$ |
| 7 | Matriks Added Mass Rotasional ($0.20\text{ kg}\cdot\text{m}^2$) | `src/bluerov2_gz/models/bluerov2_heavy/model.sdf` | Baris 388 | `model.sdf` | `<added_mass>0 0 0 0.2 0.2 0.2</added_mass>` |
| 8 | Koefisien Redaman Linier & Kuadratis 6-DOF | `src/bluerov2_gz/models/bluerov2_heavy/model.sdf` | Baris 389–390 | `model.sdf` | Suku diagonal hambat hidrodinamika |
| 9 | Uji 1: Terminal Velocity Heave ($0.1324\text{ m/s}$) | `reports/day1_6dof/runtime_validation/runtime_data/test1_baseline.csv` | Baris 250–400 | `figures/fig1_test1_baseline.png` | Prediksi teori $0.1359\text{ m/s}$, error $2.58\%$ |
| 10 | Uji 3: Respon Surge Wrench 20N ($u_{ss}=0.5519\text{ m/s}$) | `reports/day1_6dof/runtime_validation/runtime_data/test3_surge_step.csv` | Baris 350–500 | `figures/fig3_test3_surge_step.png` | Error $0.00\%$ terhadap keseimbangan Fossen |
| 11 | Uji 4: Redaman Roll Nonlinear dan Free Decay | `reports/day1_6dof/runtime_validation/runtime_data/test4_roll_decay.csv` | Baris 1–150 | `figures/fig4_test4_roll_decay.png` | $\zeta_{\text{eff}} = 1.30$, overshoot tertekan ke $0.51\%$ |
| 12 | Geometri & Pose 8 Joint Thruster | `src/bluerov2_gz/models/bluerov2_heavy/model.sdf` | Baris 70–380, 400–500 | `thruster_geometry_audit.csv` | Ekstraksi posisi link dan sumbu joint |
| 13 | Matriks Alokasi $T_{6 \times 8}$ dan SVD ($\kappa = 8.47$) | `reports/day1_6dof/final_day1_audit/thruster_allocation_matrix.md` | Bagian 3, 4, 5 | Script `run_thruster_validation.py` | Dekopling analitis horizontal dan vertikal |
| 14 | Pemetaan PWM ArduPilot SITL | `src/bluerov2_gz/models/bluerov2_heavy/model.sdf` | Baris 515–595 | `model.sdf` | $\text{cmd} = 250 \times (\text{norm} - 0.5)$ |
| 15 | Validasi Aktuasi 8 Thruster Runtime | `reports/day1_6dof/final_day1_audit/thruster_runtime_results.csv` | Baris 1–1264 | `figures/fig6_thruster_commands.png`, `fig7_thruster_velocity_responses.png` | Pulsa individual $+5\text{ N}$ terkonfirmasi |
| 16 | Validasi Alokasi Dekopling Multidimensi | `reports/day1_6dof/final_day1_audit/thruster_test_summary.csv` | Baris 9–15 | `figures/fig8_combined_decoupling.png` | Surge $+10\text{ N}$, Sway $+10\text{ N}$, Heave $\pm 10\text{ N}$, Yaw $+1\text{ N}\cdot\text{m}$ |
| 17 | Analisis Sensitivitas Parameter | `reports/day1_6dof/final_day1_audit/parameter_sensitivity_table.csv` | Baris 1–8 | `figures/fig9_parameter_sensitivity.png` | Evaluasi variasi $\pm 20\%$ hidrodinamika |
| 18 | Ringkasan Status Pengujian Hari 1 | `reports/day1_6dof/final_day1_audit/final_test_summary.csv` | Baris 1–9 | `final_day1_validation_report.md` | Rekonsiliasi transparan status LULUS / BERSYARAT |

