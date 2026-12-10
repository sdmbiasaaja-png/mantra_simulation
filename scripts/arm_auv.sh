#!/usr/bin/env bash
set -eo pipefail

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ "${1:-}" != "--confirm" ]]; then
    echo "This starts the autonomous AUV mission and can move the simulated vehicle."
    echo "Verify Gazebo/SITL sensor flow, neutral RC outputs, and a clear route first."
    echo "Usage: $0 --confirm" >&2
    exit 2
fi

if [[ -f "${WS_DIR}/install/setup.bash" ]]; then
    source "${WS_DIR}/install/setup.bash"
elif [[ -f "${WS_DIR}/install_pc/setup.bash" ]]; then
    source "${WS_DIR}/install_pc/setup.bash"
fi
export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-1}"

echo "Requesting AUV mode and handing control to MOOS-IvP..."
exec ros2 run orca_bringup mission_runner.py

