import os
import zipfile
import subprocess
import json
import sys
from fastapi import FastAPI, Request
# from fastapi.middleware.cors import CORSMiddleware
# from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import sqlite3
import getpass
from pathlib import Path
from routes import views
from fastapi.responses import JSONResponse
from fastapi import HTTPException
import re
import sqlite3
from datetime import datetime
import shutil
import os
from usb.usb_ws import usb_bits_state, usb_monitor_loop, router as usb_router
from usb.state_cache import load_usb_state
import asyncio
from contextlib import asynccontextmanager
from workflow_engine import router as workflow_router
# add imports (top of file)
from starlette.middleware.sessions import SessionMiddleware
from routes.auth import router as auth_router, ensure_user_table
# from fastapi.responses import RedirectResponse
from fastapi import Depends
from utils.auth_guard import login_required, role_required
from routes.auth import _issue_csrf,_valid_csrf
from fastapi import UploadFile, File, Form, Query
from fastapi.responses import Response
from routes.history import (
    router as history_router,
    ensure_pdf_table,
    set_db_path as history_set_db_path,
    set_local_reports_dir as history_set_local_reports_dir,
)
# from routes.docker_admin import router as docker_admin_router
from contextlib import asynccontextmanager, suppress
from routes.usb_cleanup import (
    router as usb_cleanup_router,
    set_usb_root_dir as usb_set_usb_root_dir,
    set_local_reports_dir as usb_set_local_reports_dir,
)
from ws_live_status import router as live_router

from typing import Dict, List, Optional, Tuple
from pydantic import BaseModel

# Add these imports at the top of log_server.py if not already present
from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel
from fastapi import HTTPException
import time
import re



def get_target_path():
    """Automatically detect the correct Target path based on environment"""
    if os.getenv("RUNNING_IN_DOCKER") == "1":
        return "/app/Target"
    else:
        project_root = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(project_root, "Target")


@asynccontextmanager
async def lifespan(app: FastAPI):
    clean_local_json()
    init_logs_table_if_missing(db_path)
    ensure_user_table()
    ensure_pdf_table(db_path)

    # configure history + usb cleanup modules
    history_set_db_path(db_path)
    history_set_local_reports_dir(LOCAL_REPORTS_DIR)
    usb_set_local_reports_dir(LOCAL_REPORTS_DIR)
    usb_set_usb_root_dir(USB_ROOT_DIR)

    process_all_device_folders()
    scan_all_file_statuses()


    usb_bits_state["bits"] = load_usb_state()
    usb_task = asyncio.create_task(usb_monitor_loop())
    try:
        yield
    finally:
        usb_task.cancel()
        with suppress(asyncio.CancelledError):
            await usb_task



app = FastAPI(lifespan=lifespan)

# --- Smart Session Cookie Setup ---
RUNNING_IN_DOCKER = bool(os.environ.get("RUNNING_IN_DOCKER"))

if RUNNING_IN_DOCKER:
    # 🐳 Docker / reverse-proxy / HTTPS scenario
    same_site = "none"
    https_only = True
    print("🔒 Running in Docker: using SameSite=None, Secure cookies enabled.")
else:
    # 💻 Local dev / direct FastAPI testing
    same_site = "lax"
    https_only = False
    print("🧩 Running locally: using SameSite=Lax, non-secure cookies.")

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET", "dev-secret-change-me"),
    max_age=60 * 60 * 24,  # 24 hours
    same_site=same_site,
    https_only=https_only,
)

from fastapi.middleware.cors import CORSMiddleware
import socket

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip

local_ip = get_local_ip()

# ✅ Configure CORS dynamically
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8055",
        "http://127.0.0.1:8055",
        f"http://{local_ip}:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# app.include_router(docker_admin_router)

app.include_router(auth_router)

app.include_router(history_router)

app.include_router(workflow_router)

app.include_router(live_router)

app.include_router(usb_router)

app.include_router(usb_cleanup_router)


BASE_DIR = Path(__file__).parent
SCRIPT_DIR = os.path.abspath(BASE_DIR)
USER = os.getenv("DOCKER_USER", getpass.getuser())

# Directories
# USB_BASE_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "log_trigger"))
# USB_BASE_DIR = f"/media/{USER}/USB DRIVE"
# USB_ROOT_DIR = f"/media/{USER}"

# USB_ROOT_DIR = str(Path.home() / "Desktop/Project/RMA-TEST-REPORT-AUTOMATION/Target")

if os.environ.get("RUNNING_IN_DOCKER"):
    USB_ROOT_DIR = "/app/Target"
else:
    # USB_ROOT_DIR = str(Path.home() / "Desktop/Project/RMA-TEST-REPORT-AUTOMATION/Target")
    USB_ROOT_DIR = str(BASE_DIR / "Target") 
    # USB_ROOT_DIR = "/app/Target"



LOCAL_REPORTS_DIR = os.path.join(SCRIPT_DIR, "local_json")
os.makedirs(LOCAL_REPORTS_DIR, exist_ok=True)

# templates = Jinja2Templates(directory=BASE_DIR / "templates")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

app.include_router(views.router)

def clean_local_json():
    if os.path.exists(LOCAL_REPORTS_DIR):
        print("🧹 Cleaning up local_json/ before starting server...")
        for filename in os.listdir(LOCAL_REPORTS_DIR):
            file_path = os.path.join(LOCAL_REPORTS_DIR, filename)
            try:
                if os.path.isfile(file_path) or os.path.islink(file_path):
                    os.unlink(file_path)
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)
            except Exception as e:
                print(f"⚠️ Failed to delete {file_path}: {e}")
        print("✅ local_json/ cleaned.")
    else:
        os.makedirs(LOCAL_REPORTS_DIR)
        print("📁 local_json/ created.")

# def get_usb_mount_points():
#     """
#     Returns a list of all mounted USB drives under /media/{USER}/
#     """
#     return [
#         os.path.join(USB_ROOT_DIR, d)
#         for d in os.listdir(USB_ROOT_DIR)
#         if os.path.isdir(os.path.join(USB_ROOT_DIR, d))
#     ]

def get_usb_mount_points():
    """
    For centralized Target folder, treat it as a single USB root.
    """
    return [USB_ROOT_DIR]


def _find_usb_zip_dir(zip_id: str) -> str | None:
    """Find the original USB folder that holds raw TXT files for this zip_id."""
    for mount in get_usb_mount_points():
        candidate = os.path.join(mount, zip_id)
        if os.path.isdir(candidate):
            return candidate
    return None

def _product_from_sysinfo_txt(zip_id: str) -> str | None:
    """
    Parse ont_type_string from <usb_mount>/<zip_id>/sysinfo.txt, e.g.
      ont_type_string : GS4227E
    """
    folder = _find_usb_zip_dir(zip_id)
    if not folder:
        return None
    p = os.path.join(folder, "sysinfo.txt")
    if not os.path.exists(p):
        return None
    try:
        with open(p, "r", errors="ignore") as f:
            txt = f.read()
        m = re.search(r"(?mi)^\s*ont_type_string\s*:\s*([^\s\r\n]+)", txt)
        if m:
            return m.group(1).strip()
    except Exception as e:
        print(f"⚠️ Failed to parse ont_type_string for {zip_id}: {e}")
    return None

def _product_from_local_json(zip_id: str) -> str | None:
    """Fallback: read product-like fields from local_json summaries."""
    base = os.path.join(LOCAL_REPORTS_DIR, zip_id)
    for name in ("sysinfo_summary.json", "system_summary.json", "device_combined_summary.json"):
        try:
            with open(os.path.join(base, name), "r") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for key in ("ont_type_string", "Product Type", "Device Model", "model"):
                    val = data.get(key)
                    if isinstance(val, str) and val.strip():
                        return val.strip()
        except Exception:
            pass
    return None

def get_product_label(zip_id: str) -> str:
    """Prefer sysinfo.txt → fallback to local_json → '—'."""
    p = _product_from_sysinfo_txt(zip_id)
    if p:
        return p
    p = _product_from_local_json(zip_id)
    return p if p else "—"




def is_valid_zip_folder(name):
    return re.fullmatch(r"\d{12}", name.strip()) is not None

