# 🌊 MANTRA ROV (`mantrarov_ws`) — Autonomous Subsea 6-DOF Control, Gazebo Harmonic SITL, MOOS-IvP & Hardened Digital Twin Workspace

[![Ubuntu](https://img.shields.io/badge/Ubuntu-22.04%20LTS-E95420?logo=ubuntu)](https://ubuntu.com/)
[![ROS 2](https://img.shields.io/badge/ROS%202-Humble%20Hawksbill-22314E?logo=ros)](https://docs.ros.org/en/humble/)
[![Gazebo](https://img.shields.io/badge/Gazebo%20Sim-Harmonic-FF6F00?logo=gazebo)](https://gazebosim.org/)
[![ArduSub](https://img.shields.io/badge/ArduSub-SITL%20EKF3%2024--State-10B981)](https://www.ardusub.com/)
[![MOOS-IvP](https://img.shields.io/badge/MOOS--IvP-MIT%20Autonomous%20Helm-DC2626)](https://oceanai.mit.edu/moos-ivp/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python)](https://python.org/)
[![Security](https://img.shields.io/badge/Security%20%26%20Failsafe-Hardened%20%7C%20145%20PyTest%20Passing-059669)](#8-arsitektur-keamanan--failsafe-konektivitas)

Workspace **`mantrarov_ws`** adalah lingkungan rekayasa robotika bawah laut skala penuh (*end-to-end subsea robotics engineering, 6-DOF hydrodynamic control benchmark, Software-in-the-Loop simulation, and Dual Industrial HMI/Digital Twin*) untuk wahana **MANTRA ROV / BlueROV2 Heavy Configuration** (*8-Thruster T200 Vectored Propulsion*).

Dokumen ini menjelaskan **secara utuh dan terstruktur**:
1. Apa saja komponen yang ada di dalam workspace ini dan bagaimana semuanya saling terhubung.
2. **Urutan lengkap seluruh folder dan berkas** beserta fungsinya masing-masing.
3. **Panduan pembangunan workspace dari nol** — mulai dari instalasi awal Linux Ubuntu 22.04 LTS, instalasi ROS 2 Humble, Gazebo Sim Harmonic, ArduSub SITL, MOOS-IvP, perakitan paket `src/`, kompilasi `colcon`, hingga evolusi sistem kendali dan pengamanan (*security hardening*) di titik saat ini.
4. Panduan menjalankan simulasi, kedua dashboard kendali (Web & Desktop 3D), pengujian gangguan arus laut BMKG Pantai Sadeng, dan verifikasi `pytest`.

---

## 📑 Daftar Isi

1. [Gambaran Umum Sistem & Kapabilitas Utama](#1-gambaran-umum-sistem--kapabilitas-utama)
2. [Arsitektur Sistem End-to-End & Peta Konektivitas](#2-arsitektur-sistem-end-to-end--peta-konektivitas)
3. [Urutan & Penjelasan Lengkap Seluruh Folder dan Berkas Workspace](#3-urutan--penjelasan-lengkap-seluruh-folder-dan-berkas-workspace)
4. [Tutorial Lengkap Pembuatan Workspace dari Nol (Ubuntu Linux s/d Titik Ini)](#4-tutorial-lengkap-pembuatan-workspace-dari-nol-ubuntu-linux-sd-titik-ini)
   - [Tahap 4.1 — Persiapan Awal Linux Ubuntu 22.04 LTS](#tahap-41--persiapan-awal-linux-ubuntu-2204-lts)
   - [Tahap 4.2 — Instalasi ROS 2 Humble Hawksbill & Colcon](#tahap-42--instalasi-ros-2-humble-hawksbill--colcon)
   - [Tahap 4.3 — Instalasi Simulator Fisika 3D Gazebo Sim Harmonic](#tahap-43--instalasi-simulator-fisika-3d-gazebo-sim-harmonic)
   - [Tahap 4.4 — Instalasi & Kompilasi Autopilot ArduSub SITL](#tahap-44--instalasi--kompilasi-autopilot-ardusub-sitl)
   - [Tahap 4.5 — Instalasi & Kompilasi MOOS-IvP + Binding Python `pymoos`](#tahap-45--instalasi--kompilasi-moos-ivp--binding-python-pymoos)
   - [Tahap 4.6 — Instalasi Pustaka Python Ilmiah, GUI, OpenGL & GeographicLib](#tahap-46--instalasi-pustaka-python-ilmiah-gui-opengl--geographiclib)
   - [Tahap 4.7 — Perakitan Struktur Workspace `mantrarov_ws` & Kompilasi `colcon`](#tahap-47--perakitan-struktur-workspace-mantrarov_ws--kompilasi-colcon)
   - [Tahap 4.8 — Evolusi Rekayasa Sistem Kendali & Hardening hingga Titik Ini](#tahap-48--evolusi-rekayasa-sistem-kendali--hardening-hingga-titik-ini)
5. [Panduan Menjalankan Simulasi & Dashboard Sehari-hari](#5-panduan-menjalankan-simulasi--dashboard-sehari-hari)
6. [Ringkasan Ilmiah 12 Tahap Pemodelan Fossen & Benchmark Pengendali](#6-ringkasan-ilmiah-12-tahap-pemodelan-fossen--benchmark-pengendali)
7. [Pemetaan Kontrol Gamepad / Joystick 6-DOF](#7-pemetaan-kontrol-gamepad--joystick-6-dof)
8. [Arsitektur Keamanan & Failsafe Konektivitas](#8-arsitektur-keamanan--failsafe-konektivitas)
9. [Rangkaian Pengujian Otomatis (PyTest Quality Gate)](#9-rangkaian-pengujian-otomatis-pytest-quality-gate)
10. [Tabel Parameter Kunci & Referensi Akademik Primer](#10-tabel-parameter-kunci--referensi-akademik-primer)

---

## 1. Gambaran Umum Sistem & Kapabilitas Utama

Workspace ini menggabungkan **dua ranah rekayasa yang saling tervalidasi** dalam satu repositori terpadu:

1. **Framework Pemodelan Matematis & Benchmark Ilmiah (MIL / Python Fossen 6-DOF):**
   * Implementasi model hidrodinamika nonlinier 6-DOF Fossen (2021) dengan parameter fisik terverifikasi BlueROV2 Heavy dari tesis Chu-Jou Wu (Flinders University, 2018) dan spesifikasi pendorong T200 Blue Robotics.
   * Sintaksis desain sistem kendali 12 tahap: kinematika kuaternion/Euler, matriks inersia benda tegar + *added mass* $M = M_{RB} + M_A$, matriks Coriolis *skew-symmetric* $C(\nu)$, redaman linier & kuadratik $D(\nu)$, gaya pemulih hidrostatik $g(\eta)$ ($\Delta B = +1.985\text{ N}$ apung positif), keterkendalian Kalman ($\text{Rank}(\mathcal{C}) = 12/12$), keteramatan sensor ($\text{Rank}(\mathcal{O}_{\text{base}}) = 10/12$), dan alokasi gaya pseudo-invers Moore-Penrose $T^\dagger_{8\times 6}$.
   * Evaluasi komparatif lintas arsitektur kendali (**Cascaded PID**, **Standard LQR**, **18-State LQR-I**, **Sliding Mode Control / SMC**, **Model-Based Nonlinear PID**, dan **Proposed Fossen Feedforward + 18-State LQR-I**) lengkap dengan uji ketahanan stokastik 60-run Monte Carlo di bawah profil arus laut BMKG Pantai Sadeng, Gunungkidul.

2. **Full-Stack Software-in-the-Loop (SIL) & Dual Industrial HMI Console:**
   * **Gazebo Sim Harmonic** (dunia bawah laut Pantai Sadeng sedalam $10\text{ m}$ dengan rintangan 3D Kapal Selam Riset, aktor dinamis Paus Biru, injeksi gaya arus laut `EntityWrench`, dan efek hujan/cuaca).
   * **ArduSub SITL** (fusi sensor EKF3 24-state, loop stabilisasi sikap gyro 400 Hz di mode `STABILIZE`, dan mixer 8 thruster vectored via JSON UDP port `9002`).
   * **ROS 2 Humble + MAVROS + Control Arbiter + ROS2–MOOS Bridge**: Arbitrase keselamatan 4 mode operasi (`MANUAL`, `HOLD` 3D station keeping, `AUTO_PRESISI`, `AUTO_FAST`), *live switching* hukum kendali (`PID` | `LQRI` | `FF_LQRI`), dan penghindaran rintangan 3D (`OVER_PASS`, `UNDER_PASS` / *Dive-Under*, `LATERAL_BYPASS`, serta *3D Artificial Potential Field / APF*).
   * **MOOS-IvP Autonomous Helm**: Pengambilan keputusan multi-objektif `pHelmIvP` (`BHV_Waypoint` kotak survei $24\text{ m} \times 8\text{ m}$, `BHV_AvoidObstacleV24`, `BHV_ConstantDepth`) dan `pObstacleMgr`.
   * **Dua Konsol Operator (HMI)**:
     * **Desktop Industrial Control GUI & 3D Digital Twin** (`dashboard_control.py` / `pid_tuner.py` + `mantra_3d_viewer.py` OpenGL 60 FPS).
     * **Hardened Web Control Console** (`src/rov_control_dashboard/dashboard_server.py` pada `http://127.0.0.1:8080` dengan streaming SSE 20 Hz, osiloskop HTML5 Canvas, peta survei ENU, dan auto-tuner ITAE Bat Algorithm).

---

## 2. Arsitektur Sistem End-to-End & Peta Konektivitas

```mermaid
flowchart TD
    subgraph GZ["1. Simulator Fisika 3D (Gazebo Sim Harmonic)"]
        WORLD["bluerov2_heavy_underwater.world\n(Dasar Laut -10m, Paus Biru, Kapal Selam)"]
        GZPLUG["ardupilot_gazebo Plugin\n(JSON Socket UDP 9002)"]
        CURR["scripts/set_current.py\n(Gaya Arus Laut Sadeng & Cuaca)"]
    end

    subgraph SITL["2. Autopilot Firmware (ArduSub SITL)"]
        EKF["EKF3 24-State Estimator"]
        STAB["400 Hz Attitude Rate Loop & 8x T200 Mixer"]
    end

    subgraph ROS2["3. Middleware Kendali & Keselamatan (ROS 2 Humble — ROS_LOCALHOST_ONLY=1)"]
        MAVROS["MAVROS Node\n(UDP 127.0.0.3:14550)"]
        BASE["orca_base / base_controller\n(/cmd_vel -> /control/autonomous/rc_override)"]
        ARB["control_arbiter.py\n(Watchdog State, 3D Hold PID, RC Sanitizer 1100..1900)"]
        BRIDGE["ros2_moos_bridge.py\n(PID / 18-State LQR-I / Proposed FF+LQR-I + Sway CTE)"]
        OBSMGR["gazebo_world_obstacle_manager.py\n(3D Bounding Box, Dive-Under & 3D APF)"]
        JOY["rov_joystick.py + joy_node\n(/control/manual/rc_override)"]
    end

    subgraph MOOS["4. Otak Misi Otonom (MOOS-IvP — localhost:9000)"]
        MOOSDB[("MOOSDB\nPort 9000")]
        HELM["pHelmIvP + pObstacleMgr\n(bluerov.moos & bluerov.bhv)"]
    end

    subgraph HMI["5. Konsol Kendali & Visualisasi 3D"]
        DESK["Desktop GUI: dashboard_control.py / pid_tuner.py\n+ mantra_3d_viewer.py (OpenGL 60 FPS)"]
        WEB["Web Console: dashboard_server.py\n(http://127.0.0.1:8080 | Session+CSRF+CSP)"]
    end

    WORLD <--> GZPLUG
    CURR --> WORLD
    GZPLUG <-->|"UDP 9002"| STAB
    EKF <--> STAB
    STAB <-->|"MAVLink UDP 14550"| MAVROS
    MAVROS <-->|"/mavros/state, /mavros/local_position/pose,\n/mavros/rc/override, /mavros/cmd/arming"| ARB
    JOY --> ARB
    BASE --> ARB
    BRIDGE -->|"/cmd_vel"| BASE
    OBSMGR <--> BRIDGE
    ARB <-->|"/control/mode, /control/mode_request,\n/control/target_depth"| BRIDGE
    BRIDGE <-->|"pymoos TCP 9000"| MOOSDB
    MOOSDB <--> HELM
    BRIDGE -->|"/rov_control/telemetry (JSON 20 Hz)"| DESK
    BRIDGE -->|"/rov_control/telemetry (JSON 20 Hz)"| WEB
    DESK -->|"/control/mode_request, /control/controller_type,\nSetParameters RPC"| BRIDGE
    WEB -->|"/control/mode_request, /control/controller_type,\nSetParameters RPC"| BRIDGE
    DESK --> ARB
    WEB --> ARB
```

### Peta Port & Antarmuka Komunikasi Lokal

| Komponen | Protokol & Alamat Bind | Arah / Topik Utama | Fungsi |
| :--- | :--- | :--- | :--- |
| **Gazebo ↔ ArduSub SITL** | UDP `127.0.0.1:9002` | `SIM_JSON` Physics Frame | Umpan balik sensor simulasi & perintah PWM 8 thruster |
| **ArduSub ↔ MAVROS** | UDP `127.0.0.3:14550` | MAVLink v2 (`serial0`) | Telemetri FCU, EKF pose, RC override, arming & flight mode |
| **ArduSub ↔ QGroundControl**| UDP `127.0.0.1:14550` | MAVLink v2 (`serial1`) | Koneksi opsional GCS QGroundControl bebas bentrok dengan MAVROS |
| **MOOSDB ↔ Bridge/Helm** | TCP `localhost:9000` | `NAV_*`, `DESIRED_*`, `DEPLOY` | Pertukaran navigasi ENU/kompas & keputusan perilaku `pHelmIvP` |
| **ROS 2 DDS Domain** | Loopback (`ROS_LOCALHOST_ONLY=1`) | `/rov_control/telemetry`, `/cmd_vel`, `/control/*` | Bus pesan internal antar-node ROS 2 terisolasi dari LAN luar |
| **Web Control Dashboard** | HTTP/SSE `127.0.0.1:8080` | `/`, `/api/stream`, `/api/set_*` | Konsol kendali web terproteksi cookie sesi `HttpOnly` + token CSRF |
| **Foxglove Bridge (Opsional)**| WebSocket `127.0.0.1:8765` | `foxglove_monitor.launch.py` | Inspeksi grafik topik ROS 2 lokal (loopback-only secara default) |

---

## 3. Urutan & Penjelasan Lengkap Seluruh Folder dan Berkas Workspace

Seluruh folder di dalam `mantrarov_ws` telah dirapikan mengikuti konvensi penamaan standar (*snake_case*, bebas spasi, dan bebas file sementara di root). Berikut urutan hierarki direktori beserta penjelasan setiap bagiannya:

```text
mantrarov_ws/
├── .github/                              # Konfigurasi workflow repositori GitHub
├── .gitignore                            # Aturan pengabaian artefak kompilasi, paket vendor, log, video, & rahasia
├── mantra_deps.repos                     # Manifest vcstool 4 paket vendor eksternal terkunci pada commit SHA-1 persis
├── requirements.txt                      # Daftar dependensi Python ilmiah, GUI PyQt5/OpenGL, MAVLink, & PyTest
│
├── 1. config/                            # Konfigurasi Parameter Pengendali, Preset & Aset Audio/Ikon UI
│   ├── four_controllers_configurations.json  # Parameter terkalibrasi pengendali (format JSON)
│   ├── four_controllers_configurations.yaml  # Parameter terkalibrasi pengendali (format YAML ROS 2)
│   ├── pid_preset_optimal.json               # Preset gain PID optimal tersimpan untuk GUI
│   ├── alarm_warning.mp3                     # Sumber audio peringatan cuaca ekstrem/gangguan
│   ├── bluerov_alarm.wav                     # Berkas WAV terkonversi untuk pemutaran cepat tanpa latensi
│   └── icons/                                # Ikon tombol spinbox tema gelap & terang pada GUI PyQt5
│
├── 2. control_benchmarks/                # Framework Pemodelan Matematis 6-DOF Fossen & Benchmark Ilmiah
│   ├── fossen_benchmark_plant.py             # Model plant hidrodinamika 6-DOF Fossen (Wu 2018, RK4 solver)
│   ├── bluerov2_heavy_model.py               # Definisi parameter inersia, added mass, drag, & hidrostatik
│   ├── actuator_model.py                     # Dinamika aktuator motor T200 orde-1 (tau = 0.05s, saturasi ±40N)
│   ├── control_allocation.py                 # Matriks konfigurasi thruster 6x8 & pseudo-invers Moore-Penrose
│   ├── current_model.py                      # Model gangguan arus laut 3D & turbulensi perairan Sadeng
│   ├── trajectory_generator.py               # Generator lintasan referensi mulus (Quintic Smoothstep, Heliks, Box)
│   ├── controllers.py                        # Implementasi 4 pengendali dasar (PID, LQR, SMC, MB-PID)
│   ├── controllers_6dof_suite.py             # Suite 6 pengendali lengkap termasuk 18-State LQR-I & Proposed FF+LQR-I
│   ├── benchmark_metrics.py                  # Kalkulator RMSE, ITAE, IAE, ISE, chattering, energi, & saturasi
│   ├── benchmark_runner.py                   # Mesin eksekusi skenario simulasi S0..S9 & Monte Carlo
│   ├── benchmark_logger_csv.py               # Perekam deret waktu CSV presisi tinggi (dt = 0.02s)
│   ├── run_master_audit_benchmark.py         # Skrip utama eksekusi audit komparatif menyeluruh
│   ├── run_complete_10_stability_suite.py    # Pengujian 10 pilar stabilitas (Eigenvalue, Routh-Hurwitz, Lyapunov, Bode)
│   ├── run_phase1_hovering_6controllers.py   # Benchmark Fase 1: Hovering & penolakan gangguan arus
│   ├── run_phase2_maneuver_6controllers.py   # Benchmark Fase 2: Manuver lintasan 3D & belokan tajam
│   ├── run_phase3_sil_and_synthesis.py       # Benchmark Fase 3: Konsistensi MIL vs SIL Gazebo & sintesis Pareto
│   ├── config/                               # Parameter skenario benchmark
│   ├── data/                                 # Dataset CSV hasil simulasi (S1..S9, S1_v2, Monte Carlo 60-run)
│   └── figures/                              # Grafik hasil benchmark & analisis stabilitas resolusi 300 DPI
│
├── 3. docs/                              # Pusat Dokumentasi Rekayasa, Naskah Jurnal, Modul 12 Tahap & Referensi
│   ├── MANTRA_ROV_MASTER_ENGINEERING_MODEL/  # Dokumen arsitektur rekayasa master 12 folder berurutan (01..12)
│   ├── modul_12_tahap/                       # 12 Dokumen PDF per tahap desain sistem kendali + makalah IEEE
│   ├── manuscript_sadeng/                    # Naskah LaTeX jurnal Pantai Sadeng, bundel ZIP Overleaf, & PDF Preview
│   ├── visual_audit/                         # Registrasi aset visual & laporan audit integritas anti-fabrikasi data
│   ├── materi_presentasi/                    # Panduan presentasi, ringkasan tahap 4-7, & catatan Notion
│   ├── referensi_jurnal/                     # Literatur akademik primer (Tesis Wu 2018, Fossen, paper rujukan)
│   ├── catatan/                              # Catatan teknis pengembangan sistem kendali
│   ├── data/ , figures/ , images/            # Aset tabel dan gambar pendukung pembuatan laporan otomatis
│   ├── *.md , *.docx , *.pdf , *.tex         # Laporan penelitian, catatan mingguan, & panduan Git/GitHub
│   └── build_*.py , generate_*.py            # Generator otomatis dokumen laporan PDF, Word DOCX, & slide PPTX
│
├── 4. figures/                           # 11 Gambar Utama Publikasi Jurnal Ilmiah Resmi (300 DPI)
│   └── 01_platform_bluerov2_heavy.png ... 11_monte_carlo_robustness.png
│
├── 5. mantra_urdf/                       # Deskripsi CAD Assembly & URDF/Xacro Rangka Fisik MANTRA ROV
│   └── assembly_description/                 # Berkas URDF, Xacro, launch preview, dan mesh STL komponen
│
├── 6. missions/                          # Konfigurasi Misi Navigasi Otonom MOOS-IvP & Peta Georeferensi
│   ├── bluerov.moos                          # Konfigurasi MOOSDB (port 9000), pHelmIvP, pObstacleMgr, pMarineViewer
│   ├── bluerov.bhv                           # Aturan perilaku otonom: survei kotak 24x8m, obstacle avoidance, depth
│   ├── pantai_sadeng.tif & pantai_sadeng.info# Citra satelit & koordinat datum Pelabuhan Pantai Sadeng (-8.190439, 110.798392)
│   └── exact_user_zoom.png , test_crop.png , stitched_zoom19.png # Tekstur peta dasar laut untuk 3D Viewer
│
├── 7. models/                            # Aset Mesh 3D Solid untuk OpenGL Digital Twin Viewer
│   └── mantra_meshes/base_link.stl           # Mesh biner STL sasis MANTRA ROV yang dirender 60 FPS di GUI
│
├── 8. reports/                           # Arsip Laporan Eksekutif PDF, Audit Validasi 6-DOF, & Slide PPTX
│   ├── day1_6dof/                            # Log audit parameter fisik & validasi runtime 6-DOF tahap awal
│   └── *.pdf , *.pptx                        # Dokumen arsitektur kendali, laporan mingguan, & dek presentasi
│
├── 9. scripts/                           # Skrip Peluncuran Simulasi, Injeksi Gangguan, & Otomasi Setup
│   ├── setup/                                # Otomasi instalasi (`setup_all.sh`, `apply_vendor_overrides.sh`, `vendor_overrides/`)
│   ├── manual_checks/                        # Skrip pemeriksaan interaktif/live stack (`test_complete_system.py`, dll.)
│   ├── archive_experiments/                  # Arsip skrip eksperimen & debugging manual terdahulu
│   ├── run_sim.sh                            # [UTAMA] Peluncur stack penuh: Gazebo Headless + ArduSub + MAVROS + MOOS + Bridge
│   ├── run_sim_no_rviz.sh & run_sim_lite.sh  # Variasi peluncur simulasi dengan GUI Gazebo atau mode hemat CPU
│   ├── run_sim_standalone.sh & launch_all_standalone.sh # Peluncur multi-jendela mandiri (Terminator / GNOME Terminal)
│   ├── run_dashboard.sh                      # [UTAMA] Peluncur Hardened Web Control Console (http://127.0.0.1:8080)
│   ├── run_pid_tuner.sh                      # [UTAMA] Peluncur Desktop Industrial Control GUI & 3D Digital Twin
│   ├── stop_all.sh                           # [UTAMA] Pembersih seluruh proses simulasi/GUI & pembebas port jaringan
│   ├── run_moos.sh & run_bridge.sh           # Peluncur modular MOOS-IvP / Bridge (jika dijalankan terpisah)
│   ├── run_updated_nodes.sh                  # Restart cepat node kendali & GUI desktop dengan log privat di `logs/`
│   ├── run_joystick_monitor.sh & run_qgc.sh  # Peluncur monitor gamepad terminal & aplikasi QGroundControl
│   ├── arm_manual.sh , arm_auv.sh , disarm.sh# Skrip CLI arming dengan pemeriksaan preflight & emergency disarm
│   ├── set_current.py                        # Simulator arus laut Pantai Sadeng & efek cuaca hujan di Gazebo
│   ├── reset_rov.py                          # Teleport/reset instan ROV ke titik awal (0, 0, -3m) & reset survei MOOS
│   ├── fls_mbes_3d_sensor.py                 # Simulasi sensor akustik Forward-Looking Sonar (FLS) & Multibeam (MBES)
│   └── *.py                                  # Utilitas eksperimen SIL, generator dunia Gazebo, & skrip reproduksi figur
│
├── 10. src/                              # Kode Sumber Paket ROS 2 & MOOS (10 Paket Utama Workspace)
│   ├── ardupilot_gazebo/                     # Plugin C++ jembatan fisika Gazebo Harmonic <-> ArduSub SITL (SIM_JSON)
│   ├── bluerov2_gz/                          # Dunia bawah laut SDF (`bluerov2_heavy_underwater.world`) & model 3D Gazebo
│   ├── mavlink/                              # Definisi header protokol komunikasi MAVLink v2
│   ├── mavros/                               # Jembatan resmi MAVLink <-> topik/service ROS 2
│   ├── ros2_shared/                          # Pustaka makro parameter & utilitas bersama C++ ROS 2
│   ├── orb_slam_2_ros/                       # Paket lokalisasi visual stereo ORB-SLAM2 untuk kamera bawah air
│   ├── orca4/                                # Stack kendali tingkat bawah & bringup simulasi BlueROV2:
│   │   ├── orca_msgs/ , orca_shared/ , orca_description/ , orca_nav2/
│   │   ├── orca_base/                        # Konverter `/cmd_vel` -> PWM override & manajemen misi dasar
│   │   ├── orca_bringup/                     # `sim_launch.py`, `bringup.py`, `control_arbiter.py`, `rov_joystick.py`,
│   │   │                                     # `obstacle_avoidance_node.py`, `whale_animator_node.py`, & `sub.parm`
│   │   └── auv_monitoring/                   # Node diagnostik lintasan & `foxglove_monitor.launch.py` (loopback-only)
│   ├── moos_bridge/                          # Jembatan dua arah ROS 2 <-> MOOS-IvP & kendali 6-DOF live:
│   │   ├── launch/moos_bridge.launch.py      # Launch file parameter jembatan ROS 2 - MOOS
│   │   └── moos_bridge/
│   │       ├── ros2_moos_bridge.py           # Inti kendali luar (PID / LQR-I / FF+LQR-I), Sway CTE, & telemetri 20 Hz
│   │       └── gazebo_world_obstacle_manager.py # Persepsi 3D SDF Gazebo, evaluasi Over/Under-Pass, & 3D APF thread-safe
│   ├── moos_apps/pMantraController/          # Aplikasi C++ native MOOS (`CMOOSApp`) referensi kendali adaptif L1 terjadwal
│   └── rov_control_dashboard/                # Konsol HMI Web Industri (`dashboard_server.py` — HTTP + 20 Hz SSE Hardened)
│
├── 11. tests/                            # Rangkaian Pengujian Otomatis PyTest (Unit, Fisika, Kendali, & Keamanan)
│   ├── test_connectivity_and_security.py     # Audit keamanan HTTP/CSRF/CSP/Rate-Limit, failsafe Arbiter, & E2E ROS 2
│   ├── test_live_controller_selector.py      # Verifikasi live switching PID / LQRI / FF_LQRI & self-echo depth guard
│   ├── test_dynamic_3d_obstacle_sync.py      # Verifikasi bounding box 3D Gazebo, Dive-Under, & repulsi 3D APF
│   ├── test_fossen_model.py & test_frames.py # Verifikasi matriks M, C, D, g Fossen & transformasi koordinat ENU/NED
│   ├── test_controllers.py & test_lqr.py     # Verifikasi 6 hukum kendali, keterkendalian Kalman, & solusi Riccati CARE
│   ├── test_thruster_allocation.py           # Verifikasi matriks alokasi 8 thruster T200 & dinamika saturasi
│   ├── test_benchmark_readiness.py           # Verifikasi anti-windup, konsistensi feedforward, & reproduktifitas metrik
│   ├── test_control_suite.py                 # Verifikasi perhitungan CTE, integral ITAE/ISE/IAE, & ekstraksi transien
│   └── test_prompt2g_regression.py , ...     # Uji regresi integritas dataset ilmiah & skenario penghindaran rintangan
│
├── dashboard_control.py                  # [ENTRYPOINT ROOT] Peluncur utama GUI Desktop Industrial Control System
├── pid_tuner.py                          # [ENTRYPOINT ROOT] Mesin GUI PyQt5: PID/LQR-I Tuner, Osiloskop, & Step Test
├── mantra_3d_viewer.py                   # [ENTRYPOINT ROOT] Mesin visualisasi 3D Digital Twin OpenGL 60 FPS
├── monitor_joystick.py                   # [ENTRYPOINT ROOT] Monitor interaktif sumbu & tombol joystick di terminal
├── gazebo_world_obstacle_manager.py      # [ENTRYPOINT ROOT] Re-export kanonik `GazeboWorldObstacleManager`
└── README.md                             # Dokumentasi utama workspace ini
```

> **Catatan Folder Runtime & Vendor Eksternal (Diabaikan Git via `.gitignore`):**
> * Folder hasil kompilasi & runtime (`build/`, `install/`, `log/`, `logs/` berizin `0700`, `eeprom.bin`, `missions/MOOSLog_*/`, `.venv/`) tidak disimpan di Git agar repositori tetap bersih dan portabel lintas mesin.
> * Empat paket vendor pihak ketiga berukuran besar di dalam `src/` (`ardupilot_gazebo`, `orb_slam_2_ros`, `mavros`, `mavlink`) dikelola secara bersih menggunakan [`mantra_deps.repos`](mantra_deps.repos) + [`scripts/setup/apply_vendor_overrides.sh`](scripts/setup/apply_vendor_overrides.sh).

---

### 🚀 Quick Start Rekan Tim Kantor (Clone, Import Vendor, Build & Verifikasi)

Jika Ubuntu 22.04 + ROS 2 Humble + Gazebo Harmonic + ArduSub SITL + MOOS-IvP sudah terpasang (lihat [Bagian 4](#4-tutorial-lengkap-pembuatan-workspace-dari-nol-ubuntu-linux-sd-titik-ini) jika instalasi dari nol), jalankan langkah berikut untuk langsung membangun dan memverifikasi workspace:

```bash
# 1. Clone repositori & masuk ke branch/workspace
git clone https://github.com/sdmbiasaaja-png/mantra_simulation.git ~/Documents/mantrarov_ws
cd ~/Documents/mantrarov_ws

# 2. Instal dependensi Python & vcstool
sudo apt update && sudo apt install -y python3-vcstool python3-rosdep geographiclib-tools
pip3 install --user -r requirements.txt

# 3. Tarik 4 paket vendor eksternal pada commit SHA yang telah dikunci & terapkan patch kompatibilitas Humble
vcs import src < mantra_deps.repos
./scripts/setup/apply_vendor_overrides.sh

# 4. Instal dependensi ROS 2 & kompilasi Colcon
source /opt/ros/humble/setup.bash
export GZ_VERSION=harmonic
rosdep install --from-paths src --ignore-src -r -y --rosdistro humble
MAKEFLAGS="-j$(nproc)" colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=Release

# 5. Verifikasi 145 tes otomatis (Matematika Fossen, 6 Kontroler, 3D Avoidance, & Security)
source install/setup.bash
ROS_LOCALHOST_ONLY=1 python3 -m pytest tests/ -v
```

---

## 4. Tutorial Lengkap Pembuatan Workspace dari Nol (Ubuntu Linux s/d Titik Ini)

Bagian ini mendokumentasikan secara runtut bagaimana membangun seluruh ekosistem **`mantrarov_ws`** mulai dari instalasi bersih **Ubuntu 22.04 LTS (Jammy Jellyfish)** hingga mencapai kondisi siap-simulasi dan terproteksi penuh seperti saat ini.

### Tahap 4.1 — Persiapan Awal Linux Ubuntu 22.04 LTS

1. **Perbarui paket sistem & pastikan *locale* UTF-8 aktif:**
   ```bash
   sudo apt update && sudo apt upgrade -y
   sudo apt install -y locales software-properties-common curl wget gnupg2 lsb-release \
       build-essential cmake git pkg-config python3-dev python3-pip python3-venv \
       joystick jstest-gtk psmisc libasio-dev libtinyxml2-dev
   sudo locale-gen en_US en_US.UTF-8
   sudo update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
   export LANG=en_US.UTF-8
   ```
2. **Konfigurasi kompatibilitas grafis Qt/OpenGL pada sesi Wayland/X11 Ubuntu:**
   Agar aplikasi PyQt5 & OpenGL (`pid_tuner.py`, `mantra_3d_viewer.py`, `rviz2`) selalu merender konteks OpenGL dengan stabil:
   ```bash
   echo 'export QT_QPA_PLATFORM=xcb' >> ~/.bashrc
   ```

---

### Tahap 4.2 — Instalasi ROS 2 Humble Hawksbill & Colcon

1. **Tambahkan repositori resmi ROS 2:**
   ```bash
   sudo add-apt-repository universe -y
   sudo curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
       -o /usr/share/keyrings/ros-archive-keyring.gpg
   echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] \
   http://packages.ros.org/ros2/ubuntu $(. /etc/os-release && echo $UBUNTU_CODENAME) main" | \
       sudo tee /etc/apt/sources.list.d/ros2.list > /dev/null
   ```
2. **Instal ROS 2 Humble Desktop, Nav2, Joy, & perkakas build `colcon`:**
   ```bash
   sudo apt update
   sudo apt install -y ros-humble-desktop ros-humble-navigation2 ros-humble-nav2-bringup \
       ros-humble-joy ros-humble-tf2-tools ros-humble-robot-state-publisher \
       ros-humble-foxglove-bridge python3-colcon-common-extensions python3-rosdep \
       geographiclib-tools libgeographic-dev
   ```
3. **Inisialisasi `rosdep`:**
   ```bash
   sudo rosdep init || true
   rosdep update
   ```

---

### Tahap 4.3 — Instalasi Simulator Fisika 3D Gazebo Sim Harmonic

Workspace ini menggunakan **Gazebo Sim Harmonic** (`GZ_VERSION=harmonic`) untuk simulasi hidrodinamika, gaya apung, aktuator thruster, sonar, dan aktor bawah laut.

```bash
sudo wget https://packages.osrfoundation.org/gazebo.gpg \
    -O /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] \
http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" | \
    sudo tee /etc/apt/sources.list.d/gazebo-stable.list > /dev/null

sudo apt update
sudo apt install -y gz-harmonic ros-humble-ros-gzharmonic
```
*(Catatan: paket `ros-humble-ros-gzharmonic` menyediakan `ros_gz_bridge` dan `ros_gz_image` yang dikompilasi khusus untuk Gazebo Harmonic).*

---

### Tahap 4.4 — Instalasi & Kompilasi Autopilot ArduSub SITL

Autopilot **ArduSub** dijalankan dalam mode *Software-in-the-Loop* (`ardusub -M JSON`) yang berkomunikasi dengan plugin Gazebo pada port UDP `9002` dan MAVROS pada `127.0.0.3:14550`.

```bash
mkdir -p ~/ardupilot && cd ~/ardupilot
git clone --recurse-submodules https://github.com/ArduPilot/ardupilot.git
cd ardupilot
Tools/environment_install/install-prereqs-ubuntu.sh -y
. ~/.profile

# Kompilasi target ArduSub SITL
./waf configure --board sitl
./waf sub
```
Binary hasil kompilasi berada di `~/ardupilot/ardupilot/build/sitl/bin/ardusub` (otomatis dideteksi oleh `scripts/run_sim.sh` melalui variabel `ARDUPILOT_HOME`).

---

### Tahap 4.5 — Instalasi & Kompilasi MOOS-IvP + Binding Python `pymoos`

**MOOS-IvP** bertindak sebagai otak navigasi otonom (`MOOSDB`, `pHelmIvP`, `pObstacleMgr`, `pMarineViewer`), sedangkan **`pymoos`** memungkinkan node ROS 2 `ros2_moos_bridge` berkomunikasi langsung secara asinkron dengan `MOOSDB` melalui TCP port `9000`.

1. **Instal dependensi & kompilasi MOOS-IvP di `~/moos-ivp`:**
   ```bash
   sudo apt install -y subversion libfltk1.3-dev freeglut3-dev libpng-dev libjpeg-dev \
       libxft-dev libxinerama-dev libtiff5-dev
   cd ~
   svn co https://oceanai.mit.edu/svn/moos-ivp-aro/releases/moos-ivp-22.8 moos-ivp
   cd ~/moos-ivp
   ./build-moos.sh
   ./build-ivp.sh
   ```
2. **Kompilasi & pasang `python-moos` (`pymoos`) untuk Python 3.10:**
   ```bash
   sudo apt install -y pybind11-dev
   cd ~
   git clone https://github.com/MOOS-IvP/python-moos.git
   cd python-moos && mkdir build && cd build
   cmake .. -DPYTHON_EXECUTABLE=$(which python3)
   make -j$(nproc)
   pip3 install --user .
   python3 -c "import pymoos; print('pymoos OK')"
   ```

---

### Tahap 4.6 — Instalasi Pustaka Python Ilmiah, GUI, OpenGL & GeographicLib

1. **Instal pustaka Python untuk kendali 6-DOF, GUI PyQt5, OpenGL 3D Viewer, & pengujian:**
   ```bash
   sudo apt install -y python3-pyqt5 python3-pyqt5.qtopengl python3-opengl \
       python3-numpy python3-scipy python3-matplotlib python3-pytest python3-yaml
   pip3 install --user -r requirements.txt
   ```
2. **Pasang dataset geoid, gravitasi, & magnetik GeographicLib (wajib untuk MAVROS EKF):**
   ```bash
   sudo geographiclib-get-geoids egm96-5
   sudo geographiclib-get-gravity egm96
   sudo geographiclib-get-magnetic emm2015
   ```

---

### Tahap 4.7 — Perakitan Struktur Workspace `mantrarov_ws` & Kompilasi `colcon`

Setelah seluruh fondasi sistem siap, workspace `mantrarov_ws` dirakit dengan struktur paket berikut di dalam `~/Documents/mantrarov_ws/src/`:

1. **Paket Jembatan Fisika & Dunia Simulasi:**
   * `ardupilot_gazebo`: dikompilasi terhadap Gazebo Harmonic (`GZ_VERSION=harmonic`) untuk menghasilkan `libArduPilotPlugin.so`.
   * `bluerov2_gz`: memuat model SDF 8-thruster `bluerov2_heavy`, dunia `bluerov2_heavy_underwater.world`, serta model rintangan `giant_blue_whale`, `research_submarine`, dan `sand_heightmap`.
2. **Paket Komunikasi Autopilot & Lokalisasi:**
   * `mavlink` & `mavros`: komunikasi MAVLink v2 dengan ArduSub SITL menggunakan profil `sim_mavros_params.yaml` (`udp://127.0.0.3:14550@`).
   * `ros2_shared` & `orb_slam_2_ros`: pustaka bersama parameter ROS 2 dan node SLAM stereo.
3. **Paket Kendali Wahana, Arbitrase, & Jembatan Otonom:**
   * `orca4` (`orca_msgs`, `orca_shared`, `orca_description`, `orca_base`, `orca_nav2`, `orca_bringup`, `auv_monitoring`): berisi `sim_launch.py`, `control_arbiter.py`, `rov_joystick.py`, `obstacle_avoidance_node.py`, dan `whale_animator_node.py`.
   * `moos_bridge`: paket Python ROS 2 berisi `ros2_moos_bridge.py` dan `gazebo_world_obstacle_manager.py`.
   * `moos_apps/pMantraController`: modul C++ aplikasi MOOS mandiri.
   * `rov_control_dashboard`: server konsol kendali web (`dashboard_server.py`).

**Perintah import paket vendor terkunci (`mantra_deps.repos`), instalasi dependensi, & kompilasi penuh workspace:**
```bash
cd ~/Documents/mantrarov_ws
source /opt/ros/humble/setup.bash
export GZ_VERSION=harmonic

# 1. Import 4 paket vendor eksternal (ardupilot_gazebo, orb_slam_2_ros, mavros, mavlink)
#    pada commit SHA-1 persis & terapkan 4 override kompatibilitas ROS 2 Humble / Gazebo Harmonic
sudo apt install -y python3-vcstool
vcs import src < mantra_deps.repos
./scripts/setup/apply_vendor_overrides.sh

# 2. Instal seluruh dependensi paket ROS 2 di dalam src/
rosdep install --from-paths src --ignore-src -r -y --rosdistro humble

# 3. Kompilasi seluruh workspace dengan symlink-install
MAKEFLAGS="-j$(nproc)" colcon build --symlink-install \
    --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
```
*(Atau gunakan skrip otomasi satu langkah yang tersedia di [`scripts/setup/setup_all.sh`](scripts/setup/setup_all.sh) dan [`scripts/setup/fix_and_build.sh`](scripts/setup/fix_and_build.sh)).*

---

### Tahap 4.8 — Evolusi Rekayasa Sistem Kendali & Hardening hingga Titik Ini

Di atas fondasi kompilasi ROS 2–Gazebo–ArduSub–MOOS di atas, workspace ini telah dikembangkan melalui 5 tahapan rekayasa lanjutan hingga mencapai kondisi saat ini:

1. **Sintesis Model 12-Tahap Fossen & Benchmark 6 Pengendali (`control_benchmarks/`):**
   Penurunan model penuh 6-DOF BlueROV2 Heavy, audit keterkendalian/keteramatan, alokasi gaya 8 thruster T200, serta validasi `Proposed FF + 18-State LQR-I` dan `Model-Based PID` melawan gangguan arus Pantai Sadeng.
2. **Integrasi Live Multi-Controller di ROS 2–MOOS Bridge (`ros2_moos_bridge.py`):**
   Penyatuan model Fossen langsung ke loop kendali Gazebo sehingga operator dapat mengganti hukum kendali secara *live* (`PID` ↔ `LQRI` ↔ `FF_LQRI`) tanpa menghentikan misi.
3. **Persepsi Spasial 3D & Manuver *Dive-Under* (`gazebo_world_obstacle_manager.py`):**
   Pembacaan langsung geometri SDF dunia Gazebo secara *thread-safe* untuk memilih manuver `OVER_PASS`, `UNDER_PASS` (menyelam di bawah rintangan dengan batas aman dasar laut), atau `LATERAL_BYPASS` lengkap dengan *3D Artificial Potential Field (APF)*.
4. **Pembangunan Dual Industrial HMI & 3D Digital Twin (`pid_tuner.py`, `mantra_3d_viewer.py`, `dashboard_server.py`):**
   Penyediaan konsol desktop PyQt5 berakselerasi OpenGL 60 FPS sekaligus konsol web ringan 20 Hz SSE bebas ketergantungan CDN eksternal.
5. **Audit Keamanan Berlapis, Failsafe Kendali, & Sanitasi Workspace:**
   * Isolasi trafik ROS 2 DDS ke loopback (`ROS_LOCALHOST_ONLY=1`) pada seluruh skrip peluncur.
   * Hardening `dashboard_server.py` (bind default `127.0.0.1`, fail-closed remote token, cookie sesi `HttpOnly; SameSite=Strict`, header `X-Mantra-CSRF`, validasi `Origin`/`Host`, strict CSP bebas `unsafe-inline` script & bebas `innerHTML`, anti-brute-force rate limit `429`, pembersihan token URL `303`, deteksi telemetri *stale*, dan status `503` jujur saat service ROS belum siap).
   * Hardening `control_arbiter.py` (watchdog heartbeat `/mavros/state` `2.5s`, sanitasi PWM `[1100, 1900]`, dan penolakan input `NaN`/`Inf`).
   * Pemindahan state runtime & log dari `/tmp` publik ke direktori privat milik user (`0700` / `0600`), reaper proses asinkron anti-zombie (`<defunct>`), serta pembersihan penuh struktur direktori dan symlink workspace.

---

## 5. Panduan Menjalankan Simulasi & Dashboard Sehari-hari

### 5.1 Menjalankan Simulasi Lengkap + Dashboard (Prosedur Standar)

**Langkah 1 — Pastikan proses & port sesi sebelumnya bersih:**
```bash
cd ~/Documents/mantrarov_ws
./scripts/stop_all.sh
```

**Langkah 2 — Jalankan Stack Simulasi Utama (Terminal 1):**
```bash
cd ~/Documents/mantrarov_ws
./scripts/run_sim.sh
```
*(Menjalankan Gazebo Harmonic mode headless ringan, ArduSub SITL, MAVROS, `base_controller`, `control_arbiter`, `MOOSDB`, `pHelmIvP`, `pObstacleMgr`, dan `ros2_moos_bridge`. Jika ingin menampilkan jendela 3D Gazebo bawaan, gunakan `./scripts/run_sim_no_rviz.sh`).*

**Langkah 3 — Verifikasi cepat konektivitas backend (Opsional, Terminal 2):**
```bash
source /opt/ros/humble/setup.bash
source ~/Documents/mantrarov_ws/install/setup.bash
ros2 node list | grep -E "ros2_moos_bridge|control_arbiter|mavros"
ros2 topic hz /rov_control/telemetry
```

**Langkah 4 — Buka Konsol Kendali Pilihan Anda (Terminal 2):**
* **Opsi A — Desktop Industrial Control GUI + 3D OpenGL Digital Twin:**
  ```bash
  cd ~/Documents/mantrarov_ws
  ./scripts/run_pid_tuner.sh
  ```
* **Opsi B — Hardened Web Control Console (`http://127.0.0.1:8080`):**
  ```bash
  cd ~/Documents/mantrarov_ws
  ./scripts/run_dashboard.sh
  ```
  Lalu buka `http://127.0.0.1:8080` di browser lokal.

**Langkah 5 — Mengoperasikan Wahana dengan Aman:**
1. Pastikan indikator telemetri berstatus **`TELEMETRY LIVE`** / **`STREAM: 20 Hz LIVE`**.
2. Pilih arsitektur kendali (`PID`, `LQRI`, atau `FF_LQRI`).
3. Tekan **ARM** hingga status FCU berubah dari `SAFE` menjadi `ARMED`.
4. Pilih mode operasi:
   * **`HOLD` (Station Keep 3D):** Mengunci posisi $(X, Y, Z, \psi)$ di titik saat ini.
   * **`AUTO_PRESISI` / `AUTO_FAST`:** Menjalankan misi survei otonom kotak $24\text{ m} \times 8\text{ m}$ beserta penghindaran rintangan otomatis.
   * **`MANUAL`:** Kendali penuh pilot melalui joystick/gamepad.
5. Untuk berhenti kapan saja: klik **MANUAL** atau **DISARM**, lalu jalankan `./scripts/stop_all.sh`.

### 5.2 Menginjeksi Gangguan Arus Laut BMKG Pantai Sadeng & Reset Posisi

Saat simulasi berjalan, Anda dapat menguji ketahanan kendali terhadap arus laut dari GUI atau langsung lewat terminal:
```bash
cd ~/Documents/mantrarov_ws

# Arus Pantai Sadeng Normal (0.60 kt W-SW | Fx=2.0N, Fy=6.0N)
python3 scripts/set_current.py --sadeng-normal

# Arus Pantai Sadeng Berangin (0.80 kt W-SW | Fx=5.0N, Fy=13.0N)
python3 scripts/set_current.py --sadeng-berangin

# Arus Pantai Sadeng Badai & Hujan Lebat (1.30 kt W-SW | Fx=9.0N, Fy=22.0N + Rain FX)
python3 scripts/set_current.py --sadeng-hujan

# Matikan seluruh gangguan arus & cuaca
python3 scripts/set_current.py --stop

# Reset instan posisi ROV ke titik spawn (0, 0, -3m) & bersihkan rute survei
python3 scripts/reset_rov.py
```

### 5.3 Menjalankan Simulasi Benchmark Matematis Offline (Tanpa Gazebo)

Untuk mereproduksi dataset CSV dan grafik analisis ilmiah 300 DPI secara mandiri:
```bash
cd ~/Documents/mantrarov_ws
python3 control_benchmarks/run_master_audit_benchmark.py
python3 scripts/run_sadeng_master_simulation.py
```

---

## 6. Ringkasan Ilmiah 12 Tahap Pemodelan Fossen & Benchmark Pengendali

Seluruh dokumentasi penurunan rumus per tahap tersimpan rapi di [`docs/MANTRA_ROV_MASTER_ENGINEERING_MODEL/`](docs/MANTRA_ROV_MASTER_ENGINEERING_MODEL) dan [`docs/modul_12_tahap/`](docs/modul_12_tahap), serta naskah publikasi jurnal siap-Overleaf di [`docs/manuscript_sadeng/`](docs/manuscript_sadeng).

| Tahap | Fokus Rekayasa | Temuan & Spesifikasi Kunci |
| :---: | :--- | :--- |
| **01** | Mission & Trajectory | Trajektori survei bawah laut & profil referensi *Quintic Smoothstep* bebas hentakan percepatan. |
| **02** | Physical & Geometry | Massa $m = 11.50\text{ kg}$, berat $W = 112.815\text{ N}$, apung $B = 114.80\text{ N}$ ($\Delta B = +1.985\text{ N}$), $z_G = +0.02\text{ m}$. |
| **03** | 6-DOF Kinematics | Transformasi kerangka NED/ENU $\leftrightarrow$ Body dan integrasi sikap bebas singularitas. |
| **04** | Hydrostatics & Drag | Matriks *added mass* $M_A$ & redaman nonlinier $D(\nu) = D_{\text{lin}} + D_{\text{quad}}(\nu)$ terkalibrasi Wu (2018). |
| **05** | Propulsion T200 | 8 thruster T200 (4 horizontal vectored $45^\circ$, 4 vertikal), lag orde-1 $\tau_m = 0.05\text{ s}$ ($f_c \approx 3.18\text{ Hz}$), batas $\pm 40\text{ N}$. |
| **06** | Sensor Observability | $\text{Rank}(\mathcal{O}_{\text{base}}) = 10/12$ pada IMU+Bar30+Kompas; membuktikan kebutuhan DVL/USBL untuk $(x, y)$. |
| **07** | Nonlinear Dynamics | Persamaan gerak penuh $M\dot{\nu} + C(\nu)\nu + D(\nu_r)\nu_r + g(\eta) = \tau$ di bawah kecepatan relatif arus $\nu_r$. |
| **08** | State-Space & Kalman | Linearisasi $12\times 12$ memenuhi keterkendalian penuh $\text{Rank}(\mathcal{C}) = 12/12$ & uji PBH. |
| **09** | Guidance & Avoidance | *Stop-and-Pivot* / *Corner Braking*, MOOS-IvP `BHV_AvoidObstacleV24`, *3D Dive-Under*, dan *3D APF*. |
| **10** | Controller Synthesis | Cascaded PID, LQR, **18-State LQR-I**, SMC, Model-Based PID, dan **Proposed Fossen FF + 18-State LQR-I**. |
| **11** | Control Allocation | Pseudo-invers $T^\dagger = T^T(TT^T)^{-1}$ ($\text{Rank}(T_{6\times 8}) = 6$) + *Dynamic Headroom Mixer* anti-saturasi. |
| **12** | Validation & Monte Carlo | Validasi konsistensi MIL–SIL Gazebo, uji 60-run Monte Carlo, & 11 gambar publikasi di [`figures/`](figures). |

---

## 7. Pemetaan Kontrol Gamepad / Joystick 6-DOF

Mendukung kontroler USB standar (DualShock 4, DualSense, Xbox, Logitech F310) melalui `joy_node` + [`rov_joystick.py`](src/orca4/orca_bringup/scripts/rov_joystick.py):

| Fungsi / Sumbu Gerak | Input Fisik Gamepad | Perilaku Sistem |
| :--- | :--- | :--- |
| **Surge (Maju / Mundur)** | Left Stick Vertikal (`Axis 1`) | Dorongan longitudinal bodi ($\pm X$) |
| **Sway (Geser Kiri / Kanan)** | Left Stick Horizontal (`Axis 0`) | Dorongan lateral holonomik ($\pm Y$) |
| **Yaw (Putar Haluan)** | Right Stick Horizontal (`Axis 3`) | Laju putar haluan kompas |
| **Heave (Naik / Selam)** | Right Stick Vertikal (`Axis 4`) | Laju vertikal kedalaman ($\pm Z$) |
| **Roll & Pitch Trim** | `L1 / R1` & Trigger `L2 / R2` | Trim kemiringan roll & pitch bertahap |
| **ARM / DISARM** | `Options` (atau D-Pad Up) / `Share` (atau D-Pad Down) | Menyalakan / mematikan darurat seluruh pendorong |
| **Mode `AUTO_PRESISI`** | Tombol Silang (`Cross / X`) | Misi survei otonom presisi + obstacle avoidance |
| **Mode `AUTO_FAST`** | Tombol Lingkaran (`Circle / O`) | Misi survei otonom cepat + obstacle avoidance |
| **Mode `HOLD` (3D Keep)** | Tombol Segitiga (`Triangle`) | Kunci stasioner 6-DOF (geser stik untuk slew setpoint halus) |
| **Mode `MANUAL`** | Tombol Kotak (`Square`) | Ambil alih kendali manual penuh seketika |
| **Toggle Obstacle Avoidance** | D-Pad Kanan (`ON`) / D-Pad Kiri (`OFF`) | Mengaktifkan/menonaktifkan penghindaran rintangan |

---

## 8. Arsitektur Keamanan & Failsafe Konektivitas

Seluruh jalur komunikasi kendali dan dashboard telah diperkeras (*hardened*) dengan mekanisme berikut:

1. **Isolasi Jaringan Lokal Default:**
   * Seluruh skrip peluncur mengekspor `ROS_LOCALHOST_ONLY=1` sehingga topik/service DDS ROS 2 tidak terekspos ke jaringan Wi-Fi/LAN luar.
   * Web Dashboard ([`dashboard_server.py`](src/rov_control_dashboard/dashboard_server.py)) dan Foxglove Monitor ([`foxglove_monitor.launch.py`](src/orca4/auv_monitoring/launch/foxglove_monitor.launch.py)) secara default hanya mendengarkan pada `127.0.0.1`.
   * Jika `MANTRA_DASHBOARD_HOST` diarahkan ke jaringan luar, server menolak berjalan (*fail-closed*) kecuali `MANTRA_DASHBOARD_TOKEN` ($\ge 24$ karakter) dikonfigurasi.
2. **Proteksi Web HMI Setara Standar Industri:**
   * Autentikasi cookie sesi `HttpOnly; SameSite=Strict` + header wajib `X-Mantra-CSRF` (`hmac.compare_digest`), validasi ketat header `Host`, `Origin`, `Referer`, dan `Sec-Fetch-Site`.
   * Pembersihan otomatis parameter `?token=` dari URL melalui redirect `303 See Other` dan pembatas *anti-brute-force* (`429 Too Many Requests` setelah 10 kegagalan/menit per IP).
   * Header `Content-Security-Policy` ketat (`script-src 'self'` tanpa inline script), DOM rendering berbasis `textContent` (bebas XSS / nol `innerHTML`), penyembunyian banner versi server, batas ukuran payload `8 KB` (`413`), batas klien SSE simultan (`16`), serta pengembalian error `503`/`502` jujur bila service ROS/FCU tidak siap.
3. **Failsafe Berlapis pada Arbiter & Bridge Kendali:**
   * **MAVROS State Watchdog (`2.5s`)** & **Command Input Timeout (`0.5s`)** di [`control_arbiter.py`](src/orca4/orca_bringup/scripts/control_arbiter.py): otomatis menetralkan seluruh channel RC (`1500`) dan melepas mode otonom/hold apabila koneksi FCU atau pengirim perintah terputus.
   * **Sanitasi `NaN`/`Inf` & Batas Fisik**: seluruh callback ROS 2, mail MOOSDB, input sumbu joystick, dan layanan `SetParameters` menolak nilai non-finite maupun di luar amplop fisik aman (PWM dikunci `[1100, 1900]`, kedalaman target dikunci `[0.25m, 8.50m]`).
   * **Keamanan File Runtime & Proses OS**: state arus laut disimpan atomik dengan izin `0600` di dalam direktori privat user `${XDG_RUNTIME_DIR:-~/.cache}/mantrarov` (`0700`, dibaca dengan `O_NOFOLLOW` + verifikasi UID), parser XML dunia Gazebo menolak deklarasi `<!DOCTYPE`/`<!ENTITY`, dan seluruh proses anak GUI dipanggil dengan `shell=False` beserta *daemon reaper* bebas zombie PID.

---

## 9. Rangkaian Pengujian Otomatis (PyTest Quality Gate)

Untuk memverifikasi seluruh persamaan fisika Fossen, 6 arsitektur pengendali, penghindaran rintangan 3D, konektivitas *end-to-end* ROS 2, dan keamanan Web Dashboard (total **145 kasus uji otomatis** di `tests/`):

```bash
cd ~/Documents/mantrarov_ws
source /opt/ros/humble/setup.bash
source ~/Documents/mantrarov_ws/install/setup.bash

ROS_LOCALHOST_ONLY=1 python3 -m pytest tests/ -v
```

---

## 10. Tabel Parameter Kunci & Referensi Akademik Primer

### Parameter Kunci Sistem

| Parameter | Lokasi Berkas | Nilai Default | Keterangan |
| :--- | :--- | :---: | :--- |
| `m` / `W` / `B` | `control_benchmarks/fossen_benchmark_plant.py` | `11.50 kg` / `112.815 N` / `114.80 N` | Massa & gaya apung positif bersih $+1.985\text{ N}$ |
| `max_thrust` / `tau_m` | `control_benchmarks/actuator_model.py` | `±40.0 N` / `0.05 s` | Batas gaya kontinu & konstanta waktu motor T200 |
| `controller_type` | `src/moos_bridge/moos_bridge/ros2_moos_bridge.py` | `'PID'` (`PID` \| `LQRI` \| `FF_LQRI`) | Arsitektur kendali aktif yang dapat diganti *live* |
| `kp_yaw` / `ki_yaw` / `kd_yaw` | `src/moos_bridge/moos_bridge/ros2_moos_bridge.py` | `0.95` / `0.05` / `0.55` | Gain kendali haluan luar (outer-loop heading) |
| `kp_yaw` / `kd_yaw` (Hold) | `src/orca4/orca_bringup/scripts/control_arbiter.py` | `450.0` / `180.0` | Kekakuan haluan station-keeping 3D melawan arus Sadeng |
| `input_timeout` / `state_timeout` | `src/orca4/orca_bringup/scripts/control_arbiter.py` | `0.5 s` / `2.5 s` | Batas waktu *failsafe* netral RC & heartbeat MAVROS |
| `d_safe` / `d_crit` (3D APF) | `src/moos_bridge/moos_bridge/gazebo_world_obstacle_manager.py` | `2.20 m` / `0.80 m` | Radius medan potensial tolak 3D anti-tabrakan |

### Referensi Akademik Primer

1. **Fossen, T. I. (2021)**. *Handbook of Marine Craft Hydrodynamics and Motion Control* (2nd ed.). John Wiley & Sons.
2. **Wu, C.-J. (2018)**. *6-DoF Modelling and Control of a Remotely Operated Vehicle*. Master's Thesis, Flinders University, Adelaide, Australia.
3. **Blue Robotics Inc. (2022)**. *BlueROV2 Heavy Configuration & T200 Thruster Technical Specifications*.
4. **Benjamin, M. R., Schmidt, H., Newman, P. M., & Leonard, J. J. (2010)**. *Nested Autonomy for Unmanned Marine Vehicles with MOOS-IvP*. Journal of Field Robotics, 27(6), 834–875.
5. **BMKG Stasiun Meteorologi Maritim Yogyakarta**. *Karakteristik Arus dan Gelombang Perairan Pelabuhan Perikanan Pantai (PPP) Sadeng, Gunungkidul*.

---
**Tim Pengembang MANTRA ROV** — *Autonomous Underwater Vehicle & Subsea Control Engineering Project*.
