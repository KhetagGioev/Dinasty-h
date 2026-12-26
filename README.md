# Dinasty/h

Windows desktop application prototype for managing a censorship-resilient connection.

## Current status
This repository contains the initial project scaffold. It is not yet a working VPN and does not bundle Psiphon binaries or provider configuration.

## Architecture
- Python 3.11 + PySide6 desktop interface.
- Psiphon ConsoleClient as a separately installed network engine.
- Connection manager supervises the process and verifies the local proxy before reporting Connected.
- Initial milestone uses local HTTP proxy mode, not a full-device VPN.
- PyInstaller packaging and GitHub Actions Windows build.

## Setup
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:PSIPHON_EXE = "C:\Path\To\ConsoleClient.exe"
$env:PSIPHON_CONFIG = "C:\Path\To\client.config"
python main.py
```

The Psiphon ConsoleClient and matching configuration must come from an official Psiphon distribution/authorization path. Do not use unofficial binaries or fabricate server entries.

## Upstream
- https://github.com/Psiphon-Labs/psiphon-tunnel-core
- https://github.com/Psiphon-Labs/psiphon-tunnel-core-binaries

## Safety
The app must not claim to be connected unless the engine is running and the local proxy responds. The initial prototype does not modify Windows system proxy settings.
