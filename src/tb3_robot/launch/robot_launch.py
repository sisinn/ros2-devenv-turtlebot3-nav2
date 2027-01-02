# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Start the real TurtleBot3: its drivers, and what has to run next to them.

Runs on the computer in the robot. Nav2 sends its speed to cmd_vel_auto, from here
or from another computer. If nothing arrives there any more, the robot stops.
"""

import os
import xml.etree.ElementTree as ElementTree

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from tb3_operation import environment, robot

OPERATION = os.path.join(get_package_share_directory('tb3_operation'), 'launch')


def include(file):
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(OPERATION, file)))


def wheels(urdf):
    """Return the parameters of the driver that the body already tells."""
    root = ElementTree.fromstring(urdf)
    left, right = (
        float(root.find(f'joint[@name="wheel_{side}_joint"]/origin').get('xyz').split()[1])
        for side in ('left', 'right'))
    tire = root.find('link[@name="wheel_left_link"]/collision/geometry/cylinder')
    return {'wheels.separation': left - right, 'wheels.radius': float(tire.get('radius'))}


def start(context):
    sensor = environment.chosen(context, 'sensor_model')
    urdf = robot.description(environment.chosen(context, 'body_model'), sensor)
    config = os.path.join(get_package_share_directory('tb3_robot'), 'config', 'robot.yaml')
    # deskew_launch.py only corrects the scans of sensors with this file
    turning = (sensor / 'config' / 'lidar.yaml').is_file()
    return [
        robot.state_publisher(urdf),
        # Wheels, IMU and odometry. It contains a second node, diff_drive_controller, so
        # no name is given here: it would rename both. Both need a namespace to start.
        Node(package='turtlebot3_node', executable='turtlebot3_ros', output='screen',
             arguments=['-i', LaunchConfiguration('opencr_port')],
             parameters=[config, {'namespace': '', **wheels(urdf)}]),
        Node(package='coin_d4_driver', executable='single_coin_d4_node', output='screen',
             parameters=[config, {'port': LaunchConfiguration('lidar_port'),
                                  'topic_name': 'scan_raw' if turning else 'scan'}]),
    ]


def generate_launch_description():
    return LaunchDescription([
        *(environment.argument(kind) for kind in ('body_model', 'sensor_model')),
        DeclareLaunchArgument('opencr_port', default_value='/dev/ttyACM0',
                              description='Serial port of the board with the wheels and '
                                          'the IMU'),
        DeclareLaunchArgument('lidar_port', default_value='/dev/tb3_lidar',
                              description='Serial port of the LiDAR'),
        # For state_publisher(). There is no simulation here.
        DeclareLaunchArgument('use_sim_time', default_value='False',
                              description='Leave it at False'),
        OpaqueFunction(function=start),
        include('deskew_launch.py'),
        include('joy_launch.py'),
    ])
