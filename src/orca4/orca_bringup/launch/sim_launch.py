#!/usr/bin/env python3

# MIT License
#
# Copyright (c) 2022 Clyde McQueen
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""
Launch a simulation.

Includes Gazebo, ArduSub, RViz, mavros, all ROS nodes.
"""

import importlib.util
import os
import subprocess
import time
from shutil import which

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def _cleanup_stale_sim_processes():
    """Terminate leftover Gazebo/ArduSub/MAVROS/MOOS processes so UDP ports 9002/14550/9000 never collide."""
    patterns = [
        "[a]rdusub",
        "[g]z sim",
        "[m]avros_node",
        "[b]ase_controller",
        "orca_base/lib/orca_base/[m]anager",
        "[c]ontrol_arbiter.py",
        "[r]os2_moos_bridge",
        "[r]ov_joystick.py",
        "[w]hale_animator_node.py",
        "[p]arameter_bridge",
        "[p]Antler",
        "[M]OOSDB",
        "[p]HelmIvP",
        "[p]MarineViewer",
        "[p]ObstacleMgr",
    ]
    found_stale = False
    for pat in patterns:
        res = subprocess.run(["pgrep", "-f", pat], capture_output=True, text=True)
        if res.stdout.strip():
            found_stale = True
            subprocess.run(["pkill", "-TERM", "-f", pat], stderr=subprocess.DEVNULL)
    if found_stale:
        time.sleep(0.8)
        for pat in patterns:
            subprocess.run(["pkill", "-KILL", "-f", pat], stderr=subprocess.DEVNULL)
        time.sleep(0.3)


def generate_launch_description():
    _cleanup_stale_sim_processes()
    orca_bringup_dir = get_package_share_directory('orca_bringup')
    bluerov2_gz_dir = get_package_share_directory('bluerov2_gz')

    ardusub_params_file = os.path.join(orca_bringup_dir, 'cfg', 'sub.parm')
    default_mavros_params_file = os.path.join(
        orca_bringup_dir, 'params', 'sim_mavros_params.yaml')
    orca_params_file = os.path.join(orca_bringup_dir, 'params', 'sim_orca_params.yaml')
    joystick_params_file = os.path.join(orca_bringup_dir, 'params', 'joystick_params.yaml')
    rosbag2_record_qos_file = os.path.join(orca_bringup_dir, 'params', 'rosbag2_record_qos.yaml')
    rviz_file = os.path.join(orca_bringup_dir, 'cfg', 'sim_launch.rviz')
    default_world_file = os.path.join(bluerov2_gz_dir, 'worlds', 'bluerov2_heavy_underwater.world')
    world_file = LaunchConfiguration('world_file')

    sim_left_ini = os.path.join(orca_bringup_dir, 'cfg', 'sim_left.ini')
    sim_right_ini = os.path.join(orca_bringup_dir, 'cfg', 'sim_right.ini')
    ws_from_file = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
    ws_candidates = [
        os.environ.get('COLCON_WS', ''),
        ws_from_file,
        os.path.abspath(os.path.join(orca_bringup_dir, '..', '..', '..', '..')),
        os.path.expanduser('~/Documents/mantrarov_ws'),
    ]
    workspace_dir = next(
        (c for c in ws_candidates if c and os.path.isfile(os.path.join(c, 'missions', 'bluerov.moos'))),
        ws_from_file
    )
    moos_home = os.environ.get('MOOS_HOME', os.path.expanduser('~/moos-ivp'))
    moos_bin = which('pAntler') or os.path.join(moos_home, 'bin', 'pAntler')
    marine_viewer_bin = which('pMarineViewer') or os.path.join(
        moos_home, 'bin', 'pMarineViewer')
    moos_mission = os.path.join(workspace_dir, 'missions', 'bluerov.moos')
    moos_available = (
        os.path.isfile(moos_bin)
        and os.path.isfile(moos_mission)
        and importlib.util.find_spec('pymoos') is not None
    )
    marine_viewer_available = os.path.isfile(marine_viewer_bin) and os.path.isfile(moos_mission)

    # Find ardusub binary path automatically
    ardusub_bin = 'ardusub'
    try:
        local_bin = os.path.expanduser('~/.local/bin/ardusub')
        found = which('ardusub')
        if found:
            ardusub_bin = found
        elif os.path.isfile(local_bin):
            ardusub_bin = local_bin
        else:
            ardupilot_home = os.environ.get('ARDUPILOT_HOME', os.path.expanduser('~/ardupilot'))
            candidate = os.path.join(ardupilot_home, 'build', 'sitl', 'bin', 'ardusub')
            if os.path.isfile(candidate):
                ardusub_bin = candidate
        ardusub_available = os.path.isfile(ardusub_bin) or (which('ardusub') is not None)
    except Exception:
        ardusub_available = False

    return LaunchDescription([
        DeclareLaunchArgument(
            'world_file',
            default_value=default_world_file,
            description='Path to the Gazebo world to load',
        ),
        DeclareLaunchArgument(
            'ardusub',
            default_value='True' if ardusub_available else 'False',
            description='Launch ArduSUB with SIM_JSON?'
        ),

        DeclareLaunchArgument(
            'bag',
            default_value='False',
            description='Bag interesting topics?',
        ),

        DeclareLaunchArgument(
            'cameras',
            default_value='False',
            description='Launch stereo camera bridges?',
        ),

        DeclareLaunchArgument(
            'stereo',
            default_value='False',
            description='Bridge the second camera for stereo processing?',
        ),

        DeclareLaunchArgument(
            'ros_bridge',
            default_value='False',
            description='Launch ROS-Gazebo topic bridge?',
        ),

        DeclareLaunchArgument(
            'joystick',
            default_value='True',
            description='Launch USB joystick control?',
        ),

        DeclareLaunchArgument(
            'joystick_device',
            default_value='/dev/input/js0',
            description='Linux joystick device path',
        ),

        DeclareLaunchArgument(
            'imu',
            default_value='False',
            description='Publish the ROS 2 IMU adapter topic?',
        ),

        DeclareLaunchArgument(
            'moos',
            default_value='True' if moos_available else 'False',
            description='Launch MOOS-IvP and the ROS-MOOS bridge?',
        ),

        DeclareLaunchArgument(
            'marine_viewer',
            default_value='True' if marine_viewer_available else 'False',
            description='Launch the MOOS pMarineViewer GUI?',
        ),

        DeclareLaunchArgument(
            'whale',
            default_value='True',
            description='Launch Blue Whale dynamic animator node?',
        ),

        DeclareLaunchArgument(
            'mavros_params_file',
            default_value=default_mavros_params_file,
            description='Full path to the ROS2 parameters file to use for mavros nodes',
        ),

        DeclareLaunchArgument(
            'base',
            default_value='True',
            description='Launch base controller?',
        ),

        DeclareLaunchArgument(
            'gzclient',
            default_value='False',
            description='Launch Gazebo UI? Default False (Headless server-only mode for performance)'
        ),

        DeclareLaunchArgument(
            'mavros',
            default_value='True',
            description='Launch mavros?',
        ),

        DeclareLaunchArgument(
            'nav',
            default_value='False',
            description='Launch navigation?',
        ),

        DeclareLaunchArgument(
            'rviz',
            default_value='False',
            description='Launch rviz?',
        ),

        DeclareLaunchArgument(
            'slam',
            default_value='False',
            description='Launch SLAM?',
        ),

        # Bag useful topics
        ExecuteProcess(
            cmd=[
                'ros2', 'bag', 'record',
                '--qos-profile-overrides-path', rosbag2_record_qos_file,
                '--include-hidden-topics',
                '/cmd_vel',
                '/mavros/local_position/pose',
                '/mavros/rc/override',
                '/mavros/setpoint_position/global',
                '/mavros/state',
                '/mavros/vision_pose/pose',
                '/model/bluerov2_heavy/odometry',
                '/motion',
                '/odom',
                '/orb_slam2_stereo_node/pose',
                '/orb_slam2_stereo_node/status',
                '/pid_z',
                '/rosout',
                '/tf',
                '/tf_static',
            ],
            output='screen',
            condition=IfCondition(LaunchConfiguration('bag')),
        ),

        # Launch rviz
        ExecuteProcess(
            cmd=['rviz2', '-d', rviz_file],
            output='screen',
            condition=IfCondition(LaunchConfiguration('rviz')),
        ),

        # Launch ArduSub w/ SIM_JSON
        # -w: wipe eeprom
        # Keep MAVROS and QGC on distinct loopback addresses. SERIAL1 targets
        # QGC's wildcard listener, whose replies come from 127.0.0.1.
        # --home: start location (lat,lon,alt,yaw)
        ExecuteProcess(
              cmd=[ardusub_bin, '-w', '-M', 'JSON', '--defaults', ardusub_params_file,
                  '--serial0', 'udpclient:127.0.0.3:14550',
                  '--serial1', 'udpclient:127.0.0.1:14550',
                  '-I0', '--home', '-8.190439,110.798392,0.0,0'],
            output='screen',
            condition=IfCondition(LaunchConfiguration('ardusub')),
        ),

        # Launch Gazebo Sim
        # gz must be on the $PATH
        # libArduPilotPlugin.so must be on the GZ_SIM_SYSTEM_PLUGIN_PATH
        ExecuteProcess(
            cmd=['gz', 'sim', '-v', '3', '-r', world_file],
            output='screen',
            condition=IfCondition(LaunchConfiguration('gzclient')),
        ),

        # Launch Gazebo Sim server-only
        ExecuteProcess(
            cmd=['gz', 'sim', '-v', '3', '-r', '-s', world_file],
            output='screen',
            condition=UnlessCondition(LaunchConfiguration('gzclient')),
        ),

        # Get images from Gazebo Sim to ROS
        Node(
            package='ros_gz_image',
            executable='image_bridge',
            arguments=['/stereo_left'],
            output='screen',
            condition=IfCondition(LaunchConfiguration('cameras')),
        ),

        Node(
            package='ros_gz_image',
            executable='image_bridge',
            name='stereo_right_image_bridge',
            arguments=['/stereo_right'],
            output='screen',
            condition=IfCondition(LaunchConfiguration('stereo')),
        ),

        Node(
            package='joy',
            executable='joy_node',
            name='joy_node',
            output='screen',
            parameters=[{
                'dev': LaunchConfiguration('joystick_device'),
                'deadzone': 0.15,
                'autorepeat_rate': 20.0,
            }],
            condition=IfCondition(LaunchConfiguration('joystick')),
        ),

        Node(
            package='orca_bringup',
            executable='rov_joystick.py',
            name='rov_joystick',
            output='screen',
            parameters=[joystick_params_file],
            condition=IfCondition(LaunchConfiguration('joystick')),
        ),

        Node(
            package='orca_bringup',
            executable='control_arbiter.py',
            name='control_arbiter',
            output='screen',
        ),

        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            name='gz_sensor_bridge',
            arguments=[
                '/sonar/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
                '/model/bluerov2_heavy/odometry@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            ],
            output='screen',
        ),

        Node(
            package='orca_bringup',
            executable='obstacle_avoidance_node.py',
            name='obstacle_avoidance_node',
            output='screen',
            condition=UnlessCondition(LaunchConfiguration('moos')),
        ),

        Node(
            package='orca_bringup',
            executable='imu_adapter.py',
            name='imu_adapter',
            output='screen',
            condition=IfCondition(LaunchConfiguration('imu')),
        ),

        ExecuteProcess(
            cmd=[
                moos_bin,
                moos_mission,
            ],
            cwd=os.path.join(workspace_dir, 'missions'),
            additional_env={'PATH': os.path.join(moos_home, 'bin') + ':' + os.environ.get('PATH', '')},
            output='screen',
            condition=IfCondition(LaunchConfiguration('moos')),
        ),

        ExecuteProcess(
            cmd=[marine_viewer_bin, moos_mission],
            cwd=os.path.join(workspace_dir, 'missions'),
            additional_env={'PATH': os.path.join(moos_home, 'bin') + ':' + os.environ.get('PATH', '')},
            output='screen',
            condition=IfCondition(LaunchConfiguration('marine_viewer')),
        ),

        Node(
            package='moos_bridge',
            executable='ros2_moos_bridge',
            name='ros2_moos_bridge',
            output='screen',
            parameters=[{
                'odom_topic': '/mavros/local_position/pose',
                'cmd_vel_topic': '/cmd_vel',
                'enable_dive_under': True,
            }],
            condition=IfCondition(LaunchConfiguration('moos')),
        ),

        Node(
            package='orca_bringup',
            executable='whale_animator_node.py',
            name='whale_animator_node',
            output='screen',
            condition=IfCondition(LaunchConfiguration('whale')),
        ),

        # Gazebo Sim doesn't publish camera info, so do that here
        Node(
            package='orca_base',
            executable='camera_info_publisher',
            name='left_info_publisher',
            output='screen',
            parameters=[{
                'camera_info_url': 'file://' + sim_left_ini,
                'camera_name': 'stereo_left',
                'frame_id': 'stereo_left_frame',
                'timer_period_ms': 50,
            }],
            condition=IfCondition(LaunchConfiguration('cameras')),
            remappings=[
                ('/camera_info', '/stereo_left/camera_info'),
            ],
        ),

        Node(
            package='orca_base',
            executable='camera_info_publisher',
            name='right_info_publisher',
            output='screen',
            parameters=[{
                'camera_info_url': 'file://' + sim_right_ini,
                'camera_name': 'stereo_right',
                'frame_id': 'stereo_right_frame',
                'timer_period_ms': 50,
            }],
            condition=IfCondition(LaunchConfiguration('cameras')),
            remappings=[
                ('/camera_info', '/stereo_right/camera_info'),
            ],
        ),

        # Publish ground truth pose from Ignition Gazebo and bridge thruster commands
        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            arguments=[
                '/model/bluerov2_heavy/joint/thruster1_joint/cmd_thrust@std_msgs/msg/Float64]gz.msgs.Double',
                '/model/bluerov2_heavy/joint/thruster2_joint/cmd_thrust@std_msgs/msg/Float64]gz.msgs.Double',
                '/model/bluerov2_heavy/joint/thruster3_joint/cmd_thrust@std_msgs/msg/Float64]gz.msgs.Double',
                '/model/bluerov2_heavy/joint/thruster4_joint/cmd_thrust@std_msgs/msg/Float64]gz.msgs.Double',
                '/model/bluerov2_heavy/joint/thruster5_joint/cmd_thrust@std_msgs/msg/Float64]gz.msgs.Double',
                '/model/bluerov2_heavy/joint/thruster6_joint/cmd_thrust@std_msgs/msg/Float64]gz.msgs.Double',
                '/model/bluerov2_heavy/joint/thruster7_joint/cmd_thrust@std_msgs/msg/Float64]gz.msgs.Double',
                '/model/bluerov2_heavy/joint/thruster8_joint/cmd_thrust@std_msgs/msg/Float64]gz.msgs.Double',
            ],
            output='screen',
            condition=IfCondition(LaunchConfiguration('ros_bridge')),
        ),

        # Bring up Orca and Nav2 nodes
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(orca_bringup_dir, 'launch', 'bringup.py')),
            launch_arguments={
                'base': LaunchConfiguration('base'),
                'mavros': LaunchConfiguration('mavros'),
                'mavros_params_file': LaunchConfiguration('mavros_params_file'),
                'nav': LaunchConfiguration('nav'),
                'orca_params_file': orca_params_file,
                'slam': LaunchConfiguration('slam'),
            }.items(),
        ),
    ])