# def process_all_device_folders():
#     usb_mounts = get_usb_mount_points()
#     print("📦 Found USB drives:", usb_mounts)

#     for usb_path in usb_mounts:
#         print(f"🔍 Scanning USB dir: {usb_path}")

#         for item in os.listdir(usb_path):
#             full_path = os.path.join(usb_path, item)

#             if not os.path.isdir(full_path):
#                 continue

#             folder_name = item.strip()

#             if not is_valid_zip_folder(folder_name):
#                 print(f"⛔ Skipping non-matching folder: {folder_name}")
#                 continue

#             zip_id = folder_name
#             input_folder = full_path
#             output_folder = os.path.join(LOCAL_REPORTS_DIR, zip_id)
#             os.makedirs(output_folder, exist_ok=True)

#             print(f"✅ Processing folder: {zip_id}")
#             process_zip_folder(zip_id, input_folder, output_folder)
def process_all_device_folders():
    usb_mounts = get_usb_mount_points()
    print("📦 Scanning USB drives:", usb_mounts)

    for usb_path in usb_mounts:
        for level1 in os.listdir(usb_path):
            folder_lv1 = os.path.join(usb_path, level1)
            if not os.path.isdir(folder_lv1):
                continue

            # now scan inside this folder
            for level2 in os.listdir(folder_lv1):
                folder_lv2 = os.path.join(folder_lv1, level2)

                if os.path.isdir(folder_lv2) and is_valid_zip_folder(level2):
                    zip_id = level2
                    print(f"📁 Processing report folder: {zip_id}")
                    
                    input_folder = folder_lv2
                    output_folder = os.path.join(LOCAL_REPORTS_DIR, zip_id)
                    os.makedirs(output_folder, exist_ok=True)

                    process_zip_folder(zip_id, input_folder, output_folder)




db_path = os.path.join(BASE_DIR, "utils", "logs.db")

def init_logs_table_if_missing(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zip_id TEXT,
            device_model TEXT,
            timestamp TEXT,
            status TEXT
        )
    """)
    conn.commit()
    conn.close()
    print("✅ logs table initialized (if not already)")

def ensure_report_pdf_table(db_path):
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS report_pdfs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zip_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            created_at_utc TEXT NOT NULL,
            client_ts TEXT,
            pdf BLOB NOT NULL
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_report_pdfs_zip ON report_pdfs(zip_id)")
    con.commit()
    con.close()
    print("✅ report_pdfs table ready")


def extract_fsan_serial(zip_id):
    try:
        sysinfo_path = f"local_json/{zip_id}/sysinfo_summary.json"
        if os.path.exists(sysinfo_path):
            with open(sysinfo_path, "r") as f:
                data = json.load(f)
                return data.get("FSAN S/N", "—")
    except Exception as e:
        print(f"❌ Error reading FSAN S/N for {zip_id}: {e}")
    return "—"


def process_zip_folder(zip_id, input_folder, output_folder):
    def run(script):
        if script == "insert_sysinfo_to_db.py":
            sysinfo_json = os.path.join(output_folder, "sysinfo_summary.json")
            if os.path.exists(sysinfo_json):
                subprocess.run([sys.executable, os.path.join(SCRIPT_DIR, script), input_folder, output_folder, zip_id])
            else:
                print(f"⚠ Skipped insert_sysinfo_to_db.py — sysinfo_summary.json missing for {zip_id}")
        else:
            subprocess.run([sys.executable, os.path.join(SCRIPT_DIR, script), input_folder, output_folder])

    scripts = [
        "mem_process.py",
        "net_process.py",
        "product_type.py",
        "extract_sysinfo_fields.py",
        "interface_mac_parser.py",
        "extract_interfaces.py",
        "chip_status_parser.py",
        "extract_device_info.py",
        "generate_cert_flag.py",
        "insert_sysinfo_to_db.py"
    ]

    for script in scripts:
        run(script)



# @app.on_event("startup")
# async def startup_event():
#     init_logs_table_if_missing(db_path)
#     process_all_device_folders()
#     asyncio.create_task(usb_monitor_loop())
#     asyncio.create_task(load_usb_state())






@app.get("/reports", dependencies=[Depends(login_required)])
def list_reports(request: Request):
    if not request.session.get("user_id"):
        return JSONResponse({"ok": False, "error": "Not authenticated"}, status_code=401)
    report_ids = [d for d in os.listdir(LOCAL_REPORTS_DIR) if os.path.isdir(os.path.join(LOCAL_REPORTS_DIR, d))]
    return JSONResponse({"ok": True, "reports": report_ids})




@app.get("/report/{zip_id}", dependencies=[Depends(login_required)])
def view_report(zip_id: str, request: Request):
    if not request.session.get("user_id"):
        return JSONResponse({"ok": False, "error": "Not authenticated"}, status_code=401)
    folder = os.path.join(LOCAL_REPORTS_DIR, zip_id)
    def load_json(name):
        try:
            with open(os.path.join(folder, name)) as f:
                return json.load(f)
        except:
            return {} if name.endswith(".json") else []

    sysinfo = load_json("sysinfo_summary.json")
    nets = load_json("nets_summary.json")
    mem = load_json("system_summary.json")
    macs = load_json("interfaces_mac.json")
    interfaces = load_json("network_interfaces.json")
    chip = load_json("chip_status.json")
    devsum = load_json("device_combined_summary.json")
    cert_flag = load_json("certificate_flag.json").get("display_certificate", False)

    eth_list = nets.get("interfaces", {}).get("eth", [])
    wan_status = "eth5" in eth_list
    lan_status = all(f"eth{i}" in eth_list for i in range(5))

    #  Add file_status check from original TXT files
    raw_txt_files = ["confcheck.txt", "sysconf.txt", "sysinfo.txt", "sysstatus.txt"]
    file_status = {}
    # extracted_txt_folder = os.path.join(USB_BASE_DIR, zip_id)
    
    extracted_txt_folder = None
    for mount in get_usb_mount_points():
        candidate = os.path.join(mount, zip_id)
        if os.path.isdir(candidate):
            extracted_txt_folder = candidate
            break

    print("📊 All folders processed. Available reports:")
    print(os.listdir(LOCAL_REPORTS_DIR))


    # for fname in raw_txt_files:
    #     file_status[fname] = os.path.exists(os.path.join(extracted_txt_folder, fname))

    for fname in raw_txt_files:
        file_status[fname] = (
            os.path.exists(os.path.join(extracted_txt_folder, fname)) if extracted_txt_folder else False
        )

    csrf = _issue_csrf(request)

    return JSONResponse({
        "ok": True,
        "csrf": csrf,
        "zip_id": zip_id,        
        "sysinfo": sysinfo,
        "memory_info": mem,
        "ubi_info": {},
        "network_status": {
            "computer": "Secure",
            "network": {"status": ""},
            "internet": "Online",
            "interfaces": interfaces.get("interfaces", {})
        },
        "system_summary": mem,
        "nets_summary": nets,
        "interface_mac": macs,
        "network_interfaces": interfaces,
        "chip_status": chip,
        "chip_network_status": {"wan": wan_status, "lan": lan_status},
        "device_summary": devsum,
        "certificate_flag": cert_flag,
        "file_status": file_status 
    })


@app.get("/report/{zip_id}/sysinfo_summary")
def get_sysinfo_summary(zip_id: str):
    """
    Return the parsed sysinfo_summary.json for a given zip_id.
    Also prints it to console for debugging.
    """
    base_dir = os.path.join(LOCAL_REPORTS_DIR, zip_id)
    file_path = os.path.join(base_dir, "sysinfo_summary.json")

    if not os.path.exists(file_path):
        print(f"❌ sysinfo_summary.json not found for {zip_id} at {file_path}")
        return JSONResponse(
            {"ok": False, "error": f"sysinfo_summary.json not found for {zip_id}"},
            status_code=404,
        )

    try:
        with open(file_path, "r") as f:
            data = json.load(f)
        print(f"✅ sysinfo_summary for {zip_id}:")
        print(json.dumps(data, indent=2))
        return JSONResponse({"ok": True, "zip_id": zip_id, **data})
    except Exception as e:
        print(f"❌ Error reading sysinfo_summary for {zip_id}: {e}")
        return JSONResponse(
            {"ok": False, "error": f"Failed to read sysinfo_summary.json: {e}"},
            status_code=500,
        )




# @app.get("/report/{ip_address}/memory-summary", response_class=JSONResponse)
# def memory_summary(ip_address: str):
#     """
#     Extract memory summary from sysstatus.txt file
    
