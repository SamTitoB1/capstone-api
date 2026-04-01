from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from s3_store import store_fingerprints, s3, BUCKET, PREFIX
import json

app = FastAPI(title="Capstone Fingerprint API")

# ── CORS ─────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",                          # local React dev
        "https://main.d223wlf6boanzq.amplifyapp.com",    # Amplify production
        "https://duopff4d5xx1q.cloudfront.net",           # CloudFront
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# ── Models ────────────────────────────────────────────────────────
class Fingerprint(BaseModel):
    room: str
    vector: dict[str, int]   # {"WAP4": -62, "WAP6": -69, ...}

class BatchInput(BaseModel):
    fingerprints: list[Fingerprint]


# ── Health check ──────────────────────────────────────────────────
@app.get("/")
def health():
    return {"status": "ok", "service": "capstone-fingerprint-api"}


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
