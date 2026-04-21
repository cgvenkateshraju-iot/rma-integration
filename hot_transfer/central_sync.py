#!/usr/bin/env python3
import subprocess, time, json, shutil, os, signal, hashlib, tempfile
from pathlib import Path

# ===== Config =====
PI_USER = os.environ.get("PI_USER", "pi")
PI_PASS = os.environ.get("PI_PASS", "raspberry")   # consider loading from .env
REMOTE_DIR = os.environ.get("REMOTE_DIR", "/home/pi/router_logs")
TARGET_DIR = os.environ.get("TARGET_DIR", "/home/cvgai/Desktop/Project/RMA-TEST-REPORT-AUTOMATION/Target")
BASE_DIR = Path(__file__).resolve().parent
MAC_MAP_FILE = BASE_DIR / "pis.json"
FORENSIC_LOG = BASE_DIR / "transfer_history.json"
ARP_SCAN = shutil.which("arp-scan") or "/usr/sbin/arp-scan"
ARP_IFACE = os.environ.get("ARP_IFACE")  # e.g. "enp3s0" if you want to pin interface
SCAN_INTERVAL_SEC = int(os.environ.get("SCAN_INTERVAL_SEC", "3"))
SSH_CONNECT_TIMEOUT = int(os.environ.get("SSH_CONNECT_TIMEOUT", "60"))
FOOTPRINTS_FILE = BASE_DIR / "footprints.json"
MAX_HISTORY_ENTRIES = int(os.environ.get("MAX_HISTORY_ENTRIES", "20"))



# Ensure target dir exists
Path(TARGET_DIR).mkdir(parents=True, exist_ok=True)

# Track graceful shutdown
_SHUTDOWN = False
def _handle_signal(signum, frame):
    global _SHUTDOWN
    print(f"[INFO] Caught signal {signum}, shutting down gracefully...")
    _SHUTDOWN = True

signal.signal(signal.SIGINT, _handle_signal)
signal.signal(signal.SIGTERM, _handle_signal)


def _sha1_file(path: Path) -> str:
    if not path.exists():
        return ""
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _ssh(ip: str, remote_cmd: str) -> subprocess.CompletedProcess:
    """
    Run a remote command with timeout & strict host key disabled.
    Returns CompletedProcess (stdout/stderr captured) without raising.
    """
    cmd = [
        "sshpass", "-p", PI_PASS,
        "ssh",
        "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null",
        "-o", f"ConnectTimeout={SSH_CONNECT_TIMEOUT}",
        f"{PI_USER}@{ip}",
        remote_cmd
    ]
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def scan_all_pis() -> dict[str, str]:
    """
    Perform one arp-scan on all interfaces and return {mac: ip} mapping.
    """
    results = {}
    try:
        out_ifaces = subprocess.check_output(["ip", "-4", "-o", "addr", "show"], text=True)
        interfaces = [l.split()[1] for l in out_ifaces.splitlines() if not l.startswith("lo")]
    except Exception:
        interfaces = ["enp170s0", "wlo1"]

    if "wlo1" in interfaces:
        interfaces.remove("wlo1")
        interfaces.insert(0, "wlo1")

    for iface in interfaces:
        cmd = ["arp-scan", "--interface", iface, "--localnet"]
        try:
            out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True)
        except subprocess.CalledProcessError as e:
            out = e.output or ""
        except Exception:
            continue

        for line in out.splitlines():
            parts = line.strip().split()
            if len(parts) >= 2:
                ip, mac = parts[0], parts[1].lower()
                results[mac] = ip
    return results



import subprocess, re

def find_ip_from_mac(mac: str) -> str | None:
    """Return IP for given MAC using arp-scan. Prefer Wi-Fi, skip docker bridges."""
    mac_norm = mac.strip().lower()
    print(f"🔍 Looking for MAC: {mac_norm}")

    interfaces = []
    try:
        out_ifaces = subprocess.check_output(["ip", "-4", "-o", "addr", "show"], text=True)
        for line in out_ifaces.splitlines():
            parts = line.split()
            if len(parts) >= 4:
                iface = parts[1]
                if iface in ("lo",) or iface.startswith("docker") or iface.startswith("br-"):
                    continue
                interfaces.append(iface)
        # Prefer wlo1 first if available
        if "wlo1" in interfaces:
            interfaces.remove("wlo1")
            interfaces.insert(0, "wlo1")
        print(f"📡 Scan order: {interfaces}")
    except Exception as e:
        print(f"⚠️ Could not list interfaces: {e}")

    for iface in interfaces:
        cmd = ["arp-scan", "--interface", iface, "--localnet"]
        print(f"▶️ Running: {' '.join(cmd)}")
        try:
            out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True)
        except subprocess.CalledProcessError as e:
            out = e.output or ""
        except Exception as e:
            print(f"⚠️ arp-scan failed with {cmd}: {e}")
            continue

        print(f"--- RAW arp-scan output start ({iface}) ---")
        print(out)
        print(f"--- RAW arp-scan output end ---")

        for line in out.splitlines():
            parts = line.strip().split()
            if len(parts) >= 2:
                ip, mac_addr = parts[0], parts[1].lower()
                if mac_addr == mac_norm:
                    ping = subprocess.call(["ping", "-c1", "-W1", ip],
                                           stdout=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL)
                    if ping == 0:
                        print(f"✅ MATCH: {mac_norm} at {ip}")
                        return ip
                    else:
                        print(f"⚠️ Found {ip} but not responding to ping")

    print(f"❌ No match found for {mac_norm}")
    return None




