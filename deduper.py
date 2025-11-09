import hashlib, json
def record_fingerprint(rec: dict) -> str:
    keep = {k: rec.get(k) for k in ("make","model","year","variant")}
    keep["fluids"] = rec.get("fluids") or {}
    keep["tyres"] = rec.get("tyres") or {}
    blob = json.dumps(keep, sort_keys=True, separators=(',',':'))
    return hashlib.sha256(blob.encode()).hexdigest()
