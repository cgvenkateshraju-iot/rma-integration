import sys
import os
import re
import json

def parse_network_devices(log):
    device_blocks = re.findall(r'(ath\d+\S*)\s+Link encap:(.*?)\n([\s\S]*?)(?=\n\S|$)', log)
    devices = []
    for device, encap, block in device_blocks:
        mac_match = re.search(r'HWaddr\s+([A-Fa-f0-9: -]+)', block)
        inet6_match = re.search(r'inet6 addr:\s+([a-f0-9:]+)/\d+', block)
        rx_bytes = re.search(r'RX bytes:(\d+)', block)
        tx_bytes = re.search(r'TX bytes:(\d+)', block)
        devices.append({
            'device': device,
            'encapsulation': encap.strip(),
            'mac': mac_match.group(1).strip() if mac_match else None,
            'inet6': inet6_match.group(1).strip() if inet6_match else None,
            'rx_bytes': int(rx_bytes.group(1)) if rx_bytes else 0,
            'tx_bytes': int(tx_bytes.group(1)) if tx_bytes else 0,
        })
    return devices

def main(input_folder, output_folder):
    sysstatus_path = os.path.join(input_folder, 'sysstatus.txt')
    if not os.path.exists(sysstatus_path):
        print(f"❌ {sysstatus_path} not found")
        return

    with open(sysstatus_path, 'r') as file:
        log_data = file.read()

    summary = {
        'network_devices': parse_network_devices(log_data)
    }

    os.makedirs(output_folder, exist_ok=True)
    output_path = os.path.join(output_folder, 'nets_summary.json')
    with open(output_path, 'w') as out_file:
        json.dump(summary, out_file, indent=4)

    print(f'✅ nets_summary.json saved to {output_path}')

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python net_process.py <input_folder> <output_folder>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
