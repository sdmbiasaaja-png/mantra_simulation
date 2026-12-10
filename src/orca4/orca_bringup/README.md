# Panduan MOOS-IvP dan Autonomous Waypoint

Panduan ini untuk simulasi BlueROV2 Heavy di workspace ini. Misi autonomous dapat meng-arm ArduSub dan langsung menggerakkan kendaraan. Jangan jalankan tahap aktivasi sebelum semua pemeriksaan prasyarat lulus.

Untuk arsitektur sistem, commissioning joystick, dan catatan diagnostik workspace, lihat [README utama](../../../README.md). File MOOS aktif adalah `missions/bluerov.moos` dan `missions/bluerov.bhv` di root workspace, bukan folder `orca_bringup/missions`.

## Arsitektur Kendali

```mermaid
flowchart LR
	J[Joystick] -->|/joy| RJ[rov_joystick]
	RJ -->|/control/manual/rc_override| A[control_arbiter]
	H[pHelmIvP] <--> D[MOOSDB]
	B[ros2_moos_bridge] <--> D
	B -->|/cmd_vel| BC[base_controller]
	BC -->|/control/autonomous/rc_override| A
	A -->|/mavros/rc/override| M[MAVROS]
	M <--> S[ArduSub SITL]
	S <-->|JSON sensor and servo packets| G[Gazebo plugin]
	G --> V[BlueROV2 Heavy]
```

Saat mode arbiter berubah ke `AUTONOMOUS`, bridge menyetel `DEPLOY=true` di MOOSDB. `pHelmIvP` menghitung heading, speed, dan depth yang diinginkan; bridge mengubah keputusan itu menjadi `/cmd_vel`; `base_controller` mengubahnya menjadi RC override autonomous. Arbiter kemudian mengirim stream terpilih ke MAVROS.

## 1. Pastikan Satu Stack

Jika joystick Anda sudah berjalan, jangan jalankan `run_sim.sh` kedua kali. Periksa terminal yang memulai simulasi dan proses yang ada:

```bash
pgrep -af '[r]os2 launch orca_bringup sim_launch.py'
pgrep -af '[g]z sim|[a]rdusub|[p]Antler|[p]HelmIvP|[r]os2_moos_bridge'
```

Jika satu stack sudah aktif, lanjutkan ke pemeriksaan di bawah. Jika stack yang aktif diluncurkan dengan `moos:=False`, MOOS tidak bisa ditambahkan ke proses launch yang sedang hidup. Pastikan kendaraan disarmed, hentikan hanya dari terminal pemiliknya dengan `Ctrl+C`, lalu start satu kali dengan perintah pada bagian berikut. Jangan menjalankan `run_moos.sh` atau `run_bridge.sh` bersamaan dengan launch terintegrasi.

## 2. Jalankan MOOS Bersama Stack

Hanya jika belum ada stack aktif, dari root workspace jalankan:

```bash
cd ~/bluerov_ws
source /opt/ros/humble/setup.bash
source install_pc/setup.bash
export PATH="$HOME/moos-ivp/bin:$PATH"
command -v pAntler >/dev/null && \
python3 -c 'import importlib.util; assert importlib.util.find_spec("pymoos")' && \
test -f missions/bluerov.moos && \
./scripts/run_sim.sh nav:=True slam:=False moos:=True rviz:=False
```

Jika rangkaian pemeriksaan berhenti sebelum launch, jangan lanjutkan dengan `moos:=True`; benahi dulu path MOOS, modul `pymoos`, atau file mission yang hilang.

`nav:=True` diperlukan oleh Manager saat masuk mode AUV. `slam:=False` mengurangi beban dan bukan syarat bridge MOOS; pose untuk bridge dibaca dari MAVROS. `run_sim.sh` menyiapkan ROS 2, overlay `install_pc`, path ArduPilot/Gazebo/MOOS, lalu menjalankan `sim_launch.py`. Launch tersebut memulai MOOSDB, pHelmIvP, bridge, joystick, arbiter, Manager, base controller, dan Nav2 saat dependensi MOOS tersedia.