#     Args:
#         ip_address: IP address of the device (e.g., 192.168.0.4)
    
#     Returns:
#         JSON with ip_address, zip_id, total, used, and free memory values
#     """
#     try:
#         # Base path for target logs
#         base_path = Path("/home/cvgai/Desktop/Project/RMA-TEST-REPORT-AUTOMATION/Target")
        
#         # Construct the IP address folder path
#         ip_folder = base_path / ip_address
        
#         # Check if IP folder exists
#         if not ip_folder.exists():
#             raise HTTPException(
#                 status_code=404,
#                 detail=f"IP address folder not found: {ip_address}"
#             )
        
#         # Find all subdirectories (zip_id folders) in the IP folder
#         zip_folders = [d for d in ip_folder.iterdir() if d.is_dir()]
        
#         if not zip_folders:
#             raise HTTPException(
#                 status_code=404,
#                 detail=f"No zip_id folders found for IP: {ip_address}"
#             )
        
#         # Get the most recent zip_id folder
#         zip_folders.sort(key=lambda x: x.name, reverse=True)
#         zip_id_folder = zip_folders[0]
#         zip_id = zip_id_folder.name
        
#         # Path to sysstatus.txt
#         sysstatus_file = zip_id_folder / "sysstatus.txt"
        
#         if not sysstatus_file.exists():
#             raise HTTPException(
#                 status_code=404,
#                 detail=f"sysstatus.txt not found in {zip_id_folder}"
#             )
        
#         # Read and parse the file
#         with open(sysstatus_file, 'r') as f:
#             content = f.read()
        
#         # Find the memory section
#         pattern = r'============ free ============.*?Mem:\s+(\d+)\s+(\d+)\s+(\d+)'
#         match = re.search(pattern, content, re.DOTALL)
        
#         if not match:
#             raise HTTPException(
#                 status_code=500,
#                 detail="Could not parse memory information from sysstatus.txt"
#             )
        
#         total = int(match.group(1))
#         used = int(match.group(2))
#         free = int(match.group(3))
        
#         # Return the JSON response
#         return {
#             "ip_address": ip_address,
#             "zip_id": zip_id,
#             "memory": {
#                 "total": total,
#                 "used": used,
#                 "free": free,
#                 "unit": "KB"
#             }
#         }
    
#     except HTTPException:
#         raise
#     except Exception as e:
#         raise HTTPException(
#             status_code=500,
#             detail=f"Error processing memory summary: {str(e)}"
#         )



@app.get("/report/{zip_id}/interface_mac")
def get_interface_mac(zip_id: str):
    """
    Return the parsed interfaces_mac.json for a given zip_id.
    """
    base_dir = os.path.join(LOCAL_REPORTS_DIR, zip_id)
    file_path = os.path.join(base_dir, "interfaces_mac.json")

    if not os.path.exists(file_path):
        print(f"❌ interfaces_mac.json not found for {zip_id} at {file_path}")
        return JSONResponse(
            {"ok": False, "error": f"interfaces_mac.json not found for {zip_id}"},
            status_code=404,
        )

    try:
        with open(file_path, "r") as f:
            data = json.load(f)
        print(f"✅ Loaded interface_mac.json for {zip_id}: {len(data)} entries")
        return JSONResponse({"ok": True, "zip_id": zip_id, "data": data})
    except Exception as e:
        print(f"❌ Error reading interfaces_mac.json for {zip_id}: {e}")
        return JSONResponse(
            {"ok": False, "error": f"Failed to read interfaces_mac.json: {e}"},
            status_code=500,
        )


@app.get("/report/{zip_id}/{section}", dependencies=[Depends(login_required)])
def get_report_section(zip_id: str, section: str):
    base_dir = os.path.join(os.path.dirname(__file__), 'local_json', zip_id)
    json_file_map = {
        "system-summary": "system_summary.json",
        "device-info": "device_info.json",
        "chip-status": "chip_status.json",
        "nets-status": "nets_status.json",
        "network-summary": "network_summary.json",
        "memory-summary": "memory_summary.json",
        "label-info": "label_info.json",
        "ubi-info": "ubi_info.json",
        "sysinfo-summary": "sysinfo_summary.json"
    }

    if section not in json_file_map:
        raise HTTPException(status_code=404, detail="Invalid section")
        

    file_path = os.path.join(base_dir, json_file_map[section])
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail=f"File not found for {section}")

    with open(file_path, "r") as f:
        data = json.load(f)

    return JSONResponse(content=data)




@app.get("/report-summary", dependencies=[Depends(login_required)])
def report_summary(request: Request):
    if not request.session.get("user_id"):
        return JSONResponse({"ok": False, "error": "Not authenticated"}, status_code=401)

    report_entries = []

    for zip_id in os.listdir(LOCAL_REPORTS_DIR):
        zip_folder = os.path.join(LOCAL_REPORTS_DIR, zip_id)
        if not os.path.isdir(zip_folder):
            continue

        system_json_path = os.path.join(zip_folder, "system_summary.json")
        cert_flag_path = os.path.join(zip_folder, "certificate_flag.json")

        product_type = "N/A"
        timestamp = "N/A"
        status_icon = "❌"
        reset_note = ""
        reason = "—"  # ✅ add this

        if os.path.exists(system_json_path):
            with open(system_json_path, 'r') as f:
                system_data = json.load(f)
                # product_type = system_data.get("Product Type", system_data.get("model", "u6t GS5229E"))
                product_type = get_product_label(zip_id)
                ts_raw = system_data.get("Generated Timestamp") or os.path.getmtime(system_json_path)
                timestamp = datetime.fromtimestamp(ts_raw).strftime("%Y-%m-%d %H:%M:%S") if isinstance(ts_raw, (int, float)) else ts_raw
                reset_note = system_data.get("Factory RESET", "")

        if os.path.exists(cert_flag_path):
            with open(cert_flag_path, 'r') as f:
                cert_data = json.load(f)
                if cert_data.get("display_certificate"):
                    status_icon = "✅"
                else:
                    reason = cert_data.get("reason", "Unknown failure")

        report_entries.append({
            "zip_id": zip_id,
            "product": product_type,
            "timestamp": timestamp,
            "status_icon": status_icon,
            "reason": reason,
            "reset_note": reset_note
        })

    return JSONResponse({"ok": True, "reports": report_entries})



def get_reset_note(zip_id):
    usb_mounts = get_usb_mount_points()

    for mount in usb_mounts:
        possible_dir = os.path.join(mount, zip_id)
        if os.path.isdir(possible_dir):
            collect_done = os.path.exists(os.path.join(possible_dir, '.collect_done'))
            cleanup_done = os.path.exists(os.path.join(possible_dir, '.cleanup_done'))

            if collect_done and cleanup_done:
                return "Clean and collect steps are done"
            elif cleanup_done:
                return "Clean step is done"
            elif collect_done:
                return "Collect step is done"
            else:
                return "—"

    return "—"

@app.get("/usb-list")
def usb_list():
    return {"ok": True, "mounted_usb_paths": get_usb_mount_points()}


# 🧠 Global in-memory cache for file status
FILE_STATUS_CACHE = {}

def scan_all_file_statuses():
    """
    Scan all Target/<zip_id>/ folders and cache the existence
    of confcheck.txt, sysconf.txt, sysinfo.txt, sysstatus.txt
    """
    global FILE_STATUS_CACHE
    FILE_STATUS_CACHE.clear()

    if not os.path.exists(USB_ROOT_DIR):
        print(f"⚠️ USB root not found: {USB_ROOT_DIR}")
        return

    expected_files = ["confcheck.txt", "sysconf.txt", "sysinfo.txt", "sysstatus.txt"]

    for zip_id in os.listdir(USB_ROOT_DIR):
        folder = os.path.join(USB_ROOT_DIR, zip_id)
        if not os.path.isdir(folder):
            continue

        FILE_STATUS_CACHE[zip_id] = {}
        for fname in expected_files:
            path = os.path.join(folder, fname)
            FILE_STATUS_CACHE[zip_id][fname] = os.path.exists(path)

    print(f"🧩 File status cache built for {len(FILE_STATUS_CACHE)} ZIPs.")

