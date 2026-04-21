# hub_engine.py

import os
import time
import shutil
from datetime import datetime
from log_server import process_log_file  # Must be exposed properly from log_server.py

# Directory setup
LOG_TRIGGER_DIR = "./log_trigger"
PROCESSED_DIR = os.path.join(LOG_TRIGGER_DIR, "processed")
LOG_EXTENSIONS = (".log", ".txt", ".csv")

# Ensure processed folder exists
os.makedirs(PROCESSED_DIR, exist_ok=True)

def is_valid_log(file):
    return file.endswith(LOG_EXTENSIONS)

def handle_new_log(log_path):
    try:
        print(f"[🟢] Processing log: {log_path}")
        zip_id = os.path.splitext(os.path.basename(log_path))[0]

        # Process the log file through main logic
        process_log_file(log_path, zip_id=zip_id)

        # Move to processed folder with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = os.path.join(PROCESSED_DIR, f"{zip_id}_{timestamp}.log")
        shutil.move(log_path, dest)
        print(f"[✔] Archived to: {dest}")

    except Exception as e:
        print(f"[❌] Failed to process {log_path}: {e}")

def initial_scan():
    print("[📦] Scanning for any existing logs in 'log_trigger/'...")
    existing_logs = [f for f in os.listdir(LOG_TRIGGER_DIR) if is_valid_log(f)]
    for file in existing_logs:
        log_path = os.path.join(LOG_TRIGGER_DIR, file)
        handle_new_log(log_path)

def monitor_logs():
    print("[🔍] Monitoring 'log_trigger/' for new incoming logs...")
    processed_files = set(os.listdir(PROCESSED_DIR))

    while True:
        try:
            current_files = [f for f in os.listdir(LOG_TRIGGER_DIR) if is_valid_log(f)]
            for file in current_files:
                log_path = os.path.join(LOG_TRIGGER_DIR, file)

                if file in processed_files:
                    continue

                handle_new_log(log_path)
                processed_files.add(file)

        except Exception as monitor_err:
            print(f"[⚠] Monitor error: {monitor_err}")

        time.sleep(3)  # Check every 3 seconds

if __name__ == "__main__":
    initial_scan()     # Handle existing logs on start
    monitor_logs()     # Start live monitoring
