from __future__ import annotations

import json
import os
import socket
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal


class PsiphonController(QObject):
    """Supervise the official Psiphon ConsoleClient in local-proxy mode."""

    status_changed = Signal(str, str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self.process.readyReadStandardError.connect(self._read_stderr)
        self.process.readyReadStandardOutput.connect(self._read_stdout)
        self.process.finished.connect(self._on_finished)
        self.process.errorOccurred.connect(self._on_process_error)
        self._buffer = b""
        self._http_port: int | None = None
        self._tunnel_count = 0
        self._stopping = False

    @property
    def running(self) -> bool:
        return self.process.state() != QProcess.ProcessState.NotRunning

    def start(self) -> None:
        if self.running:
            return

        exe_value = os.environ.get("PSIPHON_EXE", "").strip()
        config_value = os.environ.get("PSIPHON_CONFIG", "").strip()
        if not exe_value or not config_value:
            self.status_changed.emit(
                "NOT CONFIGURED",
                "Set PSIPHON_EXE and PSIPHON_CONFIG to the official ConsoleClient and its authorized config.",
            )
            return

        exe = Path(exe_value).expanduser()
        config_path = Path(config_value).expanduser()
        if not exe.is_file():
            self.status_changed.emit("ERROR", f"ConsoleClient was not found: {exe}")
            return
        if not config_path.is_file():
            self.status_changed.emit("ERROR", f"Psiphon config was not found: {config_path}")
            return

        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            self.status_changed.emit("ERROR", f"Cannot read Psiphon config: {exc}")
            return
        if not isinstance(config, dict):
            self.status_changed.emit("ERROR", "Psiphon config must contain a JSON object.")
            return
        if config.get("ListenInterface", "") not in ("", "127.0.0.1"):
            self.status_changed.emit(
                "ERROR",
                "For safety, Dinasty/h only accepts a Psiphon config that binds local proxies to 127.0.0.1.",
            )
            return
        if config.get("DisableLocalHTTPProxy", False) or config.get("UseUnixDomainSockets", False):
            self.status_changed.emit(
                "ERROR",
                "The config must enable the local HTTP proxy over TCP for this app version.",
            )
            return

        self._buffer = b""
        self._http_port = None
        self._tunnel_count = 0
        self._stopping = False

        data_root = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Dinasty-h" / "Psiphon"
        try:
            data_root.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.status_changed.emit("ERROR", f"Cannot create Psiphon data directory: {exc}")
            return

        self.process.setProgram(str(exe.resolve()))
        self.process.setArguments([
            "-config", str(config_path.resolve()),
            "-dataRootDirectory", str(data_root.resolve()),
        ])
        self.status_changed.emit("CONNECTING", "Starting Psiphon and waiting for an active tunnel…")
        self.process.start()

    def stop(self) -> None:
        if not self.running:
            self.status_changed.emit("DISCONNECTED", "Connection is off.")
            return
        self._stopping = True
        self.status_changed.emit("DISCONNECTING", "Stopping Psiphon…")
        self.process.terminate()
        QTimer.singleShot(2500, self._kill_if_still_running)

    def _kill_if_still_running(self) -> None:
        if self.running:
            self.process.kill()

    def _read_stderr(self) -> None:
        self._consume(self.process.readAllStandardError().data())

    def _read_stdout(self) -> None:
        self._consume(self.process.readAllStandardOutput().data())

    def _consume(self, chunk: bytes) -> None:
        self._buffer += chunk
        while b"\n" in self._buffer:
            raw_line, self._buffer = self._buffer.split(b"\n", 1)
            line = raw_line.strip()
            if not line:
                continue
            try:
                notice = json.loads(line.decode("utf-8", errors="replace"))
            except json.JSONDecodeError:
                continue
            if not isinstance(notice, dict):
                continue

            notice_type = notice.get("noticeType")
            data = notice.get("data") or {}
            if not isinstance(data, dict):
                data = {}

            if notice_type == "ListeningHttpProxyPort":
                try:
                    port = int(data.get("port", 0))
                    self._http_port = port if 1 <= port <= 65535 else None
                except (TypeError, ValueError):
                    self._http_port = None
            elif notice_type == "Tunnels":
                try:
                    self._tunnel_count = max(0, int(data.get("count", 0)))
                except (TypeError, ValueError):
                    self._tunnel_count = 0
            elif notice_type == "Error":
                message = str(data.get("message") or notice.get("message") or "Psiphon reported an error.")
                self.status_changed.emit("CONNECTING", message[:240])

            self._update_readiness()

    def _update_readiness(self) -> None:
        if not self.running or not self._http_port or self._tunnel_count < 1:
            return
        try:
            with socket.create_connection(("127.0.0.1", self._http_port), timeout=0.5):
                pass
        except OSError:
            return
        self.status_changed.emit(
            "CONNECTED",
            f"Psiphon tunnel is active. Local HTTP proxy: 127.0.0.1:{self._http_port}",
        )

    def _on_process_error(self, _error: QProcess.ProcessError) -> None:
        if self.process.error() == QProcess.ProcessError.FailedToStart:
            self.status_changed.emit("ERROR", "Windows could not start ConsoleClient. Check the executable path and permissions.")

    def _on_finished(self, exit_code: int, _exit_status: QProcess.ExitStatus) -> None:
        if self._stopping:
            self.status_changed.emit("DISCONNECTED", "Connection is off.")
        elif exit_code == 0:
            self.status_changed.emit("DISCONNECTED", "Psiphon stopped.")
        else:
            self.status_changed.emit("ERROR", f"Psiphon exited with code {exit_code}. Check its config and network access.")
        self._http_port = None
        self._tunnel_count = 0
