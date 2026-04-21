#!/usr/bin/env python3
import json, traceback, os
from PyQt6.QtCore import (
    QThread, pyqtSignal, Qt, QTimer, QObject, QMetaObject, Q_ARG, QThreadPool, QRunnable
)
from PyQt6.QtWidgets import (
    QInputDialog, QMessageBox, QLineEdit, QDialog,
    QVBoxLayout, QLabel, QProgressBar
)
# ---- Custom password input dialog with eye icon ----
from PyQt6.QtWidgets import QDialogButtonBox, QHBoxLayout, QPushButton

class PasswordDialog(QDialog):
    def __init__(self, parent, ssid_name):
        super().__init__(parent)
        self.setWindowTitle("SSID Password")
        self.setModal(True)
        self.resize(320, 120)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Enter password for {ssid_name}:"))

        hbox = QHBoxLayout()
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        hbox.addWidget(self.password_edit)

        # Eye toggle button
        self.eye_btn = QPushButton("👁️")
        self.eye_btn.setCheckable(True)
        self.eye_btn.setToolTip("Show / Hide password")
        self.eye_btn.setFixedWidth(40)
        self.eye_btn.clicked.connect(self.toggle_password)
        hbox.addWidget(self.eye_btn)
        layout.addLayout(hbox)

        # OK / Cancel buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def toggle_password(self):
        if self.eye_btn.isChecked():
            self.password_edit.setEchoMode(QLineEdit.EchoMode.Normal)
        else:
            self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)

    def get_password(self):
        return self.password_edit.text()


# -------------------- Loading Dialog --------------------
class LoadingDialog(QDialog):
    def __init__(self, parent, text="Processing..."):
        super().__init__(parent)
        self.setWindowTitle("Please wait")
        self.setModal(True)
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.CustomizeWindowHint
        )
        self.setFixedSize(260, 90)
        lay = QVBoxLayout(self)
        self.label = QLabel(text)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.label)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        lay.addWidget(self.bar)

