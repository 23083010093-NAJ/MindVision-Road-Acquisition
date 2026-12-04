// Capture-speed benchmark: MindVision SDK only, no saving, preview every N frames.
// Usage: MindVisionBenchmark.exe [seconds] [exposure_ms]   (default 10 s, 3 ms; Q on the preview stops early)
// Same pipeline as src/mindvision_benchmark.py so the two can be compared.

#include "CameraConfig.hpp"
#include "CameraManager.hpp"

#include <opencv2/highgui.hpp>
#include <opencv2/imgproc.hpp>

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>

namespace {

constexpr int RENDER_EVERY = 20;
constexpr const char* WINDOW_NAME = "MindVision - Benchmark (C++)";

using Clock = std::chrono::steady_clock;
double secondsSince(Clock::time_point t) { return std::chrono::duration<double>(Clock::now() - t).count(); }

int run(double seconds, double exposureSetUs)
{
    using mvroad::checkSdk;
    mvroad::CameraManager camera;
    if (camera.enumerate().size() <= static_cast<size_t>(mvroad::config::CAMERA_INDEX)) {
        throw std::runtime_error("Kamera MindVision tidak ditemukan oleh SDK.");
    }
    camera.open(mvroad::config::CAMERA_INDEX);
    const CameraHandle cam = camera.handle();
    const tSdkCameraCapbility cap = camera.capability();
    const bool mono = cap.sIspCapacity.bMonoSensor != 0;

    checkSdk(CameraSetIspOutFormat(cam, mono ? CAMERA_MEDIA_TYPE_MONO8 : CAMERA_MEDIA_TYPE_BGR8), "CameraSetIspOutFormat");
    checkSdk(CameraSetAeState(cam, FALSE), "CameraSetAeState");  // manual exposure, otherwise AE overrides 3 ms
    checkSdk(CameraSetExposureTime(cam, exposureSetUs), "CameraSetExposureTime");
    checkSdk(CameraSetFrameSpeed(cam, cap.iFrameSpeedDesc - 1), "CameraSetFrameSpeed");  // highest speed mode
    checkSdk(CameraSetTriggerMode(cam, 0), "CameraSetTriggerMode");
    double exposureUs = 0;
    checkSdk(CameraGetExposureTime(cam, &exposureUs), "CameraGetExposureTime");
    INT speed = 0;
    checkSdk(CameraGetFrameSpeed(cam, &speed), "CameraGetFrameSpeed");
    const double exposureMs = exposureUs / 1000.0;

    const int bufSize = cap.sResolutionRange.iWidthMax * cap.sResolutionRange.iHeightMax * (mono ? 1 : 3);
    std::unique_ptr<BYTE, decltype(&CameraAlignFree)> buf(CameraAlignMalloc(bufSize, 16), &CameraAlignFree);
    if (!buf) throw std::runtime_error("Gagal mengalokasikan frame buffer.");
    checkSdk(CameraPlay(cam), "CameraPlay");

    std::printf("Kamera: %s  exposure terbaca: %.3f ms  frame speed: %d/%d  render tiap %d frame\n",
                camera.deviceInfo().acFriendlyName, exposureMs, speed, cap.iFrameSpeedDesc - 1, RENDER_EVERY);

    long frames = 0, fails = 0, renders = 0, secFrames = 0;
    int width = 0, height = 0;
    double capFps = 0;
    cv::Mat img;
    const auto start = Clock::now();
    auto secStart = start;
    double elapsed = 0;
    while ((elapsed = secondsSince(start)) < seconds) {
        tSdkFrameHead head{};
        BYTE* raw = nullptr;
        const CameraSdkStatus status = CameraGetImageBuffer(cam, &head, &raw, 1000);
        if (status != CAMERA_STATUS_SUCCESS) {
            ++fails;
            std::printf("Grab gagal: %d\n", status);
            continue;
        }
        const CameraSdkStatus processed = CameraImageProcess(cam, raw, buf.get(), &head);
        CameraReleaseImageBuffer(cam, raw);
        checkSdk(processed, "CameraImageProcess");
        ++frames;
        ++secFrames;
        width = head.iWidth;
        height = head.iHeight;

        if (secondsSince(secStart) >= 1.0) {
            capFps = secFrames / secondsSince(secStart);
            std::printf("capture %7.1f fps | display %5.1f fps | frames %ld | gagal %ld\n",
                        capFps, renders / elapsed, frames, fails);
            secFrames = 0;
            secStart = Clock::now();
        }

        if (frames % RENDER_EVERY == 0) {
            cv::Mat(height, width, mono ? CV_8UC1 : CV_8UC3, buf.get()).copyTo(img);
            ++renders;
            char line[2][128];
            std::snprintf(line[0], sizeof line[0], "C++ capture %.1f fps  display %.1f fps", capFps, renders / elapsed);
            std::snprintf(line[1], sizeof line[1], "%dx%d  exp %.3f ms  frames %ld  fail %ld", width, height, exposureMs, frames, fails);
            for (int i = 0; i < 2; ++i) {
                cv::putText(img, line[i], {8, 22 + 22 * i}, cv::FONT_HERSHEY_SIMPLEX, 0.55, cv::Scalar::all(255), 1);
            }
            cv::imshow(WINDOW_NAME, img);
            const int key = cv::waitKey(1) & 0xFF;
            if (key == 'q' || key == 'Q') break;
        }
    }
    elapsed = secondsSince(start);
    tSdkFrameStatistic stat{};
    CameraGetFrameStatistic(cam, &stat);
    std::printf("RESULT lang=cpp seconds=%.2f frames=%ld capture_fps=%.1f display_fps=%.1f ms_per_frame=%.3f "
                "fails=%ld exposure_ms=%.3f res=%dx%d sdk_total=%d sdk_capture=%d sdk_lost=%d\n",
                elapsed, frames, frames / elapsed, renders / elapsed, 1000.0 * elapsed / (frames ? frames : 1),
                fails, exposureMs, width, height, stat.iTotal, stat.iCapture, stat.iLost);
    cv::destroyAllWindows();
    CameraPause(cam);  // stop streaming before buf is freed; CameraManager then calls CameraUnInit
    return 0;
}

} // namespace

int main(int argc, char** argv)
{
    try {
        return run(argc > 1 ? std::atof(argv[1]) : 10.0, argc > 2 ? 1000.0 * std::atof(argv[2]) : 3000.0);
    } catch (const std::exception& error) {
        std::cerr << "\nERROR:\n" << error.what() << std::endl;
        return 1;
    }
}
