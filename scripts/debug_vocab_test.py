import sys, httpx
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

env_path = Path(__file__).resolve().parent.parent / ".env"
API_KEY = ""
for line in env_path.read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if line.startswith("AI_API_KEY=") and not line.startswith("#"):
        API_KEY = line.split("=", 1)[1].strip().strip('"').strip("'")
        break

print(f"API_KEY found: {bool(API_KEY)}, len: {len(API_KEY)}")
HEADERS = {"X-API-Key": API_KEY}

r = httpx.get("http://127.0.0.1:8000/health", timeout=5)
print(f"health: {r.status_code} v{r.json().get('version')}")

r2 = httpx.get("http://127.0.0.1:8000/vocabulary/stats", headers=HEADERS, timeout=5)
print(f"vocab/stats: {r2.status_code} {r2.text[:100]}")

r3 = httpx.post("http://127.0.0.1:8000/vocabulary/add", headers=HEADERS,
                json={"word": "debug_test", "cefr_level": "B1", "source": "debug"}, timeout=5)
print(f"vocab/add: {r3.status_code} {r3.text[:100]}")