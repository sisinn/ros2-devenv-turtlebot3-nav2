# Copyright 2026 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Drive the robot with a joypad: turn /joy into /cmd_vel.

Does not need Nav2. If something else drives the robot too, it sends to
cmd_vel_auto, and the joypad takes over from it. joy.py provides /joy. If
both fall silent, stop.py stops the robot. The structure is drawn in
README.md.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    config = os.path.join(
        get_package_share_directory('tb3_operation'), 'config', 'teleop.yaml')
    parameters = [config, {'use_sim_time': LaunchConfiguration('use_sim_time')}]
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='False',
                              description='Take the time from the simulation'),
        Node(package='teleop_twist_joy', executable='teleop_node',
             name='teleop_twist_joy_node', output='screen', parameters=parameters,
             remappings=[('cmd_vel', 'cmd_vel_joy')]),
        Node(package='twist_mux', executable='twist_mux', name='twist_mux',
             output='screen', parameters=parameters,
             remappings=[('cmd_vel_out', 'cmd_vel')]),
        # Without it, a robot whose input is lost would drive on
        Node(package='tb3_operation', executable='stop.py', output='screen',
             parameters=parameters, respawn=True, respawn_delay=1.0),
    ])
