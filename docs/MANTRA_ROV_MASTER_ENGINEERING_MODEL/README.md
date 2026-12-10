# ROV MANTRA MASTER ENGINEERING MODEL (MEM)
## Arsitektur Pemodelan Dinamika, Hidrodinamika, dan Sistem Kendali 6-DOF
**Proyek:** MANTRA ROV (*Maritime Autonomous & Navigation Tactical Robotic Apparatus*)  
**Platform Acuan Benchmark:** BlueROV2 Heavy (8-Thruster Configuration)  
**Lokasi Misi Target:** Perairan Pesisir Pantai Sadeng, D.I. Yogyakarta, Indonesia  

---

## Struktur 13 Bab Master Engineering Model

Folder ini dirancang dengan prinsip modularitas tinggi: **Setiap bab memiliki dokumen spesifikasi, formula matematis analitis, dan parameter register mandiri**. Struktur persamaan bersifat universal sehingga begitu data CAD/CFD final MANTRA selesai diuji, Anda cukup mengganti nilai di kolom *MANTRA Replacement Parameter* tanpa mengubah kode atau arsitektur kendali.

```
MANTRA_ROV_MASTER_ENGINEERING_MODEL/
│
├── 01_MISSION_AND_SYSTEM_SPECIFICATION/
│   └── 01_MISSION_AND_SYSTEM_SPECIFICATION.md   <-- [SELESAI & AKTIF]
│
├── 02_PHYSICAL_AND_GEOMETRICAL_PARAMETERS/
│   └── 02_PHYSICAL_AND_GEOMETRICAL_PARAMETERS.md <-- [SELESAI & AKTIF]
│
├── 03_COORDINATE_FRAMES_AND_KINEMATICS/
│   └── 03_COORDINATE_FRAMES_AND_KINEMATICS.md   <-- [SELESAI & AKTIF]
│
├── 04_RIGID_BODY_MASS_PROPERTIES/
│   └── 04_RIGID_BODY_MASS_PROPERTIES.md         <-- [SELESAI & AKTIF]
│
├── 05_HYDROSTATIC_MODEL/
│   └── 05_HYDROSTATIC_MODEL.md                  <-- [SELESAI & AKTIF]
│
├── 06_HYDRODYNAMIC_MODEL/
│   └── 06_HYDRODYNAMIC_MODEL.md                 <-- [SELESAI & AKTIF]
│
├── 07_EIGHT_THRUSTER_PROPULSION_MODEL/
│   └── 07_EIGHT_THRUSTER_PROPULSION_MODEL.md    <-- [SELESAI & AKTIF]
│
├── 08_SENSOR_AND_STATE_ESTIMATION_MODEL/
│   └── 08_SENSOR_AND_STATE_ESTIMATION_MODEL.md  <-- [SELESAI & AKTIF]
│
├── 09_ENVIRONMENTAL_DISTURBANCE_MODEL/
│   └── 09_ENVIRONMENTAL_DISTURBANCE_MODEL.md    <-- [SELESAI & AKTIF]
│
├── 10_NONLINEAR_6DOF_DYNAMIC_MODEL/
│   └── 10_NONLINEAR_6DOF_DYNAMIC_MODEL.md       <-- [SELESAI & AKTIF]
│
├── 11_STATE_SPACE_AND_CONTROL_ORIENTED_MODEL/
│   └── 11_STATE_SPACE_AND_CONTROL_ORIENTED_MODEL.md <-- [SELESAI & AKTIF]
│
├── 12_GUIDANCE_CONTROLLER_AND_ALLOCATION/
│   └── 12_GUIDANCE_CONTROLLER_AND_ALLOCATION.md <-- [SELESAI & AKTIF]
│
└── 13_SIMULATION_VERIFICATION_AND_VALIDATION/
    └── 13_SIMULATION_VERIFICATION_AND_VALIDATION.md <-- [SELESAI & AKTIF]
```

---

## Status Modul
* **Seluruh 13 Bab Master Engineering Model:** ✅ **100% LENGKAP & TERVERIFIKASI**
* Siap digunakan sebagai bahan presentasi riset sistem kendali terbaik, laporan komprehensif, dan acuan implementasi kode.
