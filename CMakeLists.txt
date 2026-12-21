# Copyright 2026, The DisplayXR Project
# SPDX-License-Identifier: Apache-2.0
cmake_minimum_required(VERSION 3.21)

file(STRINGS include/displayxr_host.h _version REGEX "^#define DXRH_VERSION ")
string(REGEX MATCH "[0-9]+\\.[0-9]+\\.[0-9]+" _version "${_version}")
project(displayxr_host VERSION ${_version} LANGUAGES CXX)

if(NOT WIN32)
  message(FATAL_ERROR "displayxr-host is Windows only for now")
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
add_compile_definitions(_CRT_SECURE_NO_WARNINGS _USE_MATH_DEFINES)
if(MSVC)
  add_compile_options(/W3 /utf-8)
endif()

add_library(displayxr_host SHARED core/core.cpp core/xr_session.cpp core/rig.cpp core/log.cpp)
target_compile_definitions(displayxr_host PRIVATE DXRH_BUILD)
target_include_directories(displayxr_host PUBLIC include PRIVATE third_party/openxr)
target_link_libraries(displayxr_host PRIVATE d3d11 dxgi user32 ole32 windowscodecs)

add_library(displayxr_host_gl SHARED gl/gl_present.cpp)
target_compile_definitions(displayxr_host_gl PRIVATE DXRH_GL_BUILD)
target_link_libraries(displayxr_host_gl PRIVATE displayxr_host opengl32 d3d11)

set_target_properties(displayxr_host displayxr_host_gl PROPERTIES PREFIX "")

include(CTest)
if(BUILD_TESTING)
  add_executable(test_rig tests/test_rig.cpp core/rig.cpp)
  add_test(NAME rig COMMAND test_rig)
  add_executable(test_api tests/test_api.cpp)
  target_link_libraries(test_api PRIVATE displayxr_host displayxr_host_gl)
  add_test(NAME api COMMAND test_api)
  find_package(Python3 COMPONENTS Interpreter)
  if(Python3_FOUND)
    add_test(NAME python COMMAND Python3::Interpreter ${CMAKE_SOURCE_DIR}/tests/test_binding.py
             $<TARGET_FILE_DIR:displayxr_host>)
    add_test(NAME placement COMMAND Python3::Interpreter ${CMAKE_SOURCE_DIR}/tests/test_placement.py)
  endif()
endif()

# One flat folder an adapter can copy: bin, lib, include, python.
install(TARGETS displayxr_host displayxr_host_gl RUNTIME DESTINATION bin ARCHIVE DESTINATION lib)
install(FILES third_party/openxr_loader.dll DESTINATION bin)
install(FILES include/displayxr_host.h include/displayxr_host_gl.h DESTINATION include)
install(FILES python/displayxr_host.py python/displayxr_vtk.py python/displayxr_placement.py DESTINATION python)
install(FILES LICENSE NOTICE README.md DESTINATION .)
