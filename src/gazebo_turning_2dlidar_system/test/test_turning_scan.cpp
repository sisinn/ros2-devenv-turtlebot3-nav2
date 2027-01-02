// Copyright 2027 sisinn
// SPDX-License-Identifier: Apache-2.0

#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <vector>

#include "gtest/gtest.h"
#include "gazebo_turning_2dlidar_system/turning_scan.hpp"

using gazebo_turning_2dlidar_system::Turn;
using gazebo_turning_2dlidar_system::TurningScan;

namespace
{
constexpr int64_t kMs = 1'000'000;

/// Run steps of the simulation. The range of every reading is the time of its step [ms].
std::vector<Turn> run(TurningScan & scan, int64_t start, int64_t step, int steps)
{
  std::vector<Turn> turns;
  scan.start(start);
  for (int i = 0; i < steps; ++i) {
    const int64_t now = start + i * step;
    const auto due = scan.due(now, step);
    scan.add(std::vector<double>(due.size(), static_cast<double>(now) / kMs));
    while (const auto turn = scan.finished(now)) {
      EXPECT_GE(now, turn->end);
      EXPECT_LT(now, turn->end + 2 * step);
      turns.push_back(*turn);
    }
  }
  return turns;
}
}  // namespace

TEST(TurningScan, MeasuresEveryReadingAtItsTime)
{
  // Also with steps that do not fit into a turn, and with several turns in one step
  for (const int64_t step : {1 * kMs, 3 * kMs, 7 * kMs, 250 * kMs}) {
    for (const bool reversed : {false, true}) {
      TurningScan scan(400, 100 * kMs, reversed);
      const auto turns = run(scan, 5000 * kMs, step, static_cast<int>(1000 * kMs / step));
      ASSERT_GE(turns.size(), 7u);
      for (std::size_t n = 0; n < turns.size(); ++n) {
        const int64_t begin = (5000 + 100 * static_cast<int64_t>(n)) * kMs;
        EXPECT_EQ(turns[n].begin, begin);
        EXPECT_EQ(turns[n].end, begin + 99'750'000);
        ASSERT_EQ(turns[n].ranges.size(), 400u);
        for (std::size_t i = 0; i < 400; ++i) {
          const double place = static_cast<double>(reversed ? 399 - i : i);
          const double time = static_cast<double>(begin) / kMs + place * 0.25;
          EXPECT_LE(std::abs(turns[n].ranges[i] - time), static_cast<double>(step) / kMs / 2);
        }
      }
    }
  }
}

TEST(TurningScan, SpreadsTheReadingsOverTheSteps)
{
  TurningScan scan(400, 100 * kMs, false);
  scan.start(0);
  EXPECT_EQ(scan.due(0, 3 * kMs).size(), 6u);
  EXPECT_EQ(scan.due(3 * kMs, 3 * kMs), (std::vector<std::size_t>{
    6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17}));
}

TEST(TurningScan, StartsAgain)
{
  TurningScan scan(10, 100 * kMs, true);
  run(scan, 5000 * kMs, 3 * kMs, 50);
  const auto turns = run(scan, 0, 3 * kMs, 50);
  ASSERT_EQ(turns.size(), 1u);
  EXPECT_EQ(turns[0].begin, 0);
  EXPECT_LT(turns[0].ranges[0], 100.0);
}

TEST(TurningScan, RefusesWrongUse)
{
  EXPECT_THROW(TurningScan(1, kMs, false), std::invalid_argument);
  EXPECT_THROW(TurningScan(10, 0, false), std::invalid_argument);
  TurningScan scan(10, 100 * kMs, false);
  scan.start(0);
  scan.due(0, 50 * kMs);
  EXPECT_THROW(scan.add({1.0}), std::logic_error);
}
