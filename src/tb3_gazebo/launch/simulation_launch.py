# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Start Gazebo with the chosen world, body and sensors.

Nothing drives the robot yet. manual_launch.py and nav2_launch.py of
tb3_operation include this with platform:=gazebo.
"""

import os
import tempfile

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (AppendEnvironmentVariable, DeclareLaunchArgument, ExecuteProcess,
                            IncludeLaunchDescription, OpaqueFunction, RegisterEventHandler)
from launch.conditions import IfCondition
from launch.event_handlers import OnShutdown
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from tb3_operation import environment
import xacro
import yaml


def bridge(name, **settings):
    return Node(package='ros_gz_bridge', executable='parameter_bridge', name=name,
                output='screen', **settings)


def deskew():
    """Return what corrects the scans. It is the same as for a real robot."""
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            get_package_share_directory('tb3_operation'), 'launch', 'deskew_launch.py')),
        launch_arguments={'use_sim_time': 'True'}.items())


def has_imu(sensor):
    topics = yaml.safe_load((sensor / 'config' / 'bridge.yaml').read_text()) or []
    return any(topic.get('ros_topic_name', topic.get('topic_name', '')).strip('/') == 'imu'
               for topic in topics)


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
    # Like the real robot, which takes the heading from its IMU. Then the odometry of
    # Gazebo, from the wheels alone, is only the input.
    imu_odometry = (IfCondition(LaunchConfiguration('imu_odometry')).evaluate(context)
                    and has_imu(sensor))
    wheels = [('odom', 'odom_wheels'), ('tf', 'odom_wheels/tf')] if imu_odometry else []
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
    models = [environment.resolve(world_folder, path) for path in world.get('model_paths', [])]
    x, y = world['start']
    actions = [
        RegisterEventHandler(OnShutdown(
            on_shutdown=[OpaqueFunction(function=lambda _: os.remove(world_sdf))])),
        AppendEnvironmentVariable('GZ_SIM_RESOURCE_PATH',
                                  os.pathsep.join(models + shares)),
        ExecuteProcess(cmd=['gz', 'sim', '-r', '-s', world_sdf], output='screen'),
        Node(package='ros_gz_sim', executable='create', output='screen',
             arguments=['-name', environment.ROBOT,
                        '-string', robot,
                        '-x', str(x), '-y', str(y), '-z', '0.01']),
        bridge('clock_bridge', arguments=['/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock']),
        *(bridge(name, parameters=[{'config_file': str(folder / 'config' / 'bridge.yaml'),
                                    'expand_gz_topic_names': True, 'use_sim_time': True}],
                 remappings=remappings)
          for name, folder, remappings in (('body_bridge', body, wheels),
                                           ('sensor_bridge', sensor, []))),
        *([Node(package='tb3_gazebo', executable='imu_odometry_node', output='screen',
                parameters=[{'use_sim_time': True}])] if imu_odometry else []),
        *([deskew()] if correct else []),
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
        DeclareLaunchArgument('imu_odometry', default_value='True',
                              description='Take the heading of /odom from the IMU, like the '
                                          'real robot. Without it, from the wheels'),
        OpaqueFunction(function=start),
    ])