# @app.get("/api/check-files/{zip_id}")
# def check_files(zip_id: str):
#     """
#     Returns cached file status for given zip_id.
#     Automatically scanned and stored at API startup.
#     """
#     global FILE_STATUS_CACHE

#     # If not in cache, try rescanning just this folder
#     if zip_id not in FILE_STATUS_CACHE:
#         folder = os.path.join(USB_ROOT_DIR, zip_id)
#         if not os.path.isdir(folder):
#             return JSONResponse({"ok": False, "error": f"ZIP folder not found: {zip_id}"}, status_code=404)

#         expected_files = ["confcheck.txt", "sysconf.txt", "sysinfo.txt", "sysstatus.txt"]
#         FILE_STATUS_CACHE[zip_id] = {
#             fname: os.path.exists(os.path.join(folder, fname))
#             for fname in expected_files
#         }

#     return JSONResponse({
#         "ok": True,
#         "zip_id": zip_id,
#         "base_dir": os.path.join(USB_ROOT_DIR, zip_id),
#         "file_status": FILE_STATUS_CACHE[zip_id],
#         "cached_count": len(FILE_STATUS_CACHE)
#     })


@app.get("/api/check-files/{zip_id}")
def check_files(zip_id: str):
    """
    Returns cached file status for given zip_id.
    Searches through IP address folders to find the zip_id folder.
    Automatically scanned and stored at API startup.
    """
    global FILE_STATUS_CACHE
    
    # Function to find the folder path
    def find_zip_folder(zip_id: str):
        """Search through IP address folders to find the zip_id folder"""
        try:
            # Check if USB_ROOT_DIR exists
            if not os.path.exists(USB_ROOT_DIR):
                print(f"USB_ROOT_DIR does not exist: {USB_ROOT_DIR}")
                return None
            
            # List all items in USB_ROOT_DIR
            items = os.listdir(USB_ROOT_DIR)
            
            # Handle empty Target folder
            if not items:
                print(f"USB_ROOT_DIR is empty: {USB_ROOT_DIR}")
                return None
            
            for item in items:
                ip_folder_path = os.path.join(USB_ROOT_DIR, item)
                
                # Check if it's a directory (IP address folder)
                if os.path.isdir(ip_folder_path):
                    try:
                        # List contents of IP folder (might be empty)
                        ip_folder_contents = os.listdir(ip_folder_path)
                        
                        # Skip if IP folder is empty
                        if not ip_folder_contents:
                            continue
                        
                        # Check if zip_id folder exists inside this IP folder
                        if zip_id in ip_folder_contents:
                            zip_folder_path = os.path.join(ip_folder_path, zip_id)
                            if os.path.isdir(zip_folder_path):
                                return zip_folder_path
                    except PermissionError:
                        print(f"Permission denied accessing: {ip_folder_path}")
                        continue
                    except Exception as e:
                        print(f"Error accessing IP folder {ip_folder_path}: {e}")
                        continue
            
            return None
        except Exception as e:
            print(f"Error searching for zip_id {zip_id}: {e}")
            return None
    
    # If not in cache, try finding and scanning the folder
    if zip_id not in FILE_STATUS_CACHE:
        folder = find_zip_folder(zip_id)
        
        if folder is None:
            return JSONResponse({
                "ok": False, 
                "error": f"ZIP folder not found: {zip_id}",
                "zip_id": zip_id,
                "folder_path": None
            }, status_code=404)
        
        expected_files = ["confcheck.txt", "sysconf.txt", "sysinfo.txt", "sysstatus.txt"]
        FILE_STATUS_CACHE[zip_id] = {
            "file_status": {
                fname: os.path.exists(os.path.join(folder, fname))
                for fname in expected_files
            },
            "folder_path": folder
        }
    
    # Get cached data
    cached_data = FILE_STATUS_CACHE[zip_id]
    
    return JSONResponse({
        "ok": True,
        "zip_id": zip_id,
        "folder_path": cached_data.get("folder_path", find_zip_folder(zip_id)),
        "base_dir": cached_data.get("folder_path", find_zip_folder(zip_id)),
        "file_status": cached_data.get("file_status", cached_data) if isinstance(cached_data, dict) and "file_status" in cached_data else cached_data,
        "cached_count": len(FILE_STATUS_CACHE)
    })

@app.get("/api/check-files")
def check_all_files():
    """Return the entire cached file status for all ZIPs"""
    global FILE_STATUS_CACHE
    return JSONResponse({"ok": True, "count": len(FILE_STATUS_CACHE), "cache": FILE_STATUS_CACHE})


# def get_target_path():
#     """Automatically detect the correct Target path based on environment"""
#     if os.getenv("RUNNING_IN_DOCKER") == "1":
#         return "/app/Target"
#     else:
#         project_root = os.path.dirname(os.path.abspath(__file__))
#         return os.path.join(project_root, "Target")


# @app.get("/dash", dependencies=[Depends(login_required)])
# async def dashboard(request: Request):
#     """
#     Scans Target directory directly to build comprehensive report data.
#     Structure: Target/IP_ADDRESS/ZIP_ID/[json files]
#     """
#     if not request.session.get("user_id"):
#         return JSONResponse({"ok": False, "error": "Not authenticated"}, status_code=401)
    
#     target_dir = Path(get_target_path())
#     report_entries = []
    
#     print("Dashboard scanning Target:", target_dir)
    
#     # Get USB state
#     usb_state = load_usb_state()
    
#     try:
#         if not target_dir.exists():
#             return JSONResponse({
#                 "ok": False,
#                 "error": f"Target directory not found: {target_dir}",
#                 "reports": []
#             }, status_code=500)
        
#         # Scan Target directory structure: IP/zip_id/
#         for ip_folder in target_dir.iterdir():
#             if not ip_folder.is_dir():
#                 continue
            
#             ip_address = ip_folder.name
            
#             # Validate IP format
#             if not re.match(r"^\d{1,3}(\.\d{1,3}){3}$", ip_address):
#                 continue
            
#             # Process each zip_id subdirectory
#             for zip_dir in ip_folder.iterdir():
#                 if not zip_dir.is_dir():
#                     continue
                
#                 zip_id = zip_dir.name
                
#                 # Define JSON file paths within Target structure
#                 system_json_path = zip_dir / "system_summary.json"
#                 cert_flag_path = zip_dir / "certificate_flag.json"
#                 chip_path = zip_dir / "chip_status.json"
#                 sysinfo_path = zip_dir / "sysinfo_summary.json"
                
#                 # Initialize defaults
#                 product_type = "N/A"
#                 timestamp = "N/A"
#                 status_icon = "⏳"  # Pending status by default
#                 reason = "Processing..."
#                 reset_note = "—"
#                 serial_number = extract_fsan_serial(zip_id)
                
#                 # Check if critical files exist - if not, report is still being generated
#                 cert_exists = cert_flag_path.exists()
#                 system_exists = system_json_path.exists()
                
#                 # Only process if we have at least the certificate flag file
#                 # This prevents showing ❌ when files are still being written
#                 if cert_exists:
#                     # 1. Check certificate_flag.json for status
#                     try:
#                         with open(cert_flag_path, "r") as f:
#                             cert_flag = json.load(f)
                        
#                         display_certificate = cert_flag.get("display_certificate", True)
#                         status_icon = "✅" if display_certificate else "❌"
                        
#                         if not display_certificate:
#                             reason = (cert_flag.get("fail_reason") or 
#                                      cert_flag.get("reason") or 
#                                      "Certificate check failed")
#                         else:
#                             reason = "All checks passed"
#                     except (json.JSONDecodeError, IOError) as e:
#                         # File exists but couldn't be read - still being written
#                         print(f"Error reading certificate_flag for {zip_id}: {e}")
#                         status_icon = "⏳"
#                         reason = "Report being generated..."
                
#                 # 2. Check chip_status.json if reason is still default
#                 if reason in ["Processing...", "—"] and chip_path.exists():
#                     try:
#                         with open(chip_path, "r") as f:
#                             chip_data = json.load(f)
                        
