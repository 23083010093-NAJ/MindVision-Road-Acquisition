"""Web GUI (Flask) for live preview and image capture with the MindVision camera.

Usage: python src/web_capture.py   then open http://127.0.0.1:5000
Photos go to data/raw/ exactly like mindvision_auto_capture.py (JPG + caption strip + EXIF).
Normal video goes to outputs/video/ (30 fps); slow motion to outputs/slowmo/ (every frame, played at 60 fps,
with the same per-frame JSONL sidecar as mindvision_slowmo.py).
"""
import json
import math
import threading
import time
from datetime import datetime

import cv2
import numpy as np
from flask import Flask, Response, jsonify, request

from mindvision_auto_capture import CAMERA_INDEX, SAVE_DIR, mvsdk, save_with_info
from mindvision_slowmo import MARGIN, OUTPUT_DIR as SLOWMO_DIR, PLAYBACK_FPS, ordered

EXPOSURE_MS_RANGE = (0.05, 1000.0)
INTERVAL_S_RANGE = (0.1, 3600.0)
NOTE_MAX_LEN = 40
SLOWMO_S_RANGE = (0.5, 10.0)  # RAM: about 100 MB per second at 333 fps, 640x480 mono
PREVIEW_FPS = 15
# shortcut: frames are taken every 1/30 s, so with exposure above ~33 ms the video plays faster than real time
NORMAL_FPS = 30
VIDEO_DIR = SLOWMO_DIR.parent / "video"

app = Flask(__name__)
lock = threading.Lock()
stop_event = threading.Event()  # set on Ctrl+C so the camera is released cleanly
state = {
    "exposure_ms": 3.0, "interval_s": 1.0, "slowmo_s": 3.0,
    "notes": {"lens": "", "aperture": "", "focus": ""},
    "auto": False, "snapshot": False, "saved": 0, "last_file": "",
    "fps": 0.0, "error": "", "exposure_dirty": True,
    "rec_mode": "", "rec_request": "", "rec_elapsed": 0.0, "last_video": "",
}
latest = {"jpeg": None}


def parse_settings(form, current):
    """Validate form values; return (new_settings, error). Values outside the ranges are rejected."""
    try:
        exposure = float(form.get("exposure_ms", current["exposure_ms"]))
        interval = float(form.get("interval_s", current["interval_s"]))
        slowmo = float(form.get("slowmo_s", current["slowmo_s"]))
    except ValueError:
        return None, "Eksposur, interval, dan durasi harus berupa angka."
    if not EXPOSURE_MS_RANGE[0] <= exposure <= EXPOSURE_MS_RANGE[1]:
        return None, f"Eksposur harus {EXPOSURE_MS_RANGE[0]}-{EXPOSURE_MS_RANGE[1]} ms."
    if not INTERVAL_S_RANGE[0] <= interval <= INTERVAL_S_RANGE[1]:
        return None, f"Interval harus {INTERVAL_S_RANGE[0]}-{INTERVAL_S_RANGE[1]} detik."
    if not SLOWMO_S_RANGE[0] <= slowmo <= SLOWMO_S_RANGE[1]:
        return None, f"Durasi slow motion harus {SLOWMO_S_RANGE[0]}-{SLOWMO_S_RANGE[1]} detik."
    notes = {k: form.get(k, current["notes"][k]).strip()[:NOTE_MAX_LEN] for k in ("lens", "aperture", "focus")}
    return {"exposure_ms": exposure, "interval_s": interval, "slowmo_s": slowmo, "notes": notes}, ""


def write_video(path, frames, fps, mono):
    """Write frames (oldest first) to an MP4; return an error text or ''."""
    h, w = frames[0].shape[:2]
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h), isColor=not mono)
    if not writer.isOpened():
        return f"Tidak bisa membuat video: {path.name}"
    for frame in frames:
        writer.write(frame)
    writer.release()
    return ""


