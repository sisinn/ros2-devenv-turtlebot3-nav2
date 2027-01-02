// Copyright 2027 sisinn
// SPDX-License-Identifier: Apache-2.0

#include "gazebo_turning_2dlidar_system/turning_scan.hpp"

#include <stdexcept>

namespace gazebo_turning_2dlidar_system
{

TurningScan::TurningScan(std::size_t samples, int64_t period, bool reversed)
: samples_(samples), period_(period), reversed_(reversed)
{
  if (samples < 2 || period <= 0) {
    throw std::invalid_argument("a turn needs at least 2 readings and some time");
  }
}

void TurningScan::start(int64_t time)
{
  begin_ = time;
  next_ = 0;
  measured_.clear();
}

int64_t TurningScan::time(std::size_t reading) const
{
  return begin_ + static_cast<int64_t>(reading) * period_ / static_cast<int64_t>(samples_);
}

std::size_t TurningScan::index(std::size_t reading) const
{
  const std::size_t place = reading % samples_;
  return reversed_ ? samples_ - 1 - place : place;
}

std::vector<std::size_t> TurningScan::due(int64_t now, int64_t step)
{
  std::vector<std::size_t> result;
  while (time(next_) < now + step / 2) {
    result.push_back(index(next_++));
  }
  return result;
}

void TurningScan::add(const std::vector<double> & ranges)
{
  measured_.insert(measured_.end(), ranges.begin(), ranges.end());
  if (measured_.size() != next_) {
    throw std::logic_error("add() needs one range for each reading of due()");
  }
}

std::optional<Turn> TurningScan::finished(int64_t now)
{
  const int64_t end = time(samples_ - 1);
  if (measured_.size() < samples_ || now < end) {
    return std::nullopt;
  }
  Turn turn{begin_, end, std::vector<double>(samples_)};
  for (std::size_t i = 0; i < samples_; ++i) {
    turn.ranges[index(i)] = measured_[i];
  }
  measured_.erase(
    measured_.begin(), measured_.begin() + static_cast<std::ptrdiff_t>(samples_));
  next_ -= samples_;
  begin_ += period_;
  return turn;
}

}  // namespace gazebo_turning_2dlidar_system
