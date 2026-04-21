from qr_scanner import extract_qr_data
from tr064_extractor import tr064_get_info
import cred_infer
import json
import os


def main():
    image_path = "cred_dump/s1.jpg"
    router_json_path = "cred_dump/router_info.json"

    print("\n🔍 Trying QR Code...")
    qr = extract_qr_data(image_path)
    if qr:
        with open(router_json_path, "w") as f:
            json.dump({"QR_Data": qr}, f, indent=4)
        return

    print("\n📡 Trying TR-064 API...")
    tr = tr064_get_info()
    if tr:
        with open(router_json_path, "w") as f:
            json.dump({"TR064_Data": tr}, f, indent=4)
        return

    print("\n📷 Falling back to OCR...")
    config = cred_infer.load_device_config("device_config.json", "Calix-GS5229E")
    cred_infer.process_image("cred_dump/s1.jpg", "cred_dump/router_info.json", config)


if __name__ == "__main__":
    main()
