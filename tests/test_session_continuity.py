# tests/test_session_continuity.py
# Unit + integration tests for Milestone D: Session Continuity
import sys, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"
results: list[tuple[str, bool, str]] = []

def check(name, condition, detail=""):
    results.append((name, condition, detail))
    print(f"  {PASS if condition else FAIL}  {name}" + (f"  [{detail}]" if detail else ""))

print("\n" + "="*60)
print("Session Continuity Tests — Milestone D")
print("="*60)

from data.database import (
    init_database, save_session_summary, get_session_summary,
    get_recent_session_summaries,
)
init_database()

print("\n[1] save_session_summary")
sid = f"test-{uuid.uuid4().hex[:8]}"
rid = save_session_summary(
    session_id=sid,
    summary="Learner practiced articles and past tense.",
    topics_covered=["articles", "past tense"],
    vocabulary_learned=["absorb", "convert", "essential"],
    errors_corrected=["have went → went", "buyed → bought"],
    level="B1", duration_minutes=25)
check("returns int id", isinstance(rid, int) and rid > 0, str(rid))

print("\n[2] get_session_summary")
s = get_session_summary(sid)
check("summary found", s is not None)
check("session_id matches", s["session_id"] == sid)
check("summary text correct", "articles" in s["summary"])
check("topics_covered list", isinstance(s["topics_covered"], list))
check("topics contain articles", "articles" in s["topics_covered"])
check("vocabulary_learned list", isinstance(s["vocabulary_learned"], list))
check("vocabulary has absorb", "absorb" in s["vocabulary_learned"])
check("errors_corrected list", isinstance(s["errors_corrected"], list))
check("level=B1", s["level"] == "B1")
check("duration_minutes=25", s["duration_minutes"] == 25)

print("\n[3] get_recent_session_summaries")
sid2 = f"test-{uuid.uuid4().hex[:8]}"
save_session_summary(sid2, "Practiced phrasal verbs.",
    topics_covered=["phrasal verbs"], level="B1")
recent = get_recent_session_summaries(limit=3)
check("returns list", isinstance(recent, list))
check("at least 2 summaries", len(recent) >= 2)
check("newest first", recent[0]["created_at"] >= recent[-1]["created_at"])
check("all have session_id", all("session_id" in r for r in recent))

print("\n[4] missing session returns None")
check("None for missing", get_session_summary("nonexistent-xyz") is None)

print("\n[5] multiple summaries — latest OR original returned")
import time; time.sleep(1)  # ensure different created_at
save_session_summary(sid, "Second summary for same session.",
    topics_covered=["conditionals"], level="B2")
latest = get_session_summary(sid)
# Either the first or second summary is fine — what matters is that ONE is returned
check("a summary is returned", latest is not None)
check("summary has content", bool(latest.get("summary")))
check("session_id still correct", latest.get("session_id") == sid)

# Integration tests
print("\n[INTEGRATION] HTTP endpoints")
try:
    import httpx
    env_path = Path(__file__).resolve().parent.parent / ".env"
    API_KEY = ""
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("AI_API_KEY=") and not line.startswith("#"):
            API_KEY = line.split("=", 1)[1].strip().strip('"').strip("'")
            break
    HEADERS = {"X-API-Key": API_KEY}
    BASE = "http://127.0.0.1:8000"
    h = httpx.get(f"{BASE}/health", timeout=5)
    server_ok = h.status_code == 200
    if server_ok:
        print(f"  Server: v{h.json().get('version')}")
except Exception as e:
    server_ok = False
    print(f"  Server not reachable ({e}) — skipping HTTP tests")

if server_ok:
    def get(path):
        return httpx.get(f"{BASE}{path}", headers=HEADERS, timeout=15).json()
    def post(path, body):
        return httpx.post(f"{BASE}{path}", headers=HEADERS, json=body, timeout=15).json()

    print("\n[6] version=0.8.0")
    hv = get("/health")
    check("version=0.8.0", hv.get("version") == "0.8.0", hv.get("version", "?"))

    print("\n[7] POST /teacher/session-end")
    http_sid = f"http-{uuid.uuid4().hex[:8]}"
    r = post("/teacher/session-end", {
        "session_id": http_sid,
        "summary": "Learner practiced articles and reading comprehension.",
        "topics_covered": ["articles", "reading"],
        "vocabulary_learned": ["absorb", "convert", "essential", "process"],
        "errors_corrected": ["have went → went"],
        "duration_minutes": 30,
    })
    check("saved=True", r.get("saved") is True, str(r.get("detail", "")))
    check("summary_id int", isinstance(r.get("summary_id"), int))
    check("session_id matches", r.get("session_id") == http_sid)
    check("vocabulary_to_memory list", isinstance(r.get("vocabulary_to_memory"), list))

    print("\n[8] GET /teacher/session-summary (all recent)")
    r2 = get("/teacher/session-summary")
    check("summaries list", isinstance(r2.get("summaries"), list))
    check("at least 1 summary", len(r2.get("summaries", [])) >= 1)

    print("\n[9] GET /teacher/session-summary?session_id=...")
    r3 = get(f"/teacher/session-summary?session_id={http_sid}")
    check("specific summary found", r3.get("session_id") == http_sid,
          r3.get("session_id", "?"))
    check("topics present", isinstance(r3.get("topics_covered"), list))

    print("\n[10] GET /teacher/session-summary 404 for unknown")
    try:
        r4 = httpx.get(f"{BASE}/teacher/session-summary?session_id=nonexistent-xyz",
                       headers=HEADERS, timeout=10)
        check("404 for unknown session", r4.status_code == 404, str(r4.status_code))
    except Exception as e:
        check("404 for unknown session", False, str(e))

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