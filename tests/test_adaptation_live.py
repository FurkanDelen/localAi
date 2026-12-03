# tests/test_adaptation_live.py
# Live HTTP tests for profile-driven adaptation (Milestone A / v0.5.0)
import sys, json, time, httpx
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

BASE = "http://127.0.0.1:8000"

# Load API key from .env — key name is AI_API_KEY
_env_path = Path(__file__).resolve().parent.parent / ".env"
API_KEY = ""
if _env_path.exists():
    for line in _env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("AI_API_KEY=") and not line.startswith("#"):
            API_KEY = line.split("=", 1)[1].strip().strip('"').strip("'")
            break

if not API_KEY:
    print("ERROR: AI_API_KEY not found in .env file.")
    print(f"  Looked in: {_env_path}")
    print("  Add a line like: AI_API_KEY=your_key_here")
    sys.exit(1)

HEADERS = {"X-API-Key": API_KEY, "Content-Type": "application/json"}
PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"
results: list[tuple[str, bool, str]] = []

def check(name, condition, detail=""):
    results.append((name, condition, detail))
    print(f"  {PASS if condition else FAIL}  {name}" + (f"  [{detail}]" if detail else ""))

def get(path):
    return httpx.get(f"{BASE}{path}", headers=HEADERS, timeout=10).json()

def post(path, body, timeout=300):
    return httpx.post(f"{BASE}{path}", headers=HEADERS, json=body, timeout=timeout).json()

print("\n" + "="*60)
print("Adaptation Live Tests v0.5.0")
print("="*60)

# Pre-flight
print("\n[0] Health check")
try:
    h = get("/health")
    check("server reachable", h.get("status") == "ok", h.get("version","?"))
    check("version 0.5.0", h.get("version") == "0.5.0", h.get("version","?"))
except Exception as e:
    print(f"  {FAIL}  server not reachable: {e}"); sys.exit(1)

# Profile setup
print("\n[setup] Set B1 profile")
post("/profile", {"current_level":"B1","target_level":"C1","native_language":"Turkish",
    "preferred_topics":["technology","education"],"weak_areas":["articles","phrasal verbs"]})
profile = get("/profile")
check("profile level = B1", profile.get("current_level") == "B1")
baseline = profile.get("total_readings_generated", 0)
print(f"  baseline total_readings_generated = {baseline}")

# Test 1
print("\n[1] POST /generate-reading {} — profile-only")
r1 = post("/generate-reading", {})
check("no error", "detail" not in r1, r1.get("detail",""))
adp = r1.get("adaptation", {})
check("adaptation present", bool(adp))
check("profile_used=True", adp.get("profile_used") is True)
check("level=B1", adp.get("effective_level") == "B1", adp.get("effective_level","?"))
check("topic from profile", adp.get("selected_topic") in ["technology","education"], adp.get("selected_topic","?"))
check("title present", bool(r1.get("title")), str(r1.get("title",""))[:40])
check("text present", len(r1.get("text","")) > 50)

# Test 2
print("\n[2] POST /generate-reading {level:A2, word_count:100} — manual level")
r2 = post("/generate-reading", {"level": "A2", "word_count": 100})
check("no error", "detail" not in r2, r2.get("detail",""))
adp2 = r2.get("adaptation", {})
check("effective_level=A2 (manual wins)", adp2.get("effective_level") == "A2", adp2.get("effective_level","?"))
check("profile_used=True", adp2.get("profile_used") is True)
check("title present", bool(r2.get("title")))
check("text present", len(r2.get("text","")) > 50)

# Test 3
print("\n[3] POST /generate-reading {level:C1, word_count:100} — C1 override")
r3 = post("/generate-reading", {"level": "C1", "word_count": 100})
check("no error", "detail" not in r3, r3.get("detail",""))
adp3 = r3.get("adaptation", {})
check("effective_level=C1", adp3.get("effective_level") == "C1", adp3.get("effective_level","?"))
check("title present", bool(r3.get("title")))

# Test 4
print("\n[4] POST /generate-reading {level:B2, topic:space, word_count:80}")
r4 = post("/generate-reading", {"level": "B2", "topic": "space exploration", "word_count": 80})
check("no error", "detail" not in r4, r4.get("detail",""))
adp4 = r4.get("adaptation", {})
check("effective_level=B2", adp4.get("effective_level") == "B2")
check("topic=space exploration", adp4.get("selected_topic") == "space exploration", adp4.get("selected_topic","?"))

# Test 5 — empty profile + manual level
print("\n[5] Reset profile, then {level:A1, word_count:60}")
post("/profile/reset", {})
r5 = post("/generate-reading", {"level": "A1", "word_count": 60})
check("no error", "detail" not in r5, r5.get("detail",""))
adp5 = r5.get("adaptation", {})
check("effective_level=A1 after reset", adp5.get("effective_level") == "A1", adp5.get("effective_level","?"))
check("title present", bool(r5.get("title")))

# Restore profile
post("/profile", {"current_level":"B1","preferred_topics":["technology","education"],"weak_areas":["articles","phrasal verbs"]})

# Test 6 — stats increment
print("\n[6] Stats increment check")
pa = get("/profile")
new_readings = pa.get("total_readings_generated", 0)
print(f"  total_readings_generated: {baseline} → {new_readings}")
check("incremented", new_readings > baseline, f"{baseline} → {new_readings}")

# Summary
print("\n" + "="*60)
passed = sum(1 for _, ok, _ in results if ok)
failed = sum(1 for _, ok, _ in results if not ok)
print(f"RESULTS: {passed} passed, {failed} failed out of {len(results)}")
if failed:
    print("\nFailed:")
    for name, ok, detail in results:
        if not ok:
            print(f"  FAIL  {name}  {detail}")
print("="*60)
sys.exit(0 if failed == 0 else 1)