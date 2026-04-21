# chip_status_parser.py

import os
import sys
import json
import re
import tarfile
import shutil

def detect_voicechip(systatus_text):
    found = "rgvoice" in systatus_text.lower()
    context = "Found 'rgvoice' in systatus.txt" if found else "Did not find 'rgvoice' in systatus.txt"
    return found, context

def detect_wifichip(systatus_text):
    found = "wifi0" in systatus_text.lower() and "wifi1" in systatus_text.lower()
    context = "Found 'wifi0' and 'wifi1' in systatus.txt" if found else "Did not find both 'wifi0' and 'wifi1' in systatus.txt"
    return found, context

def extract_lan_wan_ports(sysinfo_text):
    lan_match = re.search(r"lan_port_devname\s*[:=]\s*(.*)", sysinfo_text)
    wan_match = re.search(r"wan_port_devname\s*[:=]\s*(.*)", sysinfo_text)

    lan_ports = lan_match.group(1).strip().split() if lan_match else []
    wan_ports = wan_match.group(1).strip().split() if wan_match else []

    lan_expected = [f"eth{i}" for i in range(5)]
    wan_expected = ["eth5"]

    lan_status = all(port in lan_ports for port in lan_expected)
    wan_status = all(port in wan_ports for port in wan_expected)

    lan_context = "Found LAN ports eth0 to eth4" if lan_status else "Missing some LAN ports eth0 to eth4"
    wan_context = "Found WAN port eth5" if wan_status else "Missing WAN port eth5"

    return (lan_status, lan_context), (wan_status, wan_context)

def get_latest_psyslog_file(folder):
    if not folder or not os.path.exists(folder):
        print(f"❌ Psyslog folder missing: {folder}")
        return None

    files = [
        os.path.join(folder, f) for f in os.listdir(folder)
        if os.path.isfile(os.path.join(folder, f))
    ]
    return max(files, key=os.path.getmtime) if files else None



# def extract_psyslog(tar_path, zip_id):
#     extract_base = os.path.join("local_json", zip_id)
#     psyslog_dir = os.path.join(extract_base, "psyslog-app", "psyslog")

#     if os.path.exists(psyslog_dir):
#         print(f"🛑 Skipping extraction — already exists: {psyslog_dir}")
#         return psyslog_dir

#     try:
#         os.makedirs(extract_base, exist_ok=True)
#         with tarfile.open(tar_path, "r:gz") as tar:
#             tar.extractall(path=os.path.join(extract_base, "psyslog-app"))
#         print(f"✅ Extracted psyslog to {psyslog_dir}")
#     except Exception as e:
#         print(f"❌ Failed to extract {tar_path}: {e}")
#         return None

#     return psyslog_dir


def extract_psyslog(tar_path, zip_id, debug=False):
    extract_base = os.path.join("local_json", zip_id)
    psyslog_dir = os.path.join(extract_base, "psyslog-app", "psyslog")

    # Check if already extracted and contains files
    if os.path.exists(psyslog_dir) and os.path.isdir(psyslog_dir) and os.listdir(psyslog_dir):
        if debug:
            print(f"🛑 Skipping extraction — psyslog already exists and is non-empty: {psyslog_dir}")
        return psyslog_dir

    try:
        os.makedirs(extract_base, exist_ok=True)
        if debug:
            print(f"📦 Extracting {tar_path} to {extract_base}/psyslog-app ...")
        with tarfile.open(tar_path, "r:gz") as tar:
            tar.extractall(path=os.path.join(extract_base, "psyslog-app"))
        if debug:
            print(f"✅ Extracted psyslog to {psyslog_dir}")
    except tarfile.ReadError:
        print(f"❌ Not a valid tar.gz archive: {tar_path}")
        return None
    except Exception as e:
        print(f"❌ Failed to extract {tar_path}: {e}")
        return None

    return psyslog_dir


# def check_ddr_flash_usb_pots_from_log(log_path, systatus_path):
#     ddr_ok = flash_ok = usb_ok = pots_ok = False

#     try:
#         with open(systatus_path, "r", errors="ignore") as f:
#             in_df = False
#             for line in f:
#                 if "============ df -h ============" in line:
#                     in_df = True
#                     continue
#                 if in_df and "============ mount ============" in line:
#                     break
#                 if in_df and "/mnt/usb" in line:
#                     usb_ok = True
#                     break
#     except Exception as e:
#         print(f"❌ Failed to read systatus.txt for USB check: {e}")

#     if log_path:
#         try:
#             with open(log_path, "r", errors="ignore") as f:
#                 content = f.read()
#                 ddr_ok = bool(re.search(r"Starting kernel\s+\.\.\.", content))
#                 flash_ok = "MMC read: dev # 0, block # 51746, count 24576 ... 24576 blocks read: OK" in content
#                 pots_ok = "potsmgr" in content
#         except Exception as e:
#             print(f"❌ Failed to read psyslog log: {e}")

#     return ddr_ok, flash_ok, usb_ok, pots_ok