def finish_slowmo(ring, count, meta, stamp, mono):
    """Runs on its own thread so grabbing and the preview keep going while the MP4 is written."""
    SLOWMO_DIR.mkdir(parents=True, exist_ok=True)
    base = SLOWMO_DIR / f"slowmo_web_{meta[0]['exposure_ms']:g}ms_{stamp}"
    with open(base.with_suffix(".jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(m) + "\n" for m in meta)
    error = write_video(base.with_suffix(".mp4"), ordered(ring, count), PLAYBACK_FPS, mono)
    with lock:
        state["error"] = error or state["error"]
        state["last_video"] = "" if error else base.with_suffix(".mp4").name
        state["rec_mode"] = ""


def camera_loop():
    """Grab frames forever: keep the latest JPEG for the preview and save when asked."""
    mvsdk.CameraSdkInit(1)
    devices = mvsdk.CameraEnumerateDevice()
    if len(devices) <= CAMERA_INDEX:
        state["error"] = "Kamera MindVision tidak ditemukan."
        return
    model = devices[CAMERA_INDEX].acProductName.decode(errors="replace")
    try:
        cam = mvsdk.CameraInit(devices[CAMERA_INDEX], -1, -1)
    except mvsdk.CameraException as e:
        state["error"] = f"Kamera tidak bisa dibuka (kode {e.error_code}); tutup program lain yang memakai kamera."
        return
    buf = None
    try:
        cap = mvsdk.CameraGetCapability(cam)
        mono = cap.sIspCapacity.bMonoSensor != 0
        mvsdk.CameraSetIspOutFormat(cam, mvsdk.CAMERA_MEDIA_TYPE_MONO8 if mono else mvsdk.CAMERA_MEDIA_TYPE_BGR8)
        mvsdk.CameraSetAeState(cam, 0)  # manual exposure, otherwise AE overrides the chosen value
        mvsdk.CameraSetFrameSpeed(cam, cap.iFrameSpeedDesc - 1)  # highest speed mode, as in mindvision_slowmo.py
        mvsdk.CameraSetTriggerMode(cam, 0)
        size = cap.sResolutionRange.iWidthMax * cap.sResolutionRange.iHeightMax * (1 if mono else 3)
        buf = mvsdk.CameraAlignMalloc(size, 16)
        mvsdk.CameraPlay(cam)

        last_save = last_preview = 0.0
        frames, fps_start = 0, time.monotonic()
        writer = ring = None
        rec_start = last_vframe = 0.0
        rec_count, meta, stamp = 0, [], ""
        while not stop_event.is_set():
            if state["exposure_dirty"]:  # SDK calls stay on this thread
                mvsdk.CameraSetExposureTime(cam, state["exposure_ms"] * 1000.0)
                state["exposure_dirty"] = False
            try:
                raw, head = mvsdk.CameraGetImageBuffer(cam, 1000)
            except mvsdk.CameraException as e:
                state["error"] = f"Grab gagal: {e.error_code}"
                continue
            try:
                mvsdk.CameraImageProcess(cam, raw, buf, head)
                mvsdk.CameraFlipFrameBuffer(buf, head, 1)  # same orientation as mindvision_auto_capture.py
            finally:
                mvsdk.CameraReleaseImageBuffer(cam, raw)
            shape = (head.iHeight, head.iWidth) if mono else (head.iHeight, head.iWidth, 3)
            frame = np.frombuffer((mvsdk.c_ubyte * head.uBytes).from_address(buf), np.uint8).reshape(shape).copy()
            state["error"] = ""

            now = time.monotonic()
            frames += 1
            if now - fps_start >= 1.0:
                state["fps"] = round(frames / (now - fps_start), 1)
                frames, fps_start = 0, now
            if now - last_preview >= 1 / PREVIEW_FPS:  # browser preview is throttled; grabbing is not
                latest["jpeg"] = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()
                last_preview = now

            with lock:
                due = state["snapshot"] or (state["auto"] and now - last_save >= state["interval_s"])
                state["snapshot"] = False
                notes = dict(state["notes"])
                request_, state["rec_request"] = state["rec_request"], ""
                slowmo_s, cam_fps = state["slowmo_s"], state["fps"]

            if request_ in ("normal", "slowmo") and not state["rec_mode"]:
                stamp = f"{datetime.now():%Y%m%d_%H%M%S}"
                rec_start, last_vframe, rec_count = now, 0.0, 0
                if request_ == "normal":
                    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
                    path = VIDEO_DIR / f"video_{state['exposure_ms']:g}ms_{stamp}.mp4"
                    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), NORMAL_FPS,
                                             (frame.shape[1], frame.shape[0]), isColor=not mono)
                    if writer.isOpened():
                        state["rec_mode"], state["last_video"] = "normal", path.name
                    else:
                        state["error"], writer = f"Tidak bisa membuat video: {path.name}", None
                else:
                    ring = np.empty((math.ceil(max(cam_fps, 1.0) * slowmo_s * MARGIN),) + frame.shape, np.uint8)
                    meta = [{"setup": True, "exposure_ms": state["exposure_ms"], "exposure_us": head.uiExpTime,
                             "is_mono": mono, "seconds": slowmo_s, "lens": notes["lens"] or None,
                             "aperture": notes["aperture"] or None, "focus_distance": notes["focus"] or None}]
                    state["rec_mode"] = "slowmo"

            if state["rec_mode"] == "normal":
                if now - last_vframe >= 1 / NORMAL_FPS:
                    writer.write(frame)
                    last_vframe = now
                state["rec_elapsed"] = round(now - rec_start, 1)
                if request_ == "stop":
                    writer.release()
                    writer, state["rec_mode"] = None, ""
            elif state["rec_mode"] == "slowmo" and ring is not None:
                ring[rec_count % len(ring)] = frame
                meta.append({"frame": rec_count, "ts_ms": head.uiTimeStamp / 10.0,  # SDK unit: 0.1 ms
                             "exp_us": head.uiExpTime, "gain": head.fAnalogGain})
                rec_count += 1
                state["rec_elapsed"] = round(now - rec_start, 1)
                if now - rec_start >= slowmo_s or request_ == "stop":
                    threading.Thread(target=finish_slowmo, args=(ring, rec_count, meta, stamp, mono), daemon=True).start()
                    ring, meta = None, []  # rec_mode stays "slowmo" until the writer thread clears it
            if due:
                taken = datetime.now()
                path = SAVE_DIR / f"IMG_{state['saved'] + 1:05d}_{taken:%Y%m%d_%H%M%S_%f}.jpg"
                try:
                    save_with_info(path, frame, model, notes, head, taken)
                    state["saved"] += 1
                    state["last_file"] = path.name
                except OSError as e:
                    state["error"] = f"Gagal menyimpan: {e}"
                last_save = now
    finally:
        if writer is not None:
            writer.release()  # keep the normal video playable if the loop ends while recording
        mvsdk.CameraUnInit(cam)
        if buf:
            mvsdk.CameraAlignFree(buf)


