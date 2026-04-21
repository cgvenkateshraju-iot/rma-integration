
# runner.py

import os
import sys
import subprocess
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DYNAMIC_DIR = SCRIPT_DIR  # Assuming all dynamic scripts are in the same dir

# Paths to dynamic processing scripts
SCRIPTS = [
    "mem_process.py",
    "net_process.py",
    "product_type.py",
    "chip_status_parser.py",
    "extract_device_info.py",
    "extract_interfaces.py",
    "interface_mac_parser.py",
    "generate_cert_flag.py",
    "insert_sysinfo_to_db.py",
    "utils.py"
]

def run_all(zip_id: str, input_folder: str, output_folder: str):
    print(f"\n🚀 Running full pipeline for ZIP ID: {zip_id}")
    for script in SCRIPTS:
        script_path = DYNAMIC_DIR / script
        print(f"▶ Running {script}...")

        if script == "insert_sysinfo_to_db.py":
            subprocess.run([sys.executable, str(script_path), output_folder])
        elif script == "querydb.py" or script == "query_memory.py":
            # Optional post-query/debug tool
            continue
        else:
            subprocess.run([sys.executable, str(script_path), input_folder, output_folder])

    print(f"✅ Completed processing for {zip_id}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python runner.py <zip_id> <usb_extracted_folder>")
        print("Example: python runner.py 632412007061 /media/cgv/USB DRIVE/extracted_files/632412007061")
        sys.exit(1)

    zip_id = sys.argv[1]
    input_folder = sys.argv[2]
    output_folder = SCRIPT_DIR / ".." / ".." / "local_json" / zip_id
    os.makedirs(output_folder, exist_ok=True)

    run_all(zip_id, input_folder, str(output_folder))