# -------------------- Background Worker --------------------
class SSIDWorker(QThread):
    """
    Does NO GUI work. Emits only plain signals.
    """
    progress = pyqtSignal(str)
    status   = pyqtSignal(str)
    done     = pyqtSignal(bool, str)

    def __init__(self, mac, ssid, password, label, parent_ref):
        super().__init__()
        self.mac = mac
        self.ssid = ssid
        self.password = password
        self.label = label
        self.parent_ref = parent_ref  # holds run_ssh() and find_ip_from_mac()
        self._aborted = False

    def abort(self):
        self._aborted = True

    def run(self):
        try:
            if self._aborted: 
                return
            self.progress.emit(f"🔍 Searching for {self.label} ({self.mac}) on network…")
            self.status.emit(f"Scanning for {self.label} on network...")
            ip = self.parent_ref.scan_ip_from_mac(self.mac, log_cb=self.progress.emit)
            if self._aborted: 
                return
            if not ip:
                self.done.emit(False, f"⚠️ No active IP found for {self.label}")
                return

            esc_ssid = self.ssid.replace('"', r'\"')
            esc_pass = self.password.replace('"', r'\"')

            self.progress.emit(f"🔧 Configuring Wi-Fi on {self.label} ({ip}) …")
            self.status.emit(f"Configuring Wi-Fi on {self.label} ({ip})...")

            # Retry wrapper for SSH to handle slow boots
            def _ssh(cmd):
                # 3 attempts: 10s + 3s wait between
                for attempt in range(3):
                    if self._aborted: 
                        return None
                    out = self.parent_ref.run_ssh(ip, cmd)
                    if out is not None:
                        return out
                    self.progress.emit(f"⚠️ {ip} retry {attempt+1}/3 in 3s…")
                    QThread.sleep(3)
                return None

            # 1) Backup
            if self._aborted: 
                return
            if _ssh(
                "sudo cp /etc/wpa_supplicant/wpa_supplicant.conf "
                "/etc/wpa_supplicant/wpa_supplicant.conf.bak"
            ) is None:
                self.done.emit(False, f"❌ SSH not reachable on {self.label}")
                return

            # 2) Normalize existing priorities and then append new SSID
            if self._aborted:
                return

            # Step 2A: Lower all existing priority values to make room for the new one
            self.progress.emit(f"📉 Normalizing existing SSID priorities on {self.label} …")
            normalize_cmd = (
                "sudo awk '"
                "BEGIN{RS=\"\"} "
                "{gsub(/priority=[0-9]+/, "
                "      gensub(/priority=([0-9]+)/, "
                "             \"priority=\" ((\"\\1\"+0)>1? (\"\\1\"-1):1), 1)); "
                " print}"
                "' /etc/wpa_supplicant/wpa_supplicant.conf | "
                "sudo tee /etc/wpa_supplicant/wpa_supplicant.conf > /dev/null"
            )
            _ssh(normalize_cmd)

            # Step 2A.5: Ensure header exists (ctrl_interface/update_config/country)
            self.progress.emit(f" Ensuring header in wpa_supplicant.conf on {self.label} …")
            header_cmd = (
                "sudo grep -q 'ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev' /etc/wpa_supplicant/wpa_supplicant.conf "
                "|| echo -e 'ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev\\nupdate_config=1\\ncountry=US\\n' "
                "| sudo tee /etc/wpa_supplicant/wpa_supplicant.conf > /dev/null"
            )
            _ssh(header_cmd)

            # Step 2B: Append only if missing
            append_cmd = (
                f"sudo grep -q 'ssid=\"{esc_ssid}\"' /etc/wpa_supplicant/wpa_supplicant.conf "
                f"|| echo -e '\\nnetwork={{\\n    ssid=\"{esc_ssid}\"\\n    psk=\"{esc_pass}\"\\n    priority=10\\n}}' "
                f"| sudo tee -a /etc/wpa_supplicant/wpa_supplicant.conf > /dev/null"
            )
            _ssh(append_cmd)


            # 3) Sync + reconfigure (service-aware, safe)
            if self._aborted:
                return
            # prefer correct control path; fallback to restart if needed
            _ssh(
                "sudo sync && "
                "(sudo wpa_cli -p /run/wpa_supplicant -i wlan0 reconfigure | grep -q OK "
                "|| sudo systemctl restart wpa_supplicant@wlan0)"
            )

            # 4) POST-CONFIG: re-discover on host Wi-Fi interface ONLY (wlo1)
            self.progress.emit(f"🔄 Waiting up to 30s for {self.label} to reappear on Wi-Fi (wlo1)…")
            new_ip = None
            for _ in range(10):  # 10 * 3s = 30s
                if self._aborted:
                    return
                new_ip = self.parent_ref.scan_ip_from_mac(self.mac, log_cb=self.progress.emit, prefer_iface="wlo1", only_iface="wlo1")
                if new_ip:
                    break
                QThread.sleep(3)

            if new_ip:
                self.progress.emit(f"🔁 New IP on Wi-Fi (wlo1): {new_ip}")
                # Optional: verify over the NEW IP (safer than old ethernet IP)
                verify_out = self.parent_ref.run_ssh(
                    new_ip,
                    f"sudo grep -A2 'ssid=\"{esc_ssid}\"' /etc/wpa_supplicant/wpa_supplicant.conf"
                ) or ""
                if esc_ssid in verify_out:
                    self.status.emit(f"✅ {self.label}: SSID verified at {new_ip}")
                    self.done.emit(True, f"✅ SSID '{self.ssid}' added successfully on {self.label}")
                    return
                else:
                    # If grep fails right away, still report success for add, warn about verify
                    self.progress.emit("⚠️ Could not verify config via SSH on new IP yet (may still be settling).")
                    self.done.emit(True, f"✅ SSID '{self.ssid}' added on {self.label}, waiting for stable SSH.")
                    return
            else:
                # No new Wi-Fi IP found, but the config change may still be correct.
                self.status.emit(f"⚠️ {self.label}: Did not re-discover device on wlo1")
                self.done.emit(False, f"❌ Added SSID but could not locate device on Wi-Fi (wlo1) within timeout.")
                return


        except Exception as e:
            self.status.emit(f"❌ {self.label}: Exception during setup")
            self.done.emit(False, f"❌ Exception during SSID setup: {e}\n{traceback.format_exc()}")

