// Slow-motion recorder: every frame goes to a rolling buffer in RAM, the video is written after capture.
// Usage: MindVisionSlowMotion.exe [exposure_ms] [seconds]   (default 3 ms, 5 s; Q on the preview stops early)
// Output: C++/outputs/slowmo/slowmo_cpp_<exposure>ms_<timestamp>.mp4, played back at 60 fps.
// Same pipeline as src/mindvision_slowmo.py.

#include "CameraConfig.hpp"
#include "CameraManager.hpp"

#include <opencv2/highgui.hpp>
#include <opencv2/videoio.hpp>

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>

namespace {

constexpr double PLAYBACK_FPS = 60.0;
constexpr double WARMUP_S = 0.5;  // frame rate is measured this long before recording, to size the ring buffer
constexpr double MARGIN = 1.1;    // 10% spare slots in case the camera runs a little faster while recording
constexpr int RENDER_EVERY = 100;  // every 20 dropped ~4% of frames at 3 ms (imshow stalls grab)
constexpr const char* WINDOW_NAME = "MindVision - Slow Motion (C++)";

using Clock = std::chrono::steady_clock;
double secondsSince(Clock::time_point t) { return std::chrono::duration<double>(Clock::now() - t).count(); }

// Slot index of the i-th oldest frame in a ring of `capacity` slots after `written` frames.
long orderedSlot(long i, long written, long capacity)
{
    return written <= capacity ? i : (written + i) % capacity;
}

// Frames per second of grab + ISP, timed from the first frame so camera start-up does not count.
double measureFps(CameraHandle cam, const tSdkImageResolution& res, BYTE* scratch)
{
    long n = -1;
    Clock::time_point start{};
    while (n <= 0 || secondsSince(start) < WARMUP_S) {
        tSdkFrameHead head{};
        BYTE* raw = nullptr;
        mvroad::checkSdk(CameraGetImageBuffer(cam, &head, &raw, 1000), "CameraGetImageBuffer");
        const bool sameSize = head.iWidth == res.iWidth && head.iHeight == res.iHeight;
        const CameraSdkStatus processed = sameSize ? CameraImageProcess(cam, raw, scratch, &head) : CAMERA_STATUS_FAILED;
        CameraReleaseImageBuffer(cam, raw);
        if (!sameSize) throw std::runtime_error("Resolusi berubah saat mengukur fps.");
        mvroad::checkSdk(processed, "CameraImageProcess");
        if (++n == 0) start = Clock::now();
    }
    return n / secondsSince(start);
}

int run(double exposureMs, double seconds)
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
    checkSdk(CameraSetAeState(cam, FALSE), "CameraSetAeState");
    checkSdk(CameraSetExposureTime(cam, exposureMs * 1000.0), "CameraSetExposureTime");
    checkSdk(CameraSetFrameSpeed(cam, cap.iFrameSpeedDesc - 1), "CameraSetFrameSpeed");
    checkSdk(CameraSetTriggerMode(cam, 0), "CameraSetTriggerMode");
    double exposureUs = 0;
    checkSdk(CameraGetExposureTime(cam, &exposureUs), "CameraGetExposureTime");
    tSdkImageResolution res{};
    checkSdk(CameraGetImageResolution(cam, &res), "CameraGetImageResolution");
    const int type = mono ? CV_8UC1 : CV_8UC3;
    const size_t frameBytes = static_cast<size_t>(res.iWidth) * res.iHeight * (mono ? 1 : 3);

    // Input manual aperture & focus distance sebelum rekam
    std::string lens_note, aperture_note, focus_note;
    std::printf("Lensa (mis. 16mm): ");
    std::getline(std::cin, lens_note);
    std::printf("Aperture di dial lensa (mis. f/2.8): ");
    std::getline(std::cin, aperture_note);
    std::printf("Jarak fokus (mis. 1.2m): ");
    std::getline(std::cin, focus_note);

    checkSdk(CameraPlay(cam), "CameraPlay");
    std::unique_ptr<BYTE[]> scratch(new BYTE[frameBytes]);
    const double fps = measureFps(cam, res, scratch.get());
    const long capacity = static_cast<long>(std::ceil(seconds * fps * MARGIN));
    std::unique_ptr<BYTE[]> ring(new BYTE[frameBytes * capacity]);  // rolling buffer in RAM, left uninitialised
    std::printf("Exposure terbaca: %.3f ms | %dx%d | fps terukur %.1f | buffer %ld frame (%.0f MB) | rekam %g s\n",
                exposureUs / 1000.0, res.iWidth, res.iHeight, fps, capacity, frameBytes * capacity / 1048576.0, seconds);

    const std::filesystem::path dir = std::filesystem::u8path(MVROAD_OUTPUT_DIR) / "slowmo";
    std::filesystem::create_directories(dir);
    char stamp[32], metaname[96];
    const std::time_t now = std::time(nullptr);
    std::tm local{};
    localtime_s(&local, &now);
    std::strftime(stamp, sizeof stamp, "%Y%m%d_%H%M%S", &local);
    std::snprintf(metaname, sizeof metaname, "slowmo_cpp_%gms_%s.jsonl", exposureMs, stamp);
    const std::filesystem::path meta_path = dir / metaname;
    std::ofstream meta_file(meta_path);

