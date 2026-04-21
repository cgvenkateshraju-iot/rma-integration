# usb_ws.py
"""
USB + Numeric LOG-ID detector over WebSocket + debug RESTs.

What it sends to clients (length = TOTAL_SLOTS):
  - usb_bits : ports that currently have a target USB drive connected
  - log_bits : ports whose mounted drive contains a NUMERIC folder at (or near) the root
               (e.g., 632502030887). Length constraints configurable.

Extras:
  - /usb/snapshot      -> current bits
  - /usb/debug_mounts  -> what mounts were seen, access, perms, and whether a numeric folder matched

Mapping strategy for log_bits:
  1) If a drive root has 'port_id.txt' containing 1..TOTAL_SLOTS, map directly to that port.
  2) Otherwise, fallback "left-fill" across active ports (usb_bits==1) from left to right.

Make sure to schedule `usb_monitor_loop()` at app startup.
"""

from __future__ import annotations

import asyncio
import glob
import json
import os
import re
import subprocess
from typing import List, Optional, Tuple

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .state_cache import load_usb_state, save_usb_state

router = APIRouter()
active_connections: List[WebSocket] = []

# ---------------------------- Configuration ----------------------------

# Your pendrive VID:PID (must match `lsusb` exactly)
TARGET_VIDPID = "090c:1000"

# Logical UI ports (P1..P10)
TOTAL_SLOTS = 10

# Where to look for mounted removable volumes
# (covers: /run/media/$USER/DRIVE, /media/$USER/DRIVE, /media/DRIVE, /mnt/DRIVE)
MOUNT_ROOTS = ["/run/media", "/media", "/mnt"]

# Numeric LOG ID constraints
# Set both to 12 if you expect exactly 12-digit IDs.
NUMERIC_LOG_ID_MINLEN = 8
NUMERIC_LOG_ID_MAXLEN = 16
NUMERIC_LOG_ID_PATTERN = re.compile(
    rf"^\d{{{NUMERIC_LOG_ID_MINLEN},{NUMERIC_LOG_ID_MAXLEN}}}$"
)

# Search depth inside mount:
#   0 => only the mount root
#   1 => root and one directory level deeper
SEARCH_DEPTH = 0

# Toggle WS session enforcement (set to True if you have SessionMiddleware wiring)
ENFORCE_WS_SESSION = False

# ------------------------------ State ----------------------------------

usb_bits_state = {"bits": load_usb_state() or ("0" * TOTAL_SLOTS)}
log_bits_state = {"bits": "0" * TOTAL_SLOTS}
_last_bits: Tuple[str, str] = (usb_bits_state["bits"], log_bits_state["bits"])

# ----------------------------- Helpers ---------------------------------

def _count_target_vidpid(lsusb_out: str, vidpid: str) -> int:
    """Count lines in `lsusb` output that contain VID:PID."""
    return sum(1 for line in lsusb_out.splitlines() if vidpid.lower() in line.lower())


async def detect_usb_bits() -> str:
    """
    Detect how many target pendrives are present via `lsusb`,
    then return a 10-bit string like '1111100000'.
    """
    result = subprocess.run(["lsusb"], capture_output=True, text=True)
    count = _count_target_vidpid(result.stdout, TARGET_VIDPID)
    count = max(0, min(count, TOTAL_SLOTS))  # clamp

    bits = ("1" * count).ljust(TOTAL_SLOTS, "0")
    if bits != usb_bits_state["bits"]:
        usb_bits_state["bits"] = bits
        save_usb_state(bits)
    return bits


def _candidate_mounts() -> List[str]:
    """
    Return only REAL mount points (`os.path.ismount`) under our roots.
    This avoids scanning random directories.
    """
    patterns = [os.path.join(root, "*", "*") for root in MOUNT_ROOTS]
    patterns += [os.path.join(root, "*") for root in MOUNT_ROOTS]
    seen = set()
    mounts: List[str] = []
    for pat in patterns:
        for p in glob.glob(pat):
            if p in seen:
                continue
            seen.add(p)
            if os.path.ismount(p):
                mounts.append(p)
    return mounts


def _readable(path: str) -> bool:
    """Do we have permissions to list the directory?"""
    return os.access(path, os.X_OK) and os.access(path, os.R_OK)