def scp_folder(ip: str, folder_name: str) -> bool:
    """
    Copy a remote folder to TARGET_DIR. Returns True on success.
    Skip if already present locally.
    """
    local_dest = Path(TARGET_DIR) / folder_name
    if local_dest.exists():
        print(f"[SKIP] {folder_name} already exists locally, not re-transferring")
        return True

    src = f"{PI_USER}@{ip}:{REMOTE_DIR}/{folder_name}"
    cmd = [
        "sshpass", "-p", PI_PASS,
        "scp",
        "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null",
        "-o", f"ConnectTimeout={SSH_CONNECT_TIMEOUT}",
        "-r", src, f"{TARGET_DIR}/"
    ]
    rc = subprocess.call(cmd)
    return rc == 0




def record_footprint(mac: str, ip: str, folder: str) -> None:
    """
    Record mapping of folder_name -> {mac, ip} in footprints.json
    (atomic write to avoid corruption)
    """
    footprints = {}
    if FOOTPRINTS_FILE.exists():
        try:
            with open(FOOTPRINTS_FILE, "r") as f:
                footprints = json.load(f)
        except Exception:
            footprints = {}

    footprints[folder] = {"mac": mac, "ip": ip}

    # Write atomically
    tmp_fd, tmp_path = tempfile.mkstemp(prefix=FOOTPRINTS_FILE.name + ".", dir=str(FOOTPRINTS_FILE.parent))
    try:
        with os.fdopen(tmp_fd, "w") as f:
            json.dump(footprints, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, FOOTPRINTS_FILE)
    except Exception:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
        raise


def remove_footprint(folder: str) -> None:
    """
    Remove entry from footprints.json when folder is deleted remotely.
    """
    if not FOOTPRINTS_FILE.exists():
        return

    try:
        with open(FOOTPRINTS_FILE, "r") as f:
            footprints = json.load(f)
    except Exception:
        footprints = {}

    if folder in footprints:
        del footprints[folder]
        tmp_fd, tmp_path = tempfile.mkstemp(prefix=FOOTPRINTS_FILE.name + ".", dir=str(FOOTPRINTS_FILE.parent))
        try:
            with os.fdopen(tmp_fd, "w") as f:
                json.dump(footprints, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, FOOTPRINTS_FILE)
        except Exception:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass




def cleanup_remote(ip: str, folder_name: str) -> None:
    """
    Remove the remote folder after successful copy. Uses sudo with password.
    Also updates footprints.json to reflect deletion.
    """
    remote_cmd = f"echo '{PI_PASS}' | sudo -S rm -rf {REMOTE_DIR}/{folder_name}"
    res = _ssh(ip, remote_cmd)
    if res.returncode != 0:
        print(f"[WARN] Cleanup remote failed for {ip}:{folder_name} -> {res.stderr.strip()}")
    else:
        print(f"[CLEANUP] Deleted {folder_name} from {ip}, removing footprint entry")
        remove_footprint(folder_name)


def is_raspberry_pi(ip: str) -> bool:
    """
    Probe /proc/cpuinfo or /etc/os-release to confirm it's a Raspberry Pi.
    Supports Pi Zero/2/3/4/5 and Compute Modules.
    """
    res = _ssh(ip, "cat /proc/cpuinfo || true")
    if res.returncode == 0:
        low = res.stdout.lower()
        # broaden the keywords
        if any(k in low for k in [
            "raspberry", "bcm27", "bcm28", "bcm283", "bcm2835",
            "bcm2711", "bcm2838", "model", "hardware"
        ]):
            return True

    # fallback: check the OS name
    res_os = _ssh(ip, "cat /etc/os-release || true")
    if res_os.returncode == 0 and "raspbian" in res_os.stdout.lower():
        return True

    return False



def list_remote_folders(ip: str) -> list[str]:
    """
    Return a list of folder names in REMOTE_DIR (one per line).
    Uses 'ls -1' for stable parsing. Gracefully handles missing dir.
    """
    res = _ssh(ip, f"test -d {REMOTE_DIR} && ls -1 {REMOTE_DIR} || echo '__NO_DIR__'")
    if res.returncode != 0:
        print(f"[ERROR] Could not list {ip} logs: {res.stderr.strip()}")
        return []
    out = res.stdout.strip().splitlines()
    if out == ["__NO_DIR__"]:
        print(f"[INFO] Remote dir {REMOTE_DIR} not found on {ip}")
        return []
    return [x.strip() for x in out if x.strip()]


def _atomic_write_json(path: Path, data: list) -> None:
    """
    Write JSON atomically to avoid corruption on crashes.
    """
    tmp_fd, tmp_path = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(tmp_fd, "w") as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        # clean up temp if replace fails
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
        raise


