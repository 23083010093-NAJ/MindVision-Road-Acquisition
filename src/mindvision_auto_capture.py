import os
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

# ============================================================
# 1. MINDVISION SDK CONFIGURATION
# ============================================================

# Default follows the developer's installation path.
# Override with the MINDVISION_SDK_DIR environment variable if needed.
SDK_DIR = os.environ.get(
    "MINDVISION_SDK_DIR",
    r"C:\Program Files (x86)\MindVision\Demo\Python\Basic"
)

if not os.path.isdir(SDK_DIR):
    raise FileNotFoundError(
        f"MindVision SDK folder not found: {SDK_DIR}\n"
        "Set MINDVISION_SDK_DIR to the folder containing mvsdk.py."
    )

if SDK_DIR not in sys.path:
    sys.path.insert(0, SDK_DIR)

# Keep this handle alive while the program is running so Windows can
# locate SDK DLL dependencies in SDK_DIR.
dll_directory_handle = None
if hasattr(os, "add_dll_directory"):
    dll_directory_handle = os.add_dll_directory(SDK_DIR)

import mvsdk  # noqa: E402


# ============================================================
# 2. ACQUISITION CONFIGURATION
# ============================================================

CAMERA_INDEX = 0
CAPTURE_INTERVAL = 1.0  # Save one image every 1 second.

# Resolved from this file, not the working directory; data/raw is git-ignored.
SAVE_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
SAVE_DIR.mkdir(parents=True, exist_ok=True)

WINDOW_NAME = "MindVision - Automatic Capture"


# ============================================================
# 3. RESOURCE REFERENCES
# ============================================================

camera_handle = None
frame_buffer = None
sdk_initialized = False


def cleanup():
    """Close the preview and release camera/SDK resources safely."""
    global camera_handle, frame_buffer

    try:
        cv2.destroyAllWindows()
    except cv2.error as error:
        print("OpenCV window cleanup warning:", error)

    if camera_handle is not None:
        try:
            mvsdk.CameraUnInit(camera_handle)
            print("Kamera berhasil ditutup.")
        except Exception as error:
            print("Camera cleanup error:", error)
        finally:
            camera_handle = None

    if frame_buffer is not None:
        try:
            mvsdk.CameraAlignFree(frame_buffer)
            print("Frame buffer berhasil dilepas.")
        except Exception as error:
            print("Buffer cleanup error:", error)
        finally:
            frame_buffer = None

    # Some SDK wrapper versions expose this function; others may not.
    if sdk_initialized and hasattr(mvsdk, "CameraSdkUnInit"):
        try:
            mvsdk.CameraSdkUnInit()
        except Exception as error:
            print("SDK cleanup warning:", error)


def main():
    global camera_handle, frame_buffer, sdk_initialized

    try:
        # ----------------------------------------------------
        # 4. SDK INITIALIZATION AND DEVICE ENUMERATION
        # ----------------------------------------------------
        status = mvsdk.CameraSdkInit(1)
        if status != 0:
            raise RuntimeError(
                f"SDK initialization failed with code: {status}"
            )
        sdk_initialized = True

        devices = mvsdk.CameraEnumerateDevice()
        if not devices:
            raise RuntimeError("MindVision camera was not found by the SDK.")

        if CAMERA_INDEX >= len(devices):
            raise IndexError(
                f"CAMERA_INDEX={CAMERA_INDEX} is unavailable. "
                f"Detected cameras: {len(devices)}"
            )

        device = devices[CAMERA_INDEX]
        print("Kamera:", device.GetFriendlyName())
        print("Serial:", device.GetSn())
        print("Port:", device.GetPortType())

        # ----------------------------------------------------
        # 5. CAMERA INITIALIZATION
        # ----------------------------------------------------
        camera_handle = mvsdk.CameraInit(device, -1, -1)
        print("Kamera berhasil dibuka.")

        capability = mvsdk.CameraGetCapability(camera_handle)
        is_mono = capability.sIspCapacity.bMonoSensor != 0

        if is_mono:
            mvsdk.CameraSetIspOutFormat(
                camera_handle,
                mvsdk.CAMERA_MEDIA_TYPE_MONO8
            )
            channels = 1
            print("Mode sensor: MONO8")
        else:
            mvsdk.CameraSetIspOutFormat(
                camera_handle,
                mvsdk.CAMERA_MEDIA_TYPE_BGR8
            )
            channels = 3
            print("Mode sensor: BGR8")

        # ----------------------------------------------------
        # 6. FRAME BUFFER ALLOCATION
        # ----------------------------------------------------
        width_max = capability.sResolutionRange.iWidthMax
        height_max = capability.sResolutionRange.iHeightMax
        buffer_size = width_max * height_max * channels

        frame_buffer = mvsdk.CameraAlignMalloc(buffer_size, 16)
        if not frame_buffer:
            raise RuntimeError("Failed to allocate camera frame buffer.")

        # Continuous acquisition mode.
        mvsdk.CameraSetTriggerMode(camera_handle, 0)
        mvsdk.CameraPlay(camera_handle)

        print("Live preview aktif.")
        print("Automatic capture aktif.")
        print(f"Interval capture: {CAPTURE_INTERVAL} detik")
        print(f"Folder penyimpanan: {SAVE_DIR}")
        print("Tekan Q pada jendela preview untuk berhenti.")

        # ----------------------------------------------------
        # 7. LIVE PREVIEW AND AUTOMATIC CAPTURE
        # ----------------------------------------------------
        count = 0
        last_capture = 0.0

        while True:
            raw_data = None
            try:
                raw_data, frame_head = mvsdk.CameraGetImageBuffer(
                    camera_handle, 1000
                )

                mvsdk.CameraImageProcess(
                    camera_handle,
                    raw_data,
                    frame_buffer,
                    frame_head
                )

                # Preserve the orientation adjustment used in the
                # working test program on the developer's computer.
                if hasattr(mvsdk, "CameraFlipFrameBuffer"):
                    mvsdk.CameraFlipFrameBuffer(
                        frame_buffer,
                        frame_head,
                        1
                    )

                frame_data = (
                    mvsdk.c_ubyte * frame_head.uBytes
                ).from_address(frame_buffer)
                frame = np.frombuffer(
                    frame_data,
                    dtype=np.uint8
                )

                if is_mono:
                    frame = frame.reshape(
                        (frame_head.iHeight, frame_head.iWidth)
                    ).copy()
                else:
                    frame = frame.reshape(
                        (frame_head.iHeight, frame_head.iWidth, 3)
                    ).copy()

            finally:
                if raw_data is not None:
                    mvsdk.CameraReleaseImageBuffer(
                        camera_handle,
                        raw_data
                    )

            cv2.imshow(WINDOW_NAME, frame)

            now = time.monotonic()
            if now - last_capture >= CAPTURE_INTERVAL:
                count += 1
                timestamp = datetime.now().strftime(
                    "%Y%m%d_%H%M%S_%f"
                )
                filename = f"IMG_{count:05d}_{timestamp}.png"
                filepath = SAVE_DIR / filename

                saved = cv2.imwrite(str(filepath), frame)
                if saved:
                    print("Gambar tersimpan:", filepath)
                else:
                    print("Gagal menyimpan:", filepath)

                last_capture = now

            if (cv2.waitKey(1) & 0xFF) in (ord("q"), ord("Q")):
                break

    finally:
        cleanup()
        print("Program selesai.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("\nERROR:")
        print(type(exc).__name__, str(exc))
