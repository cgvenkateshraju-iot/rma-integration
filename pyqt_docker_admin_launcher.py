# pyqt_docker_admin_launcher.py
import os, sys, signal
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer

# Import the existing window without executing its __main__
from pyqt_docker_admin import Win  # your existing class

def main():
    app = QApplication(sys.argv)

    # Let Ctrl+C (SIGINT) close the app cleanly
    def _sigint_handler(*_):
        print("SIGINT received; exiting…", flush=True)
        app.quit()
    signal.signal(signal.SIGINT, _sigint_handler)

    # Nudge the Qt loop so Python signal handlers run
    tick = QTimer()
    tick.start(150)
    tick.timeout.connect(lambda: None)

    w = Win()
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
