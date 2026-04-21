    # router_extractor_lite_fast.py
# Fast OCR to extract router fields from a photo of a router label.
# Pipeline: EasyOCR + a few strong OpenCV variants (optional), 0/90/180/270° rotations,
# tiny param sweep, field-smart parsing & sanitizing. No transformers needed.
#
# Usage examples:
#   python3 router_extractor_lite_fast.py --image ../cred_dump/s1.jpg --out ../cred_dump/router_info.json --roi br
#   python3 router_extractor_lite_fast.py --image ../cred_dump/s1.jpg --out ../cred_dump/router_info.json --roi auto --debug-dir ../cred_dump/_debug
#
# Dependencies:
#   pip install easyocr pillow
#   (optional, recommended for better OCR): pip install opencv-python-headless numpy

import argparse
import json
import os
import re
from typing import Dict, Optional, List, Tuple

import easyocr

# ------------ Optional: OpenCV ------------
try:
    import cv2
    import numpy as np
    OPENCV_OK = True
except Exception:
    OPENCV_OK = False


# ===================== Sanitizers =====================
def normalize_spaces(s: str) -> str:
    s = (s or "").replace("\n", " ").replace("\r", " ")
    return re.sub(r"\s{2,}", " ", s).strip()


def is_ip(s: str) -> bool:
    s = s.strip()
    m = re.fullmatch(r"(\d{1,3})(?:\.(\d{1,3})){3}", s)
    if not m:
        return False
    try:
        parts = [int(p) for p in s.split(".")]
    except ValueError:
        return False
    return all(0 <= p <= 255 for p in parts)


# Common OCR confusions mapped contextually
AMBIG_MAP = {"O": "0", "o": "0", "I": "1", "l": "1", "|": "1", "S": "5", "s": "5", "B": "8", "Z": "2", "Q": "0"}


def normalize_mac(s: str) -> Optional[str]:
    if not s:
        return None
    s = "".join(AMBIG_MAP.get(c, c) for c in s).upper()
    s = re.sub(r"[^0-9A-F]", "", s)
    if len(s) != 12:
        return None
    return ":".join(s[i:i + 2] for i in range(0, 12, 2))


def might_be_password(s: str) -> bool:
    s = s.strip()
    if len(s) < 6:
        return False
    if is_ip(s):
        return False
    if not re.search(r"[A-Za-z0-9]", s):
        return False
    return True


def sanitize_fields(fields: Dict) -> Dict:
    out = {
        "SSID": None, "MAC": None, "WPA_Key": None, "IP_Address": None,
        "Password": None, "Serial_No": None, "Model_No": None, "MTA_MAC": None
    }
    out.update({k: v for k, v in fields.items() if k in out})

    out["SSID"] = normalize_spaces(out.get("SSID") or "") or None
    out["MAC"] = normalize_mac(out.get("MAC") or "") or None
    out["MTA_MAC"] = normalize_mac(out.get("MTA_MAC") or "") or None

    ip = out.get("IP_Address")
    out["IP_Address"] = ip if (ip and is_ip(ip)) else None

    for k in ["WPA_Key", "Password", "Serial_No", "Model_No"]:
        v = normalize_spaces(out.get(k) or "")
        out[k] = v or None

    if out["WPA_Key"] and not might_be_password(out["WPA_Key"]):
        out["WPA_Key"] = None
    if out["Password"] and not might_be_password(out["Password"]):
        out["Password"] = None

    return out


# ===================== Parsers (heuristics) =====================
def looks_like_label(s: str) -> bool:
    l = s.lower()
    for k in (
        "ssid", "wi-fi", "wifi name", "mac", "mta mac", "wpa", "hpa", "key", "wifi key",
        "ip", "ip address", "password", "user/password", "serial", "serial no", "s/n", "model", "passkord"
    ):
        if k in l:
            return True
    return False


def try_next_value(text: List[str], idx: int) -> Optional[str]:
    for j in range(idx + 1, min(idx + 3, len(text))):
        cand = text[j].strip(" :|,;")
        if not cand:
            continue
        if looks_like_label(cand):
            continue
        if re.fullmatch(r"[\W_]+", cand):
            continue
        return cand
    return None


