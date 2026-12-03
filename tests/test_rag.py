# tests/test_rag.py
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import httpx

BASE = "http://127.0.0.1:8000"
TIMEOUT = 180
passed = []
failed = []

# Load API key from .env
import os
from pathlib import Path as _P
_env = _P(__file__).resolve().parent.parent / ".env"
API_KEY = ""
if _env.exists():
    for _line in _env.read_text(encoding="utf-8").splitlines():
        if _line.startswith("AI_API_KEY="):
            API_KEY = _line.split("=", 1)[1].strip().strip('"').strip("'")
            break
HEADERS = {"X-API-Key": API_KEY} if API_KEY else {}

def check(name, ok, detail=""):
    if ok:
        passed.append(name)
        print(f"  PASS: {name}" + (f" -- {detail}" if detail else ""))
    else:
        failed.append(name)
        print(f"  FAIL: {name}" + (f" -- {detail}" if detail else ""))

def get(path):
    with httpx.Client(timeout=TIMEOUT) as c:
        return c.get(f"{BASE}{path}", headers=HEADERS)

def post(path, body):
    with httpx.Client(timeout=TIMEOUT) as c:
        return c.post(f"{BASE}{path}", json=body, headers=HEADERS)

print("=" * 55)
print("RAG Pipeline Tests")
print("=" * 55)

print("\n[1] Health")
try:
    r = get("/health")
    d = r.json()
    check("health ok", d.get("status") == "ok", f"version={d.get('version')}")
    check("ollama reachable", d.get("ollama", {}).get("ollama_reachable") is True)
except Exception as e:
    check("health", False, str(e))

print("\n[2] Routes")
try:
    r = get("/openapi.json")
    paths = list(r.json().get("paths", {}).keys())
    rag_routes = [p for p in paths if p.startswith("/rag")]
    mem_routes = [p for p in paths if p.startswith("/memory")]
    check("rag routes >= 4", len(rag_routes) >= 4, str(rag_routes))
    check("memory routes >= 3", len(mem_routes) >= 3, str(mem_routes))
    check("chatbot route", "/chatbot" in paths)
    print(f"        Total routes: {len(paths)}")
except Exception as e:
    check("routes", False, str(e))

print("\n[3] RAG status")
try:
    r = get("/rag/status")
    d = r.json()
    print(f"        {json.dumps(d)}")
    check("rag/status 200", r.status_code == 200)
    check("rag available", d.get("available") is True, d.get("reason",""))
except Exception as e:
    check("rag/status", False, str(e))

print("\n[4] Add grammar_basics.md")
doc1 = str(Path(__file__).resolve().parent.parent / "knowledge" / "english" / "grammar_basics.md")
try:
    r = post("/rag/add-document", {"file_path": doc1})
    d = r.json()
    print(f"        {json.dumps(d)}")
    check("add-doc 200", r.status_code == 200)
    check("chunks_added > 0", d.get("chunks_added", 0) > 0, f"chunks={d.get('chunks_added')}")
    check("success=true", d.get("success") is True)
except Exception as e:
    check("add-document", False, str(e))

print("\n[5] Add level_descriptors.md")
doc2 = str(Path(__file__).resolve().parent.parent / "knowledge" / "cefr" / "level_descriptors.md")
try:
    r = post("/rag/add-document", {"file_path": doc2})
    d = r.json()
    check("add doc2", r.status_code == 200 and d.get("success"), f"chunks={d.get('chunks_added')} total={d.get('total_in_store')}")
except Exception as e:
    check("add doc2", False, str(e))

print("\n[6] Status after indexing")
try:
    r = get("/rag/status")
    d = r.json()
    count = d.get("chunks_in_store", 0)
    check("chunks_in_store > 0", count > 0, f"count={count}")
except Exception as e:
    check("status after indexing", False, str(e))


print("\n[7] RAG search - present perfect")
try:
    r = post("/rag/search", {"query": "present perfect tense", "n_results": 3})
    d = r.json()
    results = d.get("results", [])
    check("search returns results", len(results) > 0, f"count={len(results)}")
    if results:
        print(f"        similarity={results[0].get('similarity')} source={results[0].get('filename')}")
        print(f"        text={results[0].get('text','')[:100]}")
    check("results have text", all("text" in x for x in results))
except Exception as e:
    check("rag search", False, str(e))

print("\n[8] RAG search - CEFR A1")
try:
    r = post("/rag/search", {"query": "A1 beginner word count vocabulary", "n_results": 3})
    d = r.json()
    results = d.get("results", [])
    check("cefr search returns results", len(results) > 0)
    if results:
        print(f"        text={results[0].get('text','')[:100]}")
except Exception as e:
    check("cefr search", False, str(e))

print("\n[9] RAG chat (LLM call - slow on CPU)")
try:
    r = post("/rag/chat", {
        "messages": [{"role": "user", "content": "According to the knowledge base, what grammar does an A1 learner use?"}],
        "temperature": 0.3
    })
    d = r.json()
    reply = d.get("reply", "")
    print(f"        reply={reply[:200]}")
    check("rag/chat 200", r.status_code == 200)
    check("rag/chat has reply", len(reply) > 20)
    check("reply relevant", any(kw in reply.lower() for kw in ["a1","grammar","present","simple","beginner","tense"]))
except Exception as e:
    check("rag/chat", False, str(e))

print("\n[10] Memory store")
try:
    r = post("/memory/store", {"content": "The user prefers B2 level passages about technology.", "memory_type": "user_preference", "source": "test"})
    d = r.json()
    print(f"        {json.dumps(d)}")
    check("memory/store 200", r.status_code == 200)
    check("memory evaluated", "stored" in d)
except Exception as e:
    check("memory/store", False, str(e))

print("\n[11] Memory list")
try:
    r = get("/memory")
    d = r.json()
    check("memory list 200", r.status_code == 200, f"count={len(d.get('memories',[]))}")
except Exception as e:
    check("memory list", False, str(e))

print("\n[12] Chatbot multi-turn (LLM call - slow on CPU)")
try:
    r1 = post("/chatbot", {"message": "What is the present perfect tense? One example please.", "temperature": 0.5})
    d1 = r1.json()
    sid = d1.get("session_id")
    check("chatbot turn 1", r1.status_code == 200 and len(d1.get("reply","")) > 10, f"turn={d1.get('turn')} sid={sid}")
    if sid:
        r2 = post("/chatbot", {"message": "Give me another example.", "session_id": sid, "temperature": 0.5})
        d2 = r2.json()
        check("chatbot turn 2 same session", r2.status_code == 200, f"turn={d2.get('turn')}")
        check("turn incremented", d2.get("turn", 0) > 1)
        print(f"        turn2 reply={d2.get('reply','')[:120]}")
except Exception as e:
    check("chatbot", False, str(e))

print("\n" + "="*55)
print(f"RESULTS: {len(passed)} passed, {len(failed)} failed out of {len(passed)+len(failed)}")
print("="*55)
if passed:
    print("PASSED: " + ", ".join(passed))
if failed:
    print("FAILED: " + ", ".join(failed))
import sys as _sys
_sys.exit(0 if not failed else 1)
