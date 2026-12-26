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
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget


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
        self.setFixedSize(460, 610)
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
            QMainWindow, QWidget { background: #080B09; color: #F4F7F5; }
            QLabel#brand { font-size: 32px; font-weight: 700; }
            QLabel#sub { color: #7E8C84; font-size: 10px; letter-spacing: 3px; }
            QLabel#status { color: #DCE7E0; font-size: 13px; font-weight: 700; }
            QLabel#hint { color: #87958C; font-size: 11px; }
            QLabel#checks { color: #A7B2AC; font-size: 12px; }
            QComboBox { background: #101713; color: #E8F0EB; border: 1px solid #29382F; border-radius: 9px; padding: 10px; }
            QComboBox::drop-down { border: 0px; width: 28px; }
            QComboBox QAbstractItemView { background: #101713; color: #E8F0EB; selection-background-color: #18533B; }
            QPushButton#power { background: #123D2D; color: #55E6A5; border: 1px solid #287A56; border-radius: 86px; font-size: 26px; font-weight: 700; }
            QPushButton#power:hover { background: #18533B; }
            QPushButton#power:pressed { background: #0B2B1F; }
            QPushButton#power:disabled { background: #18221C; color: #6C7B72; border-color: #29382F; }
        """)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(38, 34, 38, 26)
        layout.setSpacing(12)

        brand = QLabel("Dinasty/h")
        brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(brand)

        sub = QLabel("DISCORD  ·  YOUTUBE")
        sub.setObjectName("sub")
        sub.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(sub)
        layout.addStretch(1)

        self.power = QPushButton("ON")
        self.power.setObjectName("power")
        self.power.setFixedSize(172, 172)
        self.power.clicked.connect(self.toggle)
        layout.addWidget(self.power, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.status = QLabel("ГОТОВ К ЗАПУСКУ")
        self.status.setObjectName("status")
        self.status.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.status)

        self.hint = QLabel("Нажми ON — приложение подберёт рабочую стратегию DPI.")
        self.hint.setObjectName("hint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

        layout.addSpacing(12)
        strategy_label = QLabel("СТРАТЕГИЯ")
        strategy_label.setObjectName("sub")
        layout.addWidget(strategy_label)

        self.strategy = QComboBox()
        self.strategy.addItem("Автоматически подобрать", "auto")
        self._load_strategies()
        layout.addWidget(self.strategy)

        self.checks = QLabel("Discord: —     YouTube: —")
        self.checks.setObjectName("checks")
        self.checks.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.checks)

        layout.addStretch(1)
        footer = QLabel("WINDOWS 10/11  ·  64-BIT")
        footer.setObjectName("sub")
        footer.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(footer)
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
            self.status.setText("ФАЙЛЫ ДВИЖКА НЕ НАЙДЕНЫ")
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
            self.status.setText("ДВИЖОК АКТИВЕН")
            self.hint.setText("Найден запущенный Dinasty/h DPI engine. Проверяю доступность сайтов…")
            self._check_due = time.monotonic() + 2

    def toggle(self) -> None:
        if self._active or self._starting:
            self.stop_engine()
        else:
            self.start_engine()

    def start_engine(self) -> None:
        if platform.machine().lower() not in {"amd64", "x86_64"}:
            self.status.setText("НЕПОДДЕРЖИВАЕМАЯ АРХИТЕКТУРА")
            self.hint.setText("Эта сборка движка предназначена для 64-битной Windows x64.")
            return

        if not self._engine_executable().is_file():
            self.status.setText("ДВИЖОК НЕ НАЙДЕН")
            self.hint.setText("Переустанови Dinasty/h: отсутствует engine/bin/winws2.exe.")
            return

        own, foreign = self._find_engine_processes()
        if own:
            self._active = True
            self.strategy.setEnabled(False)
            self.power.setText("OFF")
            self.status.setText("ДВИЖОК АКТИВЕН")
            self._check_due = time.monotonic() + 1
            return
        if foreign:
            self.status.setText("ОБНАРУЖЕН ДРУГОЙ DPI ENGINE")
            self.hint.setText("Останови другой Zapret или GoodbyeDPI, затем снова нажми ON.")
            return

        selected = self.strategy.currentData()
        self._manual_stop = False
        self.strategy.setEnabled(False)
        self.power.setText("OFF")

        if selected == "auto":
            scripts = sorted(self.engine_root.glob("general*.bat"), key=lambda p: (p.name.lower() != "general.bat", p.name.lower()))
            if not scripts:
                self._reset_ui("СТРАТЕГИИ НЕ НАЙДЕНЫ", "В установочном пакете отсутствуют профили запуска.")
                return
            self._auto_mode = True
            self._auto_candidates = scripts
            self._auto_index = 0
            self._start_next_auto()
        else:
            script = self.engine_root / str(selected)
            if not script.is_file():
                self._reset_ui("СТРАТЕГИЯ НЕ НАЙДЕНА", "Выбранный профиль отсутствует в папке движка.")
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
        self.status.setText(f"АВТОПОДБОР {self._auto_index}/{len(self._auto_candidates)}")
        self.hint.setText(f"Проверяю профиль: {script.stem}")
        self.checks.setText("Discord: проверка…     YouTube: проверка…")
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
                self._reset_ui("НЕ УДАЛОСЬ ЗАПУСТИТЬ", str(exc))
            return
        self.status.setText("ЗАПУСК ДВИЖКА")
        self.hint.setText("Загружаю WinDivert и запускаю выбранную стратегию…")

    def _monitor_engine(self) -> None:
        own, _foreign = self._find_engine_processes()
        if self._starting:
            if own:
                self._starting = False
                self._active = True
                self.status.setText("ДВИЖОК АКТИВЕН")
                self.hint.setText("Проверяю соединение с Discord и YouTube…")
                self._check_due = time.monotonic() + 5
            elif time.monotonic() > self._startup_deadline:
                self._starting = False
                self._stop_own_processes()
                if self._auto_mode:
                    self._start_next_auto()
                else:
                    self._reset_ui("ДВИЖОК НЕ ЗАПУСТИЛСЯ", "Windows не запустила WinDivert. Проверь права администратора и антивирус.")
            return

        if self._active and not own and (self._check_worker is None or not self._check_worker.isRunning()):
            self._active = False
            if self._auto_mode:
                self._start_next_auto()
            else:
                self._reset_ui("СОЕДИНЕНИЕ ОСТАНОВЛЕНО", "Процесс DPI engine завершился.")

        if self._active and self._check_due and time.monotonic() >= self._check_due:
            if self._check_worker is None or not self._check_worker.isRunning():
                self._run_reachability_check()

    def _run_reachability_check(self) -> None:
        self._check_due = 0
        worker = ReachabilityCheck(self)
        worker.completed.connect(self._on_reachability_result)
        self._check_worker = worker
        worker.start()

    def _on_reachability_result(self, discord_ok: bool, youtube_ok: bool) -> None:
        self.checks.setText(f"Discord: {'✓' if discord_ok else '✕'}     YouTube: {'✓' if youtube_ok else '✕'}")
        if not self._active:
            return
        if discord_ok and youtube_ok:
            self._auto_mode = False
            current = self._current_script.stem if self._current_script else "профиль"
            self.status.setText("DISCORD И YOUTUBE ДОСТУПНЫ")
            self.hint.setText(f"Рабочая стратегия: {current}. Нажми OFF для отключения.")
            self._check_due = time.monotonic() + 60
            return
        if self._auto_mode:
            self.status.setText("ПРОБУЮ СЛЕДУЮЩУЮ СТРАТЕГИЮ")
            self.hint.setText("Текущий профиль не открыл оба сервиса. Переключаюсь…")
            self._stop_own_processes()
            self._active = False
            QTimer.singleShot(1200, self._start_next_auto)
            return
        self.status.setText("ДВИЖОК АКТИВЕН · ЕСТЬ ОГРАНИЧЕНИЯ")
        self.hint.setText("Не все проверки прошли. Попробуй другой профиль или включи Secure DNS в браузере.")
        self._check_due = time.monotonic() + 45

    def stop_engine(self) -> None:
        self._manual_stop = True
        self._auto_mode = False
        self._starting = False
        self._stop_own_processes()
        self._active = False
        self._reset_ui("ОТКЛЮЧЕНО", "Dinasty/h остановлен. Сетевые настройки Windows не изменялись.")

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
