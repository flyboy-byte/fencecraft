# Fencecraft collar on a real board (Zephyr, #51). Build (see README):
#   west build -b wio_tracker_l1 firmware/collar
cmake_minimum_required(VERSION 3.20.0)
# Our own board files (firmware/boards: the Heltec T096); each board's overlay is boards/<board>.overlay here.
list(APPEND BOARD_ROOT ${CMAKE_CURRENT_SOURCE_DIR}/..)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(fencecraft_collar CXX C)

# The collar core, exactly the sources the host tests and the simulator build (no base-radio mode here).
set(CORE ${CMAKE_CURRENT_SOURCE_DIR}/../common)
target_include_directories(app PRIVATE ${CORE}/include)
target_sources(app PRIVATE
  src/main.cpp
  src/board_hal.cpp
  ${CORE}/src/bytes.cpp
  ${CORE}/src/collar.cpp
  ${CORE}/src/crypto.cpp
  ${CORE}/src/cue.cpp
  ${CORE}/src/geofence.cpp
  ${CORE}/src/proto.cpp
  ${CORE}/src/stim.cpp
)