def fix_ip_fragment(fragment: str) -> Optional[str]:
    """
    Convert strings like '492 168' or '192 168 1 1' to dotted IP.
    Also fixes common OCR slip 492 -> 192.
    """
    f = fragment.replace(",", " ").replace(":", " ").replace("|", "1")
    f = re.sub(r"[^\d\s\.]", " ", f)
    tokens = [t for t in re.split(r"[\s\.]+", f) if t]
    if tokens and tokens[0] == "492":
        tokens[0] = "192"
    if len(tokens) == 2 and tokens[0].isdigit() and tokens[1].isdigit():
        guess = f"{tokens[0]}.{tokens[1]}.1.1"
        return guess if is_ip(guess) else None
    nums = [t for t in tokens if t.isdigit()]
    if len(nums) >= 4:
        ip = ".".join(nums[:4])
        return ip if is_ip(ip) else None
    return None


def gather_mac_candidates(lines: List[str]) -> List[str]:
    cands, seen, out = [], set(), []
    for ln in lines:
        for m in re.finditer(r"[0-9A-Fa-fOIl|SsbB:\-\.]{12,}", ln):
            mm = normalize_mac(m.group(0))
            if mm:
                cands.append(mm)
    for m in cands:
        if m not in seen:
            out.append(m)
            seen.add(m)
    return out


def extract_fields(lines: List[str]) -> Dict:
    fields = {
        "SSID": None, "MAC": None, "WPA_Key": None, "IP_Address": None,
        "Password": None, "Serial_No": None, "Model_No": None, "MTA_MAC": None
    }

    for i, line in enumerate(lines):
        l = line.lower()

        # SSID
        if "ssid" in l and not fields["SSID"]:
            m = re.search(r"ssid[:\s\-]*([A-Za-z0-9_\-\.]{3,})", line, re.I)
            fields["SSID"] = m.group(1) if m else try_next_value(lines, i)

        # MTA MAC
        if "mta mac" in l and not fields["MTA_MAC"]:
            v = try_next_value(lines, i)
            fields["MTA_MAC"] = normalize_mac(v) if v else None

        # MAC
        if "mac" in l and not fields["MAC"]:
            v = try_next_value(lines, i)
            fields["MAC"] = normalize_mac(v) if v else None

        # WPA / HPA / key
        if (re.search(r"\b[wvhh]?pa\b", l) or "wifi key" in l or re.search(r"\bkey\b", l)) and not fields["WPA_Key"]:
            m = re.search(r"(?:wpa|hpa|wifi key|key)[:\s\-]*([^\s,;]+)", line, re.I)
            if m and might_be_password(m.group(1)):
                fields["WPA_Key"] = m.group(1)
            else:
                v = try_next_value(lines, i)
                if v and might_be_password(v):
                    fields["WPA_Key"] = v

        # IP Address
        if ("ip address" in l or re.fullmatch(r"ip.*", l)) and not fields["IP_Address"]:
            m = re.search(r"(?:ip(?:\s*address)?)[:\s\-]*([0-9\.\s]{3,})", line, re.I)
            if m:
                ip = fix_ip_fragment(m.group(1))
                if ip:
                    fields["IP_Address"] = ip
            if not fields["IP_Address"]:
                v = try_next_value(lines, i)
                if v:
                    ip = fix_ip_fragment(v)
                    if ip:
                        fields["IP_Address"] = ip

        # Password / User Password
        if ("password" in l or re.search(r"\bpass\w{0,4}\b", l)) and not fields["Password"]:
            m = re.search(r"(?:user\/?pass\w{0,4}|password)[:\s\-]*([^\s,;]+)", line, re.I)
            if m and might_be_password(m.group(1)):
                fields["Password"] = m.group(1)
            else:
                v = try_next_value(lines, i)
                if v and might_be_password(v):
                    fields["Password"] = v

        # Serial
        if ("serial" in l or "s/n" in l) and not fields["Serial_No"]:
            nums = re.findall(r"\b\d{10,15}\b", line)
            if nums:
                fields["Serial_No"] = max(nums, key=len)
            else:
                v = try_next_value(lines, i)
                if v:
                    nums = re.findall(r"\b\d{10,15}\b", v)
                    if nums:
                        fields["Serial_No"] = max(nums, key=len)

        # Model
        if "model" in l and not fields["Model_No"]:
            m = re.search(r"model[:\s\-]*([A-Za-z0-9\-]+)", line, re.I)
            if m:
                fields["Model_No"] = m.group(1)

    # Sweep for MACs if missing
    if not fields["MAC"] or not fields["MTA_MAC"]:
        macs = gather_mac_candidates(lines)
        if macs and not fields["MAC"]:
            fields["MAC"] = macs[0]
        if len(macs) > 1 and not fields["MTA_MAC"]:
            fields["MTA_MAC"] = macs[1]

    # If IP still missing, try any 4-number sequence in all text
    if not fields["IP_Address"]:
        joined = "\n".join(lines)
        for frag in re.findall(r"(?:\d{1,3}[ \.]){3}\d{1,3}", joined):
            ip = fix_ip_fragment(frag)
            if ip:
                fields["IP_Address"] = ip
                break

    # Calix-ish model token (e.g., GS5229E / G55229E variants)
    if (not fields["Model_No"]) or (fields["Model_No"] and len(fields["Model_No"]) <= 3):
        for ln in lines:
            # Accept G + (S or 5) + 3–5 digits + optional letter
            m = re.search(r"\bG(?:S|5)\s*\d{3,5}[A-Za-z]?\b", ln)
            if m:
                fields["Model_No"] = m.group(0).replace(" ", "")
                break

    return sanitize_fields(fields)


