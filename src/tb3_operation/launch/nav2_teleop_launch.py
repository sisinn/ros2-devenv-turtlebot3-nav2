# Copyright 2026 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Start the simulation with Nav2 so that a joypad can take over from it.

Takes the same arguments as nav2_launch.py. joy_launch.py has the part that does
not need Nav2.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource


def generate_launch_description():
    launch = os.path.join(get_package_share_directory('tb3_operation'), 'launch')
    return LaunchDescription([
        # Nav2 sends its speed to twist_mux instead of the robot
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(launch, 'nav2_launch.py')),
            launch_arguments={'cmd_vel_out_topic': 'cmd_vel_auto'}.items()),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(launch, 'joy_launch.py')),
            launch_arguments={'use_sim_time': 'True'}.items()),
    ])
