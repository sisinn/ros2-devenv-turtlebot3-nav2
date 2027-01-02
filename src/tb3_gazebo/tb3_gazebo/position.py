# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Ask Gazebo where the robot really is."""

import re
import subprocess

from tb3_operation import environment


def real_position():
    """Return x and y of the robot in Gazebo."""
    out = subprocess.run(
        ['gz', 'model', '-m', environment.ROBOT, '-p'],
        capture_output=True, text=True, timeout=20, check=True).stdout
    # The first bracketed triple is the position, the second the orientation
    match = re.search(r'\[\s*([-\d.e]+)\s+([-\d.e]+)\s+([-\d.e]+)\s*\]', out)
    if match is None:
        raise RuntimeError(f'cannot read the pose from: {out!r}')
    return float(match[1]), float(match[2])
