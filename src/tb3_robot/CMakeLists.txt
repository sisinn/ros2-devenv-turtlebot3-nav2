cmake_minimum_required(VERSION 3.20)
project(tb3_robot NONE)

find_package(ament_cmake REQUIRED)

install(DIRECTORY launch config DESTINATION share/${PROJECT_NAME})

ament_package()
