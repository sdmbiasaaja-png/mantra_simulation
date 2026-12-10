#!/usr/bin/env bash
set +euo pipefail

# Clean snap environment & set native display/schema configs
unset GIO_MODULE_DIR
export XDG_DATA_DIRS="${HOME}/.local/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "=========================================================="
echo "      LAUNCHING BLUEROV2 COMPLETE STANDALONE STACK"
echo "=========================================================="

# 1. Stop any old lingering processes
"${WS_DIR}/scripts/stop_all.sh"

# 2. Launch Main Simulation Stack in Terminator
echo "1. Starting Gazebo + ArduSub SITL + RViz + MOOS-IvP (Terminator)..."
setsid "${WS_DIR}/scripts/run_sim_standalone.sh" >/dev/null 2>&1 &
sleep 6

# 3. Launch Joystick Monitor in Terminator
echo "2. Starting Joystick Monitor Dashboard (Terminator)..."
setsid "${WS_DIR}/scripts/run_joystick_monitor.sh" >/dev/null 2>&1 &
sleep 2

# 4. Launch PID Tuner in standalone window
echo "3. Starting PID Tuner GUI..."
setsid "${WS_DIR}/scripts/run_pid_tuner.sh" >/dev/null 2>&1 &
sleep 2

# 5. Launch QGroundControl in standalone window
echo "4. Starting QGroundControl..."
setsid "${WS_DIR}/scripts/run_qgc.sh" >/dev/null 2>&1 &
sleep 2

echo "=========================================================="
echo " All applications launched in Terminator & native windows!"
echo " Use '${WS_DIR}/scripts/stop_all.sh' when you wish to shutdown."
echo "=========================================================="
