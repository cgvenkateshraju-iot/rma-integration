# routes/history.py
from fastapi import APIRouter, Request, Query
from fastapi.responses import JSONResponse
import sqlite3, os, json
from datetime import datetime

router = APIRouter(tags=["history"])

_DB_PATH: str | None = None
_LOCAL_REPORTS_DIR: str | None = None

def set_db_path(p: str):
    """Set absolute path to the sqlite DB (logs.db)."""
    global _DB_PATH
    _DB_PATH = p

def set_local_reports_dir(p: str):
    """Set absolute path to local_json/ directory."""
    global _LOCAL_REPORTS_DIR
    _LOCAL_REPORTS_DIR = p

# --- DB bootstrap ---
def ensure_pdf_table(db_path: str):
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS report_pdfs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zip_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            created_at_utc TEXT NOT NULL,
            client_ts TEXT,
            pdf BLOB NOT NULL,
            product TEXT,
            serial_number TEXT,
            sys_timestamp TEXT,
            status_icon TEXT,
            reason TEXT,
            reset_note TEXT,
            archived INTEGER DEFAULT 0,
            deleted INTEGER DEFAULT 0
        )
    """)
    # Add columns if missing
    for col in [
        ("product", "TEXT"),
        ("serial_number", "TEXT"),
        ("sys_timestamp", "TEXT"),
        ("status_icon", "TEXT"),
        ("reason", "TEXT"),
        ("reset_note", "TEXT"),
        ("archived", "INTEGER DEFAULT 0"),
        ("deleted", "INTEGER DEFAULT 0"),
    ]:
        try:
            cur.execute(f"ALTER TABLE report_pdfs ADD COLUMN {col[0]} {col[1]}")
        except sqlite3.OperationalError:
            pass
    cur.execute("CREATE INDEX IF NOT EXISTS idx_report_pdfs_zip ON report_pdfs(zip_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_report_pdfs_archived ON report_pdfs(archived)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_report_pdfs_deleted ON report_pdfs(deleted)")
    con.commit()
    con.close()

def ensure_report_history_table(db_path: str):
    # retained for compatibility
    pass

# ---------- helpers ----------
def _cfg_error_json():
    return JSONResponse(
        status_code=500,
        content={"ok": False, "error": "History service is not configured (DB path or local_json not set)."},
    )

def _load_json(zip_id: str, name: str):
    if not _LOCAL_REPORTS_DIR:
        return {}
    p = os.path.join(_LOCAL_REPORTS_DIR, zip_id, name)
    try:
        with open(p, "r") as f:
            return json.load(f)
    except Exception:
        return {}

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

def _enrich_from_local(zip_id: str):
    """Fallback metadata from local_json files."""
    system   = _load_json(zip_id, "system_summary.json")
    combined = _load_json(zip_id, "device_combined_summary.json")
    sysinfo  = _load_json(zip_id, "sysinfo_summary.json")
    cert     = _load_json(zip_id, "certificate_flag.json")
    chip     = _load_json(zip_id, "chip_status.json")

    product = _first(
        system.get("Product Type") if isinstance(system, dict) else None,
        system.get("model") if isinstance(system, dict) else None,
        combined.get("Product Type") if isinstance(combined, dict) else None,
        combined.get("model") if isinstance(combined, dict) else None,
        combined.get("Device Model") if isinstance(combined, dict) else None,
        "—"
    )
    serial = _first(sysinfo.get("FSAN S/N") if isinstance(sysinfo, dict) else None, "—")
    reset  = _first(
        system.get("Factory RESET") if isinstance(system, dict) else None,
        combined.get("Factory RESET") if isinstance(combined, dict) else None,
        "—"
    )

    ts_raw = _first(
        system.get("Generated Timestamp") if isinstance(system, dict) else None,
        combined.get("Generated Timestamp") if isinstance(combined, dict) else None,
    )
    def _fmt_ts(ts):
        if isinstance(ts, (int, float)):
            return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
        return ts if isinstance(ts, str) and ts.strip() else None
    sys_ts = _fmt_ts(ts_raw) or "—"

    display_certificate = cert.get("display_certificate", None) if isinstance(cert, dict) else None
    status_icon = "✅" if display_certificate is True else ("❌" if display_certificate is False else "—")
    reason = _first(
        cert.get("fail_reason") if isinstance(cert, dict) else None,
        cert.get("reason") if isinstance(cert, dict) else None,
        "—"
    )
    if reason in ("—", "", None) and isinstance(chip, dict):
        for comp, info in chip.items():
            try:
                if not info.get("status", True):
                    reason = info.get("context") or f"{comp} failed"
                    break
            except Exception:
                continue

    return {
        "product": product,
        "serial_number": serial,
        "reset_note": reset,
        "sys_timestamp": sys_ts,
        "status_icon": status_icon,
        "reason": reason,
    }

def _query_pdfs(zip_id: str | None, limit: int, archived: int|None=None,
                deleted: int|None=0, sort: str="desc"):
    if not _DB_PATH:
        raise RuntimeError("DB path not set; call history.set_db_path()")
    con = sqlite3.connect(_DB_PATH)
    cur = con.cursor()

    sql = """
        SELECT id, zip_id, filename, created_at_utc, client_ts, length(pdf) as size,
               product, serial_number, sys_timestamp, status_icon, reason, reset_note,
               archived, deleted
        FROM report_pdfs
        WHERE 1=1
    """
    params = []
    if zip_id:
        sql += " AND zip_id=?"
        params.append(zip_id)
    if archived is not None:
        sql += " AND archived=?"
        params.append(archived)
    if deleted is not None:
        sql += " AND deleted=?"
        params.append(deleted)

    order = "DESC" if sort.lower() == "desc" else "ASC"
    sql += f" ORDER BY datetime(created_at_utc) {order} LIMIT ?"
    params.append(limit)

    cur.execute(sql, tuple(params))
    rows = cur.fetchall()
    con.close()
    return rows

def _row_to_item(row):
    (pdf_id, zip_id, filename, created_at_utc, client_ts, size,
     db_product, db_serial, db_sys_ts, db_status, db_reason, db_reset,
     archived, deleted) = row
    item = {
        "pdf_id": pdf_id,
        "zip_id": zip_id,
        "filename": filename,
        "created_at_utc": created_at_utc,
        "client_ts": client_ts,
        "size_bytes": int(size) if size else None,
        "product": db_product or "—",
        "serial_number": db_serial or "—",
        "sys_timestamp": db_sys_ts or created_at_utc,
        "status_icon": db_status or "—",
        "reason": db_reason or "—",
        "reset_note": db_reset or "—",
        "archived": bool(archived),
        "deleted": bool(deleted),
    }
    # Fallback enrich
    if any(v in (None, "", "—") for v in
           [item["product"], item["serial_number"], item["sys_timestamp"],
            item["status_icon"], item["reason"], item["reset_note"]]):
        enrich = _enrich_from_local(zip_id)
        for k in ["product","serial_number","sys_timestamp","status_icon","reason","reset_note"]:
            if item.get(k) in (None,"","—"):
                item[k] = enrich.get(k) or item.get(k) or "—"
    return item

# ---------- endpoints ----------
@router.get("/api/report-history/list")
def list_history(request: Request,
                 zip_id: str,
                 limit: int = Query(100, ge=1, le=2000),
                 archived: int|None = Query(None),
                 sort: str = Query("desc", regex="^(asc|desc)$")):
    if not request.session.get("user_id"):
        return JSONResponse(status_code=401, content={"ok": False, "error": "Unauthorized"})
    rows = _query_pdfs(zip_id, limit, archived=archived, sort=sort)
    return {"ok": True, "items": [_row_to_item(r) for r in rows]}

@router.get("/api/report-history/list-all")
def list_all_history(request: Request,
                     limit: int = Query(1000, ge=1, le=5000),
                     archived: int|None = Query(None),
                     sort: str = Query("desc", regex="^(asc|desc)$")):
    if not request.session.get("user_id"):
        return JSONResponse(status_code=401, content={"ok": False, "error": "Unauthorized"})
    rows = _query_pdfs(None, limit, archived=archived, sort=sort)
    return {"ok": True, "items": [_row_to_item(r) for r in rows]}

@router.get("/api/report-history/latest")
def latest_history(request: Request,
                   zip_id: str = Query(...)):
    if not request.session.get("user_id"):
        return JSONResponse(status_code=401, content={"ok": False, "error": "Unauthorized"})
    rows = _query_pdfs(zip_id, limit=1)
    if not rows:
        return JSONResponse(status_code=404, content={"ok": False, "error": "No history for this zip_id"})
    return {"ok": True, "item": _row_to_item(rows[0])}

# --- mark archive/unarchive/delete ---
@router.post("/api/report-history/archive/{pdf_id}")
def archive_report(pdf_id: int, request: Request):
    if not request.session.get("user_id"):
        return {"ok": False, "error": "Unauthorized"}
    con = sqlite3.connect(_DB_PATH); cur = con.cursor()
    cur.execute("UPDATE report_pdfs SET archived=1 WHERE id=?", (pdf_id,))
    con.commit(); con.close()
    return {"ok": True, "pdf_id": pdf_id, "archived": True}

@router.post("/api/report-history/unarchive/{pdf_id}")
def unarchive_report(pdf_id: int, request: Request):
    if not request.session.get("user_id"):
        return {"ok": False, "error": "Unauthorized"}
    con = sqlite3.connect(_DB_PATH); cur = con.cursor()
    cur.execute("UPDATE report_pdfs SET archived=0 WHERE id=?", (pdf_id,))
    con.commit(); con.close()
    return {"ok": True, "pdf_id": pdf_id, "archived": False}

@router.delete("/api/report-history/delete/{pdf_id}")
def delete_report(pdf_id: int, request: Request, permanent: bool = Query(True)):
    if not request.session.get("user_id"):
        return {"ok": False, "error": "Unauthorized"}
    con = sqlite3.connect(_DB_PATH)
    cur = con.cursor()
    cur.execute("DELETE FROM report_pdfs WHERE id=?", (pdf_id,))
    con.commit()
    con.close()
    return {"ok": True, "pdf_id": pdf_id, "deleted": True, "permanent": True}

