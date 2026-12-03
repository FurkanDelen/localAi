# tests/test_progress.py
# Unit + integration tests for Milestone B: Learning Progress Tracking
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"
results: list[tuple[str, bool, str]] = []

def check(name, condition, detail=""):
    results.append((name, condition, detail))
    print(f"  {PASS if condition else FAIL}  {name}" + (f"  [{detail}]" if detail else ""))

print("\n" + "="*60)
print("Progress Tracking Tests — Milestone B")
print("="*60)

from data.database import (
    init_database, save_assessment_result, get_assessment_history,
    get_progress_stats, detect_weak_areas_from_assessments,
    update_weak_areas_from_progress, get_learner_profile, update_learner_profile,
)
init_database()

print("\n[1] save_assessment_result")
rid = save_assessment_result(
    level="B1", grammar_score=2, vocabulary_score=1, total_score=3,
    error_areas=["articles", "past simple"], source="test")
check("returns int id", isinstance(rid, int) and rid > 0, str(rid))
rid2 = save_assessment_result(
    level="B1", grammar_score=1, vocabulary_score=2, total_score=3,
    error_areas=["articles", "conditional"], source="test")
rid3 = save_assessment_result(
    level="B1", grammar_score=3, vocabulary_score=2, total_score=5,
    error_areas=[], source="test")
check("multiple saves work", rid2 > 0 and rid3 > 0)

print("\n[2] get_assessment_history")
history = get_assessment_history(limit=10)
check("returns list", isinstance(history, list))
check("contains recent entry", any(r["id"] == rid for r in history))
check("error_areas is list", all(isinstance(r["error_areas"], list) for r in history))
check("score_pct computed", any(r["score_pct"] is not None for r in history))
entry = next((r for r in history if r["id"] == rid), None)
check("score_pct=0.6 for 3/5", entry and abs(entry["score_pct"] - 0.6) < 0.01,
      str(entry["score_pct"] if entry else "?"))

print("\n[3] detect_weak_areas_from_assessments")
save_assessment_result(level="B1", grammar_score=1, vocabulary_score=1, total_score=2,
    error_areas=["articles", "prepositions"], source="test")
weak = detect_weak_areas_from_assessments(min_occurrences=2)
check("returns list", isinstance(weak, list))
check("articles detected (3x)", "articles" in weak, str(weak))

print("\n[4] update_weak_areas_from_progress")
update_learner_profile(weak_areas=["phrasal verbs"])
updated = update_weak_areas_from_progress()
check("returns list", isinstance(updated, list))
check("existing area preserved", "phrasal verbs" in updated, str(updated))
check("new area added", "articles" in updated, str(updated))

print("\n[5] get_progress_stats")
stats = get_progress_stats()
check("total_assessments > 0", stats["total_assessments"] > 0)
check("avg_score_pct present", stats["avg_score_pct"] is not None)
check("trend field present", "trend" in stats)
check("last_5_assessments list", isinstance(stats["last_5_assessments"], list))
check("top_error_areas list", isinstance(stats["top_error_areas"], list))
check("recent_sessions list", isinstance(stats["recent_sessions"], list))
check("current_level present", bool(stats.get("current_level")))

print("\n[6] Trend calculation")
check("trend valid value", stats["trend"] in
      ["improving","declining","stable","not_enough_data"], stats["trend"])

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
    if not API_KEY:
        raise ValueError("AI_API_KEY not found")
    HEADERS = {"X-API-Key": API_KEY}
    BASE = "http://127.0.0.1:8000"
    h = httpx.get(f"{BASE}/health", timeout=5)
    server_ok = h.status_code == 200
    if server_ok:
        print(f"  Server reachable: version={h.json().get('version')}")
except Exception as e:
    server_ok = False
    print(f"  Server not reachable ({e}) — skipping HTTP tests")

if server_ok:
    def get(path):
        return httpx.get(f"{BASE}{path}", headers=HEADERS, timeout=10).json()
    def post(path, body):
        return httpx.post(f"{BASE}{path}", headers=HEADERS, json=body, timeout=10).json()

    print("\n[7] GET /progress")
    r = get("/progress")
    check("total_assessments field", "total_assessments" in r)
    check("trend field", "trend" in r)
    check("last_5_assessments list", isinstance(r.get("last_5_assessments"), list))
    check("top_error_areas list", isinstance(r.get("top_error_areas"), list))

    print("\n[8] GET /progress/assessments")
    r2 = get("/progress/assessments?limit=5")
    check("assessments list", isinstance(r2.get("assessments"), list))
    check("limit respected", len(r2.get("assessments", [])) <= 5)

    print("\n[9] POST /teacher/submit-assessment")
    r3 = post("/teacher/submit-assessment", {
        "level": "B1", "grammar_score": 2, "vocabulary_score": 2,
        "total_score": 4, "error_areas": ["articles"]})
    check("saved=True", r3.get("saved") is True, str(r3.get("detail","")))
    check("result_id int", isinstance(r3.get("result_id"), int))
    check("score_pct=0.8", abs((r3.get("score_pct") or 0) - 0.8) < 0.01,
          str(r3.get("score_pct")))
    check("weak_areas_updated list", isinstance(r3.get("weak_areas_updated"), list))

    print("\n[10] POST /progress/detect-weak-areas")
    r4 = post("/progress/detect-weak-areas", {})
    check("weak_areas list", isinstance(r4.get("weak_areas"), list))
    check("count matches", r4.get("count") == len(r4.get("weak_areas", [])))

    print("\n[11] version = 1.0.0")
    hv = get("/health")
    check("version=1.0.0", hv.get("version") == "1.0.0", hv.get("version","?"))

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