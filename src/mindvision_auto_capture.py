import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from PIL.TiffImagePlugin import IFDRational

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


def first_number(text):
    """'f/5.6' -> 5.6, '35mm' -> 35.0, '' -> None."""
    match = re.search(r"\d+(?:[.,]\d+)?", text)
    return float(match.group().replace(",", ".")) if match else None


def save_with_info(path, frame, model, notes, frame_head, taken):
    """Save JPG with a caption strip on top and EXIF readable in Windows Properties."""
    exposure_us = frame_head.uiExpTime
    gain = frame_head.fAnalogGain
    lines = [
        f"{model} | {taken:%Y-%m-%d %H:%M:%S.%f} | exp {exposure_us / 1000:.3f} ms | gain {gain:.2f}x",
        f"Lensa {notes['lens'] or '-'} | Aperture {notes['aperture'] or '-'} | Fokus {notes['focus'] or '-'}",
    ]
    # Strip is added above the image so the road pixels themselves stay untouched.
    strip = np.zeros((22 * len(lines) + 6,) + frame.shape[1:], np.uint8)
    for i, line in enumerate(lines):
        cv2.putText(strip, line, (6, 20 + 22 * i), cv2.FONT_HERSHEY_SIMPLEX,
                    0.45, (255, 255, 255), 1, cv2.LINE_AA)
    image = np.vstack([strip, frame])
    if image.ndim == 3:
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

    exif = Image.Exif()
    exif[0x010F] = "MindVision"                          # Make
    exif[0x0110] = model                                 # Model
    exif[0x010E] = " | ".join(lines)                     # ImageDescription
    exif[0x0132] = f"{taken:%Y:%m:%d %H:%M:%S}"          # DateTime
    sub = exif.get_ifd(0x8769)
    sub[0x9003] = f"{taken:%Y:%m:%d %H:%M:%S}"           # DateTimeOriginal
    sub[0x829A] = IFDRational(exposure_us, 1_000_000)    # ExposureTime (s)
    f_number = first_number(notes["aperture"])
    if f_number:
        sub[0x829D] = IFDRational(round(f_number * 10), 10)  # FNumber
    focal = first_number(notes["lens"])
    if focal:
        sub[0x920A] = IFDRational(round(focal * 10), 10)     # FocalLength (mm)
    Image.fromarray(image).save(path, quality=95, exif=exif)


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

        # Lens dials are mechanical; the camera cannot read them.
        notes = {
            "lens": input("Lensa (mis. 16mm): ").strip(),
            "aperture": input("Aperture di dial lensa (mis. f/2.8): ").strip(),
            "focus": input("Jarak fokus (mis. 1.2m): ").strip(),
        }
        model = device.acProductName.decode(errors="replace")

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
                taken = datetime.now()
                filename = f"IMG_{count:05d}_{taken:%Y%m%d_%H%M%S_%f}.jpg"
                filepath = SAVE_DIR / filename

                try:
                    save_with_info(filepath, frame, model, notes, frame_head, taken)
                    print("Gambar tersimpan:", filepath)
                except OSError as error:
                    print("Gagal menyimpan:", filepath, error)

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
