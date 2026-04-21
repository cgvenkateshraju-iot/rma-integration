import json
import os
import sys

def should_display_certificate(device_summary, chip_status):
    mode = device_summary.get("mode", "").strip().lower()
    ddr = chip_status.get("ddr", {}).get("status", False)
    flash = chip_status.get("flash", {}).get("status", False)
    voicechip = chip_status.get("voicechip", {}).get("status", False)

    print(f"🔍 Device mode: '{mode}' → {'OK' if mode not in ['', 'unknown'] else 'FAIL'}")
    print(f"🔍 DDR status: {ddr}")
    print(f"🔍 Flash status: {flash}")
    print(f"🔍 Voicechip status: {voicechip}")

    if mode in ["", "unknown"]:
        return False, "Device mode is unknown"
    if not ddr:
        return False, chip_status.get("ddr", {}).get("context", "DDR check failed")
    if not flash:
        return False, chip_status.get("flash", {}).get("context", "Flash check failed")
    if not voicechip:
        return False, chip_status.get("voicechip", {}).get("context", "Voicechip check failed")

    return True, ""




def find_file(filename, primary_dir, fallback_dir):
    primary_path = os.path.join(primary_dir, filename)
    fallback_path = os.path.join(fallback_dir, filename)

    if os.path.exists(primary_path):
        return primary_path
    elif os.path.exists(fallback_path):
        return fallback_path
    else:
        return None

def main(input_folder, output_folder):
    device_path = find_file("device_combined_summary.json", input_folder, output_folder)
    chip_path = find_file("chip_status.json", input_folder, output_folder)

    print(f"📥 Searching JSONs in:")
    print(f"   - input_folder: {input_folder}")
    print(f"   - output_folder: {output_folder}")

    if not device_path:
        print("❌ device_combined_summary.json not found.")
        return
    if not chip_path:
        print("❌ chip_status.json not found.")
        return

    try:
        with open(device_path, "r") as f:
            device_summary = json.load(f)
        with open(chip_path, "r") as f:
            chip_status = json.load(f)
    except Exception as e:
        print(f"❌ Failed to load JSONs: {e}")
        return

    display, reason = should_display_certificate(device_summary, chip_status)

    result = {
        "display_certificate": display,
        "fail_reason": reason if not display else "unknown"
    }


    os.makedirs(output_folder, exist_ok=True)
    out_path = os.path.join(output_folder, "certificate_flag.json")

    try:
        with open(out_path, "w") as f:
            json.dump(result, f, indent=4)
        print(f"✅ certificate_flag.json generated at {out_path}: {result}")
    except Exception as e:
        print(f"❌ Failed to write output JSON: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python generate_cert_flag.py <input_folder> <output_folder>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])