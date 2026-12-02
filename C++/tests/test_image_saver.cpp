// Camera-free test for ImageSaver: file naming and PNG writing.
// Built as target `image_saver_test` (needs OpenCV only, not the MindVision SDK).
// Run: ctest --test-dir build -C Release --output-on-failure

#include "ImageSaver.hpp"

#include <opencv2/imgcodecs.hpp>

#include <chrono>
#include <ctime>
#include <filesystem>
#include <iostream>
#include <string>

namespace {

int failures = 0;

void check(bool ok, const std::string& what)
{
    std::cout << (ok ? "[PASS] " : "[FAIL] ") << what << std::endl;
    if (!ok) {
        ++failures;
    }
}

std::chrono::system_clock::time_point localTime(int y, int mo, int d, int h, int mi, int s, long long us)
{
    std::tm tm{};
    tm.tm_year = y - 1900;
    tm.tm_mon = mo - 1;
    tm.tm_mday = d;
    tm.tm_hour = h;
    tm.tm_min = mi;
    tm.tm_sec = s;
    tm.tm_isdst = -1;
    return std::chrono::system_clock::from_time_t(std::mktime(&tm)) + std::chrono::microseconds(us);
}

} // namespace

int main()
{
    using mvroad::ImageSaver;

    // 1. File name format
    check(ImageSaver::makeFileName(1, localTime(2026, 11, 30, 14, 30, 15, 123456))
              == "IMG_00001_20261130_143015_123456.png",
          "makeFileName: number + timestamp + microseconds");
    check(ImageSaver::makeFileName(42, localTime(2026, 1, 2, 3, 4, 5, 7))
              == "IMG_00042_20260102_030405_000007.png",
          "makeFileName: zero padding");

    // 2. Folder creation, sequential numbering and PNG writing
    const auto dir = std::filesystem::temp_directory_path() / "mvroad_image_saver_test" / "raw";
    std::filesystem::remove_all(dir.parent_path());
    {
        ImageSaver saver(dir);
        check(std::filesystem::is_directory(dir), "constructor creates the folder");

        const cv::Mat mono(48, 64, CV_8UC1, cv::Scalar(128));
        const cv::Mat color(48, 64, CV_8UC3, cv::Scalar(10, 20, 30));
        saver.saveAsync(mono);
        saver.saveAsync(color);
        saver.wait();
        check(saver.count() == 2, "counter increments per save");
    }

    int found = 0;
    for (const auto& entry : std::filesystem::directory_iterator(dir)) {
        const std::string name = entry.path().filename().string();
        const cv::Mat back = cv::imread(entry.path().string(), cv::IMREAD_UNCHANGED);
        const bool first = name.rfind("IMG_00001_", 0) == 0;
        const bool second = name.rfind("IMG_00002_", 0) == 0;
        check(first || second, "saved name is numbered: " + name);
        check(!back.empty() && back.cols == 64 && back.rows == 48
                  && back.channels() == (first ? 1 : 3),
              "PNG readable with the right size/channels: " + name);
        ++found;
    }
    check(found == 2, "exactly two files written");

    std::filesystem::remove_all(dir.parent_path());

    std::cout << (failures == 0 ? "ALL TESTS PASSED" : "TESTS FAILED") << std::endl;
    return failures == 0 ? 0 : 1;
}
