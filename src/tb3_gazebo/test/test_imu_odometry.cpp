// Copyright 2027 sisinn
// SPDX-License-Identifier: Apache-2.0
#include <cmath>

#include "gtest/gtest.h"
#include "tb3_gazebo/imu_odometry.hpp"

using tb3_gazebo::ImuOdometry;

TEST(ImuOdometry, WaitsForTheImu)
{
  ImuOdometry odometry;
  odometry.add_wheels({1.0, 0.0, 0.0, 0.0});
  EXPECT_FALSE(odometry.next());
  odometry.add_imu(0.99, 0.0);
  EXPECT_FALSE(odometry.next());
  odometry.add_imu(1.01, 0.0);
  ASSERT_TRUE(odometry.next());
  EXPECT_FALSE(odometry.next());
}

TEST(ImuOdometry, DropsWheelsFromBeforeTheImu)
{
  ImuOdometry odometry;
  odometry.add_wheels({1.0, 0.0, 0.0, 0.0});
  odometry.add_wheels({2.0, 0.5, 0.0, 0.0});
  odometry.add_imu(1.5, 0.0);
  odometry.add_imu(2.5, 0.0);
  const auto result = odometry.next();
  ASSERT_TRUE(result);
  // It starts where the wheels are by then
  EXPECT_DOUBLE_EQ(result->pose.time, 2.0);
  EXPECT_DOUBLE_EQ(result->pose.x, 0.5);
}

TEST(ImuOdometry, HeadingComesFromTheImuAndDistanceFromTheWheels)
{
  ImuOdometry odometry;
  // The IMU starts at any heading. The wheels slip: they report no turn.
  odometry.add_imu(0.0, 1.0);
  odometry.add_imu(1.0, 1.0 + M_PI / 2.0);
  odometry.add_imu(2.0, 1.0 + M_PI / 2.0);
  odometry.add_wheels({0.0, 0.0, 0.0, 0.0});
  odometry.add_wheels({1.0, 0.0, 0.0, 0.0});
  odometry.add_wheels({2.0, 0.4, 0.0, 0.0});
  ASSERT_TRUE(odometry.next());
  const auto turned = odometry.next();
  ASSERT_TRUE(turned);
  EXPECT_NEAR(turned->pose.yaw, M_PI / 2.0, 1e-9);
  EXPECT_NEAR(turned->angular, M_PI / 2.0, 1e-9);
  const auto moved = odometry.next();
  ASSERT_TRUE(moved);
  EXPECT_NEAR(moved->pose.x, 0.0, 1e-9);
  EXPECT_NEAR(moved->pose.y, 0.4, 1e-9);
  EXPECT_NEAR(moved->linear, 0.4, 1e-9);
}

TEST(ImuOdometry, InterpolatesAcrossPi)
{
  ImuOdometry odometry;
  odometry.add_imu(0.0, M_PI - 0.1);
  odometry.add_imu(1.0, -M_PI + 0.1);
  odometry.add_wheels({0.0, 0.0, 0.0, 0.0});
  odometry.add_wheels({0.5, 0.0, 0.0, 0.0});
  ASSERT_TRUE(odometry.next());
  const auto result = odometry.next();
  ASSERT_TRUE(result);
  EXPECT_NEAR(result->pose.yaw, 0.1, 1e-9);
}

TEST(ImuOdometry, DrivesBackwards)
{
  ImuOdometry odometry;
  odometry.add_imu(0.0, 0.0);
  odometry.add_imu(1.0, 0.0);
  // The wheels face along y
  odometry.add_wheels({0.0, 0.0, 0.0, M_PI / 2.0});
  odometry.add_wheels({1.0, 0.0, -0.2, M_PI / 2.0});
  ASSERT_TRUE(odometry.next());
  const auto result = odometry.next();
  ASSERT_TRUE(result);
  EXPECT_NEAR(result->linear, -0.2, 1e-9);
  EXPECT_NEAR(result->pose.y, -0.2, 1e-9);
}

TEST(ImuOdometry, AgreesWithWheelsThatDoNotSlip)
{
  ImuOdometry odometry;
  // A circle of 1 m radius, with the IMU faster than the wheels
  for (int i = 0; i <= 2000; ++i) {
    odometry.add_imu(i * 0.005, i * 0.005);
  }
  tb3_gazebo::Pose last{};
  for (int i = 0; i <= 300; ++i) {
    const double t = i / 30.0;
    odometry.add_wheels({t, std::sin(t), 1.0 - std::cos(t), t});
    if (const auto result = odometry.next()) {
      last = result->pose;
    }
  }
  EXPECT_NEAR(last.time, 10.0, 1e-9);
  EXPECT_NEAR(last.x, std::sin(10.0), 1e-6);
  EXPECT_NEAR(last.y, 1.0 - std::cos(10.0), 1e-6);
}
