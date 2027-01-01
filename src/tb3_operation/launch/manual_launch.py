# Copyright 2026 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Start the simulation and drive the robot only by hand, without Nav2.

Takes the arguments of simulation_launch.py too. joy.py provides /joy. To take
over from Nav2 instead, use nav2_teleop_launch.py.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from tb3_operation.rviz import with_camera


def rviz(context):
    if not IfCondition(LaunchConfiguration('use_rviz')).evaluate(context):
        return []
    view, actions = with_camera(context, os.path.join(
        get_package_share_directory('tb3_operation'), 'config', 'manual.rviz'))
    return [*actions, Node(package='rviz2', executable='rviz2', output='screen',
                           arguments=['-d', view], parameters=[{'use_sim_time': True}])]


def generate_launch_description():
    launch = os.path.join(get_package_share_directory('tb3_operation'), 'launch')
    return LaunchDescription([
        DeclareLaunchArgument('use_rviz', default_value='True',
                              description='Show the robot and its laser scan in RViz'),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(launch, 'simulation_launch.py'))),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(launch, 'joy_launch.py')),
            launch_arguments={'use_sim_time': 'True'}.items()),
        OpaqueFunction(function=rviz),
    ])