def check_ddr_flash_usb_pots_from_log(log_path, systatus_path):
    ddr_ok = flash_ok = usb_ok = pots_ok = False

    try:
        with open(systatus_path, "r", errors="ignore") as f:
            in_df = False
            for line in f:
                if "============ df -h ============" in line:
                    in_df = True
                    continue
                if in_df and "============ mount ============" in line:
                    break
                if in_df and "/mnt/usb" in line:
                    usb_ok = True
                    break
    except Exception as e:
        print(f"❌ Failed to read systatus.txt for USB check: {e}")

    if log_path:
        try:
            with open(log_path, "r", errors="ignore") as f:
                content = f.read()

                # DDR check
                ddr_ok = bool(re.search(r"Starting kernel\s+\.\.\.", content))

                # FLASH check (dynamic block/count match)
                flash_ok = bool(re.search(
                    r"MMC read: dev # \d+, block # \d+, count \d+.*?\d+ blocks read: OK",
                    content
                ))

                # POTS check
                pots_ok = "potsmgr" in content
        except Exception as e:
            print(f"❌ Failed to read psyslog log: {e}")

    return ddr_ok, flash_ok, usb_ok, pots_ok


def main(input_folder, output_folder):
    systatus_path = os.path.join(input_folder, "sysstatus.txt")
    sysconf_path = os.path.join(input_folder, "sysconf.txt")
    sysinfo_path = os.path.join(input_folder, "sysinfo.txt")
    zip_id = os.path.basename(input_folder)
    tar_path = os.path.join(input_folder, "psyslog-app.tar.gz")
    if not os.path.exists(tar_path):
        print(f"❌ psyslog-app.tar.gz missing: {tar_path}")
        return


    if not all(os.path.exists(p) for p in [systatus_path, sysconf_path, sysinfo_path]):
        print("❌ Required files not found.")
        return

    with open(systatus_path, "r") as f:
        systatus_text = f.read()
    with open(sysconf_path, "r") as f:
        sysconf_text = f.read()
    with open(sysinfo_path, "r") as f:
        sysinfo_text = f.read()

    voice_status, voice_context = detect_voicechip(systatus_text)
    wifi_status, wifi_context = detect_wifichip(systatus_text)
    (lan_status, lan_context), (wan_status, wan_context) = extract_lan_wan_ports(sysinfo_text)

    psyslog_path = extract_psyslog(tar_path, zip_id)
    if not psyslog_path:
        print("❌ Skipping chip status: psyslog extraction failed.")
        return

    latest_log_file = get_latest_psyslog_file(psyslog_path)
    if not latest_log_file:
        print("❌ No latest psyslog file found in extracted path.")
        return

    print(f"🔍 Selected log file for DDR/Flash check: {latest_log_file}")

    # Optional debug preview
    try:
        if not os.access(latest_log_file, os.R_OK):
            print(f"⚠️ Log file not readable, attempting to chmod: {latest_log_file}")
            os.chmod(latest_log_file, 0o644)  # Owner read/write, others read

        with open(latest_log_file, "r", errors="ignore") as dbg:
            content_preview = dbg.read()
            print("🔍 Preview (first 300 chars):")
            print(content_preview[:300])
    except Exception as e:
        print(f"❌ Error reading log file for preview: {e}")


    ddr_status, flash_status, usb_status, pots_status = check_ddr_flash_usb_pots_from_log(
        latest_log_file, systatus_path
    )


    status = {
        "voicechip": {"status": voice_status, "context": voice_context},
        "ddr": {
            "status": ddr_status,
            "context": "Found 'Starting kernel ...'" if ddr_status else "Missing 'Starting kernel ...'"
        },
        "flash": {
            "status": flash_status,
            "context": "Found expected MMC read block message" if flash_status else "Missing flash read log"
        },
        "usb": {
            "status": usb_status,
            "context": "Found '/mnt/usb' in 'df -h'" if usb_status else "Missing '/mnt/usb' in df -h"
        },
        "pots": {
            "status": pots_status,
            "context": "Found 'potsmgr' in log" if pots_status else "Missing 'potsmgr' in log"
        },
        "wifichip": {"status": wifi_status, "context": wifi_context},
        "lan": {"status": lan_status, "context": lan_context},
        "wan": {"status": wan_status, "context": wan_context}
    }

    os.makedirs(output_folder, exist_ok=True)
    output_path = os.path.join(output_folder, "chip_status.json")
    try:
        # Fix ownership if not writable
        if not os.access(output_folder, os.W_OK):
            print(f"⚠️ Ownership issue detected — trying to fix...")
            os.system(f"chown -R {os.getlogin()}:{os.getlogin()} {output_folder} 2>/dev/null")


        with open(output_path, "w") as f:
            json.dump(status, f, indent=4)

        print(f"✅ chip_status.json generated at {output_path}")
    except PermissionError as e:
        print(f"❌ Still no permission to write chip_status.json: {e}")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")


    print(json.dumps(status, indent=2))

    print(f"✅ chip_status.json generated at {output_path}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python chip_status_parser.py <input_folder> <output_folder>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
