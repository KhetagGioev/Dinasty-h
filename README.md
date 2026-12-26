# Dinasty/h

Windows desktop application prototype for managing a censorship-resilient connection.

## Current status
The desktop UI now supervises the official Psiphon ConsoleClient process and reads its JSON notices. It reports Connected only after Psiphon reports an active tunnel and the local HTTP proxy accepts a TCP connection.

This is still an early local-proxy milestone, not a full-device VPN. The app does not bundle Psiphon binaries or provider configuration and does not change Windows system proxy settings.

## Architecture
- Python 3.11 + PySide6 desktop interface.
- Psiphon ConsoleClient is supplied separately from an official Psiphon distribution/authorization path.
- Connection manager supervises the process, reads `ListeningHttpProxyPort` and `Tunnels` notices, and checks the local listener.
- Initial milestone uses local HTTP proxy mode. Configure individual apps to use the displayed local proxy; not every desktop app honors Windows/web proxy settings.
- PyInstaller packaging and GitHub Actions Windows build.

## Setup
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:PSIPHON_EXE = "C:\Path\To\ConsoleClient.exe"
$env:PSIPHON_CONFIG = "C:\Path\To\authorized-client.config"
python main.py
```

The configuration must be supplied by an official Psiphon distribution/authorization path. Do not use unofficial binaries or fabricate server entries, SponsorId, or PropagationChannelId values.

When connected, the app displays the local HTTP proxy address. It does not configure Windows or other apps automatically.

## Upstream
- https://github.com/Psiphon-Labs/psiphon-tunnel-core
- https://github.com/Psiphon-Labs/psiphon-tunnel-core-binaries

## Safety and limitations
- The app must not claim to be connected unless the engine reports an active tunnel and the local proxy is listening.
- The current milestone is local proxy mode, not a full-device VPN.
- No Windows system proxy settings are changed.
- Official Psiphon binaries/configuration are not redistributed by this repository.
