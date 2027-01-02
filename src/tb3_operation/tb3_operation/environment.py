# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Find the world, the body and the sensors that were chosen.

Each is a folder in a package of model-definition-turtlebot3-nav2. The names of
the folders are those of the launch arguments, whatever package they are in.

Finding and reading them is done by model_definition, a package of the same repository
that other simulations use too. Here is what only ROS and its launch files need.
"""

from math import ceil

from ament_index_python.packages import get_package_share_directory
from ament_index_python.resources import get_resources
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
import model_definition

DEFAULTS = {
    'world_model': 'tb3_sandbox',
    'body_model': 'tb3_waffle',
    'sensor_model': 'tb3_waffle_kit',
}
# What a folder has to contain. What has the first of them counts as a model.
FILES = {
    'world_model': ['world.sdf.xacro', 'world.yaml'],
    'body_model': ['urdf/body.urdf.xacro', 'config/bridge.yaml', 'config/nav2.yaml',
                   'config/teleop.yaml', 'config/drive.yaml'],
    'sensor_model': ['urdf/sensors.urdf.xacro', 'config/calibration.yaml',
                     'config/bridge.yaml', 'config/nav2.yaml', 'config/imu.yaml'],
}
# Name of the robot in a simulator, whatever its body is
ROBOT = 'robot'


def find(kind, name):
    """Return the folder of a model, or raise an error that tells what is wrong."""
    # A package says with this resource which kind of models its folders are
    shares = [get_package_share_directory(package) for package in get_resources(kind)]
    return model_definition.find(shares, kind, name, FILES[kind],
                                 hint='After adding a folder, build its package')


def resolve(folder, path):
    """Return the full path of a file that world.yaml names."""
    return model_definition.resolve(folder, path, get_package_share_directory)


def load_world(name):
    """Return world.yaml with the full paths of its map and graph.

    The model_paths stay as they are: they can be in packages of a simulator, which
    are only there if it is built.
    """
    return model_definition.load_world(find('world_model', name), get_package_share_directory)


def slam_costmap(world):
    """Return the parameters that fix the size of the global costmap during SLAM.

    By default it takes the size of the map, and forgets every obstacle when that
    changes. The LiDAR soon sees its obstacles again. What only the camera sees
    would stay forgotten until the robot faces it, and Nav2 would plan through it.
    """
    if not world.get('bounds'):
        return {}
    left, bottom, right, top = world['bounds']
    # SLAM starts its map at the robot
    x, y = world['start']
    return {'global_costmap': {'global_costmap': {'ros__parameters': {
        # Nav2 takes only whole meters for the size
        'width': ceil(right - left), 'height': ceil(top - bottom),
        'origin_x': float(left - x), 'origin_y': float(bottom - y),
        'static_layer': {'resize_master': False}}}}}


def merge(base, changes):
    """Put nested changes into base. A list replaces the whole list."""
    return model_definition.merge(base, changes)


def argument(kind):
    """Return the launch argument that chooses a model."""
    return DeclareLaunchArgument(kind, default_value=DEFAULTS[kind],
                                 description=f'Name of a folder below {kind}/')


def chosen(context, kind):
    """Return the folder of the model that the launch argument chose."""
    return find(kind, LaunchConfiguration(kind).perform(context))
