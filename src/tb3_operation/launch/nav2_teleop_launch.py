# Copyright 2026 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Start the simulation of nav2_bringup so that a joypad can take over from Nav2.

Takes the same arguments as tb3_simulation_launch.py. joy_launch.py has the part
that does not need Nav2.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from nav2_common.launch import RewrittenYaml


def generate_launch_description():
    bringup = get_package_share_directory('nav2_bringup')
    operation = get_package_share_directory('tb3_operation')
    # Nav2 sends its speed to twist_mux instead of the robot. Only a parameter is
    # changed. With SetRemap for a single node, the global costmap no longer
    # received the map.
    nav2_params = RewrittenYaml(
        source_file=LaunchConfiguration('params_file'),
        param_rewrites={'cmd_vel_out_topic': 'cmd_vel_auto'},
        convert_types=True)

    return LaunchDescription([
        DeclareLaunchArgument(
            'params_file',
            default_value=os.path.join(bringup, 'params', 'nav2_params.yaml'),
            description='Parameters of Nav2'),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(bringup, 'launch', 'tb3_simulation_launch.py')),
            launch_arguments={'params_file': nav2_params}.items()),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(operation, 'launch', 'joy_launch.py')),
            launch_arguments={'use_sim_time': 'True'}.items()),
    ])
