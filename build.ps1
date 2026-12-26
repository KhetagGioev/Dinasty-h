$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

py -3.11 -m pip install -r (Join-Path $Root "requirements.txt")
py -3.11 -m pip install pyinstaller

& (Join-Path $Root "prepare-engine.ps1")
py -3.11 -m compileall -q (Join-Path $Root "main.py")
py -3.11 -m PyInstaller --noconfirm --clean --windowed --onedir --uac-admin --name "Dinasty-h" (Join-Path $Root "main.py")

New-Item -ItemType Directory -Force (Join-Path $Root "dist\Dinasty-h\engine") | Out-Null
Copy-Item (Join-Path $Root "engine\*") (Join-Path $Root "dist\Dinasty-h\engine") -Recurse -Force
Copy-Item (Join-Path $Root "assets") (Join-Path $Root "dist\Dinasty-h\assets") -Recurse -Force
Copy-Item (Join-Path $Root "THIRD_PARTY_NOTICES.txt") (Join-Path $Root "dist\Dinasty-h\THIRD_PARTY_NOTICES.txt") -Force
$Iscc = "$env:ProgramFiles(x86)\Inno Setup 6\ISCC.exe"
if (!(Test-Path $Iscc)) { $Iscc = "iscc" }
& $Iscc (Join-Path $Root "installer.iss")
Write-Host "Installer ready: dist\Dinasty-h-Setup.exe"
