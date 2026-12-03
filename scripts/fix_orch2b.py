"""Fix Part 2b — process() wiring + lf.js session persistence"""
from pathlib import Path
BASE = Path(r"C:\Users\furka\Desktop\english-game\local-ai")
orch_path = BASE / "server" / "orchestrator.py"
content = orch_path.read_text(encoding="utf-8")

# 1. Fix history + intent inside process()
for old, new, label in [
    (
        "        session_id = req.session_id or str(uuid.uuid4())\n"
        "        from server.intent import detect_intent, build_streaming_system_prompt\n"
        "        intent = detect_intent(req.message)",
        "        session_id = req.session_id or str(uuid.uuid4())\n"
        "        from server.intent import build_streaming_system_prompt\n"
        "        db_history = self._load_session_history(session_id)\n"
        "        history = req.history if req.history else db_history\n"
        "        intent = self._intent_with_context(req.message, history)",
        "history+intent wiring"
    ),
    (
        "        from server.intent import detect_intent, build_streaming_system_prompt\n"
        "        intent = detect_intent(req.message)",
        "        from server.intent import build_streaming_system_prompt\n"
        "        db_history = self._load_session_history(session_id)\n"
        "        history = req.history if req.history else db_history\n"
        "        intent = self._intent_with_context(req.message, history)",
        "history+intent wiring (alt)"
    ),
]:
    if old in content and new not in content:
        content = content.replace(old, new)
        print(f"OK  {label}")
        break
else:
    if "db_history" in content:
        print("WARN history wiring already present")
    else:
        print("ERR history anchor not found")

# 2. Inject learning context into system prompt
OLD_SYS = ("        system_prompt = build_streaming_system_prompt(\n"
           "            intent=intent, profile=req.profile or {}, rag_context=rag_context)")
NEW_SYS = ("        learning_ctx = self._get_learning_context(intent)\n"
           "        system_prompt = build_streaming_system_prompt(\n"
           "            intent=intent, profile=req.profile or {}, rag_context=rag_context)\n"
           "        if learning_ctx:\n"
           "            system_prompt += f'\\n\\n{learning_ctx}'")
if OLD_SYS in content and "learning_ctx" not in content:
    content = content.replace(OLD_SYS, NEW_SYS)
    print("OK  learning context injected")
else:
    print("WARN learning ctx already present or anchor missing")

# 3. Remove duplicate history variable inside process()
for old, new in [
    (
        "        messages = [{'role': 'system', 'content': system_prompt}]\n"
        "        history = req.history or []\n"
        "        if max_turns > 0 and history:",
        "        messages = [{'role': 'system', 'content': system_prompt}]\n"
        "        if max_turns > 0 and history:"
    ),
    (
        '        messages = [{"role": "system", "content": system_prompt}]\n'
        '        history = req.history or []\n'
        '        if max_turns > 0 and history:',
        '        messages = [{"role": "system", "content": system_prompt}]\n'
        '        if max_turns > 0 and history:'
    ),
]:
    if old in content:
        content = content.replace(old, new)
        print("OK  duplicate history variable removed")
        break

# 4. Save turns after response (only once)
OLD_RET = "        return OrchestratorResult("
NEW_RET = ("        self._save_turn(session_id, 'user', req.message)\n"
           "        self._save_turn(session_id, 'assistant', reply)\n"
           "        return OrchestratorResult(")
if "_save_turn" not in content and OLD_RET in content:
    content = content.replace(OLD_RET, NEW_RET, 1)
    print("OK  turn persistence added")
else:
    print("WARN save_turn already present or anchor missing")

orch_path.write_text(content, encoding="utf-8")
print(f"OK  orchestrator.py Part2b saved ({len(content)} chars)")

# 5. lf.js session persistence
lf_path = BASE.parent / "english-game" / "lf.js"
if lf_path.exists():
    js = lf_path.read_text(encoding="utf-8")
    changed = False
    OLD_SID = "let sessionId = null;"
    NEW_SID = "let sessionId = localStorage.getItem('lf_session_id') || null;"
    if OLD_SID in js:
        js = js.replace(OLD_SID, NEW_SID)
        changed = True
        print("OK  lf.js sessionId persistence added")
    OLD_SAVE = "        sessionId = d.session_id;"
    NEW_SAVE = ("        sessionId = d.session_id;\n"
                "        localStorage.setItem('lf_session_id', sessionId);")
    if OLD_SAVE in js and "lf_session_id" not in js.split(OLD_SAVE)[1][:60]:
        js = js.replace(OLD_SAVE, NEW_SAVE)
        changed = True
        print("OK  lf.js session_id saved to localStorage")
    if changed:
        lf_path.write_text(js, encoding="utf-8")
        print(f"OK  lf.js saved ({len(js)} chars)")
    else:
        print("WARN lf.js no changes needed")
else:
    print(f"WARN lf.js not found at {lf_path}")

print("\nAll Part2b fixes applied.")