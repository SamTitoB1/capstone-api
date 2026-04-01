from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from s3_store import store_fingerprints, s3, BUCKET, PREFIX
import json
from datetime import datetime

app = FastAPI(title="Capstone Fingerprint API")

# ── CORS ─────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "https://main.d223wlf6boanzq.amplifyapp.com",
        "https://duopff4d5xx1q.cloudfront.net",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# ── Grid layout: A1–E7 → x,y in meters ──────────────────────────
CELL_WIDTH = 1.724   # meters
CELL_HEIGHT = 1.987   # meters
ROW_MAP = {"A": 0, "B": 1, "C": 2, "D": 3, "E": 4}

def room_to_xy(room: str) -> tuple[float, float]:
    """Convert room label like 'B7' to (x, y) in meters."""
    if len(room) < 2:
        return (0.0, 0.0)
    row_letter = room[0].upper()
    try:
        col = int(room[1:])
    except ValueError:
        return (0.0, 0.0)
    row_idx = ROW_MAP.get(row_letter, 0)
    x = (col - 1) * CELL_WIDTH + CELL_WIDTH / 2   # center of cell
    y = row_idx * CELL_HEIGHT + CELL_HEIGHT / 2     # center of cell
    return (round(x, 3), round(y, 3))


# ── Models ────────────────────────────────────────────────────────
class Fingerprint(BaseModel):
    room: str
    floor_id: str = "floor_1"              # default if not provided
    vector: dict[str, int]

class BatchInput(BaseModel):
    fingerprints: list[Fingerprint]


# ── Helper: get latest batch from S3 ─────────────────────────────
def get_latest_batch() -> dict | None:
    try:
        raw = s3.get_object(Bucket=BUCKET, Key=f"{PREFIX}/manifest.json")
        manifest = json.loads(raw["Body"].read())
        batches = manifest.get("batches", [])
        if not batches:
            return None
        latest_id = batches[-1]["batch_id"]
        raw = s3.get_object(Bucket=BUCKET, Key=f"{PREFIX}/{latest_id}.json")
        return json.loads(raw["Body"].read())
    except Exception:
        return None


# ── /api/health ───────────────────────────────────────────────────
@app.get("/")
def root():
    return {"status": "ok", "service": "capstone-fingerprint-api"}

@app.get("/api/health")
def health():
    s3_ok = False
    try:
        s3.head_object(Bucket=BUCKET, Key=f"{PREFIX}/manifest.json")
        s3_ok = True
    except Exception:
        pass
    return {
        "status": "healthy" if s3_ok else "degraded",
        "s3_connected": s3_ok,
        "timestamp": datetime.utcnow().isoformat(),
    }


# ── /api/anchors — WAPs from latest batch, grouped by floor ──────
@app.get("/api/anchors")
def get_anchors():
    batch = get_latest_batch()
    if not batch:
        return {"anchors": []}

    # Collect unique WAPs with best RSSI and the floor they were seen on
    wap_info: dict[str, dict] = {}
    for fp in batch.get("fingerprints", []):
        floor_id = fp.get("floor_id", "floor_1")
        for wap, rssi in fp.get("vector", {}).items():
            if wap not in wap_info or rssi > wap_info[wap]["rssi"]:
                wap_info[wap] = {"rssi": rssi, "floor_id": floor_id}

    anchors = []
    for wap, info in sorted(wap_info.items()):
        anchors.append({
            "id": wap,
            "label": wap,
            "tech": "WIFI_RSSI",
            "status": "online",
            "rssi": info["rssi"],
            "floor_id": info["floor_id"],
            "lastSeen": batch.get("created_at", datetime.utcnow().isoformat()),
            "firmware": "—",
        })
    return {"anchors": anchors}


# ── /api/tags — rooms from latest batch ───────────────────────────
@app.get("/api/tags")
def get_tags():
    batch = get_latest_batch()
    if not batch:
        return {"tags": []}

    tags = []
    for i, fp in enumerate(batch.get("fingerprints", [])):
        room = fp.get("room", f"unknown_{i}")
        floor_id = fp.get("floor_id", "floor_1")
        x, y = room_to_xy(room)
        tags.append({
            "id": f"tag_{floor_id}_{room}",
            "label": f"Device in {room}",
            "tech": "WIFI_RSSI",
            "status": "online",
            "position": {"x": x, "y": y},
            "floor_id": floor_id,
            "room_id": room,
            "location_id": "canal_building",
            "confidence": 0.85,
            "lastSeen": batch.get("created_at", datetime.utcnow().isoformat()),
            "batteryPct": 100,
            "firmware": "—",
            "scan_number": i + 1,
        })
    return {"tags": tags}


# ── /api/positions — map positions from latest batch ──────────────
@app.get("/api/positions")
def get_positions():
    batch = get_latest_batch()
    if not batch:
        return {"devices": []}

    devices = []
    for i, fp in enumerate(batch.get("fingerprints", [])):
        room = fp.get("room", f"unknown_{i}")
        floor_id = fp.get("floor_id", "floor_1")
        vector = fp.get("vector", {})
        x, y = room_to_xy(room)

        devices.append({
            "device_id": f"tag_{floor_id}_{room}",
            "location_id": "canal_building",
            "floor_id": floor_id,
            "room_id": room,
            "x": x,
            "y": y,
            "confidence": 0.85,
            "timestamp": batch.get("created_at", datetime.utcnow().isoformat()),
            "rssi_vector": vector,
            "scan_number": i + 1,
        })
    return {"devices": devices}


# ── WRITE: store a batch of fingerprints ──────────────────────────
@app.post("/api/fingerprints")
def create_batch(batch: BatchInput):
    data = [fp.model_dump() for fp in batch.fingerprints]
    batch_id = store_fingerprints(data)
    return {"status": "ok", "batch_id": batch_id}


# ── READ: list all available batches ──────────────────────────────
@app.get("/api/fingerprints")
def list_batches():
    try:
        raw = s3.get_object(Bucket=BUCKET, Key=f"{PREFIX}/manifest.json")
        return json.loads(raw["Body"].read())
    except Exception:
        return {"batches": []}


# ── READ: get a single batch by ID ───────────────────────────────
@app.get("/api/fingerprints/{batch_id}")
def get_batch(batch_id: str):
    try:
        raw = s3.get_object(Bucket=BUCKET, Key=f"{PREFIX}/{batch_id}.json")
        return json.loads(raw["Body"].read())
    except Exception:
        raise HTTPException(status_code=404, detail="Batch not found")