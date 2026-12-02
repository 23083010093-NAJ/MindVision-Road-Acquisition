# Setup dan checklist publikasi

## 1. Persiapan perangkat

- Hubungkan MindVision MV-SUA33GM melalui USB 3.0.
- Pastikan kamera terdeteksi oleh Device Manager.
- Pastikan kamera dapat menampilkan preview di aplikasi MindVision.
- Tutup aplikasi preview jika program Python perlu mengambil alih kamera.

## 2. Persiapan Python

Gunakan interpreter Python yang kompatibel dengan SDK MindVision. Lingkungan pengembang yang digunakan saat pengujian adalah Anaconda Python 3.11.

```powershell
python --version
python -m pip install -r requirements.txt
```

## 3. Persiapan SDK

`mvsdk.py` dan DLL harus berasal dari instalasi SDK resmi MindVision. Lokasi default yang digunakan script:

```text
C:\Program Files (x86)\MindVision\Demo\Python\Basic
```

Untuk lokasi berbeda, atur:

```powershell
$env:MINDVISION_SDK_DIR = "C:\lokasi\folder\Basic"
```

Pastikan folder tersebut berisi `mvsdk.py` dan DLL pendukung yang diperlukan.

## 4. Menjalankan program

Dari root repository:

```powershell
python src/mindvision_auto_capture.py
```

Tekan `Q` pada jendela preview untuk berhenti.

## 5. Sebelum push ke GitHub

1. Periksa source code dan hapus informasi lokal/rahasia.
2. Jangan sertakan SDK vendor atau DLL tanpa izin redistribusi.
3. Jangan sertakan dataset besar atau citra yang mengandung informasi sensitif.
4. Pastikan `.gitignore` sudah aktif.
5. Periksa isi commit menggunakan `git status`.

## 6. Perintah Git

```bash
git init
git add .
git status
git commit -m "Initial commit: MindVision automatic image acquisition"
git branch -M main
git remote add origin https://github.com/USERNAME/REPOSITORY.git
git push -u origin main
```

Ganti `USERNAME` dan `REPOSITORY` dengan nama akun dan repository GitHub.

## 7. Pemeriksaan keamanan

Jangan commit API key, token, password, credential, nomor seri kamera yang ingin dirahasiakan, SDK proprietary tanpa izin, driver/installer/DLL vendor tanpa izin, atau dataset mentah yang besar/belum boleh dipublikasikan.
