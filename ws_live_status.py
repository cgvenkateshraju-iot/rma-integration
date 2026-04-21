#!/usr/bin/env python3
import json, asyncio, os, time
from pathlib import Path
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()

BASE_DIR = Path(__file__).resolve().parent
HOT_TRANSFER_DIR = BASE_DIR / "hot_transfer"
FOOTPRINTS_FILE = HOT_TRANSFER_DIR / "footprints.json"
TRANSFER_HISTORY_FILE = HOT_TRANSFER_DIR / "transfer_history.json"

# --- Helper: load files safely ---
def read_json(path: Path):
    if not path.exists():
        return {} if path.name == "footprints.json" else []
    try:
        with open(path, "r") as f:
            return json.load(f)
    except Exception:
        return {} if path.name == "footprints.json" else []


# --- Helper: get snapshot to send over WebSocket ---
def build_snapshot():
    footprints = read_json(FOOTPRINTS_FILE)
    history = read_json(TRANSFER_HISTORY_FILE)

    # Map up to 10 folder entries to USB "slots"
    usb_state = []
    if footprints:
        folders = list(footprints.keys())[:10] 
        for folder in folders:
            meta = footprints[folder]
            usb_state.append({
                "folder": folder,
                "mac": meta.get("mac"),
                "ip": meta.get("ip")
        })

    return {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "usb_state": usb_state,
        "footprints": footprints,
        "history": history
    }



@router.websocket("/ws/live")
async def live_status_ws(websocket: WebSocket):
    await websocket.accept()
    print("[WS] Client connected for live status stream")

    last_state = None

    try:
        while True:
            data = build_snapshot()

            # compare hash to avoid spamming same content
            current_hash = hash(json.dumps(data, sort_keys=True, default=str))
            # current_hash = hash(json.dumps(data, sort_keys=True))
            if current_hash != last_state:
                await websocket.send_json(data)
                last_state = current_hash

            await asyncio.sleep(2)  # update interval (2 seconds)
    except WebSocketDisconnect:
        print("[WS] Client disconnected")
    except Exception as e:
        print(f"[WS] Error: {e}")
        await websocket.close()


