from pyzbar.pyzbar import decode
from PIL import Image

def extract_qr_data(image_path):
    try:
        img = Image.open(image_path)
        decoded = decode(img)
        for d in decoded:
            text = d.data.decode()
            print(f"✅ QR Extracted: {text}")
            return text  # Wi-Fi credentials or router info
    except Exception as e:
        print(f"⚠️ QR Extraction failed: {e}")
    return None
