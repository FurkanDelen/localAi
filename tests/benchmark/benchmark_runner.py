"""
LinguaForge AI Teacher — Benchmark Runner
Usage:
  python tests/benchmark/benchmark_runner.py           # fast (no LLM)
  python tests/benchmark/benchmark_runner.py --llm     # include LLM tests (slow)
"""
import json, sys, os, re, time, argparse
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from server.session_state import extract_topic_from_message
from server.intent import detect_intent

try:
    from server.main import _detect_response_length
    HAS_RL = True
except ImportError:
    HAS_RL = False

BASE = os.path.dirname(os.path.abspath(__file__))

# ── Load cases ──────────────────────────────────────────────────
def load_cases():
    gold = json.load(open(os.path.join(BASE,'benchmark_cases.json'),encoding='utf-8'))['golden_cases']
    adv  = json.load(open(os.path.join(BASE,'adversarial_cases.json'),encoding='utf-8'))['adversarial_cases']
    return gold, adv

# ── Alias map ──────────────────────────────────────────────────
_ALIASES = {
    'past simple':['past simple','past_simple','gecmis'],
    'present continuous':['present continuous','present_continuous'],
    'present perfect':['present perfect','present_perfect'],
    'pronouns':['pronouns','pronoun','zamir'],
    'time expressions':['time expressions','time_expressions','zaman ifade'],
    'tenses':['tenses','tense','zaman'],
    'verbs':['verbs','verb','fiil'],
    'adjectives':['adjectives','adjective','sifat'],
    'adverbs':['adverbs','adverb','zarf'],
    'prepositions':['prepositions','preposition','edat'],
    'conjunctions':['conjunctions','conjunction','baglac'],
    'modal verbs':['modal verbs','modal_verbs'],
    'articles':['articles','article'],
    'conditionals':['conditionals','conditional'],
    'passive voice':['passive voice','passive_voice'],
    'phrasal verbs':['phrasal verbs','phrasal_verbs'],
    'nouns':['nouns','noun','isim'],
}

def topic_ok(d,e):
    if not d or not e: return False
    d=d.lower().replace('_',' '); e=e.lower().replace('_',' ')
    if d==e: return True
    return any(a in d or d in a for a in _ALIASES.get(e,[e]))

def topic_bad(d,fl):
    if not d or not fl: return False
    d=d.lower().replace('_',' ')
    for f in fl:
        if any(a in d for a in _ALIASES.get(f.lower(),[f.lower()])): return True
    return False

# ── Evaluate single case (fast, no LLM) ────────────────────────
def eval_case(case):
    msg = case['msg']
    errors = []
    if case.get('needs_context'): return 'SKIP', []

    # Intent
    if 'exp_intent' in case:
        got = detect_intent(msg)
        if got != case['exp_intent']:
            errors.append(f"INTENT: got={got!r} exp={case['exp_intent']!r}")

    # Topic
    if 'exp_topic' in case or 'must_not_topic' in case:
        got = extract_topic_from_message(msg)
        if 'exp_topic' in case and not topic_ok(got, case['exp_topic']):
            errors.append(f"TOPIC: got={got!r} exp={case['exp_topic']!r}")
        if 'must_not_topic' in case and topic_bad(got, case['must_not_topic']):
            errors.append(f"TOPIC_CONFLICT: got={got!r} forbidden={case['must_not_topic']}")

    # Response length
    if 'exp_length' in case and HAS_RL:
        got = _detect_response_length(msg)
        if got != case['exp_length']:
            errors.append(f"LENGTH: got={got!r} exp={case['exp_length']!r}")

    return ('FAIL' if errors else 'PASS'), errors

# ── Failure classification ─────────────────────────────────────
def classify(errors):
    for e in errors:
        if 'INTENT' in e: return 'INTENT_MISCLASSIFICATION'
        if 'TOPIC_CONFLICT' in e: return 'TOPIC_MISCLASSIFICATION'
        if 'TOPIC' in e: return 'TOPIC_MISCLASSIFICATION'
        if 'LENGTH' in e: return 'LENGTH_FAILURE'
    return 'OTHER'

# ── Run suite ──────────────────────────────────────────────────
def run_suite(cases, label):
    passed=0; failed=0; skipped=0
    failures=[]
    for case in cases:
        status, errors = eval_case(case)
        if status == 'SKIP': skipped+=1; continue
        if status == 'PASS': passed+=1
        else:
            failed+=1
            failures.append({'id':case['id'],'msg':case['msg'],
                              'errors':errors,'class':classify(errors)})
    total = passed+failed
    pct = 100*passed/total if total else 0
    print(f"\n{'='*55}")
    print(f"{label}: {passed}/{total} PASS ({pct:.1f}%) | {skipped} skipped")
    print(f"{'='*55}")
    for f in failures:
        print(f"  FAIL [{f['id']}] ({f['class']}) '{f['msg']}'")
        for e in f['errors']: print(f"       {e}")
    return passed, failed, skipped, failures

# ── Main ───────────────────────────────────────────────────────
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--llm', action='store_true', help='Include LLM tests')
    args = parser.parse_args()

    t0 = time.time()
    gold, adv = load_cases()

    gp,gf,gs,gfails = run_suite(gold,  'GOLDEN    ')
    ap,af,as_,afails = run_suite(adv,   'ADVERSARIAL')

    total_p = gp+ap; total_f = gf+af; total_all = total_p+total_f
    overall = 100*total_p/total_all if total_all else 0

    print(f"\n{'='*55}")
    print(f"BENCHMARK SUMMARY  ({time.time()-t0:.1f}s)")
    print(f"{'='*55}")
    print(f"Golden:      {gp}/{gp+gf} ({100*gp/(gp+gf) if gp+gf else 0:.1f}%)")
    print(f"Adversarial: {ap}/{ap+af} ({100*ap/(ap+af) if ap+af else 0:.1f}%)")
    print(f"OVERALL:     {total_p}/{total_all} ({overall:.1f}%)")
    if gfails+afails:
        print(f"\nFailed cases ({len(gfails+afails)}):")
        for f in gfails+afails:
            print(f"  {f['id']:10} {f['class']:30} '{f['msg'][:50]}'")
    else:
        print("\nAll cases PASS!")
    sys.exit(0 if total_f == 0 else 1)