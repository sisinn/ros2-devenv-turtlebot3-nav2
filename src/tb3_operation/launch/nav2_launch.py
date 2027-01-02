# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Start the robot on the chosen platform, and Nav2.

The arguments of the launch file of the platform work too, and those of
bringup_launch.py of nav2_bringup, except for those that are set here. To take
over by hand, use nav2_teleop_launch.py.
"""

import os
from pathlib import Path
import tempfile

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction,
                            RegisterEventHandler)
from launch.conditions import IfCondition
from launch.event_handlers import OnShutdown
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from tb3_operation import environment, platforms
from tb3_operation.rviz import with_camera
import yaml

BRINGUP = get_package_share_directory('nav2_bringup')


def include(package_share, file, **arguments):
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(package_share, 'launch', file)),
        launch_arguments=arguments.items())


def localized(context):
    return platforms.localized(LaunchConfiguration('platform').perform(context))


def check(context):
    """Stop before anything has started if the world cannot be used like this."""
    world = environment.load_world(LaunchConfiguration('world_model').perform(context))
    slam = IfCondition(LaunchConfiguration('slam')).evaluate(context)
    if slam and localized(context):
        raise ValueError('this platform takes its walls from the map, so slam:=True has '
                         'nothing to build one from')
    if not world['map'] and not slam:
        raise ValueError('world.yaml names no map. Build one with slam:=True')


def nav2(context):
    world = environment.load_world(LaunchConfiguration('world_model').perform(context))

    # First what is changed for every robot, then the part of the body and the sensors
    with open(LaunchConfiguration('params_file').perform(context)) as file:
        params = yaml.safe_load(file)
    for folder in (Path(get_package_share_directory('tb3_operation')),
                   environment.chosen(context, 'body_model'),
                   environment.chosen(context, 'sensor_model')):
        changes = folder / 'config' / 'nav2.yaml'
        environment.merge(params, yaml.safe_load(changes.read_text()) or {})
    if IfCondition(LaunchConfiguration('slam')).evaluate(context):
        environment.merge(params, environment.slam_costmap(world))
    # Only a parameter is changed. With SetRemap for a single node, the global
    # costmap no longer received the map.
    environment.merge(params, {'collision_monitor': {'ros__parameters': {
        'cmd_vel_out_topic': LaunchConfiguration('cmd_vel_out_topic').perform(context)
        or platforms.nav2_speed_topic(context)}}})
    handle, params_file = tempfile.mkstemp(prefix='nav2_', suffix='.yaml')
    with os.fdopen(handle, 'w') as file:
        yaml.safe_dump(params, file)

    # Without AMCL, the map still has to be there
    position = ({'use_localization': 'False', 'serve_static_map': 'True'}
                if localized(context) else {})
    return [
        RegisterEventHandler(OnShutdown(
            on_shutdown=[OpaqueFunction(function=lambda _: os.remove(params_file))])),
        include(BRINGUP, 'bringup_launch.py',
                use_sim_time=LaunchConfiguration('use_sim_time'), params_file=params_file,
                map=world['map'], graph=world['graph'],
                use_keepout_zones='False', use_speed_zones='False', **position),
    ]


def rviz(context):
    if not IfCondition(LaunchConfiguration('use_rviz')).evaluate(context):
        return []
    view, actions = with_camera(
        context, os.path.join(BRINGUP, 'rviz', 'nav2_default_view.rviz'))
    # Its default namespace is not empty, and would apply to Nav2 after it too
    return [*actions, include(BRINGUP, 'rviz_launch.py',
                              use_sim_time=LaunchConfiguration('use_sim_time'),
                              rviz_config=view, namespace='')]


def generate_launch_description():
    return LaunchDescription([
        *platforms.arguments(),
        *map(environment.argument, environment.DEFAULTS),
        DeclareLaunchArgument('use_camera', default_value='False',
                              description='Use the camera of the sensor_model, and show it'),
        DeclareLaunchArgument('slam', default_value='False',
                              description='Build the map while driving'),
        DeclareLaunchArgument('use_rviz', default_value='True',
                              description='Show the robot and the map in RViz'),
        DeclareLaunchArgument(
            'params_file',
            default_value=os.path.join(BRINGUP, 'params', 'nav2_params.yaml'),
            description='Parameters of Nav2, before config/nav2.yaml, the body and '
                        'the sensors replace some'),
        DeclareLaunchArgument('cmd_vel_out_topic', default_value='',
                              description='Where Nav2 sends its speed. By default, what the '
                                          'platform needs'),
        OpaqueFunction(function=check),
        OpaqueFunction(function=platforms.start),
        OpaqueFunction(function=rviz),
        OpaqueFunction(function=nav2),
    ])
