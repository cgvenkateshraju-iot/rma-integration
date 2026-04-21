import os
import re
import json
import sys

def main(input_folder, output_folder):
    sysstatus_path = os.path.join(input_folder, 'sysstatus.txt')

    eth_interfaces = set()
    wifi_interfaces = set()

    try:
        with open(sysstatus_path, 'r') as file:
            content = file.readlines()

        for line in content:
            match = re.match(r'^(eth\d+|wifi\d+)\s+Link encap:', line)
            if match:
                iface = match.group(1)
                iface_num = int(re.findall(r'\d+', iface)[0])
                if iface.startswith("eth"):
                    if iface_num >= 5:
                        wifi_interfaces.add(iface)
                    else:
                        eth_interfaces.add(iface)
                elif iface.startswith("wifi"):
                    wifi_interfaces.add(iface)

        result = {
            "interfaces": {
                "eth": sorted(eth_interfaces),
                "wifi": sorted(wifi_interfaces)
            }
        }

        os.makedirs(output_folder, exist_ok=True)
        output_path = os.path.join(output_folder, "network_interfaces.json")
        with open(output_path, "w") as outfile:
            json.dump(result, outfile, indent=4)
            print(f"✅ Saved interface info to {output_path}")
            print(json.dumps(result, indent=4))

    except FileNotFoundError:
        print(f"❌ File not found: {sysstatus_path}")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python extract_interfaces.py <input_folder> <output_folder>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
