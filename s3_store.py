import boto3
import json
from datetime import datetime

s3 = boto3.client("s3")
BUCKET = "capstone-telemetry-bucket"
PREFIX = "fingerprints"


def store_fingerprints(fingerprints: list[dict]) -> str:
    """
    Writes a batch of WiFi fingerprints to S3 and updates the manifest.

    Expects: [{"room": "B7", "vector": {"WAP4": -62, "WAP6": -69, ...}}, ...]
    Returns: batch_id string (timestamp-based)
    """
    batch_id = datetime.utcnow().strftime("%Y%m%d_%H%M%S")

    # 1. Write the batch file
    payload = {
        "batch_id": batch_id,
        "created_at": datetime.utcnow().isoformat(),
        "count": len(fingerprints),
        "fingerprints": fingerprints,
    }
    s3.put_object(
        Bucket=BUCKET,
        Key=f"{PREFIX}/{batch_id}.json",
        Body=json.dumps(payload),
        ContentType="application/json",
    )

    # 2. Update the manifest
    try:
        raw = s3.get_object(Bucket=BUCKET, Key=f"{PREFIX}/manifest.json")
        manifest = json.loads(raw["Body"].read())
    except Exception:
        manifest = {"batches": []}

    manifest["batches"].append(
        {
            "batch_id": batch_id,
            "count": len(fingerprints),
            "created_at": datetime.utcnow().isoformat(),
        }
    )
    s3.put_object(
        Bucket=BUCKET,
        Key=f"{PREFIX}/manifest.json",
        Body=json.dumps(manifest),
        ContentType="application/json",
    )

    return batch_id