    // Tulis "setup info" sebagai baris pertama
    auto escapeJson = [](const std::string& s) {
        std::string out;
        out.reserve(s.size() + 4);
        for (char c : s) {
            if (c == '"') out += "\\\"";
            else if (c == '\\') out += "\\\\";
            else if (c == '\n') out += "\\n";
            else if (c == '\r') out += "\\r";
            else if (c == '\t') out += "\\t";
            else out += c;
        }
        return out;
    };
    meta_file << "{\"setup\":true"
              << ",\"exposure_ms\":" << exposureMs
              << ",\"exposure_us\":" << static_cast<long>(exposureUs)
              << ",\"frame_speed\":" << (cap.iFrameSpeedDesc - 1)
              << ",\"ae_state\":0"
              << ",\"trigger_mode\":0"
              << ",\"is_mono\":" << (mono ? "true" : "false")
              << ",\"lens\":\"" << escapeJson(lens_note) << "\""
              << ",\"aperture\":\"" << escapeJson(aperture_note) << "\""
              << ",\"focus_distance\":\"" << escapeJson(focus_note) << "\""
              << "}\n";

    cv::imshow(WINDOW_NAME, cv::Mat::zeros(res.iHeight, res.iWidth, type));  // create window now: first imshow stalls ~66 ms
    cv::waitKey(1);
    long written = 0, fails = 0;
    const auto start = Clock::now();
    while (secondsSince(start) < seconds) {
        tSdkFrameHead head{};
        BYTE* raw = nullptr;
        const CameraSdkStatus status = CameraGetImageBuffer(cam, &head, &raw, 1000);
        if (status != CAMERA_STATUS_SUCCESS) {
            ++fails;
            std::printf("Grab gagal: %d\n", status);
            continue;
        }
        BYTE* slot = ring.get() + frameBytes * (written % capacity);
        const bool sameSize = head.iWidth == res.iWidth && head.iHeight == res.iHeight;
        const CameraSdkStatus processed =
            sameSize ? CameraImageProcess(cam, raw, slot, &head) : CAMERA_STATUS_FAILED;  // ISP writes straight into the ring
        CameraReleaseImageBuffer(cam, raw);
        if (!sameSize) throw std::runtime_error("Resolusi berubah saat merekam.");
        checkSdk(processed, "CameraImageProcess");

        // sidecar metadata per frame
        meta_file << "{\"frame\":" << written
                  << ",\"ts_ms\":" << (head.uiTimeStamp / 10.0)  // SDK unit: 0.1 ms
                  << ",\"exp_us\":" << head.uiExpTime
                  << ",\"gain\":" << head.fAnalogGain
                  << "}\n";

        ++written;
        if (written % RENDER_EVERY == 0) {
            cv::imshow(WINDOW_NAME, cv::Mat(res.iHeight, res.iWidth, type, slot));
            const int key = cv::waitKey(1) & 0xFF;
            if (key == 'q' || key == 'Q') break;
        }
    }
    const double elapsed = secondsSince(start);
    meta_file.close();
    cv::destroyAllWindows();
    CameraPause(cam);

    const double captureFps = written / elapsed;
    const long frames = written < capacity ? written : capacity;
    std::printf("Rekam selesai: %ld frame dalam %.2f s = %.1f fps | gagal %ld\n", written, elapsed, captureFps, fails);
    if (written > capacity) {
        std::printf("Buffer penuh: %ld frame terlama ditimpa, video berisi %ld frame terbaru\n", written - capacity, capacity);
    }

    char name[96];  // reuses dir and stamp from the metadata file, so both share one timestamp
    std::snprintf(name, sizeof name, "slowmo_cpp_%gms_%s.mp4", exposureMs, stamp);
    const std::filesystem::path path = dir / name;

    cv::VideoWriter writer(path.string(), cv::VideoWriter::fourcc('m', 'p', '4', 'v'), PLAYBACK_FPS,
                           {res.iWidth, res.iHeight}, !mono);
    if (!writer.isOpened()) throw std::runtime_error("Tidak bisa membuat video: " + path.string());
    const auto t0 = Clock::now();
    for (long i = 0; i < frames; ++i) {
        writer.write(cv::Mat(res.iHeight, res.iWidth, type, ring.get() + frameBytes * orderedSlot(i, written, capacity)));
    }
    writer.release();
    std::printf("Video: %s\n", path.string().c_str());
    std::printf("Metadata: %s\n", meta_path.string().c_str());
    std::printf("RESULT lang=cpp exposure_ms=%.3f frames=%ld capture_fps=%.1f playback_fps=%.0f video_s=%.1f "
                "slowdown=%.1fx write_s=%.1f\n",
                exposureUs / 1000.0, frames, captureFps, PLAYBACK_FPS, frames / PLAYBACK_FPS,
                captureFps / PLAYBACK_FPS, secondsSince(t0));
    return 0;
}

} // namespace

int main(int argc, char** argv)
{
    // self-check (Release builds too): a wrapped ring (capacity 5, 7 written) is read oldest-first as slots 2,3,4,0,1
    if (orderedSlot(0, 7, 5) != 2 || orderedSlot(3, 7, 5) != 0 || orderedSlot(2, 3, 5) != 2) {
        std::cerr << "orderedSlot self-check gagal" << std::endl;
        return 2;
    }
    try {
        return run(argc > 1 ? std::atof(argv[1]) : 3.0, argc > 2 ? std::atof(argv[2]) : 5.0);
    } catch (const std::exception& error) {
        std::cerr << "\nERROR:\n" << error.what() << std::endl;
        return 1;
    }
}
