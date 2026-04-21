import os
import re
import json
import sys

def main(input_folder, output_folder):
    sysstatus_path = os.path.join(input_folder, 'sysstatus.txt')
    output_path = os.path.join(output_folder, 'interfaces_mac.json')

    try:
        with open(sysstatus_path, 'r') as f:
            content = f.read()

        pattern = re.compile(r'^(eth\d+|wifi\d+)\s+Link encap:[^\n]*?HWaddr\s+([A-Fa-f0-9:-]+)', re.MULTILINE)

        mac_table = {}
        seen_interfaces = set()

        for match in pattern.finditer(content):
            iface = match.group(1).strip()
            raw_mac = match.group(2).strip()

            mac_parts = re.split('[:-]', raw_mac)
            normalized_mac = ':'.join(mac_parts[:6]).upper()

            if iface not in seen_interfaces:
                seen_interfaces.add(iface)
                mac_table[iface] = normalized_mac
            else:
                print(f"⚠ Duplicate found for interface {iface} — skipping")

        result = [{"Interface": iface, "MAC Address": mac} for iface, mac in mac_table.items()]

        os.makedirs(output_folder, exist_ok=True)
        with open(output_path, 'w') as f:
            json.dump(result, f, indent=4)
            print(f"✅ Saved {output_path} with {len(result)} unique interfaces")

    except FileNotFoundError:
        print(f"❌ File not found: {sysstatus_path}")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python interface_mac_parser.py <input_folder> <output_folder>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
