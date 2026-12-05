@echo off
setlocal
pushd "%~dp0"

echo ============================================================
echo Deep-Live-Cam + Virtual Camera Launcher
echo ============================================================

REM 1. Buat venv jika belum ada
if exist "venv\Scripts\python.exe" goto :venv_ok
echo [1/4] Membuat Python virtual environment...
python -m venv venv
if errorlevel 1 (
    echo [GAGAL] Gagal membuat venv. Pastikan Python 3.10+ terpasang.
    pause
    exit /b 1
)
:venv_ok

set "PY=venv\Scripts\python.exe"
set "PIP=venv\Scripts\pip.exe"

REM 2. Instal dependensi jika belum lengkap
"%PY%" -c "import cv2, PySide6, insightface, onnxruntime" >nul 2>&1
if not errorlevel 1 goto :deps_ok
echo [2/4] Menginstal paket pendukung dari requirements.txt...
"%PY%" -m pip install --upgrade pip
"%PY%" -c "import sys, pathlib, subprocess, tempfile; req = pathlib.Path('requirements.txt').read_text(encoding='utf-8'); req = req.replace('pillow==13.0.0', 'pillow>=12.0.0,<13').replace('onnxruntime-gpu==1.26.0', 'onnxruntime-gpu>=1.20.0,<1.24') if sys.version_info < (3, 11) else req; f = tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False, encoding='utf-8'); f.write(req); f.close(); rc = subprocess.call([sys.executable, '-m', 'pip', 'install', '-r', f.name]); pathlib.Path(f.name).unlink(missing_ok=True); sys.exit(rc)"
if errorlevel 1 (
    echo [GAGAL] Instalasi requirements.txt gagal.
    pause
    exit /b 1
)
goto :deps_done
:deps_ok
echo [2/4] Paket Python sudah lengkap.
:deps_done

REM 3. Cek ffmpeg (wajib untuk Deep-Live-Cam)
where ffmpeg >nul 2>&1
if not errorlevel 1 goto :ffmpeg_ok
if exist "%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe" (
    set "PATH=%LOCALAPPDATA%\Microsoft\WinGet\Links;%PATH%"
    goto :ffmpeg_ok
)
for /d %%P in ("%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*") do (
    for /d %%B in ("%%P\ffmpeg-*") do (
        if exist "%%B\bin\ffmpeg.exe" (
            set "PATH=%%B\bin;%PATH%"
            goto :ffmpeg_ok
        )
    )
)
echo [3/5] ffmpeg belum terpasang. Menginstal Gyan.FFmpeg via winget...
winget install --id Gyan.FFmpeg --exact --source winget --accept-package-agreements --accept-source-agreements
if errorlevel 1 (
    echo [GAGAL] Gagal menginstal ffmpeg via winget.
    pause
    exit /b 1
)
set "PATH=%LOCALAPPDATA%\Microsoft\WinGet\Links;%PATH%"
for /d %%P in ("%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*") do (
    for /d %%B in ("%%P\ffmpeg-*") do (
        if exist "%%B\bin\ffmpeg.exe" set "PATH=%%B\bin;%PATH%"
    )
)
:ffmpeg_ok
echo [3/5] ffmpeg siap.

REM 4. Cek Virtual Camera
"%PY%" -c "import sys, virtual_cam; ok, msg = virtual_cam.is_available(); print(msg); sys.exit(0 if ok else 1)"
if not errorlevel 1 goto :vcam_ok
echo [4/5] Menyiapkan Virtual Camera...
"%PY%" install_camera.py
goto :vcam_done
:vcam_ok
echo [4/5] Virtual Camera siap.
:vcam_done

REM 5. Jalankan Deep-Live-Cam
echo [5/5] Menjalankan Deep-Live-Cam...
"%PY%" run.py %*
set EXIT_CODE=%ERRORLEVEL%

echo.
echo Aplikasi selesai (kode=%EXIT_CODE%).
pause

popd
exit /b %EXIT_CODE%
