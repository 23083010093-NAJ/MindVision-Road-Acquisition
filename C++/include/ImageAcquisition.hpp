#pragma once

#include "CameraManager.hpp"

#include <opencv2/core.hpp>

#include <cstddef>
#include <memory>

namespace mvroad {

// Configures the open camera for continuous acquisition and converts SDK frames
// into cv::Mat (CV_8UC1 for MONO8 sensors, CV_8UC3 for BGR8 sensors).
//
// Lifetime: must be destroyed before the CameraManager that owns the handle
// (declare it after the CameraManager so C++ destroys it first).
class ImageAcquisition {
public:
    ImageAcquisition(CameraHandle camera, const tSdkCameraCapbility& capability);
    ~ImageAcquisition();  // CameraPause, then the aligned buffer is freed by its deleter

    ImageAcquisition(const ImageAcquisition&) = delete;
    ImageAcquisition& operator=(const ImageAcquisition&) = delete;

    // Grabs, processes and flips one frame, then copies it into `frame`.
    // Returns false on timeout (no frame within GRAB_TIMEOUT_MS); throws on any other SDK error.
    // `frame` owns its pixels: it stays valid after the SDK buffers are released.
    bool grab(cv::Mat& frame);

    bool isMono() const noexcept { return mono_; }

private:
    struct AlignedFree {
        void operator()(BYTE* p) const noexcept { CameraAlignFree(p); }
    };

    CameraHandle camera_;
    bool mono_ = true;
    int channels_ = 1;
    std::size_t bufferSize_ = 0;
    std::unique_ptr<BYTE, AlignedFree> buffer_;  // ISP output buffer, allocated once
};

} // namespace mvroad
