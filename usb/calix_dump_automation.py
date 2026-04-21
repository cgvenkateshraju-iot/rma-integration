#!/usr/bin/env python3
import os, time, subprocess
from datetime import datetime
from pathlib import Path

from brainstem.stem import USBHub3p
from brainstem.link import Spec
from brainstem.result import Result

# =======================
# CONFIG
# =======================
STICK_PORT = 6                  # Your USB stick is on downstream port 6
CALIX_UP = 1                    # U0 = Calix upstream
SERVER_UP = 0                   # U1 = Server upstream
MOUNT_POINT = "/mnt/calix_usb"
DEST_ROOT   = "/data/rma_logs"  # Where to store dumps on server

# Detection / timing
GRACE_AFTER_IDLE_S   = 5        # extra seconds after idle before detach
IDLE_CURRENT_A       = 0.03     # target idle current (A); tune from readings
IDLE_WINDOW_S        = 6        # must stay under threshold this long
MAX_DUMP_WAIT_S      = 300      # hard cap waiting at Calix side
MIN_DUMP_WAIT_S      = 15       # minimum time to give Calix before detach

# Copy / mount
COPY_TIMEOUT_S       = 600
FALLBACK_LABEL       = "CALIX_LOGS"  # label your FAT32 partition to speed detection
FILE_STABLE_WINDOW_S = 8        # files must stop changing for this many seconds

POWER_CYCLE_MS       = 600      # brief power-off to simulate safe remove


# =======================
# Hub connect
# =======================
def connect_hub():
    hub = USBHub3p()
    res = hub.discoverAndConnect(Spec.USB)   # transport required
    if res != Result.NO_ERROR:
        raise RuntimeError(f"Failed to connect to USBHub3+: result={res}")
    return hub


# =======================
# Hub helpers
# =======================
def port_enable(hub, enable: bool):
    # Power+data together
    if enable:
        hub.usb.setPortEnable(STICK_PORT)
    else:
        hub.usb.setPortDisable(STICK_PORT)

def port_data(hub, enable: bool):
    # Data lines only
    if enable:
        hub.usb.setDataEnable(STICK_PORT)
    else:
        hub.usb.setDataDisable(STICK_PORT)

def port_route(hub, upstream: int):
    # Hub-wide: 0=U0 (Calix), 1=U1 (Server), 2=Auto, 255=None
    hub.usb.setUpstreamMode(upstream)

def read_current(hub) -> float:
    """
    Return port current in Amps.
    BrainStem returns microamps (.value) or tuple/int depending on build.
    """
    r = hub.usb.getPortCurrent(STICK_PORT)
    if isinstance(r, tuple):
        _, microamps = r
    elif hasattr(r, "value"):
        microamps = r.value
    else:
        microamps = int(r)
    return float(microamps) / 1_000_000.0

def get_upstream(hub) -> int:
    r = hub.usb.getUpstreamMode()
    return r.value if hasattr(r, "value") else int(r)

def debug_status(hub, label):
    try:
        curA = read_current(hub)
        print(f"[DEBUG] {label}: upstream={get_upstream(hub)}  port{STICK_PORT}_current={curA:.3f} A")
    except Exception as e:
        print(f"[DEBUG] {label}: (status read failed: {e})")

def present_to(hub, upstream):
    port_route(hub, upstream)     # switch hub-wide upstream
    port_enable(hub, True)        # ensure stick port is powered
    port_data(hub, True)          # data lines on
    time.sleep(1.0)               # allow enumeration
    debug_status(hub, f"After route to {'Calix(U0)' if upstream==0 else 'Server(U1)'}")

def safe_remove_from_calix(hub):
    # Data off first; then brief power cycle (safe-eject behavior)
    port_data(hub, False)
    port_enable(hub, False)
    time.sleep(POWER_CYCLE_MS / 1000.0)


# =======================
# Dump-complete detection
# =======================
def wait_for_idle_hybrid(hub, static_thresh=IDLE_CURRENT_A, window_s=IDLE_WINDOW_S):
    """
    Try to detect idle by current falling below threshold for window_s.
    Auto-tune a dynamic threshold from initial baseline.
    Bail out after MAX_DUMP_WAIT_S but always wait at least MIN_DUMP_WAIT_S.
    Returns True if idle detected, False if timed out.
    """
    t_start = time.time()
    # Sample baseline for a second to derive dynamic threshold
    samples = []
    for _ in range(10):
        samples.append(read_current(hub))
        time.sleep(0.1)
    baseline = sum(samples)/max(1,len(samples))
    dyn_thresh = min(static_thresh, baseline * 0.7)
    print(f"[DEBUG] baseline={baseline:.3f} A  static={static_thresh:.3f} A  dyn={dyn_thresh:.3f} A")

    stable_start = None
    while True:
        cur = read_current(hub)
        # print(f"[DEBUG] current: {cur:.3f} A")
        if cur <= dyn_thresh:
            if stable_start is None:
                stable_start = time.time()
            elif time.time() - stable_start >= window_s:
                while time.time() - t_start < MIN_DUMP_WAIT_S:
                    time.sleep(0.2)
                return True
        else:
            stable_start = None

        if time.time() - t_start >= MAX_DUMP_WAIT_S:
            print("[WARN] No idle detected by current within MAX_DUMP_WAIT_S; proceeding conservatively.")
            return False

        time.sleep(0.5)


