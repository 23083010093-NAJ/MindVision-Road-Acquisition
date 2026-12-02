// MindVision Automatic Road Image Acquisition (C++)
// C++ port of src/mindvision_auto_capture.py.

#include "Application.hpp"

#include <exception>
#include <iostream>

int main()
{
    int exitCode = 1;
    try {
        exitCode = mvroad::Application{}.run();
    } catch (const std::exception& error) {
        std::cerr << "\nERROR:\n" << error.what() << std::endl;
    } catch (...) {
        std::cerr << "\nERROR: unknown exception" << std::endl;
    }
    // All camera/SDK resources were released by the time run() returned or threw.
    std::cout << "Program selesai." << std::endl;
    return exitCode;
}
