#!/usr/bin/env python3
# Dynamic router label extractor (multi-device, multi-layout, no hardcoding).
# - EasyOCR + OpenCV
# - ROI sweep + merge
# - Label-anchored refinement from bounding boxes
# - Optional barcode augmentation (pyzbar)
# - Batch processing, per-image JSON + aggregate CSV/JSONL

import argparse, csv, glob, json, logging, os, re
from typing import Dict, Optional, List, Tuple

import easyocr
try:
    import cv2, numpy as np
    OPENCV_OK = True
except Exception:
    OPENCV_OK = False

try:
    from pyzbar.pyzbar import decode as zbar_decode
    ZBAR_OK = True
except Exception:
    ZBAR_OK = False


# ------------------------- logging -------------------------

def setup_logger(log_file: Optional[str], level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger("router_extractor")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False
    for h in list(logger.handlers):
        logger.removeHandler(h)
    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%Y-%m-%d %H:%M:%S")
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    if log_file:
        os.makedirs(os.path.dirname(os.path.abspath(log_file)) or ".", exist_ok=True)
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger


# ------------------------- config -------------------------

DEFAULT_CONFIG = {
    "schema": ["SSID", "MAC", "WPA_Key", "IP_Address", "Password", "Serial_No", "Model_No", "MTA_MAC"],
    "rois": ["br", "tr", "tl", "bl", "full"],
    "labels": {
        "SSID":       [["ssid"]],
        "WPA_Key":    [["wpa", "key"], ["wifi", "key"], ["key"]],
        "IP_Address": [["ip", "address"], ["ip"]],
        "Password":   [["user/password"], ["password"], ["user", "password"]],
        "MAC":        [["mac"]],
        "MTA_MAC":    [["mta", "mac"], ["kta", "mac"], ["m1a", "mac"]],
        "Serial_No":  [["serial", "no"], ["s/n"], ["serial"]],
        "Model_No":   [["model"], ["model", "no"], ["model:"]]
    },
    "allowlists": {
        "SSID":       "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "WPA_Key":    "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "IP_Address": "0123456789.",
        "Password":   "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz/_-.:@",
        "MAC":        "0123456789ABCDEFabcdef:-.",
        "MTA_MAC":    "0123456789ABCDEFabcdef:-.",
        "Model_No":   "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ- ",
        "Serial_No":  "0123456789"
    }
}


# ------------------------- utils / sanitizers -------------------------

AMBIG_MAP = {"O": "0", "o": "0", "I": "1", "l": "1", "|": "1", "S": "5", "s": "5", "B": "8", "Z": "2", "Q": "0"}

def normalize_spaces(s: str) -> str:
    return re.sub(r"\s{2,}", " ", (s or "").replace("\n", " ").replace("\r", " ")).strip()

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
    if not (6 <= len(s) <= 64):
        return False
    if is_ip(s):
        return False
    return bool(re.search(r"[A-Za-z0-9]", s))

def digit_ratio(s: str) -> float:
    alnum = [c for c in s if c.isalnum()]
    if not alnum:
        return 0.0
    return sum(c.isdigit() for c in alnum) / float(len(alnum))

def smartfix_alnum(val: Optional[str], kind: str) -> Optional[str]:
    """
    Only fix ambiguous chars when it’s safe.
    - WPA_Key/Password: if mostly digits (>=60%) map O/o->0, I/l/|->1, S/s->5, B->8, Z->2, Q->0.
    - SSID: lighter touch — only near digits and only when digit ratio >= 60%.
    """
    if not val:
        return val

    v = val
    dr = digit_ratio(v)
    PASS_MAP = {"O":"0","o":"0","I":"1","l":"1","|":"1","S":"5","s":"5","B":"8","Z":"2","Q":"0"}

    if kind in ("WPA_Key", "Password"):
        return "".join(PASS_MAP.get(c, c) for c in v) if dr >= 0.60 else v

    if kind == "SSID" and dr >= 0.60:
        chars = list(v)
        for i, ch in enumerate(chars):
            prev_d = (i > 0 and chars[i - 1].isdigit())
            next_d = (i + 1 < len(chars) and chars[i + 1].isdigit())
            if not (prev_d or next_d):
                continue
            if ch in ("O", "o"):
                chars[i] = "0"
            elif ch in ("I", "l", "|"):
                chars[i] = "1"
            elif ch in ("S", "s"):
                chars[i] = "5"
            elif ch == "B":
                chars[i] = "8"
            elif ch == "Z":
                chars[i] = "2"
            elif ch == "Q":
                chars[i] = "0"
        return "".join(chars)

    return v

def sanitize_fields(fields: Dict, cfg: dict) -> Dict:
    out = {k: None for k in cfg["schema"]}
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


# ------------------------- picking strategy -------------------------

def count_alpha(s: Optional[str]) -> int:
    if not s:
        return 0
    return sum(ch.isalpha() for ch in s)

def score_pwd_shape(s: Optional[str]) -> int:
    """Higher is better: +1 if has letters, +1 if has digits."""
    if not s:
        return -1
    has_alpha = any(c.isalpha() for c in s)
    has_digit = any(c.isdigit() for c in s)
    return (1 if has_alpha else 0) + (1 if has_digit else 0)

def pick_better_value(field: str, coarse: Optional[str], refined: Optional[str]) -> Optional[str]:
    """
    Decide which value to keep when both coarse and refined exist.
    - SSID: prefer the one with more letters (refined sometimes digitifies letters).
    - WPA_Key/Password: prefer value that has both letters and digits; else keep coarse.
    - Others: prefer refined if present, else coarse.
    """
    if refined is None:
        return coarse
    if coarse is None:
        return refined

    if field == "SSID":
        ac, ar = count_alpha(coarse), count_alpha(refined)
        return refined if ar > ac else coarse

    if field in ("WPA_Key", "Password"):
        sc, sr = score_pwd_shape(coarse), score_pwd_shape(refined)
        if sr > sc:
            return refined
        if sr < sc:
            return coarse
        return coarse  # tie: keep coarse

    return refined  # default: refined overrides


# ------------------------- OCR helpers -------------------------

ALLOW = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_:./\\"
PARAMS = [{"paragraph": False}, {"paragraph": True}]

def ocr_lines(reader, img, params: dict, logger: logging.Logger) -> List[str]:
    try:
        lines = reader.readtext(img, detail=0, allowlist=ALLOW, **params)
        out = [normalize_spaces(x) for x in lines if isinstance(x, str) and len(normalize_spaces(x)) >= 2]
        if not out:
            lines = reader.readtext(img, detail=0, **params)
            out = [normalize_spaces(x) for x in lines if isinstance(x, str) and len(normalize_spaces(x)) >= 2]
        return out
    except Exception as e:
        logger.debug("EasyOCR read failed: %s", e, exc_info=True)
        return []

def score_lines(lines: List[str]) -> float:
    txt = "\n".join(lines).lower()
    s = 0.0
    for k in ("ssid", "mac", "ip", "password", "user/pass", "wpa", "key", "serial", "model", "calix"):
        if k in txt:
            s += 1.0
    s += 0.5 * len(re.findall(r"[0-9A-Fa-fOIl|SsbB:\-\.]{12,}", txt))
    s += 0.5 * len(re.findall(r"(?:\d{1,3}[ \.]){1,3}\d{1,3}", txt))
    return s

def crop_quadrant(img, roi: str):
    if not OPENCV_OK:
        return img
    h, w = img.shape[:2]
    if roi == "tl": return img[0:h // 2, 0:w // 2]
    if roi == "tr": return img[0:h // 2, w // 2:w]
    if roi == "bl": return img[h // 2:h, 0:w // 2]
    if roi == "br": return img[h // 2:h, w // 2:w]
    return img

def preprocess_variants(path: str, roi: str, logger: logging.Logger) -> List:
    if not (OPENCV_OK and os.path.exists(path)):
        return [path]
    img = cv2.imread(path)
    if img is None:
        return [path]
    img = crop_quadrant(img, roi)
    mats = []
    rotations = [img,
                 cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE),
                 cv2.rotate(img, cv2.ROTATE_180),
                 cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)]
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
    logger.debug("Generated %d variants for ROI=%s", len(mats), roi)
    return mats

def best_variant(reader, image_path: str, roi: str, logger: logging.Logger):
    cands = []
    for variant in preprocess_variants(image_path, roi, logger):
        for p in PARAMS:
            lines = ocr_lines(reader, variant, p, logger)
            if not lines:
                continue
            sc = score_lines(lines)
            cands.append((sc, lines, variant))
    if not cands:
        return [], None, -1e9
    best = max(cands, key=lambda t: t[0])
    return best[1], best[2], best[0]


# ------------------------- bbox helpers (robust) -------------------------

def _bbox_union(bboxes):
    """
    Accepts either:
      - list of polygon boxes: [ [(x,y), (x,y), (x,y), (x,y)], ... ]
      - list of (x1, y1, x2, y2) tuples
    Returns a (x1, y1, x2, y2) union box.
    """
    xs, ys = [], []
    for b in bboxes:
        if isinstance(b, (list, tuple)) and b and isinstance(b[0], (list, tuple)) and len(b[0]) == 2:
            # Polygon
            for x, y in b:
                xs.append(float(x))
                ys.append(float(y))
        elif isinstance(b, (list, tuple)) and len(b) == 4:
            # x1,y1,x2,y2
            x1, y1, x2, y2 = b
            xs.extend([float(x1), float(x2)])
            ys.extend([float(y1), float(y2)])
        # else: ignore
    if not xs or not ys:
        return (0, 0, 0, 0)
    return (int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys)))

def _sort_by_reading_order(items):
    """
    items: list of (box, text, conf) from EasyOCR (detail=1).
    Sort top-to-bottom, then left-to-right. Works for both box formats.
    """
    def cx_cy(b):
        if isinstance(b, (list, tuple)) and b and isinstance(b[0], (list, tuple)) and len(b[0]) == 2:
            xs = [p[0] for p in b]; ys = [p[1] for p in b]
        else:
            x1, y1, x2, y2 = b
            xs = [x1, x2]; ys = [y1, y2]
        return (sum(xs) / len(xs), sum(ys) / len(ys))

    enriched = []
    for b, t, c in items:
        cx, cy = cx_cy(b)
        enriched.append((b, t, c, cx, cy))
    enriched.sort(key=lambda r: (round(r[4] / 10.0), r[3]))
    return enriched

def _crop_right_of(img, bbox, pad=8, frac=0.55):
    if not (OPENCV_OK and isinstance(img, np.ndarray)):
        return None
    H, W = img.shape[:2]
    x1, y1, x2, y2 = bbox
    xL = min(W - 1, max(0, int(x2 + pad)))
    yT = max(0, int(y1 - 4))
    yB = min(H, int(y2 + 4))
    xR = min(W, int(xL + frac * W))
    if yB <= yT or xR <= xL:
        return None
    return img[yT:yB, xL:xR]


# ------------------------- refine (label-anchored) -------------------------

def refine_from_labels(reader, variant_img, config: dict, logger: logging.Logger) -> Dict:
    R = {}
    if not (OPENCV_OK and isinstance(variant_img, np.ndarray)):
        return R
    try:
        det = reader.readtext(variant_img, detail=1, paragraph=False)
    except Exception as e:
        logger.debug("detail=1 OCR failed: %s", e, exc_info=True)
        return R
    ordered = _sort_by_reading_order(det)

    tokens = []
    for b, t, c, cx, cy in ordered:
        t_norm = normalize_spaces(t)
        if not t_norm:
            continue
        x1, y1, x2, y2 = _bbox_union([b])
        tokens.append({"text": t_norm, "lower": t_norm.lower(), "bbox": (x1, y1, x2, y2)})

    def _fine_read(img, allowlist) -> str:
        try:
            vals = reader.readtext(img, detail=0, allowlist=allowlist, paragraph=True)
            s = "".join(normalize_spaces(v) for v in vals)
            return re.sub(r"\s+", "", s)
        except Exception:
            return ""

    def find_seq(seq: List[str]) -> Optional[Tuple[int, Tuple[int, int, int, int]]]:
        L = [w.lower() for w in seq]
        for i in range(len(tokens)):
            ok = True
            for j, w in enumerate(L):
                if i + j >= len(tokens) or not tokens[i + j]["lower"].startswith(w):
                    ok = False
                    break
            if ok:
                box = _bbox_union([tokens[i + k]["bbox"] for k in range(len(L))])
                return i, box
        return None

    for field, seqs in config["labels"].items():
        for seq in seqs:
            found = find_seq(seq)
            if not found:
                continue
            _, box = found
            crop = _crop_right_of(variant_img, box)
            val = _fine_read(crop, config["allowlists"].get(field, ALLOW))
            if not val:
                continue

            if field in ("MAC", "MTA_MAC"):
                mac = normalize_mac(val)
                if mac:
                    R[field] = mac

            elif field == "IP_Address":
                ip = re.sub(r"\s+", "", val)
                ip = ip if is_ip(ip) else None
                if ip:
                    R[field] = ip

            elif field == "WPA_Key":
                # keep as-is if plausible; no hex coercion
                if might_be_password(val):
                    R[field] = val

            elif field == "SSID":
                val = val.upper()
                R[field] = smartfix_alnum(val, "SSID")

            elif field == "Password":
                m = re.match(r"([A-Za-z0-9_\-\.@]+)[/:]+([^\s]+)", val)
                if m and might_be_password(m.group(2)):
                    R[field] = m.group(2)
                elif might_be_password(val):
                    R[field] = val

            elif field == "Serial_No":
                m = re.search(r"\d{8,16}", val)
                if m:
                    R[field] = m.group(0)

            elif field == "Model_No":
                m = re.search(r"[A-Za-z0-9][A-Za-z0-9\-]{1,15}", val)
                if m:
                    R[field] = m.group(0)

            break  # stop after the first matching sequence for this field

    return R


# ------------------------- coarse (line-based) -------------------------

def looks_like_label(s: str, patterns: List[List[str]]) -> bool:
    l = s.lower()
    for seq in patterns:
        if all(word in l for word in seq):
            return True
    return False

def take_window(lines: List[str], i: int, cfg: dict, span: int = 4) -> List[str]:
    vals = []
    for j in range(i + 1, min(len(lines), i + 1 + span)):
        t = normalize_spaces(lines[j].strip(" :|,;"))
        if not t:
            continue
        if any(looks_like_label(t, cfg["labels"][fld]) for fld in cfg["labels"]):
            break
        vals.append(t)
    return vals

def fix_ip_fragment(fragment: str) -> Optional[str]:
    f = fragment.replace(",", " ").replace(":", " ").replace("|", "1")
    f = re.sub(r"[^\d\s\.]", " ", f)
    toks = [t for t in re.split(r"[\s\.]+", f) if t]
    if toks and toks[0] == "492":
        toks[0] = "192"
    if len(toks) == 2 and toks[0].isdigit() and toks[1].isdigit():
        cand = f"{toks[0]}.{toks[1]}.1.1"
        return cand if is_ip(cand) else None
    nums = [t for t in toks if t.isdigit()]
    if len(nums) >= 4:
        ip = ".".join(nums[:4])
        return ip if is_ip(ip) else None
    return None

def coarse_extract(lines: List[str], cfg: dict, logger: logging.Logger) -> Dict:
    F = {k: None for k in cfg["schema"]}
    lines = [normalize_spaces(x) for x in lines if x and normalize_spaces(x)]

    def assemble_ip_here(i: int) -> Optional[str]:
        window = take_window(lines, i, cfg, span=6)
        if window:
            ip = fix_ip_fragment(" ".join(window))
            if ip and is_ip(ip):
                return ip
        joined = " ".join(lines[i + 1:i + 1 + 6])
        ip = fix_ip_fragment(joined)
        return ip if (ip and is_ip(ip)) else None

    for i, line in enumerate(lines):
        l = line.lower()

        if not F["SSID"] and "ssid" in l:
            m = re.search(r"ssid[:\s\-]*([^\s,;]+)", line, re.I)
            F["SSID"] = m.group(1) if m else (take_window(lines, i, cfg, 3)[:1] or [None])[0]
            if F["SSID"]:
                logger.info("SSID(raw): %s", F["SSID"])

        if not F["MTA_MAC"] and ("mta mac" in l or "kta mac" in l or "m1a mac" in l):
            v = (take_window(lines, i, cfg, 2)[:1] or [None])[0]
            F["MTA_MAC"] = normalize_mac(v) if v else None

        if not F["MAC"] and re.search(r"\bmac\b", l):
            v = (take_window(lines, i, cfg, 2)[:1] or [None])[0]
            F["MAC"] = normalize_mac(v) if v else None

        if not F["WPA_Key"] and (re.search(r"\bwpa\b", l) or "wifi key" in l or re.fullmatch(r"key", l, re.I)):
            m = re.search(r"(?:wpa|wifi key|key)[:\s\-]*([^\s,;]+)", line, re.I)
            cand = m.group(1) if m else None
            if not cand:
                win = take_window(lines, i, cfg, 5)
                cand = next((t for t in win if len(t) >= 6), None)
            if cand:
                F["WPA_Key"] = cand

        if not F["IP_Address"] and ("ip address" in l or re.fullmatch(r"ip.*", l)):
            m = re.search(r"(?:ip(?:\s*address)?)[:\s\-]*([0-9\.\s]{3,})", line, re.I)
            ip = None
            if m:
                ip = fix_ip_fragment(m.group(1))
                if ip and not is_ip(ip):
                    ip = None
            if not ip:
                ip = assemble_ip_here(i)
            if ip:
                F["IP_Address"] = ip
                logger.info("IP_Address: %s", F["IP_Address"])

        if not F["Password"] and ("password" in l or re.search(r"\bpass\w{0,4}\b", l)):
            m = re.search(r"(?:user/?pass\w*|password)[:\s\-]*([^\s,;]+)", line, re.I)
            if m:
                val = m.group(1)
                mm = re.match(r"([A-Za-z0-9_\-\.@]+)[/:]+([^\s]+)", val)
                if mm and might_be_password(mm.group(2)):
                    F["Password"] = mm.group(2)
                elif might_be_password(val):
                    F["Password"] = val

        if not F["Serial_No"] and ("serial" in l or "s/n" in l):
            nums = re.findall(r"\b\d{8,16}\b", line)
            if nums:
                F["Serial_No"] = max(nums, key=len)

        if not F["Model_No"] and "model" in l:
            m = re.search(r"model[:\s\-]*([A-Za-z0-9][A-Za-z0-9\-]{1,15})", line, re.I)
            if m:
                F["Model_No"] = m.group(1)

    if not F["MAC"] or not F["MTA_MAC"]:
        joined = "\n".join(lines)
        for m in re.findall(r"[0-9A-Fa-fOIl|SsbB:\-\.]{12,}", joined):
            mm = normalize_mac(m)
            if mm and not F["MAC"]:
                F["MAC"] = mm
            elif mm and not F["MTA_MAC"] and mm != F["MAC"]:
                F["MTA_MAC"] = mm

    if not F["IP_Address"]:
        for frag in re.findall(r"(?:\d{1,3}[\s\.]){3}\d{1,3}", "\n".join(lines)):
            ip = fix_ip_fragment(frag)
            if ip and is_ip(ip):
                F["IP_Address"] = ip
                break

    for k in ("SSID", "WPA_Key", "Password"):
        if F.get(k):
            F[k] = smartfix_alnum(F[k], k)

    return F


# ------------------------- barcode augmentation -------------------------

def from_barcodes(image_path: str, logger: logging.Logger) -> Dict:
    R = {}
    if not (ZBAR_OK and OPENCV_OK and os.path.exists(image_path)):
        return R
    img = cv2.imread(image_path)
    if img is None:
        return R
    try:
        for obj in zbar_decode(img):
            data = obj.data.decode("utf-8", "ignore")
            for m in re.finditer(r"[0-9A-Fa-fOIl|SsbB:\-\.]{12,}", data):
                mm = normalize_mac(m.group(0))
                if mm:
                    if "MAC" not in R:
                        R["MAC"] = mm
                    elif "MTA_MAC" not in R and mm != R["MAC"]:
                        R["MTA_MAC"] = mm
            if "Serial_No" not in R:
                sm = re.search(r"\b\d{8,16}\b", data)
                if sm:
                    R["Serial_No"] = sm.group(0)
    except Exception as e:
        logger.debug("barcode decode failed: %s", e, exc_info=True)
    return R


# ------------------------- pipeline -------------------------

def process_one(image_path: str, reader: easyocr.Reader, cfg: dict, logger: logging.Logger, barcode: bool) -> Dict:
    if not os.path.exists(image_path):
        logger.error("Missing image: %s", image_path)
        return {k: None for k in cfg["schema"]}

    all_fields = {k: None for k in cfg["schema"]}

    for roi in cfg.get("rois", ["br", "tr", "tl", "bl", "full"]):
        lines, best_img, score = best_variant(reader, image_path, roi, logger)
        logger.info("ROI=%s score=%.2f lines=%d", roi, score, len(lines))
        if not lines:
            continue

        coarse = coarse_extract(lines, cfg, logger)
        ref = refine_from_labels(reader, best_img, cfg, logger) if (OPENCV_OK and isinstance(best_img, np.ndarray)) else {}

        merged = {}
        for k in cfg["schema"]:
            merged[k] = pick_better_value(k, coarse.get(k), ref.get(k))

        for k in cfg["schema"]:
            if all_fields[k] is None and merged.get(k) is not None:
                all_fields[k] = merged[k]

    if barcode:
        br = from_barcodes(image_path, logger)
        for k, v in br.items():
            if all_fields.get(k) is None and v:
                all_fields[k] = v

    return sanitize_fields(all_fields, cfg)


# ------------------------- IO helpers -------------------------

def collect_inputs(path_or_glob: str) -> List[str]:
    p = os.path.expanduser(path_or_glob)
    if os.path.isdir(p):
        return sorted([os.path.join(p, f) for f in os.listdir(p)
                       if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))])
    matches = glob.glob(p)
    if matches:
        return sorted([m for m in matches if os.path.isfile(m)])
    if os.path.isfile(p):
        return [p]
    return []

