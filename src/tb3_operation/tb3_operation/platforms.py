# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Start what the robot runs on: a simulator, its drivers, or nothing if it runs already.

A platform with packages of its own has one that depends on this one, and not the
other way round. So this package also works where that is not built. Only
loopback is in here, because it is a part of Nav2.
"""

from importlib import import_module
import os
from typing import NamedTuple

from ament_index_python.packages import get_package_share_directory, PackageNotFoundError
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription,
                            SetLaunchConfiguration)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


class Platform(NamedTuple):
    # Where the launch file is. Empty if the robot is started in another way
    package: str = ''
    launch_file: str = ''
    # It provides /clock
    simulated: bool = False
    # joy_launch.py runs next to the robot, which has to stop when its link to Nav2 drops.
    # So Nav2 sends to cmd_vel_auto, and nobody else sends to cmd_vel.
    joy: bool = False
    # Python module with real_position(), if the robot can be elsewhere than Nav2 thinks
    position: str = ''
    # It tells where the robot is on the map, so nothing has to find that out. This
    # needs a map from before.
    localized: bool = False


NONE = 'none'
DEFAULT = 'gazebo'
PLATFORMS = {
    # Anything with the right topics
    NONE: Platform(),
    # The real robot, if this computer is the one in it
    'real': Platform('tb3_robot', 'robot_launch.py', joy=True),
    # The real robot, if it is another computer that runs robot_launch.py
    'remote': Platform(joy=True),
    'gazebo': Platform('tb3_gazebo', 'simulation_launch.py', simulated=True,
                       position='tb3_gazebo.position'),
    'loopback': Platform('tb3_operation', 'loopback_launch.py', simulated=True,
                         localized=True),
}
NAMES = list(PLATFORMS)


def share(name):
    """Return the share folder of a platform, or raise an error that tells what is wrong."""
    try:
        return get_package_share_directory(PLATFORMS[name].package)
    except PackageNotFoundError:
        raise ValueError(f'platform "{name}" is not built: no package '
                         f'{PLATFORMS[name].package}. Use a PROFILE that contains it, or '
                         f'platform "{NONE}" if the robot runs already') from None


def simulated(name):
    return PLATFORMS[name].simulated


def localized(name):
    return PLATFORMS[name].localized


def position_source(name):
    """Return the function that tells where the robot really is, or None."""
    if not PLATFORMS[name].position:
        return None
    share(name)
    return import_module(PLATFORMS[name].position).real_position


def nav2_speed_topic(context):
    """Return where Nav2 has to send its speed if nothing else was asked for."""
    name = LaunchConfiguration('platform').perform(context)
    return 'cmd_vel_auto' if PLATFORMS[name].joy else 'cmd_vel'


def joy(context):
    """Start what drives the robot by hand, unless the platform has it already."""
    if PLATFORMS[LaunchConfiguration('platform').perform(context)].joy:
        return []
    return [IncludeLaunchDescription(PythonLaunchDescriptionSource(os.path.join(
        get_package_share_directory('tb3_operation'), 'launch', 'joy_launch.py')))]


def arguments():
    """Return the launch arguments that start() needs."""
    return [
        DeclareLaunchArgument('platform', default_value=DEFAULT, choices=NAMES,
                              description='What to start the robot on. With none and '
                                          'remote, it has to run already'),
        DeclareLaunchArgument('use_sim_time', default_value='False',
                              description='Take the time from /clock. A simulator sets this '
                                          'to True by itself'),
    ]


def start(context):
    """Start the platform. What comes after this gets the right use_sim_time."""
    name = LaunchConfiguration('platform').perform(context)
    if not PLATFORMS[name].package:
        return []
    launch_file = os.path.join(share(name), 'launch', PLATFORMS[name].launch_file)
    return [
        *([SetLaunchConfiguration('use_sim_time', 'True')] if simulated(name) else []),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(launch_file)),
    ]
