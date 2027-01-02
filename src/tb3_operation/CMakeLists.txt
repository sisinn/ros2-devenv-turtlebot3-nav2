cmake_minimum_required(VERSION 3.20)
project(tb3_operation NONE)

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)

ament_python_install_package(${PROJECT_NAME})

install(PROGRAMS scripts/joy.py scripts/navigate.py scripts/start_pose.py scripts/stop.py
  DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch config urdf DESTINATION share/${PROJECT_NAME})

ament_package()
