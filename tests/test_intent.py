import sys as _sys
if hasattr(_sys.stdout, "reconfigure"):
    try: _sys.stdout.reconfigure(encoding="utf-8")
    except: pass
if hasattr(_sys.stderr, "reconfigure"):
    try: _sys.stderr.reconfigure(encoding="utf-8")
    except: pass

"""
test_intent.py — Intent classification regression tests
Run: python tests/test_intent.py
"""
import sys
sys.path.insert(0, '.')
from server.intent import detect_intent, should_use_rag, should_use_memory

TESTS = [
    # (message, expected_intent, rag_expected)
    # --- SELF INTRO ---
    ("Sen kimsin?",                    "self_intro",      False),
    ("Kendini bana tanit",             "self_intro",      False),
    ("Who are you?",                   "self_intro",      False),
    ("What are you?",                  "self_intro",      False),
    ("Introduce yourself",             "self_intro",      False),
    ("What can you do?",               "self_intro",      False),
    ("Are you ChatGPT?",               "self_intro",      False),
    ("Ne yapabiliyorsun?",             "self_intro",      False),

    # --- GREETING ---
    ("Merhaba",                        "greeting",        False),
    ("Hi",                             "greeting",        False),
    ("How are you?",                   "greeting",        False),

    # --- CASUAL ---
    ("Tamam",                          "casual",          False),
    ("Thanks",                         "casual",          False),

    # --- CURRENT INFO (must NOT be grammar/correction) ---
    ("iphone 18 ne kadar pahali",      "current_info",    False),
    ("iPhone 18 ne kadar?",            "current_info",    False),
    ("Bugün hava nasil?",              "current_info",    False),
    ("Dolar ne kadar?",                "current_info",    False),
    ("Kac para iPhone 15?",            "current_info",    False),

    # --- GENERAL QUESTION (must NOT be english/correction) ---
    ("Python nedir?",                  "coding",           False),
    ("Yapay zeka nedir?",              "general_question", False),
    ("What is machine learning?",      "general_question", False),
    ("Bugün yoruldum",                 "casual",          False),

    # --- GRAMMAR ---
    ("Present perfect tense anlat",    "grammar",         True),
    ("Present perfect'i anlat",        "grammar",         True),
    ("Explain present perfect tense",  "grammar",         True),
    ("Past simple nasil kullanilir",   "grammar",         True),

    # --- VOCABULARY ---
    ("Improve ne demek?",              "vocabulary",      True),
    ("What does improve mean?",        "vocabulary",      True),
    ("Collocation nedir?",             "vocabulary",      True),
    ("Phrasal verb ornekleri",         "vocabulary",      True),

    # --- CORRECTION ---
    ("I has went to school dogru mu?", "correction",      True),
    ("Correct my sentence: I has went","correction",      True),
    ("Fix my English please",          "correction",      True),
    ("Is this grammatically correct?", "correction",      True),

    # --- READING ---
    ("Bana B1 seviyesinde reading hazirla", "reading",    True),
    ("Generate a B1 reading passage",  "reading",         True),
    ("B2 level reading text yaz",      "reading",         True),

    # --- QUIZ ---
    ("Quiz yap",                       "quiz",            True),
    ("10 soruluk vocabulary quiz yap", "quiz",            True),
    ("Give me a quiz",                 "quiz",            True),

    # --- ENGLISH PRACTICE ---
    ("Benimle ingilizce konuş",        "speaking_practice", False),
    ("Let's practice English",         "english",         True),
    ("Ingilizcemi gelistirmek istiyorum", "english",      True),
]

# Critical regression: these must NEVER be classified as grammar/correction/english
NEVER_ENGLISH = [
    "iphone 18 ne kadar pahali",
    "iPhone 18 ne kadar?",
    "Bugün hava nasil?",
    "Dolar ne kadar?",
    "Python nedir?",
    "Bugün yoruldum",
]

def run():
    passed = 0
    failed = 0
    regression_ok = True

    print("=" * 60)
    print("Intent Classification Tests")
    print("=" * 60)

    for msg, expected, rag_exp in TESTS:
        got = detect_intent(msg)
        rag_got = should_use_rag(got)
        ok = (got == expected) and (rag_got == rag_exp)
        if ok:
            passed += 1
        else:
            failed += 1
            print(f"  FAIL [{msg}]")
            if got != expected:
                print(f"       intent: expected={expected} got={got}")
            if rag_got != rag_exp:
                print(f"       rag: expected={rag_exp} got={rag_got}")

    print()
    print("=" * 60)
    print("Critical Regression: must NOT be english/grammar/correction")
    print("=" * 60)
    for msg in NEVER_ENGLISH:
        got = detect_intent(msg)
        bad = got in ("english", "grammar", "correction", "vocabulary")
        if bad:
            regression_ok = False
            print(f"  REGRESSION FAIL [{msg}] -> got={got}")
        else:
            print(f"  OK [{msg}] -> {got}")

    print()
    print("=" * 60)
    print(f"RESULTS: {passed} passed, {failed} failed out of {len(TESTS)}")
    if regression_ok:
        print("REGRESSION: all critical cases OK")
    else:
        print("REGRESSION: FAILURES DETECTED")
    print("=" * 60)
    return failed == 0 and regression_ok

if __name__ == "__main__":
    ok = run()
    sys.exit(0 if ok else 1)