Jangan membuka Gazebo atau SITL kedua. Gazebo harus tetap hidup selama ArduSub menggunakan plugin JSON.

## 3. Periksa Prasyarat Saat Masih Disarmed

Buka terminal kedua dan siapkan environment ROS:

```bash
cd ~/bluerov_ws
source /opt/ros/humble/setup.bash
source install_pc/setup.bash
```

Periksa state FCU dan sensor:

```bash
ros2 topic echo --once /mavros/state
ros2 topic echo --once /mavros/imu/data
ros2 topic echo --once /mavros/altitude
ros2 topic echo --once /mavros/local_position/pose
```

Sebelum memulai misi, pastikan `connected: true`, `armed: false`, mode `MANUAL`, pose/depth/IMU terus diperbarui, dan joystick netral. Lihat log launch untuk memastikan tidak ada `No JSON sensor message received` berulang atau reset plugin/controller. Jika ada, berhenti di sini.

Catatan diagnostik di README utama workspace melaporkan JSON/FDM yang belum stabil dan perbedaan yaw-rate antara IMU Gazebo dan MAVROS. Bila kondisi itu masih terjadi pada sesi sekarang, **jangan jalankan `arm_auv.sh`**. Joystick yang berhasil menggerakkan ROV tidak membuktikan sensor/JSON dan estimasi pose yang diperlukan autonomous sudah sehat.

Pastikan node dan koneksi topik untuk jalur autonomous ada:

```bash
ros2 node list | grep -E 'ros2_moos_bridge|control_arbiter|manager|base_controller'
ros2 topic info /cmd_vel --verbose
ros2 topic info /control/autonomous/rc_override --verbose
```

`/cmd_vel` harus menghubungkan bridge ke base controller; `/control/autonomous/rc_override` harus memiliki publisher base controller dan subscriber arbiter. Keberadaan topik saja belum membuktikan data mengalir; verifikasi kembali setelah misi diaktifkan.

Periksa MOOSDB dalam keadaan belum deploy:

```bash
export PATH="$HOME/moos-ivp/bin:$PATH"
uQueryDB ~/bluerov_ws/missions/bluerov.moos \
	--condition='(DEPLOY=false) and (MOOS_MANUAL_OVERRIDE=true)' --wait=2
```

Jika `uQueryDB` tidak ditemukan, environment MOOS belum tersedia di terminal tersebut. Jika bridge/MOOSDB/pHelmIvP tidak muncul, jangan jalankan standalone launcher sebagai jalan pintas; periksa startup log dan dependensi `pAntler`, `pymoos`, serta file mission terlebih dahulu.

## 4. Aktifkan Autonomous Waypoint

Tahap ini meng-arm kendaraan dan dapat membuatnya bergerak segera. Lakukan hanya setelah seluruh prasyarat di atas lulus, kondisi JSON/IMU sehat, area simulasi aman, dan Anda siap menghentikan stack. Tombol mode joystick memulai jalur AUV yang sama; konfigurasi saat ini adalah button 0 untuk kontroler Sony yang terdeteksi, sedangkan Xbox X adalah button 2. Semua stick harus netral saat tombol ditekan. Jangan gunakan tombol itu sebagai tes saat kendaraan perlu diam.

Dari terminal kedua yang environment ROS-nya sudah disiapkan:

```bash
./scripts/arm_auv.sh --confirm
```

Helper ini menjalankan `mission_runner.py`. Manager meminta ArduSub arm dan masuk `ALT_HOLD`, menghubungkan base controller, serta mengaktifkan Nav2. Setelah itu helper mengaktifkan arbiter autonomous. Perubahan `/control/mode` membuat bridge menyetel `DEPLOY=true`; inilah yang memulai waypoint MOOS. Perintah ini bukan sekadar memilih mode dan tidak boleh dijalankan sebagai tes saat kendaraan masih perlu diam.

## 5. Pantau Jalur Sampai Thruster

Setelah aktivasi, di terminal monitoring periksa:

```bash
ros2 topic echo --once /control/mode
ros2 topic echo --once /mavros/state
ros2 topic echo /cmd_vel
```

