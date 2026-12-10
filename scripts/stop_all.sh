#!/usr/bin/env bash
set +euo pipefail

echo "Stopping all BlueROV2 simulation processes, tools, and background servers..."

# 1. Kill ROS 2 launch and nodes
pkill -9 -f 'ros2 launch orca_bringup sim_launch.py' 2>/dev/null || true
pkill -9 -f 'ros2_moos_bridge' 2>/dev/null || true
pkill -9 -f 'rov_joystick' 2>/dev/null || true
pkill -9 -f 'control_arbiter' 2>/dev/null || true
pkill -9 -f 'mavros_node' 2>/dev/null || true
pkill -9 -f 'base_controller' 2>/dev/null || true
pkill -9 -f 'whale_animator' 2>/dev/null || true
pkill -9 -f 'imu_adapter' 2>/dev/null || true
pkill -9 -f 'parameter_bridge' 2>/dev/null || true
pkill -9 -f 'bt_navigator' 2>/dev/null || true
pkill -9 -f 'behavior_server' 2>/dev/null || true
pkill -9 -f 'controller_server' 2>/dev/null || true
pkill -9 -f 'planner_server' 2>/dev/null || true
pkill -9 -f 'smoother_server' 2>/dev/null || true
pkill -9 -f 'lifecycle_manager' 2>/dev/null || true
killall -9 joy_node manager static_transform_publisher waypoint_follower 2>/dev/null || true

# 2. Kill Gazebo and RViz
pkill -9 -f "ruby.*gz" 2>/dev/null || true
pkill -9 -f "gz sim" 2>/dev/null || true
pkill -9 -f gz 2>/dev/null || true
pkill -9 -f rviz2 2>/dev/null || true

# 3. Kill MOOS-IvP suite
killall -9 MOOSDB pNodeReporter pHelmIvP pMarineViewer pAntler pObstacleMgr 2>/dev/null || true
pkill -9 -f pObstacleMgr 2>/dev/null || true

# 4. Kill ArduSub SITL
killall -9 ardusub 2>/dev/null || true

# 5. Kill Python GUI / Web Dashboard / Monitor tools
pkill -9 -f 'pid_tuner.py' 2>/dev/null || true
pkill -9 -f 'dashboard_control.py' 2>/dev/null || true
pkill -9 -f 'dashboard_server.py' 2>/dev/null || true
pkill -9 -f 'monitor_joystick.py' 2>/dev/null || true

# 6. Kill QGroundControl
pkill -9 -f 'QGroundControl' 2>/dev/null || true

# 7. Release ports
fuser -k 8080/tcp 8765/tcp 9000/tcp 9002/udp 14550/udp 5760/tcp 2>/dev/null || true

sleep 1
echo "All BlueROV2 processes stopped successfully. Ports are clear."

