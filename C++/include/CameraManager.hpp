#pragma once

// The MindVision headers use Windows types (BYTE, UINT, BOOL, HWND) without
// including <windows.h> themselves, so it must come first.
#include <windows.h>
#include <CameraApi.h>

#include <string>
#include <vector>

namespace mvroad {

// Throws std::runtime_error with the SDK's own error text when status != CAMERA_STATUS_SUCCESS.
void checkSdk(CameraSdkStatus status, const char* what);

// Owns the SDK session and one open camera (RAII).
// The camera is released by CameraUnInit in close() or the destructor, exactly once.
class CameraManager {
public:
    CameraManager();   // CameraSdkInit
    ~CameraManager();  // close()

    CameraManager(const CameraManager&) = delete;
    CameraManager& operator=(const CameraManager&) = delete;

    // CameraEnumerateDevice; returns the cameras currently attached.
    const std::vector<tSdkCameraDevInfo>& enumerate();

    // CameraInit on device `index` of the last enumeration (throws if out of range).
    void open(int index);

    // CameraUnInit. Safe to call more than once.
    void close() noexcept;

    bool isOpen() const noexcept { return opened_; }
    CameraHandle handle() const noexcept { return handle_; }
    const tSdkCameraDevInfo& deviceInfo() const noexcept { return device_; }

    // CameraGetCapability for the open camera.
    tSdkCameraCapbility capability() const;

private:
    CameraHandle handle_ = 0;
    bool opened_ = false;  // separate flag: the SDK does not document 0 as an invalid handle
    tSdkCameraDevInfo device_{};
    std::vector<tSdkCameraDevInfo> devices_;  // last enumeration, used by open()
};

} // namespace mvroad
