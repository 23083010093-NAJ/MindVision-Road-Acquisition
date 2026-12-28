"""Self-check stitch.py dengan transformasi yang diketahui. Jalankan: python tests/test_stitch.py"""
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from stitch import key_frames, stitch  # noqa: E402

W, H = 640, 480
rng = np.random.default_rng(0)
scene = cv2.GaussianBlur(rng.integers(0, 256, (1440, 1920), dtype=np.uint8), (5, 5), 0)  # aspal-like texture
corners = np.float32([[0, 0], [W, 0], [W, H], [0, H]]).reshape(-1, 1, 2)


def affine_view(i):  # kamera tegak lurus: geser 220 px + putar 2 derajat per foto
    R = np.vstack([cv2.getRotationMatrix2D((W / 2, H / 2), 2.0 * i, 1.0), [0, 0, 1]])
    return R @ np.array([[1, 0, -(100 + 220 * i)], [0, 1, -400], [0, 0, 1]], float)


def persp_view(i):  # kamera miring: perspektif yang berubah per foto
    return np.array([[1, 0, 0], [0, 1, 0], [0, 0.0004 * (i + 1), 1]], float) @ affine_view(i)


def last_photo_error(gen, mode):
    G = [gen(i) for i in range(4)]
    pano, stats, to_first = stitch([cv2.warpPerspective(scene, g, (W, H)) for g in G], mode)
    true = G[0] @ np.linalg.inv(G[-1])
    assert pano.ndim == 2 and len(stats) == 3
    return float(np.linalg.norm(cv2.perspectiveTransform(corners, to_first[-1])
                                - cv2.perspectiveTransform(corners, true), axis=2).mean())


assert last_photo_error(affine_view, "affine") < 3  # affine is exact for a straight-down camera
assert last_photo_error(persp_view, "projective") < last_photo_error(persp_view, "affine") / 3  # tilt needs projective

try:
    stitch([np.zeros((H, W), np.uint8)] * 2, "affine")
    raise AssertionError("gambar polos seharusnya ditolak")
except ValueError:
    pass
# video: gerak kanan dengan kecepatan berubah dan blur tipis 5 px; lebar panorama harus = lebar frame + pergeseran
with tempfile.TemporaryDirectory() as d:
    path, x = str(Path(d) / "v.mp4"), 0
    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 30, (W, H), isColor=False)
    for i in range(90):
        writer.write(cv2.blur(scene[400:400 + H, x:x + W], (5, 1)))
        x += 6 if i < 45 else 12
    writer.release()
    travelled = x - 12
    for mode in ("affine", "projective"):
        keys, info = key_frames(path, mode)
        pano, _, _ = stitch(keys, mode)
        print(f"video {mode}: {len(keys)} frame kunci, lebar {pano.shape[1]} (seharusnya sekitar {W + travelled})")
        assert info["frames"] == 90 and info["skipped_groups"] == 0
        assert abs(pano.shape[1] - (W + travelled)) < 30
print("OK")
