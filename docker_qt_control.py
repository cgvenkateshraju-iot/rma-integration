import os
import sys
import threading
import time
from typing import List

from PyQt6 import QtCore, QtGui, QtWidgets
import docker
from docker.errors import DockerException


def make_client():
    """
    Create a Docker client. Respects DOCKER_HOST/TLS env if set.
    Fallback paths:
      - Linux rootful: /var/run/docker.sock
      - Windows rootful: npipe:////./pipe/docker_engine
    """
    host = os.getenv("DOCKER_HOST")
    if host:
        return docker.DockerClient(base_url=host)
    # try platform defaults
    if sys.platform.startswith("win"):
        return docker.DockerClient(base_url="npipe:////./pipe/docker_engine")
    return docker.DockerClient(base_url="unix:///var/run/docker.sock")


class DockerCtl(QtWidgets.QMainWindow):
    POLL_MS = 1500

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Docker Control (PyQt)")
        self.resize(520, 260)

        # --- widgets
        central = QtWidgets.QWidget(self)
        self.setCentralWidget(central)
        layout = QtWidgets.QVBoxLayout(central)

        self.infoLabel = QtWidgets.QLabel("Connects to Docker daemon to control containers.")
        self.infoLabel.setStyleSheet("color: #666")
        layout.addWidget(self.infoLabel)

        # container selector row
        row = QtWidgets.QHBoxLayout()
        layout.addLayout(row)

        row.addWidget(QtWidgets.QLabel("Container:"))

        self.combo = QtWidgets.QComboBox()
        self.combo.setMinimumWidth(280)
        row.addWidget(self.combo, 1)

        self.refreshBtn = QtWidgets.QPushButton("↻ Refresh")
        row.addWidget(self.refreshBtn)

        # status
        self.statusLine = QtWidgets.QLabel("Status: —")
        self.statusLine.setStyleSheet("font-weight: 600")
        layout.addWidget(self.statusLine)

        # actions
        btnRow = QtWidgets.QHBoxLayout()
        layout.addLayout(btnRow)

        self.startBtn = QtWidgets.QPushButton("Start")
        self.stopBtn = QtWidgets.QPushButton("Stop")
        self.restartBtn = QtWidgets.QPushButton("Restart")
        btnRow.addWidget(self.startBtn)
        btnRow.addWidget(self.stopBtn)
        btnRow.addWidget(self.restartBtn)

        # footer
        self.msg = QtWidgets.QLabel("")
        self.msg.setStyleSheet("color:#c00")
        layout.addWidget(self.msg)

        # default allowed list
        allowed = os.getenv("ALLOWED_DOCKER_CONTAINERS", "log_server_app_mini")
        self.allowed: List[str] = [x.strip() for x in allowed.split(",") if x.strip()]

        # events
        self.refreshBtn.clicked.connect(self.populate_containers)
        self.combo.currentIndexChanged.connect(self.update_status)
        self.startBtn.clicked.connect(lambda: self.do_action("start"))
        self.stopBtn.clicked.connect(lambda: self.do_action("stop"))
        self.restartBtn.clicked.connect(lambda: self.do_action("restart"))

        # timer to poll status
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.update_status)
        self.timer.start(self.POLL_MS)

        # initial load
        self.populate_containers()

    # ---------- docker helpers ----------
    def _client(self):
        return make_client()

    def _get_container(self, name: str):
        try:
            return self._client().containers.get(name)
        except Exception:
            return None

    def populate_containers(self):
        """Fill combo with allowed containers; if ALLOWED_* empty, show all."""
        self.msg.setText("")
        self.combo.clear()
        try:
            cli = self._client()
            items = []
            if self.allowed:
                # Only show allowed — include also those that are "not found" (greyed)
                existing = {c.name: c for c in cli.containers.list(all=True)}
                for name in self.allowed:
                    items.append(name)
                    if name not in existing:
                        # still show; user might start it via compose
                        pass
            else:
                # show all containers
                items = [c.name for c in cli.containers.list(all=True)]
            if not items:
                self.combo.addItem("— no containers —")
                self.set_buttons_enabled(False)
                self.statusLine.setText("Status: —")
                return
            for name in items:
                self.combo.addItem(name)
            # try to select log_server_app_mini if present
            idx = self.combo.findText("log_server_app_mini")
            if idx != -1:
                self.combo.setCurrentIndex(idx)
            self.update_status()
        except DockerException as e:
            self.msg.setText(f"Cannot connect to Docker: {e.explanation if hasattr(e,'explanation') else e}")
            self.set_buttons_enabled(False)
            self.statusLine.setText("Status: docker unavailable")

    def set_buttons_enabled(self, enabled: bool):
        self.startBtn.setEnabled(enabled)
        self.stopBtn.setEnabled(enabled)
        self.restartBtn.setEnabled(enabled)

    def update_status(self):
        name = self.combo.currentText().strip()
        if not name or name.startswith("—"):
            self.set_buttons_enabled(False)
            self.statusLine.setText("Status: —")
            return
        c = self._get_container(name)
        if c is None:
            self.statusLine.setText("Status: not_found")
            # allow only Start
            self.startBtn.setEnabled(True)
            self.stopBtn.setEnabled(False)
            self.restartBtn.setEnabled(False)
            return
        status = (c.status or "").lower()
        self.statusLine.setText(f"Status: {status}")
        if status in ("running",):
            self.startBtn.setEnabled(False)
            self.stopBtn.setEnabled(True)
            self.restartBtn.setEnabled(True)
        elif status in ("exited", "created", "dead"):
            self.startBtn.setEnabled(True)
            self.stopBtn.setEnabled(False)
            self.restartBtn.setEnabled(False)
        else:
            # unknown/transitional
            self.set_buttons_enabled(False)

    def do_action(self, action: str):
        name = self.combo.currentText().strip()
        if not name or name.startswith("—"):
            return
        if self.allowed and name not in self.allowed:
            self.msg.setText("This container is not in ALLOWED_DOCKER_CONTAINERS.")
            return

        self.msg.setText("")
        self.set_buttons_enabled(False)

        def worker():
            try:
                cli = self._client()
                c = None
                try:
                    c = cli.containers.get(name)
                except Exception:
                    c = None
                if action == "start":
                    if c is None:
                        # If the container doesn't exist, we cannot create it here;
                        # user should use `docker compose up -d` separately.
                        raise RuntimeError("Container not found. Start it with docker compose first.")
                    c.start()
                elif action == "stop":
                    if c is None:
                        return
                    # graceful stop (compose has stop_signal SIGINT/60s)
                    c.stop(timeout=30)
                elif action == "restart":
                    if c is None:
                        raise RuntimeError("Container not found.")
                    c.restart(timeout=30)
                else:
                    raise RuntimeError("Unknown action")
            except Exception as e:
                QtCore.QMetaObject.invokeMethod(
                    self, "show_error",
                    QtCore.Qt.ConnectionType.QueuedConnection,
                    QtCore.Q_ARG(str, f"{action} failed: {e}")
                )
            finally:
                # small delay for state to settle, then refresh UI
                time.sleep(1.0)
                QtCore.QMetaObject.invokeMethod(
                    self, "update_status",
                    QtCore.Qt.ConnectionType.QueuedConnection
                )

        threading.Thread(target=worker, daemon=True).start()

    @QtCore.pyqtSlot(str)
    def show_error(self, text: str):
        self.msg.setText(text)


def main():
    # Optional: allow overriding allowed list at runtime
    # Example: ALLOWED_DOCKER_CONTAINERS=log_server_app_mini,other_one python docker_qt_control.py
    app = QtWidgets.QApplication(sys.argv)
    w = DockerCtl()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
