# tests/test_error_intelligence.py
import sys, os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, '.')
from data.database import init_database
init_database()
from learning.errors import (record_error, detect_errors_in_text, get_error_summary,
    mark_error_improving, get_active_errors, get_errors_for_concept,
    get_error_clusters, record_strategy_outcome, get_best_strategy,
    STATUS_ACTIVE, STATUS_IMPROVING, STATUS_STABLE, STATUS_RESOLVED)

passed = []
failed = []
def ok(n,d=''):
    passed.append(n); print('  PASS  '+n+(' -- '+str(d) if d else ''))
def fail(n,d=''):
    failed.append(n); print('  FAIL  '+n+(' -- '+str(d) if d else ''))
def check(n,cond,d=''):
    ok(n,d) if cond else fail(n,d)

print('='*60)
print('Error Intelligence Tests')
print('='*60)

print('\n[1] detect_errors_in_text')
e1 = detect_errors_in_text('I have went to London yesterday.')
check('past_participle detected', len(e1)>=1, len(e1))
check('cluster_id correct', bool(e1) and e1[0]['cluster_id']=='past_participle_confusion')
check('found_text present', bool(e1) and 'have went' in e1[0]['found_text'])
e2 = detect_errors_in_text('I am agree with you.')
check('copula_adj detected', len(e2)>=1, len(e2))
check('copula cluster', bool(e2) and e2[0]['cluster_id']=='copula_adj_pattern')
e3 = detect_errors_in_text('My favorite place is Istanbul.')
check('clean text no errors', len(e3)==0, len(e3))

print('\n[2] record_error')
import time as _t
_unique = 'I have went to Tokyo ' + str(int(_t.time()))
r1 = record_error(_unique, 'present_perfect', 'I have gone to Tokyo', 'Past participle')
check('record returns dict', isinstance(r1,dict))
check('has id', r1.get('id') is not None)
check('status active', r1.get('status')==STATUS_ACTIVE)
check('frequency 1', r1.get('frequency')==1)
r2 = record_error(_unique, 'present_perfect', 'I have gone to Tokyo', 'Past participle')
check('duplicate increases freq', r2.get('frequency',0)==2)

print('\n[3] mark_error_improving')
mark_error_improving('present_perfect', 'I have went to Rome')
errors = get_errors_for_concept('present_perfect')
improved = [e for e in errors if e['learner_text']=='I have went to Rome']
check('status updated', bool(improved) and improved[0]['status'] in (STATUS_IMPROVING,STATUS_STABLE,STATUS_RESOLVED))

print('\n[4] get_active_errors')
active = get_active_errors(limit=10)
check('returns list', isinstance(active,list))
check('has items', len(active)>0)

print('\n[5] get_error_summary')
s = get_error_summary()
check('has total_errors', 'total_errors' in s)
check('has active', 'active' in s)
check('has top_error_concepts', 'top_error_concepts' in s)
check('total > 0', s.get('total_errors',0)>0)

print('\n[6] get_error_clusters')
clusters = get_error_clusters()
check('returns list', isinstance(clusters,list))

print('\n[7] strategy tracking')
record_strategy_outcome('present_perfect','direct_explanation',True)
record_strategy_outcome('present_perfect','direct_explanation',True)
record_strategy_outcome('present_perfect','socratic',False)
best = get_best_strategy('present_perfect')
check('best strategy returned', best is not None, best)
check('best is direct_explanation', best=='direct_explanation', best)

print('\n[8] evidence rule')
e_clean = detect_errors_in_text('I visited Istanbul last summer.')
check('clean past simple no error', len(e_clean)==0, len(e_clean))
e_assist = detect_errors_in_text('For example you could say I have gone to London.')
check('example sentence no error', len(e_assist)==0, len(e_assist))

print('\n'+'='*60)
print('RESULTS: '+str(len(passed))+' passed, '+str(len(failed))+' failed out of '+str(len(passed)+len(failed)))
print('='*60)
if failed:
    print('\nFailed:')
    for f in failed:
        print('  FAIL  '+f)
