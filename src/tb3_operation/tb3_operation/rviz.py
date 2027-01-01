# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Add the camera to a view of RViz when it is simulated."""

import os
from pathlib import Path
import tempfile

from ament_index_python.packages import get_package_share_directory
from launch.actions import OpaqueFunction, RegisterEventHandler
from launch.conditions import IfCondition
from launch.event_handlers import OnShutdown
from launch.substitutions import LaunchConfiguration
import yaml


def with_camera(context, view):
    """Return the view to open, and the actions that it needs.

    Without use_camera, it is the given file. Otherwise it is a temporary copy,
    so what is saved in RViz is lost at the end.
    """
    if not IfCondition(LaunchConfiguration('use_camera')).evaluate(context):
        return view, []
    camera = Path(get_package_share_directory('tb3_operation')) / 'config' / 'camera.rviz'
    config = yaml.safe_load(Path(view).read_text())
    extra = yaml.safe_load(camera.read_text())
    config['Visualization Manager']['Displays'] += extra['Displays']
    # Without a layout of its own, a view makes room for the images by itself
    if 'QMainWindow State' in config['Window Geometry']:
        config['Window Geometry'].update(extra['Window Geometry'])
    handle, path = tempfile.mkstemp(prefix='view_', suffix='.rviz')
    with os.fdopen(handle, 'w') as file:
        yaml.safe_dump(config, file, sort_keys=False)
    return path, [RegisterEventHandler(OnShutdown(
        on_shutdown=[OpaqueFunction(function=lambda _: os.remove(path))]))]
