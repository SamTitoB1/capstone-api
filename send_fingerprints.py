"""
Send fingerprint vectors to the Capstone API.

Usage:
    from send_fingerprints import send_batch

    # Include floor_id with each fingerprint
    send_batch([
        {"room": "B7", "floor_id": "floor_1", "vector": {"WAP4": -62, "WAP6": -69, "WAP1": -52, "WAP10": -71}},
        {"room": "C2", "floor_id": "floor_3", "vector": {"WAP6": -60, "WAP10": -45, "WAP1": -67}},
    ])
"""

import requests

API_URL = "http://capstone-api-env.eba-5gngmd8z.us-east-1.elasticbeanstalk.com"


def send_batch(fingerprints: list[dict]) -> str:
    """
    Sends a list of fingerprint dicts to the Beanstalk API.

    Args:
        fingerprints: list of {"room": str, "floor_id": str, "vector": {str: int, ...}}

    Returns:
        batch_id from the API
    """
    payload = {"fingerprints": fingerprints}
    response = requests.post(f"{API_URL}/api/fingerprints", json=payload)
    response.raise_for_status()
    result = response.json()
    print(f"Batch uploaded successfully! batch_id: {result['batch_id']}")
    return result["batch_id"]


# ── Run directly to test with multi-floor sample data ─────────────
if __name__ == "__main__":
    test_data = [
        # Floor 1 rooms
        {"room": "A1", "floor_id": "floor_1", "vector": {"WAP1": -45, "WAP2": -62, "WAP3": -70}},
        {"room": "B3", "floor_id": "floor_1", "vector": {"WAP1": -55, "WAP2": -48, "WAP4": -68}},
        {"room": "C5", "floor_id": "floor_1", "vector": {"WAP2": -60, "WAP3": -42, "WAP5": -71}},
        {"room": "D7", "floor_id": "floor_1", "vector": {"WAP1": -70, "WAP4": -52, "WAP5": -45}},
        # Floor 3 rooms
        {"room": "A2", "floor_id": "floor_3", "vector": {"WAP6": -48, "WAP7": -65, "WAP8": -72}},
        {"room": "B5", "floor_id": "floor_3", "vector": {"WAP6": -55, "WAP8": -50, "WAP9": -67}},
        {"room": "E7", "floor_id": "floor_3", "vector": {"WAP7": -42, "WAP9": -58, "WAP10": -63}},
    ]
    send_batch(test_data)