# -------------------- Main Manager --------------------
class PiSSIDManager:
    """
    All GUI interactions happen ONLY on the main thread with QueuedConnection
    and QTimer.singleShot deferrals. This avoids re-entrancy and segfaults.
    """
    def __init__(self, parent, pis_json_path, run_ssh_fn, find_ip_fn, status_callback=None):
        self.parent = parent
        self.PIS_JSON = pis_json_path
        self.run_ssh = run_ssh_fn
        self.find_ip_from_mac = find_ip_fn
        self.status_callback = status_callback or (lambda s: None)
        self.worker = None
        self.loading = None
        self._op_active = False

    # ---------------------------------------------------------------
    def add_pi_ssid(self):
        if self._op_active:
            QMessageBox.warning(self.parent, "Busy", "⚠️ Another operation is in progress. Please wait.")
            return

        # Load pis.json
        try:
            with open(self.PIS_JSON) as f:
                pis = json.load(f)
        except Exception as e:
            QMessageBox.warning(self.parent, "Error", f"❌ Failed to read pis.json: {e}")
            return

        if not pis:
            QMessageBox.warning(self.parent, "No Pis", "❌ No Pi devices found in pis.json")
            return

        # Select Pi (main thread)
        pi_choices = [f"{name} ({mac})" for mac, name in pis.items()]
        pi_choice, ok = QInputDialog.getItem(
            self.parent, "Select Pi", "Available Pis:", pi_choices, 0, False
        )
        if not ok or not pi_choice:
            return

        mac = pi_choice.split("(")[-1].strip(")")
        label = pis[mac]

        # SSID / password (main thread)
        ssid, ok1 = QInputDialog.getText(self.parent, "SSID Name", "Enter Wi-Fi SSID:")
        if not ok1 or not ssid:
            return
        # Ask SSID password with eye toggle
        dlg = PasswordDialog(self.parent, ssid)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            password = dlg.get_password()
        else:
            return

        # Start operation
        self._op_active = True
        self.status_callback(f"Configuring {label}…")

        # Show loading dialog (main thread only)
        self.loading = LoadingDialog(self.parent, f"Configuring {label}…")
        self.loading.setModal(False)
        self.loading.show()

        # Ensure previous worker is fully cleaned
        if self.worker and self.worker.isRunning():
            try:
                self.worker.abort()
                self.worker.wait(1000)
            except Exception:
                pass
        self.worker = None

        # Create & wire worker (use QueuedConnection explicitly)
        worker = SSIDWorker(mac, ssid, password, label, self.parent)
        worker.progress.connect(self._on_progress, type=Qt.ConnectionType.QueuedConnection)
        worker.status.connect(self._on_status, type=Qt.ConnectionType.QueuedConnection)
        worker.done.connect(self._on_done, type=Qt.ConnectionType.QueuedConnection)

        self.worker = worker
        self.worker.start()

    # ---------------------------------------------------------------
    def _on_progress(self, message: str):
        # Always main thread
        try:
            self.parent.log.append(message)
        except Exception:
            pass

    def _on_status(self, message: str):
        # Always main thread
        try:
            self.status_callback(message)
        except Exception:
            pass

    def _on_done(self, success: bool, msg: str):
        """
        CRASH-FREE teardown:
        - disconnect signals
        - close loading dialog via singleShot
        - defer QMessageBox via singleShot
        - schedule worker deletion via singleShot
        """
        # Guard re-entry
        if not self._op_active:
            return
        self._op_active = False

        # Append log safely
        try:
            self.parent.log.append(msg)
        except Exception:
            pass

        # Reset status label
        try:
            self.status_callback("Ready")
        except Exception:
            pass

        # Close loading dialog AFTER returning to event loop
        if self.loading is not None:
            dlg = self.loading
            self.loading = None
            QTimer.singleShot(0, dlg.close)
            QTimer.singleShot(50, dlg.deleteLater)

        # Safely disconnect and delete worker
        if self.worker is not None:
            w = self.worker
            self.worker = None
            try:
                w.progress.disconnect(self._on_progress)
                w.status.disconnect(self._on_status)
                w.done.disconnect(self._on_done)
            except Exception:
                pass
            # ask it to stop if still alive
            try:
                if w.isRunning():
                    w.abort()
                    w.wait(200)
            except Exception:
                pass
            QTimer.singleShot(0, w.deleteLater)

        # Show result message ONLY after everything is torn down
        def _show_msg():
            if success:
                QMessageBox.information(self.parent, "Success", msg)
            else:
                QMessageBox.warning(self.parent, "Failed", msg)

        QTimer.singleShot(0, _show_msg)
