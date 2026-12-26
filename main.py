from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget

from app.psiphon import PsiphonController


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Dinasty/h")
        self.setFixedSize(460, 560)
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #080B09; color: #F4F7F5; }
            QLabel#brand { font-size: 32px; font-weight: 700; }
            QLabel#sub { color: #7E8C84; font-size: 10px; letter-spacing: 3px; }
            QLabel#status { color: #A7B2AC; font-size: 13px; font-weight: 700; }
            QLabel#hint { color: #7E8C84; font-size: 11px; }
            QPushButton#power { background: #123D2D; color: #55E6A5; border: 1px solid #287A56; border-radius: 86px; font-size: 26px; font-weight: 700; }
            QPushButton#power:hover { background: #18533B; }
            QPushButton#power:pressed { background: #0B2B1F; }
        """)

        self.controller = PsiphonController(self)
        self.controller.status_changed.connect(self.on_status_changed)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(40, 42, 40, 28)

        brand = QLabel("Dinasty/h")
        brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(brand)

        sub = QLabel("PRIVATE CONNECTION")
        sub.setObjectName("sub")
        sub.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(sub)

        layout.addStretch(2)
        self.power = QPushButton("ON")
        self.power.setObjectName("power")
        self.power.setFixedSize(172, 172)
        self.power.clicked.connect(self.toggle_connection)
        layout.addWidget(self.power, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.status = QLabel("DISCONNECTED")
        self.status.setObjectName("status")
        self.status.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.status)

        self.hint = QLabel("Use ON to start the configured Psiphon engine.")
        self.hint.setObjectName("hint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

        layout.addStretch(2)
        foot = QLabel("WINDOWS · LOCAL PROXY MODE")
        foot.setObjectName("sub")
        foot.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(foot)
        self.setCentralWidget(root)

    def toggle_connection(self) -> None:
        if self.controller.running:
            self.controller.stop()
        else:
            self.controller.start()

    def on_status_changed(self, status: str, message: str) -> None:
        self.status.setText(status)
        self.hint.setText(message)
        self.power.setText("OFF" if status in {"CONNECTED", "CONNECTING", "DISCONNECTING"} else "ON")

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt override
        if self.controller.running:
            self.controller.stop()
            self.controller.process.waitForFinished(3000)
        event.accept()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Dinasty/h")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
