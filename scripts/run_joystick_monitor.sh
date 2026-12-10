#!/usr/bin/env bash
set +euo pipefail

# Clean snap environment & set native display/schema configs
unset GIO_MODULE_DIR
export XDG_DATA_DIRS="${HOME}/.local/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ ! -f /opt/ros/humble/setup.bash ]]; then
    echo "ROS 2 Humble setup not found at /opt/ros/humble/setup.bash" >&2
    exit 1
fi
if [[ ! -f "${WS_DIR}/install/setup.bash" ]]; then
    echo "Workspace overlay not found at ${WS_DIR}/install/setup.bash" >&2
    exit 1
fi

MODE_FLAG=""
WINDOW_TITLE="BlueROV2 Joystick Monitor [Clean Dashboard]"

for arg in "$@"; do
    if [[ "$arg" == "--raw" ]]; then
        MODE_FLAG="--raw"
        WINDOW_TITLE="BlueROV2 Joystick Monitor [RAW Stream]"
    fi
done

CMD="source /opt/ros/humble/setup.bash && source '${WS_DIR}/install/setup.bash' && python3 '${WS_DIR}/monitor_joystick.py' ${MODE_FLAG}"

if [[ -n "${DISPLAY:-}" || -n "${WAYLAND_DISPLAY:-}" ]]; then
    if which terminator >/dev/null 2>&1; then
        echo "Launching Joystick Monitor in a standalone Terminator window..."
        terminator -T "${WINDOW_TITLE}" -u --working-directory="${WS_DIR}" -e "bash -c \"${CMD}; exec bash\"" &
        exit 0
    elif which gnome-terminal >/dev/null 2>&1; then
        echo "Launching Joystick Monitor in a standalone GNOME Terminal window..."
        gnome-terminal --title="${WINDOW_TITLE}" -- bash -c "${CMD}; exec bash"
        exit 0
    fi
fi

echo "Running Joystick Monitor in current terminal..."
source /opt/ros/humble/setup.bash
source "${WS_DIR}/install/setup.bash"
exec python3 "${WS_DIR}/monitor_joystick.py" "$@"
