# tests/test_multiturn_teacher.py
import sys, os, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.chdir(str(Path(__file__).resolve().parent.parent))
from data.database import init_database
init_database()
from learning.mastery import record_outcome, get_mastery, get_review_schedule, get_forgetting_risk, get_predictions
from learning.errors import record_error, detect_errors_in_text, mark_error_improving, get_errors_for_concept, STATUS_ACTIVE, STATUS_IMPROVING, STATUS_RESOLVED
from learning.teaching_decision import decide_action, build_teaching_context, format_action_instruction, decide_difficulty
from server.session_state import ConversationState, is_follow_up
from server.intent import detect_intent

passed = []
failed = []
def ok(n,d=''):
    passed.append(n); print('  PASS  '+n+(' -- '+str(d) if d else ''))
def fail(n,d=''):
    failed.append(n); print('  FAIL  '+n+(' -- '+str(d) if d else ''))
def check(n,cond,d=''):
    ok(n,d) if cond else fail(n,d)

CONCEPT = 'present_perfect_mt_' + uuid.uuid4().hex[:6]
print('='*60)
print('Multi-Turn Adaptive Teacher Tests (Phase 27)')
print('='*60)

print('\n[Turn 1] User: Present Perfect anlat')
intent1 = detect_intent('Present Perfect anlat')
check('intent=grammar', intent1=='grammar', intent1)
state = ConversationState(session_id='test_mt_session')
state.active_topic = 'present_perfect'
m1 = get_mastery(CONCEPT)
ctx1 = build_teaching_context(CONCEPT, m1, [], '', 0, 'B1')
check('turn1 action=explain/practice', ctx1['action'] in ('explain','practice'), ctx1['action'])
check('turn1 difficulty set', ctx1['difficulty'] in ('easy','medium','hard'), ctx1['difficulty'])
inst1 = format_action_instruction(ctx1)
check('turn1 instruction not empty', len(inst1)>5, inst1[:40])

print('\n[Turn 2] User: Daha basit anlat')
check('turn2 is_follow_up', is_follow_up('Daha basit anlat'))
check('turn2 topic preserved', state.active_topic=='present_perfect')

print('\n[Turn 3] User: Bir ornek ver')
check('turn3 is_follow_up', is_follow_up('Bir ornek ver'))

print('\n[Turn 4] User: Bir tane daha')
check('turn4 is_follow_up', is_follow_up('Bir tane daha'))

print('\n[Turn 5] User: Beni test et')
check('turn5 is_follow_up', is_follow_up('Beni test et'))
record_outcome(CONCEPT, True, 'easy', 'grammar')
record_outcome(CONCEPT, True, 'medium', 'grammar')
m5 = get_mastery(CONCEPT)
ctx5 = build_teaching_context(CONCEPT, m5, [], 'practice', 4, 'B1')
check('turn5 action not explain', ctx5['action']!='explain', ctx5['action'])
check('turn5 mastery increased', m5['mastery']>0.30)

print('\n[Turn 6] User writes: I have went to London')
msg6 = 'I have went to London'
errs6 = detect_errors_in_text(msg6)
check('turn6 error detected', len(errs6)>=1, len(errs6))
check('turn6 cluster=past_participle', bool(errs6) and errs6[0]['cluster_id']=='past_participle_confusion')
rec6 = record_error(msg6, CONCEPT, 'I have gone to London', 'Use past participle: gone not went')
check('turn6 error recorded', rec6.get('id') is not None)
check('turn6 error status active', rec6.get('status')==STATUS_ACTIVE)
active_errs6 = get_errors_for_concept(CONCEPT)
ctx6 = build_teaching_context(CONCEPT, m5, active_errs6, 'explain', 5, 'B1')
check('turn6 action=correct', ctx6['action']=='correct', ctx6['action'])
inst6 = format_action_instruction(ctx6)
check('turn6 instruction has CORRECT', 'CORRECT' in inst6)

print('\n[Turn 7] User: Neden went yanlis')
check('turn7 is_follow_up', is_follow_up('Neden went yanlis'))
check('turn7 topic unchanged', state.active_topic=='present_perfect')

print('\n[Turn 8] User: Baska bir soru sor')
check('turn8 is_follow_up', is_follow_up('Baska bir soru sor'))

