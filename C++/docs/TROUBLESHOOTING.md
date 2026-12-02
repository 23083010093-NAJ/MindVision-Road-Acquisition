# Troubleshooting

Pesan error dari SDK berbentuk `<Fungsi> gagal (kode N): <teks SDK>`. Kode lengkap ada di `CameraStatus.h` pada folder include SDK.

## Kamera tidak terdeteksi

Gejala: `Jumlah kamera terdeteksi: 0` / `Kamera MindVision tidak ditemukan oleh SDK.`

- Pastikan kabel terpasang di port **USB 3.0** langsung, bukan hub pasif. Coba port lain.
- Buka *Device Manager*; jika ada tanda kuning, instal ulang driver dari folder `Drivers` instalasi MindVision.
- Uji dengan `MVDCP_X64.exe`. Jika aplikasi itu pun tidak melihat kamera, masalahnya di hardware/driver, bukan di program ini.
- Jika ada beberapa kamera, sesuaikan `CAMERA_INDEX` di `include/CameraConfig.hpp`.

## Kamera tidak dapat dibuka

Gejala: `CameraInit gagal (kode ...)`.

- Kamera sedang dipakai program lain (lihat bagian terakhir).
- Program sebelumnya berhenti paksa (Task Manager) tanpa `CameraUnInit`: cabut-pasang kabel kamera.
- Daya USB tidak cukup: gunakan port di belakang PC desktop.

## SDK tidak berhasil diinisialisasi

Gejala: `CameraSdkInit gagal`.

- Versi DLL tidak cocok dengan header/lib: pastikan PATH menunjuk ke `SDK\X64` dari instalasi yang **sama** dengan `MINDVISION_SDK_ROOT`.
- Instal ulang MindVision Platform Setup.

## DLL tidak ditemukan

Gejala: dialog *"MVCAMSDK_X64.dll was not found"* atau *"opencv_world4100.dll was not found"*, atau program langsung keluar dengan kode `-1073741515` (0xC0000135).

- MindVision: jalankan lewat `.\scripts\run.ps1`, atau tambahkan `C:\Program Files (x86)\MindVision\SDK\X64` ke PATH. Jangan menyalin hanya `MVCAMSDK_X64.dll`, karena DLL itu memerlukan file pendamping di foldernya.
- OpenCV: DLL disalin saat build. Jika hilang, build ulang atau tambahkan `C:\opencv\build\x64\vc16\bin` ke PATH.
- Pastikan semua x64: memakai `MVCAMSDK.dll` (32-bit) pada program x64 akan gagal (*0xC000007B*).

## Library `.lib` tidak ditemukan

Gejala configure: `Could NOT find MindVision ... Set -DMINDVISION_SDK_ROOT=...`.

- Periksa `Test-Path "<root>\SDK\X64\MVCAMSDK_X64.lib"`.
- Set lokasi yang benar: `-DMINDVISION_SDK_ROOT="D:/Path/MindVision"`, lalu hapus folder `build` (nilai lama tersimpan di cache CMake).
- Gejala link `LNK1112 module machine type 'x86' conflicts with target machine type 'x64'`: generator harus memakai `-A x64`.

## OpenCV tidak ditemukan

Gejala: `Could not find a package configuration file provided by "OpenCV"`.

- `OpenCV_DIR` harus menunjuk folder yang berisi `OpenCVConfig.cmake` (`C:\opencv\build`), bukan `C:\opencv`.
- Setelah `setx`, buka terminal baru. Atau berikan langsung `-DOpenCV_DIR=...`.
- Hapus folder `build` jika sebelumnya sudah pernah configure dengan nilai salah.

## Frame buffer gagal dialokasikan

Gejala: `Gagal mengalokasikan frame buffer kamera.` atau `Resolusi maksimum kamera tidak valid.`

- Biasanya akibat kapabilitas kamera tidak terbaca: cabut-pasang kamera lalu jalankan ulang.
- Tutup aplikasi lain yang memakai banyak memori.
- Gejala `Ukuran frame ... melebihi frame buffer`: resolusi diubah di luar batas kapabilitas; reset parameter kamera di MVDCP.

## Live preview tidak muncul

- Jendela mungkin di belakang jendela lain; periksa taskbar.
- Jika konsol terus menampilkan `Timeout: tidak ada frame`, kamera tidak mengirim frame: periksa kabel/port USB 3.0, dan pastikan kamera tidak dalam mode trigger (program mengatur mode kontinu, tetapi pengaturan pabrik yang rusak bisa di-reset di MVDCP).
- Gambar hitam: exposure terlalu rendah atau lensa tertutup. Atur exposure/gain di MVDCP dan simpan parameter (program memuat parameter terakhir, `CameraInit(..., -1, -1, ...)`).

## Gambar gagal disimpan

Gejala: `Gagal menyimpan: <path>`.

- Periksa ruang disk dan izin tulis pada folder `data\raw` proyek.
- Path proyek dengan karakter non-ASCII dapat membuat `cv::imwrite` gagal. Gunakan folder dengan path ASCII di `defaultSaveDir()`.

## Kamera sedang digunakan program lain

Kamera MindVision hanya dapat dibuka oleh satu proses.

- Tutup MVDCP, demo MindVision, program Python `mindvision_auto_capture.py`, atau instance lain program ini.
- Periksa Task Manager untuk proses `MindVisionRoadAcquisition.exe` atau `python.exe` yang masih berjalan.
- Jika tetap terkunci, cabut-pasang kabel kamera.
