"""Slow-motion recorder: every frame goes to a rolling buffer in RAM, the video is written after capture.

Usage: python src/mindvision_slowmo.py [exposure_ms] [seconds]   (default 3 ms, 5 s; Q on the preview stops early)
Output: outputs/slowmo/slowmo_python_<exposure>ms_<timestamp>.mp4, played back at 60 fps.
Same pipeline as C++/src/slowmo.cpp.
"""
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from mindvision_auto_capture import CAMERA_INDEX, mvsdk  # reuses the SDK path setup

PLAYBACK_FPS = 60
WARMUP_S = 0.5   # frame rate is measured this long before recording, to size the ring buffer
MARGIN = 1.1     # 10% spare slots in case the camera runs a little faster while recording
RENDER_EVERY = 100  # every 20 dropped ~4% of frames at 3 ms (imshow stalls grab)
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs" / "slowmo"
WINDOW_NAME = "MindVision - Slow Motion (Python)"


def ordered(ring, written):
    """Frames of the ring buffer, oldest first."""
    capacity = len(ring)
    if written <= capacity:
        return ring[:written]
    start = written % capacity
    return np.concatenate((ring[start:], ring[:start]))


def measure_fps(cam, res, scratch):
    """Frames per second of grab + ISP, timed from the first frame so camera start-up does not count."""
    n, start = -1, 0.0
    while n <= 0 or time.perf_counter() - start < WARMUP_S:
        raw, head = mvsdk.CameraGetImageBuffer(cam, 1000)
        try:
            if (head.iWidth, head.iHeight) != (res.iWidth, res.iHeight):
                raise RuntimeError(f"Resolusi berubah: {head.iWidth}x{head.iHeight}")
            mvsdk.CameraImageProcess(cam, raw, scratch.ctypes.data, head)
        finally:
            mvsdk.CameraReleaseImageBuffer(cam, raw)
        n += 1
        if n == 0:
            start = time.perf_counter()
    return n / (time.perf_counter() - start)