Mode yang diharapkan adalah `AUTONOMOUS`; state FCU harus menunjukkan terhubung dan armed. Setelah memastikan `/cmd_vel` berubah sesuai keputusan helm, hentikan echo kontinu dengan `Ctrl+C`, lalu periksa output base controller dan FCU:

```bash
ros2 topic echo --once /control/autonomous/rc_override
ros2 topic echo --once /mavros/rc/out
```

`/cmd_vel` adalah keputusan bridge, RC override adalah input arbiter/MAVROS, sedangkan `/mavros/rc/out` menunjukkan output FCU. Cocokkan dengan gerak model Gazebo; jika satu tahap tidak sesuai, hentikan misi dan jangan menyimpulkan thruster bergerak hanya dari pesan MOOS atau topic yang terdaftar.

Verifikasi state helm:

```bash
uQueryDB ~/bluerov_ws/missions/bluerov.moos \
	--condition='(DEPLOY=true) and (MOOS_MANUAL_OVERRIDE=false)' --wait=2
```

Waypoint aktif/default adalah survei lokal: mulai sekitar `(0, -3)`, bergerak melalui `(8, -6)`, `(16, -6)`, `(24, -6)`, menyusuri sisi lain pada `y=-14`, lalu kembali ke `(0, -3)`. Kecepatan target 0.7 m/s dan depth 5 m. Koordinat X/Y adalah meter pada frame lokal MOOS; depth MOOS positif berarti semakin dalam. Setelah survei, behavior mengatur `RETURN=true` dan ROV diarahkan menuju `(0, 0)` dengan target 0.5 m/s.

Behavior `LOITER` juga tersedia tetapi bukan bagian dari urutan waypoint default. Jangan mengaktifkannya sebelum alur survei dan penghentian sudah tervalidasi.

## 6. Selesaikan atau Hentikan

Waypoint kembali ke home **tidak otomatis berarti FCU sudah disarmed**. Setelah misi selesai, atau segera jika gerakan/output tidak sesuai, jalankan dari root workspace:

```bash
./scripts/disarm.sh
```

Skrip mengembalikan arbiter ke MANUAL, meminta Manager masuk DISARMED, lalu menggunakan layanan MAVROS sebagai fallback untuk disarm. Verifikasi hasilnya:

```bash
ros2 topic echo --once /mavros/state
ros2 topic echo --once /control/mode
uQueryDB ~/bluerov_ws/missions/bluerov.moos \
	--condition='(DEPLOY=false) and (MOOS_MANUAL_OVERRIDE=true)' --wait=2
```

Pastikan FCU melaporkan `armed: false`, mode kontrol `MANUAL`, dan MOOS `DEPLOY=false`. Untuk menghentikan simulasi, tekan `Ctrl+C` hanya pada terminal yang menjalankan `run_sim.sh`.

## Mengubah Waypoint atau Menambah Misi

Misi yang diluncurkan saat ini berada di `missions/bluerov.bhv`; konfigurasi MOOS/helm ada di `missions/bluerov.moos`. Ubah daftar `points`, `speed`, `radius`, atau `depth` di behavior yang sesuai. Domain helm saat ini membatasi speed sampai 1.5 m/s dan depth sampai 10 m. Uji perubahan hanya setelah jalur sensor, kontrol, dan disarm tervalidasi. Untuk environment Gazebo atau behavior/mission baru, periksa juga world/model di `src/bluerov2_gz` dan launch/config yang merujuknya agar perubahan cocok dengan frame lokal dan origin yang dipakai bridge.

## Berkas Rujukan

- Launch terpadu: `scripts/run_sim.sh`, `src/orca4/orca_bringup/launch/sim_launch.py`
- Aksi AUV/disarm: `scripts/arm_auv.sh`, `scripts/disarm.sh`, `src/orca4/orca_bringup/scripts/mission_runner.py`
- Arbiter dan kontrol: `src/orca4/orca_bringup/scripts/control_arbiter.py`, `src/orca4/orca_base/src/base_controller.cpp`
- MOOS bridge: `src/moos_bridge/moos_bridge/ros2_moos_bridge.py`