#                         for component, info in chip_data.items():
#                             if not info.get("status", True):
#                                 reason = info.get("context", f"{component} failed")
#                                 status_icon = "❌"
#                                 break
#                     except (json.JSONDecodeError, IOError) as e:
#                         print(f"Error reading chip_status for {zip_id}: {e}")
                
#                 # 3. Load product info and timestamp from system_summary.json
#                 if system_exists:
#                     try:
#                         with open(system_json_path, 'r') as f:
#                             system_data = json.load(f)
                        
#                         product_type = get_product_label(zip_id)
                        
#                         # Get timestamp
#                         ts_raw = system_data.get("Generated Timestamp")
#                         if ts_raw:
#                             if isinstance(ts_raw, (int, float)):
#                                 timestamp = datetime.fromtimestamp(ts_raw).strftime("%Y-%m-%d %H:%M:%S")
#                             else:
#                                 timestamp = str(ts_raw)
#                         else:
#                             # Fallback to file modification time
#                             timestamp = datetime.fromtimestamp(
#                                 system_json_path.stat().st_mtime
#                             ).strftime("%Y-%m-%d %H:%M:%S")
                        
#                         # Get reason from system_data if still using defaults
#                         if reason in ["Processing...", "—"]:
#                             reason = system_data.get("Reason", "—")
                        
#                         reset_note = get_reset_note(zip_id)
#                     except (json.JSONDecodeError, IOError) as e:
#                         print(f"Error reading system_summary for {zip_id}: {e}")
#                         # File exists but couldn't be read - still being written
#                         status_icon = "⏳"
#                         reason = "Report being generated..."
#                 else:
#                     # No system_summary.json yet - report is being created
#                     if not cert_exists:
#                         # Neither file exists - very early stage
#                         reason = "Report generation in progress..."
#                     # Use directory creation time as fallback
#                     try:
#                         timestamp = datetime.fromtimestamp(
#                             zip_dir.stat().st_mtime
#                         ).strftime("%Y-%m-%d %H:%M:%S")
#                     except:
#                         timestamp = "N/A"
                
#                 # Add entry to report
#                 report_entries.append({
#                     "zip_id": zip_id,
#                     "ip": ip_address,
#                     "product": product_type,
#                     "timestamp": timestamp,
#                     "status_icon": status_icon,
#                     "reason": reason,
#                     "reset_note": reset_note,
#                     "usb_state": usb_state,
#                     "serial_number": serial_number
#                 })
        
#         print(f"Found {len(report_entries)} reports in Target directory")
        
#         csrf = _issue_csrf(request)
#         return JSONResponse({
#             "ok": True,
#             "reports": report_entries,
#             "user": request.session.get("username"),
#             "csrf": csrf
#         })
        
#     except Exception as e:
#         print(f"[/dash] Error: {e}")
#         import traceback
#         traceback.print_exc()
#         return JSONResponse({
#             "ok": False,
#             "error": str(e),
#             "reports": []
#         }, status_code=500)


# @app.get("/dash", dependencies=[Depends(login_required)])
# async def dashboard(request: Request):
#     """
#     Scans Target directory directly to build comprehensive report data.
#     Structure: Target/IP_ADDRESS/ZIP_ID/[json files and raw logs together]
#     All JSON files are expected to be inside Target/IP_ADDRESS/ZIP_ID/
#     """
#     if not request.session.get("user_id"):
#         return JSONResponse({"ok": False, "error": "Not authenticated"}, status_code=401)
    
#     target_dir = Path(get_target_path())
#     report_entries = []
    
#     print("Dashboard scanning Target:", target_dir)
    
#     # Get USB state
#     usb_state = load_usb_state()
    
#     try:
#         if not target_dir.exists():
#             return JSONResponse({
#                 "ok": False,
#                 "error": f"Target directory not found: {target_dir}",
#                 "reports": []
#             }, status_code=500)
        
#         # Scan Target directory structure: IP/zip_id/
#         for ip_folder in target_dir.iterdir():
#             if not ip_folder.is_dir():
#                 continue
            
#             ip_address = ip_folder.name
            
#             # Validate IP format
#             if not re.match(r"^\d{1,3}(\.\d{1,3}){3}$", ip_address):
#                 continue
            
#             # Process each zip_id subdirectory
#             for zip_dir in ip_folder.iterdir():
#                 if not zip_dir.is_dir():
#                     continue
                
#                 zip_id = zip_dir.name
                
#                 # Define JSON file paths within Target structure
#                 system_json_path = zip_dir / "system_summary.json"
#                 cert_flag_path = zip_dir / "certificate_flag.json"
#                 chip_path = zip_dir / "chip_status.json"
#                 sysinfo_path = zip_dir / "sysinfo_summary.json"
                
#                 # Initialize defaults
#                 product_type = "N/A"
#                 timestamp = "N/A"
#                 status_icon = "❌"
#                 reason = "—"
#                 reset_note = "—"
#                 serial_number = extract_fsan_serial(zip_id)
                
#                 # 1. Determine status and reason from certificate_flag.json
#                 if cert_flag_path.exists():
#                     try:
#                         with open(cert_flag_path, "r") as f:
#                             cert_flag = json.load(f)
                        
#                         display_certificate = cert_flag.get("display_certificate", True)
#                         status_icon = "✅" if display_certificate else "❌"
                        
#                         if not display_certificate:
#                             reason = (cert_flag.get("fail_reason") or 
#                                      cert_flag.get("reason") or 
#                                      "Certificate check failed")
#                         else:
#                             reason = "All checks passed"
#                     except (json.JSONDecodeError, IOError) as e:
#                         print(f"Error reading certificate_flag for {zip_id}: {e}")
#                         status_icon = "❌"
#                         reason = "Error reading certificate data"
#                 else:
#                     # No certificate_flag.json found
#                     status_icon = "❌"
#                     reason = "Certificate flag file missing"
                
#                 # 2. If reason still not useful, try chip_status.json
#                 if reason in ["—", "Certificate check failed", "Certificate flag file missing"] and chip_path.exists():
#                     try:
#                         with open(chip_path, "r") as f:
#                             chip_data = json.load(f)
                        
#                         for component, info in chip_data.items():
#                             if not info.get("status", True):
#                                 reason = info.get("context", f"{component} failed")
#                                 status_icon = "❌"
#                                 break
#                     except (json.JSONDecodeError, IOError) as e:
#                         print(f"Error reading chip_status for {zip_id}: {e}")
                
#                 # 3. Load product info and timestamp from system_summary.json
#                 if system_json_path.exists():
#                     try:
#                         with open(system_json_path, 'r') as f:
#                             system_data = json.load(f)
                        
#                         product_type = get_product_label(zip_id)
                        
#                         # Get timestamp
#                         ts_raw = system_data.get("Generated Timestamp")
#                         if ts_raw:
#                             if isinstance(ts_raw, (int, float)):
#                                 timestamp = datetime.fromtimestamp(ts_raw).strftime("%Y-%m-%d %H:%M:%S")
#                             else:
#                                 timestamp = str(ts_raw)
#                         else:
#                             # Fallback to file modification time
#                             timestamp = datetime.fromtimestamp(
#                                 system_json_path.stat().st_mtime
#                             ).strftime("%Y-%m-%d %H:%M:%S")
                        
#                         # Get reason from system_data if still using defaults
#                         if reason in ["—", "Certificate flag file missing"]:
#                             reason = system_data.get("Reason", reason)
                        
#                         reset_note = get_reset_note(zip_id)
#                     except (json.JSONDecodeError, IOError) as e:
#                         print(f"Error reading system_summary for {zip_id}: {e}")
#                 else:
#                     # No system_summary.json - use directory creation time as fallback
#                     try:
#                         timestamp = datetime.fromtimestamp(
#                             zip_dir.stat().st_mtime
#                         ).strftime("%Y-%m-%d %H:%M:%S")
#                     except Exception:
#                         timestamp = "N/A"
                    
#                     # If no JSON files exist at all, update the reason
#                     if not cert_flag_path.exists() and not system_json_path.exists():
#                         reason = "JSON report files not found"
                
