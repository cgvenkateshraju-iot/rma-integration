# usb/state_cache.py

import os
import json

CACHE_PATH = "usb/usb_state.json"
DEFAULT_BITS = "0000"

def load_usb_state():
    if os.path.exists(CACHE_PATH):
        try:
            with open(CACHE_PATH, "r") as f:
                data = json.load(f)
                return data.get("usb_bits", DEFAULT_BITS)
        except Exception as e:
            print(f"⚠️ Failed to read USB state: {e}")
            return DEFAULT_BITS
    return DEFAULT_BITS

def save_usb_state(bits):
    with open(CACHE_PATH, "w") as f:
        json.dump({"usb_bits": bits}, f)
