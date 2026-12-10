cmake_minimum_required(VERSION 3.12.2)
project(orca_bringup)

find_package(ament_cmake_auto REQUIRED)
ament_auto_find_build_dependencies()

# Load & run linters listed in package.xml
if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  ament_lint_auto_find_test_dependencies()
endif()

# Install scripts
install(
  PROGRAMS
  scripts/dump_rosout.py
  scripts/mission_runner.py
  scripts/manual_runner.py
  scripts/mission_runner
  scripts/rov_joystick.py
  scripts/imu_adapter.py
  scripts/control_arbiter.py
  scripts/obstacle_avoidance_node.py
  scripts/whale_animator_node.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_auto_package(INSTALL_TO_SHARE behavior_trees cfg launch params)