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
from PySide6.QtGui import QFont, QPixmap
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

        self.setWindowTitle("Dinasty-h 3.2.2")
        self.setMinimumSize(1180, 760)
        self.resize(1440, 900)
        self.setFont(QFont("Segoe UI", 10))
        self.setStyleSheet("""
            QMainWindow, QWidget { background:#050907; color:#edf5ef; font-family:'Segoe UI'; }
            QFrame#panel { background:rgba(5,12,8,238); border:1px solid #244832; border-radius:20px; }
            QLabel#brand { font-size:27px; font-weight:850; color:#f4fff7; }
            QLabel#tagline { color:#62e58c; font-size:12px; }
            QLabel#section { color:#a5b8aa; font-size:12px; font-weight:800; letter-spacing:1px; }
            QLabel#muted { color:#9aa99e; font-size:12px; }
            QLabel#state { color:#f5fff7; font-size:20px; font-weight:800; }
            QLabel#service { color:#e7f2e9; font-size:13px; font-weight:700; }
            QLabel#pill { background:#10251a; color:#69ed91; border:1px solid #36794d; border-radius:12px; padding:8px 13px; font-size:11px; font-weight:800; }
            QPushButton#power { background:qradialgradient(cx:.5,cy:.45,r:.75,stop:0 #123a21,stop:.72 #07140c,stop:1 #030806); color:#f4fff7; border:4px solid #65ef8d; border-radius:190px; font-size:25px; font-weight:900; padding:22px; }
            QPushButton#power:hover { border-color:#a1ffb7; background:qradialgradient(cx:.5,cy:.45,r:.75,stop:0 #1b512c,stop:.72 #091b10,stop:1 #030806); }
            QPushButton#power:pressed { background:#0b2113; }
            QPushButton#power:disabled { color:#7e9184; border-color:#385642; }
            QPushButton#mode { text-align:left; background:#080f0b; color:#edf5ef; border:1px solid #203328; border-radius:15px; padding:15px 16px; font-size:14px; font-weight:700; min-height:62px; }
            QPushButton#mode:hover { border-color:#4eaa68; }
            QPushButton#mode:checked { background:#0b1b10; border:2px solid #61ed83; color:#fff; }
            QPushButton#social { background:#0b120e; color:#f1f8f2; border:1px solid #263b2d; border-radius:14px; padding:13px; font-size:16px; font-weight:800; }
            QPushButton#social:hover { border-color:#65df88; }
            QPushButton#clear { background:transparent; color:#c2d0c6; border:0; padding:7px; }
            QComboBox { background:#09130c; color:#edf5ef; border:1px solid #3b6546; border-radius:9px; padding:9px; min-height:22px; }
            QComboBox QAbstractItemView { background:#0b160f; color:#edf5ef; selection-background-color:#1d6034; }
            QPlainTextEdit { background:rgba(2,7,4,235); color:#b8c8bc; border:1px solid #284532; border-radius:13px; padding:12px; font-family:Consolas; font-size:12px; }
        """)

        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(24, 18, 24, 18)
        outer.setSpacing(13)

        header = QHBoxLayout()
        logo = QLabel("⬡✓")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(54, 54)
        logo.setStyleSheet("color:#66ef8d;border:3px solid #58db7e;border-radius:17px;font-size:26px;font-weight:900;")
        header.addWidget(logo)
        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        brand = QLabel("Dinasty-h")
        brand.setObjectName("brand")
        brand_col.addWidget(brand)
        tagline = QLabel("Protect your vibe.")
        tagline.setObjectName("tagline")
        brand_col.addWidget(tagline)
        header.addLayout(brand_col)
        header.addStretch(1)
        self.header_pill = QLabel("●  READY")
        self.header_pill.setObjectName("pill")
        header.addWidget(self.header_pill)
        outer.addLayout(header)

        content = QHBoxLayout()
        content.setSpacing(18)

        left = QVBoxLayout()
        left.setSpacing(12)
        photo_panel = QFrame()
        photo_panel.setObjectName("panel")
        photo_layout = QVBoxLayout(photo_panel)
        photo_layout.setContentsMargins(5,5,5,5)
        self.photo_art = QLabel()
        self.photo_art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo_art.setMinimumSize(300,190)
        self.photo_art.setMaximumHeight(205)
        portrait = QPixmap(str(self.root / "assets" / "portrait.jpg"))
        if not portrait.isNull():
            self.photo_art.setPixmap(portrait.scaled(330,205,Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation))
        else:
            self.photo_art.setText("DINASTY-H")
        self.photo_art.setStyleSheet("border-radius:15px;background:#101812;")
        photo_layout.addWidget(self.photo_art)
        left.addWidget(photo_panel)

        network = QFrame()
        network.setObjectName("panel")
        nc = QVBoxLayout(network)
        nc.setContentsMargins(18,15,18,15)
        nc.setSpacing(10)
        nt = QLabel("〰  PROTECTION STATUS")
        nt.setObjectName("section")
        nc.addWidget(nt)
        self.status = QLabel("Not Connected")
        self.status.setObjectName("state")
        self.status.setWordWrap(True)
        nc.addWidget(self.status)
        self.hint = QLabel("Your account is unprotected.")
        self.hint.setObjectName("muted")
        self.hint.setWordWrap(True)
        nc.addWidget(self.hint)
        left.addWidget(network)

        meme_panel = QFrame()
        meme_panel.setObjectName("panel")
        ml = QVBoxLayout(meme_panel)
        ml.setContentsMargins(5,5,5,5)
        self.meme_art = QLabel()
        self.meme_art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.meme_art.setMinimumSize(300,190)
        self.meme_art.setMaximumHeight(205)
        meme = QPixmap(str(self.root / "assets" / "nah_id_feed.jpg"))
        if not meme.isNull():
            self.meme_art.setPixmap(meme.scaled(330,205,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        self.meme_art.setStyleSheet("border-radius:15px;background:#101812;")
        ml.addWidget(self.meme_art)
        left.addWidget(meme_panel,1)
        content.addLayout(left, 31)

        center = QVBoxLayout()
        center.setSpacing(12)
        center.addStretch(1)
        self.power = QPushButton("⬡\nSTART\nPROTECTION")
        self.power.setObjectName("power")
        self.power.setFixedSize(370,370)
        self.power.setCursor(Qt.CursorShape.PointingHandCursor)
        self.power.clicked.connect(self.toggle)
        center.addWidget(self.power,0,Qt.AlignmentFlag.AlignHCenter)
        self.center_status = QLabel("DPI PROTECTION  ·  NO VPN")
        self.center_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.center_status.setStyleSheet("color:#69e98e;font-size:12px;font-weight:800;letter-spacing:1px;")
        center.addWidget(self.center_status)
        center.addStretch(1)
        content.addLayout(center, 40)

        right = QVBoxLayout()
        right.setSpacing(12)
        strategy_card = QFrame()
        strategy_card.setObjectName("panel")
        sc = QVBoxLayout(strategy_card)
        sc.setContentsMargins(18,18,18,18)
        sc.setSpacing(10)
        st = QLabel("☷  STRATEGY SELECTION")
        st.setObjectName("section")
        sc.addWidget(st)
        self.strategy = QComboBox()
        self.strategy.addItem("Automatic selection · recommended", "auto")
        self._load_strategies()
        self.strategy.hide()
        self.mode_buttons = {}
        for key, title, detail in (
            ("stealth","⚡   Stealth Mode","Maximum discretion  ·  RECOMMENDED"),
            ("aggressive","⬡   Aggressive Mode","Stronger protection"),
            ("balanced","◇   Balanced Mode","Optimal balance"),
            ("custom","⚙   Custom Strategy","Configure manually"),
        ):
            btn = QPushButton(title + "\\n" + detail)
            btn.setObjectName("mode")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked=False, mode=key: self._select_visual_strategy(mode))
            self.mode_buttons[key] = btn
            sc.addWidget(btn)
        sc.addWidget(self.strategy)
        note = QLabel("Choose how Dinasty-h tests DPI profiles.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        sc.addWidget(note)
        right.addWidget(strategy_card,1)

        socials = QHBoxLayout()
        discord = QPushButton("◉  Discord")
        discord.setObjectName("social")
        youtube = QPushButton("▶  YouTube")
        youtube.setObjectName("social")
        self.discord_state = QLabel("●  Not checked")
        self.youtube_state = QLabel("●  Not checked")
        self.discord_state.setStyleSheet("color:#9aa99e;font-size:11px;")
        self.youtube_state.setStyleSheet("color:#9aa99e;font-size:11px;")
        discord.clicked.connect(lambda: __import__("webbrowser").open("https://discord.com"))
        youtube.clicked.connect(lambda: __import__("webbrowser").open("https://youtube.com"))
        socials.addWidget(discord)
        socials.addWidget(youtube)
        right.addLayout(socials)
        service_states = QHBoxLayout()
        service_states.addWidget(self.discord_state)
        service_states.addStretch(1)
        service_states.addWidget(self.youtube_state)
        right.addLayout(service_states)
        connected_row = QHBoxLayout()
        connected_row.addStretch(1)
        self.connection_label = QLabel("●  Connected")
        self.connection_label.setStyleSheet("color:#65e98b;font-size:14px;font-weight:700;")
        connected_row.addWidget(self.connection_label)
        connected_row.addStretch(1)
        right.addLayout(connected_row)
        self._select_visual_strategy("stealth")
        content.addLayout(right, 32)
        outer.addLayout(content,1)

        logs_panel = QFrame()
        logs_panel.setObjectName("panel")
        logs_layout = QVBoxLayout(logs_panel)
        logs_layout.setContentsMargins(15,10,15,12)
        log_header = QHBoxLayout()
        log_title = QLabel("▤  LOGS")
        log_title.setObjectName("section")
        log_header.addWidget(log_title)
        log_header.addStretch(1)
        clear_logs = QPushButton("♜  Clear Logs")
        clear_logs.setObjectName("clear")
        clear_logs.clicked.connect(self._clear_logs)
        log_header.addWidget(clear_logs)
        logs_layout.addLayout(log_header)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(120)
        self.log_view.setFixedHeight(112)
        self.log_view.setPlaceholderText("Initializing protection module…")
        logs_layout.addWidget(self.log_view)
        outer.addWidget(logs_panel)

        foot = QLabel("DINASTY-H 3.2.2   ·   DPI BYPASS   ·   NO SYSTEM PROXY CHANGES")
        foot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        foot.setStyleSheet("color:#66776b;font-size:10px;font-weight:700;letter-spacing:1px;")
        outer.addWidget(foot)
        self.setCentralWidget(page)

        self.monitor = QTimer(self)
        self.monitor.timeout.connect(self._monitor_engine)
        self.monitor.start(500)
        self._log("Application started.")
        self._log(f"Install directory: {self.root}")
        self._restore_existing_engine()


    def _select_visual_strategy(self, mode: str) -> None:
        for key, button in self.mode_buttons.items():
            button.setChecked(key == mode)
        if mode == "stealth":
            self.strategy.setCurrentIndex(0)
            self.strategy.hide()
        elif mode == "aggressive":
            self.strategy.setCurrentIndex(1 if self.strategy.count() > 1 else 0)
            self.strategy.hide()
        elif mode == "balanced":
            self.strategy.setCurrentIndex(2 if self.strategy.count() > 2 else (1 if self.strategy.count() > 1 else 0))
            self.strategy.hide()
        else:
            if self.strategy.currentIndex() == 0 and self.strategy.count() > 1:
                self.strategy.setCurrentIndex(1)
            self.strategy.show()

    def _clear_logs(self) -> None:
        self.log_view.clear()
        try:
            self.log_path.write_text("", encoding="utf-8")
        except OSError as exc:
            self._log(f"Could not clear log file: {exc}")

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
            self.connection_label.setText("●  Checking…")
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
            self.connection_label.setText("●  Connected")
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
        self.connection_label.setText("●  Limited")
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
        self.status.setText("Not Connected" if status == "Disconnected" else "Трусы порваны(")
        self.header_pill.setText("●  READY")
        self.connection_label.setText("●  Not connected")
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