# ===================== OCR helpers =====================
ALLOW = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_:./\\"
PARAMS = [
    {"paragraph": False},  # line-by-line (often best for labels)
    {"paragraph": True},   # paragraph merge
]


def ocr_lines(reader, img, params: dict) -> List[str]:
    # Try with allowlist; if that yields nothing, retry without allowlist (more permissive)
    lines = reader.readtext(img, detail=0, allowlist=ALLOW, **params)
    out = [normalize_spaces(x) for x in lines if isinstance(x, str) and len(normalize_spaces(x)) >= 2]
    if not out:
        lines = reader.readtext(img, detail=0, **params)
        out = [normalize_spaces(x) for x in lines if isinstance(x, str) and len(normalize_spaces(x)) >= 2]
    return out


def score_lines(lines: List[str]) -> float:
    txt = "\n".join(lines).lower()
    score = 0.0
    for k in ("ssid", "mac", "ip", "password", "user/pass", "wpa", "key", "serial", "model", "calix"):
        if k in txt:
            score += 1.0
    score += 0.5 * len(re.findall(r"[0-9A-Fa-fOIl|SsbB:\-\.]{12,}", txt))     # hex-ish blobs
    score += 0.5 * len(re.findall(r"(?:\d{1,3}[ \.]){1,3}\d{1,3}", txt))      # ip-like
    return score


