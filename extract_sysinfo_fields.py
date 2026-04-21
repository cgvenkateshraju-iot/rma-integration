import os
import sys
import json
def extract_fields_from_sysinfo(sysinfo_path):
    fields = {
        "Product Type": "N/A",
        "MFG S/N": "N/A",
        "FSAN S/N": "N/A",
        "SW Release Ver": "N/A",
        "Kernel Version": "N/A"
    }
    if not os.path.exists(sysinfo_path):
        print(f"❌ sysinfo.txt not found: {sysinfo_path}")
        return fields
    with open(sysinfo_path, "r") as file:
        for line in file:
            line = line.strip()
            # Extract product type from "Calix ONT GS5239E" line
            if line.startswith("Calix ONT"):
                fields["Product Type"] = line
            for key in fields:
                if key in line:
                    fields[key] = line.split(":", 1)[-1].strip()
    return fields
if __name__ == "__main__":
    input_folder = sys.argv[1]
    output_folder = sys.argv[2]
    sysinfo_txt_path = os.path.join(input_folder, "sysinfo.txt")
    json_output_path = os.path.join(output_folder, "sysinfo_summary.json")
    new_data = extract_fields_from_sysinfo(sysinfo_txt_path)
    # 🔍 Log any fields that were not found
    for key in new_data:
        if new_data[key] == "N/A":
            print(f"⚠ Missing field in sysinfo.txt: {key}")
    # Merge into existing summary if any
    if os.path.exists(json_output_path):
        with open(json_output_path, "r") as f:
            existing_data = json.load(f)
    else:
        existing_data = {}
    existing_data.update(new_data)
    with open(json_output_path, "w") as f:
        json.dump(existing_data, f, indent=2)
    print(f"sysinfo_summary.json updated at {json_output_path}")