@echo off
setlocal
pushd "%~dp0"

echo ============================================================
echo Deep-Live-Cam - Install Virtual Camera (Softcam)
echo ============================================================
echo Memeriksa hak Administrator (UAC) dan mendaftarkan driver...
echo.

python install_camera.py %*
set EXIT_CODE=%ERRORLEVEL%

popd
pause
exit /b %EXIT_CODE%
