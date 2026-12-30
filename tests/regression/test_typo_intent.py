# tests/regression/test_typo_intent.py
# FAST — no LLM calls. Tests intent/topic detection with typos.
import sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[2]))
if hasattr(sys.stdout, 'reconfigure'):
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass
from server.session_state import extract_topic_from_message
try:
    from server.intent import detect_intent as _classify_intent
except ImportError:
    _classify_intent = None

P=0; F=0
def ok(name):
    global P; P+=1; print(f"  PASS  {name}")
def fail(name, detail=""):
    global F; F+=1; print(f"  FAIL  {name}  {detail}")

print("\n=== TYPO: Topic Detection ===")
TOPIC_CASES = [
    ("baan zamirleri anlat",    "pronouns"),
    ("bana zamirleri anlat",    "pronouns"),
    ("zamirleri anlat",         "pronouns"),
    ("zamirlerı anlat",         "pronouns"),
    ("zamirleri acikla",        "pronouns"),
    ("fiilleri anlat",          "verbs"),
    ("fiileri anlat",           "verbs"),
    ("baan fiilleri anlat",     "verbs"),
    ("sifatlari anlat",         "adjectives"),
    ("baan sifatlari anlat",    "adjectives"),
    ("zarflari anlat",          "adverbs"),
    ("edatlari anlat",          "prepositions"),
    ("baglaclar anlat",         "conjunctions"),
    ("zaman ifadelerini anlat", "time expressions"),
    ("baan zaman ifadelerini anlat", "time expressions"),
    ("past simple anlat",       "past simple"),
    ("past simpl anlat",        "past simple"),
    ("past simle anlat",        "past simple"),
    ("gecmis zaman anlat",      "past simple"),
    ("present cont anlat",      "present continuous"),
    ("present continous anlat", "present continuous"),
    ("present perfec anlat",    "present perfect"),
    ("modal verbleri anlat",    "modal verbs"),
    ("irregular verbleri anlat","irregular verbs"),
    ("phrasal verbleri anlat",  "phrasal verbs"),
    ("collocations anlat",      "collocations"),
    ("pronouns anlat",          "pronouns"),
    ("articles anlat",          "articles"),
    ("prepositions anlat",      "prepositions"),
]
for msg, expected in TOPIC_CASES:
    t = extract_topic_from_message(msg)
    ok(f"topic '{msg[:30]}'→{expected}") if t and expected in t.lower() else fail(f"topic '{msg[:30]}'", f"got {t!r}")

print("\n=== TYPO: Anti-Confusion (zamir vs zaman) ===")
ANTI_CONFUSION = [
    ("zamirleri anlat",       "time expressions"),  # must NOT be time expressions
    ("zaman ifadelerini anlat","pronouns"),           # must NOT be pronouns
    ("fiilleri anlat",        "adjectives"),          # must NOT be adjectives
    ("sifatlari anlat",       "verbs"),               # must NOT be verbs
]
for msg, wrong_topic in ANTI_CONFUSION:
    t = extract_topic_from_message(msg) or ""
    ok(f"no confusion '{msg}'") if wrong_topic not in t.lower() else fail(f"confusion '{msg}'", f"got {t!r}")

print("\n=== TYPO: Intent Detection ===")
try:
    from server.intent import detect_intent as _intent_fn
except ImportError:
    _intent_fn = None

INTENT_CASES = [
    ("baan zamirleri anlat", "grammar"),
    ("zamirleri anlat",      "grammar"),
    ("fiilleri anlat",       "grammar"),
    ("sifatlari anlat",      "grammar"),
    ("past simple anlat",    "grammar"),
    ("merhaba",              "greeting"),
    ("bir ornek ver",        None),
    ("bir tane daha",        None),
]
for msg, expected_intent in INTENT_CASES:
    if _intent_fn is None:
        fail(f"intent fn missing '{msg[:25]}'"); continue
    try:
        intent = _intent_fn(msg)
        if expected_intent is None:
            ok(f"intent no crash '{msg[:25]}'")
        else:
            ok(f"intent '{msg[:25]}'-> {expected_intent}") if intent==expected_intent else fail(f"intent '{msg[:25]}'", f"got {intent!r}")
    except Exception as e:
        fail(f"intent crash '{msg[:25]}'", str(e)[:60])

print("\n=== TYPO: Follow-up Commands Return None Topic ===")
FOLLOW_UPS = ["bir tane daha","bir ornek ver","devam et","b","c","a",
              "neden","neden?","tamam","sonraki"]
for msg in FOLLOW_UPS:
    t = extract_topic_from_message(msg)
    ok(f"followup '{msg}' None") if t is None else fail(f"followup '{msg}'", f"got {t!r}")

print(f"\nTYPO/INTENT: {P}/{P+F} PASS, {F} FAIL")
if F: sys.exit(1)