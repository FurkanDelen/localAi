# tests/test_vocabulary.py
# Unit + integration tests for Milestone E: Personal Vocabulary + Spaced Repetition
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"
results: list[tuple[str, bool, str]] = []

def check(name, condition, detail=""):
    results.append((name, condition, detail))
    print(f"  {PASS if condition else FAIL}  {name}" + (f"  [{detail}]" if detail else ""))

print("\n" + "="*60)
print("Personal Vocabulary Tests — Milestone E")
print("="*60)

from data.database import (
    init_database, add_vocabulary_item, get_vocabulary_list,
    mark_vocabulary_known, get_vocabulary_due_for_review,
    mark_vocabulary_seen, delete_vocabulary_item, get_vocabulary_stats,
    get_connection,
)
init_database()

# Clean up test words from previous runs so INSERT OR IGNORE behaves correctly
_conn = get_connection()
_conn.execute("DELETE FROM personal_vocabulary WHERE source='test' OR source='http_test'")
_conn.commit()
_conn.close()

print("\n[1] add_vocabulary_item")
r1 = add_vocabulary_item(
    word="absorb", base_form="absorb", definition="to take in or soak up",
    part_of_speech="verb", context_sentence="Plants absorb sunlight.",
    example_sentence="She absorbed the information quickly.",
    source="test", cefr_level="B1", difficulty="medium")
check("inserted=True first time", r1.get("inserted") is True)
check("item returned", r1.get("item") is not None)
check("word correct", r1["item"]["word"] == "absorb")
check("cefr_level stored", r1["item"]["cefr_level"] == "B1")

r1b = add_vocabulary_item(word="absorb", definition="duplicate")
check("duplicate ignored", r1b.get("inserted") is False)

r2 = add_vocabulary_item(word="convert", cefr_level="B1", source="test")
r3 = add_vocabulary_item(word="essential", cefr_level="B2", source="test")
r4 = add_vocabulary_item(word="phenomenon", cefr_level="C1", source="test")
check("multiple words added", all(r.get("inserted") for r in [r2, r3, r4]))

print("\n[2] get_vocabulary_list")
items = get_vocabulary_list()
check("returns list", isinstance(items, list))
check("at least 4 items", len(items) >= 4)
check("all have word field", all("word" in i for i in items))

items_b1 = get_vocabulary_list(cefr_level="B1")
check("B1 filter works", all(i["cefr_level"] == "B1" for i in items_b1), str(len(items_b1)))

items_unknown = get_vocabulary_list(known=False)
check("unknown filter works", all(i["known"] == 0 for i in items_unknown))

print("\n[3] mark_vocabulary_known")
word_id = r1["item"]["id"]
mk = mark_vocabulary_known(word_id, known=True)
check("success=True", mk.get("success") is True)
check("known=1", mk["item"]["known"] == 1)
check("review_count incremented", mk["item"]["review_count"] == 1)
check("next_review_in_days present", mk.get("next_review_in_days") is not None)
check("interval > 0", mk["next_review_in_days"] > 0)

mk2 = mark_vocabulary_known(word_id, known=False)
check("mark unknown resets", mk2["item"]["known"] == 0)
check("review_count reset to 0", mk2["item"]["review_count"] == 0)
check("interval = 1 when unknown", mk2["next_review_in_days"] == 1)

mk_missing = mark_vocabulary_known(99999, known=True)
check("missing id returns error", mk_missing.get("success") is False)

print("\n[4] Spaced repetition intervals")
mark_vocabulary_known(word_id, known=True)  # count=1 → 3 days
mk3 = mark_vocabulary_known(word_id, known=True)  # count=2 → 7 days
check("interval increases with repetition", mk3["next_review_in_days"] >= 3)

print("\n[5] get_vocabulary_due_for_review")
due = get_vocabulary_due_for_review(limit=50)
check("returns list", isinstance(due, list))
check("all items are dicts", all(isinstance(d, dict) for d in due))

