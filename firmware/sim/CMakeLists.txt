add_library(opsim SHARED sim.cpp)
target_link_libraries(opsim PRIVATE op_core)
target_include_directories(opsim PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
