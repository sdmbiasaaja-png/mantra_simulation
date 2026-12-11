#!/usr/bin/env bash
set +euo pipefail

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Fix GNOME / GTK schema compatibility (antialiasing key)
export XDG_DATA_DIRS="${HOME}/.local/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"

if [[ ! -f /opt/ros/humble/setup.bash ]]; then
    echo "ROS 2 Humble setup not found at /opt/ros/humble/setup.bash" >&2
    exit 1
fi
if [[ ! -f "${WS_DIR}/install/setup.bash" ]]; then
    echo "Workspace overlay not found at ${WS_DIR}/install/setup.bash" >&2
    exit 1
fi

source /opt/ros/humble/setup.bash
source "${WS_DIR}/install/setup.bash"
export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-1}"

echo "Launching MANTRA ROV Offshore Control Console (default --mode sim, pass --mode real for hardware)..."
exec python3 "${WS_DIR}/dashboard_control.py" "$@"
