import os
import sys
import json
import re

def extract_device_block(content):
    match = re.search(r"<device>(.*?)</device>", content, re.DOTALL)
    return match.group(1).strip() if match else ""

def parse_key_value_block(block):
    data = {}
    pairs = re.findall(r"<([^/<>]+)>([^<]+)</\1>", block)
    for key, value in pairs:
        data[key] = value
    return data

def extract_wan_mode(content):
    match = re.search(r"<wan>.*?<mode>(.*?)</mode>.*?</wan>", content, re.DOTALL)
    return match.group(1).strip() if match else "N/A"

def extract_wan_type(sysinfo_text):
    match = re.search(r"wan_type\\s*[:=]\\s*(\\S+)", sysinfo_text)
    return match.group(1) if match else "N/A"

def main(input_folder, output_folder):
    sysconf_path = os.path.join(input_folder, "sysconf.txt")
    sysinfo_path = os.path.join(input_folder, "sysinfo.txt")

    if not os.path.exists(sysconf_path) or not os.path.exists(sysinfo_path):
        print("❌ Required files not found.")
        return

    with open(sysconf_path, "r") as f:
        sysconf_text = f.read()
    with open(sysinfo_path, "r") as f:
        sysinfo_text = f.read()

    device_block = extract_device_block(sysconf_text)
    device_data = parse_key_value_block(device_block)
    wan_mode = extract_wan_mode(sysconf_text)
    wan_type = extract_wan_type(sysinfo_text)

    combined = {
        "mode": device_data.get("mode", "N/A"),
        "role": device_data.get("role", "N/A"),
        "backhaul": device_data.get("backhaul", "N/A"),
        "wan_type": wan_type,
        "wan_mode": wan_mode
    }

    os.makedirs(output_folder, exist_ok=True)
    output_path = os.path.join(output_folder, "device_combined_summary.json")
    with open(output_path, "w") as f:
        json.dump(combined, f, indent=4)

    print(f"✅ device_combined_summary.json generated at {output_path}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python extract_device_info.py <input_folder> <output_folder>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
