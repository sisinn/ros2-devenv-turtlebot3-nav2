cmake_minimum_required(VERSION 3.20)
project(tb3_sensor_model NONE)

find_package(ament_cmake REQUIRED)

# Lets tb3_operation find the models in this package
ament_index_register_resource(sensor_model)

# Every folder here is one model, and a new one needs no change in this file.
# Only parts is not a model: it has what the models of the TurtleBot3 share.
file(GLOB models LIST_DIRECTORIES true RELATIVE ${CMAKE_CURRENT_SOURCE_DIR}
  CONFIGURE_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/*)
foreach(model ${models})
  if(IS_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/${model})
    install(DIRECTORY ${model} DESTINATION share/${PROJECT_NAME})
  endif()
endforeach()

ament_package()
