import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import XMLLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    foxglove_bridge_dir = get_package_share_directory('foxglove_bridge')
    return LaunchDescription([
        DeclareLaunchArgument(
            'address',
            default_value='127.0.0.1',
            description='Bind address for foxglove_bridge WebSocket server (loopback by default for security)',
        ),
        IncludeLaunchDescription(
            XMLLaunchDescriptionSource(
                os.path.join(foxglove_bridge_dir, 'launch', 'foxglove_bridge_launch.xml')
            ),
            launch_arguments={
                'port': '8765',
                'address': LaunchConfiguration('address'),
                'topic_whitelist': "['.*']",
                'include_hidden': 'false',
            }.items(),
        ),
        Node(
            package='auv_monitoring',
            executable='foxglove_monitor',
            name='foxglove_monitor',
            output='screen',
            parameters=[{
                'pose_topic': '/mavros/local_position/pose',
                'path_topic': '/path/actual',
                'waypoint_topic': '/path/waypoints',
                'diag_topic': '/diagnostics/auv',
                'frame_id': 'map',
                'max_path_points': 500,
                'max_waypoint_points': 100,
            }],
        )
    ])
