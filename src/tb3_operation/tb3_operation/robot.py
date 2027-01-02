# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Put the chosen sensors on the chosen body. The same for every platform."""

import os

from ament_index_python.packages import get_package_share_directory
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro


def description(body, sensor, **arguments):
    """Return the URDF of the robot. The arguments are those of robot.urdf.xacro."""
    path = os.path.join(
        get_package_share_directory('tb3_operation'), 'urdf', 'robot.urdf.xacro')
    return xacro.process_file(path, mappings={
        'body_folder': str(body), 'sensor_folder': str(sensor), **arguments}).toxml()


def state_publisher(urdf):
    """Return the node that publishes where the sensors are on the robot."""
    return Node(package='robot_state_publisher', executable='robot_state_publisher',
                output='screen',
                parameters=[{'use_sim_time': LaunchConfiguration('use_sim_time'),
                             'robot_description': urdf}])
