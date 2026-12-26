from __future__ import annotations

import os
import platform
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psutil
from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtWidgets import QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget


def application_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


class ReachabilityCheck(QThread):
    completed = Signal(bool, bool)

    def run(self) -> None:
        with ThreadPoolExecutor(max_workers=2) as pool:
            discord = pool.submit(self._probe, "https://discord.com/api/v9/gateway")
            youtube = pool.submit(self._probe, "https://www.youtube.com/generate_204")
            try:
                discord_ok = discord.result(timeout=8)
            except Exception:
                discord_ok = False
            try:
                youtube_ok = youtube.result(timeout=8)
            except Exception:
                youtube_ok = False
        self.completed.emit(discord_ok, youtube_ok)

    @staticmethod
    def _probe(url: str) -> bool:
        request = urllib.request.Request(url, headers={"User-Agent": "Dinasty-h/0.1 network-check"})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=6) as response:
                return 200 <= response.status < 400
        except (OSError, urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
            return False


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Dinasty/h")
        self.setMinimumSize(900, 680)
        self.resize(960, 720)
        self.root = application_root()
        self.engine_root = self.root / "engine"
        self._active = False
        self._starting = False
        self._auto_mode = False
        self._auto_candidates: list[Path] = []
        self._auto_index = 0
        self._current_script: Path | None = None
        self._startup_deadline = 0.0
        self._check_due = 0.0
        self._check_worker: ReachabilityCheck | None = None
        self._manual_stop = False
        self._launcher: subprocess.Popen | None = None
        self.setStyleSheet("""
            QMainWindow, QWidget { background:#080D0A; color:#F3F7F4; font-family:'Segoe UI'; }
            QFrame#panel { background:#101914; border:1px solid #22352A; border-radius:18px; }
            QLabel#brand { color:#F4F8F5; font-size:27px; font-weight:800; }
            QLabel#brandMark { background:#153D2B; color:#63E6A7; border:1px solid #286747; border-radius:11px; font-size:19px; font-weight:900; }
            QLabel#eyebrow { color:#779084; font-size:10px; font-weight:800; letter-spacing:2px; }
            QLabel#muted { color:#8C9C92; font-size:12px; }
            QLabel#mainStatus { color:#EAF4ED; font-size:16px; font-weight:800; }
            QLabel#serviceName { color:#E9F1EB; font-size:14px; font-weight:700; }
            QLabel#value { color:#DCE9E0; font-size:12px; font-weight:700; }
            QLabel#pill { background:#10291D; color:#62DFA0; border:1px solid #24583D; border-radius:10px; padding:7px 12px; font-size:10px; font-weight:800; }
            QLabel#dot { background:#26382D; border-radius:5px; min-width:10px; max-width:10px; min-height:10px; max-height:10px; }
            QComboBox { background:#0A120D; color:#E8F0EA; border:1px solid #2B4033; border-radius:10px; padding:12px 14px; min-height:22px; font-size:13px; }
            QComboBox:hover { border-color:#3D7657; }
            QComboBox:disabled { color:#748278; }
            QComboBox::drop-down { border:0; width:30px; }
            QComboBox QAbstractItemView { background:#101914; color:#E8F0EA; selection-background-color:#1B563A; border:1px solid #2B4033; }
            QPushButton#power { background:#123D2B; color:#65E7A8; border:2px solid #2D8057; border-radius:82px; font-size:25px; font-weight:900; }
            QPushButton#power:hover { background:#185238; border-color:#4CB77C; }
            QPushButton#power:pressed { background:#0B2A1D; }
            QPushButton#power:disabled { background:#17231B; color:#738278; border-color:#2A3A30; }
        """)
        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(34, 26, 34, 24)
        outer.setSpacing(18)
        header = QHBoxLayout()
        mark = QLabel("D")
        mark.setObjectName("brandMark")
        mark.setFixedSize(44, 44)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(mark)
        brand_col = QVBoxLayout()
        brand_col.setSpacing(1)
        brand = QLabel("Dinasty/h")
        brand.setObjectName("brand")
        brand_col.addWidget(brand)
        tagline = QLabel("CONNECTION CONTROL CENTER")
        tagline.setObjectName("eyebrow")
        brand_col.addWidget(tagline)
        header.addLayout(brand_col)
        header.addStretch(1)
        self.header_pill = QLabel("●  READY")
        self.header_pill.setObjectName("pill")
        header.addWidget(self.header_pill)
        outer.addLayout(header)
        body = QHBoxLayout()
        body.setSpacing(18)
        left = QVBoxLayout()
        left.setSpacing(16)
        control = QFrame()
        control.setObjectName("panel")
        c = QVBoxLayout(control)
        c.setContentsMargins(26, 24, 26, 24)
        c.setSpacing(12)
        kicker = QLabel("CONNECTION CONTROL")
        kicker.setObjectName("eyebrow")
        c.addWidget(kicker)
        self.power = QPushButton("ON")
        self.power.setObjectName("power")
        self.power.setFixedSize(164, 164)
        self.power.clicked.connect(self.toggle)
        c.addWidget(self.power, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.status = QLabel("READY TO CONNECT")
        self.status.setObjectName("mainStatus")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c.addWidget(self.status)
        self.hint = QLabel("Press ON to find the best DPI strategy for your network.")
        self.hint.setObjectName("muted")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setWordWrap(True)
        c.addWidget(self.hint)
        left.addWidget(control, 3)
        strategy_card = QFrame()
        strategy_card.setObjectName("panel")
        sc = QVBoxLayout(strategy_card)
        sc.setContentsMargins(20, 18, 20, 20)
        sc.setSpacing(10)
        strategy_title = QLabel("STRATEGY")
        strategy_title.setObjectName("eyebrow")
        sc.addWidget(strategy_title)
        self.strategy = QComboBox()
        self.strategy.addItem("Automatic selection", "auto")
        self._load_strategies()
        sc.addWidget(self.strategy)
        strategy_note = QLabel("Auto tests available profiles and selects the first that reaches both services.")
        strategy_note.setObjectName("muted")
        strategy_note.setWordWrap(True)
        sc.addWidget(strategy_note)
        left.addWidget(strategy_card, 1)
        body.addLayout(left, 11)
        right = QVBoxLayout()
        right.setSpacing(16)
        network = QFrame()
        network.setObjectName("panel")
        nc = QVBoxLayout(network)
        nc.setContentsMargins(22, 22, 22, 22)
        nc.setSpacing(17)
        network_title = QLabel("NETWORK STATUS")
        network_title.setObjectName("eyebrow")
        nc.addWidget(network_title)
        self.discord_state = QLabel("NOT CHECKED")
        self.youtube_state = QLabel("NOT CHECKED")
        self.discord_dot = QLabel()
        self.youtube_dot = QLabel()
        for dot in (self.discord_dot, self.youtube_dot):
            dot.setObjectName("dot")
        for name, detail, dot, state in (("Discord", "API gateway", self.discord_dot, self.discord_state), ("YouTube", "Video delivery", self.youtube_dot, self.youtube_state)):
            row = QHBoxLayout()
            icon = QLabel("D" if name == "Discord" else "▶")
            icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon.setFixedSize(38, 38)
            icon.setStyleSheet("background:#17251C; color:#71DDA4; border:1px solid #294434; border-radius:10px; font-weight:900;")
            row.addWidget(icon)
            info = QVBoxLayout()
            info.setSpacing(2)
            title = QLabel(name)
            title.setObjectName("serviceName")
            sub = QLabel(detail)
            sub.setObjectName("muted")
            info.addWidget(title)
            info.addWidget(sub)
            row.addLayout(info)
            row.addStretch(1)
            state.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(state)
            row.addWidget(dot)
            nc.addLayout(row)
        self.checks = QLabel("Checks run after the engine starts.")
        self.checks.setObjectName("muted")
        self.checks.setWordWrap(True)
        nc.addWidget(self.checks)
        right.addWidget(network, 2)
        engine = QFrame()
        engine.setObjectName("panel")
        ec = QVBoxLayout(engine)
        ec.setContentsMargins(22, 20, 22, 20)
        ec.setSpacing(13)
        engine_title = QLabel("ENGINE INFORMATION")
        engine_title.setObjectName("eyebrow")
        ec.addWidget(engine_title)
        for label, value in (("DPI ENGINE", "Zapret2 / WinDivert"), ("PLATFORM", "Windows 10/11 · x64"), ("MODE", "Local traffic filtering")):
            line = QHBoxLayout()
            lab = QLabel(label)
            lab.setObjectName("muted")
            val = QLabel(value)
            val.setObjectName("value")
            line.addWidget(lab)
            line.addStretch(1)
            line.addWidget(val)
            ec.addLayout(line)
        right.addWidget(engine, 1)
        body.addLayout(right, 9)
        outer.addLayout(body, 1)
        footer = QHBoxLayout()
        foot_left = QLabel("DINASTY/H  ·  DPI BYPASS")
        foot_left.setObjectName("eyebrow")
        footer.addWidget(foot_left)
        footer.addStretch(1)
        foot_right = QLabel("NO VPN  ·  NO SYSTEM PROXY CHANGES")
        foot_right.setObjectName("eyebrow")
        footer.addWidget(foot_right)
        outer.addLayout(footer)
        self.setCentralWidget(root)

        self.monitor = QTimer(self)
        self.monitor.timeout.connect(self._monitor_engine)
        self.monitor.start(800)
        self._restore_existing_engine()

    def _load_strategies(self) -> None:
        scripts = sorted(self.engine_root.glob("general*.bat"), key=lambda p: (p.name.lower() != "general.bat", p.name.lower()))
        for script in scripts:
            self.strategy.addItem(script.stem, script.name)
        if not scripts:
            self.status.setText("ENGINE FILES NOT FOUND")
            self.hint.setText("Установочный пакет повреждён: отсутствуют файлы DPI engine.")

    @staticmethod
    def _normal_path(value: str | None) -> str:
        return os.path.normcase(os.path.abspath(value)) if value else ""

    def _engine_executable(self) -> Path:
        return self.engine_root / "bin" / "winws2.exe"

    def _find_engine_processes(self) -> tuple[list[psutil.Process], list[psutil.Process]]:
        own: list[psutil.Process] = []
        foreign: list[psutil.Process] = []
        expected = self._normal_path(str(self._engine_executable()))
        for proc in psutil.process_iter(["name", "exe"]):
            try:
                name = (proc.info.get("name") or "").lower()
                if name not in {"winws2.exe", "winws.exe"}:
                    continue
                exe = self._normal_path(proc.info.get("exe"))
                if name == "winws2.exe" and exe == expected:
                    own.append(proc)
                else:
                    foreign.append(proc)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return own, foreign

    def _restore_existing_engine(self) -> None:
        own, _foreign = self._find_engine_processes()
        if own:
            self._active = True
            self.strategy.setEnabled(False)
            self.power.setText("OFF")
            self.header_pill.setText("●  ACTIVE")
            self.status.setText("ENGINE ACTIVE")
            self.hint.setText("Найден запущенный Dinasty/h DPI engine. Проверяю доступность сайтов…")
            self._check_due = time.monotonic() + 2

    def toggle(self) -> None:
        if self._active or self._starting:
            self.stop_engine()
        else:
            self.start_engine()

    def start_engine(self) -> None:
        if platform.machine().lower() not in {"amd64", "x86_64"}:
            self.status.setText("UNSUPPORTED ARCHITECTURE")
            self.hint.setText("Эта сборка движка предназначена для 64-битной Windows x64.")
            return

        if not self._engine_executable().is_file():
            self.status.setText("ENGINE NOT FOUND")
            self.hint.setText("Переустанови Dinasty/h: отсутствует engine/bin/winws2.exe.")
            return

        own, foreign = self._find_engine_processes()
        if own:
            self._active = True
            self.strategy.setEnabled(False)
            self.power.setText("OFF")
            self.status.setText("ENGINE ACTIVE")
            self._check_due = time.monotonic() + 1
            return
        if foreign:
            self.status.setText("ANOTHER DPI ENGINE DETECTED")
            self.hint.setText("Останови другой Zapret или GoodbyeDPI, затем снова нажми ON.")
            return

        selected = self.strategy.currentData()
        self._manual_stop = False
        self.strategy.setEnabled(False)
        self.power.setText("OFF")
        self.header_pill.setText("●  STARTING")

        if selected == "auto":
            scripts = sorted(self.engine_root.glob("general*.bat"), key=lambda p: (p.name.lower() != "general.bat", p.name.lower()))
            if not scripts:
                self._reset_ui("NO STRATEGIES FOUND", "В установочном пакете отсутствуют профили запуска.")
                return
            self._auto_mode = True
            self._auto_candidates = scripts
            self._auto_index = 0
            self._start_next_auto()
        else:
            script = self.engine_root / str(selected)
            if not script.is_file():
                self._reset_ui("STRATEGY NOT FOUND", "Выбранный профиль отсутствует в папке движка.")
                return
            self._auto_mode = False
            self._launch_strategy(script)

    def _start_next_auto(self) -> None:
        if self._manual_stop:
            return
        if self._auto_index >= len(self._auto_candidates):
            self._auto_mode = False
            self._reset_ui("ПРОФИЛЬ НЕ НАЙДЕН", "Автоподбор завершён. Проверь Secure DNS в браузере или попробуй другую сеть.")
            return
        script = self._auto_candidates[self._auto_index]
        self._auto_index += 1
        self.status.setText(f"AUTO SELECT {self._auto_index}/{len(self._auto_candidates)}")
        self.hint.setText(f"Проверяю профиль: {script.stem}")
        self._set_service_state(None, None, "CHECKING…")
        self._launch_strategy(script)

    def _launch_strategy(self, script: Path) -> None:
        self._current_script = script
        self._starting = True
        self._active = False
        self._startup_deadline = time.monotonic() + 18
        self._check_due = 0
        try:
            command = os.environ.get("COMSPEC", "cmd.exe")
            self._launcher = subprocess.Popen(
                [command, "/d", "/c", f'call "{script.name}"'],
                cwd=str(self.engine_root),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                close_fds=True,
            )
        except OSError as exc:
            self._starting = False
            if self._auto_mode:
                self._start_next_auto()
            else:
                self._reset_ui("LAUNCH FAILED", str(exc))
            return
        self.status.setText("STARTING ENGINE")
        self.hint.setText("Загружаю WinDivert и запускаю выбранную стратегию…")

    def _monitor_engine(self) -> None:
        own, _foreign = self._find_engine_processes()
        if self._starting:
            if own:
                self._starting = False
                self._active = True
                self.header_pill.setText("●  ACTIVE")
                self.status.setText("ENGINE ACTIVE")
                self.hint.setText("Проверяю соединение с Discord и YouTube…")
                self._check_due = time.monotonic() + 5
            elif time.monotonic() > self._startup_deadline:
                self._starting = False
                self._stop_own_processes()
                if self._auto_mode:
                    self._start_next_auto()
                else:
                    self._reset_ui("ENGINE FAILED TO START", "Windows не запустила WinDivert. Проверь права администратора и антивирус.")
            return

        if self._active and not own and (self._check_worker is None or not self._check_worker.isRunning()):
            self._active = False
            if self._auto_mode:
                self._start_next_auto()
            else:
                self._reset_ui("CONNECTION STOPPED", "Процесс DPI engine завершился.")

        if self._active and self._check_due and time.monotonic() >= self._check_due:
            if self._check_worker is None or not self._check_worker.isRunning():
                self._run_reachability_check()

    def _run_reachability_check(self) -> None:
        self._check_due = 0
        worker = ReachabilityCheck(self)
        worker.completed.connect(self._on_reachability_result)
        self._check_worker = worker
        worker.start()

    def _set_service_state(self, discord_ok: bool | None, youtube_ok: bool | None, note: str | None = None) -> None:
        for state, dot, result in ((self.discord_state, self.discord_dot, discord_ok), (self.youtube_state, self.youtube_dot, youtube_ok)):
            if note:
                state.setText(note)
                state.setStyleSheet("color:#D8B66A;")
                dot.setStyleSheet("background:#C69B43;")
            elif result is None:
                state.setText("NOT CHECKED")
                state.setStyleSheet("color:#8C9C92;")
                dot.setStyleSheet("background:#26382D;")
            elif result:
                state.setText("CONNECTED")
                state.setStyleSheet("color:#62DFA0;")
                dot.setStyleSheet("background:#52D58F;")
            else:
                state.setText("UNREACHABLE")
                state.setStyleSheet("color:#F08A80;")
                dot.setStyleSheet("background:#D76A60;")
        self.checks.setText("Live endpoint checks · refreshed automatically while connected")

    def _on_reachability_result(self, discord_ok: bool, youtube_ok: bool) -> None:
        self._set_service_state(discord_ok, youtube_ok)
        if not self._active:
            return
        if discord_ok and youtube_ok:
            self._auto_mode = False
            current = self._current_script.stem if self._current_script else "профиль"
            self.header_pill.setText("●  PROTECTED")
            self.status.setText("BOTH SERVICES REACHABLE")
            self.hint.setText(f"Рабочая стратегия: {current}. Нажми OFF для отключения.")
            self._check_due = time.monotonic() + 60
            return
        if self._auto_mode:
            self.status.setText("TRYING NEXT STRATEGY")
            self.hint.setText("Текущий профиль не открыл оба сервиса. Переключаюсь…")
            self._stop_own_processes()
            self._active = False
            QTimer.singleShot(1200, self._start_next_auto)
            return
        self.header_pill.setText("●  LIMITED")
        self.status.setText("ENGINE ACTIVE · LIMITED ACCESS")
        self.hint.setText("Не все проверки прошли. Попробуй другой профиль или включи Secure DNS в браузере.")
        self._check_due = time.monotonic() + 45

    def stop_engine(self) -> None:
        self._manual_stop = True
        self._auto_mode = False
        self._starting = False
        self._stop_own_processes()
        self._active = False
        self._set_service_state(None, None)
        self._reset_ui("DISCONNECTED", "Dinasty/h stopped. Windows network settings were not changed.")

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
        own, _foreign = self._find_engine_processes()
        for proc in own:
            try:
                proc.terminate()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        if own:
            _gone, alive = psutil.wait_procs(own, timeout=2.5)
            for proc in alive:
                try:
                    proc.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            if alive:
                psutil.wait_procs(alive, timeout=1.5)

    def _reset_ui(self, status: str, message: str) -> None:
        self._active = False
        self._starting = False
        self.status.setText(status)
        self.header_pill.setText("●  READY")
        self.hint.setText(message)
        self.power.setText("ON")
        self.strategy.setEnabled(True)

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt override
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
