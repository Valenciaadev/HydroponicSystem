cmake_minimum_required(VERSION 3.16)
project(hydrobox_firmware_core LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(hydrobox_firmware_core
    src/application.cpp
    src/protocol.cpp
    src/runtime.cpp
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

add_executable(firmware_runtime_tests tests/runtime_tests.cpp)
target_link_libraries(firmware_runtime_tests PRIVATE hydrobox_firmware_core)
add_test(NAME firmware_runtime_tests COMMAND firmware_runtime_tests)

add_executable(firmware_application_tests tests/application_tests.cpp)
target_link_libraries(firmware_application_tests PRIVATE hydrobox_firmware_core)
add_test(NAME firmware_application_tests COMMAND firmware_application_tests)

add_executable(firmware_host_peer tools/host_peer.cpp)
target_link_libraries(firmware_host_peer PRIVATE hydrobox_firmware_core)
