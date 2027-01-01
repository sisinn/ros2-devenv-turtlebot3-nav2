cmake_minimum_required(VERSION 3.20)
project(sensor_model NONE)

find_package(ament_cmake REQUIRED)

# Every folder here is one model, and a new one needs no change in this file
file(GLOB models LIST_DIRECTORIES true RELATIVE ${CMAKE_CURRENT_SOURCE_DIR}
  CONFIGURE_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/*)
foreach(model ${models})
  if(IS_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/${model})
    install(DIRECTORY ${model} DESTINATION share/${PROJECT_NAME})
  endif()
endforeach()

ament_package()
