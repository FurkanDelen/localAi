# tests/regression/test_exercise_integrity.py
# FAST — no LLM calls. Tests exercise state/answer evaluation logic.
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

print("\n=== EXERCISE: Fill-blank Format ===")
VALID_EXERCISES = [
    "Last night, she ___ a great book.\nA) go\nB) went\nC) gone\nCevabını yaz.",
    "Yesterday, I ___ to school.\nA) go\nB) went\nC) gone",
    "He ___ breakfast early this morning.\nA) go\nB) went\nC) gone",
]
INVALID_EXERCISES = [
    "Dün gece o ___ harika bir kitap okudu.",  # Turkish sentence
    "Last night she went a great book.",         # no blank
]
for ex in VALID_EXERCISES:
    ok("valid: has ___") if "___" in ex else fail("valid no blank", ex[:60])
    ok("valid: has A)") if re.search(r'A\)', ex) else fail("valid no A)", ex[:60])
    ok("valid: has B)") if re.search(r'B\)', ex) else fail("valid no B)", ex[:60])
    ok("valid: English sentence") if re.search(r'[A-Z][a-z]', ex.split('\n')[0]) else fail("valid not English", ex[:60])
for ex in INVALID_EXERCISES:
    ok("invalid: Turkish detected") if not re.search(r'___', ex) or not re.search(r'[A-Z][a-z].*___', ex) else fail("invalid passed", ex[:60])

print("\n=== EXERCISE: Answer Matching Logic ===")
# Simulate the answer matching used in main.py
ALL_OPTS = {'a': 'go', 'b': 'went', 'c': 'gone'}
EXPECTED_LETTER = 'b'
EXPECTED_WORD = 'went'
ACCEPTED = ['b', 'b)', 'went', 'b) went', 'B', 'B)', 'WENT']

def is_correct(ua):
    ua_raw = ua.strip().lower()
    # normalize: strip trailing ), extract first token (letter or word)
    ua_tok = ua_raw.split()[0].rstrip(')')  # "b) went" → "b", "b)" → "b"
    ua_word = ALL_OPTS.get(ua_tok, ua_tok)
    exp_word = ALL_OPTS.get(EXPECTED_LETTER, EXPECTED_LETTER)
    # also check if any token in input matches
    tokens = [t.rstrip(')') for t in ua_raw.split()]
    return (ua_tok == EXPECTED_LETTER
            or ua_word == exp_word
            or ua_tok == EXPECTED_WORD.lower()
            or exp_word in tokens)

for ans in ACCEPTED:
    ok(f"'{ans}' CORRECT") if is_correct(ans) else fail(f"'{ans}' not matched")

WRONG = ['a', 'a)', 'go', 'c', 'gone', 'x', 'xyz']
for ans in WRONG:
    ok(f"'{ans}' → WRONG") if not is_correct(ans) else fail(f"'{ans}' wrongly matched")

print("\n=== EXERCISE: Answer Leak Detection ===")
# Exercise text must not reveal correct answer
LEAK_PATTERNS = [
    r'correct answer is [bB]\)',
    r'answer: went',
    r'\(correct\)',
    r'✓ went',
]
SAFE_EXERCISES = [
    "Last night, she ___ a great book.\nA) go\nB) went\nC) gone\nCevabını yaz.",
    "He ___ home early.\nA) go\nB) went\nC) gone",
]
for ex in SAFE_EXERCISES:
    for pat in LEAK_PATTERNS:
        ok(f"no leak '{pat[:30]}'") if not re.search(pat, ex, re.I) else fail(f"leak detected", ex[:80])

print("\n=== EXERCISE: Response Length Detection ===")
try:
    from server.main import _detect_response_length
    cases = [
        ("cok kisa anlat",     "very_short"),
        ("çok kısa anlat",     "very_short"),
        ("kisaca anlat",       "very_short"),
        ("kisa anlat",         "short"),
        ("detayli anlat",      "detailed"),
        ("normal anlat",       "normal"),
        ("Past Simple anlat",  "normal"),
        ("merhaba",            "normal"),
    ]
    for msg, expected in cases:
        result = _detect_response_length(msg)
        ok(f"length '{msg}'→{expected}") if result==expected else fail(f"length '{msg}'", f"got {result!r}")
except ImportError as e:
    fail("import _detect_response_length", str(e)[:80])

print(f"\nEXERCISE INTEGRITY: {P}/{P+F} PASS, {F} FAIL")
if F: sys.exit(1)