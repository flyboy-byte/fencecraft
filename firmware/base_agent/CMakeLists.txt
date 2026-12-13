# The standalone base's agent: outbox in flash, the radio's byte stream, the engine link. Portable like op_core (no
# heap, no exceptions, no OS calls); the host harness and the tests add a file-backed flash, sockets and HTTP.
add_library(op_base_agent STATIC src/ram_flash.cpp src/store.cpp src/agent.cpp src/engine.cpp)
target_include_directories(op_base_agent PUBLIC include)
target_link_libraries(op_base_agent PUBLIC op_core)

file(GLOB OPB_TEST_SRC tests/test_*.cpp)
add_executable(base_agent_tests ../common/tests/main.cpp ${OPB_TEST_SRC})
target_include_directories(base_agent_tests PRIVATE ../common/tests tests)
target_link_libraries(base_agent_tests op_base_agent)
add_test(NAME base_agent_tests COMMAND base_agent_tests)

if(UNIX)
  find_package(Threads REQUIRED)
  add_executable(fcbase host/fcbase.cpp)
  target_link_libraries(fcbase op_base_agent Threads::Threads)
endif()
