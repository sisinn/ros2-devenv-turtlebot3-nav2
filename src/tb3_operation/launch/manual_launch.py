# Copyright 2026 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Start the simulation and drive the robot only by hand, without Nav2.

Starts Gazebo, the robot and joy_launch.py. joy.py provides /joy. To take over
from Nav2 instead, use nav2_teleop_launch.py.
"""

import os
import tempfile

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription,
                            OpaqueFunction, RegisterEventHandler)
from launch.conditions import IfCondition, UnlessCondition
from launch.event_handlers import OnProcessExit, OnShutdown
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    sim = get_package_share_directory('nav2_minimal_tb3_sim')
    operation = get_package_share_directory('tb3_operation')
    headless = LaunchConfiguration('headless')

    with open(os.path.join(sim, 'urdf', 'turtlebot3_waffle.urdf')) as urdf:
        robot_description = urdf.read()

    # Gazebo does not read xacro, so the world goes through a temporary file
    handle, world = tempfile.mkstemp(prefix='tb3_', suffix='.sdf')
    os.close(handle)
    make_world = ExecuteProcess(
        cmd=['xacro', '-o', world, ['headless:=', headless],
             os.path.join(sim, 'worlds', 'tb3_sandbox.sdf.xacro')],
        output='screen')
    gazebo = [
        ExecuteProcess(cmd=['gz', 'sim', '-r', '-s', world], output='screen'),
        ExecuteProcess(cmd=['gz', 'sim', '-g'], output='screen',
                       condition=UnlessCondition(headless)),
    ]

    return LaunchDescription([
        DeclareLaunchArgument('headless', default_value='True',
                              description='Do not show the window of Gazebo'),
        DeclareLaunchArgument('use_rviz', default_value='True',
                              description='Show the robot and its laser scan in RViz'),
        # Puts the robot into Gazebo and connects its topics. It also tells
        # Gazebo where the models are, so it comes first.
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(sim, 'launch', 'spawn_tb3.launch.py'))),
        # Gazebo ends at once if the world is not complete yet
        RegisterEventHandler(OnProcessExit(target_action=make_world, on_exit=gazebo)),
        make_world,
        RegisterEventHandler(OnShutdown(
            on_shutdown=[OpaqueFunction(function=lambda _: os.remove(world))])),
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             output='screen',
             parameters=[{'use_sim_time': True, 'robot_description': robot_description}]),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(operation, 'launch', 'joy_launch.py')),
            launch_arguments={'use_sim_time': 'True'}.items()),
        Node(package='rviz2', executable='rviz2', output='screen',
             arguments=['-d', os.path.join(operation, 'config', 'manual.rviz')],
             parameters=[{'use_sim_time': True}],
             condition=IfCondition(LaunchConfiguration('use_rviz'))),
    ])
