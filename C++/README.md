# MindVision Road Acquisition (C++)

Versi C++ dari **MindVision Automatic Road Image Acquisition**: program akuisisi citra permukaan jalan secara otomatis menggunakan kamera industri **MindVision MV-SUA33GM**, untuk pengumpulan dataset penelitian klasifikasi kerusakan jalan.

## 1. Deskripsi proyek

Program membuka kamera MindVision melalui **MindVision Camera SDK resmi (C API)**, menampilkan live preview dengan **OpenCV**, dan menyimpan satu citra PNG setiap interval waktu (default 1 detik) ke folder dataset. Perilakunya mengikuti program Python `src/mindvision_auto_capture.py`.

## 2. Tujuan pengembangan

- Memigrasikan seluruh fungsi versi Python ke C++17 tanpa mengubah perilaku.
- Memakai API C/C++ SDK resmi (bukan wrapper Python `mvsdk.py`).
- Pengelolaan resource yang aman (RAII) untuk akuisisi yang stabil dalam waktu lama.
- Build yang mudah di Windows dengan CMake + Visual Studio 2022.

## 3. Spesifikasi perangkat keras

| Komponen | Spesifikasi |
|---|---|
| Kamera | MindVision MV-SUA33GM |
| Sensor | Monochrome (program tetap mendukung sensor color/BGR8) |
| Interface | USB 3.0 |

## 4. Spesifikasi perangkat lunak

| Komponen | Versi |
|---|---|
| Sistem operasi | Windows 10/11 64-bit |
| Bahasa | C++17 |
| Compiler | Microsoft Visual Studio 2022 (MSVC, x64) |
| Build system | CMake 3.21 atau lebih baru |
| Computer vision | OpenCV 4.10.x (build Windows resmi, `vc16`) |
| Kamera | MindVision Camera SDK (Platform Setup) |

## 5. Fitur aplikasi

- Inisialisasi SDK (`CameraSdkInit`) dan enumerasi kamera (`CameraEnumerateDevice`), menampilkan jumlah kamera.
- Membuka kamera berdasarkan `CAMERA_INDEX` (`CameraInit`), menampilkan nama, serial, dan jenis port.
- Deteksi sensor (`tSdkCameraCapbility.sIspCapacity.bMonoSensor`): MONO8 untuk monochrome, BGR8 untuk color (`CameraSetIspOutFormat`).
- Frame buffer selaras 16 byte dialokasikan sekali (`CameraAlignMalloc`), ukuran resolusi maksimum.
- Mode akuisisi kontinu (`CameraSetTriggerMode(…, 0)` + `CameraPlay`).
- Pengambilan frame (`CameraGetImageBuffer`, timeout 1000 ms), pemrosesan (`CameraImageProcess`), orientasi (`CameraFlipFrameBuffer`, flag 1 seperti versi Python), pelepasan buffer mentah (`CameraReleaseImageBuffer`) di setiap jalur.
- Live preview OpenCV di jendela **"MindVision - Automatic Capture"**.
- Penyimpanan PNG otomatis tiap `CAPTURE_INTERVAL` detik (diukur dengan `std::chrono::steady_clock`, tanpa `sleep`), ditulis di background agar tidak menghambat preview.
- Nama file berurutan + timestamp lokal: `IMG_00001_20261130_143015_123456.png`.
- Berhenti dengan tombol **Q** (atau Ctrl+C di konsol); semua resource dilepas otomatis, juga saat terjadi error.

Semua fungsi SDK di atas telah diverifikasi terhadap header `CameraApi.h` / `CameraDefine.H` yang terinstal. `CameraSdkUnInit` **tidak** ada di C API (hanya di wrapper Python), sehingga cleanup cukup dengan `CameraUnInit`.

## 6. Struktur folder

```text
C++/
├── CMakeLists.txt            # target aplikasi + unit test
├── CMakePresets.json         # preset VS2022 x64
├── cmake/FindMindVision.cmake# deteksi header, .lib, dan DLL SDK
├── include/                  # CameraConfig, CameraManager, ImageAcquisition, ImageSaver, Application
├── src/                      # implementasi + main.cpp
├── tests/                    # unit test tanpa kamera (ImageSaver)
├── docs/                     # SETUP, ARCHITECTURE, TROUBLESHOOTING
├── scripts/                  # build.ps1, run.ps1
├── data/raw, data/processed  # folder lokal (tidak di-commit)
└── outputs/
```

