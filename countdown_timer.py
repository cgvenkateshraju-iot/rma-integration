from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import QLabel, QVBoxLayout
from pathlib import Path
import json, time

STATE_FILE = Path.home() / "Desktop/Project/RMA-TEST-REPORT-AUTOMATION/timer_state.json"

def save_start_time(start_ts):
    with open(STATE_FILE, "w") as f:
        json.dump({"start_ts": start_ts}, f)

def load_start_time():
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r") as f:
                data = json.load(f)
                return data.get("start_ts")
        except Exception:
            return None
    return None

def reset_start_time():
    if STATE_FILE.exists():
        STATE_FILE.unlink()

class CountdownTimer:
    def __init__(self, parent_layout: QVBoxLayout, log_callback):
        self.log_callback = log_callback
        self.countdown_seconds = 0
        self.total_seconds = 300   # default 5 min
        self.timer = QTimer()
        self.timer.timeout.connect(self._tick)

        # Digital display
        self.timer_label = QLabel("00:00")
        self.timer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.timer_label.setStyleSheet("""
            QLabel {
                font-size: 28px;
                font-family: 'Consolas', 'Courier New', monospace;
                color: black;
                background-color: white;
                border: 2px solid #444;
                border-radius: 8px;
                padding: 6px;
            }
        """)

        # Clickable link
        self.link_label = QLabel("")
        self.link_label.setOpenExternalLinks(True)
        self.link_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.link_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.link_label.setStyleSheet("font-size: 14px; color: #1E90FF;")

        parent_layout.addWidget(self.timer_label)
        parent_layout.addWidget(self.link_label)

        # Resume timer if needed
        self.resume_if_needed()

    def resume_if_needed(self):
        """Check if a timer was running and resume from remaining time."""
        start_ts = load_start_time()
        if start_ts:
            elapsed = int(time.time() - start_ts)
            remaining = self.total_seconds - elapsed
            if remaining > 0:
                self.countdown_seconds = remaining
                self._update_display()
                self.timer.start(1000)
                self.log_callback(f"⏳ Resumed timer: {remaining} seconds left")
            else:
                self.timer_label.setText("00:00")
                self.log_callback("✅ Timer already expired")

    def start(self, seconds: int = 300):
        """Start countdown only if not already running (first log)."""
        self.total_seconds = seconds
        if not load_start_time():   # ✅ only set if no timer exists
            save_start_time(time.time())
            self.countdown_seconds = seconds
            self._update_display()
            self.link_label.setText("")
            self.log_callback(f"⏳ Timer started: {seconds} seconds")
            self.timer.start(1000)
        else:
            self.resume_if_needed()  # ✅ continue existing countdown

    def _update_display(self):
        minutes, seconds = divmod(self.countdown_seconds, 60)
        self.timer_label.setText(f"{minutes:02}:{seconds:02}")

    def _tick(self):
        self.countdown_seconds -= 1
        if self.countdown_seconds > 0:
            self._update_display()
            if self.countdown_seconds == 1:
                url = "http://localhost:8043/"
                self.link_label.setText(f'👉 <a href="{url}">{url}</a>')
                self.log_callback(f"Hit the START Button and click {url}")
        else:
            self._update_display()
            url = "http://localhost:8043/"
            self.link_label.setText(f'✅ Finished! Click START button and Open <a href="{url}">{url}</a>')
            self.log_callback("✅ Countdown finished")
            self.timer.stop()
            reset_start_time()

    def stop(self):
        """Stop early and clear saved state."""
        if self.timer.isActive():
            self.timer.stop()
            reset_start_time()
            self.timer_label.setText("⏹️ STOPPED")
            self.log_callback("⏹️ Countdown stopped")
