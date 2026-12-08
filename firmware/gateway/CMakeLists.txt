add_library(opbase SHARED opbase.cpp)
target_link_libraries(opbase PRIVATE op_core)
