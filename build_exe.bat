@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo   Peiro Atelier — Build standalone Windows .exe
echo ============================================================
echo.

python --version
if errorlevel 1 (
  echo ERROR: Python is not available on this machine.
  echo Build must be done on a PC that has Python installed.
  pause
  exit /b 1
)

echo.
echo [1/3] Installing build dependencies...
python -m pip install -r requirements.txt pyinstaller -q
if errorlevel 1 (
  echo ERROR: pip install failed.
  pause
  exit /b 1
)

echo [2/3] Building PeiroAtelier.exe (this can take a few minutes)...
python -m PyInstaller --noconfirm --clean build_exe.spec
if errorlevel 1 (
  echo ERROR: PyInstaller build failed.
  pause
  exit /b 1
)

echo [3/3] Preparing dist folder for sharing...
if not exist "dist\PeiroAtelier_Portable" mkdir "dist\PeiroAtelier_Portable"
copy /Y "dist\PeiroAtelier.exe" "dist\PeiroAtelier_Portable\PeiroAtelier.exe" >nul
if exist "Footwear_Barcode_Data.xlsx" (
  copy /Y "Footwear_Barcode_Data.xlsx" "dist\PeiroAtelier_Portable\Footwear_Barcode_Data.xlsx" >nul
)
copy /Y "PACKAGING_README.txt" "dist\PeiroAtelier_Portable\README_FOR_USER.txt" >nul
if exist "dist\PeiroAtelier_Portable\Install-PeiroAtelier.ps1" (
  rem installer scripts already present
) else (
  echo NOTE: Add Install.bat from repo if missing.
)
if exist "scripts\Install-PeiroAtelier.ps1" (
  rem kept for developers; portable uses its own copy
)

echo.
echo ============================================================
echo   BUILD OK
echo.
echo   Share this folder with the inventory PC:
echo     dist\PeiroAtelier_Portable\
echo.
echo   On that PC: double-click PeiroAtelier.exe
echo   (No Python install needed)
echo ============================================================
echo.
pause
