@echo off
setlocal
pushd "%~dp0"

echo ============================================================
echo Deep-Live-Cam - Uninstall Virtual Camera (Softcam)
echo ============================================================
echo Memeriksa hak Administrator (UAC) dan menghapus registrasi...
echo.

python install_camera.py --uninstall %*
set EXIT_CODE=%ERRORLEVEL%

popd
pause
exit /b %EXIT_CODE%
