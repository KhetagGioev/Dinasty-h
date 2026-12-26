# Dinasty/h

Dinasty/h is a Windows 10/11 x64 desktop launcher for the Flowseal Zapret2 DPI-bypass package, focused on Discord and YouTube.

## Features
- Minimal dark UI with a single ON/OFF power button.
- Automatically tries the bundled upstream general strategy profiles until Discord and YouTube endpoint checks pass.
- Allows selecting a specific strategy manually.
- Stops only the winws2.exe process launched from this installation directory.
- Does not install a permanent Windows service or change the Windows system proxy.
- Does not require a VPN subscription or a separate Psiphon server.

## Build
Run PowerShell from this repository:

    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    .\prepare-engine.ps1
    python -m pip install pyinstaller
    pyinstaller --noconfirm --clean --windowed --onedir --uac-admin --name Dinasty-h main.py
    New-Item -ItemType Directory -Force dist\Dinasty-h\engine | Out-Null
    Copy-Item engine\* dist\Dinasty-h\engine -Recurse -Force
    iscc installer.iss

The installer output is dist\Dinasty-h-Setup.exe. Inno Setup 6 is required for the final installer.

## Runtime notes
- Administrator permission is required because WinDivert loads a Windows packet-capture driver.
- The bundled engine is x64. Windows 10/11 x64 is the supported target.
- The automatic strategy check requests https://discord.com/api/v9/gateway and https://www.youtube.com/generate_204 directly, without using a configured HTTP proxy.
- Flowseal recommends Secure DNS (DNS-over-HTTPS) in the browser or Windows 11. Dinasty/h does not silently alter DNS settings.
- DPI strategies depend on the ISP and can stop working as filtering changes. No software can guarantee bypass on every network.
- Antivirus software may flag WinDivert as a risk tool because it inspects packets. The installer does not disable antivirus or add exclusions.

## Third-party licenses
See THIRD_PARTY_NOTICES.txt and engine/LICENSE.txt. Upstream Flowseal source, scripts, lists, and binaries are included in the installed engine folder for attribution and license compliance.
