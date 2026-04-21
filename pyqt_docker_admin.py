import threading
ARP_SCAN_LOCK = threading.Lock()

#!/usr/bin/env python3
import os, sys, time, subprocess, traceback, shutil, stat, re, signal, json
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QPushButton, QLabel,
    QTextEdit, QHBoxLayout, QFileDialog, QLineEdit, QInputDialog, QMessageBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
import docker
from docker.errors import NotFound, APIError
from PyQt6.QtCore import QFileSystemWatcher
from workflow_view import WorkflowView
# from countdown_timer import CountdownTimer
from ghost_mode_dialog import GhostModeDialog
from pi_ssid_manager import PiSSIDManager
import concurrent.futures
from PyQt6.QtCore import QProcess
import concurrent.futures, subprocess, os






# ---- Config (override via env if needed) -------------------------
CONTAINER_NAME   = os.environ.get("TARGET_CONTAINER", "log_server_app_mini")
SERVICE_NAME     = os.environ.get("SERVICE_NAME", "logserver")  # service in docker-compose.yml
COMPOSE_DIR      = os.environ.get("COMPOSE_DIR", os.getcwd())
COMPOSE_BIN      = os.environ.get("COMPOSE_BIN", "docker compose")  # or "docker-compose"
DOCKER_SOCK      = os.environ.get("DOCKER_SOCK", "/var/run/docker.sock")
DOCKER_BASE      = f"unix://{DOCKER_SOCK}"

# Use centralized Target folder instead of /media
USB_ROOT_DIR     = os.environ.get(
    "USB_ROOT_DIR",
    str(Path.home() / "Desktop/Project/RMA-TEST-REPORT-AUTOMATION/Target")
)
LOCAL_REPORTS_DIR= os.environ.get(
    "LOCAL_REPORTS_DIR",
    os.path.join(COMPOSE_DIR, "local_json")
)

# Path to pis.json inside hot_transfer/
PROJECT_DIR      = Path(__file__).resolve().parent
HOT_TRANSFER_DIR = PROJECT_DIR / "hot_transfer"
PIS_JSON         = HOT_TRANSFER_DIR / "pis.json"

# Hide compose/docker logs in UI (default: hidden). SHOW_DOCKER_LOGS=1 to enable.
SHOW_DOCKER_LOGS = str(os.environ.get("SHOW_DOCKER_LOGS", "0")).lower() not in ("0","false","no","off","")
COMPOSE_LOG_FILE = os.path.join(COMPOSE_DIR, "pyqt_docker_admin.compose.log")

# -----------------------------------------------------------------

def list_target_logs():
    """Return list of valid log folders under Target directory."""
    logs = []
    if os.path.isdir(USB_ROOT_DIR):
        for name in os.listdir(USB_ROOT_DIR):
            full_path = os.path.join(USB_ROOT_DIR, name)
            if os.path.isdir(full_path) and _is_valid_zip_folder(name):
                logs.append(name)
    return sorted(logs)




# def update_target_logs(self):
#     """Live update Target folder logs in QTextEdit."""
#     try:
#         logs = list_target_logs()
#         self.log.append("\n📡 Target folder updated:")
#         if logs:
#             self.log.append(f"📂 Found {len(logs)} log folder(s): {', '.join(logs)}")
#         else:
#             self.log.append("📂 No log folders found in Target/.")
#     except Exception as e:
#         self.log.append(f"❌ Error reading Target folder: {e}")



def get_client():
    return docker.DockerClient(base_url=DOCKER_BASE)


def get_container(cli):
    try:
        return cli.containers.get(CONTAINER_NAME)
    except NotFound:
        return None


def human_status(c):
    try:
        c.reload()
        return c.status
    except Exception:
        return "unknown"


def wait_until_exited(c, timeout=20):
    start = time.time()
    while time.time() - start < timeout:
        st = human_status(c)
        if st in ("exited", "created"):
            return True
        time.sleep(0.5)
    return False


def _get_usb_mount_points():
    if os.path.isdir(USB_ROOT_DIR):
        return [USB_ROOT_DIR]
    return []


def _is_valid_zip_folder(name: str) -> bool:
    return re.fullmatch(r"\d{12}", name.strip()) is not None


def _rmtree_force(path: str):
    def onerror(func, p, exc_info):
        try:
            os.chmod(p, stat.S_IWUSR | stat.S_IREAD | stat.S_IEXEC)
            func(p)
        except Exception:
            raise
    shutil.rmtree(path, onerror=onerror)


