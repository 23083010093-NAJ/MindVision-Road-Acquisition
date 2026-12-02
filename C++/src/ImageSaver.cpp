#include "ImageSaver.hpp"

#include <opencv2/imgcodecs.hpp>

#include <ctime>
#include <exception>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <utility>

namespace mvroad {

ImageSaver::ImageSaver(std::filesystem::path directory)
    : directory_(std::move(directory))
{
    std::error_code error;
    std::filesystem::create_directories(directory_, error);
    if (error || !std::filesystem::is_directory(directory_)) {
        throw std::runtime_error("Tidak dapat membuat folder penyimpanan " + directory_.string() + ": "
                                 + error.message());
    }
}

ImageSaver::~ImageSaver()
{
    wait();
}

void ImageSaver::wait()
{
    if (pending_.valid()) {
        pending_.get();  // the task catches its own exceptions, so this never throws
    }
}

std::string ImageSaver::makeFileName(int index, std::chrono::system_clock::time_point time)
{
    using namespace std::chrono;

    const std::time_t seconds = system_clock::to_time_t(time);
    std::tm local{};
#ifdef _WIN32
    localtime_s(&local, &seconds);
#else
    localtime_r(&seconds, &local);
#endif
    // to_time_t truncates toward zero, so take the sub-second part from the same truncation.
    const auto micros = duration_cast<microseconds>(time - system_clock::from_time_t(seconds)).count();

    std::ostringstream name;
    name << "IMG_" << std::setw(5) << std::setfill('0') << index << '_'
         << std::put_time(&local, "%Y%m%d_%H%M%S") << '_'
         << std::setw(6) << std::setfill('0') << micros << ".png";
    return name.str();
}

void ImageSaver::saveAsync(const cv::Mat& frame)
{
    // Name and number are fixed now (capture time), not when the background write runs.
    const std::filesystem::path path = directory_ / makeFileName(++count_, std::chrono::system_clock::now());

    wait();  // keep at most one write in flight
    pending_ = std::async(std::launch::async, [image = frame.clone(), path]() {
        try {
            if (cv::imwrite(path.string(), image)) {
                std::cout << "Gambar tersimpan: " << path.string() << std::endl;
            } else {
                std::cerr << "Gagal menyimpan: " << path.string() << std::endl;
            }
        } catch (const std::exception& error) {
            std::cerr << "Gagal menyimpan: " << path.string() << " (" << error.what() << ")" << std::endl;
        }
    });
}

} // namespace mvroad
