#!/usr/bin/env python3
# Copyright 2026 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Drive the simulated TurtleBot3 through a few goals and check where it ends.

Nav2 reports success based on its own estimate of the position. This script
also asks Gazebo for the real position, so a wrong estimate is noticed. The exit
code is 0 only if every goal is reached within the tolerance.
"""

import argparse
import math
import re
import signal
import subprocess
import sys
import time

from geometry_msgs.msg import PoseStamped
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
import rclpy

MODEL = 'turtlebot3_waffle'
START = (-2.0, -0.5)
# In the coordinates of the Gazebo world: across the pillars and back
GOALS = [(0.55, -0.55), (0.0, 2.0), START]
TOLERANCE_M = 0.35
TIMEOUT_S = 90
STARTUP_S = 90


def real_position():
    """Return x and y of the robot in Gazebo."""
    out = subprocess.run(
        ['gz', 'model', '-m', MODEL, '-p'],
        capture_output=True, text=True, timeout=20, check=True).stdout
    # The first bracketed triple is the position, the second the orientation
    match = re.search(r'\[\s*([-\d.e]+)\s+([-\d.e]+)\s+([-\d.e]+)\s*\]', out)
    if match is None:
        raise RuntimeError(f'cannot read the pose from: {out!r}')
    return float(match[1]), float(match[2])


def lifecycle(*args):
    """Run "ros2 lifecycle" and return its output, or nothing on a timeout."""
    try:
        return subprocess.run(['ros2', 'lifecycle', *args], capture_output=True,
                              text=True, timeout=8).stdout.strip()
    except subprocess.TimeoutExpired:
        return ''


def wait_active(node, activate=False):
    """Wait until a lifecycle node is active, asking again when nothing comes back.

    BasicNavigator.waitUntilNav2Active() is not used: it waits without a timeout,
    and an answer can get lost while the nodes are still discovering each other.
    With activate, a node that stays inactive is activated from here. The launch
    file of slam_toolbox does not retry if it misses an answer.
    """
    inactive = 0
    begin = time.monotonic()
    while time.monotonic() - begin < STARTUP_S:
        state = lifecycle('get', node)
        if state.startswith('active'):
            return
        # Give the launch file a few seconds to do it by itself
        inactive = inactive + 1 if state.startswith('inactive') else 0
        if activate and inactive >= 3:
            print(f'{node} is stuck, activating it', flush=True)
            lifecycle('set', node, 'activate')
            inactive = 0
        time.sleep(1)
    sys.exit(f'{node} did not become active')


def set_initial_pose(nav):
    """Tell AMCL where the robot starts, until it answers with a position."""
    for _ in range(30):
        nav.setInitialPose(pose(nav, *START))
        begin = time.monotonic()
        while time.monotonic() - begin < 1:
            rclpy.spin_once(nav, timeout_sec=0.2)
            if nav.initial_pose_received:
                return
    sys.exit('AMCL did not accept the initial pose')


def pose(nav, x, y):
    msg = PoseStamped()
    msg.header.frame_id = 'map'
    msg.header.stamp = nav.get_clock().now().to_msg()
    msg.pose.position.x = x
    msg.pose.position.y = y
    msg.pose.orientation.w = 1.0
    return msg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slam', action='store_true',
                        help='the map is built while driving')
    args = parser.parse_args()

    # Last resort: end the process instead of waiting forever
    signal.alarm(2 * STARTUP_S + len(GOALS) * (TIMEOUT_S + 30))

    rclpy.init()
    nav = BasicNavigator()
    nav.set_parameters([rclpy.parameter.Parameter('use_sim_time', value=True)])
    # SLAM starts its map at the robot, the finished map uses the world origin
    origin = START if args.slam else (0.0, 0.0)
    if args.slam:
        wait_active('/slam_toolbox', activate=True)
    else:
        wait_active('/amcl')
        set_initial_pose(nav)
    wait_active('/bt_navigator')

    failed = 0
    for x, y in GOALS:
        begin = time.monotonic()
        nav.goToPose(pose(nav, x - origin[0], y - origin[1]))
        while not nav.isTaskComplete():
            if time.monotonic() - begin > TIMEOUT_S:
                nav.cancelTask()
                break
        result = nav.getResult()
        real = real_position()
        error = math.dist(real, (x, y))
        ok = result == TaskResult.SUCCEEDED and error <= TOLERANCE_M
        failed += not ok
        print(f'{"OK" if ok else "NG"} goal=({x:.2f}, {y:.2f}) '
              f'real=({real[0]:.2f}, {real[1]:.2f}) error={error:.2f}m '
              f'time={time.monotonic() - begin:.0f}s nav2={result.name}', flush=True)
    rclpy.shutdown()
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
