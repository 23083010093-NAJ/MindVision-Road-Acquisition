# Benchmark kecepatan tangkap: Python vs C++

Pengujian tanggal 2 Desember 2026 dengan kamera MindVision **MV-SUA33GM** (mono, USB 3.0), Windows 11.

## Program

| Versi  | File                           | Cara menjalankan                                         |
|--------|--------------------------------|----------------------------------------------------------|
| Python | `src/mindvision_benchmark.py`  | `python src/mindvision_benchmark.py [detik] [eksposur_ms]` |
| C++    | `C++/src/benchmark.cpp`        | `.\C++\scripts\run.ps1 -Program MindVisionBenchmark [detik] [eksposur_ms]` |

Default: 10 detik, eksposur 3 ms. Tekan `Q` di preview untuk berhenti lebih awal.

Kedua versi menjalankan alur yang identik:

1. Hanya memakai API MindVision SDK: `CameraGetImageBuffer` → `CameraImageProcess` (MONO8) → `CameraReleaseImageBuffer`.
2. Auto-exposure dimatikan (`CameraSetAeState(0)`), eksposur diatur dengan `CameraSetExposureTime`, lalu dibaca kembali dengan `CameraGetExposureTime`.
3. Mode kecepatan tertinggi (`CameraSetFrameSpeed`, indeks terakhir), trigger continuous.
4. Tidak ada gambar yang disimpan. Preview (`imshow` + `waitKey`) hanya setiap 20 frame.
5. Overlay preview dan log per detik menampilkan FPS tangkap, FPS tampilan, resolusi, eksposur terbaca, total frame, dan frame gagal. Di akhir dicetak baris `RESULT`, termasuk statistik SDK (`CameraGetFrameStatistic`).

Program akuisisi dataset (`mindvision_auto_capture.py` / `MindVisionRoadAcquisition.exe`) tidak diubah, karena fungsinya justru menyimpan gambar.

## Metode

- Resolusi 640x480, MONO8.
- 3 run × 10 detik per versi, dijalankan bergantian (Python, C++, Python, …) pada kamera yang sama.
- Lingkungan: Python 3.13.14, OpenCV 4.13.0 (Python) / OpenCV 4.10.0 (C++), NumPy 2.4.3, MSVC 2022 Release.
- FPS tangkap = frame yang benar-benar diterima loop program ÷ durasi.

## Hasil: eksposur 3 ms (target)

| Metrik                         | Python (rata-rata / min / maks) | C++ (rata-rata / min / maks) |
|--------------------------------|---------------------------------|------------------------------|
| Eksposur terbaca               | 3.000 ms                        | 3.000 ms                     |
| FPS tangkap                    | **323.3** / 323.0 / 323.6       | **322.0** / 321.8 / 322.4    |
| FPS tampilan                   | 16.1 / 16.1 / 16.1              | 16.1 / 16.1 / 16.1           |
| Waktu per frame                | 3.094 / 3.091 / 3.096 ms        | 3.105 / 3.102 / 3.107 ms     |
| Frame gagal (timeout/error)    | 0                               | 0                            |
| Frame hilang menurut SDK       | 20.7 / 18 / 24 (≈0.6 %)         | 26.0 / 20 / 33 (≈0.8 %)      |

**Target 200 fps tercapai dan terlampaui oleh kedua versi (~322 fps).**

## Uji kontrol: eksposur 0.5 ms

Tujuannya melihat apakah perbedaan bahasa baru muncul saat kamera tidak lagi dibatasi eksposur.

| Metrik                    | Python (rata-rata / min / maks) | C++ (rata-rata / min / maks) |
|---------------------------|---------------------------------|------------------------------|
| FPS tangkap               | 653.8 / 647.4 / 657.1           | 647.3 / 646.7 / 647.9        |
| Waktu per frame           | 1.530 / 1.522 / 1.545 ms        | 1.545 / 1.543 / 1.546 ms     |
| Frame gagal               | 0                               | 0                            |
| Frame hilang menurut SDK  | 1099 / 1070 / 1153 (≈12 %)      | 1154 / 1148 / 1160 (≈13 %)   |

## Kesimpulan

- **Hasilnya seri.** Selisih Python dan C++ di bawah 1 % pada kedua eksposur, sebesar variasi antar-run. Pada eksposur 3 ms, 1 / 3.1 ms ≈ 322 fps, jadi yang membatasi adalah **waktu eksposur kamera**, bukan bahasa pemrograman.
- Pada 0.5 ms, kedua versi sama-sama berhenti di ~650 fps dengan ~12 % frame hilang di sisi SDK. Pekerjaan per frame (ambil buffer, ISP, lepas buffer) dilakukan oleh DLL SDK yang sama untuk kedua bahasa, sehingga overhead Python tidak terlihat. *Interpretasi ini belum diprofil per fungsi.*
- Untuk kebutuhan ini (≥200 fps, eksposur 3 ms, tanpa simpan), **Python sudah cukup**. C++ baru relevan jika per frame ditambahkan pemrosesan berat di sisi aplikasi (deteksi, encode, simpan semua frame).

## Bukti

Log lengkap tiap run tersimpan di `outputs/benchmark/` (git-ignored): `python_run{1,2,3}.log`, `cpp_run{1,2,3}.log`, `python_exp0.5_run{1,2,3}.log`, `cpp_exp0.5_run{1,2,3}.log`.

Contoh log, Python run 1 (3 ms):

```text
Kamera: Camera MV-SUA33GM  exposure terbaca: 3.000 ms  frame speed: 2/2  render tiap 20 frame
capture   314.1 fps | display  15.0 fps | frames 315 | gagal 0
capture   324.2 fps | display  15.9 fps | frames 641 | gagal 0
capture   327.2 fps | display  15.9 fps | frames 969 | gagal 0
...
RESULT lang=python seconds=10.00 frames=3236 capture_fps=323.6 display_fps=16.1 ms_per_frame=3.091 fails=0 exposure_ms=3.000 res=640x480 sdk_total=3362 sdk_capture=3342 sdk_lost=20
```

Contoh log, C++ run 1 (3 ms):

```text
Kamera: Camera MV-SUA33GM  exposure terbaca: 3.000 ms  frame speed: 2/2  render tiap 20 frame
capture   299.1 fps | display  14.9 fps | frames 301 | gagal 0
capture   324.4 fps | display  15.5 fps | frames 626 | gagal 0
capture   324.2 fps | display  15.6 fps | frames 951 | gagal 0
...
RESULT lang=cpp seconds=10.01 frames=3220 capture_fps=321.8 display_fps=16.1 ms_per_frame=3.107 fails=0 exposure_ms=3.000 res=640x480 sdk_total=3375 sdk_capture=3342 sdk_lost=33
```

## Yang belum diuji

- Screenshot overlay tidak diambil. Buktinya berupa log terminal.
- Penyebab frame hilang pada 0.5 ms (bandwidth USB, buffer SDK, atau kecepatan loop) belum diisolasi.
- Hanya resolusi 640x480. ROI yang lebih kecil belum dicoba.
