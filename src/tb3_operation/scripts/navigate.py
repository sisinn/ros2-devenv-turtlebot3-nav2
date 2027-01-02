#!/usr/bin/env python3
# Copyright 2026 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Drive the robot through the goals of its world and check where it ends.

Nav2 reports success based on its own estimate of the position. This script
also asks the simulator for the real position, so a wrong estimate is noticed.
The exit code is 0 only if every goal is reached within the tolerance. Where
nothing else knows the real position, only the report of Nav2 counts.
"""

import argparse
import math
import signal
import subprocess
import sys
import time

from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped
from nav2_msgs.action import NavigateToPose
from nav2_simple_commander.robot_navigator import BasicNavigator
import rclpy
from rclpy.action import ActionClient
from tb3_operation import environment, platforms

TOLERANCE_M = 0.35
TIMEOUT_S = 90
STARTUP_S = 90
# Nav2 answers a request at once, so a longer silence means it got lost
ANSWER_S = 5
ATTEMPTS = 5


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


def connect(use_sim_time):
    """Return a new node for talking to Nav2 that uses the same time as Nav2.

    What connects while Nav2 is starting can stay cut off for good. So this is
    called late, and called again when nothing comes back.
    """
    nav = BasicNavigator()
    nav.set_parameters([rclpy.parameter.Parameter('use_sim_time', value=use_sim_time)])
    begin = time.monotonic()
    while nav.get_clock().now().nanoseconds == 0 and time.monotonic() - begin < ANSWER_S:
        rclpy.spin_once(nav, timeout_sec=0.2)
    return nav


def localize(x, y, use_sim_time):
    """Tell AMCL where the robot starts on the map, until it answers with a position."""
    for attempt in range(1, ATTEMPTS + 1):
        nav = connect(use_sim_time)
        for _ in range(10):
            nav.setInitialPose(pose(nav, x, y))
            begin = time.monotonic()
            while time.monotonic() - begin < 1:
                rclpy.spin_once(nav, timeout_sec=0.2)
                if nav.initial_pose_received:
                    return nav
        print(f'no answer from AMCL, attempt {attempt} of {ATTEMPTS}', flush=True)
        nav.destroy_node()
    sys.exit('AMCL did not accept the initial pose')


def pose(nav, x, y):
    msg = PoseStamped()
    msg.header.frame_id = 'map'
    msg.header.stamp = nav.get_clock().now().to_msg()
    msg.pose.position.x = x
    msg.pose.position.y = y
    msg.pose.orientation.w = 1.0
    return msg


def answer(nav, future, timeout=ANSWER_S):
    """Return the answer to a request, or None if it does not come in time."""
    rclpy.spin_until_future_complete(nav, future, timeout_sec=timeout)
    return future.result() if future.done() else None


def send_goal(nav, x, y):
    """Send a goal until Nav2 accepts it. Return its handle, or None.

    A client can stay without answers for good, see connect(). Sending again
    does not help, but a new client does, so every attempt uses its own. If Nav2
    did get the earlier goal, the new one replaces it.
    """
    for attempt in range(1, ATTEMPTS + 1):
        client = ActionClient(nav, NavigateToPose, 'navigate_to_pose')
        reason = 'no action server'
        if client.wait_for_server(timeout_sec=ANSWER_S):
            goal = NavigateToPose.Goal(pose=pose(nav, x, y))
            handle = answer(nav, client.send_goal_async(goal))
            if handle is not None and handle.accepted:
                return handle
            reason = 'no answer' if handle is None else 'rejected'
        print(f'goal not accepted ({reason}), attempt {attempt} of {ATTEMPTS}', flush=True)
        client.destroy()
        time.sleep(1)
    return None


def drive(nav, x, y):
    """Drive to a goal and return how it ended according to Nav2.

    BasicNavigator.goToPose() and cancelTask() are not used: like
    waitUntilNav2Active(), they wait for an answer without a timeout.
    """
    handle = send_goal(nav, x, y)
    if handle is None:
        return 'NOT_ACCEPTED'
    result = answer(nav, handle.get_result_async(), TIMEOUT_S)
    if result is None:
        answer(nav, handle.cancel_goal_async())
        return 'TIMEOUT'
    return {GoalStatus.STATUS_SUCCEEDED: 'SUCCEEDED',
            GoalStatus.STATUS_ABORTED: 'FAILED',
            GoalStatus.STATUS_CANCELED: 'CANCELED'}.get(result.status, 'UNKNOWN')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slam', action='store_true',
                        help='the map is built while driving')
    parser.add_argument('--world-model', default=environment.DEFAULTS['world_model'],
                        help='the same as for the launch file (default: %(default)s)')
    parser.add_argument('--platform', default=platforms.DEFAULT, choices=platforms.NAMES,
                        help='the same as for the launch file (default: %(default)s)')
    parser.add_argument('--use-sim-time', action='store_true',
                        help='take the time from /clock, as always with a simulator')
    args = parser.parse_args()
    localized = platforms.localized(args.platform)
    if args.slam and localized:
        parser.error(f'--slam does not work with platform "{args.platform}"')
    use_sim_time = args.use_sim_time or platforms.simulated(args.platform)
    try:
        world = environment.load_world(args.world_model)
        real_position = platforms.position_source(args.platform)
    except ValueError as error:
        parser.error(str(error))
    # In the coordinates of the world
    start, goals = world['start'], world['goals']

    # Last resort: end the process instead of waiting forever
    signal.alarm(2 * STARTUP_S + ATTEMPTS * (ANSWER_S + 10) + len(goals) * (TIMEOUT_S + 90))

    rclpy.init()
    # SLAM starts its map at the robot
    origin = start if args.slam else world['map_origin']
    if args.slam:
        wait_active('/slam_toolbox', activate=True)
        wait_active('/bt_navigator')
        nav = connect(use_sim_time)
    elif localized:
        wait_active('/bt_navigator')
        nav = connect(use_sim_time)
    else:
        # Nav2 finishes starting only when it knows the position
        wait_active('/amcl')
        nav = localize(start[0] - origin[0], start[1] - origin[1], use_sim_time)
        wait_active('/bt_navigator')

    failed = 0
    for x, y in goals:
        begin = time.monotonic()
        result = drive(nav, x - origin[0], y - origin[1])
        ok = result == 'SUCCEEDED'
        measured = ''
        if real_position:
            real = real_position()
            error = math.dist(real, (x, y))
            ok = ok and error <= TOLERANCE_M
            measured = f'real=({real[0]:.2f}, {real[1]:.2f}) error={error:.2f}m '
        failed += not ok
        print(f'{"OK" if ok else "NG"} goal=({x:.2f}, {y:.2f}) '
              f'{measured}time={time.monotonic() - begin:.0f}s nav2={result}', flush=True)
    rclpy.shutdown()
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
