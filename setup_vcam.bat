@echo off
setlocal
pushd "%~dp0"

echo ============================================================
echo Deep-Live-Cam - All-in-One Virtual Camera Setup
echo ============================================================
echo Mengecek paket yang belum terinstal (Git, Build Tools C++,
echo softcam.dll, dan registrasi DirectShow) lalu memasang otomatis...
echo.

python install_camera.py %*
set EXIT_CODE=%ERRORLEVEL%

popd
pause
exit /b %EXIT_CODE%
