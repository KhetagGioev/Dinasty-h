$ErrorActionPreference = "Stop"
py -3.11 -m pip install -r requirements.txt
py -3.11 -m pip install pyinstaller
py -3.11 -m compileall -q .
py -3.11 -m PyInstaller --noconfirm --clean --windowed --name "Dinasty-h" main.py
Write-Host "Build complete: dist\Dinasty-h\Dinasty-h.exe"