def cleanup_usb_log_folders(log=lambda s: None):
    mounts = _get_usb_mount_points()
    removed = skipped = not_processed = 0

    for mount in mounts:
        try:
            for name in os.listdir(mount):
                full_path = os.path.join(mount, name)
                if not os.path.isdir(full_path) or not _is_valid_zip_folder(name):
                    continue

                local_dir = os.path.join(LOCAL_REPORTS_DIR, name)
                processed_ok = (
                    os.path.isdir(local_dir) and
                    os.path.exists(os.path.join(local_dir, "system_summary.json"))
                )
                if not processed_ok:
                    not_processed += 1
                    log(f"⏭️  Skip (not processed yet): {full_path}")
                    continue

                try:
                    _rmtree_force(full_path)
                    removed += 1
                    # log(f"✅ Deleted USB log folder: {full_path}")
                except Exception as e:
                    skipped += 1
                    # log(f"⚠️ Failed to delete {full_path}: {e}")
        except Exception as e:
            log(f"⚠️ Error scanning mount {mount}: {e}")

    log(f"🧹 USB cleanup finished. Removed={removed}, Skipped={skipped}, NotProcessed={not_processed}")


def cleanup_json_files(log=None):
    """
    Safely reset all JSON files (except pis.json) in the project directory.
    Instead of deleting, this function truncates them to valid empty JSON arrays
    to avoid corruption if 'central_sync.py' is still running as a background service.
    """
    base_dir = Path(__file__).resolve().parent
    msg = log if callable(log) else print

    msg("[🧹] Resetting JSON files (safe mode)…")
    for file in base_dir.glob("*.json"):
        if file.name == "pis.json":
            continue
        try:
            # Ensure write permission first
            file.chmod(0o600)
            # Truncate content to an empty JSON list
            file.write_text("[]", encoding="utf-8")
            msg(f"   🧾 Cleared {file.name}")
        except PermissionError:
            msg(f"   ⚠️ Permission denied: {file.name}")
        except Exception as e:
            msg(f"   ⚠️ Failed to reset {file.name}: {e}")

    msg("✅ JSON reset completed.")



class Worker(QThread):
    line = pyqtSignal(str)
    done = pyqtSignal(bool, str)

    def __init__(self, op: str):
        super().__init__()
        self.op = op

    def emit_line(self, s: str):
        self.line.emit(s.rstrip())

    def run_compose(self, args):
        cmd = f"{COMPOSE_BIN} -f docker-compose.yml {' '.join(args)}"
        self.emit_line(f"$ {cmd}")

        try:
            os.makedirs(COMPOSE_DIR, exist_ok=True)
        except Exception:
            pass

        try:
            p = subprocess.Popen(
                cmd, shell=True, cwd=COMPOSE_DIR,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1
            )
        except FileNotFoundError:
            raise RuntimeError(f"docker compose not found (tried: {COMPOSE_BIN})")

        if SHOW_DOCKER_LOGS:
            for line in p.stdout:
                self.emit_line(line)
            rc = p.wait()
        else:
            with open(COMPOSE_LOG_FILE, "a", encoding="utf-8", errors="ignore") as lf:
                lf.write("\n" + time.strftime("[%Y-%m-%d %H:%M:%S] ") + cmd + "\n")
                for line in p.stdout:
                    lf.write(line)
            rc = p.wait()
            self.emit_line("…docker compose finished (output hidden; see compose log file).")

        if rc != 0:
            raise RuntimeError(f"Command failed (rc={rc})")

    def run(self):
        try:
            if self.op == "build":
                self.run_compose(["build", SERVICE_NAME])
                self.done.emit(True, "Build finished.")
                return

            cli = get_client()

            if self.op == "start":
                c = get_container(cli)
                if c is None:
                    self.emit_line("Container not found, running: compose up -d …")
                    self.run_compose(["up", "-d", SERVICE_NAME])
                    # show Target logs
                    logs = list_target_logs()
                    if logs:
                        self.emit_line(f"📂 Found {len(logs)} log in Target/: {', '.join(logs)}")
                    else:
                        self.emit_line("📂 No log found in Target/.")
                    self.done.emit(True, "Started via compose up -d.  Application Started open this link http://localhost:8043/")
                    return

                st = human_status(c)
                self.emit_line(f"Current status: {st}")
                if st == "running":
                    logs = list_target_logs()
                    if logs:
                        self.emit_line(f"📂 Found {len(logs)} log in Target/: {', '.join(logs)}")
                    else:
                        self.emit_line("📂 No log found in Target/.")
                    self.done.emit(True, "Already running.")
                    return

                if st not in ("exited", "created"):
                    self.emit_line("Attempting start anyway …")
                c.start()
                # show Target logs
                logs = list_target_logs()
                if logs:
                    self.emit_line(f"📂 Found {len(logs)} log folder(s) in Target/: {', '.join(logs)}")
                else:
                    self.emit_line("📂 No log found in Target/.")
                self.done.emit(True, "Application Started open this link http://localhost:pyqt/")
                return


            if self.op == "stop":
                c = get_container(cli)
                if c is None:
                    self.done.emit(True, "Container not found.")
                    return

                st = human_status(c)
                self.emit_line(f"Current status: {st}")
                if st == "running":
                    self.emit_line("Stopping …")
                    c.stop(timeout=15)
                    if not wait_until_exited(c, 20):
                        self.emit_line("Still stopping; forcing kill …")
                        c.kill()
                    self.emit_line("✅ Stopped.")

                # ---- Step 1: Stop central_sync service if available ----
                try:
                    self.emit_line("🛑 Attempting to stop central_sync.service …")
                    rc = os.system("sudo systemctl stop central_sync.service > /dev/null 2>&1")
                    if rc == 0:
                        self.emit_line("✅ central_sync.service stopped successfully.")
                    else:
                        self.emit_line("ℹ️ central_sync.service not found or not stoppable. Proceeding with cleanup.")
                except Exception as e:
                    self.emit_line(f"⚠️ Could not stop central_sync.service: {e}")

                # ---- Step 2: Perform USB log cleanup ----
                try:
                    self.emit_line("🧹 Running USB log cleanup …")
                    cleanup_usb_log_folders(self.emit_line)
                    self.emit_line("✅ USB log cleanup completed.")
                except Exception as e:
                    self.emit_line(f"❌ USB cleanup failed: {e}")

                # ---- Step 3: Clean up JSON files (truncate instead of delete) ----
                try:
                    self.emit_line("🧹 Resetting JSON files …")
                    base_dir = Path(__file__).resolve().parent
                    for file in base_dir.glob("*.json"):
                        if file.name == "pis.json":
                            continue
                        try:
                            file.write_text("[]")
                            self.emit_line(f"   🧾 Cleared {file.name}")
                        except Exception as e:
                            self.emit_line(f"   ⚠️ Failed to clear {file.name}: {e}")
                    self.emit_line("✅ JSON reset completed.")
                except Exception as e:
                    self.emit_line(f"❌ JSON cleanup failed: {e}")

                # ---- Step 4: Restart service after cleanup ----
                try:
                    self.emit_line("🚀 Restarting central_sync.service …")
                    os.system("sudo systemctl start central_sync.service > /dev/null 2>&1")
                    self.emit_line("✅ central_sync.service restarted successfully.")
                except Exception as e:
                    self.emit_line(f"⚠️ Could not restart central_sync.service: {e}")

                # ---- Final ----
                self.done.emit(True, "Stopped and fully cleaned up.")
                return


        except APIError as e:
            msg = getattr(e, "explanation", str(e))
            self.emit_line(msg)
            self.done.emit(False, f"Docker API error: {msg}")
        except Exception as e:
            self.emit_line(traceback.format_exc())
            self.done.emit(False, str(e))


