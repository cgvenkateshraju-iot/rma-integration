import re
from itertools import product

# Common OCR confusion map
CHAR_CONFUSION_MAP = {
    "0": ["O", "Q"],
    "1": ["l", "I"],
    "b": ["6", "8"],
    "6": ["b"],
    "8": ["B"],
    "5": ["S"],
    "S": ["5"],
    "O": ["0"],
    "o": ["a"],     # specific to WPA_Key
    "B": ["8"]      # common in MAC
}

def generate_variants(value, max_variants=20):
    """
    Given a string, generate possible corrected versions using CHAR_CONFUSION_MAP
    """
    if not value or len(value) > 32:
        return [value]

    possibilities = []
    for ch in value:
        variants = [ch]
        if ch in CHAR_CONFUSION_MAP:
            variants.extend(CHAR_CONFUSION_MAP[ch])
        possibilities.append(variants)

    combos = product(*possibilities)
    variants = [''.join(c) for c in combos]
    return variants[:max_variants]  # limit for performance

def normalize(ocr_value):
    """
    Normalize common OCR confusions directly.
    """
    if not ocr_value:
        return ""

    return (
        ocr_value.replace('O', '0')
                 .replace('o', 'a')  # fix WPA-like issues
                 .replace('B', '8')  # fix MAC issues
                 .replace('l', '1')
                 .replace('|', '1')
                 .replace('I', '1')
                 .replace(' ', '')
                 .strip('{}:=. ')
    )

def find_best_match(ocr_value, pattern, confidence_fix=True):
    """
    Return the first corrected variant that matches the pattern.
    """
    if not ocr_value:
        return None

    cleaned = normalize(ocr_value)

    # Step 1: try cleaned value first
    if re.fullmatch(pattern, cleaned):
        return cleaned

    # Step 2: try fuzzy variants
    if not confidence_fix:
        return None

    for variant in generate_variants(cleaned):
        if re.fullmatch(pattern, variant):
            return variant

    return cleaned  # fallback even if no match – let main script handle it