#                 # Add entry to report
#                 report_entries.append({
#                     "zip_id": zip_id,
#                     "ip": ip_address,
#                     "product": product_type,
#                     "timestamp": timestamp,
#                     "status_icon": status_icon,
#                     "reason": reason,
#                     "reset_note": reset_note,
#                     "usb_state": usb_state,
#                     "serial_number": serial_number
#                 })
        
#         print(f"Found {len(report_entries)} reports in Target directory")
        
#         csrf = _issue_csrf(request)
#         return JSONResponse({
#             "ok": True,
#             "reports": report_entries,
#             "user": request.session.get("username"),
#             "csrf": csrf
#         })
        
#     except Exception as e:
#         print(f"[/dash] Error: {e}")
#         import traceback
#         traceback.print_exc()
#         return JSONResponse({
#             "ok": False,
#             "error": str(e),
#             "reports": []
#         }, status_code=500)


@app.get("/dash", dependencies=[Depends(login_required)])
async def dashboard(request: Request):
    """
    Scans Target directory directly to build comprehensive report data.
    Structure: Target/IP_ADDRESS/ZIP_ID/[json files and raw logs together]
    All JSON files are expected to be inside Target/IP_ADDRESS/ZIP_ID/
    If JSON files don't exist, they will be generated automatically.
    """
    if not request.session.get("user_id"):
        return JSONResponse({"ok": False, "error": "Not authenticated"}, status_code=401)
    
    target_dir = Path(get_target_path())
    report_entries = []
    
    print("Dashboard scanning Target:", target_dir)
    
    # Get USB state
    usb_state = load_usb_state()
    
    try:
        if not target_dir.exists():
            return JSONResponse({
                "ok": False,
                "error": f"Target directory not found: {target_dir}",
                "reports": []
            }, status_code=500)
        
        # Scan Target directory structure: IP/zip_id/
        for ip_folder in target_dir.iterdir():
            if not ip_folder.is_dir():
                continue
            
            ip_address = ip_folder.name
            
            # Validate IP format
            if not re.match(r"^\d{1,3}(\.\d{1,3}){3}$", ip_address):
                continue
            
            # Process each zip_id subdirectory
            for zip_dir in ip_folder.iterdir():
                if not zip_dir.is_dir():
                    continue
                
                zip_id = zip_dir.name
                
                # Define JSON file paths within Target structure
                system_json_path = zip_dir / "system_summary.json"
                cert_flag_path = zip_dir / "certificate_flag.json"
                chip_path = zip_dir / "chip_status.json"
                sysinfo_path = zip_dir / "sysinfo_summary.json"
                
                # Check if JSON files exist, if not, generate them
                if not cert_flag_path.exists() or not system_json_path.exists():
                    print(f"📝 Generating JSON files for {ip_address}/{zip_id}")
                    try:
                        generate_json_files(str(zip_dir))
                    except Exception as e:
                        print(f"⚠️ Failed to generate JSON files for {zip_id}: {e}")
                
                # Initialize defaults
                product_type = "N/A"
                timestamp = "N/A"
                status_icon = "❌"
                reason = "—"
                reset_note = "—"
                serial_number = extract_fsan_serial(zip_id)
                
                # 1. Determine status and reason from certificate_flag.json
                if cert_flag_path.exists():
                    try:
                        with open(cert_flag_path, "r") as f:
                            cert_flag = json.load(f)
                        
                        display_certificate = cert_flag.get("display_certificate", True)
                        status_icon = "✅" if display_certificate else "❌"
                        
                        if not display_certificate:
                            reason = (cert_flag.get("fail_reason") or 
                                     cert_flag.get("reason") or 
                                     "Certificate check failed")
                        else:
                            reason = "All checks passed"
                    except (json.JSONDecodeError, IOError) as e:
                        print(f"Error reading certificate_flag for {zip_id}: {e}")
                        status_icon = "❌"
                        reason = "Error reading certificate data"
                else:
                    # No certificate_flag.json found
                    status_icon = "❌"
                    reason = "Certificate flag file missing"
                
                # 2. If reason still not useful, try chip_status.json
                if reason in ["—", "Certificate check failed", "Certificate flag file missing"] and chip_path.exists():
                    try:
                        with open(chip_path, "r") as f:
                            chip_data = json.load(f)
                        
                        for component, info in chip_data.items():
                            if not info.get("status", True):
                                reason = info.get("context", f"{component} failed")
                                status_icon = "❌"
                                break
                    except (json.JSONDecodeError, IOError) as e:
                        print(f"Error reading chip_status for {zip_id}: {e}")
                
                # 3. Load product info and timestamp from system_summary.json
                if system_json_path.exists():
                    try:
                        with open(system_json_path, 'r') as f:
                            system_data = json.load(f)
                        
                        product_type = get_product_label(zip_id)
                        
                        # Get timestamp
                        ts_raw = system_data.get("Generated Timestamp")
                        if ts_raw:
                            if isinstance(ts_raw, (int, float)):
                                timestamp = datetime.fromtimestamp(ts_raw).strftime("%Y-%m-%d %H:%M:%S")
                            else:
                                timestamp = str(ts_raw)
                        else:
                            # Fallback to file modification time
                            timestamp = datetime.fromtimestamp(
                                system_json_path.stat().st_mtime
                            ).strftime("%Y-%m-%d %H:%M:%S")
                        
                        # Get reason from system_data if still using defaults
                        if reason in ["—", "Certificate flag file missing"]:
                            reason = system_data.get("Reason", reason)
                        
                        reset_note = get_reset_note(zip_id)
                    except (json.JSONDecodeError, IOError) as e:
                        print(f"Error reading system_summary for {zip_id}: {e}")
                else:
                    # No system_summary.json - use directory creation time as fallback
                    try:
                        timestamp = datetime.fromtimestamp(
                            zip_dir.stat().st_mtime
                        ).strftime("%Y-%m-%d %H:%M:%S")
                    except Exception:
                        timestamp = "N/A"
                    
                    # If no JSON files exist at all, update the reason
                    if not cert_flag_path.exists() and not system_json_path.exists():
                        reason = "JSON report files not found"
                
                # Add entry to report
                report_entries.append({
                    "zip_id": zip_id,
                    "ip": ip_address,
                    "product": product_type,
                    "timestamp": timestamp,
                    "status_icon": status_icon,
                    "reason": reason,
                    "reset_note": reset_note,
                    "usb_state": usb_state,
                    "serial_number": serial_number
                })
        
        print(f"Found {len(report_entries)} reports in Target directory")
        
        csrf = _issue_csrf(request)
        return JSONResponse({
            "ok": True,
            "reports": report_entries,
            "user": request.session.get("username"),
            "csrf": csrf
        })
        
    except Exception as e:
        print(f"[/dash] Error: {e}")
        import traceback
        traceback.print_exc()
        return JSONResponse({
            "ok": False,
            "error": str(e),
            "reports": []
        }, status_code=500)


def generate_json_files(target_path):
    """
    Run all processing scripts to generate JSON files in target_path.
    This is called automatically by /dash if JSON files don't exist.
    """
    import subprocess
    import os
    
    scripts = [
        "chip_status_parser.py",
        "mem_process.py", 
        "net_process.py",
        "interface_mac_parser.py"
        "extract_interfaces.py",
        "extract_sysinfo_fields.py",
        "extract_device_info.py",
        "generate_cert_flag.py"
    ]
    
    # Determine scripts directory
    if os.getenv("RUNNING_IN_DOCKER") == "1":
        scripts_dir = "/app"
    else:
        current_file = os.path.abspath(__file__)
        scripts_dir = os.path.dirname(os.path.dirname(current_file))
    
    # Run all processing scripts
    for script in scripts:
        script_path = os.path.join(scripts_dir, script)
        if os.path.exists(script_path):
            result = subprocess.run(
                ["python", script_path, target_path, target_path], 
                capture_output=True,
                text=True
            )
            if result.returncode != 0:
                print(f"⚠️ Script {script} failed: {result.stderr}")
        else:
            print(f"⚠️ Script not found: {script_path}")


def _first(*vals):
    for v in vals:
        if v is None:
            continue
        if isinstance(v, str):
            if v.strip():
                return v
        else:
            return v
    return None

