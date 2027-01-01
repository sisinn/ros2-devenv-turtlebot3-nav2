#!/usr/bin/env python3
# Copyright 2026 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Publish /joy from a joypad, or from the keyboard when there is no joypad.

The keyboard stands in for the left stick and the two shoulder buttons, so
everything behind /joy is the same in both cases.
"""

import argparse
import os
import select
import signal
import sys
import termios
import time
import tty

import rclpy
from rclpy.parameter import Parameter
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import Joy

RATE_HZ = 20
# Numbers as in teleop.yaml. Left and up are positive, as in joy_linux.
AXES, BUTTONS = 6, 11
STICK_X, STICK_Y = 0, 1
ENABLE, TURBO = 4, 5
STICK = {
    'u': (1.0, 1.0), 'i': (0.0, 1.0), 'o': (-1.0, 1.0),
    'j': (1.0, 0.0), 'l': (-1.0, 0.0),
    'm': (1.0, -1.0), ',': (0.0, -1.0), '.': (-1.0, -1.0),
}
SHIFTED = {'<': ',', '>': '.'}
# A terminal does not tell when a key is released, only that it stops repeating.
# The first repeat takes longer than the others.
FIRST_REPEAT_S = 0.6
REPEAT_S = 0.2

HELP = """\
No joypad: the keyboard acts as one. Hold a key to drive, release it to stop.

   u  i  o      left stick, together with the enable button (LB)
   j     l
   m  ,  .      with Shift: the turbo button (RB)

   any other key: release at once      Ctrl+C: quit
"""


def joy_state(key):
    """Return the axes and buttons for a key, or a released joypad for others."""
    axes, buttons = [0.0] * AXES, [0] * BUTTONS
    lower = SHIFTED.get(key, key.lower())
    if lower in STICK:
        axes[STICK_X], axes[STICK_Y] = STICK[lower]
        buttons[TURBO if key != lower else ENABLE] = 1
    return axes, buttons


def run_keyboard(use_sim_time):
    if not sys.stdin.isatty():
        sys.exit('the keyboard needs a terminal')
    # Ctrl+C must leave time to send the released state. It only sets a flag,
    # because it arrives twice: "ros2 run" passes it on as well.
    stop = False

    def on_sigint(_signum, _frame):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGINT, on_sigint)
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node('joy_keyboard', parameter_overrides=[
        Parameter('use_sim_time', value=use_sim_time)])
    publisher = node.create_publisher(Joy, 'joy', 10)

    def publish(key):
        msg = Joy()
        msg.header.stamp = node.get_clock().now().to_msg()
        msg.header.frame_id = 'joy'
        msg.axes, msg.buttons = joy_state(key)
        publisher.publish(msg)

    stdin = sys.stdin.fileno()
    settings = termios.tcgetattr(stdin)
    print(HELP, flush=True)
    key, release_at = '', 0.0
    try:
        tty.setcbreak(stdin)
        while not stop:
            begin = time.monotonic()
            rclpy.spin_once(node, timeout_sec=0)
            if select.select([stdin], [], [], 0)[0]:
                data = os.read(stdin, 1024)
                if not data:    # the terminal is gone
                    break
                pressed = data.decode(errors='replace')[-1]
                release_at = begin + (REPEAT_S if pressed == key else FIRST_REPEAT_S)
                key = pressed
            elif begin >= release_at:
                key = ''
            publish(key)
            time.sleep(max(0.0, begin + 1 / RATE_HZ - time.monotonic()))
    finally:
        termios.tcsetattr(stdin, termios.TCSADRAIN, settings)
        publish('')
        node.destroy_node()
        rclpy.shutdown()


def run_joypad(device, use_sim_time):
    if not os.access(device, os.R_OK):
        sys.exit(f'no permission to read {device}: join the group that owns it, '
                 'or use --keyboard')
    print(f'joypad: {device}', flush=True)
    os.execvp('ros2', [
        'ros2', 'run', 'joy_linux', 'joy_linux_node', '--ros-args',
        '-p', f'dev:={device}', '-p', f'autorepeat_rate:={RATE_HZ}.0',
        '-p', 'deadzone:=0.1', '-p', f'use_sim_time:={str(use_sim_time).lower()}'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', default='/dev/input/js0')
    parser.add_argument('--keyboard', action='store_true',
                        help='use the keyboard even if there is a joypad')
    parser.add_argument('--use-sim-time', action=argparse.BooleanOptionalAction,
                        default=False,
                        help='take the time from the simulation')
    args = parser.parse_args()
    if args.keyboard or not os.path.exists(args.device):
        run_keyboard(args.use_sim_time)
    else:
        run_joypad(args.device, args.use_sim_time)


if __name__ == '__main__':
    main()
