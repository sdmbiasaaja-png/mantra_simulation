#!/usr/bin/env bash
set +euo pipefail

# Clean snap environment & set native display/schema configs
unset GIO_MODULE_DIR
export XDG_DATA_DIRS="${HOME}/.local/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ ! -f "${WS_DIR}/scripts/run_sim.sh" ]]; then
    echo "Simulation script not found at ${WS_DIR}/scripts/run_sim.sh" >&2
    exit 1
fi

WINDOW_TITLE="BlueROV2 Heavy Simulation Stack [Gazebo + SITL + RViz + MOOS]"
CMD="'${WS_DIR}/scripts/run_sim.sh' $*"

if [[ -n "${DISPLAY:-}" || -n "${WAYLAND_DISPLAY:-}" ]]; then
    if which terminator >/dev/null 2>&1; then
        echo "Launching BlueROV2 Simulation Stack in a standalone Terminator window..."
        terminator -T "${WINDOW_TITLE}" -u --working-directory="${WS_DIR}" -e "bash -c \"${CMD}; exec bash\"" &
        exit 0
    elif which gnome-terminal >/dev/null 2>&1; then
        echo "Launching BlueROV2 Simulation Stack in a standalone GNOME Terminal window..."
        gnome-terminal --title="${WINDOW_TITLE}" -- bash -c "${CMD}; exec bash"
        exit 0
    fi
fi

echo "Running Simulation Stack in current terminal..."
exec "${WS_DIR}/scripts/run_sim.sh" "$@"
