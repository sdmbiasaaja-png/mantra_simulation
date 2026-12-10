cmake_minimum_required(VERSION 3.10)
project(pMantraController)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(DEFINED ENV{MOOS_HOME} AND NOT "$ENV{MOOS_HOME}" STREQUAL "")
  set(MOOS_IVP_ROOT "$ENV{MOOS_HOME}")
else()
  set(MOOS_IVP_ROOT "$ENV{HOME}/moos-ivp")
endif()

set(MOOS_DIR "${MOOS_IVP_ROOT}/build/MOOS/MOOSCore")
find_package(MOOS REQUIRED)

include_directories(
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${MOOS_INCLUDE_DIRS}
  ${MOOS_IVP_ROOT}/ivp/src/lib_mbutil
  ${MOOS_IVP_ROOT}/ivp/src/lib_apputil
  ${MOOS_IVP_ROOT}/ivp/src/lib_geometry
)

link_directories(
  ${MOOS_IVP_ROOT}/lib
  ${MOOS_LIBRARY_DIRS}
)

set(SOURCES
  main.cpp
  pMantraController.cpp
  pMantraController_Info.cpp
)

add_executable(pMantraController ${SOURCES})

target_link_libraries(pMantraController
  mbutil
  apputil
  geometry
  ${MOOS_LIBRARIES}
  pthread
)

