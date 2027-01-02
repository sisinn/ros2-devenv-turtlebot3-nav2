# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Start the small simulator of Nav2, which has neither physics nor a window.

The robot moves exactly as it is told, also through walls. Its scans come from the
map, and it knows where it is. It is for trying Nav2, not the sensors.
"""

import math

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import LifecycleNode, Node
from tb3_operation import environment, robot
import yaml


def lidar(sensor):
    """Return the parameters for the LiDAR of the sensors, as far as it tells them."""
    path = sensor / 'config' / 'lidar.yaml'
    if not path.is_file():
        return {}
    config = yaml.safe_load(path.read_text())
    return {
        'scan_publish_dur': 1 / config['scan_rate'],
        'scan_range_min': config['range_min'],
        'scan_range_max': config['range_max'],
        'scan_angle_increment': math.tau / config['samples'],
        'scan_noise_std': config['noise_far'],
    }


def start(context):
    body = environment.chosen(context, 'body_model')
    sensor = environment.chosen(context, 'sensor_model')
    world = environment.load_world(LaunchConfiguration('world_model').perform(context))
    sim_time = {'use_sim_time': LaunchConfiguration('use_sim_time')}
    return [
        LifecycleNode(package='nav2_loopback_sim', executable='loopback_simulator',
                      name='loopback_simulator', namespace='', output='screen', autostart=True,
                      parameters=[sim_time, {'update_duration': 0.02, **lidar(sensor)}]),
        # It does not move before it is told where it is
        Node(package='tb3_operation', executable='start_pose.py', output='screen',
             parameters=[sim_time, {
                 'x': float(world['start'][0] - world['map_origin'][0]),
                 'y': float(world['start'][1] - world['map_origin'][1])}]),
        # The wheels do not turn, but RViz needs them somewhere
        Node(package='joint_state_publisher', executable='joint_state_publisher',
             output='screen', parameters=[sim_time]),
        robot.state_publisher(robot.description(body, sensor)),
    ]


def generate_launch_description():
    return LaunchDescription([
        *map(environment.argument, environment.DEFAULTS),
        DeclareLaunchArgument('use_sim_time', default_value='True',
                              description='Take the time from the simulator'),
        OpaqueFunction(function=start),
    ])
