# Setup di Windows (langkah demi langkah)

## 1. Visual Studio 2022

1. Unduh *Visual Studio 2022 Community* (atau *Build Tools for Visual Studio 2022*) dari situs Microsoft.
2. Pada Visual Studio Installer pilih workload **Desktop development with C++**.
3. Pastikan komponen berikut tercentang: *MSVC v143 – VS 2022 C++ x64/x86 build tools*, *Windows 10/11 SDK*, *C++ CMake tools for Windows*.
4. Buka **Developer PowerShell for VS 2022** dan cek:

```powershell
cl
```
```powershell
cmake --version
```

CMake harus versi 3.21 atau lebih baru.

## 2. MindVision Camera SDK dan driver

1. Instal **MindVision Platform Setup** dari situs resmi MindVision. Installer ini memasang driver USB 3.0, aplikasi MVDCP, dan SDK.
2. Periksa file berikut (lokasi default `C:\Program Files (x86)\MindVision`):

```powershell
Test-Path "C:\Program Files (x86)\MindVision\Demo\VC++\Include\CameraApi.h"
```
```powershell
Test-Path "C:\Program Files (x86)\MindVision\SDK\X64\MVCAMSDK_X64.lib"
```
```powershell
Test-Path "C:\Program Files (x86)\MindVision\SDK\X64\MVCAMSDK_X64.dll"
```

Ketiganya harus `True`. Jika SDK dipasang di lokasi lain, gunakan lokasi itu sebagai `MINDVISION_SDK_ROOT`.

3. Uji kamera dengan aplikasi **MVDCP_X64.exe** bawaan SDK, lalu **tutup** aplikasi tersebut (kamera hanya bisa dibuka satu program).

## 3. Menghubungkan kamera MindVision

1. Gunakan kabel USB 3.0 bawaan atau yang setara dan colokkan ke port USB 3.0 (biasanya berwarna biru) langsung di komputer, bukan lewat hub pasif.
2. Buka *Device Manager*: kamera harus muncul tanpa tanda peringatan.
3. Jika tidak muncul, instal ulang driver dari folder `Drivers` di instalasi MindVision.

## 4. OpenCV 4.10.x

1. Unduh `opencv-4.10.0-windows.exe` dari situs resmi OpenCV.
2. Jalankan dan ekstrak ke `C:\opencv` sehingga ada `C:\opencv\build\OpenCVConfig.cmake`.
3. Set environment variable (buka terminal baru setelahnya):

```powershell
setx OpenCV_DIR "C:\opencv\build"
```

Build resmi ini menyediakan `x64\vc16\lib\opencv_world4100.lib` dan `x64\vc16\bin\opencv_world4100.dll`, kompatibel dengan MSVC v143.

## 5. Build

Dari folder proyek:

```powershell
.\scripts\build.ps1 -OpenCVDir "C:\opencv\build"
```

Script ini menjalankan configure CMake (Visual Studio 17 2022, x64), build Release, dan unit test tanpa kamera. Parameter lain: `-SdkRoot`, `-Config Debug`, `-Clean`, `-SkipTests`.

Manual:

```powershell
cmake -S . -B build -G "Visual Studio 17 2022" -A x64 -DMINDVISION_SDK_ROOT="C:/Program Files (x86)/MindVision" -DOpenCV_DIR="C:/opencv/build"
```
```powershell
cmake --build build --config Release
```
```powershell
ctest --test-dir build -C Release --output-on-failure
```

Output configure yang benar menampilkan `MindVision SDK headers/library/runtime` dan `OpenCV 4.10.0 found`.

### Build dengan Visual Studio IDE

- **Open Folder:** *File → Open → Folder…*, pilih folder proyek. VS membaca `CMakePresets.json`; pilih konfigurasi *Visual Studio 2022 x64*, lalu *Build → Build All*.
- **Solution:** setelah configure CMake, buka `build\MindVisionRoadAcquisition.sln`. Proyek startup sudah `MindVisionRoadAcquisition`, dan PATH debugger sudah berisi folder DLL SDK, sehingga F5 langsung berjalan.

## 6. Menjalankan

```powershell
.\scripts\run.ps1
```

Tekan **Q** pada jendela preview untuk berhenti. Gambar tersimpan di `data\raw\` dalam folder proyek.

## 7. Checklist pengujian di kamera fisik

- [ ] Konsol menampilkan `Jumlah kamera terdeteksi: 1` dan nama kamera MV-SUA33GM.
- [ ] `Mode sensor: MONO8`.
- [ ] Jendela "MindVision - Automatic Capture" menampilkan gambar dengan orientasi sama seperti versi Python.
- [ ] Satu file PNG baru per detik, nomor berurutan, timestamp sesuai jam komputer.
- [ ] PNG terbuka sebagai citra grayscale 8-bit dengan resolusi kamera.
- [ ] Tombol Q menutup program dengan pesan `Frame buffer berhasil dilepas.`, `Kamera berhasil ditutup.`, `Program selesai.`
- [ ] Program bisa dijalankan ulang segera (kamera tidak "terkunci").
- [ ] Uji jangka panjang (mis. 30 menit): penggunaan memori di Task Manager stabil.
