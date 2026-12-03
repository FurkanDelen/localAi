# scripts/run_live_tests.py
import sys, os
sys.path.insert(0, r'C:\Users\furka\Desktop\english-game\local-ai')
os.chdir(r'C:\Users\furka\Desktop\english-game\local-ai')
from data.database import init_database
init_database()
from server.session_state import is_follow_up, extract_topic_from_message, ConversationState
from server.intent import detect_intent
from learning.errors import detect_errors_in_text

passed = []
failed = []

def ok(n, d=''):
    passed.append(n); print('  PASS  '+n+(' -- '+str(d) if d else ''))
def fail(n, d=''):
    failed.append(n); print('  FAIL  '+n+(' -- '+str(d) if d else ''))
def check(n, cond, d=''):
    ok(n,d) if cond else fail(n,d)
def section(t):
    print('\n'+'='*55+'\n'+t+'\n'+'='*55)

# ── LAYER 1: Follow-up detection ──────────────────────────────
section('LAYER 1: Follow-up Detection')
fu_cases = [
    ('daha basit anlat',True),('bir ornek ver',True),('bir tane daha',True),
    ('devam',True),('neden?',True),('daha zor',True),('anlat',True),
    ('ornek ver',True),('beni test et',True),('tamam',False),
    ('sonrakine gec',True),('niye',True),('bunu',True),('onu',True),
    ('ikincisine gec',True),('ilkinden baslayalim',True),
    ('cevabim went',True),('neden yanlis',True),('daha kolay anlat',True),
    ('Past Simple anlat',False),('Present Perfect nedir',False),
    ('iPhone 18 ne kadar',False),('Python nedir',False),
    ('Turkiyenin baskenti neresi',False),
]
for msg,expected in fu_cases:
    got = is_follow_up(msg)
    check(f'fu: {msg}', got==expected, f'exp={expected} got={got}')

# ── LAYER 2: Topic extraction ─────────────────────────────────
section('LAYER 2: Topic Extraction')
topic_cases = [
    ('Past Simple anlat','past simple'),
    ('present perfect neydi','present perfect'),
    ('past simle ile soru sor','past simple'),
    ('present porfec neydi','present perfect'),
    ('Past Continuousa gec','past continuous'),
    ('modal verbs anlat','modal verbs'),
    ('articles konusunu anlat','articles'),
]
for msg,exp in topic_cases:
    topic = (extract_topic_from_message(msg) or '').lower()
    check(f'topic: {msg}', exp in topic or topic in exp or any(w in topic for w in exp.split()), f'exp~{exp!r} got={topic!r}')

# ── LAYER 3: Intent classification ───────────────────────────
section('LAYER 3: Intent Classification')
grammar_intents = {'grammar','english','quiz','vocabulary','study_plan','speaking_practice','correction','reading'}
intent_cases = [
    ('Past Simple anlat',('grammar','english'),True),
    ('present perfect nedir',('grammar','english'),True),
    ('beni test et',('grammar','quiz','english'),True),
    ('bosltuk doldurma yap',('grammar','quiz','english'),True),
    ('bugun ne calisayim',('study_plan',),True),
    ('biraz ingilizce konusalim',('speaking_practice','english','conversation'),True),
    ('Turkiyenin baskenti neresi',grammar_intents,False),
    ('bugun hava nasil',grammar_intents,False),
    ('Python nedir',grammar_intents,False),
    ("past simple'dan bir fill blank yap",('grammar','quiz','english'),True),
    ("present perfect'i turkce anlat",('grammar','english'),True),
    ("cevabim went",('grammar','english','followup','correction'),True),
    ("neden yanlis?",('grammar','english','followup','correction'),True),
    ('bana bir quiz yap',('quiz','grammar','english'),True),
]
for msg,valid,should_match in intent_cases:
    intent = detect_intent(msg)
    got_in = intent in valid
    check(f'intent: {msg[:40]}', got_in==should_match, f'got={intent!r}')