def record_transfer(mac: str, ip: str, folder: str) -> None:
    """Maintain only recent transfer entries in transfer_history.json"""
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    entry = {"mac": mac, "ip": ip, "folder": folder, "time": now}

    # Load old entries if file exists
    history = []
    if FORENSIC_LOG.exists():
        try:
            with open(FORENSIC_LOG, "r") as f:
                history = json.load(f)
        except Exception:
            history = []

    # Append new entry
    history.append(entry)

    # ✅ Keep only the last N entries (most recent)
    if len(history) > MAX_HISTORY_ENTRIES:
        history = history[-MAX_HISTORY_ENTRIES:]

    # Atomic write
    _atomic_write_json(FORENSIC_LOG, history)

    # ✅ Record in footprints.json too
    record_footprint(mac, ip, folder)




# Backward compatibility alias
def record_forensic(mac: str, folder: str, ip: str | None = None) -> None:
    record_transfer(mac, ip or "unknown", folder)


def _valid_folder(name: str) -> bool:
    """
    Your logs are 12-digit folder names (e.g., '632502030887').
    Adjust here if your naming changes.
    """
    return len(name) == 12 and name.isdigit()


def sync_pi_direct(ip: str, mac: str, name: str) -> None:
    print(f"[INFO] Found {name} at {ip}")

    if not is_raspberry_pi(ip):
        print(f"[SKIP] {name} at {ip} is not a Raspberry Pi")
        return

    folders = list_remote_folders(ip)
    if not folders:
        print(f"[INFO] No entries in {REMOTE_DIR} on {name} ({ip})")
        return

    for folder in folders:
        if not _valid_folder(folder):
            continue
        print(f"[SYNC] {name}:{folder}")
        if scp_folder(ip, folder):
            print(f"[SUCCESS] {folder} transferred from {name}")
            cleanup_remote(ip, folder)
            record_transfer(mac, ip, folder)
        else:
            print(f"[FAIL] Could not transfer {folder} from {name}")


def sync_pi(mac: str, name: str) -> None:
    ip = find_ip_from_mac(mac)
    if not ip:
        print(f"[WARN] {name} ({mac}) not found on network")
        return

    print(f"[INFO] Found {name} at {ip}")

    # verify it's a Raspberry Pi before continuing
    if not is_raspberry_pi(ip):
        print(f"[SKIP] {name} at {ip} is not a Raspberry Pi")
        return

    folders = list_remote_folders(ip)
    if not folders:
        print(f"[INFO] No entries in {REMOTE_DIR} on {name} ({ip})")
        return

    any_synced = False
    for folder in folders:
        if not _valid_folder(folder):
            continue
        print(f"[SYNC] {name}:{folder}")
        if scp_folder(ip, folder):
            print(f"[SUCCESS] {folder} transferred from {name}")
            cleanup_remote(ip, folder)
            record_transfer(mac, ip, folder)
            any_synced = True
        else:
            print(f"[FAIL] Could not transfer {folder} from {name}")

    if not any_synced:
        print(f"[INFO] No valid log folders found on {name} ({ip})")


def main():
    reset_json_files()   
    last_hash = ""
    macs: dict[str, str] = {}

    # If pis.json missing, start with empty mapping
    if not MAC_MAP_FILE.exists():
        print(f"[WARN] {MAC_MAP_FILE} not found. Creating an empty one.")
        _atomic_write_json(MAC_MAP_FILE, {})  # create {} file
        last_hash = _sha1_file(MAC_MAP_FILE)

    while not _SHUTDOWN:
        try:
            now_hash = _sha1_file(MAC_MAP_FILE)
            if now_hash != last_hash:
                # Reload when content changes (not just mtime)
                with open(MAC_MAP_FILE, "r") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        macs = loaded
                    else:
                        raise ValueError("pis.json must be a JSON object of {mac: name}")
                last_hash = now_hash
                print("[INFO] Reloaded MAC map")
        except Exception as e:
            print(f"[ERROR] Could not load MAC map: {e}")
            macs = {}

        # Do one network scan for all Pis
        arp_results = scan_all_pis()
        print(f"[INFO] Discovered {len(arp_results)} devices via arp-scan")

        for mac, name in macs.items():
            if _SHUTDOWN:
                break
            ip = arp_results.get(mac.lower())
            if not ip:
                print(f"[WARN] {name} ({mac}) not found in scan")
                continue
            sync_pi_direct(ip, mac, name)


        # Small pause between scans
        for _ in range(SCAN_INTERVAL_SEC):
            if _SHUTDOWN:
                break
            time.sleep(1)

    print("[INFO] Exit complete.")

def reset_json_files():
    """
    Optional: Clear footprints.json and transfer_history.json at startup.
    Use only if you want each session to start clean.
    """
    for fpath in [FOOTPRINTS_FILE, FORENSIC_LOG]:
        try:
            if fpath.exists():
                print(f"[RESET] Clearing {fpath.name}")
                _atomic_write_json(fpath, {} if "footprints" in fpath.name else [])
        except Exception as e:
            print(f"[WARN] Could not reset {fpath.name}: {e}")


if __name__ == "__main__":
    main()
