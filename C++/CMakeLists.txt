cmake_minimum_required(VERSION 3.21)  # 3.21 for $<TARGET_RUNTIME_DLLS>

project(MindVisionRoadAcquisition
    VERSION 1.1.0
    DESCRIPTION "MindVision automatic road image acquisition (C++ port)"
    LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/cmake")

option(MVROAD_BUILD_TESTS "Build the camera-free unit test for ImageSaver" ON)

# OpenCV: point -DOpenCV_DIR (or the OpenCV_DIR environment variable) at <opencv>/build
find_package(OpenCV 4 REQUIRED COMPONENTS core imgcodecs imgproc highgui videoio)
message(STATUS "OpenCV ${OpenCV_VERSION} found in ${OpenCV_DIR}")

# MindVision SDK: point -DMINDVISION_SDK_ROOT at the SDK installation folder
find_package(MindVision REQUIRED)

if(MSVC)
    add_compile_options(/W4 /utf-8)
endif()

add_executable(MindVisionRoadAcquisition
    src/main.cpp
    src/Application.cpp
    src/CameraManager.cpp
    src/ImageAcquisition.cpp
    src/ImageSaver.cpp)

target_include_directories(MindVisionRoadAcquisition PRIVATE include)
target_link_libraries(MindVisionRoadAcquisition PRIVATE MindVision::SDK ${OpenCV_LIBS})
# windows.h hygiene: no min/max macros clashing with std::min / cv code
target_compile_definitions(MindVisionRoadAcquisition PRIVATE NOMINMAX WIN32_LEAN_AND_MEAN
    "MVROAD_SAVE_DIR=\"${CMAKE_CURRENT_SOURCE_DIR}/data/raw\"")

# Copy the OpenCV DLLs next to the executable so it starts without PATH changes.
# The MindVision DLL is NOT copied: it loads its camera-interface plugins
# (*.Interface, MVImageProcess) from its own folder, so that folder is put on
# PATH instead (scripts/run.ps1 and the Visual Studio debugger environment below).
add_custom_command(TARGET MindVisionRoadAcquisition POST_BUILD
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_RUNTIME_DLLS:MindVisionRoadAcquisition>
            $<TARGET_FILE_DIR:MindVisionRoadAcquisition>
    COMMAND_EXPAND_LISTS)

set_target_properties(MindVisionRoadAcquisition PROPERTIES
    VS_DEBUGGER_ENVIRONMENT "PATH=${MINDVISION_RUNTIME_DIR};%PATH%")
set_property(DIRECTORY PROPERTY VS_STARTUP_PROJECT MindVisionRoadAcquisition)

# Capture-speed benchmark (no saving, preview every 20 frames); see docs/BENCHMARK.md
add_executable(MindVisionBenchmark src/benchmark.cpp src/CameraManager.cpp)
target_include_directories(MindVisionBenchmark PRIVATE include)
target_link_libraries(MindVisionBenchmark PRIVATE MindVision::SDK ${OpenCV_LIBS})
target_compile_definitions(MindVisionBenchmark PRIVATE NOMINMAX WIN32_LEAN_AND_MEAN
    "MVROAD_SAVE_DIR=\"${CMAKE_CURRENT_SOURCE_DIR}/data/raw\"")
add_custom_command(TARGET MindVisionBenchmark POST_BUILD
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_RUNTIME_DLLS:MindVisionBenchmark> $<TARGET_FILE_DIR:MindVisionBenchmark>
    COMMAND_EXPAND_LISTS)

# Slow-motion recorder (rolling buffer in RAM, MP4 written after capture)
add_executable(MindVisionSlowMotion src/slowmo.cpp src/CameraManager.cpp)
target_include_directories(MindVisionSlowMotion PRIVATE include)
target_link_libraries(MindVisionSlowMotion PRIVATE MindVision::SDK ${OpenCV_LIBS})
target_compile_definitions(MindVisionSlowMotion PRIVATE NOMINMAX WIN32_LEAN_AND_MEAN
    "MVROAD_SAVE_DIR=\"${CMAKE_CURRENT_SOURCE_DIR}/data/raw\""
    "MVROAD_OUTPUT_DIR=\"${CMAKE_CURRENT_SOURCE_DIR}/outputs\"")
# MP4 writing needs OpenCV's FFmpeg plugin, which is loaded at run time and not linked
file(GLOB MVROAD_FFMPEG_DLL "${OpenCV_DIR}/x64/*/bin/opencv_videoio_ffmpeg*_64.dll")
if(NOT MVROAD_FFMPEG_DLL)
    message(WARNING "opencv_videoio_ffmpeg*_64.dll tidak ditemukan: MindVisionSlowMotion tidak bisa menulis MP4.")
endif()
add_custom_command(TARGET MindVisionSlowMotion POST_BUILD
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_RUNTIME_DLLS:MindVisionSlowMotion> ${MVROAD_FFMPEG_DLL} $<TARGET_FILE_DIR:MindVisionSlowMotion>
    COMMAND_EXPAND_LISTS)

if(MVROAD_BUILD_TESTS)
    enable_testing()
    add_executable(image_saver_test tests/test_image_saver.cpp src/ImageSaver.cpp)
    target_include_directories(image_saver_test PRIVATE include)
    target_link_libraries(image_saver_test PRIVATE ${OpenCV_LIBS})
    target_compile_definitions(image_saver_test PRIVATE NOMINMAX)
    add_custom_command(TARGET image_saver_test POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
                $<TARGET_RUNTIME_DLLS:image_saver_test>
                $<TARGET_FILE_DIR:image_saver_test>
        COMMAND_EXPAND_LISTS)
    add_test(NAME image_saver_test COMMAND image_saver_test)
endif()
