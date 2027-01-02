# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Start Gazebo with the chosen world, body and sensors.

Nothing drives the robot yet. manual_launch.py and nav2_launch.py include this.
"""

import math
import os
import tempfile

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (AppendEnvironmentVariable, DeclareLaunchArgument, ExecuteProcess,
                            OpaqueFunction, RegisterEventHandler)
from launch.conditions import IfCondition
from launch.event_handlers import OnShutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from tb3_operation import environment
import xacro
import yaml


def bridge(name, **settings):
    return Node(package='ros_gz_bridge', executable='parameter_bridge', name=name,
                output='screen', **settings)


def deskew(sensor):
    """Return the node that corrects the scans of a turning LiDAR for the motion of the robot."""
    path = sensor / 'config' / 'lidar.yaml'
    if not path.is_file():
        # These sensors publish /scan by themselves
        return []
    lidar = yaml.safe_load(path.read_text())
    # The config is for the real LDS-03 too. Only what differs by LiDAR comes from here.
    config = os.path.join(get_package_share_directory('ros2_deskew_laser_scan'),
                          'config', 'lds_03.yaml')
    parameters = {
        'use_sim_time': True,
        'deskewed_scan_fixed_size': lidar['samples'],
        'stamp_at_end': lidar['stamp_at_end'],
        'deskew_from_scan.clockwise': lidar['reversed'],
        # The reading that is measured first: the last one or the first
        'deskew_from_scan.scan_start_angle': math.tau if lidar['reversed'] else 0.0,
    }
    return [Node(package='ros2_deskew_laser_scan', executable='ros2_deskew_laser_scan_node',
                 output='screen', parameters=[config, parameters])]


def start(context):
    world_folder = environment.chosen(context, 'world_model')
    body = environment.chosen(context, 'body_model')
    sensor = environment.chosen(context, 'sensor_model')
    world = environment.load_world(world_folder.name)
    headless = IfCondition(LaunchConfiguration('headless')).evaluate(context)

    def expand(path, **arguments):
        return xacro.process_file(str(path), mappings=arguments).toxml()

    camera = IfCondition(LaunchConfiguration('use_camera')).evaluate(context)
    correct = IfCondition(LaunchConfiguration('deskew')).evaluate(context)
    robot = expand(
        os.path.join(get_package_share_directory('tb3_operation'), 'urdf', 'robot.urdf.xacro'),
        body_folder=str(body), sensor_folder=str(sensor), use_camera=str(camera),
        # Without the correction, the distorted scans are what Nav2 gets
        scan_topic='/scan_raw' if correct else '/scan')

    # Gazebo takes a world only as a file. It is complete before Gazebo starts:
    # with an incomplete one, Gazebo would end at once.
    handle, world_sdf = tempfile.mkstemp(prefix='world_', suffix='.sdf')
    with os.fdopen(handle, 'w') as file:
        file.write(expand(world_folder / 'world.sdf.xacro', headless=str(headless)))

    # For package://, Gazebo needs the folders that contain the packages
    shares = [os.path.join(prefix, 'share')
              for prefix in os.environ['AMENT_PREFIX_PATH'].split(os.pathsep)]
    x, y = world['start']
    actions = [
        RegisterEventHandler(OnShutdown(
            on_shutdown=[OpaqueFunction(function=lambda _: os.remove(world_sdf))])),
        AppendEnvironmentVariable('GZ_SIM_RESOURCE_PATH',
                                  os.pathsep.join(world['model_paths'] + shares)),
        ExecuteProcess(cmd=['gz', 'sim', '-r', '-s', world_sdf], output='screen'),
        Node(package='ros_gz_sim', executable='create', output='screen',
             arguments=['-name', environment.ROBOT,
                        '-string', robot,
                        '-x', str(x), '-y', str(y), '-z', '0.01']),
        bridge('clock_bridge', arguments=['/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock']),
        *(bridge(name, parameters=[{'config_file': str(folder / 'config' / 'bridge.yaml'),
                                    'expand_gz_topic_names': True, 'use_sim_time': True}])
          for name, folder in (('body_bridge', body), ('sensor_bridge', sensor))),
        *(deskew(sensor) if correct else []),
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             output='screen',
             parameters=[{'use_sim_time': True, 'robot_description': robot}]),
    ]
    if not headless:
        actions.append(ExecuteProcess(cmd=['gz', 'sim', '-g'], output='screen'))
    return actions


def generate_launch_description():
    return LaunchDescription([
        *map(environment.argument, environment.DEFAULTS),
        DeclareLaunchArgument('headless', default_value='True',
                              description='Do not show the window of Gazebo'),
        DeclareLaunchArgument('use_camera', default_value='False',
                              description='Simulate the camera of the sensor_model'),
        DeclareLaunchArgument('deskew', default_value='True',
                              description='Correct the scans for the motion during a turn of '
                                          'the LiDAR. Without it, /scan is as from the driver'),
        OpaqueFunction(function=start),
    ])
