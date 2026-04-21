#!/usr/bin/env python3
import subprocess, os, json
from pathlib import Path
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView
)
from PyQt6.QtCore import Qt

# Paths
BASE_DIR = Path(__file__).resolve().parent
HOT_TRANSFER_DIR = BASE_DIR / "hot_transfer"
PIS_JSON = HOT_TRANSFER_DIR / "pis.json"

# ------------------- Helper: Find IP from MAC -------------------
def find_ip_from_mac(mac: str) -> str | None:
    """Find IP for given MAC using arp-scan with global and per-interface fallback."""
    mac_norm = mac.strip().lower()
    print(f"🔍 Searching for MAC: {mac_norm}")

    # Step 1: Try default arp-scan
    try:
        out = subprocess.check_output(["arp-scan", "--localnet"], stderr=subprocess.STDOUT, text=True)
        for line in out.splitlines():
            parts = line.strip().split()
            if len(parts) >= 2:
                ip, mac_addr = parts[0], parts[1].lower()
                if mac_addr == mac_norm:
                    print(f"✅ Found {mac_norm} at {ip} via default scan")
                    return ip
    except subprocess.CalledProcessError as e:
        print(f"⚠️ arp-scan (default) returned non-zero: {e}")
    except Exception as e:
        print(f"⚠️ Failed default arp-scan: {e}")

    # Step 2: Per-interface fallback
    interfaces = []
    try:
        out = subprocess.check_output(["ip", "-4", "-o", "addr", "show"], text=True)
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 4:
                iface = parts[1]
                if iface not in ("lo",) and not iface.startswith(("docker", "br-")):
                    interfaces.append(iface)
        if "wlo1" in interfaces:
            interfaces.remove("wlo1")
            interfaces.append("wlo1")
        print(f"📡 Interface scan order: {interfaces}")
    except Exception as e:
        print(f"⚠️ Could not list interfaces: {e}")

    for iface in interfaces:
        cmd = ["arp-scan", "--interface", iface, "--localnet"]
        print(f"▶️ Scanning {iface} …")
        try:
            out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True)
        except subprocess.CalledProcessError as e:
            out = e.output or ""
        except Exception as e:
            print(f"⚠️ arp-scan failed on {iface}: {e}")
            continue

        for line in out.splitlines():
            parts = line.strip().split()
            if len(parts) >= 2:
                ip, mac_addr = parts[0], parts[1].lower()
                if mac_addr == mac_norm:
                    print(f"✅ Found {mac_norm} at {ip} via {iface}")
                    return ip

    print(f"❌ No match found for {mac_norm}")
    return None


# ------------------- Ghost Mode Dialog -------------------
class GhostModeDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🔎 DIAG Mode – Device Scanner")
        self.resize(700, 400)

        layout = QVBoxLayout(self)

        # Title
        title = QLabel("📡 MAC ↔ IP ↔ Device Mapping (Live Scan)")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-weight: bold; font-size: 14px; color: #1e90ff;")
        layout.addWidget(title)

        # Table (3 columns now)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["MAC Address", "Device", "IP Address"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table)

        # Refresh button
        self.refresh_btn = QPushButton("🔄 Refresh Scan")
        self.refresh_btn.clicked.connect(self.load_data)
        layout.addWidget(self.refresh_btn)

        # Initial load
        self.load_data()

    def load_data(self):
        """Populate MAC → Device → IP mapping table."""
        self.table.setRowCount(0)

        # Load devices from pis.json
        devices = {}
        if PIS_JSON.exists():
            try:
                with open(PIS_JSON, "r") as f:
                    devices = json.load(f)
            except Exception:
                devices = {}

        for mac, dev_name in devices.items():
            ip = find_ip_from_mac(mac) or "❌ Not found"

            row = self.table.rowCount()
            self.table.insertRow(row)

            # Fill cells
            self.table.setItem(row, 0, QTableWidgetItem(mac))
            self.table.setItem(row, 1, QTableWidgetItem(dev_name))
            self.table.setItem(row, 2, QTableWidgetItem(ip))

            # Color coding
            if "❌" in ip or "Not found" in ip:
                for col in range(3):
                    self.table.item(row, col).setBackground(Qt.GlobalColor.red)
                    self.table.item(row, col).setForeground(Qt.GlobalColor.white)
            else:
                for col in range(3):
                    self.table.item(row, col).setBackground(Qt.GlobalColor.darkGreen)
                    self.table.item(row, col).setForeground(Qt.GlobalColor.white)
