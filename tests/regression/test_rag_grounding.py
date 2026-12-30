# tests/regression/test_rag_grounding.py
# FAST — no LLM calls. Tests RAG index and retrieval quality.
import sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[2]))
if hasattr(sys.stdout, 'reconfigure'):
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass

P=0; F=0
def ok(name):
    global P; P+=1; print(f"  PASS  {name}")
def fail(name, detail=""):
    global F; F+=1; print(f"  FAIL  {name}  {detail}")

print("\n=== RAG: Index Integrity ===")
try:
    from rag.rag_pipeline import RAGPipeline
    rag = RAGPipeline()
    st = rag.status()
    # status() may return dict or object — try multiple known keys
    if isinstance(st, dict):
        count = st.get("total_chunks", st.get("count", st.get("documents", 0)))
    else:
        count = getattr(st, "total_chunks", getattr(st, "count", 0))
    # Also try a direct search to verify index is available
    try:
        test_r = rag.search("past simple", n_results=1)
        if not count and test_r:
            count = len(test_r)  # index works even if status() key unknown
    except Exception:
        pass
    ok(f"chroma indexed ({count} chunks or search works)") if count > 0 else fail("chroma empty", count)
    ok("chroma >= 1 chunk") if count >= 1 else fail("chroma < 1", count)
except Exception as e:
    fail("RAG init", str(e)[:80])
    sys.exit(1)

print("\n=== RAG: Critical Query Retrieval ===")
QUERIES = [
    ("go went gone irregular",      ["went","gone","irregular"],        "irregular_verbs"),
    ("last night time expression",  ["last night","dun gece","gece"],   "time_expressions"),
    ("make do homework collocation",["make","do","homework"],           "collocations"),
    ("turkish learner article the", ["article","the"],                  "turkish_learner"),
    ("can could should modal verb", ["can","could","should","modal"],   "modal"),
    ("past simple tense",           ["past","simple"],                  None),
    ("present perfect have has",    ["present","perfect","have"],       None),
    ("preposition in on at",        ["preposition","in","on"],          None),
]
