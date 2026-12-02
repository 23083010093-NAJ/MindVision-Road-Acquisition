#include "CameraManager.hpp"

#include "CameraConfig.hpp"

#include <iostream>
#include <sstream>
#include <stdexcept>

namespace mvroad {

void checkSdk(CameraSdkStatus status, const char* what)
{
    if (status == CAMERA_STATUS_SUCCESS) {
        return;
    }
    // CameraGetErrorString returns a static string owned by the SDK (never freed by us).
    const char* text = CameraGetErrorString(status);
    std::ostringstream message;
    message << what << " gagal (kode " << status << ")";
    if (text != nullptr && *text != '\0') {
        message << ": " << text;
    }
    throw std::runtime_error(message.str());
}

CameraManager::CameraManager()
{
    checkSdk(CameraSdkInit(config::SDK_LANGUAGE), "CameraSdkInit");
    // The C SDK has no CameraSdkUnInit: releasing each camera with CameraUnInit is all that is required.
}

CameraManager::~CameraManager()
{
    close();
}

const std::vector<tSdkCameraDevInfo>& CameraManager::enumerate()
{
    // In: capacity of the array. Out: number of cameras written to it.
    INT count = config::MAX_ENUMERATED_CAMERAS;
    devices_.assign(static_cast<size_t>(count), tSdkCameraDevInfo{});

    const CameraSdkStatus status = CameraEnumerateDevice(devices_.data(), &count);
    if (status == CAMERA_STATUS_NO_DEVICE_FOUND) {
        count = 0;  // not an error: reported to the user as "no camera"
    } else {
        checkSdk(status, "CameraEnumerateDevice");
    }
    devices_.resize(static_cast<size_t>(count < 0 ? 0 : count));
    return devices_;
}

void CameraManager::open(int index)
{
    if (opened_) {
        throw std::logic_error("Kamera sudah dibuka.");
    }
    if (index < 0 || static_cast<size_t>(index) >= devices_.size()) {
        std::ostringstream message;
        message << "CAMERA_INDEX=" << index << " tidak tersedia. Kamera terdeteksi: " << devices_.size();
        throw std::out_of_range(message.str());
    }

    device_ = devices_[static_cast<size_t>(index)];
    // -1, -1 = load the last used parameters / default team, as in the Python program.
    checkSdk(CameraInit(&device_, -1, -1, &handle_), "CameraInit");
    opened_ = true;
}

void CameraManager::close() noexcept
{
    if (!opened_) {
        return;
    }
    opened_ = false;  // set first so a failure below can never trigger a second CameraUnInit
    const CameraSdkStatus status = CameraUnInit(handle_);
    if (status == CAMERA_STATUS_SUCCESS) {
        std::cout << "Kamera berhasil ditutup." << std::endl;
    } else {
        std::cerr << "Peringatan: CameraUnInit gagal (kode " << status << ")." << std::endl;
    }
    handle_ = 0;
}

tSdkCameraCapbility CameraManager::capability() const
{
    if (!opened_) {
        throw std::logic_error("capability(): kamera belum dibuka.");
    }
    tSdkCameraCapbility cap{};
    checkSdk(CameraGetCapability(handle_, &cap), "CameraGetCapability");
    return cap;
}

} // namespace mvroad
