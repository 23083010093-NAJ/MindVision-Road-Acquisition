# Arsitektur

## Modul

| File | Tanggung jawab |
|---|---|
| `include/CameraConfig.hpp` | Konstanta konfigurasi (indeks kamera, interval, timeout, flip, nama jendela) dan folder dataset default. |
| `CameraManager` | Sesi SDK (`CameraSdkInit`), enumerasi (`CameraEnumerateDevice`), buka/tutup kamera (`CameraInit`/`CameraUnInit`), kapabilitas (`CameraGetCapability`), `checkSdk()` untuk mengubah kode error SDK menjadi exception beserta teks `CameraGetErrorString`. |
| `ImageAcquisition` | Format output MONO8/BGR8, alokasi buffer (`CameraAlignMalloc`), mode kontinu + `CameraPlay`, lalu per frame: `CameraGetImageBuffer` → `CameraImageProcess` → `CameraFlipFrameBuffer` → salin ke `cv::Mat` → `CameraReleaseImageBuffer`. |
| `ImageSaver` | Membuat folder, penamaan `IMG_<nomor>_<timestamp>.png`, penulisan PNG di background (`std::async`, maksimal satu penulisan berjalan). |
| `Application` | Alur program: deteksi → buka → akuisisi → preview → capture berinterval → berhenti dengan Q/Ctrl+C. |
| `main.cpp` | Entry point, menangkap exception utama, mencetak `Program selesai.` |

## Pemetaan Python → C++

| Python (`mindvision_auto_capture.py`) | C++ |
|---|---|
| `sys.path` + `os.add_dll_directory(SDK_DIR)` | `FindMindVision.cmake` (header + `.lib`), PATH di `run.ps1` / debugger VS (DLL) |
| `mvsdk.CameraSdkInit(1)` | `CameraManager::CameraManager()` |
| `mvsdk.CameraEnumerateDevice()` | `CameraManager::enumerate()` (array 32 elemen, seperti wrapper) |
| cek `CAMERA_INDEX` | `CameraManager::open()` → `std::out_of_range` |
| `GetFriendlyName/GetSn/GetPortType` | `acFriendlyName/acSn/acPortType` (dibatasi `strnlen`) |
| `mvsdk.CameraInit(device, -1, -1)` | `CameraInit(&device, -1, -1, &handle)` |
| `bMonoSensor` → `CameraSetIspOutFormat` | konstruktor `ImageAcquisition` |
| `CameraAlignMalloc(w*h*c, 16)` | `std::unique_ptr<BYTE, AlignedFree>` |
| `CameraSetTriggerMode(h, 0)`, `CameraPlay` | konstruktor `ImageAcquisition` |
| `CameraGetImageBuffer` … `finally: CameraReleaseImageBuffer` | `ImageAcquisition::grab()` + `RawBufferGuard` (RAII) |
| `CameraImageProcess`, `CameraFlipFrameBuffer(…, 1)` | `grab()`, flag di `config::FLIP_FLAGS` |
| `np.frombuffer(...).reshape(...).copy()` | `cv::Mat` view → `copyTo` ke Mat yang dipakai ulang |
| `cv2.imshow`, `cv2.waitKey(1)`, `'q'` | `Application::run()` (Q atau q) |
| `time.monotonic()` | `std::chrono::steady_clock` |
| `datetime.now().strftime("%Y%m%d_%H%M%S_%f")` | `ImageSaver::makeFileName()` (`localtime_s` + mikrodetik) |
| `cv2.imwrite` + pesan sukses/gagal | `ImageSaver::saveAsync()` |
| `cleanup()` | destruktor RAII (urutan di bawah) |
| `mvsdk.CameraSdkUnInit` (jika ada) | tidak ada di C API, tidak diperlukan |

## Urutan resource dan cleanup

Di `Application::run()` objek dideklarasikan dengan urutan:

```text
ImageSaver saver      -> dibuat paling awal (folder gagal dibuat = berhenti sebelum kamera dibuka)
CameraManager camera  -> CameraSdkInit, CameraInit
ImageAcquisition acq  -> format, buffer, CameraPlay
WindowGuard window    -> jendela OpenCV
```

C++ menghancurkan objek dalam urutan terbalik, baik saat keluar normal maupun karena exception:

```text
window  -> cv::destroyAllWindows()
acq     -> CameraPause, CameraAlignFree (oleh unique_ptr)
camera  -> CameraUnInit (dijaga flag, tidak pernah dua kali)
saver   -> menunggu penulisan PNG terakhir selesai
```

Semua objek tidak dapat disalin (copy dihapus), sehingga handle dan buffer tidak bisa dilepas dua kali.

## Loop utama

```text
while (!stop):
    if grab(frame):                 # timeout 1000 ms -> false, error lain -> exception
        imshow(frame)
        if pertama kali or now - lastCapture >= interval:
            saver.saveAsync(frame)   # clone + tulis PNG di thread lain
            lastCapture = now
    key = waitKey(1)                 # juga memproses event jendela; tidak ada sleep
    if key in (q, Q): break
```

Frame pertama langsung disimpan (seperti Python, `last_capture = 0`). Waktu dan nomor file ditetapkan saat capture, bukan saat file selesai ditulis.

## Keputusan desain

- **DLL SDK tidak disalin** ke folder build: `MVCAMSDK_X64.dll` memuat plugin antarmuka (`*.Interface`, `MVImageProcess_X64.DLL`) dari foldernya sendiri. Karena itu target `MindVision::SDK` bertipe `UNKNOWN IMPORTED` dan folder runtime ditambahkan ke PATH saat run.
- **DLL OpenCV disalin** otomatis lewat `$<TARGET_RUNTIME_DLLS>`.
- **Timeout tidak fatal:** wrapper Python melempar exception saat timeout sehingga program berhenti; versi C++ mencatatnya dan melanjutkan agar akuisisi panjang lebih stabil.
- **Satu thread penulis:** pada 1 gambar/detik, satu penulisan background sudah cukup; jika penulisan lebih lambat dari interval, capture berikutnya menunggu (tidak ada antrean tak terbatas).
