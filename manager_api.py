#!/usr/bin/env python3
import os, json, time, shutil, stat, tempfile, re, asyncio, socket, subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from fastapi import FastAPI, HTTPException, Request, Query, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
import socket
import asyncio
from pathlib import Path
import re
import subprocess
import json
import time

import sys
import shutil

from typing import Dict, Set
from concurrent.futures import ThreadPoolExecutor


# ===== Paths & config =====
PROJECT_DIR = Path(__file__).resolve().parent

PI_USER = os.environ.get("PI_USER", "pi")
PI_PASS = os.environ.get("PI_PASS", "raspberry")
REMOTE_DIR = os.environ.get("REMOTE_DIR", "/home/pi/router_logs")

COMPOSE_DIR = Path(os.environ.get("COMPOSE_DIR", str(PROJECT_DIR)))
COMPOSE_BIN = os.environ.get("COMPOSE_BIN", "docker compose")
SERVICE_NAME = os.environ.get("SERVICE_NAME", "logserver")
TARGET_DIR = Path(os.environ.get("TARGET_DIR", str(PROJECT_DIR / "Target")))
HOT_TRANSFER = PROJECT_DIR / "hot_transfer"
PIS_JSON = HOT_TRANSFER / "pis.json"
FORENSIC_LOG = HOT_TRANSFER / "transfer_history.json"
FOOTPRINTS = HOT_TRANSFER / "footprints.json"

# ANALYTICS_URL = os.environ.get("ANALYTICS_URL", "http://localhost:8043/")
API_PORT = int(os.environ.get("API_PORT", "8055"))

SSH_CONNECT_TIMEOUT = int(os.environ.get("SSH_CONNECT_TIMEOUT", "20"))
SCAN_IFACES_FIRST = [i for i in os.environ.get("SCAN_IFACES_FIRST", "wlo1,enp170s0").split(",") if i]

# Async + network control knobs
ARP_TTL       = float(os.environ.get("ARP_TTL", "10"))   # seconds to keep ARP cache entries
STATUS_CONC   = int(os.environ.get("STATUS_CONC", "8"))  # concurrent /status checks
START_CONC    = int(os.environ.get("START_CONC", "6"))   # concurrent /start prep
SCP_CONC      = int(os.environ.get("SCP_CONC", "3"))     # concurrent transfers
SCP_KBPS      = os.environ.get("SCP_KBPS")               # e.g., "50000" caps to ~50 Mbps/stream
SCAN_TIMEOUT  = float(os.environ.get("SCAN_TIMEOUT", "8")) # arp-scan timeout per iface

TEMPLATES_DIR = PROJECT_DIR / "templates"
STATIC_DIR    = PROJECT_DIR / "static"
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)
TARGET_DIR.mkdir(parents=True, exist_ok=True)
HOT_TRANSFER.mkdir(parents=True, exist_ok=True)

for f, empty in [(FORENSIC_LOG, "[]"), (FOOTPRINTS, "{}")]:
    if not f.exists():
        f.write_text(empty, encoding="utf-8")

# ===== Create FastAPI app FIRST =====
app = FastAPI(title="RMA Manager API", version="1.0")


def get_local_ip():
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # doesn’t need to actually reach 8.8.8.8 — just used to infer interface IP
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()

local_ip = get_local_ip()


# # === CORS CONFIG ===
# # Default allowed origins (local + LAN IPs)
# local_ip = socket.gethostbyname(socket.gethostname())
# default_origins = [
#     "http://127.0.0.1:8055",
#     "http://localhost:8055",
#     f"http://{local_ip}:8055"
# ]

# # You can override/add origins via environment variable (comma-separated)
# extra_origins = os.environ.get("CORS_ALLOW_ORIGINS", "")
# if extra_origins:
#     default_origins.extend([x.strip() for x in extra_origins.split(",") if x.strip()])

# # Ensure no duplicates
# allow_origins = list(set(default_origins))

