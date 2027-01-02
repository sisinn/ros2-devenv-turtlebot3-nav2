// Copyright 2027 sisinn
// SPDX-License-Identifier: Apache-2.0
#include "tb3_gazebo/imu_odometry.hpp"

#include <cmath>

namespace tb3_gazebo
{
namespace
{

// Without an IMU, the oldest are dropped. About 3 s.
constexpr std::size_t kMaxWheels = 100;
constexpr std::size_t kMaxImu = 1000;

/// The shortest way from one heading to another
double turn(double from, double to)
{
  return std::remainder(to - from, 2.0 * M_PI);
}

}  // namespace

void ImuOdometry::add_imu(double time, double yaw)
{
  if (!imu_.empty() && time <= imu_.back().time) {
    return;
  }
  imu_.push_back({time, yaw});
  if (imu_.size() > kMaxImu) {
    imu_.pop_front();
  }
}

void ImuOdometry::add_wheels(const Pose & wheels)
{
  const double latest = wheels_.empty() ? last_wheels_.time : wheels_.back().time;
  if ((pose_ || !wheels_.empty()) && wheels.time <= latest) {
    return;
  }
  wheels_.push_back(wheels);
  if (wheels_.size() > kMaxWheels) {
    wheels_.pop_front();
  }
}

std::optional<Odometry> ImuOdometry::next()
{
  // From before the IMU started
  while (!wheels_.empty() && !imu_.empty() && wheels_.front().time < imu_.front().time) {
    wheels_.pop_front();
  }
  if (wheels_.empty() || imu_.empty() || imu_.back().time < wheels_.front().time) {
    return std::nullopt;
  }
  const Pose wheels = wheels_.front();
  wheels_.pop_front();

  // The heading at the time of the wheels, between two of the IMU
  while (imu_.size() > 1 && imu_[1].time <= wheels.time) {
    imu_.pop_front();
  }
  double yaw = imu_[0].yaw;
  if (imu_.size() > 1) {
    const double part = (wheels.time - imu_[0].time) / (imu_[1].time - imu_[0].time);
    yaw += part * turn(imu_[0].yaw, imu_[1].yaw);
  }

  Odometry result{wheels, 0.0, 0.0};
  if (pose_) {
    const double duration = wheels.time - last_wheels_.time;
    // Forward is along the middle between the headings that the wheels had
    const double wheel_middle = last_wheels_.yaw + turn(last_wheels_.yaw, wheels.yaw) / 2.0;
    const double distance = (wheels.x - last_wheels_.x) * std::cos(wheel_middle) +
      (wheels.y - last_wheels_.y) * std::sin(wheel_middle);
    const double turned = turn(last_yaw_, yaw);
    const double middle = pose_->yaw + turned / 2.0;
    result.pose = {wheels.time, pose_->x + distance * std::cos(middle),
      pose_->y + distance * std::sin(middle), turn(0.0, pose_->yaw + turned)};
    result.linear = distance / duration;
    result.angular = turned / duration;
  }
  pose_ = result.pose;
  last_wheels_ = wheels;
  last_yaw_ = yaw;
  return result;
}

}  // namespace tb3_gazebo
