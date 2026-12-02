#pragma once

#include <opencv2/core.hpp>

#include <chrono>
#include <filesystem>
#include <future>
#include <string>

namespace mvroad {

// Saves numbered, timestamped PNG files into one dataset folder:
//   IMG_00001_20261130_143015_123456.png  (IMG_<count>_<YYYYMMDD_HHMMSS_microseconds>.png)
//
// PNG encoding runs on a background task so the preview/acquisition loop is not
// blocked. At most one save is in flight; a new save first waits for the previous one.
class ImageSaver {
public:
    explicit ImageSaver(std::filesystem::path directory);  // creates the folder if missing
    ~ImageSaver();                                         // waits for the pending save

    ImageSaver(const ImageSaver&) = delete;
    ImageSaver& operator=(const ImageSaver&) = delete;

    // Copies `frame`, assigns the next number and the current local time, and
    // writes it in the background. The result is printed to the console.
    void saveAsync(const cv::Mat& frame);

    // Blocks until the last save has finished.
    void wait();

    const std::filesystem::path& directory() const noexcept { return directory_; }
    int count() const noexcept { return count_; }

    // IMG_<index:05>_<local YYYYMMDD_HHMMSS>_<microseconds:06>.png
    static std::string makeFileName(int index, std::chrono::system_clock::time_point time);

private:
    std::filesystem::path directory_;
    int count_ = 0;
    std::future<void> pending_;
};

} // namespace mvroad