# =======================
# Mount/copy helpers
# =======================
def ensure_dir(p: str):
    Path(p).mkdir(parents=True, exist_ok=True)

def get_device_by_label(label: str):
    by_label = f"/dev/disk/by-label/{label}"
    return os.path.realpath(by_label) if os.path.exists(by_label) else None

def find_usb_block():
    # Prefer by-label
    dev = get_device_by_label(FALLBACK_LABEL)
    if dev:
        return dev
    # Fallback: first removable VFAT partition not mounted
    out = subprocess.check_output(["lsblk", "-rno", "NAME,TYPE,RM,FSTYPE,MOUNTPOINT"]).decode()
    cands = []
    for line in out.strip().splitlines():
        parts = line.split()
        # NAME TYPE RM FSTYPE MOUNTPOINT?
        name, typ, rm = parts[0], parts[1], parts[2]
        fs = parts[3] if len(parts) > 3 else ""
        mnt = parts[4] if len(parts) > 4 else ""
        if typ == "part" and rm == "1" and fs.lower() in ("vfat","fat32","fat"):
            if mnt in ("-", ""):
                cands.append("/dev/" + name)
    return cands[0] if cands else None

def mount_usb():
    ensure_dir(MOUNT_POINT)
    dev = find_usb_block()
    if not dev:
        raise RuntimeError("USB stick block device not found. Label it or adjust find_usb_block().")
    subprocess.check_call(["sudo", "mount", "-o", f"uid={os.getuid()},gid={os.getgid()}", dev, MOUNT_POINT])
    return dev

def umount_usb():
    try:
        subprocess.check_call(["sudo", "umount", MOUNT_POINT])
    except subprocess.CalledProcessError:
        pass

def file_sizes_stable(path, window_s=FILE_STABLE_WINDOW_S):
    """
    Return True once total bytes under path stop changing for window_s seconds.
    """
    def total_bytes():
        total = 0
        for root, _, files in os.walk(path):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(root, f))
                except FileNotFoundError:
                    pass
        return total

    last = total_bytes()
    t0 = time.time()
    while True:
        time.sleep(1.0)
        now = total_bytes()
        if now != last:
            last = now
            t0 = time.time()
        elif time.time() - t0 >= window_s:
            return True

def copy_logs():
    ensure_dir(DEST_ROOT)
    dst = os.path.join(DEST_ROOT, datetime.now().strftime("%Y%m%d_%H%M%S"))
    ensure_dir(dst)
    subprocess.check_call(
        ["rsync", "-a", "--inplace", "--info=progress2", f"{MOUNT_POINT}/", dst],
        timeout=COPY_TIMEOUT_S
    )
    return dst


# =======================
# Main
# =======================
def main_cycle():
    hub = connect_hub()

    # 1) Present stick to Calix and wait
    present_to(hub, CALIX_UP)
    print("[*] Stick routed to Calix (U0). Waiting (hybrid)…")
    idle = wait_for_idle_hybrid(hub)
    time.sleep(GRACE_AFTER_IDLE_S)
    print(f"[*] Calix {'appears idle' if idle else 'no-idle-detect; proceeding'}. Safely removing stick.")
    safe_remove_from_calix(hub)

    # 2) Present stick to Server and ingest
    print("[*] Routing stick to Server (U1).")
    present_to(hub, SERVER_UP)

    print("[*] Mounting on server…")
    dev = mount_usb()
    print(f"[*] Mounted {dev} at {MOUNT_POINT}. Checking file stability…")
    file_sizes_stable(MOUNT_POINT, FILE_STABLE_WINDOW_S)
    print("[*] Files stable. Copying logs…")
    dst = copy_logs()
    print(f"[+] Logs copied to {dst}")
    umount_usb()
    print("[*] Unmounted.")

    # 3) Back to Calix for next unit (optional)
    print("[*] Returning stick to Calix.")
    present_to(hub, CALIX_UP)
    hub.disconnect()


if __name__ == "__main__":
    try:
        main_cycle()
    except Exception as e:
        print(f"[ERROR] {e}")
        raise