def save_json(obj: dict, path: str):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)

def append_jsonl(path: str, row: dict):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

def write_csv(path: str, rows: List[dict], columns: List[str]):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["image"] + columns)
        w.writeheader()
        for r in rows:
            w.writerow(r)


# ------------------------- main -------------------------

def main():
    ap = argparse.ArgumentParser(description="Dynamic router label extractor (batch, no hardcoding).")
    ap.add_argument("-i", "--input", required=True, help="Image file, directory, or glob (e.g., ../cred_dump/*.jpg)")
    ap.add_argument("-o", "--out", required=True, help="Output directory for per-image JSON")
    ap.add_argument("--aggregate", default=None, help="Aggregate CSV or JSONL path (by extension)")
    ap.add_argument("--config", default=None, help="Config JSON path; if omitted uses built-in defaults")
    ap.add_argument("--gpu", action="store_true")
    ap.add_argument("--barcode", action="store_true", help="Augment with barcode data (pyzbar + libzbar0)")
    ap.add_argument("--log-file", default=None)
    ap.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
    args = ap.parse_args()

    logger = setup_logger(args.log_file, args.log_level)
    cfg = json.load(open(args.config)) if args.config else json.loads(json.dumps(DEFAULT_CONFIG))
    for key in ("schema", "rois", "labels", "allowlists"):
        if key not in cfg:
            raise SystemExit(f"Config missing key: {key}")

    imgs = collect_inputs(args.input)
    if not imgs:
        raise SystemExit("No input images found.")

    logger.info("Processing %d image(s). GPU=%s OpenCV=%s ZBAR=%s", len(imgs), args.gpu, OPENCV_OK, ZBAR_OK)
    reader = easyocr.Reader(['en'], gpu=args.gpu)

    rows = []
    for path in imgs:
        logger.info("--- %s ---", path)
        res = process_one(path, reader, cfg, logger, barcode=args.barcode)
        base = os.path.splitext(os.path.basename(path))[0]
        out_path = os.path.join(args.out, f"{base}.json")
        save_json(res, out_path)
        logger.info("Saved: %s", out_path)
        row = {"image": path}
        row.update(res)
        rows.append(row)
        if args.aggregate and args.aggregate.lower().endswith(".jsonl"):
            append_jsonl(args.aggregate, row)

    if args.aggregate and args.aggregate.lower().endswith(".csv"):
        write_csv(args.aggregate, rows, cfg["schema"])
        logger.info("Aggregate CSV: %s", args.aggregate)

    if len(rows) == 1:
        print(json.dumps(rows[0], indent=2, ensure_ascii=False))
    else:
        print(f"✅ Processed {len(rows)} images. Per-image JSON in {args.out}.")
        if args.aggregate:
            print(f"📦 Aggregate -> {args.aggregate}")


if __name__ == "__main__":
    main()
