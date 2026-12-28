"""Image stitching with only an affine or a projective (homography) transform; lens distortion is assumed absent.

Usage: python src/stitch.py affine|projective output.png video.mp4
       python src/stitch.py affine|projective output.png img1 img2 [img3 ...]
Video: sharp, overlapping key frames are picked automatically. Images must be in capture order and overlap
(about 30-50%); camera JPGs lose their 50 px caption strip first. All numbers are also written to output.json.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

MODES = ("affine", "projective")
CAMERA_MODEL = "MV-SUA33GM"
INFO_STRIP_PX = 50   # caption strip height from save_with_info(): 2 lines x 22 px + 6
MIN_MATCHES = 10
RANSAC_PX = 3.0
VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv"}
KEY_SHIFT = 0.3      # new key frame once the view moved 30% of the frame, i.e. about 70% overlap
PICKS_PER_S = 15     # the sharpest frame of each 1/15 s of video is considered
# Road texture is soft and often motion-blurred: ORB's default FAST threshold (20) found no corners in 61% of
# real frames; CLAHE + threshold 5 left 10% without. Enhancement is used for matching only, never for output.
FAST_THRESHOLD = 5
CLAHE = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))


def source_of(path):
    """'kamera' when the EXIF model is the industrial camera, otherwise 'hp' (phone)."""
    try:
        model = Image.open(path).getexif().get(0x0110, "")
    except OSError:
        model = ""
    return "kamera" if CAMERA_MODEL in str(model) else "hp"


def load_gray(path, source):
    """Read as grayscale; drop the caption strip that mindvision_auto_capture.py puts on camera JPGs."""
    img = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError(f"Citra tidak bisa dibaca: {path}")
    if source == "kamera" and Path(path).suffix.lower() in {".jpg", ".jpeg"}:
        img = img[INFO_STRIP_PX:]  # old camera PNGs have no strip
    return img


def find_transform(img_from, img_to, mode):
    """3x3 matrix mapping img_from pixels onto img_to, plus match stats. Raises if too few matches."""
    orb = cv2.ORB_create(4000, fastThreshold=FAST_THRESHOLD)
    kp1, des1 = orb.detectAndCompute(CLAHE.apply(img_from), None)
    kp2, des2 = orb.detectAndCompute(CLAHE.apply(img_to), None)
    if des1 is None or des2 is None:
        raise ValueError("Tidak ada titik ciri (gambar terlalu polos atau gelap).")
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(des1, des2, k=2)
    good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]  # Lowe ratio test
    if len(good) < MIN_MATCHES:
        raise ValueError(f"Hanya {len(good)} pasangan titik cocok; foto kurang bertumpuk atau kurang bertekstur.")
    src = np.float32([kp1[m.queryIdx].pt for m in good])
    dst = np.float32([kp2[m.trainIdx].pt for m in good])
    if mode == "affine":
        A, mask = cv2.estimateAffine2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=RANSAC_PX)
        M = None if A is None else np.vstack([A, [0, 0, 1]])
    else:
        M, mask = cv2.findHomography(src, dst, cv2.RANSAC, RANSAC_PX)
    if M is None:
        raise ValueError("Transformasi tidak ditemukan.")
    inl = mask.ravel().astype(bool)
    h, w = img_from.shape[:2]
    box = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    area = cv2.contourArea(cv2.perspectiveTransform(box.reshape(-1, 1, 2), M)) / (w * h)
    if inl.sum() < MIN_MATCHES or not 0.5 < area < 2:  # neighbours never differ this much in scale
        raise ValueError(f"Transformasi tidak wajar (inlier {int(inl.sum())}, skala luas {area:.2f}).")
    proj = cv2.perspectiveTransform(src[inl].reshape(-1, 1, 2), M).reshape(-1, 2)
    err = float(np.sqrt(((proj - dst[inl]) ** 2).sum(1)).mean())
    return M, {"matches": len(good), "inliers": int(inl.sum()), "reproj_px": round(err, 3)}


def sharpness(img):
    """Variance of the Laplacian: lower means more motion blur (comparable only within one scene)."""
    return float(cv2.Laplacian(img, cv2.CV_64F).var())


def key_frames(path, mode):
    """Pick sharp key frames that overlap; return (frames, info). Speed may vary, only the shift counts."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"Video tidak bisa dibuka: {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    group_size = max(1, round(fps / PICKS_PER_S))
    keys, times, sharp = [], [], []
    candidate, total, skipped = None, 0, 0

    def shift_from_key(img):
        M, _ = find_transform(img, keys[-1], mode)
        h, w = img.shape[:2]
        x, y = cv2.perspectiveTransform(np.float32([[[w / 2, h / 2]]]), M)[0, 0]
        return max(abs(x - w / 2) / w, abs(y - h / 2) / h)

    def accept(item):
        keys.append(item[1]); times.append(round(item[2] / fps, 2)); sharp.append(round(item[0], 1))

    while True:
        group = []
        while len(group) < group_size:
            ok, frame = cap.read()
            if not ok:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            group.append((sharpness(gray), gray, total))
            total += 1
        if not group:
            break
        item = max(group, key=lambda g: g[0])
        if not keys:
            accept(item)
            continue
        try:
            shift = shift_from_key(item[1])
        except ValueError:
            if candidate is None:
                skipped += 1
                continue
            accept(candidate)  # overlap with the old key ran out: continue from the last frame that still matched
            candidate = None
            try:
                shift = shift_from_key(item[1])
            except ValueError:
                skipped += 1
                continue
        if shift >= KEY_SHIFT:
            accept(item)
            candidate = None
        elif shift >= 0.05:  # below 5% the camera is practically standing still
            candidate = item
    cap.release()
    if candidate is not None:
        accept(candidate)
    if len(keys) < 2:
        raise ValueError("Tidak ada gerakan yang bisa disambung (video gelap, polos, diam, atau terlalu buram).")
    return keys, {"fps": round(fps, 2), "frames": total, "duration_s": round(total / fps, 2), "key_times_s": times,
                  "key_sharpness": sharp, "skipped_groups": skipped}


def stitch(images, mode):
    """Chain pairwise transforms onto the first image's frame and paste everything onto one canvas."""
    if mode not in MODES:
        raise ValueError(f"Mode harus salah satu dari {MODES}")
    to_first, stats = [np.eye(3)], []
    for prev, cur in zip(images, images[1:]):
        M, s = find_transform(cur, prev, mode)
        to_first.append(to_first[-1] @ M)
        stats.append(s)

    corners = []
    for img, M in zip(images, to_first):
        h, w = img.shape[:2]
        c = np.float32([[0, 0], [w, 0], [w, h], [0, h]]).reshape(-1, 1, 2)
        corners.append(cv2.perspectiveTransform(c, M))
    pts = np.concatenate(corners).reshape(-1, 2)
    x0, y0 = np.floor(pts.min(0)).astype(int)
    x1, y1 = np.ceil(pts.max(0)).astype(int)
    shift = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], float)
    size = (int(x1 - x0), int(y1 - y0))
    if size[0] * size[1] > 50_000_000:  # a bad chained transform can explode the canvas
        raise ValueError(f"Kanvas {size} terlalu besar; transformasi berantai kemungkinan salah.")

    acc = np.zeros((size[1], size[0]), np.float32)
    weight = np.zeros_like(acc)
    for img, M in zip(images, to_first):
        H = shift @ M
        acc += cv2.warpPerspective(img.astype(np.float32), H, size)  # affine is the special case with last row 0 0 1
        weight += cv2.warpPerspective(np.ones(img.shape[:2], np.float32), H, size)
    pano = np.where(weight > 0, acc / np.maximum(weight, 1e-6), 0).astype(np.uint8)  # average where photos overlap
    return pano, stats, to_first