def main(exposure_ms, seconds):
    mvsdk.CameraSdkInit(1)
    devices = mvsdk.CameraEnumerateDevice()
    if len(devices) <= CAMERA_INDEX:
        raise RuntimeError("MindVision camera was not found by the SDK.")
    cam = mvsdk.CameraInit(devices[CAMERA_INDEX], -1, -1)
    try:
        cap = mvsdk.CameraGetCapability(cam)
        mono = cap.sIspCapacity.bMonoSensor != 0
        mvsdk.CameraSetIspOutFormat(cam, mvsdk.CAMERA_MEDIA_TYPE_MONO8 if mono else mvsdk.CAMERA_MEDIA_TYPE_BGR8)
        mvsdk.CameraSetAeState(cam, 0)
        mvsdk.CameraSetExposureTime(cam, exposure_ms * 1000.0)
        mvsdk.CameraSetFrameSpeed(cam, cap.iFrameSpeedDesc - 1)
        mvsdk.CameraSetTriggerMode(cam, 0)
        exposure_read = mvsdk.CameraGetExposureTime(cam) / 1000.0
        res = mvsdk.CameraGetImageResolution(cam)
        shape = (res.iHeight, res.iWidth) if mono else (res.iHeight, res.iWidth, 3)

        # Input manual aperture & focus distance sebelum rekam
        lens_note = input("Lensa (mis. 16mm): ").strip()
        aperture_note = input("Aperture di dial lensa (mis. f/2.8): ").strip()
        focus_note = input("Jarak fokus (mis. 1.2m): ").strip()

        # Buka file sidecar metadata sebelum kamera dimulai
        meta_path = OUTPUT_DIR / f"slowmo_python_{exposure_ms:g}ms_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
        meta_file = meta_path.open("w", encoding="utf-8")

        # Tulis "setup info" sebagai baris pertama: eksposure, gain, frame speed, lensa, fokus
        setup_meta = {
            "setup": True,
            "exposure_ms": exposure_ms,
            "exposure_us": int(exposure_read * 1000.0),
            "frame_speed": cap.iFrameSpeedDesc - 1 if 'cap' in dir() else None,
            "ae_state": 0,
            "trigger_mode": 0,
            "is_mono": mono,
            "lens": lens_note if lens_note else None,
            "aperture": aperture_note if aperture_note else None,
            "focus_distance": focus_note if focus_note else None,
        }
        meta_file.write(json.dumps(setup_meta) + "\n")

        mvsdk.CameraPlay(cam)
        fps = measure_fps(cam, res, np.empty(shape, np.uint8))
        ring = np.empty((math.ceil(seconds * fps * MARGIN),) + shape, np.uint8)  # rolling buffer in RAM
        print(f"Exposure terbaca: {exposure_read:.3f} ms | {res.iWidth}x{res.iHeight} | fps terukur {fps:.1f} | "
              f"buffer {len(ring)} frame ({ring.nbytes / 2**20:.0f} MB) | rekam {seconds} s")

        cv2.imshow(WINDOW_NAME, np.zeros(shape, np.uint8))  # create window now: first imshow stalls ~66 ms
        cv2.waitKey(1)
        written = fails = 0
        start = time.perf_counter()
        while (now := time.perf_counter()) - start < seconds:
            try:
                raw, head = mvsdk.CameraGetImageBuffer(cam, 1000)
            except mvsdk.CameraException as e:
                fails += 1
                print("Grab gagal:", e.error_code)
                continue
            slot = ring[written % len(ring)]
            try:
                if (head.iWidth, head.iHeight) != (res.iWidth, res.iHeight):
                    raise RuntimeError(f"Resolusi berubah saat merekam: {head.iWidth}x{head.iHeight}")
                mvsdk.CameraImageProcess(cam, raw, slot.ctypes.data, head)  # ISP writes straight into the ring
            finally:
                mvsdk.CameraReleaseImageBuffer(cam, raw)

            # sidecar metadata per frame
            meta_file.write(json.dumps({
                "frame": written,
                "ts_ms": head.uiTimeStamp / 10.0,  # SDK unit: 0.1 ms
                "exp_us": head.uiExpTime,
                "gain": head.fAnalogGain,
            }) + "\n")

            written += 1
            if written % RENDER_EVERY == 0:
                cv2.imshow(WINDOW_NAME, slot)
                if (cv2.waitKey(1) & 0xFF) in (ord("q"), ord("Q")):
                    break
        elapsed = time.perf_counter() - start
        meta_file.close()
    finally:
        mvsdk.CameraUnInit(cam)  # first: a failing destroyAllWindows must not leave the camera locked
        cv2.destroyAllWindows()

    capture_fps = written / elapsed
    frames = ordered(ring, written)
    print(f"Rekam selesai: {written} frame dalam {elapsed:.2f} s = {capture_fps:.1f} fps | gagal {fails}")
    if written > len(ring):
        print(f"Buffer penuh: {written - len(ring)} frame terlama ditimpa, video berisi {len(ring)} frame terbaru")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"slowmo_python_{exposure_ms:g}ms_{datetime.now():%Y%m%d_%H%M%S}.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), PLAYBACK_FPS,
                             (shape[1], shape[0]), isColor=not mono)
    if not writer.isOpened():
        raise RuntimeError(f"Tidak bisa membuat video: {path}")
    t0 = time.perf_counter()
    for frame in frames:
        writer.write(frame)
    writer.release()
    print(f"Video: {path}")
    print(f"Metadata: {meta_path}")
    print(f"RESULT lang=python exposure_ms={exposure_read:.3f} frames={len(frames)} capture_fps={capture_fps:.1f} "
          f"playback_fps={PLAYBACK_FPS} video_s={len(frames) / PLAYBACK_FPS:.1f} "
          f"slowdown={capture_fps / PLAYBACK_FPS:.1f}x write_s={time.perf_counter() - t0:.1f}")


if __name__ == "__main__":
    assert [int(x) for x in ordered(np.arange(5), 7)] == [2, 3, 4, 0, 1]  # self-check: wrapped ring is oldest-first
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 3.0,
         float(sys.argv[2]) if len(sys.argv) > 2 else 5.0)
