# MindVision Automatic Road Image Acquisition

Program akuisisi citra otomatis menggunakan kamera industri **MindVision MV-SUA33GM** dan Python. Proyek ini disiapkan untuk mengumpulkan citra permukaan jalan sebagai dataset penelitian kerusakan jalan.

## Status pengujian

Pada komputer pengembang, proses berikut telah berhasil diuji:
- Kamera terdeteksi melalui MindVision SDK.
- SDK berhasil diinisialisasi.
- Kamera berhasil dibuka.
- Live preview berjalan.
- Automatic capture berbasis interval dapat menyimpan citra.

Tersedia juga versi C++ dengan fungsi yang sama di folder [`C++/`](C++/README.md).

Paket ini berisi source code dan dokumentasi. Hasil pada komputer lain dapat berbeda sesuai versi driver, SDK, Python, dan konfigurasi perangkat.

## Fitur

- Deteksi kamera melalui MindVision SDK.
- Akuisisi frame menggunakan SDK MindVision.
- Live preview menggunakan OpenCV.
- Penyimpanan citra otomatis berdasarkan interval waktu.
- Penamaan file berurutan dengan timestamp.
- Penyimpanan PNG di folder `data/raw` repository.

## Perangkat dan perangkat lunak

- Kamera: MindVision MV-SUA33GM.
- Sensor: monochrome.
- Antarmuka: USB 3.0.
- Sistem operasi pengembangan: Windows.
- Python: lingkungan Anaconda Python 3.11 yang digunakan saat pengujian.
- MindVision Camera SDK dan Python wrapper `mvsdk.py`.
- OpenCV dan NumPy.

## Struktur repository

```text
MindVision-Road-Acquisition/
├── C++/                  # versi C++ (lihat C++/README.md)
├── src/
│   └── mindvision_auto_capture.py
├── docs/
│   └── SETUP.md
├── data/
│   ├── raw/
│   └── processed/
├── outputs/
├── README.md
├── requirements.txt
├── environment.yml
└── .gitignore
```

## Instalasi

1. Instal driver dan MindVision Camera Platform/SDK dari situs resmi MindVision.
2. Pastikan kamera dapat menampilkan preview melalui aplikasi MindVision.
3. Aktifkan Python environment yang kompatibel dengan SDK.
4. Instal dependensi:

```bash
python -m pip install -r requirements.txt
```

5. Pastikan `mvsdk.py` dan DLL pendukung SDK tersedia secara lokal.
6. Secara default, script mencari wrapper di:

```text
C:\Program Files (x86)\MindVision\Demo\Python\Basic
```

Jika lokasi SDK berbeda, atur environment variable `MINDVISION_SDK_DIR` ke folder yang berisi `mvsdk.py`.

PowerShell:

```powershell
$env:MINDVISION_SDK_DIR = "C:\path\ke\MindVision\Demo\Python\Basic"
```

7. Tutup aplikasi preview MindVision sebelum menjalankan program apabila kamera tidak dapat dibuka bersamaan.

## Menjalankan program

Dari root repository:

```bash
python src/mindvision_auto_capture.py
```

Tekan `Q` pada jendela preview untuk menghentikan akuisisi.

## Konfigurasi capture

Di dalam script:

```python
CAMERA_INDEX = 0
CAPTURE_INTERVAL = 1.0
```

`CAPTURE_INTERVAL` menentukan interval waktu antarpenyimpanan frame dalam detik. Contoh: `0.5` untuk setiap setengah detik, `1.0` untuk setiap satu detik, dan `2.0` untuk setiap dua detik.

Implementasi saat ini menggunakan interval waktu. Pengambilan berdasarkan jarak kendaraan, integrasi GPS, pemicu berdasarkan deteksi kerusakan, dan pemeriksaan blur belum termasuk dalam implementasi ini.

## Lokasi hasil gambar

Secara default, gambar disimpan di:

```text
data\raw\
```

Contoh nama file: `IMG_00001_20261124_034500_123456.png`.

Hasil capture tidak dimasukkan ke repository GitHub secara default.

## Catatan distribusi SDK

File `mvsdk.py`, DLL, driver, installer, dan contoh SDK vendor tidak disertakan dalam repository ini. Instal dan gunakan SDK sesuai ketentuan lisensi/distribusi MindVision. Jangan mengunggah komponen vendor ke GitHub tanpa memastikan izin redistribusinya.

## Keamanan dan pengelolaan data

- Jangan memasukkan nomor seri kamera atau informasi pribadi yang tidak diperlukan ke source code/README publik.
- Jangan unggah kredensial, token, atau password.
- Periksa ukuran dan isi dataset sebelum mengunggah.
- Folder dataset lokal diabaikan oleh `.gitignore`.

## Status pengembangan

- [x] Kamera terdeteksi oleh MindVision SDK.
- [x] SDK berhasil diinisialisasi.
- [x] Kamera berhasil dibuka.
- [x] Live preview berjalan pada komputer pengembang.
- [x] Automatic capture berbasis interval berjalan pada komputer pengembang.
- [ ] Distance-based sampling untuk kendaraan.
- [ ] Integrasi GPS dan metadata lokasi.
- [ ] Pemeriksaan blur dan duplikasi citra.
- [ ] Pengujian lapangan pada kendaraan.

## Lisensi

Lisensi proyek belum ditetapkan. Tambahkan file `LICENSE` setelah pemilik repository menentukan lisensi. Lisensi proyek tidak mengubah lisensi SDK, driver, atau perangkat lunak MindVision.
