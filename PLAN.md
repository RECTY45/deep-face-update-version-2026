# Rencana Implementasi Virtual Camera (Tahap 1: Riset)

## 1. Hasil Riset Struktur Repo `Deep-Live-Cam`
- **File UI utama:** `modules/ui.py` (PySide6, `MainWindow`, `WebcamPreviewWindow`, `_CaptureWorker`, `_ProcessingWorker`, `save_switch_states`, `load_switch_states`).
- **Loop webcam & tempat frame hasil swap dihasilkan:**
  - `WebcamPreviewWindow` (`modules/ui.py`) memulai `VideoCapturer` (`modules/video_capture.py`) serta dua `QThread`: `_CaptureWorker` dan `_ProcessingWorker`.
  - `_ProcessingWorker.run()` (`modules/ui.py`) mengambil frame dari `_capture_queue`, melakukan mirror (`live_mirror`), deteksi wajah (`detect_one_face_fast` / `detect_many_faces_fast`), menjalankan `frame_processors` (`DLC.FACE-SWAPPER`, `DLC.FACE-ENHANCER`, dll.) untuk menghasilkan `temp_frame` (BGR uint8), lalu menaruhnya ke `_processed_queue` untuk ditampilkan di `WebcamPreviewWindow._tick()`.
- **State global & persistensi:** `modules/globals.py` menyimpan flag global (mis. `live_mirror`, `capture_resolution`, `show_fps`) dan `modules/ui.py` menyimpan/memuatnya ke `switch_states.json`.
- **Fitur Virtual Camera yang ada:** Belum ada (hasil pencarian `virtual|vcam|softcam|pyvirtualcam|unity` di `modules/`, `tests/`, `run.py`, `requirements.txt` nihil).

## 2. Hasil Riset `tshino/softcam` (Lisensi MIT)
- **Rilis binary:** Tidak ada binary release di GitHub `tshino/softcam` (API `/releases` kosong). Karena itu disediakan skrip build otomatis (`build_softcam.py` + `build_softcam.bat`) yang meng-clone `tshino/softcam` dan mem-build `softcam.dll` (x64 & opsional Win32) memakai MSBuild / Visual Studio Build Tools.
- **API C (`src/softcam/softcam.h`, konvensi `__cdecl` -> `ctypes.CDLL`):**
  - `scCamera scCreateCamera(int width, int height, float framerate = 60.0f)` — `width` & `height` harus positif dan kelipatan 4; `framerate = 0.0f` mengirim frame tanpa sleep internal.
  - `void scSendFrame(scCamera camera, const void* image_bits)` — menerima buffer `BGR24` (`uint8`, `height x width x 3`) top-down (format standar OpenCV).
  - `void scDeleteCamera(scCamera camera)`
  - `bool scWaitForConnection(scCamera camera, float timeout = 0.0f)` / `bool scIsConnected(scCamera camera)`
- **Registrasi DirectShow:** `softcam.dll` mengekspor `DllRegisterServer` dan `DllUnregisterServer` dan mendaftarkan filter bernama `"DirectShow Softcam"` (CLSID `{AEF3B972-5FA5-4647-9571-358EB472BC9E}`) ke kategori `CLSID_VideoInputDeviceCategory`. Dapat didaftarkan dengan `regsvr32 /s softcam.dll` dan dibatalkan dengan `regsvr32 /u /s softcam.dll` dengan hak administrator (UAC).

## 3. Rencana Tahap 2 & 3
1. **`build_softcam.py` & `build_softcam.bat`:** Skrip otomatis untuk clone + build `softcam.dll` (x64) ke root repo jika belum ada.
2. **`virtual_cam.py`:** Wrapper `ctypes.CDLL` untuk `softcam.dll` dengan `start(width, height, fps)`, `send_frame(frame_bgr)`, `stop()`. Menggunakan worker thread + queue `maxsize=1` (drop-oldest) dan `framerate=0` pada `scCreateCamera` agar `send_frame()` non-blocking dan tidak memperlambat loop webcam utama. Menangani error (DLL tidak ada, arsitektur tidak cocok, driver belum terdaftar) dengan pesan jelas tanpa crash.
3. **`install_camera.py`, `install_camera.bat`, `uninstall_camera.bat`:**
   - Otomatis meminta UAC (Administrator) via `ShellExecuteW(..., "runas", ...)`.
   - Menyalin `softcam.dll` ke folder aplikasi (jika dari lokasi sumber/build), mendaftarkan dengan `regsvr32 /s`, memverifikasi registrasi di registry (`CLSID\{AEF3B972-5FA5-4647-9571-358EB472BC9E}`), serta mendukung `--dry-run` untuk pengujian.
   - `uninstall_camera.bat` memanggil `install_camera.py --uninstall` (`regsvr32 /u /s`).
4. **Integrasi loop webcam (`modules/globals.py` & `modules/ui.py`):**
   - Tambah state `virtual_camera: bool = False`, `virtual_camera_consent_accepted: bool = False`, `virtual_camera_fps: int = 30`.
   - Di `_ProcessingWorker.run()`, setelah `temp_frame` selesai diproses dan sebelum/bersamaan push ke `_processed_queue`, jika `modules.globals.virtual_camera` aktif, kirim `temp_frame` ke `VirtualCamera` (default 1280x720 @ 30 fps atau mengikuti resolusi aktif jika diatur, dengan resize otomatis jika ukuran frame berbeda). Ukur waktu kirim & dampaknya ke FPS.
5. **UI (`modules/ui.py`):**
   - Toggle `"Virtual Camera"` di kartu Camera (hanya aktif saat dinyalakan; otomatis dimatikan dan `stop()` dipanggil saat preview/aplikasi ditutup).
   - Tombol `"Install Virtual Camera"` yang menjalankan `install_camera.bat` / `install_camera.py`.
   - Dialog persetujuan saat toggle pertama kali dinyalakan: *"Gunakan hanya dengan wajah sendiri atau orang yang sudah memberi izin. Dilarang untuk menipu atau meminta uang/data."*
   - Label kecil di `WebcamPreviewWindow`: *"Hasil face swap, bukan wajah asli"*.
6. **Dokumentasi & Pengujian:** `README_VCAM.md`, `tests/test_virtual_cam.py` (mock DLL + dry-run installer), dan jalankan test suite yang ada.