AUTH_CODE = "2025" 

class Win(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"RMA Controller")
        self.resize(1000, 800)

        self.cli = get_client()

        self.lbl = QLabel("…")
        self.lbl.setAlignment(Qt.AlignmentFlag.AlignLeft)

        self.log = QTextEdit()
        self.log.setReadOnly(True)

        # Buttons with emojis
        self.btn_build     = QPushButton("🔨 BUILD")
        self.btn_start     = QPushButton("▶️ START")
        self.btn_stop      = QPushButton("🟥 STOP")
        self.btn_refresh   = QPushButton("🔄 REFRESH")
        self.btn_upload    = QPushButton("📂 UPLOAD CSV")
        self.btn_add_mac   = QPushButton("➕ ADD MAC")
        self.btn_calixlogs = QPushButton("📦 CALIX LOGS (0)")   
        self.btn_ghost_mode = QPushButton("🔎 DIAG MODE")
        self.btn_add_pi_ssid = QPushButton("📡 ADD SSID (Pi)")




        # Connect main buttons
        self.btn_build.clicked.connect(self._auth_then_build)
        self.btn_start.clicked.connect(lambda: self.run_worker("start"))
        self.btn_stop.clicked.connect(lambda: self.run_worker("stop"))
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_upload.clicked.connect(self._auth_then_upload_csv)
        self.btn_add_mac.clicked.connect(self._auth_then_show_mac_input)
        self.btn_calixlogs.clicked.connect(self.update_calixlogs_button)
        self.btn_ghost_mode.clicked.connect(self._auth_then_ghost_mode)
        self.btn_add_pi_ssid.clicked.connect(self._auth_then_add_pi_ssid)
        self.pi_ssid_manager = PiSSIDManager(
            self,
            PIS_JSON,
            self.run_ssh,
            self.scan_ip_from_mac,   
            self.set_status_message
        )



        



        # Instruction block
        self.instructions = QLabel(
            "⚠️ STEP 1: Plug the USB cable into Calix device only when it is powered OFF\n"
            "⚠️ STEP 2: Now power ON the Calix devices.\n"
            "⚠️ STEP 3: Observe the LED states Amber/Green/Red. On receiving your first log Wait for 10 mins before Clicking START button.\n"
            "⚠️ STEP 4: Results can be observed on this link: http://localhost:8043/\n"
            "⚠️ STEP 5: Click Export PDF to download the report and it will be auto-saved in the local DB.\n"
            "⚠️ STEP 6: Important: Unplug the USB cable first and then hit the Logout and STOP button.\n"
            "⚠️ STEP 7: Follow the same protocol for further sessions."
        )
        self.instructions.setWordWrap(True)
        self.instructions.setStyleSheet("""
            QLabel {
                color: #b22222;
                font-weight: bold;
                background-color: #87CEEB;
                border: 1px solid #666;
                border-radius: 1px;
                padding: 4px;
            }
        """)


        # All buttons for styling
        self.buttons = [
            self.btn_start, self.btn_stop, self.btn_calixlogs, self.btn_build, self.btn_upload, self.btn_add_mac, self.btn_ghost_mode, self.btn_add_pi_ssid   
        ]


        # Layouts
        lay = QVBoxLayout(self)

        title_label = QLabel("ADMIN Instructions:")
        title_label.setStyleSheet("""
            QLabel {
                font-weight: bold;
                font-size: 14px;
                color: #000080;   /* navy blue */
            }
        """)

        lay.addWidget(title_label) 
        lay.addWidget(self.instructions)


        row = QHBoxLayout()
        for b in self.buttons:
            row.addWidget(b)


        # Add timer widget below buttons
        # self.countdown = CountdownTimer(lay, self.log.append)


        self.workflow = WorkflowView()
        # lay.addWidget(self.workflow)

        # Manual MAC input (hidden initially)
        self.mac_input = QLineEdit()
        self.mac_input.setPlaceholderText("Enter MAC address (e.g. b8:27:eb:12:34:56)")
        self.mac_input.hide()

        self.btn_submit_mac = QPushButton("✅ Submit MAC")
        self.btn_submit_mac.hide()

        # self.btn_add_mac.clicked.connect(self.show_mac_input)
        self.btn_submit_mac.clicked.connect(self.add_mac)

        mac_row = QHBoxLayout()
        # mac_row.addWidget(QLabel("ADMIN Instructions:"))
        mac_row.addWidget(self.mac_input)
        mac_row.addWidget(self.btn_submit_mac)
        mac_row.addWidget(self.btn_add_mac)

        lay.addWidget(self.lbl)
        lay.addLayout(row)
        lay.addLayout(mac_row)
        lay.addWidget(self.log)


        # --- Status Bar (live feedback) ---
        self.status_label = QLabel("Ready")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.status_label.setStyleSheet("""
            QLabel {
                color: green;
                font-weight: bold;
                padding: 4px;
                border-top: 1px solid #aaa;
            }
        """)
        lay.addWidget(self.status_label)


        # Connect main buttons
        # self.btn_build.clicked.connect(lambda: self.run_worker("build"))
        # self.btn_start.clicked.connect(lambda: self.run_worker("start"))
        # self.btn_stop.clicked.connect(lambda: self.run_worker("stop"))
        # self.btn_refresh.clicked.connect(self.refresh)
        # self.btn_upload.clicked.connect(self.upload_csv)

        # NEW: update log count when clicked
        self.btn_calixlogs.clicked.connect(self.update_calixlogs_button)

        # Apply styles
        self.apply_normal_style()

        self.refresh()

        # Watcher for Target folder
        self.watcher = QFileSystemWatcher()
        if os.path.isdir(USB_ROOT_DIR):
            self.watcher.addPath(USB_ROOT_DIR)
            
            # 1️⃣ When the folder changes, update log count quietly
            self.watcher.directoryChanged.connect(
                lambda _: self.update_calixlogs_button(silent=True)
            )

            # 2️⃣ Create a one-shot debounce timer (prevents rapid re-triggering)
            self.debounce_timer = QTimer(self)
            self.debounce_timer.setSingleShot(True)
            self.debounce_timer.timeout.connect(self.update_target_logs)

            # 3️⃣ Restart the debounce timer each time the folder changes
            self.watcher.directoryChanged.connect(
                lambda _: self.debounce_timer.start(500)
            )



        # Initial log count update
        self.update_calixlogs_button()

        self.calix_timer = QTimer(self)
        self.calix_timer.timeout.connect(lambda: self.update_calixlogs_button(silent=True))
        self.calix_timer.start(5000)

        # Initial show of logs
        self.update_target_logs()



    # ---------- 🔐 Middleware ----------
    def require_auth(self) -> bool:
        """Prompt for auth code. Return True if correct."""
        code, ok = QInputDialog.getText(self, "Authorization Required", "Enter Auth Code:")
        if not ok:
            return False
        if code.strip() == AUTH_CODE:
            return True
        QMessageBox.warning(self, "Access Denied", "❌ Invalid authorization code!")
        return False

    def set_status_message(self, text: str):
        if hasattr(self, "status_label"):
            self.status_label.setText(text)

    def _auth_then_build(self):
        if self.require_auth():
            self.run_worker("build")

    def _auth_then_upload_csv(self):
        if self.require_auth():
            self.upload_csv()

    def _auth_then_show_mac_input(self):
        if self.require_auth():
            self.show_mac_input()
        else:
            # Hide the widgets if auth cancelled/failed
            self.mac_input.hide()
            self.btn_submit_mac.hide()

    def _auth_then_ghost_mode(self):
        """Auth-gated Ghost Mode dialog."""
        if self.require_auth():
            self.open_ghost_mode()


    def open_ghost_mode(self):
        """Open the Ghost Mode dialog."""
        dlg = GhostModeDialog(self)
        dlg.exec()

    def update_calixlogs_button(self, silent=False):
        """Update Calix Logs button text with current count."""
        try:
            logs = list_target_logs()
            count = len(logs)
            self.btn_calixlogs.setText(f"📦 CALIX LOGS({count})")

            if not silent:  # only log when manually triggered
                self.log.append(f"📦 Calix logs found: {count}")
        except Exception as e:
            self.btn_calixlogs.setText("📦 Calix Logs (Error)")
            if not silent:
                self.log.append(f"❌ Error counting Calix logs: {e}")

            
    def update_target_logs(self):
        """Live update Target folder logs in QTextEdit and start countdown."""
        try:
            logs = list_target_logs()
            self.log.append("\n📡 Loading logs from calix device:")

            calix_count = len(logs)
            self.workflow.update_workflow(calix_count)

            if logs:
                self.log.append(f'<span style="color:purple; font-weight:bold;">📂 Found {len(logs)} log folder(s): {", ".join(logs)}</span>')
                self.log.append(
                    '<span style="color:green; font-weight:bold;"> Wait for all the logs to be collected... Then click START Button and Open this link: '
                    '<a href="http://localhost:8043/" style="color:blue; text-decoration:underline;">http://localhost:8043/</a>'
                    '</span>'
                )


                # Start 5-minute countdown using imported class
                # self.countdown.start(300)

            else:
                self.log.append("📂 No log found in Target/.")
        except Exception as e:
            self.log.append(f"❌ Error reading Target folder: {e}")


    # def _update_countdown(self):
    #     """Update the countdown in the log window."""
    #     self.countdown_seconds -= 1

    #     if self.countdown_seconds == 1:
    #         self.log.append("Hit the START Button and click this link http://localhost:8043/")

    #     if self.countdown_seconds <= 0:
    #         self.countdown_timer.stop()





    def update_pis_json(self, new_entries: dict):
        try:
            data = {}
            if PIS_JSON.exists():
                with open(PIS_JSON) as f:
                    data = json.load(f)
            data.update(new_entries)
            with open(PIS_JSON, "w") as f:
                json.dump(data, f, indent=2)
            self.log.append(f"✅ pis.json updated with {len(new_entries)} entries")
        except Exception as e:
            self.log.append(f"❌ Failed updating pis.json: {e}")

    def upload_csv(self):
        file, _ = QFileDialog.getOpenFileName(self, "Select MAC CSV", "", "CSV Files (*.csv)")
        if file:
            try:
                import csv
                entries = {}
                with open(file) as f:
                    reader = csv.reader(f)
                    for row in reader:
                        if len(row) >= 2:
                            mac, name = row[0].strip().lower(), row[1].strip()
                            entries[mac] = name
                self.update_pis_json(entries)
            except Exception as e:
                self.log.append(f"❌ Failed to load CSV: {e}")


    def show_mac_input(self):
        """Show the MAC input field and submit button when 'Add MAC' is clicked."""
        self.mac_input.show()
        self.btn_submit_mac.show()
        self.mac_input.setFocus()
        self.log.append("✍️ Please enter a MAC address and click Submit.")

    def add_mac(self):
        mac = self.mac_input.text().strip().lower()
        if mac:
            self.update_pis_json({mac: f"RMA_DROP_CABLE-{mac[-4:]} (manual)"})
            self.mac_input.clear()
            self.mac_input.hide()
            self.btn_submit_mac.hide()
            self.log.append(f"✅ Added manual MAC: {mac}")
        else:
            self.log.append("⚠️ No MAC entered.")


    def apply_normal_style(self):
        """Apply the normal sky-blue style to all buttons at startup."""
        normal_style = """
            QPushButton {
                background-color: #87CEEB; /* sky blue */
                color: black;
                border: 1px solid #666;
                border-radius: 6px;
                padding: 6px 12px;
            }
        """
        for b in self.buttons:
            b.setStyleSheet(normal_style)    

    def highlight_button(self, btn: QPushButton):
        """Highlight one button in neon style, reset others to normal."""
        neon_style = """
            QPushButton {
                background-color: purple;
                color: #FFD700;  /* neon gold */
                border: 3px solid #FFD700;
                border-radius: 6px;
                font-weight: bold;
                padding: 6px 12px;
            }
        """
        normal_style = """
            QPushButton {
                background-color: #87CEEB;
                color: black;
                border: 1px solid #666;
                border-radius: 6px;
                padding: 6px 12px;
            }
        """
        for b in self.buttons:
            if b == btn:
                b.setStyleSheet(neon_style)
            else:
                b.setStyleSheet(normal_style)

    def refresh(self):
        try:
            cli = get_client()
            c = get_container(cli)
            if c is None:
                self.lbl.setText(f"{CONTAINER_NAME}: not found (use Start or Build+Start)")
                self.btn_start.setEnabled(True)
                self.btn_stop.setEnabled(False)
            else:
                st = human_status(c)
                self.lbl.setText(f"{CONTAINER_NAME}: {st}")
                self.btn_start.setEnabled(st != "running")
                self.btn_stop.setEnabled(st == "running")
        except Exception:
            self.lbl.setText("Error reading status")
            self.log.append(traceback.format_exc())

    def _append_log_safe(self, text: str):
        """Safely append text to log from any thread."""
        QTimer.singleShot(0, lambda: self.log.append(text))


    def run_worker(self, op):
        sender = self.sender()
        if isinstance(sender, QPushButton):
            self.highlight_button(sender)

        for b in self.buttons:
            b.setEnabled(False)

        self.log.append(f"\n==== {op.upper()} ====")
        self.worker = Worker(op)
        self.worker.line.connect(self._append_log_safe, Qt.ConnectionType.QueuedConnection)
        self.worker.done.connect(self.on_done, Qt.ConnectionType.QueuedConnection)
        self.worker.start()

    def on_done(self, ok: bool, msg: str):
        self.log.append(("✅ " if ok else "❌ ") + msg)

        # If the last operation was 'start' and it succeeded, update the workflow label
        try:
            if ok and getattr(self, "worker", None) and getattr(self.worker, "op", "") == "start":
                # Change "Application (Pending)" → "Application started"
                self.workflow.mark_app_started()
        except Exception:
            pass

        for b in self.buttons:
            b.setEnabled(True)

    def _auth_then_add_pi_ssid(self):
        if self.require_auth():
            self.pi_ssid_manager.add_pi_ssid()


    # inside Win class (replace your finder with this)
    def scan_ip_from_mac(self, mac: str, log_cb=None, prefer_iface: str | None = None, only_iface: str | None = None) -> str | None:
        """
        Ghost-mode compatible scanner:
        - If only_iface is set (e.g., 'wlo1'), scan just that interface (no-sudo then sudo -n).
        - Else: try default --localnet (no-sudo then sudo -n), then per-interface scans.
        - prefer_iface (e.g., 'wlo1') is put first among interfaces.
        Thread-safe (uses ARP_SCAN_LOCK). No Qt widget access; logs via log_cb.
        """
        import subprocess, os, re, shutil

        def log(msg: str):
            if log_cb:
                try: log_cb(msg)
                except Exception: pass

        mac_norm = (mac or "").strip().lower()
        if not mac_norm:
            return None

        env = os.environ.copy()
        env["LC_ALL"] = "C"
        # ensure arp-scan in PATH for venv processes
        env["PATH"] = env.get("PATH", "") + os.pathsep + "/usr/sbin" + os.pathsep + "/sbin"

        arp = shutil.which("arp-scan") or "/usr/sbin/arp-scan"
        ip_re = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")

        def run_scan(args, label):
            with ARP_SCAN_LOCK:
                try:
                    # merge stderr → easier vendor/permission messages
                    res = subprocess.run(args, capture_output=True, text=True, timeout=10, env=env)
                    return (res.stdout or "") + ("\n" + res.stderr if res.stderr else "")
                except subprocess.TimeoutExpired:
                    log(f"⏱️ {label} timed out")
                except Exception as e:
                    log(f"⚠️ {label} failed: {e}")
                return ""

        def parse_for_mac(out):
            for line in out.splitlines():
                parts = line.strip().split()
                if len(parts) >= 2 and ip_re.match(parts[0]):
                    ip, mac_addr = parts[0].strip(), parts[1].strip().lower()
                    if mac_addr == mac_norm:
                        return ip
            return None

        log(f"🔍 Looking for MAC: {mac_norm}")

        # -------- only one interface (post-config discovery) --------
        if only_iface:
            for sudo_flag in (False, True):
                cmd = [arp, "--interface", only_iface, "--localnet"] if not sudo_flag else ["sudo", "-n", arp, "--interface", only_iface, "--localnet"]
                log("▶️ " + " ".join(cmd))
                out = run_scan(cmd, f"arp-scan {only_iface}")
                ip = parse_for_mac(out)
                if ip:
                    log(f"✅ Found {mac_norm} at {ip} via {only_iface}{' (sudo -n)' if sudo_flag else ''}")
                    return ip
            log(f"❌ No match on {only_iface} for {mac_norm}")
            return None

        # -------- default scan first (pre-config) --------
        found_default_ip = None
        for sudo_flag in (False, True):
            cmd = [arp, "--localnet"] if not sudo_flag else ["sudo", "-n", arp, "--localnet"]
            log("▶️ " + " ".join(cmd))
            out = run_scan(cmd, "arp-scan --localnet")
            ip = parse_for_mac(out)
            if ip:
                log(f"✅ Found {mac_norm} at {ip} via default scan{' (sudo -n)' if sudo_flag else ' (no sudo)'}")
                found_default_ip = ip
                break

        # -------- interface list (IPv4 only), prefer_iface first --------
        interfaces = []
        try:
            res = subprocess.run(["ip", "-4", "-o", "addr", "show"], capture_output=True, text=True, env=env)
            for line in res.stdout.splitlines():
                parts = line.split()
                if len(parts) >= 2:
                    iface = parts[1]
                    if iface and iface != "lo" and not iface.startswith(("docker","br-","veth")) and iface not in interfaces:
                        interfaces.append(iface)
        except Exception as e:
            log(f"⚠️ Could not list interfaces: {e}")

        if prefer_iface and prefer_iface in interfaces:
            interfaces.remove(prefer_iface)
            interfaces.insert(0, prefer_iface)

        log(f"📡 Interface scan order: {interfaces}")

        # -------- per-interface fallback --------
        for iface in interfaces:
            for sudo_flag in (False, True):
                cmd = [arp, "--interface", iface, "--localnet"] if not sudo_flag else ["sudo", "-n", arp, "--interface", iface, "--localnet"]
                log("▶️ " + " ".join(cmd))
                out = run_scan(cmd, f"arp-scan {iface}")
                ip = parse_for_mac(out)
                if ip:
                    log(f"✅ Found {mac_norm} at {ip} via {iface}{' (sudo -n)' if sudo_flag else ''}")
                    return ip

        if found_default_ip:
            log(f"ℹ️ Using IP from default scan: {found_default_ip}")
            return found_default_ip

        log(f"❌ No match found for {mac_norm}")
        return None





    def find_ip_from_mac(self, mac: str) -> str | None:
        mac_norm = mac.strip().lower()
        self.log.append(f"🔍 Looking for MAC: {mac_norm}")

        interfaces = []
        try:
            out_ifaces = subprocess.check_output(["ip", "-o", "link", "show", "up"], text=True)
            for line in out_ifaces.splitlines():
                iface = line.split(":")[1].strip()
                if iface not in ("lo",) and not iface.startswith("docker"):
                    interfaces.append(iface)
            self.log.append(f"📡 Active interfaces: {interfaces}")
        except Exception as e:
            self.log.append(f"⚠️ Could not list interfaces: {e}")

        sudo_pass = "Vision2025$"
        try_order = [["sudo", "-S", "arp-scan", "--localnet"]] + [
            ["sudo", "-S", "arp-scan", "--interface", iface, "--localnet"] for iface in interfaces
        ]

        for cmd in try_order:
            self.log.append(f"▶️ Running: {' '.join(cmd)}")
            try:
                # one at a time
                with ARP_SCAN_LOCK:
                    p = subprocess.Popen(
                        cmd,
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                    )
                    out, _ = p.communicate(sudo_pass + "\n")
            except Exception as e:
                self.log.append(f"⚠️ arp-scan failed with {cmd}: {e}")
                continue

            self.log.append(f"--- RAW arp-scan output ({' '.join(cmd)}) ---")
            self.log.append(out)
            self.log.append("--- end ---")

            for line in out.splitlines():
                parts = line.strip().split()
                if len(parts) >= 2:
                    ip = parts[0].strip()
                    mac_addr = parts[1].strip().lower()
                    if mac_addr == mac_norm:
                        self.log.append(f"✅ MATCH via {' '.join(cmd)} → {ip}")
                        return ip

        self.log.append(f"❌ No match found for {mac_norm}")
        return None







    def run_ssh(self, pi_host, command):
        ssh_cmd = [
            "sshpass", "-p", "raspberry",
            "ssh", "-o", "StrictHostKeyChecking=no",
            f"pi@{pi_host}", command
        ]
        try:
            out = subprocess.check_output(
                ssh_cmd, stderr=subprocess.STDOUT, text=True, timeout=10
            )
            return out.strip()
        except subprocess.TimeoutExpired:
            self.log.append(f"⚠️ {pi_host} not reachable (timeout). Skipping…")
            return None
        except subprocess.CalledProcessError as e:
            return f"❌ SSH error on {pi_host}: {e.output.strip()}"
        except Exception as e:
            return f"❌ Unexpected error on {pi_host}: {e}"







    # def get_pi_wifi_list(self, mac):
    #     out = self.run_ssh(mac, "nmcli -t -f SSID dev wifi list")
    #     if not out:
    #         return []
    #     return [line for line in out.splitlines() if line and not line.startswith(":")]





    # def scan_wifi(self):
    #     """Return list of available SSIDs via nmcli."""
    #     try:
    #         out = subprocess.check_output(
    #             ["nmcli", "-t", "-f", "SSID,SIGNAL", "dev", "wifi"], text=True
    #         ).splitlines()
    #         networks = [line.split(":")[0] for line in out if line and not line.startswith(":")]
    #         return [ssid for ssid in networks if ssid]
    #     except Exception as e:
    #         self.log.append(f"❌ Wi-Fi scan failed: {e}")
    #         return []

    # def add_pi_ssid(self):
    #     try:
    #         with open(PIS_JSON) as f:
    #             pis = json.load(f)
    #     except Exception as e:
    #         QMessageBox.warning(self, "Error", f"❌ Failed to read pis.json: {e}")
    #         return

    #     if not pis:
    #         QMessageBox.warning(self, "No Pis", "❌ No Pi devices found in pis.json")
    #         return

    #     # Let user pick Pi
    #     pi_choices = [f"{name} ({mac})" for mac, name in pis.items()]
    #     pi_choice, ok = QInputDialog.getItem(self, "Select Pi", "Available Pis:", pi_choices, 0, False)
    #     if not ok or not pi_choice:
    #         return

    #     mac = pi_choice.split("(")[-1].strip(")")
    #     label = pis[mac]

    #     # Resolve MAC → IP
    #     pi_host = self.find_ip_from_mac(mac)
    #     if not pi_host:
    #         self.log.append(f"⚠️ {label}: No active IP found, skipping…")
    #         return

    #     # Ask SSID and password
    #     ssid, ok1 = QInputDialog.getText(self, "SSID Name", "Enter Wi-Fi SSID:")
    #     if not ok1 or not ssid:
    #         return
    #     password, ok2 = QInputDialog.getText(
    #         self, "SSID Password", f"Enter password for {ssid}:", QLineEdit.EchoMode.Password
    #     )
    #     if not ok2:
    #         return

    #     self.log.append(f"🔧 Updating Wi-Fi config on {label} ({pi_host}) …")

    #     esc_ssid = ssid.replace('"', r'\"')
    #     esc_pass = password.replace('"', r'\"')

    #     # Backup config before change
    #     self.run_ssh(pi_host, "sudo cp /etc/wpa_supplicant/wpa_supplicant.conf /etc/wpa_supplicant/wpa_supplicant.conf.bak")

    #     # Append only if SSID not present
    #     append_cmd = (
    #         f"sudo grep -q 'ssid=\"{esc_ssid}\"' /etc/wpa_supplicant/wpa_supplicant.conf "
    #         f"|| echo '\nnetwork={{\n"
    #         f"    ssid=\"{esc_ssid}\"\n"
    #         f"    psk=\"{esc_pass}\"\n"
    #         f"    priority=10\n"
    #         f"}}' | sudo tee -a /etc/wpa_supplicant/wpa_supplicant.conf > /dev/null"
    #     )
    #     self.run_ssh(pi_host, append_cmd)

    #     # Force fsync
    #     self.run_ssh(pi_host, "sudo sync")

    #     # Reload Wi-Fi without reboot
    #     self.run_ssh(pi_host, "sudo wpa_cli -i wlan0 reconfigure")

    #     # Verify
    #     verify_out = self.run_ssh(pi_host, f"sudo grep -A2 'ssid=\"{esc_ssid}\"' /etc/wpa_supplicant/wpa_supplicant.conf")
    #     if esc_ssid in verify_out:
    #         self.log.append(f"✅ SSID {ssid} with priority=10 added on {label}")
    #         self.log.append(f"🔄 {label} should auto-connect now (preferred network).")
    #     else:
    #         self.log.append(f"❌ Failed to append SSID {ssid} on {label}")






if __name__ == "__main__":
    app = QApplication(sys.argv)

    def _sigint_handler(*_):
        print("SIGINT received; exiting…", flush=True)
        app.quit()

    signal.signal(signal.SIGINT, _sigint_handler)

    _tick = QTimer()
    _tick.start(150)
    _tick.timeout.connect(lambda: None)

    w = Win()
    w.show()
    sys.exit(app.exec())
