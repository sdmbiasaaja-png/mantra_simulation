#!/usr/bin/env bash
set +euo pipefail
WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARDUPILOT_HOME="${ARDUPILOT_HOME:-$HOME/ardupilot/ardupilot}"
MOOS_HOME="${MOOS_HOME:-$HOME/moos-ivp}"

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

export ARDUPILOT_HOME
export MOOS_HOME
export COLCON_WS="${WS_DIR}"
export GEOGRAPHICLIB_DATA="${GEOGRAPHICLIB_DATA:-$HOME/.local/share/GeographicLib}"
export LD_LIBRARY_PATH="$HOME/.local/opt/bluerov_deps/usr/lib/x86_64-linux-gnu:$HOME/.local/opt/bluerov_deps/usr/lib:${LD_LIBRARY_PATH:-}"
export PATH="$HOME/.local/bin:${ARDUPILOT_HOME}/build/sitl/bin:${ARDUPILOT_HOME}/Tools/autotest:${MOOS_HOME}/bin:${PATH}"
export GZ_SIM_SYSTEM_PLUGIN_PATH="${WS_DIR}/install/ardupilot_gazebo/lib/ardupilot_gazebo:${WS_DIR}/install/ardupilot_gazebo/lib:${GZ_SIM_SYSTEM_PLUGIN_PATH:-}"
export GZ_SIM_RESOURCE_PATH="${WS_DIR}/src/bluerov2_gz/models:${WS_DIR}/src/bluerov2_gz/worlds:${WS_DIR}/src/orca4/orca_description/models:${WS_DIR}/src/orca4/orca_description/worlds:${GZ_SIM_RESOURCE_PATH:-}"
export GZ_VERSION=harmonic
export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-1}"

echo "Cleaning up lingering simulation processes and ports (9000, 9002, 14550)..."
killall -9 MOOSDB pNodeReporter pHelmIvP ros2_moos_bridge pMarineViewer pAntler ardusub pObstacleMgr joy_node manager static_transform_publisher waypoint_follower 2>/dev/null || true
pkill -9 -f "ruby.*gz" 2>/dev/null || true
pkill -9 -f "gz sim" 2>/dev/null || true
pkill -9 -f gz 2>/dev/null || true
pkill -9 -f rviz2 2>/dev/null || true
pkill -9 -f 'ros2 launch orca_bringup sim_launch.py' 2>/dev/null || true
pkill -9 -f 'control_arbiter' 2>/dev/null || true
pkill -9 -f 'rov_joystick' 2>/dev/null || true
pkill -9 -f 'whale_animator' 2>/dev/null || true
pkill -9 -f 'imu_adapter' 2>/dev/null || true
pkill -9 -f 'bt_navigator|behavior_server|controller_server|planner_server|smoother_server|lifecycle_manager' 2>/dev/null || true
fuser -k 9000/tcp 9002/udp 14550/udp 5760/tcp 2>/dev/null || true
sleep 1

echo "=========================================================================="
echo " Launching BlueROV2 Heavy Simulation Stack (Harmonic + SITL + ROS 2)"
echo " Mode: HEADLESS (Server-Only: gz sim -s) -> Beban komputasi CPU/GPU ringan!"
echo " Visualisasi 3D aktif di: Dashboard PID Tuner (OpenGL 3D Digital Twin)"
echo "=========================================================================="
exec ros2 launch orca_bringup sim_launch.py "$@"
