cmake_minimum_required(VERSION 3.20)
project(gazebo_turning_2dlidar_system CXX)

add_compile_options(-Wall -Wextra -Wpedantic)

find_package(ament_cmake REQUIRED)
# Where ROS has the libraries of Gazebo
find_package(gz_plugin_vendor REQUIRED)
find_package(gz_sim_vendor REQUIRED)
find_package(gz-plugin REQUIRED COMPONENTS register)
find_package(gz-sim REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)

# The timing, separate for the test
add_library(turning_scan STATIC src/turning_scan.cpp)
target_compile_features(turning_scan PUBLIC cxx_std_17)
target_include_directories(turning_scan PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/include)
set_target_properties(turning_scan PROPERTIES POSITION_INDEPENDENT_CODE ON)

add_library(gazebo_turning_2dlidar_system SHARED src/turning_lidar.cpp)
target_link_libraries(gazebo_turning_2dlidar_system PRIVATE
  turning_scan
  gz-plugin::register
  gz-sim::gz-sim
  rclcpp::rclcpp
  ${sensor_msgs_TARGETS})

install(TARGETS gazebo_turning_2dlidar_system DESTINATION lib/${PROJECT_NAME})
# Lets Gazebo find the library
ament_environment_hooks(env-hooks/gazebo_turning_2dlidar_system.dsv.in)

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_turning_scan test/test_turning_scan.cpp)
  target_link_libraries(test_turning_scan turning_scan)
endif()

ament_package()
