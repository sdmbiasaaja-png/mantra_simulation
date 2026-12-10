#!/bin/bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

source /opt/ros/humble/setup.bash
if [ -f "${WS_DIR}/install/setup.bash" ]; then
    source "${WS_DIR}/install/setup.bash"
fi
export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-1}"

# Bersihkan proses lama terlebih dahulu agar tidak terjadi duplikasi node
pkill -f "[c]ontrol_arbiter.py" 2>/dev/null || true
pkill -f "[r]ov_joystick.py" 2>/dev/null || true
pkill -f "[r]os2_moos_bridge" 2>/dev/null || true
pkill -f "[d]ashboard_control.py" 2>/dev/null || true
pkill -f "[p]id_tuner.py" 2>/dev/null || true
sleep 0.5

# 1. Sinkronisasi parameter yaw-drag proporsional di base_controller jika sedang aktif
ros2 param set /base_controller mdl_drag_partial_const_yaw 0.022 >/dev/null 2>&1 || true
ros2 param set /base_controller yaw_vel 1.5 >/dev/null 2>&1 || true
ros2 param set /base_controller yaw_accel 2.5 >/dev/null 2>&1 || true

LOG_DIR="${WS_DIR}/logs"
mkdir -p -m 700 "${LOG_DIR}"
umask 077

# 2. Jalankan control_arbiter
nohup python3 "${WS_DIR}/src/orca4/orca_bringup/scripts/control_arbiter.py" --ros-args -r __node:=control_arbiter > "${LOG_DIR}/control_arbiter.log" 2>&1 &

# 2. Jalankan rov_joystick
nohup python3 "${WS_DIR}/src/orca4/orca_bringup/scripts/rov_joystick.py" --ros-args -r __node:=rov_joystick --params-file "${WS_DIR}/src/orca4/orca_bringup/params/joystick_params.yaml" > "${LOG_DIR}/rov_joystick.log" 2>&1 &

# 3. Jalankan ros2_moos_bridge
nohup python3 "${WS_DIR}/src/moos_bridge/moos_bridge/ros2_moos_bridge.py" --ros-args -r __node:=ros2_moos_bridge > "${LOG_DIR}/ros2_moos_bridge.log" 2>&1 &

# 4. Jalankan Industrial Subsea Control System (dashboard_control.py) di desktop user
export DISPLAY="${DISPLAY:-:0}"
export WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-0}"
RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
AUTH_FILE=$(ls -t "${RUNTIME_DIR}"/.mutter-Xwaylandauth.* 2>/dev/null | head -n1)
export XAUTHORITY="${AUTH_FILE:-$XAUTHORITY}"
nohup python3 "${WS_DIR}/dashboard_control.py" > "${LOG_DIR}/dashboard_control.log" 2>&1 &

sleep 1
echo "Nodes & Industrial Dashboard Control started with nohup!"

