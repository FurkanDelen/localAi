# tests/test_profile_adaptation.py
# Regression tests for profile-driven content adaptation (Milestone A / v0.5.0)
# Tests resolve_adaptation() logic without making LLM calls.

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

from server.profile_adaptation import resolve_adaptation, build_weak_areas_note

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"

results: list[tuple[str, bool, str]] = []


def check(name: str, condition: bool, detail: str = ""):
    status = PASS if condition else FAIL
    results.append((name, condition, detail))
    print(f"  {status}  {name}" + (f" — {detail}" if detail else ""))


print("\n" + "="*60)
print("Profile Adaptation Regression Tests")
print("="*60)

# ── Test 1: Empty request + full profile ─────────────────────────
print("\n[1] Empty request + full profile")
profile = {
    "current_level": "B2",
    "preferred_topics": ["artificial intelligence", "climate change"],
    "weak_areas": ["articles", "passive voice"],
}
r = resolve_adaptation(profile=profile)
check("effective_level = B2", r["effective_level"] == "B2", r["effective_level"])
check("topic from preferred_topics", r["effective_topic"] in profile["preferred_topics"], r["effective_topic"])
check("profile_used = True", r["profile_used"] is True)
check("weak_areas_injected", len(r["weak_areas_injected"]) > 0)
check("adaptation_reasons not empty", len(r["adaptation_reasons"]) > 0)

# ── Test 2: Manual level overrides profile ────────────────────────
print("\n[2] Manual level overrides profile")
r = resolve_adaptation(profile=profile, requested_level="A1")
check("effective_level = A1 (manual wins)", r["effective_level"] == "A1", r["effective_level"])
check("reason mentions 'from request'", any("from request" in s for s in r["adaptation_reasons"]))

# ── Test 3: Manual topic overrides profile ────────────────────────
print("\n[3] Manual topic overrides profile")
r = resolve_adaptation(profile=profile, requested_topic="space exploration")
check("topic = space exploration", r["effective_topic"] == "space exploration", r["effective_topic"])
check("reason mentions 'from request'", any("from request" in s for s in r["adaptation_reasons"]))

# ── Test 4: Empty profile -> safe defaults ─────────────────────────
print("\n[4] Empty profile -> safe defaults")
r = resolve_adaptation(profile={})
check("effective_level = B1 (default)", r["effective_level"] == "B1", r["effective_level"])
check("topic is non-empty string", isinstance(r["effective_topic"], str) and len(r["effective_topic"]) > 0)
check("profile_used = False", r["profile_used"] is False)
check("reason mentions 'default fallback'", any("default" in s for s in r["adaptation_reasons"]))

# ── Test 5: weak_areas grammar focus ─────────────────────────────
print("\n[5] weak_areas drives grammar_focus")
profile_grammar = {"current_level": "B1", "weak_areas": ["conditional sentences", "phrasal verbs"]}
r = resolve_adaptation(profile=profile_grammar)
check("grammar_focus derived from weak_areas",
      "conditional" in r["effective_grammar_focus"].lower(),
      r["effective_grammar_focus"])

# ── Test 6: preferred_topics empty -> level pool selection ─────────
print("\n[6] No preferred_topics -> level pool auto-selection")
r = resolve_adaptation(profile={"current_level": "C1", "preferred_topics": []})
check("effective_level = C1", r["effective_level"] == "C1")
check("topic auto-selected (non-empty)", len(r["effective_topic"]) > 0)
check("reason mentions 'auto-selected'", any("auto-selected" in s for s in r["adaptation_reasons"]))

# ── Test 7: Manual grammar_focus overrides weak_areas ────────────
print("\n[7] Manual grammar_focus overrides weak_areas")
r = resolve_adaptation(
    profile={"current_level": "B2", "weak_areas": ["articles"]},
    requested_grammar_focus="reported speech"
)
check("grammar_focus = reported speech", r["effective_grammar_focus"] == "reported speech")

# ── Test 8: build_weak_areas_note ────────────────────────────────
print("\n[8] build_weak_areas_note")
note = build_weak_areas_note(["articles", "tenses"], "B1")
check("note is non-empty", len(note) > 0)
check("note mentions B1", "B1" in note)
check("note mentions articles", "articles" in note)

note_empty = build_weak_areas_note([], "B1")
check("empty weak_areas -> empty note", note_empty == "")

# ── Test 9: Level normalisation (lowercase input) ────────────────
print("\n[9] Level normalisation")
r = resolve_adaptation(profile={"current_level": "b2"}, requested_level="a1")
check("lowercase level normalised to A1", r["effective_level"] == "A1")

# ── Test 10: All CEFR levels have topic pool ─────────────────────
print("\n[10] All CEFR levels have topic pool")
from server.profile_adaptation import _LEVEL_TOPICS
for lvl in ["A1", "A2", "B1", "B2", "C1", "C2"]:
    r = resolve_adaptation(profile={"current_level": lvl, "preferred_topics": []})
    check(f"{lvl} auto-topic non-empty", len(r["effective_topic"]) > 0)

# ── Summary ──────────────────────────────────────────────────────
print("\n" + "="*60)
passed = sum(1 for _, ok, _ in results if ok)
failed = sum(1 for _, ok, _ in results if not ok)
print(f"RESULTS: {passed} passed, {failed} failed out of {len(results)}")
if failed > 0:
    print("\nFailed tests:")
    for name, ok, detail in results:
        if not ok:
            print(f"  FAIL  {name}  {detail}")
print("="*60)
sys.exit(0 if failed == 0 else 1)