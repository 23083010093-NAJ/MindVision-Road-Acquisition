#include "Application.hpp"

#include "CameraConfig.hpp"
#include "CameraManager.hpp"
#include "ImageAcquisition.hpp"
#include "ImageSaver.hpp"

#include <opencv2/highgui.hpp>

#include <atomic>
#include <chrono>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <string>

namespace mvroad {

namespace {

// Set from the console control handler (another thread), read by the main loop.
// Lets Ctrl+C end the loop normally so the camera is still released by RAII.
std::atomic<bool> g_stopRequested{false};

BOOL WINAPI onConsoleControl(DWORD type)
{
    if (type == CTRL_C_EVENT || type == CTRL_BREAK_EVENT) {
        g_stopRequested = true;
        return TRUE;  // handled: do not terminate the process
    }
    return FALSE;
}

// SDK strings are fixed char[32] fields; do not rely on a terminating zero.
template <std::size_t N>
std::string sdkString(const char (&field)[N])
{
    return std::string(field, strnlen(field, N));
}

// Closes the OpenCV windows when run() leaves, normally or by exception.
struct WindowGuard {
    WindowGuard() = default;
    WindowGuard(const WindowGuard&) = delete;
    WindowGuard& operator=(const WindowGuard&) = delete;
    ~WindowGuard()
    {
        try {
            cv::destroyAllWindows();
        } catch (const std::exception& error) {
            std::cerr << "Peringatan cleanup jendela OpenCV: " << error.what() << std::endl;
        }
    }
};

} // namespace

int Application::run()
{
    SetConsoleCtrlHandler(onConsoleControl, TRUE);

    // Declaration order = reverse destruction order:
    // window -> acquisition (pause, free buffer) -> camera (CameraUnInit) -> saver (finish last write).
    ImageSaver saver(config::defaultSaveDir());

    CameraManager camera;
    const auto& devices = camera.enumerate();
    std::cout << "Jumlah kamera terdeteksi: " << devices.size() << std::endl;
    if (devices.empty()) {
        throw std::runtime_error("Kamera MindVision tidak ditemukan oleh SDK. Periksa kabel USB 3.0 dan driver.");
    }

    camera.open(config::CAMERA_INDEX);
    const tSdkCameraDevInfo& info = camera.deviceInfo();
    std::cout << "Kamera: " << sdkString(info.acFriendlyName) << '\n'
              << "Serial: " << sdkString(info.acSn) << '\n'
              << "Port  : " << sdkString(info.acPortType) << '\n'
              << "Kamera berhasil dibuka." << std::endl;

    ImageAcquisition acquisition(camera.handle(), camera.capability());
    WindowGuard window;
    cv::namedWindow(config::WINDOW_NAME, cv::WINDOW_AUTOSIZE);

    std::cout << "Live preview aktif.\n"
              << "Automatic capture aktif.\n"
              << "Interval capture: " << config::CAPTURE_INTERVAL << " detik\n"
              << "Folder penyimpanan: " << saver.directory().string() << '\n'
              << "Tekan Q pada jendela preview untuk berhenti." << std::endl;

    using Clock = std::chrono::steady_clock;
    const auto interval = std::chrono::duration_cast<Clock::duration>(
        std::chrono::duration<double>(config::CAPTURE_INTERVAL));
    Clock::time_point lastCapture{};
    bool capturedOnce = false;  // the first frame is saved immediately, as in Python
    cv::Mat frame;              // reused every iteration: no per-frame allocation

    while (!g_stopRequested) {
        if (acquisition.grab(frame)) {
            cv::imshow(config::WINDOW_NAME, frame);

            const auto now = Clock::now();
            if (!capturedOnce || now - lastCapture >= interval) {
                saver.saveAsync(frame);
                lastCapture = now;
                capturedOnce = true;
            }
        } else {
            std::cerr << "Timeout: tidak ada frame dalam " << config::GRAB_TIMEOUT_MS << " ms." << std::endl;
        }

        // waitKey also pumps the window's message loop; never sleep in this loop.
        const int key = cv::waitKey(1) & 0xFF;
        if (key == 'q' || key == 'Q') {
            break;
        }
    }

    std::cout << "Menghentikan akuisisi..." << std::endl;
    return 0;
}

} // namespace mvroad
