#!/usr/bin/env bash
set -eo pipefail

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ "${1:-}" != "--confirm" ]]; then
    echo "This arms ArduSub SITL for manual joystick control and can move the vehicle."
    echo "Center the joystick and verify the vehicle is clear before continuing."
    echo "Usage: $0 --confirm" >&2
    exit 2
fi

if [[ -f "${WS_DIR}/install/setup.bash" ]]; then
    source /opt/ros/humble/setup.bash
    source "${WS_DIR}/install/setup.bash"
elif [[ -f "${WS_DIR}/install_pc/setup.bash" ]]; then
    source /opt/ros/humble/setup.bash
    source "${WS_DIR}/install_pc/setup.bash"
else
    echo "ROS 2 workspace overlay (install/setup.bash) not found." >&2
    exit 1
fi
export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-1}"

state="$(timeout 5s ros2 topic echo --once /mavros/state)"
if [[ "${state}" != *"connected: true"* || "${state}" != *"armed: false"* || \
    "${state}" != *"mode: MANUAL"* ]]; then
    echo "Preflight failed: FCU must be connected, disarmed, and in MANUAL mode." >&2
    printf '%s\n' "${state}" >&2
    exit 1
fi

timeout 5s ros2 topic echo --once /joy
timeout 5s ros2 topic echo --once /mavros/imu/data_raw >/dev/null
timeout 3s gz topic -e \
    -t /world/bluerov2_heavy_underwater/model/bluerov2_heavy/link/base_link/sensor/imu_sensor/imu \
    -n 1 >/dev/null

ros2 run orca_bringup manual_runner.py

if [[ ! -t 0 ]]; then
    echo "An interactive terminal is required for the arm confirmation." >&2
    exit 1
fi

echo "Keep all joystick sticks centered. Do not press the mode button."
read -r -p "Arm for manual joystick control? [y/N] " answer
if [[ "${answer}" != "y" && "${answer}" != "Y" ]]; then
    echo "Arm cancelled; FCU remains disarmed."
    exit 0
fi

timeout 5s ros2 service call /mavros/cmd/arming \
    mavros_msgs/srv/CommandBool "{value: true}"

for attempt in {1..5}; do
    state="$(timeout 3s ros2 topic echo --once /mavros/state 2>/dev/null)" || continue
    if [[ "${state}" == *"armed: true"* && "${state}" == *"mode: MANUAL"* ]]; then
        echo "FCU confirmed armed in MANUAL. Test with small joystick inputs."
        exit 0
    fi
done

echo "ERROR: FCU did not confirm armed in MANUAL. Run scripts/disarm.sh." >&2
exit 1