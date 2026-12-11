# The collar firmware core (firmware/common) plus the phone HAL the walk page uses (firmware/web/wasm_collar.cpp),
# built with the NDK's libc. Same sources as collar.wasm: one firmware, two phones (browser and app).
cmake_minimum_required(VERSION 3.22)
project(phonecollar CXX)
set(CMAKE_CXX_STANDARD 17)
set(ROOT ${CMAKE_CURRENT_SOURCE_DIR}/../../../../../..)
file(GLOB CORE ${ROOT}/firmware/common/src/*.cpp)
add_library(phonecollar SHARED ${CORE} ${ROOT}/firmware/web/wasm_collar.cpp jni_collar.cpp)
target_include_directories(phonecollar PRIVATE ${ROOT}/firmware/common/include)
target_compile_options(phonecollar PRIVATE -O2 -fno-exceptions -fno-rtti -Wall -Wno-unused-parameter)
target_link_libraries(phonecollar m)
