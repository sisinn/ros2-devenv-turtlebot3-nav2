// Copyright 2027 sisinn
// SPDX-License-Identifier: Apache-2.0
#ifndef TB3_GAZEBO__IMU_ODOMETRY_HPP_
#define TB3_GAZEBO__IMU_ODOMETRY_HPP_

#include <deque>
#include <optional>

namespace tb3_gazebo
{

/// Where the robot is at a time. [s], [m], [rad]
struct Pose
{
  double time;
  double x;
  double y;
  double yaw;
};

struct Odometry
{
  Pose pose;
  // [m/s], [rad/s]
  double linear;
  double angular;
};

/// Odometry that takes the distance from the wheels and the heading from the IMU.
///
/// It calculates like turtlebot3_node on the real robot with use_imu, which is the
/// default there.
class ImuOdometry
{
public:
  /// Add the heading of the IMU. Only its changes count, not where zero is.
  void add_imu(double time, double yaw);
  /// Add the odometry of the wheels alone.
  void add_wheels(const Pose & wheels);
  /// Return the next result, in the order of the wheels. There is none until the
  /// IMU has measured after the wheels.
  std::optional<Odometry> next();
  /// How many poses of the wheels wait for the IMU
  std::size_t waiting() const {return wheels_.size();}

private:
  struct Heading
  {
    double time;
    double yaw;
  };
  std::deque<Heading> imu_;
  std::deque<Pose> wheels_;
  // What the last result was made from
  Pose last_wheels_{};
  double last_yaw_{};
  std::optional<Pose> pose_;
};

}  // namespace tb3_gazebo

#endif  // TB3_GAZEBO__IMU_ODOMETRY_HPP_
