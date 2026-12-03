"""LinguaForge — Golden Test Suite (FAST, no LLM). Run: pytest tests/benchmark/test_golden.py -v"""
import json, sys, os
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from server.session_state import extract_topic_from_message
from server.intent import detect_intent

CASES_FILE = os.path.join(os.path.dirname(__file__), 'benchmark_cases.json')
with open(CASES_FILE, encoding='utf-8') as f:
    GOLDEN = json.load(f)['golden_cases']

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
}

def topic_ok(detected, expected):
    if detected is None or expected is None: return False
    d = (detected or '').lower().replace('_',' ')
    e = (expected or '').lower().replace('_',' ')
    if d == e: return True
    return any(a in d or d in a for a in _ALIASES.get(e, [e]))

def topic_bad(detected, forbidden):
    if not detected or not forbidden: return False
    d = (detected or '').lower().replace('_',' ')
    for f in forbidden:
        if any(a in d for a in _ALIASES.get(f.replace('_',' '), [f])): return True
    return False

# Intent tests (no LLM)
_intent_cases = [g for g in GOLDEN if 'exp_intent' in g and not g.get('needs_context')]
@pytest.mark.parametrize("case", _intent_cases, ids=[g['id'] for g in _intent_cases])
def test_intent(case):
    got = detect_intent(case['msg'])
    assert got == case['exp_intent'], f"[{case['id']}] '{case['msg']}' intent={got!r} exp={case['exp_intent']!r}"

# Topic tests (no LLM)
_topic_cases = [g for g in GOLDEN if 'exp_topic' in g and not g.get('needs_context')]
@pytest.mark.parametrize("case", _topic_cases, ids=[g['id'] for g in _topic_cases])
def test_topic(case):
    got = extract_topic_from_message(case['msg'])
    exp = case.get('exp_topic')
    bad = case.get('must_not_topic', [])
    if exp:
        assert topic_ok(got, exp), f"[{case['id']}] '{case['msg']}' topic={got!r} exp={exp!r}"
    if bad:
        assert not topic_bad(got, bad), f"[{case['id']}] '{case['msg']}' topic={got!r} conflicts {bad}"

# Topic confusion tests (E category — critical regression)
_e_cases = [g for g in GOLDEN if g['cat'] == 'E']
@pytest.mark.parametrize("case", _e_cases, ids=[g['id'] for g in _e_cases])
def test_topic_confusion(case):
    got = extract_topic_from_message(case['msg'])
    exp = case.get('exp_topic')
    bad = case.get('must_not_topic', [])
    if exp: assert topic_ok(got, exp), f"[{case['id']}] '{case['msg']}' → {got!r} exp {exp!r}"
    if bad: assert not topic_bad(got, bad), f"[{case['id']}] '{case['msg']}' → {got!r} forbidden {bad}"

# Typo tolerance tests (A category)
_a_cases = [g for g in GOLDEN if g['cat'] == 'A']
@pytest.mark.parametrize("case", _a_cases, ids=[g['id'] for g in _a_cases])
def test_typo_tolerance(case):
    got_i = detect_intent(case['msg'])
    got_t = extract_topic_from_message(case['msg'])
    if 'exp_intent' in case:
        assert got_i == case['exp_intent'], f"[{case['id']}] '{case['msg']}' intent={got_i!r}"
    if 'exp_topic' in case:
        assert topic_ok(got_t, case['exp_topic']), f"[{case['id']}] '{case['msg']}' topic={got_t!r} exp={case['exp_topic']!r}"

# Response length tests (no LLM)
try:
    from server.main import _detect_response_length as _drl
    _HAS_RL = True
except ImportError:
    _HAS_RL = False

_rl_cases = [g for g in GOLDEN if 'exp_length' in g and not g.get('needs_context')]
@pytest.mark.skipif(not _HAS_RL, reason="_detect_response_length not importable")
@pytest.mark.parametrize("case", _rl_cases, ids=[g['id'] for g in _rl_cases])
def test_response_length(case):
    got = _drl(case['msg'])
    assert got == case['exp_length'], f"[{case['id']}] '{case['msg']}' length={got!r} exp={case['exp_length']!r}"

# B category: Turkish/English mixing intent
_b_cases = [g for g in GOLDEN if g['cat'] == 'B' and 'exp_intent' in g]
@pytest.mark.parametrize("case", _b_cases, ids=[g['id'] for g in _b_cases])
def test_mixed_language_intent(case):
    got = detect_intent(case['msg'])
    assert got == case['exp_intent'], f"[{case['id']}] '{case['msg']}' intent={got!r} exp={case['exp_intent']!r}"

# G category: Irregular verb intent (no pattern check — needs LLM)
_g_cases = [g for g in GOLDEN if g['cat'] == 'G' and 'exp_intent' in g]
@pytest.mark.parametrize("case", _g_cases, ids=[g['id'] for g in _g_cases])
def test_irregular_verb_intent(case):
    got = detect_intent(case['msg'])
    assert got == case['exp_intent'], f"[{case['id']}] '{case['msg']}' intent={got!r} exp={case['exp_intent']!r}"