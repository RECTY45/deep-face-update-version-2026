@echo off
setlocal

echo ============================================================
echo Installer Python 3.11 (via winget, tanpa browser)
echo ============================================================

where python >nul 2>&1
if not errorlevel 1 (
    echo [INFO] Python sudah terpasang:
    python --version
    echo Jika ingin tetap menginstal Python 3.11 secara terpisah, lanjutkan...
)

winget install --id Python.Python.3.11 --exact --source winget --accept-package-agreements --accept-source-agreements
if errorlevel 1 (
    echo.
    echo [GAGAL] Gagal menginstal Python 3.11 via winget.
    pause
    exit /b 1
)

echo.
echo [OK] Python 3.11 berhasil diinstal.
echo Tutup jendela CMD ini lalu buka ulang, kemudian jalankan start.bat
pause
exit /b 0
