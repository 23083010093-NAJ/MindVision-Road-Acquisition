#include "ImageAcquisition.hpp"

#include "CameraConfig.hpp"

#include <iostream>
#include <sstream>
#include <stdexcept>

namespace mvroad {

namespace {

// Returns the raw buffer obtained from CameraGetImageBuffer to the SDK when it
// goes out of scope, including when an exception is thrown mid-processing.
class RawBufferGuard {
public:
    RawBufferGuard(CameraHandle camera, BYTE* raw) noexcept : camera_(camera), raw_(raw) {}
    ~RawBufferGuard()
    {
        const CameraSdkStatus status = CameraReleaseImageBuffer(camera_, raw_);
        if (status != CAMERA_STATUS_SUCCESS) {
            std::cerr << "Peringatan: CameraReleaseImageBuffer gagal (kode " << status << ")." << std::endl;
        }
    }
    RawBufferGuard(const RawBufferGuard&) = delete;
    RawBufferGuard& operator=(const RawBufferGuard&) = delete;

private:
    CameraHandle camera_;
    BYTE* raw_;
};

} // namespace

ImageAcquisition::ImageAcquisition(CameraHandle camera, const tSdkCameraCapbility& capability)
    : camera_(camera)
{
    // Sensor type decides the ISP output format (same logic as the Python program
    // and the official FirstStep demo).
    mono_ = capability.sIspCapacity.bMonoSensor != 0;
    channels_ = mono_ ? 1 : 3;
    checkSdk(CameraSetIspOutFormat(camera_, mono_ ? CAMERA_MEDIA_TYPE_MONO8 : CAMERA_MEDIA_TYPE_BGR8),
             "CameraSetIspOutFormat");
    std::cout << "Mode sensor: " << (mono_ ? "MONO8" : "BGR8") << std::endl;

    // Size for the largest resolution the camera supports, so a resolution change
    // in the camera settings can never overflow the buffer.
    const int widthMax = capability.sResolutionRange.iWidthMax;
    const int heightMax = capability.sResolutionRange.iHeightMax;
    if (widthMax <= 0 || heightMax <= 0) {
        throw std::runtime_error("Resolusi maksimum kamera tidak valid.");
    }
    bufferSize_ = static_cast<std::size_t>(widthMax) * static_cast<std::size_t>(heightMax)
                  * static_cast<std::size_t>(channels_);

    // 16-byte alignment as used by the SDK demos (allows SIMD in the ISP).
    buffer_.reset(CameraAlignMalloc(static_cast<int>(bufferSize_), 16));
    if (!buffer_) {
        throw std::runtime_error("Gagal mengalokasikan frame buffer kamera.");
    }

    checkSdk(CameraSetTriggerMode(camera_, 0), "CameraSetTriggerMode");  // 0 = continuous
    checkSdk(CameraPlay(camera_), "CameraPlay");
}

ImageAcquisition::~ImageAcquisition()
{
    // Stop streaming before the output buffer goes away. CameraUnInit (in
    // CameraManager) releases the camera itself afterwards.
    const CameraSdkStatus status = CameraPause(camera_);
    if (status != CAMERA_STATUS_SUCCESS) {
        std::cerr << "Peringatan: CameraPause gagal (kode " << status << ")." << std::endl;
    }
    buffer_.reset();
    std::cout << "Frame buffer berhasil dilepas." << std::endl;
}

bool ImageAcquisition::grab(cv::Mat& frame)
{
    tSdkFrameHead head{};
    BYTE* raw = nullptr;

    const CameraSdkStatus status = CameraGetImageBuffer(camera_, &head, &raw, config::GRAB_TIMEOUT_MS);
    if (status == CAMERA_STATUS_TIME_OUT) {
        return false;
    }
    checkSdk(status, "CameraGetImageBuffer");

    const RawBufferGuard guard(camera_, raw);  // released on every path below

    const std::size_t needed = static_cast<std::size_t>(head.iWidth) * static_cast<std::size_t>(head.iHeight)
                               * static_cast<std::size_t>(channels_);
    if (head.iWidth <= 0 || head.iHeight <= 0 || needed > bufferSize_) {
        std::ostringstream message;
        message << "Ukuran frame " << head.iWidth << "x" << head.iHeight
                << " melebihi frame buffer (" << bufferSize_ << " byte).";
        throw std::runtime_error(message.str());
    }

    // Raw sensor data -> MONO8/BGR8 in our buffer. May update head.iWidth/iHeight.
    checkSdk(CameraImageProcess(camera_, raw, buffer_.get(), &head), "CameraImageProcess");

    // Same orientation adjustment as the working Python program.
    if constexpr (config::FLIP_FLAGS != 0) {
        checkSdk(CameraFlipFrameBuffer(buffer_.get(), &head, config::FLIP_FLAGS), "CameraFlipFrameBuffer");
    }

    // Wrap without copying, then copy into `frame`. copyTo reuses frame's memory
    // when the size and type are unchanged, so no allocation per frame.
    const cv::Mat view(head.iHeight, head.iWidth, mono_ ? CV_8UC1 : CV_8UC3, buffer_.get());
    view.copyTo(frame);
    return true;
}

} // namespace mvroad
