#!/usr/bin/env python3
# Copyright 2026 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Send a speed of zero to twist_mux all the time, as its lowest priority.

The robot keeps its last speed when nothing new arrives, and twist_mux sends
nothing when its inputs fall silent. With this input, zero is what is left.
"""

from geometry_msgs.msg import TwistStamped
import rclpy
from rclpy.executors import ExternalShutdownException

# Well within the timeout in teleop.yaml
RATE_HZ = 10


def main():
    rclpy.init()
    node = rclpy.create_node('cmd_vel_stop')
    publisher = node.create_publisher(TwistStamped, 'cmd_vel_stop', 10)

    def publish():
        msg = TwistStamped()
        msg.header.stamp = node.get_clock().now().to_msg()
        publisher.publish(msg)

    node.create_timer(1 / RATE_HZ, publish)
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
