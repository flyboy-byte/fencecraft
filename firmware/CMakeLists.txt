cmake_minimum_required(VERSION 3.20)
project(open_pasture_firmware CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE RelWithDebInfo)
endif()
add_compile_options(-Wall -Wextra -Wno-unused-parameter -fno-exceptions)

# Portable core: no heap after boot, no exceptions, no OS calls. Host build and boards share it.
file(GLOB OP_CORE_SRC common/src/*.cpp)
add_library(op_core STATIC ${OP_CORE_SRC})
target_include_directories(op_core PUBLIC common/include)
set_target_properties(op_core PROPERTIES POSITION_INDEPENDENT_CODE ON)

enable_testing()
file(GLOB OP_TEST_SRC common/tests/test_*.cpp)
add_executable(op_tests common/tests/main.cpp ${OP_TEST_SRC})
target_link_libraries(op_tests op_core)
target_compile_definitions(op_tests PRIVATE OP_FIXTURES_DIR="${CMAKE_CURRENT_SOURCE_DIR}/common/tests/fixtures")
add_test(NAME op_tests COMMAND op_tests)

# Simulator: the core + a simulated HAL, as a shared library driven from Python (sim/).
if(EXISTS ${CMAKE_CURRENT_SOURCE_DIR}/sim/CMakeLists.txt)
  add_subdirectory(sim)
endif()

# Gateway base: the base radio's logic as a library for a Linux host behind an off-the-shelf LoRa gateway.
add_subdirectory(gateway)

# Standalone base: the base agent's job on a microcontroller (store in flash, engine over HTTP), with a host harness.
add_subdirectory(base_agent)
