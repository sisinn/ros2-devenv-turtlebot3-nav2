// Copyright 2027 sisinn
// SPDX-License-Identifier: Apache-2.0

// What a turning LiDAR measures at which time, without Gazebo and ROS.
// All times are in nanoseconds.

#ifndef GAZEBO_TURNING_2DLIDAR_SYSTEM__TURNING_SCAN_HPP_
#define GAZEBO_TURNING_2DLIDAR_SYSTEM__TURNING_SCAN_HPP_

#include <cstddef>
#include <cstdint>
#include <optional>
#include <vector>

namespace gazebo_turning_2dlidar_system
{

/// The ranges of one turn
struct Turn
{
  /// When the first and the last reading were measured
  int64_t begin;
  int64_t end;
  /// In the order of the message
  std::vector<double> ranges;
};

/// Spreads the readings of each turn over its time. The turns follow each other
/// without a break.
class TurningScan
{
public:
  /**
   * \param samples Readings in one turn
   * \param period Time of one turn
   * \param reversed The message has the readings in the reverse order of their time
   */
  TurningScan(std::size_t samples, int64_t period, bool reversed);

  /// Begin the first turn. Forgets everything before.
  void start(int64_t time);

  /// Return the indices in the message of the readings to measure now.
  /**
   * Each reading belongs to the step of the simulation that is closest to its time.
   * add() must follow with a range for each of them.
   */
  std::vector<std::size_t> due(int64_t now, int64_t step);

  /// Add the ranges of the last due().
  void add(const std::vector<double> & ranges);

  /// Return the oldest complete turn whose time has passed, once.
  std::optional<Turn> finished(int64_t now);

private:
  int64_t time(std::size_t reading) const;
  std::size_t index(std::size_t reading) const;

  std::size_t samples_;
  int64_t period_;
  bool reversed_;
  /// Of the oldest turn that is not finished. Readings count from here on.
  int64_t begin_{0};
  std::size_t next_{0};
  std::vector<double> measured_;
};

}  // namespace gazebo_turning_2dlidar_system

#endif  // GAZEBO_TURNING_2DLIDAR_SYSTEM__TURNING_SCAN_HPP_
