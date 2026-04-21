import sys
import os
import re
import json

def main(input_folder, output_folder):
    sysinfo_path = os.path.join(input_folder, 'sysinfo.txt')
    output_path = os.path.join(output_folder, 'sysinfo_summary.json')

    product_type = "N/A"

    try:
        with open(sysinfo_path, 'r') as file:
            content = file.read()

        # Primary regex
        match = re.search(r'=+\s*sysinfo\s*=+\s*\n\s*(.+)', content, re.IGNORECASE)

        if match:
            product_type = match.group(1).strip()
            print(f"✅ Extracted Product Type: {product_type}")
        elif alt := re.search(r'Product Type\s*:\s*(.+)', content):
            product_type = alt.group(1).strip()
            print(f"✅ Fallback Extracted Product Type: {product_type}")
        else:
            print("❌ Could not find Product Type in sysinfo.txt")

        # Save to sysinfo_summary.json (append or create new)
        data = {}
        if os.path.exists(output_path):
            with open(output_path, 'r') as json_file:
                data = json.load(json_file)

        data["Product Type"] = product_type

        with open(output_path, 'w') as json_file:
            json.dump(data, json_file, indent=4)

        print(f"✅ Product Type saved to {output_path}")

    except FileNotFoundError:
        print(f"❌ File not found: {sysinfo_path}")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python product_type.py <input_folder> <output_folder>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
