# tests/test_adaptive_rag.py
# Unit + integration tests for Milestone C: Adaptive RAG Injection
import sys as _sys
if hasattr(_sys.stdout, "reconfigure"):
    try: _sys.stdout.reconfigure(encoding="utf-8")
    except: pass
if hasattr(_sys.stderr, "reconfigure"):
    try: _sys.stderr.reconfigure(encoding="utf-8")
    except: pass

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"
results: list[tuple[str, bool, str]] = []

def check(name, condition, detail=""):
    results.append((name, condition, detail))
    print(f"  {PASS if condition else FAIL}  {name}" + (f"  [{detail}]" if detail else ""))

print("\n" + "="*60)
print("Adaptive RAG Tests — Milestone C")
print("="*60)

from rag.adaptive_rag import (
    build_adaptive_query, resolve_language_area_filter,
    build_metadata_filter, build_adaptive_context, adaptive_retrieve,
)

print("\n[1] build_adaptive_query")
q = build_adaptive_query("grammar question", ["articles", "tenses"], ["technology"], "B1")
check("contains base query", "grammar question" in q)
check("contains weak area", "articles" in q)
check("contains level", "B1" in q)
q2 = build_adaptive_query("vocabulary help", [], [], "")
check("no areas = base only", q2.strip() == "vocabulary help")

print("\n[2] resolve_language_area_filter")
check("articles -> grammar", resolve_language_area_filter(["articles"]) == "grammar")
check("phrasal verbs -> vocabulary", resolve_language_area_filter(["phrasal verbs"]) == "vocabulary")
check("tenses -> grammar", resolve_language_area_filter(["tenses"]) == "grammar")
check("reading -> reading", resolve_language_area_filter(["reading"]) == "reading")
check("empty -> None", resolve_language_area_filter([]) is None)
check("unknown -> None", resolve_language_area_filter(["xyz_unknown"]) is None)
check("first match wins", resolve_language_area_filter(["articles", "phrasal verbs"]) == "grammar")

print("\n[3] build_metadata_filter")
f = build_metadata_filter(["articles"], "B1")
check("articles -> grammar filter", f == {"language_area": "grammar"}, str(f))
f2 = build_metadata_filter([], "B1")
check("no weak areas -> None", f2 is None)
f3 = build_metadata_filter(["xyz"], "B1", force_language_area="vocabulary")
check("force_language_area overrides", f3 == {"language_area": "vocabulary"}, str(f3))
f4 = build_metadata_filter(["phrasal verbs"], "B2")
check("phrasal verbs -> vocabulary filter", f4 == {"language_area": "vocabulary"}, str(f4))

print("\n[4] adaptive_retrieve mock tests")

class MockVS:
    def __init__(self, with_filter, without_filter):
        self._with = with_filter; self._without = without_filter
    def count(self): return 10
    def search(self, q, n_results=5, filter_metadata=None):
        return self._with if filter_metadata else self._without

class MockPipeline:
    def __init__(self, wf, wof): self._vs = MockVS(wf, wof)
    def _get_vector_store(self): return self._vs

profile_a = {"weak_areas": ["articles"], "preferred_topics": [], "current_level": "B1"}
mock_r = [{"text": "Article usage...", "filename": "grammar.md", "heading": "Articles"}]

p1 = MockPipeline(mock_r, [])
r1 = adaptive_retrieve(p1, "How to use articles?", profile_a)
check("filter returns results no fallback", r1["fallback_used"] is False)
check("chunks returned", len(r1["chunks"]) == 1)
check("language_area_bias=grammar", r1["language_area_bias"] == "grammar")
check("adapted_query enriched", "articles" in r1["adapted_query"].lower())

fallback_r = [{"text": "General grammar...", "filename": "grammar.md", "heading": ""}]
p2 = MockPipeline([], fallback_r)
r2 = adaptive_retrieve(p2, "How to use articles?", profile_a)
check("fallback_used=True when filter empty", r2["fallback_used"] is True)
check("fallback chunks returned", len(r2["chunks"]) == 1)

profile_c = {"weak_areas": [], "preferred_topics": [], "current_level": "B2"}
p3 = MockPipeline([], fallback_r)
r3 = adaptive_retrieve(p3, "Tell me about reading", profile_c)
check("no filter when no weak areas", r3["filter_applied"] is None)
check("no fallback needed", r3["fallback_used"] is False)

class EmptyPipeline:
    def _get_vector_store(self):
        class VS:
            def count(self): return 0
        return VS()
r4 = adaptive_retrieve(EmptyPipeline(), "test", profile_a)
check("empty store -> result_count=0", r4["result_count"] == 0)

print("\n[5] build_adaptive_context")
p4 = MockPipeline(mock_r, [])
ctx, meta = build_adaptive_context(p4, "How to use articles?", profile_a)
check("context not empty", bool(ctx))
check("context has source label", "grammar.md" in ctx or "Articles" in ctx)
check("meta result_count>=1", meta["result_count"] >= 1)
check("meta adapted_query present", bool(meta["adapted_query"]))

p5 = MockPipeline([], [])
ctx2, meta2 = build_adaptive_context(p5, "test", profile_c)
check("empty pipeline -> empty context", ctx2 == "")
check("empty pipeline -> result_count=0", meta2["result_count"] == 0)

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

    post("/profile", {"current_level": "B1", "weak_areas": ["articles"],
                      "preferred_topics": ["technology"]})

    print("\n[6] version=0.7.0")
    hv = get("/health")
    check("version=0.7.0", hv.get("version") == "0.7.0", hv.get("version", "?"))

    print("\n[7] /rag/search profile_adaptive=true")
    r = post("/rag/search", {"query": "How do I use articles?",
                              "n_results": 3, "profile_adaptive": True})
    check("no error", "detail" not in r, r.get("detail", ""))
    check("adapted_query present", bool(r.get("adapted_query")))
    check("adaptation block present", "adaptation" in r)
    check("results list", isinstance(r.get("results"), list))
    adp = r.get("adaptation", {})
    check("language_area_bias=grammar", adp.get("language_area_bias") == "grammar",
          adp.get("language_area_bias", "?"))

    print("\n[8] /rag/search standard")
    r2 = post("/rag/search", {"query": "phrasal verbs with UP", "n_results": 3})
    check("standard search works", isinstance(r2.get("results"), list))
    check("no adaptation block in standard", r2.get("filters", {}).get("profile_adaptive") is False)

    print("\n[9] /rag/search profile_adaptive no weak_areas")
    post("/profile", {"current_level": "B2", "weak_areas": [], "preferred_topics": []})
    r3 = post("/rag/search", {"query": "reading comprehension strategies",
                               "n_results": 3, "profile_adaptive": True})
    check("works with no weak areas", "detail" not in r3, r3.get("detail", ""))
    check("fallback_used=False (no filter)", r3.get("adaptation", {}).get("fallback_used") is False)

    # Restore profile
    post("/profile", {"current_level": "B1", "weak_areas": ["articles", "phrasal verbs"],
                      "preferred_topics": ["technology", "education"]})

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