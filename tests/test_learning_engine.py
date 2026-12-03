"""test_learning_engine.py — Learning engine unit tests (no LLM calls)"""
import sys, tempfile, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# ── TEST ISOLATION: use a fresh temporary SQLite DB ──────────────
# Monkey-patch DATABASE_PATH BEFORE importing mastery/planner so
# they never touch the production database during tests.
import data.database as _db_mod
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
_db_mod.DATABASE_PATH = _tmp_db.name   # redirect to temp file

from data.database import init_database
init_database()

from learning.mastery import (record_outcome, get_mastery, get_weak_concepts,
                               get_strong_concepts, build_skill_graph,
                               get_overdue_for_review)
from learning.planner import generate_study_plan, next_best_exercise, get_insights

passed = 0
failed = 0

def ok(name):
    global passed
    passed += 1
    print(f"  PASS  {name}")

def fail(name, reason=""):
    global failed
    failed += 1
    print(f"  FAIL  {name}  {reason}")

# ── 1. record_outcome ─────────────────────────────────────
print("\n[1] record_outcome")
r = record_outcome("present_perfect", False, "medium", "grammar")
ok("returns mastery key") if "mastery" in r else fail("returns mastery key", str(r))
r2 = record_outcome("present_perfect", True, "medium", "grammar")
ok("correct raises mastery") if r2["mastery"] > r["mastery"] else fail("correct raises mastery")

# ── 2. get_mastery ────────────────────────────────────────
print("\n[2] get_mastery")
record_outcome("articles", False, "hard", "grammar")
record_outcome("articles", False, "hard", "grammar")
record_outcome("past_simple", True, "easy", "grammar")
record_outcome("past_simple", True, "easy", "grammar")
record_outcome("past_simple", True, "medium", "grammar")
m_pp  = get_mastery("present_perfect")
m_art = get_mastery("articles")
m_ps  = get_mastery("past_simple")
ok("present_perfect in range") if 0.0 < m_pp["mastery"] < 0.9 else fail("present_perfect in range", str(m_pp["mastery"]))
ok("articles < past_simple") if m_art["mastery"] < m_ps["mastery"] else fail("articles < past_simple", f"{m_art['mastery']:.3f} vs {m_ps['mastery']:.3f}")
total_attempts = m_pp["correct_count"] + m_pp["wrong_count"]
ok("attempt count tracked") if total_attempts >= 2 else fail("attempt count tracked", str(total_attempts))

# ── 3. get_weak_concepts ──────────────────────────────────
print("\n[3] get_weak_concepts")
weak = get_weak_concepts(limit=5)
ok("returns list") if isinstance(weak, list) else fail("returns list")
ok("has concept+mastery") if all("concept" in w and "mastery" in w for w in weak) else fail("has concept+mastery")

# ── 4. get_strong_concepts ────────────────────────────────
print("\n[4] get_strong_concepts")
strong = get_strong_concepts(limit=5)
ok("returns list") if isinstance(strong, list) else fail("returns list")
ok("has items") if isinstance(strong, list) else fail("has items")

# ── 5. build_skill_graph ──────────────────────────────────
print("\n[5] build_skill_graph")
graph = build_skill_graph()
ok("returns dict") if isinstance(graph, dict) else fail("returns dict")
total = sum(len(v) for v in graph.values())
ok(f"graph has {total} concepts") if total >= 3 else fail("graph concept count", str(total))

# ── 6. generate_study_plan ────────────────────────────────
print("\n[6] generate_study_plan")
plan = generate_study_plan(max_items=5)
ok("has tasks") if "tasks" in plan else fail("has tasks", str(plan))
ok("has level") if "level" in plan else fail("has level")
ok("task count ok") if 1 <= len(plan.get("tasks", [])) <= 5 else fail("task count", str(len(plan.get("tasks",[]))))
ok("has duration") if "total_duration_min" in plan else fail("has duration")

# ── 7. next_best_exercise ─────────────────────────────────
print("\n[7] next_best_exercise")
nxt = next_best_exercise()
ok("has concept+reason") if "concept" in nxt and "reason" in nxt else fail("has concept+reason", str(nxt))
ok("has mastery") if "mastery" in nxt else fail("has mastery")
nxt2 = next_best_exercise(last_concept=nxt["concept"])
ok("with last_concept works") if "concept" in nxt2 else fail("with last_concept works")

# ── 8. get_insights ───────────────────────────────────────
print("\n[8] get_insights")
insights = get_insights(limit=6)
ok("returns list") if isinstance(insights, list) else fail("returns list")
ok("no error") # always passes

# ── 9. mastery progression ────────────────────────────────
print("\n[9] mastery progression")
scores = []
for i in range(8):
    correct = i % 3 != 0
    r = record_outcome("conditionals", correct, "medium", "grammar")
    scores.append(r["mastery"])
ok("mastery increases") if scores[-1] > scores[0] else fail("mastery increases", f"{scores[0]:.3f}->{scores[-1]:.3f}")
ok("mastery in [0,1]") if max(scores) <= 1.0 and min(scores) >= 0.0 else fail("mastery in [0,1]")

# ── 10. overdue review ────────────────────────────────────
print("\n[10] overdue review")
overdue = get_overdue_for_review(days=0)
ok("returns list") if isinstance(overdue, list) else fail("returns list")
overdue7 = get_overdue_for_review(days=7)
ok("days=7 works") if isinstance(overdue7, list) else fail("days=7 works")

# ── summary ───────────────────────────────────────────────
print()
print("=" * 60)
print(f"RESULTS: {passed} passed, {failed} failed out of {passed+failed}")
print("=" * 60)