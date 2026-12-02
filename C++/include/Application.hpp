#pragma once

namespace mvroad {

// Whole program flow: detect and open the camera, run the live preview with
// interval-based automatic capture, stop on Q (or Ctrl+C), release everything.
// Resources are owned by RAII objects inside run(), so cleanup also happens on errors.
class Application {
public:
    // Returns the process exit code. Throws on unrecoverable SDK/camera errors.
    int run();
};

} // namespace mvroad
