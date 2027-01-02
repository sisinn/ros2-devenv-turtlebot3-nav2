cmake_minimum_required(VERSION 3.20)
project(tb3_gazebo CXX)

add_compile_options(-Wall -Wextra -Wpedantic)

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(tf2_ros REQUIRED)

# The calculation, separate for the test
add_library(imu_odometry STATIC src/imu_odometry.cpp)
target_compile_features(imu_odometry PUBLIC cxx_std_17)
target_include_directories(imu_odometry PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/include)

add_executable(imu_odometry_node src/imu_odometry_node.cpp)
target_link_libraries(imu_odometry_node PRIVATE
  imu_odometry
  rclcpp::rclcpp
  tf2_ros::tf2_ros
  ${geometry_msgs_TARGETS}
  ${nav_msgs_TARGETS}
  ${sensor_msgs_TARGETS})

ament_python_install_package(${PROJECT_NAME})

install(TARGETS imu_odometry_node DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_imu_odometry test/test_imu_odometry.cpp)
  target_link_libraries(test_imu_odometry imu_odometry)
endif()

ament_package()
