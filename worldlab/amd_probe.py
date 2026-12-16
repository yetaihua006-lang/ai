"""Read-only AMD Radeon Token Factory inventory probe. No inference calls."""
import json
import os
import urllib.request
import urllib.error

BASE = "https://developer.amd.com.cn/radeon/api/v1"

def main():
    key = os.environ.get("AMD_API_KEY")
    if not key:
        raise SystemExit("AMD_API_KEY is missing")
    for path in ("models", "models/utilization", "usage"):
        req = urllib.request.Request(BASE + "/" + path,
            headers={"Authorization": "Bearer " + key, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.load(resp)
            if path == "models":
                models = data.get("data", []) if isinstance(data, dict) else data
                print(json.dumps({"endpoint": path, "count": len(models),
                    "models": [{"id": m.get("id"), "free": m.get("free")} for m in models if isinstance(m, dict)]}, ensure_ascii=False))
            else:
                # Do not publish account-specific quota data or arbitrary response bodies.
                print(json.dumps({"endpoint": path, "status": "ok",
                    "fields": list(data) if isinstance(data, dict) else ["array"]}))
        except urllib.error.HTTPError as exc:
            print(json.dumps({"endpoint": path, "status": exc.code}))
            if exc.code in (401, 403, 429):
                break
        except (OSError, ValueError):
            print(json.dumps({"endpoint": path, "status": "unavailable"}))
            break

if __name__ == "__main__":
    main()
