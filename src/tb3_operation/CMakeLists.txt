cmake_minimum_required(VERSION 3.20)
project(tb3_operation NONE)

find_package(ament_cmake REQUIRED)

install(PROGRAMS scripts/joy.py scripts/navigate.py scripts/stop.py
  DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch config DESTINATION share/${PROJECT_NAME})

ament_package()
