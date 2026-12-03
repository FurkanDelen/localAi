# tests/regression/run_regression.py
# Master regression runner — FAST (no LLM calls)
# Usage: python tests/regression/run_regression.py
import subprocess, sys, time
from pathlib import Path

PYTHON = sys.executable
BASE = Path(__file__).parent

SUITES = [
    ("Grammar Accuracy",    BASE / "test_grammar_accuracy.py"),
    ("Translation Quality", BASE / "test_translation_quality.py"),
    ("Typo/Intent",         BASE / "test_typo_intent.py"),
    ("RAG Grounding",       BASE / "test_rag_grounding.py"),
    ("Exercise Integrity",  BASE / "test_exercise_integrity.py"),
    ("Teacher Behavior",    BASE / "test_teacher_behavior.py"),
]

SEPARATOR = "=" * 55
total_pass = total_fail = 0
results = []
t0 = time.time()

print(f"\n{SEPARATOR}")
print("  AI TEACHER REGRESSION SHIELD — FAST SUITE")
print(f"{SEPARATOR}\n")

for name, path in SUITES:
    if not path.exists():
        print(f"  SKIP  {name}  (file not found)")
        results.append((name, None, None))
        continue
    r = subprocess.run([PYTHON, str(path)], capture_output=True, text=True,
                       cwd=str(BASE.parent.parent))
    out = r.stdout + r.stderr
    # count PASS/FAIL lines
    p = out.count("  PASS  ")
    f = out.count("  FAIL  ")
    total_pass += p; total_fail += f
    status = "PASS" if r.returncode == 0 else "FAIL"
    results.append((name, p, f, status, out))
    indicator = "✓" if status=="PASS" else "✗"
    print(f"  {indicator} {name:25s}  {p}/{p+f} ({status})")
    if status == "FAIL":
        # print failed lines
        for line in out.splitlines():
            if "FAIL" in line:
                print(f"      {line.strip()}")

elapsed = time.time() - t0
total = total_pass + total_fail

print(f"\n{SEPARATOR}")
print(f"  REGRESSION SUMMARY  ({elapsed:.1f}s)")
print(f"{SEPARATOR}")
print(f"  Total:  {total_pass}/{total} PASS,  {total_fail} FAIL")
print()
for r in results:
    if len(r) == 5:
        name, p, f, status, _ = r
        marker = "✓" if status=="PASS" else "✗"
        print(f"  {marker} {name:25s}  {p}/{p+f}")
    else:
        print(f"  - {r[0]:25s}  SKIP")

if total_fail == 0:
    print(f"\n  ALL PASS — AI TEACHER REGRESSION SHIELD OK")
else:
    print(f"\n  REGRESSION FAILURES: {total_fail}")

print(f"{SEPARATOR}\n")
sys.exit(0 if total_fail == 0 else 1)