print('\n[Turn 9] Difficulty adaptation after correct answers')
record_outcome(CONCEPT, True, 'medium', 'grammar')
record_outcome(CONCEPT, True, 'medium', 'grammar')
record_outcome(CONCEPT, True, 'hard', 'grammar')
m9 = get_mastery(CONCEPT)
diff9 = decide_difficulty(m9['mastery'], m9.get('streak',0))
check('turn9 difficulty upgraded', diff9 in ('medium','hard'), diff9)
check('turn9 mastery higher', m9['mastery']>m5['mastery'])

print('\n[Turn 10] Bu konuda seviyem nasil')
m10 = get_mastery(CONCEPT)
check('turn10 mastery trackable', 'mastery' in m10)
check('turn10 status available', 'status' in m10)
check('turn10 trend available', 'trend' in m10)

print('\n'+'='*60)
print('Long-Term Session Simulation (Phase 28)')
print('='*60)

ART = 'articles_lt_' + uuid.uuid4().hex[:6]

print('\n[Session 1] Learner repeatedly fails articles')
for _ in range(4):
    record_outcome(ART, False, 'easy', 'grammar', 'session1')
    record_error('she is teacher_'+ART, ART, 'she is a teacher', 'Missing article')
m_s1 = get_mastery(ART)
check('session1 mastery low', m_s1['mastery']<0.50, round(m_s1['mastery'],3))
check('session1 status weak', m_s1['status'] in ('weak','developing','unknown'), m_s1['status'])
errs_s1 = get_errors_for_concept(ART)
check('session1 errors recorded', len(errs_s1)>=1, len(errs_s1))
ctx_s1 = build_teaching_context(ART, m_s1, errs_s1, '', 0, 'B1')
check('session1 action explain/practice', ctx_s1['action'] in ('explain','practice','correct'), ctx_s1['action'])

print('\n[Session 2] Learner improves on articles')
for _ in range(5):
    record_outcome(ART, True, 'easy', 'grammar', 'session2')
mark_error_improving(ART, 'she is teacher_'+ART)
m_s2 = get_mastery(ART)
check('session2 mastery higher', m_s2['mastery']>m_s1['mastery'], str(round(m_s1['mastery'],3))+'->'+str(round(m_s2['mastery'],3)))
errs_s2 = get_errors_for_concept(ART)
improved = [e for e in errs_s2 if e['learner_text']=='she is teacher_'+ART]
check('session2 error improving', bool(improved) and improved[0]['status'] in (STATUS_IMPROVING,'stable',STATUS_RESOLVED))
ctx_s2 = build_teaching_context(ART, m_s2, [e for e in errs_s2 if e['status']==STATUS_ACTIVE], '', 0, 'B1')
check('session2 action harder', ctx_s2['action'] in ('practice','test','transfer','move_on'), ctx_s2['action'])

print('\n[Session 3] Learner performs well')
for _ in range(6):
    record_outcome(ART, True, 'medium', 'grammar', 'session3')
record_outcome(ART, True, 'hard', 'grammar', 'session3')
m_s3 = get_mastery(ART)
check('session3 mastery higher', m_s3['mastery']>m_s2['mastery'], str(round(m_s2['mastery'],3))+'->'+str(round(m_s3['mastery'],3)))
check('session3 status stronger', m_s3['status'] in ('developing','strong','mastered'), m_s3['status'])
diff_s3 = decide_difficulty(m_s3['mastery'], m_s3.get('streak',0))
check('session3 difficulty upgraded', diff_s3 in ('medium','hard'), diff_s3)
check('mastery persists across sessions', m_s3['mastery']>m_s1['mastery'], str(round(m_s1['mastery'],3))+'->'+str(round(m_s3['mastery'],3)))

print('\n[Predictions]')
risk = get_forgetting_risk(ART)
check('forgetting_risk in range', 0.0<=risk<=1.0, risk)
schedule = get_review_schedule(limit=5)
check('review schedule list', isinstance(schedule,list))
predictions = get_predictions()
check('predictions has high_risk', 'high_forgetting_risk' in predictions)
check('predictions has declining', 'declining_concepts' in predictions)

print('\n'+'='*60)
print('RESULTS: '+str(len(passed))+' passed, '+str(len(failed))+' failed out of '+str(len(passed)+len(failed)))
print('='*60)
if failed:
    print('\nFailed:')
    for f in failed:
        print('  FAIL  '+f)
