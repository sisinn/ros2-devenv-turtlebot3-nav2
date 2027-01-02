# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Correct the scans of a turning LiDAR for the motion of the robot.

Turns /scan_raw into /scan, with /odom. It belongs to the robot, real or
simulated: whatever starts the LiDAR includes this, on the same computer.
"""

import math
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from tb3_operation import environment
import yaml


def start(context):
    path = environment.chosen(context, 'sensor_model') / 'config' / 'lidar.yaml'
    if not path.is_file():
        # These sensors publish /scan by themselves
        return []
    lidar = yaml.safe_load(path.read_text())
    # The config is for the real LDS-03 too. Only what differs by LiDAR comes from here.
    config = os.path.join(get_package_share_directory('ros2_deskew_laser_scan'),
                          'config', 'lds_03.yaml')
    parameters = {
        'use_sim_time': LaunchConfiguration('use_sim_time'),
        'deskewed_scan_fixed_size': lidar['samples'],
        'stamp_at_end': lidar['stamp_at_end'],
        'deskew_from_scan.clockwise': lidar['reversed'],
        # The reading that is measured first: the last one or the first
        'deskew_from_scan.scan_start_angle': math.tau if lidar['reversed'] else 0.0,
    }
    return [Node(package='ros2_deskew_laser_scan', executable='ros2_deskew_laser_scan_node',
                 output='screen', parameters=[config, parameters])]


def generate_launch_description():
    return LaunchDescription([
        environment.argument('sensor_model'),
        DeclareLaunchArgument('use_sim_time', default_value='False',
                              description='Take the time from the simulation'),
        OpaqueFunction(function=start),
    ])
