#!/usr/bin/env bash
WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source /opt/ros/humble/setup.bash
if [[ -f "${WS_DIR}/install/setup.bash" ]]; then
    source "${WS_DIR}/install/setup.bash"
fi

export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-1}"
export MANTRA_DASHBOARD_HOST="${MANTRA_DASHBOARD_HOST:-127.0.0.1}"
export MANTRA_DASHBOARD_PORT="${MANTRA_DASHBOARD_PORT:-8080}"

echo "=========================================================="
echo "Memulai BlueROV2 Autonomous Control & Tuning Dashboard..."
echo "Akses lokal aman di browser: http://${MANTRA_DASHBOARD_HOST}:${MANTRA_DASHBOARD_PORT}"
echo "=========================================================="
exec python3 "${WS_DIR}/src/rov_control_dashboard/dashboard_server.py"
