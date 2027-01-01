# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Find the world, the body and the sensors that were chosen.

Each is a folder in the package world_model, body_model or sensor_model.
"""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
import yaml

DEFAULTS = {
    'world_model': 'tb3_sandbox',
    'body_model': 'tb3_waffle',
    'sensor_model': 'tb3_waffle_kit',
}
# What a folder has to contain
FILES = {
    'world_model': ['world.sdf.xacro', 'world.yaml'],
    'body_model': ['urdf/body.urdf.xacro', 'config/bridge.yaml', 'config/nav2.yaml',
                   'config/teleop.yaml'],
    'sensor_model': ['urdf/sensors.urdf.xacro', 'config/calibration.yaml',
                     'config/bridge.yaml', 'config/nav2.yaml'],
}
# Name of the robot in Gazebo, whatever its body is
ROBOT = 'robot'


def find(kind, name):
    """Return the folder of a model, or raise an error that tells what is wrong."""
    share = Path(get_package_share_directory(kind))
    names = sorted(path.name for path in share.iterdir()
                   if (path / FILES[kind][0]).is_file())
    if not name or not (share / name).is_dir():
        raise ValueError(f'no {kind} "{name}". There are: {", ".join(names)}. '
                         'After adding a folder, build the package again')
    missing = [file for file in FILES[kind] if not (share / name / file).is_file()]
    if missing:
        raise ValueError(f'{kind} "{name}" lacks: {", ".join(missing)}')
    return share / name


def resolve(folder, path):
    """Return the full path of a file that world.yaml names."""
    if path.startswith('package://'):
        package, _, rest = path.removeprefix('package://').partition('/')
        return str(Path(get_package_share_directory(package)) / rest)
    return str(folder / path)


def load_world(name):
    """Return world.yaml with the full paths of its files."""
    folder = find('world_model', name)
    world = yaml.safe_load((folder / 'world.yaml').read_text())
    for key in ('map', 'graph'):
        world[key] = resolve(folder, world[key]) if world.get(key) else ''
    world['model_paths'] = [resolve(folder, path) for path in world.get('model_paths', [])]
    return world


def merge(base, changes):
    """Put nested changes into base. A list replaces the whole list."""
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            merge(base[key], value)
        else:
            base[key] = value
    return base


def argument(kind):
    """Return the launch argument that chooses a model."""
    return DeclareLaunchArgument(kind, default_value=DEFAULTS[kind],
                                 description=f'Folder in the package {kind}')


def chosen(context, kind):
    """Return the folder of the model that the launch argument chose."""
    return find(kind, LaunchConfiguration(kind).perform(context))
