"""LinguaForge — Adversarial Test Suite (FAST, no LLM). Run: pytest tests/benchmark/test_adversarial.py -v"""
import json, sys, os
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from server.session_state import extract_topic_from_message
from server.intent import detect_intent

ADV_FILE = os.path.join(os.path.dirname(__file__), 'adversarial_cases.json')
with open(ADV_FILE, encoding='utf-8') as f:
    CASES = json.load(f)['adversarial_cases']

_ALIASES = {
    'past simple': ['past simple','past_simple','gecmis','gecmis zaman'],
    'present continuous': ['present continuous','present_continuous'],
    'present perfect': ['present perfect','present_perfect'],
    'pronouns': ['pronouns','pronoun','zamir'],
    'time expressions': ['time expressions','time_expressions','zaman ifade'],
    'tenses': ['tenses','tense','zaman'],
    'verbs': ['verbs','verb','fiil'],
    'adjectives': ['adjectives','adjective','sifat'],
    'adverbs': ['adverbs','adverb','zarf'],
    'prepositions': ['prepositions','preposition','edat'],
    'conjunctions': ['conjunctions','conjunction','baglac'],
    'modal verbs': ['modal verbs','modal_verbs'],
    'articles': ['articles','article'],
    'conditionals': ['conditionals','conditional'],
    'passive voice': ['passive voice','passive_voice'],
    'phrasal verbs': ['phrasal verbs','phrasal_verbs'],
    'nouns': ['nouns','noun','isim'],
    'collocations': ['collocations','collocation'],
    'gerunds': ['gerunds','gerund'],
    'infinitives': ['infinitives','infinitive'],
    'comparatives': ['comparatives','comparative'],
    'superlatives': ['superlatives','superlative'],
    'relative clauses': ['relative clauses','relative_clauses'],
    'reported speech': ['reported speech','reported_speech'],
}

def topic_ok(detected, expected):
    if not detected or not expected: return False
    d = (detected or '').lower().replace('_',' ')
    e = (expected or '').lower().replace('_',' ')
    if d == e: return True
    return any(a in d or d in a for a in _ALIASES.get(e, [e]))

def topic_bad(detected, forbidden_list):
    if not detected or not forbidden_list: return False
    d = (detected or '').lower().replace('_',' ')
    for f in forbidden_list:
        fe = f.lower().replace('_',' ')
        if any(a in d for a in _ALIASES.get(fe, [fe])): return True
    return False

# Filter out context-dependent cases for fast (no-LLM) tests
_fast = [c for c in CASES if not c.get('needs_context')]

# ── Intent tests ──
_intent_cases = [c for c in _fast if 'exp_intent' in c]
@pytest.mark.parametrize("case", _intent_cases, ids=[c['id'] for c in _intent_cases])
def test_adv_intent(case):
    got = detect_intent(case['msg'])
    assert got == case['exp_intent'], \
        f"[{case['id']}] '{case['msg']}' intent={got!r} expected={case['exp_intent']!r}"

# ── Topic tests ──
_topic_cases = [c for c in _fast if 'exp_topic' in c]
@pytest.mark.parametrize("case", _topic_cases, ids=[c['id'] for c in _topic_cases])
def test_adv_topic(case):
    got = extract_topic_from_message(case['msg'])
    exp = case.get('exp_topic')
    bad = case.get('must_not_topic', [])
    if exp:
        assert topic_ok(got, exp), \
            f"[{case['id']}] '{case['msg']}' topic={got!r} expected={exp!r}"
    if bad:
        assert not topic_bad(got, bad), \
            f"[{case['id']}] '{case['msg']}' topic={got!r} conflicts {bad}"

# ── Topic confusion tests (E category) ──
_e_cases = [c for c in CASES if c['cat'] == 'E']
@pytest.mark.parametrize("case", _e_cases, ids=[c['id'] for c in _e_cases])
def test_adv_topic_confusion(case):
    got = extract_topic_from_message(case['msg'])
    exp = case.get('exp_topic')
    bad = case.get('must_not_topic', [])
    if exp: assert topic_ok(got, exp), f"[{case['id']}] '{case['msg']}' → {got!r} exp {exp!r}"
    if bad: assert not topic_bad(got, bad), f"[{case['id']}] '{case['msg']}' → {got!r} forbidden {bad}"

# ── Typo tolerance (A category) ──
_a_cases = [c for c in CASES if c['cat'] == 'A']
@pytest.mark.parametrize("case", _a_cases, ids=[c['id'] for c in _a_cases])
def test_adv_typo(case):
    got_i = detect_intent(case['msg'])
    got_t = extract_topic_from_message(case['msg'])
    if 'exp_intent' in case:
        assert got_i == case['exp_intent'], \
            f"[{case['id']}] '{case['msg']}' intent={got_i!r} exp={case['exp_intent']!r}"
    if 'exp_topic' in case:
        assert topic_ok(got_t, case['exp_topic']), \
            f"[{case['id']}] '{case['msg']}' topic={got_t!r} exp={case['exp_topic']!r}"

# ── Turkish/English mixing (B category) ──
_b_cases = [c for c in CASES if c['cat'] == 'B' and 'exp_intent' in c]
@pytest.mark.parametrize("case", _b_cases, ids=[c['id'] for c in _b_cases])
def test_adv_mixed_lang(case):
    got = detect_intent(case['msg'])
    assert got == case['exp_intent'], \
        f"[{case['id']}] '{case['msg']}' intent={got!r} exp={case['exp_intent']!r}"

# ── Response length (H category, no context) ──
try:
    from server.main import _detect_response_length as _drl
    _HAS_RL = True
except ImportError:
    _HAS_RL = False

_h_cases = [c for c in CASES if c['cat'] == 'H' and 'exp_length' in c and not c.get('needs_context')]
@pytest.mark.skipif(not _HAS_RL, reason="_detect_response_length not importable")
@pytest.mark.parametrize("case", _h_cases, ids=[c['id'] for c in _h_cases])
def test_adv_response_length(case):
    got = _drl(case['msg'])
    assert got == case['exp_length'], \
        f"[{case['id']}] '{case['msg']}' length={got!r} exp={case['exp_length']!r}"