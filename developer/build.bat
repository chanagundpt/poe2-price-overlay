@echo off
rem Builds ..\PriceOverlay.exe in its own Python environment
cd /d "%~dp0"
python -m venv .venv || exit /b 1
.venv\Scripts\python -m pip install -r src\requirements.txt pyinstaller==6.22.3 || exit /b 1
.venv\Scripts\python -m PyInstaller --noconfirm --clean --distpath .. src\PriceOverlay.spec || exit /b 1
certutil -hashfile ..\PriceOverlay.exe SHA256
pause
