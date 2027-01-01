cmake_minimum_required(VERSION 3.20)
project(tb3_sandbox_world NONE)

find_package(ament_cmake REQUIRED)

# Lets tb3_operation find the world in this package
ament_index_register_resource(world_model)

# The name of the world is that of this folder
get_filename_component(world ${CMAKE_CURRENT_SOURCE_DIR} NAME)
install(DIRECTORY ./ DESTINATION share/${PROJECT_NAME}/${world}
  PATTERN CMakeLists.txt EXCLUDE
  PATTERN package.xml EXCLUDE)

ament_package()