app.add_middleware(SessionMiddleware, secret_key="super-secret-key")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ===== Mount static & templates =====
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# ===== Constants =====
STATE_FILE = PROJECT_DIR / ".manager_state.json"
DEFAULT_BATCH_PREFIX = ".get_ready_logging_"
DONE_TOKEN_PREFIX = ".first_copy_done_"
MAC_RE = re.compile(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$", re.I)

# ===== Root page =====
@app.get("/")
def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

# ===== Utilities =====
def _atomic_write(path: Path, data: str) -> None:
    tmp_fd, tmp_path = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(tmp_fd, "w") as f:
            f.write(data); f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try: os.unlink(tmp_path)
        except Exception: pass
        raise

def _atomic_write_json(path: Path, obj) -> None:
    _atomic_write(path, json.dumps(obj, indent=2))

def _load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default

async def _run_async(*cmd: str, cwd: Optional[Path]=None, timeout: Optional[float]=None) -> Tuple[int, str]:
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=str(cwd) if cwd else None,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    try:
        out_b, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        try: proc.kill()
        except Exception: pass
        return 124, f"[timeout] {' '.join(cmd)}"
    return proc.returncode, (out_b.decode(errors="replace") if out_b else "")

def _clear_dir_sync(path: Path) -> None:
    if not path.exists():
        return
    for name in os.listdir(path):
        full = path / name
        try:
            if full.is_file() or full.is_symlink():
                full.unlink(missing_ok=True)
            elif full.is_dir():
                def onerror(func, p, exc_info):
                    try:
                        os.chmod(p, stat.S_IWUSR | stat.S_IREAD | stat.S_IEXEC)
                        func(p)
                    except Exception:
                        pass
                shutil.rmtree(full, onerror=onerror)
        except Exception:
            pass

def _latest_batch_id() -> Optional[str]:
    st = _load_json(STATE_FILE, {})
    return st.get("batch_id")

def _set_batch_id(bid: str) -> None:
    st = _load_json(STATE_FILE, {})
    st["batch_id"] = bid
    _atomic_write_json(STATE_FILE, st)

def _load_pis() -> Dict[str, str]:
    data = _load_json(PIS_JSON, {})
    return {k.lower(): v for k, v in data.items() if MAC_RE.match(k.lower())}

def _parse_done_tokens(files: list[str]) -> list[str]:
    """
    Detect completed logs from '.first_copy_done_<id>' pattern.
    Extracts log IDs and returns them.
    """
    done = []
    for f in files:
        if f.startswith(".first_copy_done_"):
            log_id = f.replace(".first_copy_done_", "").strip()
            done.append(log_id)
    return done


# ===== Interface discovery =====
EXCLUDE_IFACE_PREFIXES = (
    "lo", "docker", "br-", "veth", "virbr", "tun", "tap",
    "wg", "tailscale", "zt", "vmnet", "kvm"
)

def _list_scan_ifaces() -> List[str]:
    try:
        import subprocess
        res = subprocess.run(
            ["ip", "-4", "-o", "addr", "show", "up"],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
        )
        ifaces: List[str] = []
        if res.returncode == 0:
            for line in (res.stdout or "").splitlines():
                parts = line.split()
                if len(parts) >= 2:
                    iface = parts[1]
                    if iface.startswith(EXCLUDE_IFACE_PREFIXES):
                        continue
                    if iface not in ifaces:
                        ifaces.append(iface)
        else:
            ifaces = []
    except Exception:
        ifaces = []

    if not ifaces:
        ifaces = ["enp170s0", "enp3s0", "eth0", "wlo1", "wlan0"]

    # prefer env order
    ordered = []
    for p in SCAN_IFACES_FIRST:
        if p in ifaces and p not in ordered:
            ordered.append(p)
    for i in ifaces:
        if i not in ordered:
            ordered.append(i)
    return ordered

# ===== ARP cache (one scan per iface, TTL) + background refresh =====
_ARP_CACHE: Dict[str, Tuple[str, float]] = {}  # mac -> (ip, expiry)
_ARP_LOCK = asyncio.Lock()
_ARP_SCANNING = asyncio.Lock()
_BG_TASKS: List[asyncio.Task] = []

def _parse_arp_scan_lines(text: str) -> Dict[str, str]:
    found: Dict[str, str] = {}
    for line in text.splitlines():
        cols = line.strip().split()
        if len(cols) >= 2 and re.match(r"^\d{1,3}(?:\.\d{1,3}){3}$", cols[0]):
            ip, mac = cols[0], cols[1].lower()
            if MAC_RE.match(mac):
                found[mac] = ip
    return found

async def _refresh_arp_cache_once() -> None:
    async with _ARP_SCANNING:  # serialize scans
        ifaces = _list_scan_ifaces()
        now = time.time()
        found: Dict[str, str] = {}

        # non-sudo per iface
        for iface in ifaces:
            rc, out = await _run_async("arp-scan", "--interface", iface, "--localnet", timeout=SCAN_TIMEOUT)
            if rc == 0:
                found.update(_parse_arp_scan_lines(out))

        # fallback sudo localnet if nothing
        if not found:
            rc, out = await _run_async("sudo", "-n", "arp-scan", "--localnet", timeout=SCAN_TIMEOUT)
            if rc == 0:
                found.update(_parse_arp_scan_lines(out))

        # neighbor table fallback
        rc, out = await _run_async("ip", "neigh", "show", timeout=5)
        if rc == 0:
            for line in out.splitlines():
                parts = line.split()
                # 192.168.0.4 dev enp170s0 lladdr b8:27:eb:4a:4b:ea REACHABLE
                if len(parts) >= 5 and parts[0].count(".") == 3:
                    try:
                        idx = parts.index("lladdr")
                        mac = parts[idx + 1].lower()
                        ip = parts[0]
                        if MAC_RE.match(mac):
                            found[mac] = ip
                    except ValueError:
                        pass

        # legacy arp cache fallback
        rc, out = await _run_async("arp", "-n", timeout=5)
        if rc == 0:
            for line in out.splitlines():
                cols = line.split()
                if len(cols) >= 3 and re.match(r"^\d{1,3}(?:\.\d{1,3}){3}$", cols[0]):
                    mac = cols[2].lower()
                    ip = cols[0]
                    if MAC_RE.match(mac):
                        found[mac] = ip

        async with _ARP_LOCK:
            exp = now + ARP_TTL
            for mac, ip in found.items():
                _ARP_CACHE[mac] = (ip, exp)

async def mac_to_ip(mac: str, refresh_if_missing: bool = True) -> Optional[str]:
    mac = (mac or "").strip().lower()
    if not MAC_RE.match(mac):
        return None
    now = time.time()
    async with _ARP_LOCK:
        hit = _ARP_CACHE.get(mac)
        if hit and hit[1] > now:
            return hit[0]
    if refresh_if_missing:
        await _refresh_arp_cache_once()
        async with _ARP_LOCK:
            hit = _ARP_CACHE.get(mac)
            return hit[0] if hit else None
    return None


def _cache_hit(mac: str) -> Optional[str]:
    """
    Return cached IP for mac if exists.
    TTL is ignored for UI display to prevent 'coming and going'.
    """
    mac = mac.lower()
    hit = _ARP_CACHE.get(mac)
    return hit[0] if hit else None


# Background ARP warm loop + graceful shutdown
async def _arp_warm_loop():
    try:
        await _refresh_arp_cache_once()   # prime
        while True:
            await asyncio.sleep(max(ARP_TTL, 10))
            await _refresh_arp_cache_once()
    except asyncio.CancelledError:
        # Allow clean cancellation on shutdown
        pass

# =========================
# Watchdog: monitor Pis for new .first_copy_done_* tokens
# =========================

DONE_CACHE_FILE = PROJECT_DIR / ".done_cache.json"
USB_CACHE_FILE = PROJECT_DIR / ".usb_cache.json"

# ✅ Always recreate clean caches on startup
for fpath, init_val in [
    (DONE_CACHE_FILE, "{}"),
    (USB_CACHE_FILE, "{}"),
]:
    try:
        if fpath.exists():
            print(f"[INIT] Removing old cache file: {fpath.name}")
            fpath.unlink(missing_ok=True)
        fpath.write_text(init_val, encoding="utf-8")
        print(f"[INIT] Created fresh cache file: {fpath.name}")
    except Exception as e:
        print(f"[INIT] ⚠️ Failed to reset {fpath.name}: {e}")

def _update_done_status(mac: str, log_id: str):
    """
    Cache which Pis have finished so frontend can show status instantly.
    """
    cache = _load_json(DONE_CACHE_FILE, {})
    cache[mac] = {"log_id": log_id, "timestamp": time.time()}
    _atomic_write_json(DONE_CACHE_FILE, cache)


def _update_usb_status(mac: str, usb_id: str):
    """
    Cache which Pis have detected USB connections.
    """
    cache = _load_json(USB_CACHE_FILE, {})
    cache[mac] = {"usb_id": usb_id, "timestamp": time.time()}
    _atomic_write_json(USB_CACHE_FILE, cache)


async def _watchdog_logs():
    """
    Background task: polls each Pi every few seconds.
    When a .first_copy_done_* file is detected, updates local cache.
    """
    seen_tokens = {}  # mac -> last seen log_id

    while True:
        pis = _load_pis()
        for mac, name in pis.items():
            ip = _cache_hit(mac)
            if not ip:
                continue

            try:
                files = await _list_remote(ip)
                tokens = _parse_done_tokens(files)
                if not tokens:
                    continue

                latest_token = tokens[-1]
                last_seen = seen_tokens.get(mac)
                if latest_token != last_seen:
                    seen_tokens[mac] = latest_token
                    print(
                        f"[WATCHDOG] {name} ({mac}) → IP {ip} → ⏳ log token received ({latest_token})"
                    )

                    # Update internal status store for /status endpoint
                    _update_done_status(mac, latest_token)

            except Exception as e:
                print(f"[WATCHDOG] ⚠️ Error checking {mac}: {e}")

        await asyncio.sleep(5)  # repeat every 5 sec


# =========================
# Watchdog for USB presence
# =========================

async def _watchdog_usb():
    """
    Continuously checks each Pi for .USB_connected_* tokens.
    If any exist, mark that Pi as having a connected USB in cache.
    Automatically refreshes ARP cache if IP is missing.
    """
    print("[WATCHDOG-USB] 🔍 Starting USB presence monitor...")
    seen_connected = set()

    while True:
        pis = _load_pis()
        for mac, name in pis.items():
            ip = _cache_hit(mac)
            if not ip:
                # Refresh ARP if IP missing
                ip = await mac_to_ip(mac, refresh_if_missing=True)
            if not ip:
                continue  # still unreachable

            try:
                files = await _list_remote(ip)
                has_usb = any(f.startswith(".USB_connected_") for f in files)

                if has_usb:
                    print(f"[WATCHDOG-USB] {name} ({mac}) → IP {ip} → 🔌 USB connected")
                    _update_usb_status(mac, "connected")
                    seen_connected.add(mac)

            except Exception as e:
                print(f"[WATCHDOG-USB] ⚠️ Error checking {mac}: {e}")

        await asyncio.sleep(5)




@app.on_event("startup")
async def _on_startup():
    _BG_TASKS.append(asyncio.create_task(_arp_warm_loop()))
    _BG_TASKS.append(asyncio.create_task(_watchdog_logs()))
    _BG_TASKS.append(asyncio.create_task(_watchdog_usb())) 

@app.on_event("shutdown")
async def _on_shutdown():
    for t in _BG_TASKS:
        t.cancel()
    await asyncio.gather(*_BG_TASKS, return_exceptions=True)

# ===== SSH helpers (async) =====
def _ssh_cmd(ip: str, remote_cmd: str) -> List[str]:
    return [
        "sshpass","-p", PI_PASS, "ssh",
        "-o","BatchMode=yes",
        "-o","StrictHostKeyChecking=no",
        "-o","UserKnownHostsFile=/dev/null",
        "-o",f"ConnectTimeout={SSH_CONNECT_TIMEOUT}",
        f"{PI_USER}@{ip}", remote_cmd
    ]

async def _is_pi(ip: str) -> bool:
    rc, out = await _run_async(*_ssh_cmd(ip, "cat /proc/cpuinfo || true"), timeout=6)
    if rc == 0 and any(k in (out or "").lower() for k in ["raspberry","bcm27","bcm28","bcm283","bcm2711","model"]):
        return True
    rc2, out2 = await _run_async(*_ssh_cmd(ip, "cat /etc/os-release || true"), timeout=4)
    return (rc2 == 0 and "raspbian" in (out2 or "").lower())



async def _list_remote(ip: str) -> list[str]:
    """
    List all files (including hidden) in the router_logs directory.
    Returns plain filenames.
    """
    try:
        cmd = (
            f'sshpass -p "{PI_PASS}" '
            f'ssh -o StrictHostKeyChecking=no {PI_USER}@{ip} '
            f'"ls -A /home/pi/router_logs"'
        )
        proc = await asyncio.create_subprocess_shell(
            cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            print(f"[{ip}] ⚠️ ls failed: {stderr.decode().strip()}")
            return []
        files = stdout.decode().split()
        return [f.strip() for f in files if f.strip()]
    except Exception as e:
        print(f"[{ip}] ⚠️ Error listing remote: {e}")
        return []


async def _rm_remote(ip: str, glob_pattern: str) -> None:
    await _run_async(*_ssh_cmd(ip, f"bash -lc 'shopt -u failglob; shopt -s nullglob; for f in {REMOTE_DIR}/{glob_pattern}; do sudo rm -rf \"$f\"; done; sync'"), timeout=10)

async def _rm_remote_file(ip: str, name: str) -> None:
    await _run_async(*_ssh_cmd(ip, f"sudo rm -f {REMOTE_DIR}/{name} && sync"), timeout=5)

async def _touch_remote(ip: str, name: str) -> None:
    await _run_async(*_ssh_cmd(ip, f"bash -lc 'mkdir -p {REMOTE_DIR} && touch {REMOTE_DIR}/{name} && sync'"), timeout=6)

async def _scp_dir(ip: str, remote_folder: str, local_dir: Path) -> bool:
    local_dir.mkdir(parents=True, exist_ok=True)
    scp_cmd = [
        "sshpass","-p",PI_PASS,"scp",
        "-o","StrictHostKeyChecking=no",
        "-o","UserKnownHostsFile=/dev/null",
        "-o",f"ConnectTimeout={SSH_CONNECT_TIMEOUT}",
    ]
    if SCP_KBPS:
        scp_cmd += ["-l", SCP_KBPS]  # throttle kbps
    scp_cmd += ["-r", f"{PI_USER}@{ip}:{REMOTE_DIR}/{remote_folder}", str(local_dir) + "/"]
    rc, _ = await _run_async(*scp_cmd, timeout=None)  # transfer may be long
    return rc == 0

async def _docker_down():
    print("Running docker down...")
    parts = COMPOSE_BIN.split()
    rc, out = await _run_async(*parts, "down", cwd=COMPOSE_DIR, timeout=120)
    print("Docker down rc:", rc)


async def _docker_up() -> None:
    parts = COMPOSE_BIN.split()
    await _run_async(*parts, "up", "-d", SERVICE_NAME, cwd=COMPOSE_DIR, timeout=30)

# =========================
# FastAPI models
# =========================
class StartResponse(BaseModel):
    status: str
    batchid: str
    connected: Dict[str, bool]   # mac -> reachable
    pi_names: Dict[str, str]     # mac -> name

class PiStatus(BaseModel):
    ip: Optional[str]
    done: bool
    log_id: Optional[str]
    name: str
    usb_connected: Optional[bool] = False  


class StatusResponse(BaseModel):
    batchid: Optional[str]
    pis: Dict[str, PiStatus]  # mac -> PiStatus

class StopResponse(BaseModel):
    transferred: Dict[str, Optional[str]]  # mac -> log_id or None
    started_url: str

class HealthPiStatus(BaseModel):
    ip: Optional[str]
    done: Optional[bool] = None
    log_id: Optional[str] = None
    name: str

class HealthResponse(BaseModel):
    batchid: Optional[str]
    api_port: int
    docker_status: str
    pis: Dict[str, HealthPiStatus]


async def _start_background(batch_id, pis: Dict[str, str], skip_cleanup=False):
    try:
        print(f"[_start_background] START initiated for batch {batch_id}...")

        timestamp = time.strftime("%Y%m%d_%H%M%S")
        _set_batch_id(batch_id)

        # --- Clear Target and history first (only if not retrying) ---
        if not skip_cleanup:
            shutil.rmtree(TARGET_DIR, ignore_errors=True)
            TARGET_DIR.mkdir(parents=True, exist_ok=True)
            for file in [FOOTPRINTS, FORENSIC_LOG]:
                file.write_text("[]")

            # --- Stop Docker if running (fire and forget) ---
            asyncio.create_task(_docker_down())
        else:
            print(f"[START] Skipping cleanup - preserving existing data in {TARGET_DIR}")

        # --- Clear previous cache state ---
        for cache_file in [DONE_CACHE_FILE, USB_CACHE_FILE]:
            if cache_file.exists():
                cache_file.unlink(missing_ok=True)
                print(f"[START] Cleared cache file {cache_file.name}")


        # --- async semaphore to control SSH concurrency ---
        SEMAPHORE_LIMIT = 6
        semaphore = asyncio.Semaphore(SEMAPHORE_LIMIT)

        async def prepare_pi(mac, name):
            async with semaphore:
                ip = _cache_hit(mac) or await mac_to_ip(mac)
                if not ip:
                    print(f"[{mac}] ⚠️ No IP yet — skipping for now.")
                    return
                print(f"[{mac}] 🔗 Preparing Pi {name} at {ip}...")

                # build combined cleanup + ready command
                ts = time.strftime("%Y%m%d_%H%M%S")

                cleanup_script = f"""\
                set -e
                cd {REMOTE_DIR}
                echo "--- BEFORE CLEANUP ---"
                ls -A
                shopt -s nullglob
                for d in *; do
                    if [ -d "$d" ]; then
                        case "$d" in
                            [0-9]*) echo "Deleting log dir $d"; rm -rf "$d" ;;
                        esac
                    fi
                done
                rm -f .get_ready_logging_* .first_copy_done_* .USB_connected_*
                touch .get_ready_logging_{ts}
                chown -R {PI_USER}:{PI_USER} .
                echo "--- AFTER CLEANUP ---"
                ls -A
                sync
                """.strip()

                #  send heredoc via STDIN (bulletproof)
                ssh_cmd = (
                    f"sshpass -p '{PI_PASS}' ssh "
                    f"-o StrictHostKeyChecking=no -o ConnectTimeout=4 "
                    f"{PI_USER}@{ip} 'sudo bash -s' <<'REMOTE_EOF'\n"
                    f"{cleanup_script}\n"
                    f"REMOTE_EOF"
                )


                try:
                    proc = await asyncio.create_subprocess_shell(
                        ssh_cmd,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                    )
                    stdout, stderr = await proc.communicate()
                    if proc.returncode == 0:
                        print(f"[{mac}] ✅ Ready token sent ({ip})")
                    else:
                        print(f"[{mac}] ⚠️ Failed ({ip}): {stderr.decode().strip()}")
                except Exception as e:
                    print(f"[{mac}] ❌ SSH error ({ip}): {e}")

        # --- Kick off all Pis immediately ---
        tasks = [asyncio.create_task(prepare_pi(mac, name)) for mac, name in pis.items()]

        # --- In parallel, continue refreshing ARP and launching newly-found Pis ---
        async def watcher():
            checked = set()
            while len(checked) < len(pis):
                await asyncio.sleep(3)
                for mac, name in pis.items():
                    if mac in checked:
                        continue
                    ip = _cache_hit(mac)
                    if not ip:
                        ip = await mac_to_ip(mac)

                    if ip:
                        print(f"[watcher] 🎯 Found IP for {mac} -> {ip}, launching task")
                        checked.add(mac)
                        asyncio.create_task(prepare_pi(mac, name))
            print("[watcher] ✅ All Pis launched or checked.")

        asyncio.create_task(watcher())

        # --- Wait for current known Pis to finish, others will join as watcher finds them ---
        await asyncio.gather(*tasks)
        print(f"[_start_background] ✅ Initial Pis prepared; watcher will handle late arrivals.")
        return True

    except Exception as e:
        print(f"[_start_background] ❌ Error: {e}")
        return False


# ---------------------------
# /start endpoint
# ---------------------------


@app.post("/start")
async def start():
    pis = _load_pis()

    import time

    def _generate_new_batch_id():
        return time.strftime("%Y%m%d_%H%M%S")

    if not pis:
        raise HTTPException(400, "No Pis in hot_transfer/pis.json")

    batch_id = _generate_new_batch_id()

    # Run background task
    asyncio.create_task(_start_background(batch_id, pis, skip_cleanup=False))

    return {
        "status": "starting",
        "batch_id": batch_id,
        "poll_status_url": f"/start_status?batch_id={batch_id}"
    }


# async def _start_background(batch_id, pis: Dict[str, str], skip_cleanup=False):
#     try:
#         print(f"[_start_background] START initiated for batch {batch_id}...")

#         timestamp = time.strftime("%Y%m%d_%H%M%S")
#         _set_batch_id(batch_id)

#         # --- Clear Target and history first (only if not retrying) ---
#         if not skip_cleanup:
#             shutil.rmtree(TARGET_DIR, ignore_errors=True)
#             TARGET_DIR.mkdir(parents=True, exist_ok=True)
#             for file in [FOOTPRINTS, FORENSIC_LOG]:
#                 file.write_text("[]")

#             # --- Stop Docker if running (fire and forget) ---
#             asyncio.create_task(_docker_down())
#         else:
#             print(f"[START] Skipping cleanup - preserving existing data in {TARGET_DIR}")

#         # --- Clear previous cache state ---
#         for cache_file in [DONE_CACHE_FILE, USB_CACHE_FILE]:
#             if cache_file.exists():
#                 cache_file.unlink(missing_ok=True)
#                 print(f"[START] Cleared cache file {cache_file.name}")


#         # --- async semaphore to control SSH concurrency ---
#         SEMAPHORE_LIMIT = 6
#         semaphore = asyncio.Semaphore(SEMAPHORE_LIMIT)

#         async def prepare_pi(mac, name):
#             """Returns True if cleanup successful, False otherwise"""
#             async with semaphore:
#                 ip = _cache_hit(mac) or await mac_to_ip(mac)
#                 if not ip:
#                     print(f"[{mac}] ⚠️ No IP yet — skipping for now.")
#                     return False
                    
#                 print(f"[{mac}] 🔗 Preparing Pi {name} at {ip}...")

#                 # build combined cleanup + ready command
#                 ts = time.strftime("%Y%m%d_%H%M%S")

#                 cleanup_script = f"""\
#                 set -e
#                 cd {REMOTE_DIR}
#                 echo "--- BEFORE CLEANUP ---"
#                 ls -A
#                 shopt -s nullglob
#                 for d in *; do
#                     if [ -d "$d" ]; then
#                         case "$d" in
#                             [0-9]*) echo "Deleting log dir $d"; rm -rf "$d" ;;
#                         esac
#                     fi
#                 done
#                 rm -f .get_ready_logging_* .first_copy_done_* .USB_connected_*
#                 touch .get_ready_logging_{ts}
#                 chown -R {PI_USER}:{PI_USER} .
#                 echo "--- AFTER CLEANUP ---"
#                 ls -A
#                 sync
#                 echo "CLEANUP_COMPLETE_SUCCESS"
#                 """.strip()

#                 ssh_cmd = (
#                     f"sshpass -p '{PI_PASS}' ssh "
#                     f"-o StrictHostKeyChecking=no -o ConnectTimeout=4 "
#                     f"{PI_USER}@{ip} 'sudo bash -s' <<'REMOTE_EOF'\n"
#                     f"{cleanup_script}\n"
#                     f"REMOTE_EOF"
#                 )

#                 try:
#                     proc = await asyncio.create_subprocess_shell(
#                         ssh_cmd,
#                         stdout=asyncio.subprocess.PIPE,
#                         stderr=asyncio.subprocess.PIPE,
#                     )
#                     stdout, stderr = await proc.communicate()
                    
#                     stdout_text = stdout.decode().strip()
#                     stderr_text = stderr.decode().strip()
                    
#                     # Verify cleanup was successful
#                     if proc.returncode == 0 and "CLEANUP_COMPLETE_SUCCESS" in stdout_text:
#                         print(f"[{mac}] ✅ Ready token sent ({ip}) - Cleanup verified")
#                         return True
#                     else:
#                         print(f"[{mac}] ⚠️ Failed ({ip}): {stderr_text or 'Cleanup verification failed'}")
#                         return False
                        
#                 except Exception as e:
#                     print(f"[{mac}] ❌ SSH error ({ip}): {e}")
#                     return False

#         # --- Kick off all Pis immediately ---
#         tasks = [asyncio.create_task(prepare_pi(mac, name)) for mac, name in pis.items()]

#         # --- In parallel, continue refreshing ARP and launching newly-found Pis ---
#         async def watcher():
#             checked = set()
#             while len(checked) < len(pis):
#                 await asyncio.sleep(3)
#                 for mac, name in pis.items():
#                     if mac in checked:
#                         continue
#                     ip = _cache_hit(mac)
#                     if not ip:
#                         ip = await mac_to_ip(mac)

#                     if ip:
#                         print(f"[watcher] 🎯 Found IP for {mac} -> {ip}, launching task")
#                         checked.add(mac)
#                         asyncio.create_task(prepare_pi(mac, name))
#             print("[watcher] ✅ All Pis launched or checked.")

#         asyncio.create_task(watcher())

#         # --- Wait for current known Pis to finish and collect results ---
#         results = await asyncio.gather(*tasks)
        
#         # Count successful cleanups
#         success_count = sum(1 for result in results if result)
#         total_count = len(pis)
        
#         print(f"[_start_background] ✅ {success_count}/{total_count} Pis cleaned and verified.")
        
#         # Return True only if ALL Pis cleaned successfully
#         all_success = success_count == total_count
        
#         if not all_success:
#             print(f"[_start_background] ⚠️ Warning: {total_count - success_count} Pi(s) failed cleanup")
        
#         return all_success

#     except Exception as e:
#         print(f"[_start_background] ❌ Error: {e}")
#         return False


# ---------------------------
# /start endpoint
# ---------------------------

# @app.post("/start")
# async def start():
#     pis = _load_pis()

#     def _generate_new_batch_id():
#         return time.strftime("%Y%m%d_%H%M%S")

#     if not pis:
#         raise HTTPException(400, "No Pis in hot_transfer/pis.json")

#     batch_id = _generate_new_batch_id()

#     # Wait for cleanup to complete and verify
#     cleanup_success = await _start_background(batch_id, pis, skip_cleanup=False)
    
#     # Return response only after cleanup is verified
#     return {
#         "status": "starting" if cleanup_success else "cleanup_failed",
#         "batch_id": batch_id,
#         "poll_status_url": f"/start_status?batch_id={batch_id}"
#     }






@app.post("/retry")
async def retry(failed_ips: List[str]):
    """
    Retry failed Pis without clearing existing data.
    UI sends list of IP addresses that failed.
    
    Request body example:
    ["192.168.1.100", "192.168.1.101", "192.168.1.102"]
    """
    import time

    def _generate_new_batch_id():
        return time.strftime("%Y%m%d_%H%M%S")

    if not failed_ips:
        raise HTTPException(400, "No failed IPs provided in request body")

    # Load all Pis and find MACs for the failed IPs
    all_pis = _load_pis()
    
    # Build reverse mapping: IP -> MAC
    ip_to_mac = {}
    for mac in all_pis.keys():
        ip = _cache_hit(mac) or await mac_to_ip(mac)
        if ip:
            ip_to_mac[ip] = mac
    
    # Find MACs for the failed IPs
    retry_pis = {}
    not_found_ips = []
    
    for ip in failed_ips:
        if ip in ip_to_mac:
            mac = ip_to_mac[ip]
            retry_pis[mac] = all_pis[mac]
        else:
            not_found_ips.append(ip)
    
    if not retry_pis:
        raise HTTPException(
            400, 
            f"Could not find MAC addresses for provided IPs: {', '.join(failed_ips)}"
        )
    
    if not_found_ips:
        print(f"[RETRY] Warning: Could not resolve these IPs to MACs: {not_found_ips}")

    batch_id = _generate_new_batch_id()

    # Run background task with skip_cleanup=True to preserve existing folders
    asyncio.create_task(_start_background(batch_id, retry_pis, skip_cleanup=True))

    return {
        "status": "retrying",
        "batch_id": batch_id,
        "retry_count": len(retry_pis),
        "retrying_ips": failed_ips,
        "retrying_macs": list(retry_pis.keys()),
        "not_found_ips": not_found_ips if not_found_ips else None,
        "poll_status_url": f"/start_status?batch_id={batch_id}"
    }



@app.get("/pi/status")
def pi_status_api():
    import json, subprocess, re, os, socket
    from pathlib import Path
    from concurrent.futures import ThreadPoolExecutor, as_completed
    
    SCRIPT_DIR = Path(__file__).parent
    PIS_JSON = SCRIPT_DIR / "hot_transfer" / "pis.json"
    TARGET_FILE = SCRIPT_DIR / "target_pi.txt"
    SCAN_TIMEOUT = 5  # Reduced from 10
    SSH_TIMEOUT = 2   # Reduced from 5
    SSH_USER = "pi"
    
    def run(cmd, timeout=SCAN_TIMEOUT):
        try:
            out = subprocess.run(cmd, shell=True, text=True,
                               capture_output=True, timeout=timeout)
            return out.stdout
        except:
            return ""
    
    def parse(output):
        if isinstance(output, dict):
            return {}
        mac_to_ip = {}
        for line in output.splitlines():
            parts = line.split()
            if len(parts) < 2:
                continue
            ip = next((p for p in parts
                      if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", p)), None)
            mac = next((p.lower() for p in parts
                       if re.match(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$", p.lower())), None)
            if ip and mac:
                mac_to_ip[mac] = ip
        return mac_to_ip
    
    def check_ssh(ip):
        # Use shorter timeout and add more aggressive options
        cmd = f"ssh -o ConnectTimeout={SSH_TIMEOUT} -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null {SSH_USER}@{ip} 'echo 2>&1' 2>&1"
        try:
            result = subprocess.run(cmd, shell=True, text=True,
                                  capture_output=True, timeout=SSH_TIMEOUT + 1)
            if result.returncode == 0:
                return True
            if "Permission denied" in result.stderr or "Permission denied" in result.stdout:
                return True
            return False
        except:
            return False
    
    # Load JSON
    if not PIS_JSON.exists():
        return {"error": f"pis.json missing at {PIS_JSON}"}
    
    pis = json.loads(PIS_JSON.read_text())
    
    # Scan network - only use interfaces that exist
    mac_to_ip = {}
    available_ifaces = []
    for iface in ["enp170s0", "wlo1", "eth0", "wlan0"]:
        try:
            socket.if_nametoindex(iface)
            available_ifaces.append(iface)
        except:
            pass
    
    # Use faster arp-scan with timeout and retry limits
    for iface in available_ifaces:
        mac_to_ip.update(parse(run(f"sudo arp-scan --interface {iface} --localnet --timeout=500 --retry=1 2>/dev/null", timeout=3)))
    
    # These are faster, run them always
    mac_to_ip.update(parse(run("ip neigh show", timeout=2)))
    mac_to_ip.update(parse(run("arp -n", timeout=2)))
    
    # Build mapping
    pi_data = {}
    
    for mac, label in pis.items():
        mac_lower = mac.lower()
        is_active = mac_lower in mac_to_ip
        
        if is_active:
            ip = mac_to_ip[mac_lower]
            pi_data[label] = {
                "ip": ip,
                "mac": mac,
                "arp_reachable": True,
                "ssh_reachable": None
            }
        else:
            pi_data[label] = {
                "ip": None,
                "mac": mac,
                "arp_reachable": False,
                "ssh_reachable": False
            }
    
    # Check SSH reachability with increased parallelism
    active_labels = [label for label, data in pi_data.items() if data["arp_reachable"]]
    
    with ThreadPoolExecutor(max_workers=20) as executor:  # Increased from 10
        future_to_label = {
            executor.submit(check_ssh, pi_data[label]["ip"]): label 
            for label in active_labels
        }
        
        for future in as_completed(future_to_label):
            label = future_to_label[future]
            try:
                ssh_status = future.result()
                pi_data[label]["ssh_reachable"] = ssh_status
            except:
                pi_data[label]["ssh_reachable"] = False
    
    # Write to text file
    TARGET_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(TARGET_FILE, "w") as f:
        for label, data in pi_data.items():
            if data["ssh_reachable"] == True:
                f.write(f"{data['ip']}:{label}\n")
    
    return pi_data

import asyncio
import os
import time
from pathlib import Path
from typing import Dict, Set
from fastapi import WebSocket, WebSocketDisconnect

BASE_DIR = Path(os.path.dirname(os.path.abspath(__file__)))

SERVICE_TIMER = "router-sync.timer"
TARGET_FOLDER = BASE_DIR / "Target"
MAPPING_FILE = BASE_DIR / "target_pi.txt"


def load_ip_to_rma_mapping() -> Dict[str, str]:
    """
    Loads the IP to RMA_DROP mapping from target_pi.txt
    Returns: Dict with IP as key and RMA_DROP name as value
    Example: {"192.168.0.14": "RMA_DROP_CABLE01"}
    """
    mapping = {}
    try:
        with open(MAPPING_FILE, 'r') as f:
            for line in f:
                line = line.strip()
                if line and ':' in line:
                    ip, rma_drop = line.split(':', 1)
                    mapping[ip.strip()] = rma_drop.strip()
        print(f"[Mapping] Loaded {len(mapping)} IP-to-RMA mappings")
        return mapping
    except Exception as e:
        print(f"[Mapping] Error loading mapping file: {e}")
        return {}

def check_folder_exists(ip_address: str) -> bool:
    """
    Checks if a folder with the given IP address exists in the target folder
    and contains at least one subdirectory (log folder)
    """
    ip_folder = TARGET_FOLDER / ip_address
    if not ip_folder.exists() or not ip_folder.is_dir():
        return False
    
    # Check if there's at least one subdirectory inside
    try:
        subdirs = [item for item in ip_folder.iterdir() if item.is_dir()]
        return len(subdirs) > 0
    except Exception:
        return False

# async def run_systemctl_command(command: str):
#     """
#     Runs a systemctl command (start/stop) asynchronously with sudo password.
#     """
#     try:
#         print("inside service command")
#         # Create process with sudo -S (read password from stdin)
#         proc = await asyncio.create_subprocess_exec(
#             "sudo","-S", "systemctl", command, SERVICE_TIMER,
#             stdin=asyncio.subprocess.PIPE,
#             stdout=asyncio.subprocess.PIPE,
#             stderr=asyncio.subprocess.PIPE
#         )
#         print("executed service command")
        
#         # Send password to stdin
#         stdout, stderr = await proc.communicate(input=b'RmaAdmin@123\n')
#         print("password sent")
        
#         if proc.returncode != 0:
#             error_msg = f"Failed to {command} {SERVICE_TIMER}: {stderr.decode().strip()}"
#             print(f"[Systemctl] {error_msg}")
#             return {"success": False, "error": error_msg}
        
#         print(f"[Systemctl] Successfully {command}ed {SERVICE_TIMER}")
#         return {"success": True, "output": stdout.decode().strip()}
        
#     except Exception as e:
#         print(f"[Systemctl] Exception: {e}")
#         return {"success": False, "error": str(e)}


async def run_systemctl_command(command: str):
    """
    Runs a systemctl command (start/stop) asynchronously with sudo password.
    """
    try:
        print(f"[Systemctl] Attempting to {command} {SERVICE_TIMER}")
        
        proc = await asyncio.create_subprocess_exec(
            "sudo", "-S", "systemctl", command, SERVICE_TIMER,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        # Write password and close stdin immediately
        proc.stdin.write(b'RmaAdmin@123\n')
        await proc.stdin.drain()
        proc.stdin.close()
        
        # Wait for completion
        stdout, stderr = await proc.communicate()
        
        stdout_text = stdout.decode().strip()
        stderr_text = stderr.decode().strip()
        
        print(f"[Systemctl] Return code: {proc.returncode}")
        print(f"[Systemctl] Stdout: {stdout_text}")
        print(f"[Systemctl] Stderr (raw): {stderr_text}")
        
        # Check if actual error (ignore sudo password prompt in stderr)
        if proc.returncode != 0:
            # Filter out just the password prompt line
            error_lines = [line for line in stderr_text.split('\n') 
                          if line and '[sudo] password' not in line.lower()]
            
            if error_lines:
                error_msg = '\n'.join(error_lines)
                print(f"[Systemctl] Error: {error_msg}")
                return {"success": False, "error": error_msg}
            else:
                # Return code was non-zero but no real error message
                # This might happen if service was already stopped/started
                print(f"[Systemctl] Non-zero return code but no actual error message")
                return {"success": False, "error": f"Command returned code {proc.returncode}"}
        
        print(f"[Systemctl] Successfully {command}ed {SERVICE_TIMER}")
        return {"success": True, "output": stdout_text}
        
    except Exception as e:
        print(f"[Systemctl] Exception: {e}")
        return {"success": False, "error": str(e)}






@app.route('/api/clear-router-logs', methods=['POST'])
def clear_router_logs():
    """
    Clears router_logs on all Pis and returns status for each.
    
    POST /api/clear-router-logs
    
    Returns:
        JSON with Pi IP/label and their clearing status
    """
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    BASE_DIR = SCRIPT_DIR
    PIS_JSON = os.path.join(SCRIPT_DIR, "hot_transfer", "pis.json")
    TARGET_FILE = os.path.join(SCRIPT_DIR, "target_pi.txt")
    # Use absolute paths

    SCRIPT_PATH = os.path.join(SCRIPT_DIR, "reset_clear.sh")
    
    # --- Load mapping (IP → RMA key) ---
    ip_to_key = {}
    try:
        with open(TARGET_FILE, "r") as f:
            for line in f:
                line = line.strip()
                if ":" in line:
                    ip, key = line.split(":", 1)
                    ip_to_key[ip.strip()] = key.strip()
        print(f"[Clear Logs] Loaded ip_to_key mapping: {ip_to_key}")
    except Exception as e:
        return jsonify({"error": f"Failed to read target file: {e}"}), 500
    
    try:
        # Run shell script
        result = subprocess.run(
            ["bash", SCRIPT_PATH],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=BASE_DIR
        )
        
        stdout = result.stdout.strip()
        stderr = result.stderr.strip()
        
        print("[Clear Logs] Raw STDOUT:", repr(stdout))
        print("[Clear Logs] Raw STDERR:", repr(stderr))
        
        # Parse results
        mapped = {}
        success_count = 0
        failed_count = 0
        unreachable_count = 0
        
        in_results_section = False
        for line in stdout.split('\n'):
            line = line.strip()
            
            if line == "Results:" or line == "----------------------------------------":
                in_results_section = True
                continue
            
            if line.startswith("===") or line.startswith("Cleanup Summary"):
                break
            
            if in_results_section and (line.startswith("✓") or line.startswith("✗")):
                ip_match = re.search(r'\(([0-9.]+)\)', line)
                if ip_match:
                    ip = ip_match.group(1)
                    
                    if "Successfully cleared" in line:
                        status = "cleared"
                        success_count += 1
                    elif "Unreachable" in line:
                        status = "unreachable"
                        unreachable_count += 1
                    else:
                        status = "failed"
                        failed_count += 1
                    
                    mapped_key = ip_to_key.get(ip, ip)
                    mapped[mapped_key] = status
                    print(f"[Clear Logs] {ip} -> {mapped_key} = {status}")
        
        # Fallback if parsing failed
        if not mapped:
            print("[Clear Logs] Fallback: using exit code")
            if result.returncode == 0:
                for ip, key in ip_to_key.items():
                    mapped[key] = "cleared"
                    success_count += 1
            else:
                for ip, key in ip_to_key.items():
                    mapped[key] = "unknown"
                    failed_count += 1
        
        print(f"[Clear Logs] Result: {mapped}")
        
        return jsonify({
            "success": result.returncode == 0,
            "data": mapped,
            "summary": {
                "total": len(mapped),
                "cleared": success_count,
                "failed": failed_count,
                "unreachable": unreachable_count
            }
        }), 200
        
    except subprocess.TimeoutExpired:
        return jsonify({"error": "Clear logs script timed out"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

def check_usb_status():
    """Read current USB status from the result file"""
    import json
    import os
    
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    TARGET_FILE = os.path.join(SCRIPT_DIR, "target_pi.txt")
    RESULT_FILE = os.path.join(SCRIPT_DIR, "usb_check_result.json")
    
    # Load IP to RMA mapping
    ip_to_key = {}
    try:
        with open(TARGET_FILE, "r") as f:
            for line in f:
                line = line.strip()
                if ":" in line:
                    ip, key = line.split(":", 1)
                    ip_to_key[ip.strip()] = key.strip()
    except Exception as e:
        return {"success": False, "error": f"Failed to read target file: {e}"}
    
    # Read current status from result file
    try:
        if not os.path.exists(RESULT_FILE):
            return {"success": False, "error": "USB check result file not found"}
            
        with open(RESULT_FILE, "r") as f:
            data = json.load(f)
        
        # Map IPs to RMA keys
        mapped = {}
        for ip, status in data.items():
            mapped_key = ip_to_key.get(ip, ip)
            mapped[mapped_key] = status
        
        return {"success": True, "data": mapped}
        
    except Exception as e:
        return {"success": False, "error": str(e)}

def start_usb_check_script():
    """Start the USB check script in background"""
    import subprocess
    import os
    
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    SCRIPT_PATH = os.path.join(SCRIPT_DIR, "check_usb_connected.sh")
    
    try:
        # Start script in background
        process = subprocess.Popen(
            ["bash", "-u", SCRIPT_PATH],
            cwd=SCRIPT_DIR,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        return {"success": True, "process": process}
    except Exception as e:
        return {"success": False, "error": str(e)}






def start_ready_logging_check_script():
    """Start the ready-for-logging check script in background"""
    import subprocess
    import os
    
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    SCRIPT_PATH = os.path.join(SCRIPT_DIR, "get_ready_log.sh")
    
    try:
        # Start script in background, detached
        subprocess.Popen(
            ["bash", SCRIPT_PATH],
            cwd=SCRIPT_DIR,
            stdout=subprocess.DEVNULL,  # Discard output
            stderr=subprocess.DEVNULL,  # Discard errors
            start_new_session=True      # Fully detach from parent
        )
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

def check_ready_logging_status():
    """Check the current ready-for-logging status by running the script"""
    import subprocess
    import json
    import os
    
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    SCRIPT_PATH = os.path.join(SCRIPT_DIR, "get_ready_log.sh")
    
    try:
        # Run the script and get output
        result = subprocess.run(
            ["bash", SCRIPT_PATH],
            cwd=SCRIPT_DIR,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        # Parse JSON from entire stdout (handles multi-line JSON)
        try:
            data = json.loads(result.stdout)
            return {"success": True, "data": data}
        except json.JSONDecodeError:
            # Fallback: try to find JSON in output lines
            output_lines = result.stdout.strip().split('\n')
            for line in output_lines:
                if line.strip().startswith('{'):
                    try:
                        data = json.loads(line.strip())
                        return {"success": True, "data": data}
                    except json.JSONDecodeError:
                        continue
            return {"success": False, "error": "No valid JSON output found"}
            
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Script timeout"}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.websocket("/ws/live")
async def live_status_ws(websocket: WebSocket):
    await websocket.accept()
    print("[WS] Client connected for live status stream")
    
    try:
        await websocket.send_json({
            "type": "welcome",
            "message": "Connected to live status stream"
        })

        # Load IP to RMA mapping
        await websocket.send_json({"type": "status", "message": "Loading IP to RMA mapping..."})
        ip_to_rma = load_ip_to_rma_mapping()

        if not ip_to_rma:
            await websocket.send_json({"type": "error", "message": "Failed to load IP to RMA mapping"})
            await websocket.close()
            return
        
        await websocket.send_json({
            "type": "mapping_loaded",
            "count": len(ip_to_rma),
            "rma_drops": list(ip_to_rma.values())
        })

        # Clear target folder
        await websocket.send_json({"type": "status", "message": "Clearing target folder..."})
        try:
            if TARGET_FOLDER.exists():
                for item in TARGET_FOLDER.iterdir():
                    if item.is_dir():
                        import shutil
                        shutil.rmtree(item)
                    else:
                        item.unlink()
            else:
                TARGET_FOLDER.mkdir(parents=True, exist_ok=True)

            await websocket.send_json({"type": "folder_cleared", "message": "Target folder cleaned successfully"})
        except Exception as e:
            await websocket.send_json({"type": "error", "message": f"Failed to clear target folder: {str(e)}"})
            await websocket.close()
            return

        # Initialize executor for periodic checks
        loop = asyncio.get_running_loop()
        from concurrent.futures import ThreadPoolExecutor
        executor = ThreadPoolExecutor(max_workers=1)

        # Restart the service
        await websocket.send_json({"type": "status", "message": f"Restarting {SERVICE_TIMER}..."})
        restart_result = await run_systemctl_command("restart")

        if not restart_result.get("success"):
            await websocket.send_json({
                "type": "error",
                "message": f"Failed to restart service: {restart_result.get('error')}"
            })
            await websocket.close()
            return

        await websocket.send_json({"type": "service_started", "message": "Service restarted successfully"})

        # Initialize tracking
        # Initialize tracking
        start_time = time.time()
        MONITOR_DURATION = 300 # 5 minutes
        CHECK_INTERVAL = 5  # Check every 5 seconds

        detected_log_folders: Set[str] = set()
        ready_logging_status_cache = {}
        all_ready_for_logging = False

        TARGET_FOLDER.mkdir(parents=True, exist_ok=True)

        await websocket.send_json({"type": "status", "message": "Monitoring ready-for-logging status and log transfers..."})

        last_check_time = 0

        # Main monitoring loop
        while True:
            current_time = time.time()
            elapsed = current_time - start_time
            remaining = MONITOR_DURATION - elapsed
            
            # Check if time limit reached
            if elapsed >= MONITOR_DURATION:
                await websocket.send_json({"type": "debug", "message": "DEBUG: 5 minute duration completed"})
                break
            
            # Every 5 seconds: check ready-for-logging status and log folders
            if current_time - last_check_time >= CHECK_INTERVAL:
                last_check_time = current_time
                
                # Always check ready-for-logging status to keep cache updated
                ready_status_result = await loop.run_in_executor(executor, check_ready_logging_status)
                
                if ready_status_result.get("success"):
                    ready_data = ready_status_result.get("data", {})
                    
                    # Update cache with new data
                    for ip, status in ready_data.items():
                        ready_logging_status_cache[ip] = status
                    
                    # Check if all reachable devices are ready for logging
                    reachable_ready = {k: v for k, v in ready_logging_status_cache.items() if v != "unreachable"}
                    if reachable_ready and all(status == "true" for status in reachable_ready.values()):
                        if not all_ready_for_logging:
                            all_ready_for_logging = True
                            await websocket.send_json({
                                "type": "debug",
                                "message": "DEBUG: All devices ready for logging"
                            })
                else:
                    # If check failed, use cached data
                    await websocket.send_json({
                        "type": "debug",
                        "message": f"DEBUG: Ready-for-logging check failed, using cached data"
                    })
                # Check for log folders
                for ip_address, rma_drop in ip_to_rma.items():
                    if ip_address not in detected_log_folders:
                        if check_folder_exists(ip_address):
                            detected_log_folders.add(ip_address)
                            await websocket.send_json({
                                "type": "debug",
                                "message": f"DEBUG: Log folder detected for {rma_drop} ({ip_address})"
                            })
                
                # Build combined status
                combined_status = {}
                for ip_address, rma_drop in ip_to_rma.items():
                    ready_for_logging = ready_logging_status_cache.get(ip_address, "false") == "true"
                    log_transferred = ip_address in detected_log_folders
                    
                    combined_status[rma_drop] = {
                        "ready_for_logging": ready_for_logging,
                        "log_transferred": log_transferred,
                        "ip": ip_address
                    }
                
                # Send periodic status update
                await websocket.send_json({
                    "type": "periodic_update",
                    "status": combined_status,
                    "elapsed": int(elapsed),
                    "remaining": int(remaining),
                    "all_ready_for_logging": all_ready_for_logging,
                    "timestamp": current_time
                })
                
                # Check if everything is complete
                all_logs_transferred = len(detected_log_folders) == len(ip_to_rma)
                if all_ready_for_logging and all_logs_transferred:
                    await websocket.send_json({
                        "type": "debug",
                        "message": "DEBUG: All devices ready for logging and all logs transferred - completing early"
                    })
                    break
            
            await asyncio.sleep(0.1)  # Small sleep to prevent CPU overuse

        # Stop service
        await websocket.send_json({"type": "status", "message": "Stopping service..."})
        stop_result = await run_systemctl_command("stop")

        if stop_result.get("success"):
            await websocket.send_json({"type": "service_stopped", "message": f"Service {SERVICE_TIMER} stopped successfully"})

        # Build final report
        final_status = {}
        for ip_address, rma_drop in ip_to_rma.items():
            ready_for_logging = ready_logging_status_cache.get(ip_address, "false") == "true"
            log_transferred = ip_address in detected_log_folders
            
            final_status[rma_drop] = {
                "ready_for_logging": ready_for_logging,
                "log_transferred": log_transferred,
                "ip": ip_address,
                "complete": ready_for_logging and log_transferred
            }

        # Send final report
        total_duration = time.time() - start_time
        await websocket.send_json({
            "type": "final_report",
            "status": final_status,
            "total_devices": len(ip_to_rma),
            "ready_for_logging_count": sum(1 for s in final_status.values() if s["ready_for_logging"]),
            "logs_transferred_count": len(detected_log_folders),
            "all_complete": all_ready_for_logging and len(detected_log_folders) == len(ip_to_rma),
            "duration": int(total_duration),
            "timestamp": time.time()
        })

        # Send completion signal
        await websocket.send_json({
            "type": "completed",
            "message": "Process completed successfully",
            "timestamp": time.time()
        })

        print(f"[WS] Monitoring complete. Duration: {int(total_duration)}s")
        await asyncio.sleep(0.5)
        
    except WebSocketDisconnect:
        print("[WS] Client disconnected")
    except Exception as e:
        print(f"[WS] Error: {e}")
        try:
            await websocket.send_json({"type": "error", "message": f"Unexpected error: {str(e)}"})
        except:
            pass
    finally:
        try:
            await websocket.close()
        except:
            pass
        print("[WS] Connection closed")


@app.get("/status", response_model=StatusResponse)
# async def status(force_refresh: bool = Query(False)):
async def status(force_refresh: bool = True):
    """
    Ultra-fast status check using cached data from watchdog tasks.
    Set force_refresh=true to trigger live SSH checks (slower).
    """
    batch_id = _latest_batch_id()
    pis = _load_pis()
    
    # Load pre-populated caches from watchdog tasks
    done_cache = _load_json(DONE_CACHE_FILE, {})
    usb_cache = _load_json(USB_CACHE_FILE, {})
    
    results: Dict[str, PiStatus] = {}
    
    if not force_refresh:
        # FAST PATH: Use only cached data (no SSH calls)
        for mac, name in pis.items():
            ip = _cache_hit(mac)  # instant, no network call
            
            # Get cached status
            done = mac in done_cache
            log_id = done_cache[mac]["log_id"] if done else None
            usb_connected = mac in usb_cache
            
            results[mac] = PiStatus(
                ip=ip,
                done=done,
                log_id=log_id,
                name=name,
                usb_connected=usb_connected,
            )
    else:
        # SLOW PATH: Live SSH checks (original behavior)
        async def check_pi(mac: str, name: str) -> None:
            ip = _cache_hit(mac)
            if not ip:
                ip = await mac_to_ip(mac, refresh_if_missing=True)
            
            done, log_id = False, None
            if ip:
                try:
                    rc, out = await asyncio.wait_for(
                        _run_async(*_ssh_cmd(ip, f"ls -1 {REMOTE_DIR} || true"), timeout=3),
                        timeout=5
                    )
                    tokens = _parse_done_tokens(out.splitlines() if out else [])
                    if tokens:
                        done, log_id = True, tokens[-1]
                except asyncio.TimeoutError:
                    print(f"[{mac}]  SSH timeout ({ip})")
                except Exception as e:
                    print(f"[{mac}]  SSH check failed ({ip}): {e}")
            
            # Merge with cache data
            if mac in done_cache:
                done = True
                log_id = done_cache[mac]["log_id"]
            
            usb_connected = mac in usb_cache
            
            results[mac] = PiStatus(
                ip=ip,
                done=done,
                log_id=log_id,
                name=name,
                usb_connected=usb_connected,
            )
        
        semaphore = asyncio.Semaphore(10)
        
        async def limited_check(mac, name):
            async with semaphore:
                await check_pi(mac, name)
        
        tasks = [limited_check(mac, name) for mac, name in pis.items()]
        await asyncio.gather(*tasks)
    
    return StatusResponse(batchid=batch_id, pis=results)

# -----------------------------
# Copy remote folder reliably
# -----------------------------
async def _copy_remote(ip: str, remote_folder: str, local_dir: Path) -> bool:
    """
    Copies the *contents* of remote_folder into local_dir (no nested folder duplication).
    Retries 3 times on failure.
    """
    try:
        local_dir.mkdir(parents=True, exist_ok=True)

        # Fix permissions remotely (just in case)
        fix_cmd = (
            f'sshpass -p "{PI_PASS}" ssh -o StrictHostKeyChecking=no {PI_USER}@{ip} '
            f'"sudo chown -R {PI_USER}:{PI_USER} {remote_folder}"'
        )
        proc_fix = await asyncio.create_subprocess_shell(fix_cmd)
        await proc_fix.wait()

        # 🔥 Core fix: copy the *contents* (/*) not the folder itself
        scp_cmd = (
            f'sshpass -p "{PI_PASS}" scp -r -C '
            f'-o StrictHostKeyChecking=no -o ConnectTimeout=5 '
            f'{PI_USER}@{ip}:{remote_folder}/* {local_dir}/'
        )

        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            proc = await asyncio.create_subprocess_shell(
                scp_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=180)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                print(f"[{ip}] ⏱️ SCP timeout {attempt}/{max_attempts}")
                continue

            if proc.returncode == 0:
                print(f"[{ip}] ✅ Copied contents from {remote_folder} → {local_dir}")
                return True

            err = stderr.decode().strip() or stdout.decode().strip()
            print(f"[{ip}] ⚠️ SCP failed ({attempt}/{max_attempts}): {err}")
            await asyncio.sleep(2)

        return False

    except Exception as e:
        print(f"[{ip}] ❌ Error in _copy_remote: {e}")
        return False



# -----------------------------
# Stop background logging
# -----------------------------
async def _stop_background(batch_id, pis: Dict[str, str]):
    """
    Stop logging on all Pis, fetch logs concurrently, clean up tokens, restart Docker.
    """
    try:
        print(f"[_stop_background] 🚦 Batch {batch_id} stop initiated...")

        SEMAPHORE_LIMIT = 5
        semaphore = asyncio.Semaphore(SEMAPHORE_LIMIT)

        async def process_pi(mac, name):
            ip = _cache_hit(mac)
            if not ip:
                print(f"[{mac}] Pi '{name}' unreachable ⚠️")
                return

            print(f"[{mac}] 🔍 Checking router_logs at {ip}...")
            try:
                remote_files = await _list_remote(ip)  # returns all files including hidden
                # Detect .first_copy_done_* tokens
                done_tokens = [f.replace(".first_copy_done_", "") 
                               for f in remote_files if f.startswith(".first_copy_done_")]

                if not done_tokens:
                    print(f"[{mac}] No completed logs found.")
                    return

                for log_id in done_tokens:
                    print(f"[{mac}] 📦 Transferring log {log_id}...")
                    remote_folder = f"/home/pi/router_logs/{log_id}/."
                    local_dir = TARGET_DIR / log_id

                    success = await _copy_remote(ip, remote_folder, local_dir)
                    if success:
                        print(f"[{mac}] ✅ Log {log_id} transferred")
                        # Cleanup remote token
                        rm_cmd = (
                            f'sshpass -p "{PI_PASS}" ssh -o StrictHostKeyChecking=no {PI_USER}@{ip} '
                            f'"rm -f /home/pi/router_logs/.get_ready_logging_*"'
                        )
                        rm_proc = await asyncio.create_subprocess_shell(rm_cmd)
                        await rm_proc.wait()
                        print(f"[{mac}] ✅ Log {log_id} transferred")

                        # --- NEW CLEANUP ---
                        # Remove all files and folders inside router_logs
                        # clear_cmd = (
                        #     f'sshpass -p "{PI_PASS}" ssh -o StrictHostKeyChecking=no {PI_USER}@{ip} '
                        #     f'"rm -rf /home/pi/router_logs/*"'
                        # )
                        # clear_proc = await asyncio.create_subprocess_shell(clear_cmd)
                        # await clear_proc.wait()
                        # print(f"[{mac}] 🧹 Cleared all contents of /home/pi/router_logs/")
                                            
                                            


                    else:
                        print(f"[{mac}] ⚠️ Transfer failed for {log_id}")

            except Exception as e:
                print(f"[{mac}] ❌ Error during transfer: {e}")

        async def limited_process(mac, name):
            async with semaphore:
                await process_pi(mac, name)

        # Run all Pis concurrently
        tasks = [limited_process(mac, name) for mac, name in pis.items()]
        await asyncio.gather(*tasks)

        # Restart Docker at the end
        print("[STOP] 🔁 Restarting Docker service...")
        await _docker_up()

        print("[STOP] ✅ All Pi logs transferred and Docker restarted.")
        return True

    except Exception as e:
        print(f"[_stop_background] ❌ Error: {e}")
        return False




# ---------------------------
#  /stop endpoint (entry point)
# ---------------------------
@app.post("/stop")
async def stop():
    pis = _load_pis()
    if not pis:
        raise HTTPException(400, "No Pis in hot_transfer/pis.json")

    batch_id = _latest_batch_id()
    if not batch_id:
        raise HTTPException(400, "No active batch found")

    # Wait for the stop process to complete
    success = await _stop_background(batch_id, pis)

    if not success:
        raise HTTPException(500, "Failed to complete stop and transfer process")

    # Once all done (Docker restarted), return response
    return {
        "status": "stopped",
        "batch_id": batch_id,
        "message": "All Pis processed, logs transferred, Docker restarted."
    }


# async def _stop_background(batch_id, pis: Dict[str, str]):
#     """
#     Stop logging on all Pis, fetch logs concurrently, clean up tokens, restart Docker.
#     OPTIMIZED: Parallel log transfers per Pi + increased concurrency.
#     """
#     try:
#         print(f"[_stop_background] 🚦 Batch {batch_id} stop initiated...")

#         # Increase based on your network capacity
#         SEMAPHORE_LIMIT = 10  # Up from 5
#         semaphore = asyncio.Semaphore(SEMAPHORE_LIMIT)

#         async def process_pi(mac, name):
#             ip = _cache_hit(mac)
#             if not ip:
#                 print(f"[{mac}] Pi '{name}' unreachable ⚠️")
#                 return

#             print(f"[{mac}] 🔍 Checking router_logs at {ip}...")
#             try:
#                 remote_files = await _list_remote(ip)
#                 done_tokens = [f.replace(".first_copy_done_", "") 
#                                for f in remote_files if f.startswith(".first_copy_done_")]

#                 if not done_tokens:
#                     print(f"[{mac}] No completed logs found.")
#                     return

#                 # OPTIMIZATION: Transfer all logs for this Pi in parallel
#                 async def transfer_log(log_id):
#                     print(f"[{mac}] 📦 Transferring log {log_id}...")
#                     remote_folder = f"/home/pi/router_logs/{log_id}/."
#                     local_dir = TARGET_DIR / log_id

#                     success = await _copy_remote(ip, remote_folder, local_dir)
#                     if success:
#                         print(f"[{mac}] ✅ Log {log_id} transferred")
#                     else:
#                         print(f"[{mac}] ⚠️ Transfer failed for {log_id}")
#                     return success

#                 # Transfer all logs concurrently
#                 results = await asyncio.gather(*[transfer_log(log_id) for log_id in done_tokens])

#                 # Cleanup tokens once (single SSH call for all)
#                 if any(results):
#                     rm_cmd = (
#                         f'sshpass -p "{PI_PASS}" ssh -o StrictHostKeyChecking=no {PI_USER}@{ip} '
#                         f'"rm -f /home/pi/router_logs/.get_ready_logging_*"'
#                     )
#                     rm_proc = await asyncio.create_subprocess_shell(
#                         rm_cmd,
#                         stdout=asyncio.subprocess.DEVNULL,
#                         stderr=asyncio.subprocess.DEVNULL
#                     )
#                     await rm_proc.wait()
#                     print(f"[{mac}] 🧹 Cleaned up tokens")

#             except Exception as e:
#                 print(f"[{mac}] ❌ Error during transfer: {e}")

#         async def limited_process(mac, name):
#             async with semaphore:
#                 await process_pi(mac, name)

#         # Run all Pis concurrently
#         tasks = [limited_process(mac, name) for mac, name in pis.items()]
#         await asyncio.gather(*tasks)

#         # OPTIMIZATION: Don't wait for Docker restart (return faster)
#         print("[STOP] 🔁 Restarting Docker service (background)...")
#         asyncio.create_task(_docker_up())

#         print("[STOP] ✅ All Pi logs transferred, Docker restarting.")
#         return True

#     except Exception as e:
#         print(f"[_stop_background] ❌ Error: {e}")
#         return False


# @app.post("/stop")
# async def stop():
#     pis = _load_pis()
#     if not pis:
#         raise HTTPException(400, "No Pis in hot_transfer/pis.json")

#     batch_id = _latest_batch_id()
#     if not batch_id:
#         raise HTTPException(400, "No active batch found")

#     success = await _stop_background(batch_id, pis)

#     if not success:
#         raise HTTPException(500, "Failed to complete stop and transfer process")

#     return {
#         "status": "stopped",
#         "batch_id": batch_id,
#         "message": "All Pis processed, logs transferred, Docker restarting."
#     }




# FAST health by default; never forces scans unless fast=false
@app.get("/health", response_model=HealthResponse)
async def health(fast: bool = Query(True)):
    """
    Returns cached IP info if fast=True, otherwise triggers a refresh.
    """
    parts = COMPOSE_BIN.split()
    rc, out = await _run_async(*parts, "ps", cwd=COMPOSE_DIR, timeout=10)
    docker_status = "running" if rc == 0 and "Up" in (out or "") else "stopped"
# w
    pis = _load_pis()
    if fast:
        info = {mac: HealthPiStatus(ip=_cache_hit(mac), name=name) for mac, name in pis.items()}
    else:
        async def one(mac: str, name: str) -> Tuple[str, HealthPiStatus]:
            ip = await mac_to_ip(mac)  # may refresh ARP if fast=False
            return mac, HealthPiStatus(ip=ip, name=name)
        pairs = await asyncio.gather(*(one(m, n) for m, n in pis.items()))
        info = dict(pairs)

    return HealthResponse(
        batchid=_latest_batch_id(),
        api_port=API_PORT,
        docker_status=docker_status,
        pis=info
    )


# #!/usr/bin/env python3
# """
# Single Network Discovery API Endpoint - Add this to your manager.py file
# """

# from typing import Dict, List, Optional
# from fastapi import HTTPException, Query
# from pydantic import BaseModel

# # ===== Response Model =====
# class NetworkDiscoveryResponse(BaseModel):
#     status: str  # "success" or "partial" or "failed"
#     total_pis: int
#     found_count: int
#     missing_count: int
#     devices: List[Dict[str, Any]]  # [{"mac": "...", "name": "...", "ip": "...", "found": true}, ...]
#     saved_ips: List[str]
#     output_file: Optional[str]
#     scan_method: str
#     interfaces_scanned: List[str]
#     message: str


# # ===== Helper Functions =====

# async def _parse_arp_scan_output(output: str) -> Dict[str, str]:
#     """Parse arp-scan output to extract MAC -> IP mappings"""
#     mappings = {}
#     for line in output.splitlines():
#         parts = line.split()
#         if len(parts) >= 2 and re.match(r"^\d{1,3}(\.\d{1,3}){3}$", parts[0]):
#             ip = parts[0]
#             mac = parts[1].lower()
#             if re.match(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$", mac):
#                 mappings[mac] = ip
#     return mappings

# async def _parse_ip_neigh_output(output: str) -> Dict[str, str]:
#     """Parse 'ip neigh show' output"""
#     mappings = {}
#     for line in output.splitlines():
#         parts = line.split()
#         if "lladdr" in parts:
#             try:
#                 ip_idx = 0
#                 mac_idx = parts.index("lladdr") + 1
#                 ip = parts[ip_idx]
#                 mac = parts[mac_idx].lower()
#                 if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", ip) and \
#                    re.match(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$", mac):
#                     mappings[mac] = ip
#             except (ValueError, IndexError):
#                 pass
#     return mappings

# async def _parse_arp_n_output(output: str) -> Dict[str, str]:
#     """Parse 'arp -n' output"""
#     mappings = {}
#     for line in output.splitlines():
#         parts = line.split()
#         if len(parts) >= 3 and re.match(r"^\d{1,3}(\.\d{1,3}){3}$", parts[0]):
#             ip = parts[0]
#             mac = parts[2].lower()
#             if re.match(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$", mac):
#                 mappings[mac] = ip
#     return mappings

# async def _comprehensive_network_scan(interfaces: Optional[List[str]] = None) -> Dict[str, str]:
#     """
#     Comprehensive network scan using multiple methods
#     Returns MAC -> IP mappings
#     """
#     mac_to_ip = {}
    
#     if interfaces is None:
#         interfaces = _list_scan_ifaces()
    
#     print(f" Scanning {len(interfaces)} network interfaces...")
    
#     # Method 1: arp-scan per interface
#     for iface in interfaces:
#         try:
#             rc, output = await _run_async(
#                 "sudo", "arp-scan", "--interface", iface, "--localnet",
#                 timeout=SCAN_TIMEOUT
#             )
#             if rc == 0:
#                 mappings = await _parse_arp_scan_output(output)
#                 mac_to_ip.update(mappings)
#                 if mappings:
#                     print(f"   Found {len(mappings)} devices on {iface}")
#         except Exception as e:
#             print(f"   arp-scan failed on {iface}: {e}")
    
#     # Method 2: kernel ARP cache (ip neigh)
#     try:
#         rc, output = await _run_async("ip", "neigh", "show", timeout=5)
#         if rc == 0:
#             mappings = await _parse_ip_neigh_output(output)
#             mac_to_ip.update(mappings)
#             print(f"    Kernel ARP cache: {len(mappings)} devices")
#     except Exception as e:
#         print(f"    ip neigh failed: {e}")
    
#     # Method 3: legacy arp cache
#     try:
#         rc, output = await _run_async("arp", "-n", timeout=5)
#         if rc == 0:
#             mappings = await _parse_arp_n_output(output)
#             mac_to_ip.update(mappings)
#     except Exception:
#         pass
    
#     print(f" Total unique devices found: {len(mac_to_ip)}")
#     return mac_to_ip


# ===== Single API Endpoint =====

# @app.post("/network/discover", response_model=NetworkDiscoveryResponse)
# async def discover_and_save_network(
#     save_to_file: bool = Query(True, description="Save discovered IPs to target_pi.txt"),
#     interfaces: Optional[List[str]] = Query(None, description="Specific interfaces to scan (optional)")
# ):
#     """
#      **Single endpoint for complete network discovery**
    
#     This endpoint:
#     1. Scans the network for all Raspberry Pis defined in pis.json
#     2. Returns detailed status of each Pi (found/not found)
#     3. Optionally saves discovered IPs to target_pi.txt
#     4. Uses multiple scanning methods for reliability
    
#     **Parameters:**
#     - `save_to_file`: If true, saves IPs to target_pi.txt (default: true)
#     - `interfaces`: Optional list of specific interfaces to scan (e.g., ?interfaces=enp170s0&interfaces=wlo1)
    
#     **Returns:**
#     - Complete status of all Pis with IPs
#     - List of saved IPs (if save_to_file=true)
#     - Scan statistics and diagnostics
    
#     **Example:**
#     ```bash
#     # Scan and save (default behavior)
#     curl -X POST "http://localhost:8055/network/discover"
    
#     # Scan only (no file save)
#     curl -X POST "http://localhost:8055/network/discover?save_to_file=false"
    
#     # Scan specific interfaces
#     curl -X POST "http://localhost:8055/network/discover?interfaces=enp170s0&interfaces=wlo1"
#     ```
#     """
    
#     # Load Pi configuration
#     pis = _load_pis()
#     if not pis:
#         raise HTTPException(400, "No Pis configured in pis.json")
    
#     print(f"\n{'='*70}")
#     print(f" Network Discovery Started")
#     print(f"{'='*70}")
#     print(f"Total Pis configured: {len(pis)}")
    
#     # Perform comprehensive network scan
#     mac_to_ip = await _comprehensive_network_scan(interfaces)
    
#     # Build device list with detailed status
#     devices = []
#     found_ips = []
#     found_count = 0
    
#     print(f"\n{'='*70}")
#     print(f"{'Status':<8} {'Name':<25} {'MAC Address':<20} {'IP Address':<15}")
#     print(f"{'='*70}")
    
#     for mac, name in pis.items():
#         mac_lower = mac.lower()
#         ip = mac_to_ip.get(mac_lower)
        
#         if ip:
#             found_count += 1
#             found_ips.append(ip)
#             status_str = "FOUND"
#             found = True
#         else:
#             status_str = "MISS"
#             found = False
        
#         print(f"{status_str:<8} {name:<25} {mac:<20} {ip or 'N/A':<15}")
        
#         devices.append({
#             "mac": mac,
#             "name": name,
#             "ip": ip,
#             "found": found
#         })
    
#     print(f"{'='*70}")
    
#     missing_count = len(pis) - found_count
    
#     # Determine overall status
#     if found_count == 0:
#         status = "failed"
#         message = "No Pis found on network"
#     elif found_count == len(pis):
#         status = "success"
#         message = f"All {found_count} Pis discovered successfully"
#     else:
#         status = "partial"
#         message = f"Found {found_count}/{len(pis)} Pis, {missing_count} missing"
    
#     print(f"\nSummary: {message}")
    
#     # Save to file if requested
#     output_file = None
#     if save_to_file and found_ips:
#         try:
#             output_path = Path("/home/cvgai/Desktop/Project/RMA-TEST-REPORT-AUTOMATION/target_pi.txt")
#             output_path.parent.mkdir(parents=True, exist_ok=True)
            
#             with open(output_path, 'w') as f:
#                 for ip in found_ips:
#                     f.write(f"{ip}\n")
            
#             output_file = str(output_path)
#             print(f"Saved {len(found_ips)} IPs to: {output_file}")
#             print(f"   IPs: {', '.join(found_ips)}")
#         except Exception as e:
#             print(f" Failed to save IPs to file: {e}")
    
#     # Provide troubleshooting tips if Pis are missing
#     if missing_count > 0:
#         print(f"\n Tips for {missing_count} missing Pi(s):")
#         print("   • Ensure they're powered on and connected to network")
#         print("   • Check if they're on the same subnet")
#         print("   • Wait 30 seconds and try again")
#         print("   • Verify MAC addresses in pis.json")
#         print("   • Try: sudo arp-scan --localnet")
    
#     print(f"{'='*70}\n")
    
#     scan_ifaces = interfaces if interfaces else _list_scan_ifaces()
    
#     return NetworkDiscoveryResponse(
#         status=status,
#         total_pis=len(pis),
#         found_count=found_count,
#         missing_count=missing_count,
#         devices=devices,
#         saved_ips=found_ips if save_to_file else [],
#         output_file=output_file,
#         scan_method="arp-scan + ip neigh + arp cache",
#         interfaces_scanned=scan_ifaces,
#         message=message
#     )