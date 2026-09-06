cmake_minimum_required(VERSION 3.16)
project(hydrobox_firmware_core LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(hydrobox_firmware_core
    src/protocol.cpp
)
target_include_directories(hydrobox_firmware_core PUBLIC include)

if(MSVC)
    target_compile_options(hydrobox_firmware_core PRIVATE /W4 /WX)
else()
    target_compile_options(hydrobox_firmware_core PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()

enable_testing()
add_executable(firmware_protocol_tests tests/protocol_tests.cpp)
target_link_libraries(firmware_protocol_tests PRIVATE hydrobox_firmware_core)
add_test(NAME firmware_protocol_tests COMMAND firmware_protocol_tests)
