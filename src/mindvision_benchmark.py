"""Capture-speed benchmark: MindVision SDK only, no saving, preview every N frames.

Usage: python src/mindvision_benchmark.py [seconds] [exposure_ms]   (default 10 s, 3 ms; Q on the preview stops early)
Same pipeline as C++/src/benchmark.cpp so the two can be compared.
"""
import sys
import time

import cv2
import numpy as np

from mindvision_auto_capture import CAMERA_INDEX, mvsdk  # reuses the SDK path setup

RENDER_EVERY = 20
WINDOW_NAME = "MindVision - Benchmark (Python)"


def main(seconds, exposure_us):
    mvsdk.CameraSdkInit(1)
    devices = mvsdk.CameraEnumerateDevice()
    if len(devices) <= CAMERA_INDEX:
        raise RuntimeError("MindVision camera was not found by the SDK.")
    cam = mvsdk.CameraInit(devices[CAMERA_INDEX], -1, -1)
    buf = None
    try:
        cap = mvsdk.CameraGetCapability(cam)
        mono = cap.sIspCapacity.bMonoSensor != 0
        channels = 1 if mono else 3
        mvsdk.CameraSetIspOutFormat(cam, mvsdk.CAMERA_MEDIA_TYPE_MONO8 if mono else mvsdk.CAMERA_MEDIA_TYPE_BGR8)
        mvsdk.CameraSetAeState(cam, 0)  # manual exposure, otherwise AE overrides 3 ms
        mvsdk.CameraSetExposureTime(cam, exposure_us)
        mvsdk.CameraSetFrameSpeed(cam, cap.iFrameSpeedDesc - 1)  # highest speed mode
        mvsdk.CameraSetTriggerMode(cam, 0)
        exposure_ms = mvsdk.CameraGetExposureTime(cam) / 1000.0
        buf = mvsdk.CameraAlignMalloc(cap.sResolutionRange.iWidthMax * cap.sResolutionRange.iHeightMax * channels, 16)
        mvsdk.CameraPlay(cam)

        print(f"Kamera: {devices[CAMERA_INDEX].GetFriendlyName()}  exposure terbaca: {exposure_ms:.3f} ms  "
              f"frame speed: {mvsdk.CameraGetFrameSpeed(cam)}/{cap.iFrameSpeedDesc - 1}  render tiap {RENDER_EVERY} frame")

        frames = fails = renders = 0
        width = height = 0
        sec_frames, sec_start = 0, time.perf_counter()
        cap_fps = 0.0
        start = time.perf_counter()
        while (now := time.perf_counter()) - start < seconds:
            try:
                raw, head = mvsdk.CameraGetImageBuffer(cam, 1000)
            except mvsdk.CameraException as e:
                fails += 1
                print("Grab gagal:", e.error_code)
                continue
            try:
                mvsdk.CameraImageProcess(cam, raw, buf, head)
            finally:
                mvsdk.CameraReleaseImageBuffer(cam, raw)
            frames += 1
            sec_frames += 1
            width, height = head.iWidth, head.iHeight

            if now - sec_start >= 1.0:
                cap_fps = sec_frames / (now - sec_start)
                print(f"capture {cap_fps:7.1f} fps | display {renders / (now - start):5.1f} fps | "
                      f"frames {frames} | gagal {fails}")
                sec_frames, sec_start = 0, now

            if frames % RENDER_EVERY == 0:
                shape = (height, width) if mono else (height, width, 3)
                img = np.frombuffer((mvsdk.c_ubyte * head.uBytes).from_address(buf), np.uint8).reshape(shape).copy()
                renders += 1
                for i, text in enumerate((
                        f"Python capture {cap_fps:.1f} fps  display {renders / (now - start):.1f} fps",
                        f"{width}x{height}  exp {exposure_ms:.3f} ms  frames {frames}  fail {fails}")):
                    cv2.putText(img, text, (8, 22 + 22 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.55, 255, 1)
                cv2.imshow(WINDOW_NAME, img)
                if (cv2.waitKey(1) & 0xFF) in (ord("q"), ord("Q")):
                    break
        elapsed = time.perf_counter() - start
        stat = mvsdk.CameraGetFrameStatistic(cam)
        print(f"RESULT lang=python seconds={elapsed:.2f} frames={frames} capture_fps={frames / elapsed:.1f} "
              f"display_fps={renders / elapsed:.1f} ms_per_frame={1000 * elapsed / max(frames, 1):.3f} "
              f"fails={fails} exposure_ms={exposure_ms:.3f} res={width}x{height} "
              f"sdk_total={stat.iTotal} sdk_capture={stat.iCapture} sdk_lost={stat.iLost}")
    finally:
        mvsdk.CameraUnInit(cam)  # first: a failing destroyAllWindows must not leave the camera locked
        cv2.destroyAllWindows()
        if buf:
            mvsdk.CameraAlignFree(buf)


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 10.0,
         1000 * float(sys.argv[2]) if len(sys.argv) > 2 else 3000.0)