def _find_numeric_folder(mount: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Detect a numeric folder at the mount root (or one level deeper if SEARCH_DEPTH=1).
    Returns (found, matched_dirname, reason_if_not_found_or_error).
    """
    if not _readable(mount):
        return (False, None, "no_access")

    try:
        # root level
        for name in os.listdir(mount):
            p = os.path.join(mount, name)
            if os.path.isdir(p) and NUMERIC_LOG_ID_PATTERN.match(name.strip()):
                return (True, name, None)

        # optional: one level deeper
        if SEARCH_DEPTH >= 1:
            for name in os.listdir(mount):
                p = os.path.join(mount, name)
                if not os.path.isdir(p) or not _readable(p):
                    continue
                for name2 in os.listdir(p):
                    p2 = os.path.join(p, name2)
                    if os.path.isdir(p2) and NUMERIC_LOG_ID_PATTERN.match(name2.strip()):
                        return (True, name2, None)

    except Exception as e:
        return (False, None, f"error:{type(e).__name__}")

    return (False, None, "not_found")


def _read_port_id_if_present(mount: str) -> Optional[int]:
    """
    Read a number 1..TOTAL_SLOTS from mount/port_id.txt if present.
    Returns 1-based port index or None.
    """
    path = os.path.join(mount, "port_id.txt")
    try:
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                v = f.read().strip()
            m = re.search(r"\d+", v)
            if m:
                n = int(m.group(0))
                if 1 <= n <= TOTAL_SLOTS:
                    return n
    except Exception:
        pass
    return None


def compute_log_bits(usb_bits: str) -> str:
    """
    Build a bitstring marking ports whose mounted drive contains a numeric LOG-ID folder.
    """
    bits = ["0"] * TOTAL_SLOTS
    mounts = _candidate_mounts()

    # (1) collect mounts that have a numeric folder
    mounts_with_log: List[str] = []
    for m in mounts:
        ok, _name, _reason = _find_numeric_folder(m)
        if ok:
            mounts_with_log.append(m)

    # (2) explicit mapping via port_id.txt
    used_ports = set()
    for m in mounts_with_log:
        pid = _read_port_id_if_present(m)
        if pid is not None:
            idx = pid - 1
            if 0 <= idx < TOTAL_SLOTS:
                bits[idx] = "1"
                used_ports.add(idx)

    # (3) fallback left-fill for remaining mounts (no port_id.txt)
    remaining = len([m for m in mounts_with_log if _read_port_id_if_present(m) is None])
    if remaining > 0:
        for i, on in enumerate(usb_bits):
            if remaining == 0:
                break
            if on == "1" and i not in used_ports and bits[i] == "0":
                bits[i] = "1"
                remaining -= 1

    return "".join(bits)


async def broadcast_state() -> None:
    """Send current state to all clients; prune dead sockets."""
    msg = json.dumps({
        "usb_bits": usb_bits_state["bits"],
        "log_bits": log_bits_state["bits"]
    })
    dead: List[WebSocket] = []
    for conn in active_connections:
        try:
            await conn.send_text(msg)
        except Exception:
            dead.append(conn)
    for c in dead:
        if c in active_connections:
            active_connections.remove(c)

# ------------------------------ WebSocket ------------------------------

@router.websocket("/ws/usb")
async def usb_ws(websocket: WebSocket):
    await websocket.accept()

    if ENFORCE_WS_SESSION:
        session = getattr(websocket, "session", None)
        if not session or not session.get("user_id"):
            await websocket.close(code=1008)  # unauthorized/policy
            return

    active_connections.append(websocket)
    try:
        # send current snapshot immediately
        await websocket.send_text(json.dumps({
            "usb_bits": usb_bits_state["bits"],
            "log_bits": log_bits_state["bits"]
        }))
        # keep-alive
        while True:
            await asyncio.sleep(10)
    except WebSocketDisconnect:
        pass
    finally:
        if websocket in active_connections:
            active_connections.remove(websocket)

# --------------------------- Monitor Loop ------------------------------

async def usb_monitor_loop():
    """
    Periodically:
      - detect usb_bits from lsusb (target VID:PID),
      - compute log_bits by scanning mounted volumes,
      - broadcast any change.
    """
    global _last_bits
    while True:
        try:
            usb_bits = await detect_usb_bits()
            log_bits = compute_log_bits(usb_bits)
            log_bits_state["bits"] = log_bits

            if (usb_bits, log_bits) != _last_bits:
                print(f"[🔌 USB Change] usb={usb_bits}  log={log_bits}")
                _last_bits = (usb_bits, log_bits)
                await broadcast_state()
        except Exception as e:
            print(f"[usb_monitor_loop] error: {e}")
        await asyncio.sleep(1)

# --------------------------- Debug Endpoints ---------------------------

@router.get("/usb/snapshot")
async def usb_snapshot():
    """Quick JSON view of what the server believes."""
    return {
        "usb_bits": usb_bits_state["bits"],
        "log_bits": log_bits_state["bits"],
    }

@router.get("/usb/debug_mounts")
async def usb_debug_mounts():
    """
    Inspect mounts the server can see and whether a numeric folder matches.
    Super useful when log_bits are all zeros.
    """
    out = []
    for m in _candidate_mounts():
        try:
            st = os.stat(m)
            owner = f"{st.st_uid}:{st.st_gid}"
            mode = oct(st.st_mode & 0o777)
        except Exception:
            owner = mode = "?"
        found, name, reason = _find_numeric_folder(m)
        out.append({
            "mount": m,
            "ismount": os.path.ismount(m),
            "access": _readable(m),
            "owner": owner,
            "mode": mode,
            "numeric_found": found,
            "match": name,
            "reason": reason,
        })
    return {"mounts": out}

