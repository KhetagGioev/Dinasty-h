from __future__ import annotations

import os
import platform
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import psutil
from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QPushButton, QPlainTextEdit, QVBoxLayout, QWidget
)


def application_root() -> Path:
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent


class ReachabilityCheck(QThread):
    completed = Signal(bool, bool)

    def run(self) -> None:
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [
                pool.submit(self._probe, "https://discord.com/api/v9/gateway"),
                pool.submit(self._probe, "https://www.youtube.com/generate_204"),
            ]
            results = []
            for job in jobs:
                try:
                    results.append(bool(job.result(timeout=9)))
                except Exception:
                    results.append(False)
        self.completed.emit(results[0], results[1])

    @staticmethod
    def _probe(url: str) -> bool:
        request = urllib.request.Request(url, headers={"User-Agent": "Dinasty-h/0.2 network-check"})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=7) as response:
                return 200 <= response.status < 400
        except (OSError, urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
            return False


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.root = application_root()
        self.engine_root = self.root / "engine"
        self.log_dir = self.root / "logs"
        self.log_dir.mkdir(exist_ok=True)
        self.log_path = self.log_dir / "dinasty-h.log"
        self._active = False
        self._starting = False
        self._auto_mode = False
        self._auto_candidates: list[Path] = []
        self._auto_index = 0
        self._current_script: Path | None = None
        self._startup_deadline = 0.0
        self._check_due = 0.0
        self._check_worker: ReachabilityCheck | None = None
        self._launcher: subprocess.Popen | None = None
        self._launch_started = 0.0
        self._manual_stop = False

        self.setWindowTitle("Dinasty/h")
        self.setMinimumSize(760, 760)
        self.resize(860, 900)
        self.setFont(QFont("Segoe UI", 10))
        self.setStyleSheet("""
            QMainWindow, QWidget { background:#0b100e; color:#e7eee9; font-family:'Segoe UI'; }
            QFrame#surface { background:#111a15; border:1px solid #25372d; border-radius:16px; }
            QLabel#brand { font-size:26px; font-weight:800; color:#f2f7f3; }
            QLabel#subbrand { color:#81958a; font-size:10px; font-weight:700; letter-spacing:2px; }
            QLabel#section { color:#91a99a; font-size:10px; font-weight:800; letter-spacing:1.6px; }
            QLabel#muted { color:#8da096; font-size:11px; }
            QLabel#state { color:#f0f7f2; font-size:20px; font-weight:800; }
            QLabel#service { color:#e8f0ea; font-size:14px; font-weight:750; }
            QLabel#serviceState { color:#8fa398; font-size:10px; font-weight:800; }
            QLabel#metric { color:#dce8df; font-size:12px; font-weight:600; }
            QLabel#pill { background:#172a20; color:#6ee0a4; border:1px solid #2b6043; border-radius:10px; padding:7px 11px; font-size:10px; font-weight:800; }
            QPushButton#power { background:#174c32; color:#f2fff7; border:2px solid #48a875; border-radius:112px; font-size:19px; font-weight:900; padding:0px; }
            QPushButton#power:hover { background:#206640; border-color:#70d99d; }
            QPushButton#power:pressed { background:#123b28; }
            QPushButton#power:disabled { background:#202b24; color:#77877d; border-color:#35443a; }
            QPushButton#secondary { background:#17231c; color:#b8c9be; border:1px solid #314338; border-radius:8px; padding:7px 11px; font-size:10px; }
            QPushButton#secondary:hover { border-color:#5a8b6b; color:#fff; }
            QComboBox { background:#0c1410; color:#e7eee9; border:1px solid #304538; border-radius:9px; padding:10px 12px; min-height:20px; }
            QComboBox:disabled { color:#718177; }
            QComboBox QAbstractItemView { background:#111a15; color:#e7eee9; selection-background-color:#24583b; }
            QPlainTextEdit { background:#0a100c; color:#a9c1b1; border:1px solid #26392d; border-radius:9px; padding:9px; font-family:Consolas; font-size:10px; }
        """)

        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(26, 20, 26, 18)
        outer.setSpacing(13)

        header = QHBoxLayout()
        logo = QLabel("D")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(44, 44)
        logo.setStyleSheet("background:#173d2a;color:#70e1a5;border:1px solid #2d6948;border-radius:12px;font-size:20px;font-weight:900;")
        header.addWidget(logo)
        brand_col = QVBoxLayout()
        brand_col.setSpacing(1)
        brand = QLabel("Dinasty/h")
        brand.setObjectName("brand")
        brand_col.addWidget(brand)
        sub = QLabel("NETWORK CONTROL")
        sub.setObjectName("subbrand")
        brand_col.addWidget(sub)
        header.addLayout(brand_col)
        header.addStretch(1)
        self.header_pill = QLabel("●  READY")
        self.header_pill.setObjectName("pill")
        header.addWidget(self.header_pill)
        outer.addLayout(header)

        hero = QFrame()
        hero.setObjectName("surface")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(24, 20, 24, 22)
        hero_layout.setSpacing(10)
        connection_title = QLabel("CONNECTION")
        connection_title.setObjectName("section")
        connection_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_layout.addWidget(connection_title)
        self.status = QLabel("Ready to connect")
        self.status.setObjectName("state")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(34)
        hero_layout.addWidget(self.status)
        self.hint = QLabel("Start protection to find a working DPI strategy.")
        self.hint.setObjectName("muted")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setWordWrap(True)
        hero_layout.addWidget(self.hint)
        hero_layout.addStretch(1)
        self.power = QPushButton("START\nPROTECTION")
        self.power.setObjectName("power")
        self.power.setFixedSize(224, 224)
        self.power.setCursor(Qt.CursorShape.PointingHandCursor)
        self.power.clicked.connect(self.toggle)
        hero_layout.addWidget(self.power, 0, Qt.AlignmentFlag.AlignHCenter)
        power_caption = QLabel("DPI PROTECTION · NO VPN")
        power_caption.setObjectName("subbrand")
        power_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_layout.addWidget(power_caption)
        hero_layout.addStretch(1)
        outer.addWidget(hero, 1)

        service_row = QHBoxLayout()
        service_row.setSpacing(13)
        network = QFrame()
        network.setObjectName("surface")
        nc = QVBoxLayout(network)
        nc.setContentsMargins(18, 15, 18, 15)
        nc.setSpacing(12)
        nt = QLabel("SERVICE CHECKS")
        nt.setObjectName("section")
        nc.addWidget(nt)
        self.discord_state = QLabel("Not checked")
        self.youtube_state = QLabel("Not checked")
        for name, detail, state in (
            ("Discord", "API gateway", self.discord_state),
            ("YouTube", "Video delivery", self.youtube_state),
        ):
            row = QHBoxLayout()
            icon = QLabel("D" if name == "Discord" else "▶")
            icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon.setFixedSize(34, 34)
            icon.setStyleSheet("background:#1b2b21;color:#76dca3;border:1px solid #34523e;border-radius:10px;font-weight:800;")
            row.addWidget(icon)
            info = QVBoxLayout()
            info.setSpacing(1)
            n = QLabel(name)
            n.setObjectName("service")
            d = QLabel(detail)
            d.setObjectName("muted")
            info.addWidget(n)
            info.addWidget(d)
            row.addLayout(info)
            row.addStretch(1)
            state.setObjectName("serviceState")
            row.addWidget(state)
            nc.addLayout(row)
        self.checks_note = QLabel("Checks begin after the engine starts.")
        self.checks_note.setObjectName("muted")
        self.checks_note.setWordWrap(True)
        nc.addWidget(self.checks_note)
        service_row.addWidget(network, 1)

        strategy_card = QFrame()
        strategy_card.setObjectName("surface")
        sc = QVBoxLayout(strategy_card)
        sc.setContentsMargins(18, 15, 18, 15)
        sc.setSpacing(9)
        st = QLabel("STRATEGY")
        st.setObjectName("section")
        sc.addWidget(st)
        self.strategy = QComboBox()
        self.strategy.addItem("Automatic selection", "auto")
        self._load_strategies()
        sc.addWidget(self.strategy)
        note = QLabel("Auto tests profiles and keeps the first one that reaches both services.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        sc.addWidget(note)
        service_row.addWidget(strategy_card, 1)
        outer.addLayout(service_row)

        engine = QFrame()
        engine.setObjectName("surface")
        ec = QVBoxLayout(engine)
        ec.setContentsMargins(18, 13, 18, 13)
        ec.setSpacing(8)
        et = QLabel("ENGINE")
        et.setObjectName("section")
        ec.addWidget(et)
        engine_line = QHBoxLayout()
        for label, value in (("DPI engine", "Zapret2 · WinDivert"), ("System", "Windows 10/11 · x64"), ("Network mode", "Local traffic filtering")):
            item = QVBoxLayout()
            item.setSpacing(2)
            l = QLabel(label)
            l.setObjectName("muted")
            v = QLabel(value)
            v.setObjectName("metric")
            item.addWidget(l)
            item.addWidget(v)
            engine_line.addLayout(item, 1)
        ec.addLayout(engine_line)
        outer.addWidget(engine)

        log_header = QHBoxLayout()
        log_title = QLabel("DIAGNOSTICS")
        log_title.setObjectName("section")
        log_header.addWidget(log_title)
        log_header.addStretch(1)
        self.open_log_button = QPushButton("OPEN LOG FILE")
        self.open_log_button.setObjectName("secondary")
        self.open_log_button.clicked.connect(self._open_log)
        log_header.addWidget(self.open_log_button)
        outer.addLayout(log_header)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(120)
        self.log_view.setFixedHeight(92)
        self.log_view.setPlaceholderText("Startup and engine diagnostics will appear here.")
        outer.addWidget(self.log_view)

        footer = QHBoxLayout()
        foot = QLabel("DINASTY/H  ·  DPI BYPASS")
        foot.setObjectName("subbrand")
        footer.addWidget(foot)
        footer.addStretch(1)
        disclaimer = QLabel("No system proxy changes")
        disclaimer.setObjectName("muted")
        footer.addWidget(disclaimer)
        outer.addLayout(footer)
        self.setCentralWidget(page)


        self.monitor = QTimer(self)
        self.monitor.timeout.connect(self._monitor_engine)
        self.monitor.start(500)
        self._log("Application started.")
        self._log(f"Install directory: {self.root}")
        self._restore_existing_engine()

    def _log(self, message: str) -> None:
        line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}"
        try:
            with self.log_path.open("a", encoding="utf-8") as stream:
                stream.write(line + "\n")
        except OSError:
            pass
        if hasattr(self, "log_view"):
            self.log_view.appendPlainText(line)

    def _open_log(self) -> None:
        try:
            os.startfile(str(self.log_path))
        except (AttributeError, OSError) as exc:
            self._log(f"Could not open log file: {exc}")

    def _load_strategies(self) -> None:
        scripts = sorted(self.engine_root.glob("general*.bat"), key=lambda p: (p.name.lower() != "general.bat", p.name.lower()))
        for script in scripts:
            self.strategy.addItem(script.stem, script.name)
        if not scripts:
            self.status_text_early = "Engine profiles not found"

    @staticmethod
    def _normal_path(value: str | None) -> str:
        return os.path.normcase(os.path.abspath(value)) if value else ""

    def _engine_executable(self) -> Path:
        return self.engine_root / "bin" / "winws2.exe"

    def _find_engine_processes(self) -> tuple[list[psutil.Process], list[psutil.Process]]:
        own: list[psutil.Process] = []
        foreign: list[psutil.Process] = []
        expected = self._normal_path(str(self._engine_executable()))
        for proc in psutil.process_iter(["name", "exe", "cmdline"]):
            try:
                name = (proc.info.get("name") or "").lower()
                if name not in {"winws2.exe", "winws.exe"}:
                    continue
                exe = self._normal_path(proc.info.get("exe"))
                cmdline = " ".join(proc.info.get("cmdline") or []).lower()
                expected_lower = expected.lower()
                if exe == expected or expected_lower in cmdline:
                    own.append(proc)
                else:
                    foreign.append(proc)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return own, foreign

    def _restore_existing_engine(self) -> None:
        own, _ = self._find_engine_processes()
        if own:
            self._active = True
            self.strategy.setEnabled(False)
            self.power.setText("STOP\nPROTECTION")
            self.header_pill.setText("●  ACTIVE")
            self.status.setText("Подбираю подходящие трусы …")
            self.hint.setText("Checking Discord and YouTube reachability.")
            self._log("Found an existing Dinasty/h winws2 process.")
            self._check_due = time.monotonic() + 1

    def toggle(self) -> None:
        self.stop_engine() if self._active or self._starting else self.start_engine()

    def start_engine(self) -> None:
        if platform.machine().lower() not in {"amd64", "x86_64"}:
            self._reset_ui("Unsupported architecture", "This build requires 64-bit Windows.")
            return
        if not self._engine_executable().is_file():
            self._reset_ui("Engine executable missing", f"File not found: {self._engine_executable()}")
            self._log("ERROR: winws2.exe is missing from the installation.")
            return
        own, foreign = self._find_engine_processes()
        if own:
            self._active = True
            self.strategy.setEnabled(False)
            self.power.setText("STOP\nPROTECTION")
            self._check_due = time.monotonic() + 1
            self._log("Engine was already running.")
            return
        if foreign:
            self._reset_ui("Another DPI engine detected", "Stop the other Zapret/GoodbyeDPI instance before starting Dinasty/h.")
            self._log("Startup blocked: another winws process was detected.")
            return

        self._manual_stop = False
        self.strategy.setEnabled(False)
        self.power.setText("STARTING…")
        self.power.setEnabled(True)
        self.header_pill.setText("●  STARTING")
        self._log("Starting selected strategy.")
        selected = self.strategy.currentData()
        if selected == "auto":
            scripts = sorted(self.engine_root.glob("general*.bat"), key=lambda p: (p.name.lower() != "general.bat", p.name.lower()))
            if not scripts:
                self._reset_ui("No strategy profiles", "The installer does not contain general*.bat profiles.")
                self._log("ERROR: no strategy batch files found.")
                return
            self._auto_mode = True
            self._auto_candidates = scripts
            self._auto_index = 0
            self._start_next_auto()
        else:
            script = self.engine_root / str(selected)
            if not script.is_file():
                self._reset_ui("Strategy not found", f"Missing file: {script}")
                self._log(f"ERROR: selected strategy does not exist: {script}")
                return
            self._auto_mode = False
            self._launch_strategy(script)

    def _start_next_auto(self) -> None:
        if self._manual_stop:
            return
        if self._auto_index >= len(self._auto_candidates):
            self._auto_mode = False
            self._reset_ui("No working profile found", "All profiles were tested. Open Diagnostics and share the log for troubleshooting.")
            self._log("Auto-selection finished: no profile passed both endpoint checks.")
            return
        script = self._auto_candidates[self._auto_index]
        self._auto_index += 1
        self.status.setText("Подбираю подходящие трусы …")
        self.hint.setText(f"Current profile: {script.stem}")
        self._set_service_state(None, None, "CHECKING")
        self._log(f"Trying strategy: {script.name}")
        self._launch_strategy(script)

    def _launch_strategy(self, script: Path) -> None:
        self._current_script = script
        self._starting = True
        self._active = False
        self._launch_started = time.monotonic()
        self._startup_deadline = self._launch_started + 30
        self._check_due = 0
        try:
            command = os.environ.get("COMSPEC", "cmd.exe")
            with self.log_path.open("a", encoding="utf-8") as output:
                output.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} {script.name} ---\n")
                output.flush()
                self._launcher = subprocess.Popen(
                    f'"{command}" /d /c call "{script.name}"',
                    cwd=str(self.engine_root),
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    close_fds=True,
                )
        except OSError as exc:
            self._starting = False
            self._log(f"LAUNCH ERROR: {type(exc).__name__}: {exc}")
            if self._auto_mode:
                self._start_next_auto()
            else:
                self._reset_ui("Could not launch strategy", str(exc))
            return
        self.status.setText("Подбираю подходящие трусы …")
        self.hint.setText("Waiting for WinDivert and winws2 process.")
        self.power.setText("CANCEL\nSTART")
        self._log(f"Launcher started (PID {self._launcher.pid}); waiting for winws2.exe.")

    def _monitor_engine(self) -> None:
        own, _foreign = self._find_engine_processes()
        if self._starting:
            if own:
                self._starting = False
                self._active = True
                self.header_pill.setText("●  ACTIVE")
                self.status.setText("Подбираю подходящие трусы …")
                self.hint.setText(f"Profile {self._current_script.stem if self._current_script else ''} started. Checking services…")
                self.power.setText("STOP\nPROTECTION")
                self._log(f"Detected winws2 process(es): {', '.join(str(p.pid) for p in own)}.")
                self._check_due = time.monotonic() + 4
            elif time.monotonic() > self._startup_deadline:
                exit_code = self._launcher.poll() if self._launcher else None
                self._starting = False
                self._log(f"STARTUP TIMEOUT: winws2 was not detected after 30 seconds; launcher exit code={exit_code}.")
                self._stop_own_processes()
                if self._auto_mode:
                    self._log("Profile failed to start; moving to next profile.")
                    self._start_next_auto()
                else:
                    self._reset_ui("Engine did not start", f"No winws2 process detected. Launcher exit code: {exit_code}. See dinasty-h.log.")
            return

        if self._active and not own and (self._check_worker is None or not self._check_worker.isRunning()):
            self._active = False
            self._log("Engine process exited unexpectedly.")
            if self._auto_mode:
                self._start_next_auto()
            else:
                self._reset_ui("Engine stopped unexpectedly", "The winws2 process exited. Open the diagnostics log.")
        if self._active and self._check_due and time.monotonic() >= self._check_due:
            if self._check_worker is None or not self._check_worker.isRunning():
                self._run_reachability_check()

    def _run_reachability_check(self) -> None:
        self._check_due = 0
        self._log("Checking Discord API and YouTube endpoint.")
        worker = ReachabilityCheck(self)
        worker.completed.connect(self._on_reachability_result)
        self._check_worker = worker
        worker.start()

    def _set_service_state(self, discord_ok: bool | None, youtube_ok: bool | None, note: str | None = None) -> None:
        for state, result in ((self.discord_state, discord_ok), (self.youtube_state, youtube_ok)):
            if note:
                state.setText(note)
                state.setStyleSheet("color:#d8b66a;")
            elif result is None:
                state.setText("Not checked")
                state.setStyleSheet("color:#8fa398;")
            elif result:
                state.setText("REACHABLE")
                state.setStyleSheet("color:#70dfa2;")
            else:
                state.setText("BLOCKED")
                state.setStyleSheet("color:#ee8b82;")

    def _on_reachability_result(self, discord_ok: bool, youtube_ok: bool) -> None:
        self._set_service_state(discord_ok, youtube_ok)
        self._log(f"Endpoint result: Discord={'OK' if discord_ok else 'FAILED'}, YouTube={'OK' if youtube_ok else 'FAILED'}.")
        if not self._active:
            return
        if discord_ok and youtube_ok:
            self._auto_mode = False
            profile = self._current_script.stem if self._current_script else "selected profile"
            self.header_pill.setText("●  PROTECTED")
            self.status.setText("Подключение успешно! Трусы не порваны!")
            self.hint.setText(f"Working profile: {profile}.")
            self.power.setText("STOP\nPROTECTION")
            self._check_due = time.monotonic() + 60
            return
        if self._auto_mode:
            self.status.setText("Подбираю подходящие трусы …")
            self.hint.setText("This profile did not reach both services. Switching strategy.")
            self._log("Current profile did not pass both checks; stopping it before next profile.")
            self._stop_own_processes()
            self._active = False
            QTimer.singleShot(1000, self._start_next_auto)
            return
        self.header_pill.setText("●  LIMITED")
        self.status.setText("Трусы порваны(")
        self.hint.setText("One or more checks failed. Review the log and try another profile.")
        self.power.setText("STOP\nPROTECTION")
        self._check_due = time.monotonic() + 45

    def stop_engine(self) -> None:
        self._manual_stop = True
        self._auto_mode = False
        self._starting = False
        self._log("Stop requested by user.")
        self._stop_own_processes()
        self._active = False
        self._set_service_state(None, None)
        self._reset_ui("Disconnected", "Dinasty/h has stopped. Windows proxy and DNS settings were not changed.")

    def _stop_own_processes(self) -> None:
        if self._launcher is not None and self._launcher.poll() is None:
            try:
                self._launcher.terminate()
                self._launcher.wait(timeout=1.5)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    self._launcher.kill()
                except OSError:
                    pass
        self._launcher = None
        own, _ = self._find_engine_processes()
        for proc in own:
            try:
                proc.terminate()
                self._log(f"Sent stop to winws process PID {proc.pid}.")
            except (psutil.NoSuchProcess, psutil.AccessDenied) as exc:
                self._log(f"Could not stop PID {proc.pid}: {exc}")
        if own:
            _gone, alive = psutil.wait_procs(own, timeout=2.5)
            for proc in alive:
                try:
                    proc.kill()
                    self._log(f"Force-stopped Dinasty/h winws process PID {proc.pid}.")
                except (psutil.NoSuchProcess, psutil.AccessDenied) as exc:
                    self._log(f"Could not force-stop PID {proc.pid}: {exc}")
            if alive:
                psutil.wait_procs(alive, timeout=1.5)

    def _reset_ui(self, status: str, message: str) -> None:
        self._active = False
        self._starting = False
        self.status.setText("Ready to connect" if status == "Disconnected" else "Трусы порваны(")
        self.header_pill.setText("●  READY")
        self.hint.setText(message)
        self.power.setText("START\nPROTECTION")
        self.power.setEnabled(True)
        self.strategy.setEnabled(True)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._manual_stop = True
        self._auto_mode = False
        self._stop_own_processes()
        if self._check_worker is not None and self._check_worker.isRunning():
            self._check_worker.wait(15000)
        event.accept()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Dinasty/h")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
