# routes/usb_cleanup.py
import os, re, stat, shutil
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from utils.auth_guard import login_required

router = APIRouter(tags=["usb-cleanup"])

# --- configurable paths ---
_USB_ROOT_DIR: str | None = None
_LOCAL_REPORTS_DIR: str | None = None

def set_usb_root_dir(p: str):
    global _USB_ROOT_DIR
    _USB_ROOT_DIR = p

def set_local_reports_dir(p: str):
    global _LOCAL_REPORTS_DIR
    _LOCAL_REPORTS_DIR = p

# --- helpers ---
def _get_usb_mount_points():
    if not _USB_ROOT_DIR:
        return []
    return [
        os.path.join(_USB_ROOT_DIR, d)
        for d in os.listdir(_USB_ROOT_DIR)
        if os.path.isdir(os.path.join(_USB_ROOT_DIR, d))
    ]

def _is_valid_zip_folder(name: str) -> bool:
    return re.fullmatch(r"\d{12}", name.strip()) is not None

def _find_mount_for_path(path: str):
    best = (None, None)
    best_len = -1
    try:
        with open("/proc/mounts", "r") as f:
            for line in f:
                parts = line.split()
                if len(parts) < 4:
                    continue
                mnt, opts = parts[1], parts[3]
                if path.startswith(mnt) and len(mnt) > best_len:
                    best = (mnt, opts)
                    best_len = len(mnt)
    except Exception as e:
        print(f"⚠️ Could not read /proc/mounts: {e}", flush=True)
    return best

def _is_mount_readonly(path: str) -> bool:
    mnt, opts = _find_mount_for_path(path)
    if mnt and opts:
        print(f"🔎 mount for {path}: {mnt} opts={opts}", flush=True)
    return bool(opts and "ro" in opts.split(","))

def _rmtree_force(path: str):
    def onerror(func, p, exc_info):
        try:
            os.chmod(p, stat.S_IWUSR | stat.S_IREAD | stat.S_IEXEC)
            func(p)
        except Exception:
            raise
    shutil.rmtree(path, onerror=onerror)

# --- core cleanup ---
def cleanup_usb_log_folders():
    if not _USB_ROOT_DIR or not _LOCAL_REPORTS_DIR:
        return {"ok": False, "error": "USB root or local_json dir not configured"}

    mounts = _get_usb_mount_points()
    print(f"🧽 USB cleanup starting. Mounts: {mounts}", flush=True)

    removed = 0
    skipped = 0
    ro_skipped = 0
    not_processed = 0
    deleted_paths: list[str] = []

    for mount in mounts:
        try:
            if _is_mount_readonly(mount):
                print(f"⛔ Skipping '{mount}' — filesystem is read-only.", flush=True)
                ro_skipped += 1
                continue

            for name in os.listdir(mount):
                full_path = os.path.join(mount, name)
                if not os.path.isdir(full_path) or not _is_valid_zip_folder(name):
                    continue

                local_dir = os.path.join(_LOCAL_REPORTS_DIR, name)
                processed_ok = (
                    os.path.isdir(local_dir) and
                    os.path.exists(os.path.join(local_dir, "system_summary.json"))
                )
                if not processed_ok:
                    not_processed += 1
                    print(f"⏭️  Skip (not processed yet): {full_path}", flush=True)
                    continue

                try:
                    _rmtree_force(full_path)
                    removed += 1
                    deleted_paths.append(full_path)
                    print(f"✅ Deleted USB log folder: {full_path}", flush=True)
                except OSError as oe:
                    if getattr(oe, "errno", None) == 30 or "Read-only file system" in str(oe):
                        ro_skipped += 1
                        print(f"⛔ Read-only filesystem, cannot delete: {full_path}", flush=True)
                    else:
                        skipped += 1
                        print(f"⚠️ Failed to delete {full_path}: {oe}", flush=True)

        except Exception as me:
            skipped += 1
            print(f"⚠️ Error scanning mount {mount}: {me}", flush=True)

    summary = {
        "ok": True,
        "removed": removed,
        "skipped": skipped,
        "ro_skipped": ro_skipped,
        "not_processed": not_processed,
        "deleted": deleted_paths,
    }
    print(f"🧽 USB cleanup finished: {summary}", flush=True)
    return summary

# --- routes ---
@router.post("/admin/cleanup-usb", status_code=status.HTTP_200_OK, dependencies=[Depends(login_required)])
def admin_cleanup_usb():
    result = cleanup_usb_log_folders()
    return JSONResponse(content=result)

@router.get("/debug/mounts", dependencies=[Depends(login_required)])
def debug_mounts():
    out = []
    try:
        with open("/proc/mounts", "r") as f:
            for line in f:
                parts = line.split()
                if len(parts) < 4:
                    continue
                dev, mnt, fstype, opts = parts[0], parts[1], parts[2], parts[3]
                if mnt == "/media" or mnt.startswith("/media/"):
                    out.append({"dev": dev, "mountpoint": mnt, "fstype": fstype, "opts": opts})
    except Exception as e:
        out.append({"error": str(e)})

    mounts = _get_usb_mount_points()
    annotated = []
    for m in mounts:
        annotated.append({
            "path": m,
            "exists": os.path.isdir(m),
            "readonly": _is_mount_readonly(m),
            "children": [d for d in os.listdir(m) if os.path.isdir(os.path.join(m, d))]
        })
    return {"proc_mounts_media": out, "usb_ro_view": annotated}