print("\n[6] mark_vocabulary_seen")
conv_id = r2["item"]["id"]
seen = mark_vocabulary_seen(conv_id)
check("success=True", seen.get("success") is True)
seen_missing = mark_vocabulary_seen(99999)
check("missing id returns error", seen_missing.get("success") is False)

print("\n[7] get_vocabulary_stats")
stats = get_vocabulary_stats()
check("total > 0", stats["total"] > 0)
check("known field present", "known" in stats)
check("unknown field present", "unknown" in stats)
check("due_for_review present", "due_for_review" in stats)
check("by_level dict", isinstance(stats.get("by_level"), dict))
check("B1 in by_level", "B1" in stats["by_level"])

print("\n[8] delete_vocabulary_item")
del_id = r4["item"]["id"]
del_r = delete_vocabulary_item(del_id)
check("success=True", del_r.get("success") is True)
items_after = get_vocabulary_list()
check("item removed", all(i["id"] != del_id for i in items_after))
del_missing = delete_vocabulary_item(99999)
check("missing delete returns success=False", del_missing.get("success") is False)

# Integration tests
print("\n[INTEGRATION] HTTP endpoints")
server_ok = False
BASE = "http://127.0.0.1:8000"
HEADERS = {}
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
    h = httpx.get(f"{BASE}/health", timeout=5)
    server_ok = h.status_code == 200
    if server_ok:
        print(f"  Server: v{h.json().get('version')}")
    else:
        print(f"  Server returned {h.status_code} — skipping HTTP tests")
except Exception as e:
    server_ok = False
    print(f"  Server not reachable ({e}) — skipping HTTP tests")

if server_ok:
    def get(path):
        return httpx.get(f"{BASE}{path}", headers=HEADERS, timeout=15).json()
    def post(path, body=None):
        return httpx.post(f"{BASE}{path}", headers=HEADERS,
                          json=body or {}, timeout=15).json()
    def delete(path):
        return httpx.delete(f"{BASE}{path}", headers=HEADERS, timeout=15).json()

    print("\n[9] version=1.0.0")
    hv = get("/health")
    check("version=1.0.0", hv.get("version") == "1.0.0", hv.get("version", "?"))

    print("\n[10] POST /vocabulary/add")
    ra = post("/vocabulary/add", {
        "word": "synthesize", "definition": "to combine elements",
        "part_of_speech": "verb", "cefr_level": "C1", "source": "http_test"})
    check("inserted or item present", ra.get("inserted") is not None or "item" in ra,
          str(ra.get("detail", "")))
    item_id = ra.get("item", {}).get("id") if ra.get("item") else None

    print("\n[11] GET /vocabulary/my-list")
    rl = get("/vocabulary/my-list")
    check("items list", isinstance(rl.get("items"), list))
    check("count present", "count" in rl)

    print("\n[12] GET /vocabulary/stats")
    rs = get("/vocabulary/stats")
    check("total > 0", rs.get("total", 0) > 0)
    check("due_for_review present", "due_for_review" in rs)

    print("\n[13] GET /vocabulary/review-due")
    rr = get("/vocabulary/review-due")
    check("items list", isinstance(rr.get("items"), list))

    if item_id:
        print("\n[14] POST /vocabulary/mark-known/{id}")
        rmk = post(f"/vocabulary/mark-known/{item_id}", {"known": True})
        check("success=True", rmk.get("success") is True, str(rmk.get("detail", "")))
        check("known=1", rmk.get("item", {}).get("known") == 1)

        print("\n[15] POST /vocabulary/mark-seen/{id}")
        rms = post(f"/vocabulary/mark-seen/{item_id}")
        check("success=True", rms.get("success") is True)

        print("\n[16] DELETE /vocabulary/{id}")
        rd = delete(f"/vocabulary/{item_id}")
        check("success=True", rd.get("success") is True)
    else:
        print("  Skipping tests 14-16 (item_id not available)")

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