Penjelasan modul ada di [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 7. Persyaratan instalasi

1. Visual Studio 2022 dengan workload **Desktop development with C++** (termasuk MSVC v143 x64 dan *C++ CMake tools for Windows*).
2. CMake 3.21+ (sudah termasuk dalam Visual Studio 2022, atau instal terpisah).
3. OpenCV 4.10.x untuk Windows.
4. MindVision Camera SDK + driver kamera.

Langkah lengkap: [docs/SETUP.md](docs/SETUP.md).

## 8. Instalasi MindVision SDK

Instal **MindVision Platform Setup** dari situs resmi MindVision (versi yang sama dengan yang dipakai proyek Python). Lokasi default: `C:\Program Files (x86)\MindVision`. File yang dipakai:

| Kebutuhan | Lokasi (relatif terhadap root SDK) |
|---|---|
| Header | `Demo\VC++\Include\CameraApi.h`, `CameraDefine.H`, `CameraStatus.h` |
| Import library x64 | `SDK\X64\MVCAMSDK_X64.lib` (cadangan: `Demo\VC++\lib\MVCAMSDK_X64.lib`) |
| DLL runtime x64 | `SDK\X64\MVCAMSDK_X64.dll` (+ `MVImageProcess_X64.DLL`, `*.Interface`) |

File SDK **tidak** disertakan di repository (tidak ada izin redistribusi).

## 9. Instalasi OpenCV

Unduh `opencv-4.10.0-windows.exe` dari situs resmi OpenCV, ekstrak misalnya ke `C:\opencv`, lalu atur:

```powershell
setx OpenCV_DIR "C:\opencv\build"
```

## 10. Konfigurasi CMake

```powershell
cmake -S . -B build -G "Visual Studio 17 2022" -A x64 `
  -DMINDVISION_SDK_ROOT="C:/Program Files (x86)/MindVision" `
  -DOpenCV_DIR="C:/opencv/build"
```

Atau dengan preset (OpenCV dibaca dari environment variable `OpenCV_DIR`):

```powershell
cmake --preset vs2022-x64
```

`MINDVISION_SDK_ROOT` juga bisa diatur sebagai environment variable. Opsi `-DMVROAD_BUILD_TESTS=OFF` menonaktifkan unit test.

## 11. Cara build

```powershell
cmake --build build --config Release
```

atau satu langkah (configure + build + test):

```powershell
.\scripts\build.ps1 -OpenCVDir "C:\opencv\build"
```

**Visual Studio 2022:** *File → Open → Folder…* pilih folder proyek, pilih preset `vs2022-x64`, lalu *Build → Build All*. Alternatif: buka `build\MindVisionRoadAcquisition.sln` hasil konfigurasi CMake; target startup sudah diatur, dan PATH ke DLL SDK sudah diset untuk debugger (F5).

Arsitektur harus konsisten: compiler x64, OpenCV `x64\vc16`, dan `MVCAMSDK_X64.lib/.dll`.

## 12. Cara menjalankan aplikasi

1. Hubungkan kamera ke port **USB 3.0** (port biru), tunggu Windows mengenali perangkat.
2. Pastikan kamera tidak sedang dibuka aplikasi lain (mis. MVDCP / demo MindVision).
3. Jalankan:

```powershell
.\scripts\run.ps1
```

`run.ps1` menambahkan `<SDK>\SDK\X64` ke PATH hanya untuk proses tersebut. Jika menjalankan langsung `.\build\Release\MindVisionRoadAcquisition.exe`, folder tersebut harus sudah ada di PATH. DLL OpenCV disalin otomatis ke folder executable saat build.

Benchmark kecepatan tangkap (tanpa simpan gambar, eksposur 3 ms, preview tiap 20 frame): `.\scripts\run.ps1 -Program MindVisionBenchmark [detik] [eksposur_ms]`. Hasil perbandingan dengan Python ada di [../docs/BENCHMARK.md](../docs/BENCHMARK.md).

Video slow motion (rolling buffer di RAM, disimpan ke MP4 60 fps setelah rekaman selesai): `.\scripts\run.ps1 -Program MindVisionSlowMotion [eksposur_ms] [detik]` (default 3 ms, 5 detik). Hasil di `outputs\slowmo\`.

## 13. Konfigurasi interval capture

Ubah konstanta di [include/CameraConfig.hpp](include/CameraConfig.hpp), lalu build ulang:

```cpp
constexpr int CAMERA_INDEX = 0;          // indeks kamera
constexpr double CAPTURE_INTERVAL = 1.0; // detik antar gambar
constexpr unsigned int GRAB_TIMEOUT_MS = 1000;
constexpr int FLIP_FLAGS = 1;            // 0 none, 1 vertikal, 2 horizontal, 3 keduanya
```

## 14. Lokasi dataset

```text
data\raw\   (di dalam folder proyek C++)
```

Folder dibuat otomatis. Path absolutnya ditetapkan CMake saat build (`MVROAD_SAVE_DIR`), jadi tidak bergantung pada folder kerja. Isinya di-ignore Git. Lokasi bisa diubah di `config::defaultSaveDir()`.

## 15. Cara menghentikan aplikasi

Klik jendela preview, lalu tekan **Q**. Ctrl+C di jendela konsol juga menghentikan program secara normal. Pada kedua cara, jendela ditutup, akuisisi dihentikan (`CameraPause`), buffer dilepas, dan kamera ditutup (`CameraUnInit`).

## 16. Troubleshooting

Lihat [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) (kamera tidak terdeteksi, DLL/`.lib`/OpenCV tidak ditemukan, preview tidak muncul, gagal menyimpan, kamera dipakai aplikasi lain, dll.).

## 17. Status pengembangan

| Item | Status |
|---|---|
| Source code C++ seluruh fungsi versi Python | Selesai |
| API SDK diverifikasi terhadap header terinstal | Selesai |
| Konfigurasi CMake + preset + script | Selesai |
| Kompilasi dengan Visual Studio 2022 (Release, x64, OpenCV 4.10.0) | Selesai, tanpa warning `/W4` |
| Unit test tanpa kamera (`image_saver_test`) | Selesai, lulus |
| Pengujian dengan kamera fisik MV-SUA33GM | Selesai: preview, simpan PNG 640x480 ke `data/raw`, berhenti dengan Q |

Perbedaan kecil dari versi Python: timeout pengambilan frame tidak menghentikan program (dicatat lalu dilanjutkan), penyimpanan PNG berjalan di background, dan Ctrl+C membersihkan resource.