def _compute_pdf_snapshot(zip_id: str):
    base = os.path.join(LOCAL_REPORTS_DIR, zip_id)

    def load(name):
        try:
            with open(os.path.join(base, name), "r") as f:
                return json.load(f)
        except Exception:
            return {}

    system   = load("system_summary.json")
    combined = load("device_combined_summary.json")
    sysinfo  = load("sysinfo_summary.json")
    cert     = load("certificate_flag.json")
    chip     = load("chip_status.json")

    # ✅ Always resolve using get_product_label
    product = get_product_label(zip_id)

    serial = _first(
        isinstance(sysinfo, dict) and sysinfo.get("FSAN S/N"),
        isinstance(combined, dict) and combined.get("FSAN S/N")
    )

    reset_note = _first(
        isinstance(system, dict) and system.get("Factory RESET"),
        isinstance(combined, dict) and combined.get("Factory RESET"),
        get_reset_note(zip_id),
    )

    ts_raw = _first(
        isinstance(system, dict) and system.get("Generated Timestamp"),
        isinstance(combined, dict) and combined.get("Generated Timestamp"),
    )
    if isinstance(ts_raw, (int, float)):
        sys_ts = datetime.fromtimestamp(ts_raw).strftime("%Y-%m-%d %H:%M:%S")
    elif isinstance(ts_raw, str) and ts_raw.strip():
        sys_ts = ts_raw
    else:
        sys_ts = None
        for fn in ("system_summary.json", "device_combined_summary.json", "certificate_flag.json"):
            p = os.path.join(base, fn)
            if os.path.exists(p):
                sys_ts = datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d %H:%M:%S")
                break

    display_certificate = isinstance(cert, dict) and cert.get("display_certificate", None)
    status_icon = "✅" if display_certificate is True else ("❌" if display_certificate is False else "—")
    reason = _first(
        isinstance(cert, dict) and cert.get("fail_reason"),
        isinstance(cert, dict) and cert.get("reason"),
    )
    if not reason and isinstance(chip, dict):
        for comp, info in chip.items():
            try:
                if not info.get("status", True):
                    reason = info.get("context") or f"{comp} failed"
                    break
            except Exception:
                pass

    return {
        "product": product or "—",
        "serial_number": serial or "—",
        "sys_timestamp": sys_ts or "",
        "status_icon": status_icon,
        "reason": reason or "—",
        "reset_note": reset_note or "—",
    }




