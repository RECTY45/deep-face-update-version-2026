# Panduan Lengkap Virtual Camera (`DirectShow Softcam`) untuk Deep-Live-Cam

Panduan ini berisi langkah lengkap dari **instalasi hingga pemakaian** fitur **Virtual Camera** (`tshino/softcam`, lisensi MIT) di Windows 10/11 untuk **Telegram Desktop**, **Facebook / Messenger (Chrome/Edge)**, dan **TikTok LIVE Studio** tanpa membuka OBS atau Unity Capture.

---

## 1. Tahap Instalasi (Sekali Saja)

### A. Jika Python belum terpasang (untuk komputer baru, tanpa browser)
1. Klik ganda [install_python.bat](install_python.bat), **atau** jalankan di CMD/PowerShell:
   ```bat
   winget install --id Python.Python.3.11 --exact --source winget --accept-package-agreements --accept-source-agreements
   ```
2. Tutup lalu buka ulang CMD setelah instalasi Python selesai.

### B. Pasang Driver Virtual Camera + Jalankan Aplikasi (1 Klik)
1. Pastikan file **`softcam.dll`** (x64) tersedia — jika belum ada, klik ganda [setup_vcam.bat](setup_vcam.bat) (otomatis mengecek & memasang Git, Visual Studio Build Tools C++, mem-build `softcam.dll`, mendaftarkan dengan `regsvr32`, dan memverifikasi di Windows Registry).
2. Klik ganda [start.bat](start.bat). Pada pemakaian pertama, skrip akan otomatis:
   - Membuat `venv` dan menginstal dependensi dari `requirements.txt`.
   - Memeriksa `ffmpeg` (otomatis instal `Gyan.FFmpeg` via `winget` jika belum ada).
   - Memeriksa kesiapan Virtual Camera (`DirectShow Softcam`).
   - Membuka **Deep-Live-Cam** (dan mengunduh model `buffalo_l` & `inswapper_128.onnx` jika komputer terhubung ke internet).

*(Alternatif dari dalam UI: klik tombol **Install Virtual Camera** di kartu **Camera** lalu setujui prompt **UAC**).*

---

## 2. Tahap Menjalankan di Deep-Live-Cam (Wajib Sebelum Buka Aplikasi Target)

1. Pilih gambar wajah sumber (**Select a face**).
2. Di kartu **Camera** (scroll ke bawah jika layar kecil):
   - **Select Camera:** pilih **kamera fisik Anda** (misalnya `USB2.0 HD UVC WebCam`) — **jangan** pilih `DirectShow Softcam` di sini.
   - **Resolution:** disarankan `640 x 480` agar kamera fisik tetap lancar (`virtual_cam.py` otomatis menyesuaikan output Virtual Camera ke `1280x720 @ 30 fps`).
   - **Det size:** `160 x 160` atau `320 x 320` jika berjalan di CPU agar lebih ringan; nyalakan **Async swap** bila perlu.
3. Nyalakan toggle **Virtual Camera**.
   - Pada klik pertama kali, muncul dialog persetujuan:
     > *"Gunakan hanya dengan wajah sendiri atau orang yang sudah memberi izin. Dilarang untuk menipu atau meminta uang/data."*
   - Klik **Yes** untuk menyetujui dan mengaktifkan.
4. Klik tombol **Live** dan biarkan jendela **Live Preview** (dengan label *"Hasil face swap, bukan wajah asli"*) tetap terbuka.

---

## 3. Cara Menggunakan `DirectShow Softcam` di Aplikasi Target

### A. Telegram Desktop
1. Buka **Telegram Desktop** -> klik ikon menu **☰** (kiri atas) -> **Settings**.
2. Masuk ke **Advanced** (atau **Voice and Video** / **Call Settings**).
3. Pada bagian **Camera**, pilih **`DirectShow Softcam`**.
4. *(Jika belum muncul: klik kanan ikon Telegram di System Tray kanan bawah > **Quit Telegram**, lalu buka ulang saat Deep-Live-Cam sedang **Live**).*
5. Mulai Video Call di chat mana saja.

### B. Facebook / Messenger (Chrome atau Microsoft Edge)
1. Buka **Chrome** atau **Edge**, lalu buka halaman pengaturan kamera:
   - **Chrome:** ketik `chrome://settings/content/camera` di address bar.
   - **Edge:** ketik `edge://settings/content/camera` di address bar.
2. Pada dropdown kamera default, pilih **`DirectShow Softcam`**.
3. Buka **Facebook / Messenger** dan mulai Video Call.
   - Saat call berlangsung, Anda juga bisa klik ikon **kamera** di address bar kanan atas untuk memastikan kamera yang dipilih adalah **`DirectShow Softcam`**, lalu refresh halaman bila perlu.
4. *(Jika belum muncul: tutup semua jendela Chrome/Edge lalu buka ulang saat **Live Preview** aktif).*

### C. TikTok LIVE Studio
1. Buka **TikTok LIVE Studio**.
2. Di panel **Sources**, klik **Add Source** -> pilih **Camera**.
3. Pada dropdown **Device / Camera**, pilih **`DirectShow Softcam`** (resolusi default `1280x720 @ 30 fps`).
4. Klik **Add Source** / **Save**.

---

## 4. Cara Menghentikan & Uninstall

- **Menghentikan sementara:** Matikan toggle **Virtual Camera** atau tutup jendela **Live Preview** / aplikasi Deep-Live-Cam.
- **Uninstall driver dari Windows:**
  1. Tutup Deep-Live-Cam.
  2. Klik ganda [uninstall_camera.bat](uninstall_camera.bat) dan setujui prompt **UAC**.
  3. Skrip akan menjalankan `regsvr32 /u` pada `softcam.dll` dan memverifikasi bahwa entri DirectShow telah terhapus dari Registry.

---

## 5. Pemecahan Masalah & Keterbatasan

- **`Failed to start capture: Failed to open camera`:**
  Pastikan **Select Camera** di Deep-Live-Cam memilih **kamera fisik** (bukan `DirectShow Softcam`), dan tidak ada aplikasi lain yang sedang mengunci kamera fisik tersebut.
- **`DirectShow Softcam` tidak muncul di daftar kamera:**
  Restart penuh aplikasi/browser target (pastikan keluar juga dari System Tray) setelah `install_camera.bat` selesai dan saat Deep-Live-Cam sedang **Live**.
- **WhatsApp Desktop (Microsoft Store) / aplikasi tertentu menolak Softcam:**
  Aplikasi Microsoft Store (UWP/WinUI) seperti WhatsApp Desktop hanya membaca driver kamera *Media Foundation* dan sering mengabaikan filter *DirectShow* (`Softcam`). Beberapa versi TikTok LIVE Studio juga dapat membatasi filter DirectShow tertentu.
  **Fallback:** Pasang **driver OBS Virtual Camera** satu kali saja (tanpa perlu membuka aplikasi OBS saat memakai Deep-Live-Cam).
- **Aplikasi HP (Android/iOS):** Tidak dapat memakai Virtual Camera Windows secara langsung.
