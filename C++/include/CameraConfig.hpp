#pragma once

#include <filesystem>

// Application configuration. Edit the values here and rebuild.
// Values mirror src/mindvision_auto_capture.py from the Python project.
namespace mvroad::config {

// Index of the camera in the SDK enumeration list (0 = first camera).
constexpr int CAMERA_INDEX = 0;

// Seconds between two automatically saved images.
constexpr double CAPTURE_INTERVAL = 1.0;

// Timeout for CameraGetImageBuffer, in milliseconds.
constexpr unsigned int GRAB_TIMEOUT_MS = 1000;

// CameraFlipFrameBuffer flags: 0 = none, 1 = vertical, 2 = horizontal, 3 = both (180 deg).
// 1 matches the orientation used by the working Python program.
constexpr int FLIP_FLAGS = 1;

// CameraSdkInit language: 0 = Chinese, 1 = English (Python used 1).
constexpr int SDK_LANGUAGE = 1;

// Maximum number of devices requested from CameraEnumerateDevice (Python wrapper default).
constexpr int MAX_ENUMERATED_CAMERAS = 32;

constexpr const char* WINDOW_NAME = "MindVision - Automatic Capture";

// <project>/data/raw, absolute path set by CMake so it does not depend on the working directory.
// data/raw is git-ignored.
inline std::filesystem::path defaultSaveDir()
{
    return std::filesystem::u8path(MVROAD_SAVE_DIR);
}

} // namespace mvroad::config