@app.get("/")
def index():
    return PAGE


@app.get("/stream")
def stream():
    def frames():
        while True:
            jpeg = latest["jpeg"]
            if jpeg:
                yield b"--f\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
            time.sleep(1 / PREVIEW_FPS)
    return Response(frames(), mimetype="multipart/x-mixed-replace; boundary=f")


@app.get("/status")
def status():
    with lock:
        return jsonify({k: state[k] for k in ("exposure_ms", "interval_s", "slowmo_s", "notes", "auto", "saved",
                                              "last_file", "fps", "error", "rec_mode", "rec_elapsed", "last_video")})


@app.post("/settings")
def settings():
    with lock:
        new, error = parse_settings(request.form, state)
        if error:
            return jsonify({"ok": False, "error": error}), 400
        state["exposure_dirty"] = new["exposure_ms"] != state["exposure_ms"]
        state.update(new)
    return jsonify({"ok": True})


@app.post("/action/<name>")
def action(name):
    with lock:
        if name == "snapshot":
            state["snapshot"] = True
        elif name in ("start", "stop"):
            state["auto"] = name == "start"
        elif name in ("rec_normal", "rec_slowmo"):
            if state["rec_mode"]:
                return jsonify({"ok": False, "error": "Perekaman lain masih berjalan."}), 409
            state["rec_request"] = name[4:]
        elif name == "rec_stop":
            state["rec_request"] = "stop"
        else:
            return jsonify({"ok": False, "error": "Aksi tidak dikenal."}), 404
    return jsonify({"ok": True})


