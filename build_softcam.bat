@echo off
setlocal
pushd "%~dp0"

echo ============================================================
echo Building Softcam (tshino/softcam, MIT License)
echo Mengecek paket pendukung dan menginstal yang belum ada...
echo ============================================================
python build_softcam.py --install-buildtools %*
set EXIT_CODE=%ERRORLEVEL%

if %EXIT_CODE% == 0 (
    echo.
    echo [OK] softcam.dll siap digunakan. Jalankan install_camera.bat untuk mendaftarkan.
) else (
    echo.
    echo [GAGAL] Build softcam.dll gagal. Lihat pesan error di atas.
)

popd
pause
exit /b %EXIT_CODE%
