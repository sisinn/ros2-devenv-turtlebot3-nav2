# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Start what the robot runs on: a simulator, or nothing if it runs already.

A simulator with packages of its own has one that depends on this one, and not the
other way round. So this package also works where no simulator is built. Only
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
    # Where the launch file is
    package: str
    launch_file: str
    # It provides /clock
    simulated: bool
    # Python module with real_position(), if the robot can be elsewhere than Nav2 thinks
    position: str = ''
    # It tells where the robot is on the map, so nothing has to find that out. This
    # needs a map from before.
    localized: bool = False


NONE = 'none'
DEFAULT = 'gazebo'
PLATFORMS = {
    'gazebo': Platform('tb3_gazebo', 'simulation_launch.py', simulated=True,
                       position='tb3_gazebo.position'),
    'loopback': Platform('tb3_operation', 'loopback_launch.py', simulated=True,
                         localized=True),
}
NAMES = [NONE, *PLATFORMS]


def share(name):
    """Return the share folder of a platform, or raise an error that tells what is wrong."""
    try:
        return get_package_share_directory(PLATFORMS[name].package)
    except PackageNotFoundError:
        raise ValueError(f'platform "{name}" is not built: no package '
                         f'{PLATFORMS[name].package}. Use a PROFILE that contains it, or '
                         f'platform "{NONE}" if the robot runs already') from None


def simulated(name):
    return name != NONE and PLATFORMS[name].simulated


def localized(name):
    return name != NONE and PLATFORMS[name].localized


def position_source(name):
    """Return the function that tells where the robot really is, or None."""
    if name == NONE or not PLATFORMS[name].position:
        return None
    share(name)
    return import_module(PLATFORMS[name].position).real_position


def arguments():
    """Return the launch arguments that start() needs."""
    return [
        DeclareLaunchArgument('platform', default_value=DEFAULT, choices=NAMES,
                              description='What to start the robot on. With none, it has to '
                                          'run already'),
        DeclareLaunchArgument('use_sim_time', default_value='False',
                              description='Take the time from /clock. A simulator sets this '
                                          'to True by itself'),
    ]


def start(context):
    """Start the platform. What comes after this gets the right use_sim_time."""
    name = LaunchConfiguration('platform').perform(context)
    if name == NONE:
        return []
    launch_file = os.path.join(share(name), 'launch', PLATFORMS[name].launch_file)
    return [
        *([SetLaunchConfiguration('use_sim_time', 'True')] if simulated(name) else []),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(launch_file)),
    ]