def crop_quadrant(img, roi: str):
    if not OPENCV_OK:
        return img
    h, w = img.shape[:2]
    if roi == "tl":
        return img[0: h // 2, 0: w // 2]
    if roi == "tr":
        return img[0: h // 2, w // 2: w]
    if roi == "bl":
        return img[h // 2: h, 0: w // 2]
    if roi == "br":
        return img[h // 2: h, w // 2: w]
    return img  # full


def preprocess_variants(path: str, roi: str) -> List:
    """
    Build a small set of strong variants quickly:
      - 0/90/180/270 rotations
      - CLAHE + sharpen
      - Otsu + adaptive threshold + inverted adaptive
      - Mild upscale if small
    """
    if not (OPENCV_OK and os.path.exists(path)):
        return [path]

    img = cv2.imread(path)
    if img is None:
        return [path]

    img = crop_quadrant(img, roi)
    mats = []

    rotations = [
        img,
        cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE),
        cv2.rotate(img, cv2.ROTATE_180),
        cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE),
    ]

    for base in rotations:
        gray = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(gray)
        blur = cv2.GaussianBlur(clahe, (0, 0), sigmaX=1.0)
        sharp = cv2.addWeighted(clahe, 1.6, blur, -0.6, 0)

        _, otsu = cv2.threshold(sharp, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        adapt = cv2.adaptiveThreshold(sharp, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                      cv2.THRESH_BINARY, 31, 10)
        inv = cv2.bitwise_not(adapt)

        for m in [sharp, otsu, adapt, inv]:
            h, w = m.shape[:2]
            if max(h, w) < 1300:
                m = cv2.resize(m, (int(w * 1.6), int(h * 1.6)), interpolation=cv2.INTER_CUBIC)
            mats.append(m)

    return mats


def best_ocr_lines_for_roi(reader, image_path: str, gpu: bool, roi: str,
                           debug_dir: Optional[str]) -> Tuple[List[str], float, Optional[str]]:
    candidates: List[Tuple[float, List[str], Optional[str]]] = []

    for idx, variant in enumerate(preprocess_variants(image_path, roi)):
        for p in PARAMS:
            try:
                lines = ocr_lines(reader, variant, p)
                if not lines:
                    continue
                sc = score_lines(lines)

                snap_path = None
                if debug_dir and OPENCV_OK and isinstance(variant, np.ndarray):
                    os.makedirs(debug_dir, exist_ok=True)
                    snap_path = os.path.join(debug_dir, f"roi-{roi}_v{idx}_{'para' if p.get('paragraph') else 'lines'}.png")
                    cv2.imwrite(snap_path, variant)
                    with open(os.path.join(debug_dir, f"{os.path.basename(snap_path)}.txt"), "w", encoding="utf-8") as f:
                        f.write("\n".join(lines))

                candidates.append((sc, lines, snap_path))
            except Exception:
                # ignore bad variant
                pass

    if not candidates:
        return [], -1e9, None

    best = max(candidates, key=lambda x: x[0])
    return best[1], best[0], best[2]


def best_ocr_lines(image_path: str, gpu: bool, roi: str, debug_dir: Optional[str]) -> Tuple[List[str], str, float]:
    reader = easyocr.Reader(['en'], gpu=gpu)

    rois = [roi] if roi != "auto" else ["br", "tr", "bl", "tl", "full"]
    best_lines, best_roi, best_score = [], rois[0], -1e9

    if not OPENCV_OK or not os.path.exists(image_path):
        # Fallback path when OpenCV is unavailable: plain read with two param sets
        for p in PARAMS:
            try:
                lines = ocr_lines(reader, image_path, p)
                sc = score_lines(lines)
                if sc > best_score:
                    best_lines, best_score = lines, sc
                    best_roi = "full"
            except Exception:
                pass
        return best_lines, best_roi, best_score

    for r in rois:
        lines, sc, _ = best_ocr_lines_for_roi(reader, image_path, gpu, r, debug_dir)
        if sc > best_score:
            best_lines, best_score, best_roi = lines, sc, r

    return best_lines, best_roi, best_score


# ===================== CLI =====================
def main():
    ap = argparse.ArgumentParser(description="Fast OCR to extract router fields (limited variants).")
    ap.add_argument("--image", "-i", required=True, help="Path to label image")
    ap.add_argument("--out", "-o", default="router_info.json", help="Path to write JSON")
    ap.add_argument("--gpu", action="store_true", help="Use GPU for EasyOCR if available")
    ap.add_argument("--roi", choices=["full", "tl", "tr", "bl", "br", "auto"], default="br",
                    help="Crop to quadrant before OCR. Use 'auto' to sweep all and pick best.")
    ap.add_argument("--debug-dir", default=None, help="If set, saves tried variants + OCR text here")
    args = ap.parse_args()

    lines, chosen_roi, score = best_ocr_lines(args.image, gpu=args.gpu, roi=args.roi, debug_dir=args.debug_dir)

    print(f"🔎 ROI chosen: {chosen_roi} (score={score:.2f})")
    print("📝 OCR lines:")
    for ln in lines:
        print("  -", ln)

    result = extract_fields(lines)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print("\n✅ Extracted fields:")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"💾 Saved to: {args.out}")


if __name__ == "__main__":
    main()
