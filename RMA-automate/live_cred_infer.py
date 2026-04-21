import cv2
import easyocr
import json
import os
import re

# === CONFIG ===
OUTPUT_PATH = "cred_dump/router_info.json"
reader = easyocr.Reader(['en'], gpu=False)

def clean_mac(mac):
    mac = mac.replace('O', '0').replace(' ', '').replace('-', '').replace('.', '')
    if ':' not in mac and len(mac) == 12:
        return ':'.join([mac[i:i+2] for i in range(0, 12, 2)])
    return mac

def extract_from_lines(lines):
    info = {}
    fallback = {"ssid": None, "mac": None, "wpa": None, "pwd": None}
    previous_label = ""

    for line in lines:
        raw = line.strip().strip("{}=:. ").replace('l =', '').replace('‘', '').replace('’', '')
        if not raw or len(raw) < 4:
            continue

        raw_lower = raw.lower()

        if "ssid" in raw_lower:
            previous_label = "ssid"
            continue
        elif "mac" in raw_lower:
            previous_label = "mac"
            continue
        elif "wpa" in raw_lower or "key" in raw_lower:
            previous_label = "wpa"
            continue
        elif "user" in raw_lower and "pass" in raw_lower:
            previous_label = "userpass"
            continue
        elif "admin" in raw_lower and "User" not in info:
            info["User"] = "admin"
            continue

        if previous_label == "ssid" and "SSID" not in info:
            info["SSID"] = raw
        elif previous_label == "mac" and "MAC" not in info:
            info["MAC"] = clean_mac(raw)
        elif previous_label == "wpa" and "WPA_Key" not in info:
            info["WPA_Key"] = raw
        elif previous_label == "userpass":
            if '/' in raw:
                parts = raw.split('/')
                if len(parts) == 2:
                    info["User"] = parts[0]
                    info["Password"] = parts[1]
        else:
            if re.fullmatch(r"[0-9A-Fa-f]{12}", raw):
                fallback["mac"] = clean_mac(raw)
            elif len(raw) >= 16 and any(c.isalpha() for c in raw) and any(c.isdigit() for c in raw):
                fallback["wpa"] = raw
            elif len(raw) >= 6 and any(c.isdigit() for c in raw) and any(c.isalpha() for c in raw):
                if raw.startswith("{"):
                    raw = raw[1:]
                fallback["pwd"] = raw
            elif len(raw) >= 4 and raw.isalnum():
                fallback["ssid"] = raw

        previous_label = ""

    if "SSID" not in info and fallback["ssid"]:
        info["SSID"] = fallback["ssid"]
    if "MAC" not in info and fallback["mac"]:
        info["MAC"] = fallback["mac"]
    if "WPA_Key" not in info and fallback["wpa"]:
        info["WPA_Key"] = fallback["wpa"]
    if "Password" not in info and fallback["pwd"]:
        info["Password"] = fallback["pwd"]
    if "IP_Address" not in info:
        info["IP_Address"] = "192.168.1.1"
    if "User" not in info:
        info["User"] = "admin"

    return info

def main_live_capture():
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("❌ Camera not found")
        return

    ret, frame = cap.read()
    if not ret:
        print("❌ Failed to grab initial frame")
        return

    h, w = frame.shape[:2]
    box_w, box_h = 750, 250
    margin_bottom = 10
    x1 = w // 2 - box_w // 2
    x2 = w // 2 + box_w // 2
    y2 = h - margin_bottom
    y1 = y2 - box_h

    print("📷 Press SPACE to capture | ESC to exit")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("❌ Failed to grab frame")
            break

        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
        cv2.putText(frame, "Place Label Inside Box", (x1, y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        cv2.imshow("Live OCR - Router Label", frame)
        key = cv2.waitKey(1)

        if key == 27:  # ESC
            break
        elif key == 32:  # SPACE
            cropped = frame[y1:y2, x1:x2]
            if cropped is None or cropped.size == 0:
                print("⚠️ Cropped area is empty. Make sure the label is inside the green box.")
                continue

            os.makedirs("cred_dump", exist_ok=True)
            cv2.imwrite("cred_dump/debug_captured.jpg", cropped)

            # === Image Preprocessing for Better OCR ===
            gray = cv2.cvtColor(cropped, cv2.COLOR_BGR2GRAY)
            gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            gray = cv2.bilateralFilter(gray, 9, 75, 75)
            clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
            enhanced = clahe.apply(gray)
            rgb = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2RGB)

            results = reader.readtext(rgb, detail=0, paragraph=True)

            print("\n🔍 OCR Results:")
            for line in results:
                print(" ", line)

            info = extract_from_lines(results)

            with open(OUTPUT_PATH, "w") as f:
                json.dump(info, f, indent=4)

            print("\n✅ Extracted Router Info:")
            print(json.dumps(info, indent=4))

    cap.release()
    cv2.destroyAllWindows()

# === RUN ===
main_live_capture()
