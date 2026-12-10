#!/usr/bin/env bash

# Modify this for your environment

if [[ -z "${COLCON_WS}" ]]; then
  _ORCA_SETUP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  if [[ -d "${_ORCA_SETUP_DIR}/../.." ]]; then
    export COLCON_WS="$(cd "${_ORCA_SETUP_DIR}/../.." && pwd)"
  else
    export COLCON_WS="$HOME/Documents/mantrarov_ws"
  fi
  unset _ORCA_SETUP_DIR
fi

if [[ -z "${ARDUPILOT_HOME}" ]]; then
  if [[ -f "$HOME/ardupilot/ardupilot/waf" ]]; then
    export ARDUPILOT_HOME="$HOME/ardupilot/ardupilot"
  else
    export ARDUPILOT_HOME="$HOME/ardupilot"
  fi
fi

if [[ -z "${ARDUPILOT_GAZEBO}" ]]; then
  if [[ -d "${COLCON_WS}/src/ardupilot_gazebo" ]]; then
    export ARDUPILOT_GAZEBO="${COLCON_WS}/src/ardupilot_gazebo"
  else
    export ARDUPILOT_GAZEBO="$HOME/ardupilot_gazebo"
  fi
fi

if [[ -z "${COLCON_INSTALL}" ]]; then
  if [[ -f "${COLCON_WS}/install_pc/setup.bash" ]]; then
    export COLCON_INSTALL="${COLCON_WS}/install_pc"
  else
    export COLCON_INSTALL="${COLCON_WS}/install"
  fi
fi

if [[ -z "${BLUEROV_DEPS_PREFIX}" ]]; then
  export BLUEROV_DEPS_PREFIX="$HOME/.local/opt/bluerov_deps"
fi

if [[ -d "${BLUEROV_DEPS_PREFIX}/opt/ros/humble/share/eigen_stl_containers" ]]; then
  source "${BLUEROV_DEPS_PREFIX}/opt/ros/humble/share/eigen_stl_containers/local_setup.bash"
  export CMAKE_PREFIX_PATH="${BLUEROV_DEPS_PREFIX}/opt/ros/humble:${BLUEROV_DEPS_PREFIX}/usr:${CMAKE_PREFIX_PATH}"
  export CMAKE_MODULE_PATH="${BLUEROV_DEPS_PREFIX}/usr/share/cmake/geographiclib;${CMAKE_MODULE_PATH}"
  export CMAKE_INCLUDE_PATH="${BLUEROV_DEPS_PREFIX}/usr/include:${CMAKE_INCLUDE_PATH}"
  export CMAKE_LIBRARY_PATH="${BLUEROV_DEPS_PREFIX}/usr/lib/x86_64-linux-gnu:${CMAKE_LIBRARY_PATH}"
  export LD_LIBRARY_PATH="${BLUEROV_DEPS_PREFIX}/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH}"
  export GEOGRAPHICLIB_DATA="${BLUEROV_DEPS_PREFIX}/usr/share/GeographicLib"
  export CXXFLAGS="-I${BLUEROV_DEPS_PREFIX}/usr/include ${CXXFLAGS}"
fi


# Add results of ArduSub build
export PATH=${ARDUPILOT_HOME}/build/sitl/bin:$PATH

# Add results of colcon build
for package in auv_monitoring ardupilot_gazebo bluerov2_gz libmavconn mavros mavros_examples mavros_extras mavros_msgs moos_bridge orb_slam2_ros orca_base orca_bringup orca_description orca_msgs orca_nav2 orca_shared ros2_shared; do
  package_setup="${COLCON_INSTALL}/${package}/share/${package}/local_setup.bash"
  if [[ -L "${package_setup}" && ! -e "${package_setup}" ]]; then
    printf 'Workspace install contains a stale setup symlink for %s. Rebuild it after installing dependencies.\n' "${package}" >&2
    return 1
  fi
done

source ${COLCON_INSTALL}/setup.bash

# This is added by bluerov2_gz:
# export GZ_SIM_RESOURCE_PATH=${COLCON_WS}/src/bluerov2_gz/models:${COLCON_WS}/src/bluerov2_gz/worlds:$GZ_SIM_RESOURCE_PATH

# This is added by orca4/orca_description:
# export GZ_SIM_RESOURCE_PATH=${COLCON_WS}/src/orca4/orca_description/models:${COLCON_WS}/src/orca4/orca_description/worlds:$GZ_SIM_RESOURCE_PATH

# Build ros_gz on the humble branch for Gazebo Harmonic
export GZ_VERSION=harmonic
