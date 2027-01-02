// Copyright 2027 sisinn
// SPDX-License-Identifier: Apache-2.0
// Publishes /odom and its TF from /odom_wheels and /imu, in the place of
// turtlebot3_node on the real robot. Without /imu, it publishes nothing, as there.
#include <cmath>
#include <memory>

#include "geometry_msgs/msg/transform_stamped.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/imu.hpp"
#include "tb3_gazebo/imu_odometry.hpp"
#include "tf2_ros/transform_broadcaster.hpp"

namespace
{

double yaw_of(const geometry_msgs::msg::Quaternion & q)
{
  return std::atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z));
}

class ImuOdometryNode : public rclcpp::Node
{
public:
  ImuOdometryNode()
  : Node("imu_odometry"), broadcaster_(*this),
    publisher_(create_publisher<nav_msgs::msg::Odometry>("odom", 10))
  {
    // Enough for a quarter of a second
    imu_ = create_subscription<sensor_msgs::msg::Imu>(
      "imu", 50, [this](sensor_msgs::msg::Imu::ConstSharedPtr msg) {
        odometry_.add_imu(rclcpp::Time(msg->header.stamp).seconds(), yaw_of(msg->orientation));
        publish();
      });
    wheels_ = create_subscription<nav_msgs::msg::Odometry>(
      "odom_wheels", 10, [this](nav_msgs::msg::Odometry::ConstSharedPtr msg) {
        const auto & pose = msg->pose.pose;
        odometry_.add_wheels(
          {rclcpp::Time(msg->header.stamp).seconds(), pose.position.x, pose.position.y,
            yaw_of(pose.orientation)});
        // The names of the frames and the covariances stay those of the wheels
        latest_ = msg;
        if (odometry_.waiting() > 30) {
          RCLCPP_WARN_THROTTLE(
            get_logger(), *get_clock(), 5000, "No /imu, so there is no /odom either");
        }
        publish();
      });
  }

private:
  void publish()
  {
    while (const auto result = odometry_.next()) {
      nav_msgs::msg::Odometry msg = *latest_;
      msg.header.stamp = rclcpp::Time(std::llround(result->pose.time * 1e9));
      msg.pose.pose.position.x = result->pose.x;
      msg.pose.pose.position.y = result->pose.y;
      msg.pose.pose.orientation = geometry_msgs::msg::Quaternion();
      msg.pose.pose.orientation.z = std::sin(result->pose.yaw / 2.0);
      msg.pose.pose.orientation.w = std::cos(result->pose.yaw / 2.0);
      msg.twist.twist.linear.x = result->linear;
      msg.twist.twist.angular.z = result->angular;
      publisher_->publish(msg);

      geometry_msgs::msg::TransformStamped transform;
      transform.header = msg.header;
      transform.child_frame_id = msg.child_frame_id;
      transform.transform.translation.x = result->pose.x;
      transform.transform.translation.y = result->pose.y;
      transform.transform.rotation = msg.pose.pose.orientation;
      broadcaster_.sendTransform(transform);
    }
  }

  tb3_gazebo::ImuOdometry odometry_;
  nav_msgs::msg::Odometry::ConstSharedPtr latest_;
  tf2_ros::TransformBroadcaster broadcaster_;
  rclcpp::Publisher<nav_msgs::msg::Odometry>::SharedPtr publisher_;
  rclcpp::Subscription<sensor_msgs::msg::Imu>::SharedPtr imu_;
  rclcpp::Subscription<nav_msgs::msg::Odometry>::SharedPtr wheels_;
};

}  // namespace

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<ImuOdometryNode>());
  rclcpp::shutdown();
  return 0;
}
