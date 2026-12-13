# Fencecraft standalone base, the host chip of a two-chip base (Zephyr): the base agent (../base_agent) with the outbox
# in a flash partition, the radio board (../base_l1 built with FC_AGENT_UART=y) on a UART, the engine over whatever
# network the board has. native_sim runs it on a PC (see README.md).
cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(fencecraft_base_host CXX C)

set(FW ${CMAKE_CURRENT_SOURCE_DIR}/..)
target_include_directories(app PRIVATE ${FW}/common/include ${FW}/base_agent/include ${FW}/base_agent/host)
target_sources(app PRIVATE
  src/main.cpp
  ${FW}/base_agent/src/store.cpp
  ${FW}/base_agent/src/agent.cpp
  ${FW}/base_agent/src/engine.cpp
  ${FW}/common/src/base_radio.cpp
  ${FW}/common/src/bytes.cpp
  ${FW}/common/src/crypto.cpp
  ${FW}/common/src/proto.cpp
)
target_compile_definitions(app PRIVATE
  OPB_MAX_COLLARS=${CONFIG_FC_MAX_COLLARS}
  OPB_MAX_RING_SECTORS=${CONFIG_FC_MAX_RING_SECTORS}
  OPB_BLOB_ARENA=${CONFIG_FC_BLOB_ARENA_KB}*1024
)
