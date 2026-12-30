# tests/regression/test_teacher_behavior.py
# FAST — no LLM calls. Tests teacher system prompt / grounding logic.
import sys, re
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[2]))
if hasattr(sys.stdout, 'reconfigure'):
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass

P=0; F=0
def ok(name):
    global P; P+=1; print(f"  PASS  {name}")
def fail(name, detail=""):
    global F; F+=1; print(f"  FAIL  {name}  {detail}")

print("\n=== TEACHER: System Prompt Grounding ===")
try:
    from server.intent import build_streaming_system_prompt
    profile = {"level": "B1", "language": "tr"}
    # signature: (intent, profile, rag_context='')
    sp = build_streaming_system_prompt("grammar", profile, "go → went → gone")
    ok("system prompt has grounding block") if any(kw in sp.upper() for kw in ["FORBIDDEN","NEVER SAY","DO NOT SAY","ABSOLUTELY","NEVER CLAIM"]) else fail("no grounding block", sp[:80])
    ok("system prompt has went") if "went" in sp else fail("went not in prompt")
    ok("system prompt has gone") if "gone" in sp else fail("gone not in prompt")
    ok("system prompt has Turkish") if "turkish" in sp.lower() or "türkçe" in sp.lower() else fail("no Turkish instruction")
    ok("system prompt has KNOWLEDGE BASE") if "knowledge" in sp.lower() else fail("no knowledge block")
    ok("system prompt has rag context") if "go → went → gone" in sp else fail("rag context missing")
except Exception as e:
    fail("build_streaming_system_prompt", str(e)[:80])

print("\n=== TEACHER: Response Length Prompt Injection ===")
try:
    sp_normal = build_streaming_system_prompt("grammar", profile, "")
    sp_grammar = build_streaming_system_prompt("vocabulary", profile, "")
    ok("grammar prompt has grammar") if "grammar" in sp_normal.lower() else fail("no grammar in prompt")
    ok("vocab prompt differs") if sp_grammar != sp_normal else fail("vocab==grammar prompt")
except Exception as e:
    fail("response length injection", str(e)[:80])

print("\n=== TEACHER: Intent should_use_rag ===")
try:
    from server.intent import should_use_rag
    RAG_INTENTS = ["grammar", "vocabulary", "correction", "reading", "quiz", "english"]
    NO_RAG_INTENTS = ["greeting", "casual", "creative", "coding", "calculation"]
    for i in RAG_INTENTS:
        ok(f"use_rag: {i}") if should_use_rag(i) else fail(f"use_rag {i}")
    for i in NO_RAG_INTENTS:
        ok(f"no_rag: {i}") if not should_use_rag(i) else fail(f"rag wrongly for {i}")
except Exception as e:
    fail("should_use_rag", str(e)[:80])

print("\n=== TEACHER: Session State ===")
try:
    from server.session_state import ConversationState
    st = ConversationState(session_id="test-session-001")
    ok("default topic None") if st.active_topic is None else fail("topic not None", st.active_topic)
    ok("default task None") if st.active_task is None else fail("task not None", st.active_task)
    ok("has response_length attr") if hasattr(st, "response_length") else fail("no response_length attr")
    st.active_topic = "past simple"
    ok("topic set") if st.active_topic == "past simple" else fail("topic not set")
    if hasattr(st, "response_length"):
        st.response_length = "very_short"
        ok("rl set") if st.response_length == "very_short" else fail("rl not set")
except Exception as e:
    fail("ConversationState", str(e)[:80])

print("\n=== TEACHER: Mastery Import ===")
try:
    from learning.mastery import record_outcome, get_mastery
    ok("record_outcome importable")
    ok("get_mastery importable")
except Exception as e:
    fail("mastery import", str(e)[:80])

print("\n=== TEACHER: Learning Planner ===")
try:
    from learning.planner import next_best_exercise
    ok("next_best_exercise importable")
except Exception as e:
    fail("next_best_exercise import", str(e)[:80])
try:
    import learning.planner as _p
    funcs = [x for x in dir(_p) if not x.startswith('_')]
    ok(f"planner has functions: {len(funcs)}") if funcs else fail("planner empty")
except Exception as e:
    fail("planner module", str(e)[:80])

print(f"\nTEACHER BEHAVIOR: {P}/{P+F} PASS, {F} FAIL")
if F: sys.exit(1)