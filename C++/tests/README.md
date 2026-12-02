# Tests

`test_image_saver.cpp` menguji `ImageSaver` **tanpa kamera** (hanya butuh OpenCV):

- format nama file `IMG_<nomor 5 digit>_<YYYYMMDD_HHMMSS>_<mikrodetik 6 digit>.png`;
- pembuatan folder otomatis;
- penomoran berurutan;
- PNG MONO8 dan BGR8 tertulis dan terbaca kembali dengan ukuran/kanal yang benar.

Jalankan setelah build:

```powershell
ctest --test-dir build -C Release --output-on-failure
```

Bagian yang memerlukan kamera (SDK, akuisisi, preview) diuji manual dengan checklist di `docs/SETUP.md` bagian 7.
Nonaktifkan test dengan `-DMVROAD_BUILD_TESTS=OFF`.