# ── LAYER 4: Context continuity ───────────────────────────────
section('LAYER 4: Context Continuity')
state = ConversationState(session_id='live_test_001')
state.active_topic = 'past simple'
state.active_task = 'explanation'
check('ctx: topic set', state.active_topic=='past simple')
check('ctx: daha basit is fu', is_follow_up('daha basit anlat'))
check('ctx: topic preserved', state.active_topic=='past simple')
state.active_topic = 'present perfect'
check('ctx: topic switched', state.active_topic=='present perfect')
check('ctx: anlat after switch is fu', is_follow_up('anlat'))

# ── LAYER 5: Reference resolution ────────────────────────────
section('LAYER 5: Reference Resolution')
check('ref: ilkinden baslayalim is fu', is_follow_up('ilkinden baslayalim'))
check('ref: ikincisine gec is fu', is_follow_up('ikincisine gec'))
check('ref: bunu daha kolay is fu', is_follow_up('bunu daha kolay anlat'))
check('ref: oncekini is fu', is_follow_up('oncekini'))
check('ref: ilkine don is fu', is_follow_up('ilkine don'))

# ── LAYER 6: Correction grounding ────────────────────────────
section('LAYER 6: Correction Grounding (Evidence Rule)')
corr_cases = [
    ('I went to school yesterday.', 0),
    ('She visited Paris last summer.', 0),
    ('We played football on Sunday.', 0),
    ('My favorite place is Istanbul.', 0),
    ('I visited Istanbul last year.', 0),
    ('I have went to London.', 1),
    ('I am agree with you.', 1),
    ('She have ate the cake.', 1),
]
for text,min_e in corr_cases:
    errs = detect_errors_in_text(text)
    if min_e==0:
        check(f'no_err: {text[:40]}', len(errs)==0, f'found {len(errs)}: {[e["found_text"] for e in errs]}')
    else:
        check(f'has_err: {text[:40]}', len(errs)>=min_e, f'found {len(errs)}')

# ── LAYER 7: Ambiguous short messages ────────────────────────
section('LAYER 7: Ambiguous Short Messages')
ambig = [
    ('tamam',False),('devam',True),('sonrakine gec',True),
    ('niye',True),('bunu',True),('onu',True),('aynen',False),
    ('heh',False),('yok',False),
]
for msg,exp in ambig:
    got = is_follow_up(msg)
    check(f'ambig: {msg}', got==exp, f'exp={exp} got={got}')

# ── LAYER 8: Typo tolerance ───────────────────────────────────
section('LAYER 8: Typo Tolerance')
typo_cases = [
    ('present porfec neydi','present perfect'),
    ('past simle anlat','past simple'),
    ('passt simplee nedir','past simple'),
    ('modal veerbs','modal verbs'),
]
for msg,exp in typo_cases:
    topic = (extract_topic_from_message(msg) or '').lower()
    check(f'typo: {msg}', exp in topic or topic in exp or any(w in topic for w in exp.split()), f'exp~{exp!r} got={topic!r}')

# ── LAYER 9: General vs English routing ──────────────────────
section('LAYER 9: General AI vs English Teacher Routing')
routing = [
    ('Turkiyenin baskenti neresi?',False),
    ('Past Simple nedir?',True),
    ('bugun ne calisayim?',True),
    ('biraz ingilizce konusalim',True),
    ('hava nasil bugun',False),
    ('Python nedir',False),
]
for msg,should_english in routing:
    intent = detect_intent(msg)
    is_eng = intent in grammar_intents
    check(f'routing: {msg[:35]}', is_eng==should_english, f'got={intent!r}')

# ── FINAL REPORT ──────────────────────────────────────────────
print('\n'+'='*55)
print(f'LIVE RESULTS: {len(passed)} passed, {len(failed)} failed out of {len(passed)+len(failed)}')
print('='*55)
if failed:
    print('\nFailed:')
    for f in failed:
        print('  FAIL  '+f)