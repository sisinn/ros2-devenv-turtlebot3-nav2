// Copyright 2027 sisinn
// SPDX-License-Identifier: Apache-2.0

#include <chrono>
#include <cmath>
#include <limits>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "gz/common/Console.hh"
#include "gz/math/Rand.hh"
#include "gz/math/Vector3.hh"
#include "gz/plugin/Register.hh"
#include "gz/sim/EntityComponentManager.hh"
#include "gz/sim/System.hh"
#include "gz/sim/Util.hh"
#include "gz/sim/components/CpuLidar.hh"
#include "gz/sim/components/Name.hh"
#include "gz/sim/components/RaycastData.hh"
#include "rclcpp/rclcpp.hpp"
#include "sdf/Lidar.hh"
#include "sdf/Sensor.hh"
#include "sensor_msgs/msg/laser_scan.hpp"
#include "gazebo_turning_2dlidar_system/turning_scan.hpp"

namespace gazebo_turning_2dlidar_system
{
namespace
{
int64_t nanoseconds(std::chrono::steady_clock::duration time)
{
  return std::chrono::duration_cast<std::chrono::nanoseconds>(time).count();
}
}  // namespace

/// Simulates a LiDAR that turns, and publishes what its driver would publish.
/**
 * Like the system CpuLidar of Gazebo, this lets the physics engine find what the rays
 * hit. But that one measures all directions at the same moment. This one measures in
 * each step only the directions that the LiDAR passes meanwhile, so a moving robot gets
 * the same distorted scan as with the real LiDAR.
 *
 * It publishes to ROS directly, because the LaserScan of Gazebo has no time between the
 * readings, and the correction of the distortion needs that.
 */
class TurningLidar
  : public gz::sim::System,
  public gz::sim::ISystemConfigure,
  public gz::sim::ISystemPreUpdate,
  public gz::sim::ISystemPostUpdate
{
public:
  ~TurningLidar() override
  {
    publisher_.reset();
    node_.reset();
    if (context_) {
      context_->shutdown("the simulation has ended");
    }
  }

  void Configure(
    const gz::sim::Entity & entity, const std::shared_ptr<const sdf::Element> & config,
    gz::sim::EntityComponentManager &, gz::sim::EventManager &) override
  {
    model_ = entity;
    name_ = config->Get<std::string>("sensor", "lidar").first;
    reversed_ = config->Get<bool>("reversed", false).first;
    stamp_at_end_ = config->Get<bool>("stamp_at_end", false).first;
    noise_near_ = config->Get<double>("noise_near", 0.0).first;
    noise_far_ = config->Get<double>("noise_far", 0.0).first;
  }

  void PreUpdate(
    const gz::sim::UpdateInfo & info, gz::sim::EntityComponentManager & ecm) override
  {
    if (info.paused || failed_) {
      return;
    }
    if (sensor_ == gz::sim::kNullEntity && !find_sensor(ecm)) {
      return;
    }
    const int64_t now = nanoseconds(info.simTime);
    const int64_t step = nanoseconds(info.dt);
    // At the start, and when the simulation was reset or jumped
    if (!last_ || now <= *last_ || now - *last_ > period_) {
      scan_->start(now);
    }
    last_ = now;

    // The physics engine casts them after it has moved everything to the time of now
    auto & data = ecm.Component<gz::sim::components::RaycastData>(sensor_)->Data();
    data.rays.clear();
    data.results.clear();
    for (const std::size_t index : scan_->due(now, step)) {
      const double angle = message_.angle_min + static_cast<double>(index) * increment_;
      const gz::math::Vector3d direction(std::cos(angle), std::sin(angle), 0.0);
      data.rays.push_back({direction * range_min_, direction * range_max_});
    }
    ecm.Component<gz::sim::components::NeedsRaycast>(sensor_)->Data() = !data.rays.empty();
  }

  void PostUpdate(
    const gz::sim::UpdateInfo & info, const gz::sim::EntityComponentManager & ecm) override
  {
    if (info.paused || failed_ || sensor_ == gz::sim::kNullEntity) {
      return;
    }
    const auto * component = ecm.Component<gz::sim::components::RaycastData>(sensor_);
    if (!component) {
      // The robot was removed
      sensor_ = gz::sim::kNullEntity;
      last_.reset();
      return;
    }
    const auto & data = component->Data();
    if (data.results.size() != data.rays.size()) {
      gzerr << "The physics engine does not cast rays, so there are no scans" << std::endl;
      failed_ = true;
      return;
    }
    std::vector<double> ranges;
    ranges.reserve(data.results.size());
    for (const auto & result : data.results) {
      // NaN if it hit nothing
      ranges.push_back(range_min_ + result.fraction * (range_max_ - range_min_));
    }
    scan_->add(ranges);
    while (const auto turn = scan_->finished(nanoseconds(info.simTime))) {
      publish(*turn);
    }
  }

private:
  bool find_sensor(gz::sim::EntityComponentManager & ecm)
  {
    std::optional<sdf::Sensor> description;
    for (const auto entity : ecm.Descendants(model_)) {
      const auto * lidar = ecm.Component<gz::sim::components::CpuLidar>(entity);
      const auto * name = ecm.Component<gz::sim::components::Name>(entity);
      if (lidar && name && name->Data() == name_) {
        sensor_ = entity;
        description = lidar->Data();
      }
    }
    if (!description) {
      if (!warned_) {
        gzerr << "No sensor [" << name_ << "] of the type lidar in this model" << std::endl;
        warned_ = true;
      }
      return false;
    }
    const sdf::Lidar & lidar = *description->LidarSensor();
    const auto samples = lidar.HorizontalScanSamples();
    if (samples < 2 || description->UpdateRate() <= 0 || description->Topic().empty()) {
      gzerr << "The sensor [" << name_ << "] needs samples, update_rate and topic" << std::endl;
      failed_ = true;
      return false;
    }
    range_min_ = lidar.RangeMin();
    range_max_ = lidar.RangeMax();
    increment_ = (lidar.HorizontalScanMaxAngle() - lidar.HorizontalScanMinAngle()).Radian() /
      (samples - 1);
    period_ = std::llround(1e9 / description->UpdateRate());
    scan_.emplace(samples, period_, reversed_);

    message_.header.frame_id = description->FrameId();
    message_.angle_min = static_cast<float>(lidar.HorizontalScanMinAngle().Radian());
    message_.angle_max = static_cast<float>(lidar.HorizontalScanMaxAngle().Radian());
    message_.angle_increment = static_cast<float>(increment_);
    message_.scan_time = static_cast<float>(static_cast<double>(period_) / 1e9);
    message_.time_increment = message_.scan_time / static_cast<float>(samples);
    message_.range_min = static_cast<float>(range_min_);
    message_.range_max = static_cast<float>(range_max_);

    if (!node_) {
      // With a context of its own, ROS does not take over the signals of Gazebo
      context_ = std::make_shared<rclcpp::Context>();
      context_->init(0, nullptr);
      node_ = std::make_shared<rclcpp::Node>(
        "turning_lidar", rclcpp::NodeOptions().context(context_));
    }
    publisher_ =
      node_->create_publisher<sensor_msgs::msg::LaserScan>(description->Topic(), 10);

    ecm.CreateComponent(sensor_, gz::sim::components::RaycastData());
    ecm.CreateComponent(sensor_, gz::sim::components::NeedsRaycast(false));
    return true;
  }

  void publish(const Turn & turn)
  {
    message_.header.stamp = rclcpp::Time(stamp_at_end_ ? turn.end : turn.begin);
    message_.ranges.clear();
    for (double range : turn.ranges) {
      range += gz::math::Rand::DblNormal(0.0, 1.0) * (range < 1.0 ? noise_near_ : noise_far_);
      const bool valid = range >= range_min_ && range <= range_max_;
      message_.ranges.push_back(
        valid ? static_cast<float>(range) : std::numeric_limits<float>::quiet_NaN());
    }
    publisher_->publish(message_);
  }

  // From the SDF
  gz::sim::Entity model_{gz::sim::kNullEntity};
  std::string name_;
  bool reversed_{false};
  bool stamp_at_end_{false};
  double noise_near_{0.0};
  double noise_far_{0.0};
  double range_min_{0.0};
  double range_max_{0.0};
  double increment_{0.0};
  int64_t period_{0};

  gz::sim::Entity sensor_{gz::sim::kNullEntity};
  bool warned_{false};
  bool failed_{false};
  std::optional<TurningScan> scan_;
  std::optional<int64_t> last_;

  rclcpp::Context::SharedPtr context_;
  rclcpp::Node::SharedPtr node_;
  rclcpp::Publisher<sensor_msgs::msg::LaserScan>::SharedPtr publisher_;
  sensor_msgs::msg::LaserScan message_;
};

}  // namespace gazebo_turning_2dlidar_system

GZ_ADD_PLUGIN(
  gazebo_turning_2dlidar_system::TurningLidar, gz::sim::System,
  gazebo_turning_2dlidar_system::TurningLidar::ISystemConfigure,
  gazebo_turning_2dlidar_system::TurningLidar::ISystemPreUpdate,
  gazebo_turning_2dlidar_system::TurningLidar::ISystemPostUpdate)
