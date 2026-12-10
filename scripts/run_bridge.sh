#!/usr/bin/env bash
# =======================================================
# Run ROS 2 <-> MOOS-IvP Bridge Node
# =======================================================
set -e

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ -f /opt/ros/humble/setup.bash ]; then
    source /opt/ros/humble/setup.bash
fi

if [ -f "${WS_DIR}/install/setup.bash" ]; then
    source "${WS_DIR}/install/setup.bash"
fi

export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-1}"

echo "=========================================================="
echo "Starting ROS 2 <-> MOOS-IvP Bridge Node..."
echo "=========================================================="
ros2 launch moos_bridge moos_bridge.launch.py