@app.post("/api/report-pdf")
async def api_report_pdf_upload(
    request: Request,
    zip_id: str = Form(...),
    filename: str = Form(...),
    client_ts: str = Form(None),
    file: UploadFile = File(...)
):
    if not request.session.get("user_id"):
        return JSONResponse(status_code=401, content={"ok": False, "error": "Unauthorized"})

    token = request.headers.get("x-csrf-token")
    if not _valid_csrf(request, token):
        return JSONResponse(status_code=403, content={"ok": False, "error": "Invalid CSRF token"})

    pdf_bytes = await file.read()
    created_at_utc = datetime.utcnow().isoformat() + "Z"
    snap = _compute_pdf_snapshot(zip_id)

    con = sqlite3.connect(db_path)
    cur = con.cursor()
    try:
        cur.execute("""
            INSERT INTO report_pdfs
              (zip_id, filename, created_at_utc, client_ts, pdf,
               product, serial_number, sys_timestamp, status_icon, reason, reset_note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            zip_id, filename, created_at_utc, client_ts, pdf_bytes,
            snap["product"], snap["serial_number"], snap["sys_timestamp"],
            snap["status_icon"], snap["reason"], snap["reset_note"]
        ))
    except sqlite3.OperationalError:
        # schema not yet migrated; store minimal fields
        cur.execute("""
            INSERT INTO report_pdfs (zip_id, filename, created_at_utc, client_ts, pdf)
            VALUES (?, ?, ?, ?, ?)
        """, (zip_id, filename, created_at_utc, client_ts, pdf_bytes))
    new_id = cur.lastrowid
    con.commit()
    con.close()

    return JSONResponse(content={"ok": True, "id": new_id, "created_at_utc": created_at_utc, "snapshot": snap})


def _fetch_latest_pdf(zip_id: str):
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.execute("""
        SELECT id, zip_id, filename, created_at_utc, client_ts, pdf
        FROM report_pdfs
        WHERE zip_id = ?
        ORDER BY id DESC
        LIMIT 1
    """, (zip_id,))
    row = cur.fetchone()
    con.close()
    if not row:
        return None
    return {
        "id": row[0], "zip_id": row[1], "filename": row[2],
        "created_at_utc": row[3], "client_ts": row[4], "pdf": row[5]
    }

# @app.get("/report-pdf/latest/{zip_id}")
# def get_latest_pdf(zip_id: str, request: Request):
#     # must be logged in
#     if not request.session.get("user_id"):
#         return JSONResponse({"ok": False, "error": "Not authenticated"}, status_code=401)

#     rec = _fetch_latest_pdf(zip_id)
#     if not rec:
#         return JSONResponse(status_code=404, content={"ok": False, "error": "No PDF found for this zip_id"})

#     headers = {
#         "Content-Disposition": f'inline; filename="{rec["filename"]}"'
#     }
#     return Response(content=rec["pdf"], media_type="application/pdf", headers=headers)

@app.get("/report-pdf/latest/{zip_id}")
def get_latest_pdf_auto_ip(zip_id: str, request: Request):
    """Auto-detect IP address for zip_id and serve PDF"""
    if not request.session.get("user_id"):
        return JSONResponse({"ok": False, "error": "Not authenticated"}, status_code=401)
    
    # Find IP address for this zip_id
    BASE_TARGET_PATH = get_target_path()
    
    if not os.path.exists(BASE_TARGET_PATH):
        return JSONResponse({"ok": False, "error": "Target directory not found"}, status_code=404)
    
    # Search for zip_id in all IP folders
    found_ip = None
    target_path = None
    
    try:
        for item in os.listdir(BASE_TARGET_PATH):
            ip_path = os.path.join(BASE_TARGET_PATH, item)
            if os.path.isdir(ip_path):
                zip_path = os.path.join(ip_path, zip_id)
                if os.path.exists(zip_path):
                    found_ip = item
                    target_path = zip_path
                    break
        
        if not found_ip:
            return JSONResponse({"ok": False, "error": f"No folder found for zip_id: {zip_id}"}, status_code=404)
        
        # First check if PDF exists in Target folder
        pdf_files = [f for f in os.listdir(target_path) if f.endswith('.pdf')]
        
        if pdf_files:
            # Serve PDF from Target folder
            pdf_path = os.path.join(target_path, pdf_files[0])
            with open(pdf_path, 'rb') as f:
                pdf_content = f.read()
            
            headers = {
                "Content-Disposition": f'attachment; filename="RMA_Report_{zip_id}.pdf"'
            }
            return Response(content=pdf_content, media_type="application/pdf", headers=headers)
        
        # If no PDF in Target folder, generate one
        from routes.views import process_logs_and_generate_json
        
        # Process logs and get data
        report_data = process_logs_and_generate_json(target_path)
        
        # Generate PDF
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
        
        pdf_filename = f"report_{zip_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        pdf_path = os.path.join(target_path, pdf_filename)
        
        c = canvas.Canvas(pdf_path, pagesize=letter)
        width, height = letter
        
        # Add title
        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, height - 50, f"RMA Report - {zip_id}")
        
        # Add report data
        y_position = height - 100
        c.setFont("Helvetica", 12)
        
        for key, value in report_data.items():
            if y_position < 50:
                c.showPage()
                y_position = height - 50
            
            c.drawString(50, y_position, f"{key}: {str(value)[:100]}...")
            y_position -= 20
        
        c.save()
        
        # Serve the generated PDF
        with open(pdf_path, 'rb') as f:
            pdf_content = f.read()
        
        headers = {
            "Content-Disposition": f'attachment; filename="RMA_Report_{zip_id}.pdf"'
        }
        return Response(content=pdf_content, media_type="application/pdf", headers=headers)
        
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

@app.get("/report-pdf/latest/{ip_address}/{zip_id}")
def get_latest_pdf(ip_address: str, zip_id: str, request: Request):
    """Generate PDF from Target folder and serve for download"""
    if not request.session.get("user_id"):
        return JSONResponse({"ok": False, "error": "Not authenticated"}, status_code=401)
    
    # Get the target path using the function
    BASE_TARGET_PATH = get_target_path()
    
    # Locate the target folder
    target_path = os.path.join(BASE_TARGET_PATH, ip_address, zip_id)
    
    if not os.path.exists(target_path):
        return JSONResponse({"ok": False, "error": f"Target folder not found: {target_path}"}, status_code=404)
    
    try:
        # First check if PDF exists in Target folder
        pdf_files = [f for f in os.listdir(target_path) if f.endswith('.pdf')]
        
        if pdf_files:
            # Serve existing PDF from Target folder
            pdf_path = os.path.join(target_path, pdf_files[0])
            with open(pdf_path, 'rb') as f:
                pdf_content = f.read()
            
            headers = {
                "Content-Disposition": f'attachment; filename="RMA_Report_{zip_id}.pdf"'
            }
            return Response(content=pdf_content, media_type="application/pdf", headers=headers)
        
        # If no PDF exists, generate one
        from routes.views import process_logs_and_generate_json
        
        # Process logs and get data
        report_data = process_logs_and_generate_json(target_path)
        
        # Generate PDF
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
        
        pdf_filename = f"report_{zip_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        pdf_path = os.path.join(target_path, pdf_filename)
        
        c = canvas.Canvas(pdf_path, pagesize=letter)
        width, height = letter
        
        # Add title
        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, height - 50, f"RMA Report - {zip_id}")
        
        # Add report data
        y_position = height - 100
        c.setFont("Helvetica", 12)
        
        for key, value in report_data.items():
            if y_position < 50:
                c.showPage()
                y_position = height - 50
            
            c.drawString(50, y_position, f"{key}: {str(value)[:100]}...")
            y_position -= 20
        
        c.save()
        
        # Serve the generated PDF
        with open(pdf_path, 'rb') as f:
            pdf_content = f.read()
        
        headers = {
            "Content-Disposition": f'attachment; filename="RMA_Report_{zip_id}.pdf"'
        }
        return Response(content=pdf_content, media_type="application/pdf", headers=headers)
        
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@app.post("/api/generate-pdf/{ip_address}/{zip_id}")
async def generate_pdf_to_target(ip_address: str, zip_id: str, request: Request):
    """Generate PDF from report data and save to Target folder"""
    if not request.session.get("user_id"):
        return JSONResponse({"ok": False, "error": "Not authenticated"}, status_code=401)
    
    try:
        # Get report data
        from routes.views import process_logs_and_generate_json
        BASE_TARGET_PATH = get_target_path()
        target_path = os.path.join(BASE_TARGET_PATH, ip_address, zip_id)
        
        if not os.path.exists(target_path):
            return JSONResponse({"ok": False, "error": "Target folder not found"}, status_code=404)
        
        # Process logs and get data
        report_data = process_logs_and_generate_json(target_path)
        
        # Generate PDF filename
        pdf_filename = f"report_{zip_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        pdf_path = os.path.join(target_path, pdf_filename)
        
        # Create simple PDF with report data (you can enhance this)
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
        
        c = canvas.Canvas(pdf_path, pagesize=letter)
        width, height = letter
        
        # Add title
        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, height - 50, f"RMA Report - {zip_id}")
        
        # Add report data
        y_position = height - 100
        c.setFont("Helvetica", 12)
        
        for key, value in report_data.items():
            if y_position < 50:
                c.showPage()
                y_position = height - 50
            
            c.drawString(50, y_position, f"{key}: {str(value)[:100]}...")
            y_position -= 20
        
        c.save()
        
        return JSONResponse({
            "ok": True, 
            "message": "PDF generated successfully",
            "filename": pdf_filename,
            "path": pdf_path
        })
        
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

@app.get("/report-pdf/{pdf_id}")
def get_pdf_by_id(pdf_id: int, request: Request):
    if not request.session.get("user_id"):
        return JSONResponse({"ok": False, "error": "Not authenticated"}, status_code=401)

    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.execute("""
        SELECT id, zip_id, filename, created_at_utc, client_ts, pdf
        FROM report_pdfs WHERE id = ?
    """, (pdf_id,))
    row = cur.fetchone()
    con.close()

    if not row:
        return JSONResponse(status_code=404, content={"ok": False, "error": "PDF not found"})

    headers = {"Content-Disposition": f'inline; filename="{row[2]}"'}
    return Response(content=row[5], media_type="application/pdf", headers=headers)

@app.get("/api/report-pdf/list")
def list_report_pdfs(
    request: Request,
    ip_address: str = Query(...),  # Made required
    zip_id: str | None = Query(None),
    limit: int = Query(20, ge=1, le=200)
):
    if not request.session.get("user_id"):
        return JSONResponse(status_code=401, content={"ok": False, "error": "Unauthorized"})
    
    # Get the target path using the function
    BASE_TARGET_PATH = get_target_path()
    
    try:
        items = []
        
        if zip_id:
            # List PDFs from specific zip_id folder
            target_path = os.path.join(BASE_TARGET_PATH, ip_address, zip_id)
            
            if not os.path.exists(target_path):
                return JSONResponse(content={"ok": True, "items": []})
            
            files = os.listdir(target_path)
            pdf_files = [f for f in files if f.endswith('.pdf')]
            
            for pdf_file in pdf_files[:limit]:
                pdf_path = os.path.join(target_path, pdf_file)
                stat_info = os.stat(pdf_path)
                
                items.append({
                    "id": pdf_file,  # Using filename as id
                    "zip_id": zip_id,
                    "ip_address": ip_address,
                    "filename": pdf_file,
                    "created_at_utc": datetime.fromtimestamp(stat_info.st_ctime).isoformat(),
                    "client_ts": datetime.fromtimestamp(stat_info.st_mtime).isoformat(),
                    "size_bytes": stat_info.st_size
                })
        else:
            # List PDFs from all zip_id folders under this IP address
            ip_path = os.path.join(BASE_TARGET_PATH, ip_address)
            
            if not os.path.exists(ip_path):
                return JSONResponse(content={"ok": True, "items": []})
            
            # Get all zip_id folders
            zip_folders = [d for d in os.listdir(ip_path) if os.path.isdir(os.path.join(ip_path, d))]
            
            # Collect all PDFs from all zip folders
            all_pdfs = []
            for zip_folder in zip_folders:
                zip_path = os.path.join(ip_path, zip_folder)
                files = os.listdir(zip_path)
                pdf_files = [f for f in files if f.endswith('.pdf')]
                
                for pdf_file in pdf_files:
                    pdf_path = os.path.join(zip_path, pdf_file)
                    stat_info = os.stat(pdf_path)
                    
                    all_pdfs.append({
                        "id": f"{zip_folder}/{pdf_file}",  # Unique id
                        "zip_id": zip_folder,
                        "ip_address": ip_address,
                        "filename": pdf_file,
                        "created_at_utc": datetime.fromtimestamp(stat_info.st_ctime).isoformat(),
                        "client_ts": datetime.fromtimestamp(stat_info.st_mtime).isoformat(),
                        "size_bytes": stat_info.st_size,
                        "mtime": stat_info.st_mtime  # For sorting
                    })
            
            # Sort by modification time (newest first) and limit
            all_pdfs.sort(key=lambda x: x['mtime'], reverse=True)
            items = [dict((k, v) for k, v in pdf.items() if k != 'mtime') for pdf in all_pdfs[:limit]]
        
        return JSONResponse(content={"ok": True, "items": items})
        
    except Exception as e:
        print(f"🔍 Error listing PDFs: {str(e)}")
        return JSONResponse(status_code=500, content={"ok": False, "error": f"Error listing PDFs: {str(e)}"})


@app.get("/api/docker-status")
def docker_status():
    try:
        output = subprocess.check_output(["docker", "ps", "--format", "{{.Names}}"], text=True)
        containers = [line.strip() for line in output.splitlines() if line.strip()]
        return {"running": bool(containers), "containers": containers}
    except Exception as e:
        return {"running": False, "error": str(e)}


@app.get("/")
def root_redirect():
    return JSONResponse({
        "ok": True,
        "message": "RMA Report API is running",
        "auth": "/auth/login",
        "docs": "/docs"
    })

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8043,
        log_level="info",
        lifespan="on",   
    )

