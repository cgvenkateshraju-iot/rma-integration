import cv2
import pytesseract
import json
import re
import os

# Paths
image_path = "cred_dump/last_snap.jpg"
debug_path = "cred_dump/debug_processed.jpg"
output_path = "cred_dump/router_info.json"
os.makedirs("cred_dump", exist_ok=True)

# Step 1: Preprocess using OpenCV
def preprocess_cv2(path):
    img = cv2.imread(path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    thresh = cv2.adaptiveThreshold(blur, 255,
                                   cv2.ADAPTIVE_THRESH_MEAN_C,
                                   cv2.THRESH_BINARY_INV, 15, 8)
    cv2.imwrite(debug_path, thresh)
    return thresh

# Step 2: MAC fix
def clean_mac(mac):
    mac = mac.replace('O', '0').replace(' ', '').replace('-', '').replace('.', '')
    if ':' not in mac and len(mac) == 12:
        return ':'.join([mac[i:i+2] for i in range(0, 12, 2)])
    return mac

# Step 3: Extract info
def extract_info(text):
    pattern_map = {
        "SSID": r"SSID[:\s]+([^\s]+)",
        "MAC": r"MAC[:\s]+([^\s]+)",
        "WPA_Key": r"WPA[\s_]*Key[:\s]+([^\s]+)",
        "IP_Address": r"IP[\s_]*Address[:\s]+([^\s]+)",
        "UserPass": r"User/?Password[:\s]+(\w+)/(\w+)"
    }

    info = {}
    for key, pattern in pattern_map.items():
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            if key == "UserPass":
                info["User"] = match.group(1)
                info["Password"] = match.group(2)
            elif key == "MAC":
                info[key] = clean_mac(match.group(1))
            else:
                info[key] = match.group(1)
    return [info] if info else []

# Step 4: OCR pipeline
try:
    processed_img = preprocess_cv2(image_path)
    ocr_text = pytesseract.image_to_string(processed_img)

    print("🔍 OCR Raw Text:\n" + "-"*30 + f"\n{ocr_text}\n" + "-"*30)

    router_data = extract_info(ocr_text)
    with open(output_path, "w") as f:
        json.dump(router_data, f, indent=4)

    print(f"✅ Extracted router info saved to: {output_path}")
    print(f"🖼️ Debug image saved to: {debug_path}")
except Exception as e:
    print(f"❌ OCR processing failed: {e}")
