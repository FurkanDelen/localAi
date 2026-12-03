"""Quick debug: verify API key loads and auth works before full live test."""
import sys, httpx
from pathlib import Path

env_path = Path(__file__).resolve().parent.parent / ".env"
API_KEY = ""
for line in env_path.read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if line.startswith("AI_API_KEY=") and not line.startswith("#"):
        API_KEY = line.split("=", 1)[1].strip().strip('"').strip("'")
        break

if not API_KEY:
    print("FAIL: AI_API_KEY not found in .env")
    sys.exit(1)

print(f"Key loaded: length={len(API_KEY)}, prefix={API_KEY[:8]}...")

BASE = "http://127.0.0.1:8000"
HEADERS = {"X-API-Key": API_KEY}

# Test 1: health (no auth needed)
r = httpx.get(f"{BASE}/health", timeout=5)
print(f"GET /health -> {r.status_code} version={r.json().get('version')}")

# Test 2: profile (auth needed)
r2 = httpx.get(f"{BASE}/profile", headers=HEADERS, timeout=5)
print(f"GET /profile -> {r2.status_code}")
if r2.status_code == 401:
    print(f"  Auth FAILED: {r2.json()}")
elif r2.status_code == 200:
    print(f"  Auth OK: level={r2.json().get('current_level','?')}")
else:
    print(f"  Unexpected: {r2.text[:100]}")

# Test 3: profile without key (should be 401)
r3 = httpx.get(f"{BASE}/profile", timeout=5)
print(f"GET /profile (no key) -> {r3.status_code} (expected 401)")