def main(argv):
    if len(argv) < 3 or argv[0] not in MODES:
        sys.exit(__doc__)
    mode, out, paths = argv[0], Path(argv[1]), [Path(p) for p in argv[2:]]
    is_video = len(paths) == 1 and paths[0].suffix.lower() in VIDEO_EXTS
    if not is_video and len(paths) < 2:
        sys.exit(__doc__)
    try:
        if is_video:
            images, info = key_frames(paths[0], mode)
        else:
            images, info = [load_gray(p, source_of(p)) for p in paths], {}
        pano, stats, _ = stitch(images, mode)
    except ValueError as e:
        sys.exit(f"Gagal: {e}")
    out.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(out), pano):
        sys.exit(f"Gagal menyimpan: {out}")
    report = {"mode": mode, "sources": [p.name for p in paths], **info, "stitched_images": len(images),
              "pano_size": [pano.shape[1], pano.shape[0]], "pairs": stats}
    out.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    for i, s in enumerate(stats, 1):
        print(f"gambar {i + 1} -> {i}: {s}")
    if is_video:
        print(f"Video {info['duration_s']} s, {info['frames']} frame -> {len(images)} frame kunci, "
              f"tersambung sampai detik {info['key_times_s'][-1]}, {info['skipped_groups']} kelompok frame dilewati")
    print(f"Hasil {mode}: {out} ({pano.shape[1]}x{pano.shape[0]}), angka: {out.with_suffix('.json')}")


if __name__ == "__main__":
    main(sys.argv[1:])
