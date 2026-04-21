import cv2
import easyocr
import os
import json
import re
from char_fix import find_best_match




# === CONFIG ===
device_model = "Calix-GS5229E"
image_path = os.path.join("cred_dump", "s1.jpg")
output_path = os.path.join("cred_dump", "router_info.json")
config_path = os.path.join("device_config.json")

reader = easyocr.Reader(['en'], gpu=False)

def crop_label_area(image):
    h, w = image.shape[:2]
    return image[490:670, 380:1100] if h >= 670 and w >= 1100 else None

def clean_mac(mac):
    mac = mac.replace('O', '0').replace('o', '0').replace('B', '8')
    mac = re.sub(r'[^A-Fa-f0-9]', '', mac.upper())
    if len(mac) < 12:
        mac = mac.ljust(12, '0')
    mac = mac[:12]
    return ':'.join([mac[i:i+2] for i in range(0, 12, 2)])

def extract_with_ocr():
    config = load_device_config("device_config.json", "Calix-GS5229E")
    process_image("cred_dump/s1.jpg", "cred_dump/router_info.json", config)

def load_device_config(config_path, model):
    with open(config_path, "r") as f:
        config = json.load(f)
    return config.get(model, {})

def apply_fallback_fix(value, fix_config):
    fixed = value
    if "replace" in fix_config:
        for old, new in fix_config["replace"].items():
            fixed = fixed.replace(old, new)
    if fix_config.get("min_alpha") and sum(c.isalpha() for c in fixed) < fix_config["min_alpha"]:
        return None
    if fix_config.get("min_digit") and sum(c.isdigit() for c in fixed) < fix_config["min_digit"]:
        return None
    return fixed

def extract_fields(lines, config):
    fields_cfg = config.get("fields", {})
    extracted = {}
    used_lines = set()
    raw_lines = [line.strip().strip("{}=:. ").replace('l =', '') for line in lines]

    for field, rules in fields_cfg.items():
        found = False
        pattern = rules.get("pattern")
        keywords = rules.get("keywords", [])
        fix_config = rules.get("fallback_fix", {})

        if not pattern and "default" not in rules:
            print(f"⚠️ Skipping field '{field}' — no pattern or default specified.")
            continue

        # Step 1: Keyword-based match
        if pattern:
            for line in raw_lines:
                if line in used_lines:
                    continue
                if any(kw in line.lower() for kw in keywords):
                    match = re.search(pattern, line, re.I)
                    if match:
                        raw_val = match.group(1)
                        corrected = find_best_match(raw_val, pattern)
                        if field == "MAC":
                            corrected = clean_mac(corrected)
                        elif fix_config:
                            corrected = apply_fallback_fix(corrected, fix_config)
                        extracted[field] = corrected
                        used_lines.add(line)
                        found = True
                        break

        # Step 2: Pattern-only fallback
        if not found and pattern:
            for line in raw_lines:
                if line in used_lines:
                    continue
                match = re.search(pattern, line)
                if match:
                    raw_val = match.group(1)
                    corrected = find_best_match(raw_val, pattern)
                    if field == "MAC":
                        corrected = clean_mac(corrected)
                    elif fix_config:
                        corrected = apply_fallback_fix(corrected, fix_config)
                    extracted[field] = corrected
                    used_lines.add(line)
                    found = True
                    break

        # Step 3: Default fallback
        if not found and "default" in rules:
            extracted[field] = rules["default"]

    return extracted

def process_image(image_path, output_path, config):
    image = cv2.imread(image_path)
    if image is None:
        print(f"❌ Image not found: {image_path}")
        return

    cropped = crop_label_area(image)
    if cropped is None or cropped.size == 0:
        print("⚠️ Crop failed — check image size.")
        return

    rgb = cv2.cvtColor(cropped, cv2.COLOR_BGR2RGB)
    results = reader.readtext(rgb, detail=0)
    print(f"\n🔍 OCR Output for {os.path.basename(image_path)}:")
    for line in results:
        print(" ", line)

    info = extract_fields(results, config)

    with open(output_path, "w") as f:
        json.dump(info, f, indent=4)

    print(f"\n✅ Final Router Info Saved To → {output_path}")
    print(json.dumps(info, indent=4))

# === RUN ===
device_config = load_device_config(config_path, device_model)
process_image(image_path, output_path, device_config)


if __name__ == "__main__":
    device_model = "Calix-GS5229E"
    image_path = os.path.join("cred_dump", "s1.jpg")
    output_path = os.path.join("cred_dump", "router_info.json")
    config_path = os.path.join("device_config.json")

    config = load_device_config(config_path, device_model)
    process_image(image_path, output_path, config)


# import pytesseract
# from PIL import Image, ImageEnhance, ImageFilter
# import json
# import re
# import os

# # Load image path
# image_path = os.path.join("cred_dump", "cred_info.jpeg")

# def preprocess_image(path):
#     img = Image.open(path)
#     img = img.convert('L')  # Grayscale
#     img = img.filter(ImageFilter.SHARPEN)
#     img = img.point(lambda x: 0 if x < 160 else 255, '1')  # Thresholding
#     return img

# def clean_mac(mac):
#     mac = mac.replace('O', '0').replace(' ', '').replace('-', '').replace('.', '')
#     if ':' not in mac and len(mac) == 12:
#         return ':'.join([mac[i:i+2] for i in range(0, 12, 2)])
#     return mac

# def extract_info(text):
#     pattern_map = {
#         "SSID": r"SSID:\s*([^\s]+)",
#         "MAC": r"MAC:\s*([^\s]+)",
#         "WPA_Key": r"WPA\s*Key:\s*([^\s]+)",
#         "IP_Address": r"IP\s*Address:\s*([^\s]+)",
#         "UserPass": r"User/Password:\s*(\w+)/(\w+)"
#     }

#     info = {}
#     for key, pattern in pattern_map.items():
#         match = re.search(pattern, text, re.IGNORECASE)
#         if match:
#             if key == "UserPass":
#                 info["User"] = match.group(1)
#                 info["Password"] = match.group(2)
#             elif key == "MAC":
#                 info[key] = clean_mac(match.group(1))
#             else:
#                 info[key] = match.group(1).replace('\u00a2', 'C')  # Replace encoding artifacts

#     return [info] if info else []

# # OCR Processing
# pre_img = preprocess_image(image_path)
# ocr_text = pytesseract.image_to_string(pre_img)

# # Extracted Info
# router_data = extract_info(ocr_text)

# # Save to JSON
# output_path = os.path.join("cred_dump", "router_info.json")
# with open(output_path, "w") as f:
#     json.dump(router_data, f, indent=4)

# print(f"✅ Extracted router info saved to: {output_path}")
