import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'moos_host',
            default_value='localhost',
            description='MOOSDB host address'
        ),
        DeclareLaunchArgument(
            'moos_port',
            default_value='9000',
            description='MOOSDB port'
        ),
        DeclareLaunchArgument(
            'moos_community',
            default_value='bluerov',
            description='MOOS Community name'
        ),
        DeclareLaunchArgument(
            'odom_topic',
            default_value='/mavros/local_position/pose',
            description='Odometry topic to subscribe to'
        ),
        DeclareLaunchArgument(
            'cmd_vel_topic',
            default_value='/cmd_vel',
            description='Velocity command topic to publish to'
        ),
        DeclareLaunchArgument(
            'imu_topic',
            default_value='/mavros/imu/data',
            description='IMU topic used for attitude and yaw-rate feedback'
        ),
        DeclareLaunchArgument(
            'depth_topic',
            default_value='/mavros/altitude',
            description='MAVROS altitude topic used for depth feedback'
        ),
        # ---- PD Heading Gains (Ki=0 by default, no integral) ----
        DeclareLaunchArgument(
            'kp_yaw',
            default_value='1.0',
            description='Proportional gain for yaw heading control'
        ),
        DeclareLaunchArgument(
            'kd_yaw',
            default_value='0.80',
            description='Derivative gain for yaw heading control (uses heading-error derivative)'
        ),
        DeclareLaunchArgument(
            'kp_depth',
            default_value='1.2',
            description='Proportional gain for depth control'
        ),
        DeclareLaunchArgument(
            'kd_depth',
            default_value='0.45',
            description='Derivative gain for depth control'
        ),
        DeclareLaunchArgument(
            'max_yaw_rate',
            default_value='0.40',
            description='Maximum yaw rate in rad/s'
        ),
        DeclareLaunchArgument(
            'max_yaw_accel',
            default_value='3.0',
            description='Max yaw rate of change in rad/s^2 (high = no lag)'
        ),
        DeclareLaunchArgument(
            'max_depth_rate',
            default_value='0.65',
            description='Maximum vertical rate in m/s'
        ),
        DeclareLaunchArgument(
            'max_speed',
            default_value='0.5',
            description='Maximum surge speed (m/s)'
        ),
        DeclareLaunchArgument(
            'enable_dive_under',
            default_value='true',
            description='Enable 3D Dive-Under Obstacle Avoidance'
        ),

        Node(
            package='moos_bridge',
            executable='ros2_moos_bridge',
            name='ros2_moos_bridge',
            output='screen',
            parameters=[{
                'moos_host': LaunchConfiguration('moos_host'),
                'moos_port': LaunchConfiguration('moos_port'),
                'moos_community': LaunchConfiguration('moos_community'),
                'odom_topic': LaunchConfiguration('odom_topic'),
                'cmd_vel_topic': LaunchConfiguration('cmd_vel_topic'),
                'imu_topic': LaunchConfiguration('imu_topic'),
                'depth_topic': LaunchConfiguration('depth_topic'),
                'kp_yaw': LaunchConfiguration('kp_yaw'),
                'kd_yaw': LaunchConfiguration('kd_yaw'),
                'kp_depth': LaunchConfiguration('kp_depth'),
                'kd_depth': LaunchConfiguration('kd_depth'),
                'max_yaw_rate': LaunchConfiguration('max_yaw_rate'),
                'max_yaw_accel': LaunchConfiguration('max_yaw_accel'),
                'max_depth_rate': LaunchConfiguration('max_depth_rate'),
                'max_speed': LaunchConfiguration('max_speed'),
                'enable_dive_under': LaunchConfiguration('enable_dive_under'),
            }]
        )
    ])

