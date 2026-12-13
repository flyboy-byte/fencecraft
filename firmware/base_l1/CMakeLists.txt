# Fencecraft base radio on a second Wio Tracker L1 (Zephyr), on USB to a Pi or any computer running base/agent.
# The cheapest base (owner, 2026-12-07: a $239 gateway is expensive): ~$29. Build: tools/build_collar.sh base
cmake_minimum_required(VERSION 3.20.0)
# Our own board files (firmware/boards: the Heltec T096). Other boards take boards/<board>.overlay here.
list(APPEND BOARD_ROOT ${CMAKE_CURRENT_SOURCE_DIR}/..)
if(BOARD MATCHES "^wio_tracker_l1")
  set(DTC_OVERLAY_FILE ${CMAKE_CURRENT_SOURCE_DIR}/../collar/boards/wio_tracker_l1.overlay)
endif()
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(fencecraft_base_l1 CXX C)

set(CORE ${CMAKE_CURRENT_SOURCE_DIR}/../common)
target_include_directories(app PRIVATE ${CORE}/include ${CMAKE_CURRENT_SOURCE_DIR}/../collar/src)
target_sources(app PRIVATE
  src/main.cpp
  ../collar/src/board_hal.cpp
  ${CORE}/src/base_radio.cpp
  ${CORE}/src/bytes.cpp
  ${CORE}/src/crypto.cpp
  ${CORE}/src/proto.cpp
)