PAGE = """<!doctype html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Akuisisi Citra Jalan</title>
<style>
 body{font-family:system-ui,sans-serif;margin:0;padding:16px;background:#f4f4f4;color:#222}
 main{display:flex;gap:16px;flex-wrap:wrap;max-width:1100px;margin:auto}
 .preview{flex:1 1 640px} .preview img{width:100%;max-width:640px;background:#000;display:block}
 form{flex:1 1 280px;background:#fff;padding:16px;border-radius:8px}
 label{display:block;margin-top:10px;font-size:14px} input{width:100%;padding:6px;box-sizing:border-box}
 .btns{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px} button{padding:8px 12px;cursor:pointer}
 h2{font-size:15px;margin:16px 0 0} #status{margin-top:12px;font-size:14px;white-space:pre-line} .err{color:#b00020}
</style></head><body>
<h1 style="text-align:center;font-size:20px">Akuisisi Citra Permukaan Jalan</h1>
<main>
 <div class="preview"><img src="/stream" alt="Pratinjau langsung kamera"></div>
 <form id="f">
  <label>Eksposur (ms)<input name="exposure_ms" type="number" step="0.01" min="0.05" max="1000"></label>
  <label>Interval otomatis (detik)<input name="interval_s" type="number" step="0.1" min="0.1" max="3600"></label>
  <label>Durasi slow motion (detik)<input name="slowmo_s" type="number" step="0.5" min="0.5" max="10"></label>
  <label>Lensa<input name="lens" maxlength="40" placeholder="mis. 35mm"></label>
  <label>Aperture di dial lensa<input name="aperture" maxlength="40" placeholder="mis. f/2.8"></label>
  <label>Jarak fokus<input name="focus" maxlength="40" placeholder="mis. 2m"></label>
  <h2>Foto</h2>
  <div class="btns">
   <button type="button" onclick="act('snapshot')">Ambil 1 gambar</button>
   <button type="button" onclick="act('start')">Mulai otomatis</button>
   <button type="button" onclick="act('stop')">Berhenti</button>
  </div>
  <h2>Video</h2>
  <div class="btns">
   <button type="button" onclick="act('rec_normal')">Rekam normal</button>
   <button type="button" onclick="act('rec_slowmo')">Rekam slow motion</button>
   <button type="button" onclick="act('rec_stop')">Stop rekam</button>
  </div>
  <div id="status" role="status" aria-live="polite"></div>
 </form>
</main>
<script>
const f = document.getElementById('f'), st = document.getElementById('status');
let msg = '';
async function post(url, body) {
  const r = await fetch(url, {method: 'POST', body});
  const j = await r.json(); msg = j.ok ? '' : j.error; refresh();
}
f.onsubmit = e => e.preventDefault();  // Enter is not needed: fields save themselves while typing
let timer;
f.oninput = () => { clearTimeout(timer); timer = setTimeout(() => post('/settings', new FormData(f)), 500); };
function act(n) { post('/action/' + n); }
async function refresh(first) {
  const s = await (await fetch('/status')).json();
  if (first) { f.exposure_ms.value = s.exposure_ms; f.interval_s.value = s.interval_s; f.slowmo_s.value = s.slowmo_s;
    for (const k of ['lens', 'aperture', 'focus']) f[k].value = s.notes[k]; }
  const err = s.error || msg;
  st.textContent = `${s.auto ? 'Pengambilan otomatis: AKTIF' : 'Pengambilan otomatis: mati'}\\n` +
    `Kamera ${s.fps} fps | tersimpan ${s.saved} gambar\\nFoto terakhir: ${s.last_file || '-'}\\n` +
    (s.rec_mode ? `Merekam ${s.rec_mode === 'slowmo' ? 'slow motion' : 'normal'}: ${s.rec_elapsed} s\\n` : '') +
    `Video terakhir: ${s.last_video || '-'}` + (err ? `\\n${err}` : '');
  st.className = err ? 'err' : '';
}
refresh(true); setInterval(refresh, 1000);
</script></body></html>"""


if __name__ == "__main__":
    camera_thread = threading.Thread(target=camera_loop, daemon=True)
    camera_thread.start()
    print("Buka http://127.0.0.1:5000  (Ctrl+C untuk berhenti)")
    try:
        app.run(host="127.0.0.1", port=5000, threaded=True)
    finally:
        stop_event.set()
        camera_thread.join(timeout=5)  # loop ends within one grab (1 s timeout), then CameraUnInit runs
        print("Kamera dilepas." if not camera_thread.is_alive() else "Kamera belum sempat dilepas.")
