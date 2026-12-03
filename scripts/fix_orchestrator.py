"""Fix session continuity + learning routing — Part 1"""
from pathlib import Path
BASE = Path(r"C:\Users\furka\Desktop\english-game\local-ai")

# ── Fix intent.py: add study_plan intent ─────────────────────────────────────
intent_path = BASE / "server" / "intent.py"
icontent = intent_path.read_text(encoding="utf-8")

OLD_STUDY = '    # English learning intents\n    english_patterns = ['
NEW_STUDY = '''    # Study plan / learning recommendation
    study_plan_patterns = [
        r"bugün ne çalış", r"ne çalışayım", r"çalışma planı", r"study plan",
        r"what should i (study|practice|work on)", r"what to study",
        r"ne öğrenmeli", r"hangi konu", r"ne yapmalıyım",
        r"ilkinden başla", r"ikincisinden", r"birincisinden",
        r"bana plan", r"learning plan", r"recommend.*study",
    ]
    for pat in study_plan_patterns:
        if re.search(pat, msg, re.I):
            return "study_plan"

    # English learning intents
    english_patterns = ['''

if OLD_STUDY in icontent:
    icontent = icontent.replace(OLD_STUDY, NEW_STUDY)
    print("OK  study_plan intent added")
else:
    print("ERR study_plan anchor not found")

OLD_RAG = '    return intent in ("english", "grammar", "vocabulary", "correction",\n                      "reading", "quiz")'
NEW_RAG = '    return intent in ("english", "grammar", "vocabulary", "correction",\n                      "reading", "quiz", "study_plan")'
if OLD_RAG in icontent:
    icontent = icontent.replace(OLD_RAG, NEW_RAG)
    print("OK  study_plan added to RAG budget")

intent_path.write_text(icontent, encoding="utf-8")
print(f"OK  intent.py saved ({len(icontent)} chars)")