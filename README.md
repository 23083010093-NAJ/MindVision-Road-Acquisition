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
- Penyimpanan JPG dengan keterangan kamera (strip di atas foto dan EXIF) di folder `data/raw` repository.
- GUI web untuk pratinjau, foto, video, dan slow motion.
- Image stitching video atau foto dengan transformasi affine dan projective.

## Perangkat dan perangkat lunak

- Kamera: MindVision MV-SUA33GM.
- Sensor: monochrome.
- Antarmuka: USB 3.0.
- Sistem operasi pengembangan: Windows.
- Python: lingkungan Anaconda Python 3.11 yang digunakan saat pengujian.
- MindVision Camera SDK dan Python wrapper `mvsdk.py`.
- OpenCV, NumPy, Pillow, dan Flask.

## Struktur repository

```text
MindVision-Road-Acquisition/
├── C++/                  # versi C++ (lihat C++/README.md)
├── src/
│   ├── mindvision_auto_capture.py
│   ├── mindvision_benchmark.py
│   ├── mindvision_slowmo.py
│   ├── web_capture.py
│   └── stitch.py
├── tests/
├── Laporan/              # laporan akhir image stitching
├── docs/
│   ├── SETUP.md
│   └── BENCHMARK.md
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

Benchmark kecepatan tangkap (tanpa simpan gambar, eksposur 3 ms): `python src/mindvision_benchmark.py`. Hasil perbandingan Python vs C++ ada di [docs/BENCHMARK.md](docs/BENCHMARK.md).

Video slow motion: `python src/mindvision_slowmo.py [eksposur_ms] [detik]` (default 3 ms, 5 detik). Semua frame direkam ke rolling buffer di RAM, lalu setelah selesai disimpan ke `outputs/slowmo/*.mp4` dan diputar 60 fps (sekitar 5× lebih lambat pada 3 ms, 10× pada 0.5 ms).

GUI web untuk pratinjau dan pengambilan gambar: `python src/web_capture.py`, lalu buka http://127.0.0.1:5000. Eksposur, interval, lensa, aperture, dan jarak fokus diatur dari halaman; tombol **Ambil 1 gambar** dan **Mulai/Berhenti otomatis** menyimpan ke `data/raw/` dengan format yang sama seperti `mindvision_auto_capture.py`. Tombol **Rekam normal** menyimpan video ke `outputs/video/`, dan **Rekam slow motion** ke `outputs/slowmo/`.

Image stitching (affine atau projective, lensa dianggap tanpa distorsi): `python src/stitch.py affine|projective hasil.png video.mp4` atau `... hasil.png foto1.jpg foto2.jpg ...`. Dari video, frame tajam yang saling bertumpuk dipilih otomatis; angka hasilnya disimpan di `hasil.json`. Foto harus berurutan dan bertumpuk sekitar 30-50%; strip keterangan foto kamera dipotong otomatis. Self-check: `python tests/test_stitch.py`. Hasil pengujiannya ada di [laporan akhir](Laporan/Laporan_Akhir_Image_Stitching.pdf).

## Konfigurasi capture

Di dalam script:

```python
CAMERA_INDEX = 0
CAPTURE_INTERVAL = 1.0
```

`CAPTURE_INTERVAL` menentukan interval waktu antarpenyimpanan frame dalam detik. Contoh: `0.5` untuk setiap setengah detik, `1.0` untuk setiap satu detik, dan `2.0` untuk setiap dua detik.

## Lokasi hasil gambar

Secara default, gambar disimpan di:

```text
data\raw\
```

Contoh nama file: `IMG_00001_20261124_034500_123456.jpg` (JPG quality 95, strip keterangan di atas foto + EXIF di Properties).

Hasil capture tidak dimasukkan ke repository GitHub secara default.

## Catatan distribusi SDK

File `mvsdk.py`, DLL, driver, installer, dan contoh SDK vendor tidak disertakan dalam repository ini. Instal dan gunakan SDK sesuai ketentuan lisensi/distribusi MindVision.

## Lisensi

Proyek ini dirilis di bawah lisensi MIT. Lihat file [LICENSE](LICENSE). Lisensi proyek tidak mengubah lisensi SDK, driver, atau perangkat lunak MindVision.
