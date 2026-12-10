#!/usr/bin/env bash
set -eo pipefail

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -f "${WS_DIR}/install/setup.bash" ]]; then
    source "${WS_DIR}/install/setup.bash"
elif [[ -f "${WS_DIR}/install_pc/setup.bash" ]]; then
    source "${WS_DIR}/install_pc/setup.bash"
fi
export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-1}"

echo "Switching the arbiter to MANUAL and disarming ArduSub..."
timeout 5s ros2 service call /control/set_autonomous std_srvs/srv/SetBool "{data: false}" || true

# TargetMode constants: DISARMED=1, ROV=2, AUV=3. The ROS CLI may return
# success even when the action goal is rejected, so always run the FCU fallback.
timeout 15s ros2 action send_goal /set_target_mode orca_msgs/action/TargetMode "{target_mode: 1}" || true

echo "Manager unavailable; requesting a direct manual/disarm fallback."
timeout 5s ros2 service call /conn std_srvs/srv/SetBool "{data: false}" || true
timeout 5s ros2 service call /mavros/set_mode mavros_msgs/srv/SetMode "{base_mode: 0, custom_mode: 'MANUAL'}" || true
ros2 service call /mavros/cmd/arming mavros_msgs/srv/CommandBool "{value: false}"

for attempt in {1..5}; do
	state="$(timeout 3s ros2 topic echo --once /mavros/state 2>/dev/null)" || continue
	if [[ "${state}" == *"armed: false"* ]]; then
		echo "FCU confirmed disarmed."
		exit 0
	fi
done

echo "ERROR: FCU did not confirm disarmed; treat the vehicle as armed." >&2
exit 1
