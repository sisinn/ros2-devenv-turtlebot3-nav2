#!/usr/bin/env python3
# Copyright 2027 sisinn
# SPDX-License-Identifier: Apache-2.0
"""Tell the loopback simulator where the robot starts, until it moves from there on.

Its first /odom shows that it got the position. Then this ends.
"""

from geometry_msgs.msg import PoseWithCovarianceStamped
from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import ExternalShutdownException


def main():
    rclpy.init()
    node = rclpy.create_node('start_pose')
    msg = PoseWithCovarianceStamped()
    msg.header.frame_id = 'map'
    msg.pose.pose.position.x = node.declare_parameter('x', 0.0).value
    msg.pose.pose.position.y = node.declare_parameter('y', 0.0).value
    msg.pose.pose.orientation.w = 1.0
    publisher = node.create_publisher(PoseWithCovarianceStamped, 'initialpose', 10)
    received = rclpy.Future()

    def on_odom(_msg):
        if not received.done():
            received.set_result(True)

    node.create_subscription(Odometry, 'odom', on_odom, 10)
    try:
        while not received.done():
            msg.header.stamp = node.get_clock().now().to_msg()
            publisher.publish(msg)
            rclpy.spin_until_future_complete(node, received, timeout_sec=0.5)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
