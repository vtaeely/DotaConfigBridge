@echo off
setlocal
cd /d "%~dp0"

python -m pip install --upgrade pip
python -m pip install -r requirements.txt

python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --windowed ^
  --onefile ^
  --name DotaConfigBridge ^
  main.py

echo.
echo Build ready: dist\DotaConfigBridge.exe
pause
