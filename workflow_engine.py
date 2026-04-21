import os
import json
from fastapi import APIRouter, HTTPException, Request
from pathlib import Path
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

router = APIRouter()

# Directories
BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
LOCAL_JSON = BASE_DIR / "local_json"
USB_STATE_FILE = BASE_DIR / "usb" / "usb_state.json"

templates = Jinja2Templates(directory=TEMPLATES_DIR)


# === ROUTE: Serve Workflow Page ===
@router.get("/workflow/{zip_id}", response_class=HTMLResponse)
async def serve_workflow_page(request: Request, zip_id: str):
    return templates.TemplateResponse("workflow.html", {"request": request, "zip_id": zip_id})


# === ROUTE: Get Workflow Status (Dynamic) ===
@router.get("/workflow-status")
async def get_workflow_status(zip_id: str):
    folder_path = LOCAL_JSON / zip_id
    if not folder_path.exists():
        raise HTTPException(status_code=404, detail="ZIP ID folder not found")

    # Read current USB status
    usb_bits = "0000"
    if USB_STATE_FILE.exists():
        try:
            with open(USB_STATE_FILE, "r") as f:
                usb_bits = json.load(f).get("usb_bits", "0000")
        except Exception:
            usb_bits = "0000"

    # Inferred dynamic status
    status = {
        "product_loaded": True,
        "usb_plugged": "1" in usb_bits,
        "unit_powered_on": True,
        "can_bootup": bool(list(folder_path.glob("**/psyslog*"))),
        "log_generated": bool(list(folder_path.glob("**/*.log"))) or bool(list(folder_path.glob("**/*.txt"))),
        "logs_collected": (folder_path / "system_summary.json").exists() or (folder_path / "nets_summary.json").exists(),
        "no_kernel_crash": True,
        "validate_rma": False,
        "open_rma_page": False,
        "cannot_open": False,
        "logs_analyzed": False,
        "page_opened": False,
        "run_test": False,
        "rma_pass": False,
        "rca_failure": False,
        "usb_missing": False
    }

    # Promote stages based on completions
    if status["log_generated"]:
        status["validate_rma"] = True
    if status["logs_collected"]:
        status["logs_analyzed"] = True
        status["open_rma_page"] = True
        status["page_opened"] = True
        status["run_test"] = True
        status["rma_pass"] = True

    # Edge inference
    if not status["usb_plugged"]:
        status["usb_missing"] = True
    if not status["open_rma_page"]:
        status["cannot_open"] = True
    if not status["rma_pass"]:
        status["rca_failure"] = True

    # Save to workflow_status.json
    output_path = folder_path / "workflow_status.json"
    try:
        with open(output_path, "w") as f:
            json.dump(status, f, indent=2)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save workflow_status.json: {str(e)}")

    return status
