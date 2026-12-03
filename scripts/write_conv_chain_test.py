import pathlib
out = pathlib.Path(r'C:\Users\furka\Desktop\english-game\local-ai\tests\test_conversation_chain.py')
out.write_text(r'''
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from data.database import init_database
init_database()
from server.session_state import get_state, clear_state, is_follow_up, extract_topic_from_message
from server.intent import detect_intent
from server.orchestrator import AIOrchestrator
orch = AIOrchestrator(None)
passed = 0
failed = 0

def ok(n):
    global passed; passed += 1; print("  PASS  " + n)
def fail(n, d=""):
    global failed; failed += 1; print("  FAIL  " + n + (" -- " + d if d else ""))

print("\n" + "="*60 + "\nConversation Chain Tests\n" + "="*60)

print("\n[1] is_follow_up detection")
for w in ["anlat","devam","bir ornek ver","test et","neden","evet","continue","example","why","test me"]:
    ok("fu: "+w) if is_follow_up(w) else fail("fu: "+w)
for w in ["Present Perfect nedir","iPhone fiyati","Python nedir"]:
    ok("not_fu: "+w) if not is_follow_up(w) else fail("not_fu: "+w)

print("\n[2] topic extraction")
for msg, exp in [("present perfect","present perfect"),("past simple tense","past simple"),("articles","articles"),("phrasal verbs","phrasal verbs")]:
    got = extract_topic_from_message(msg)
    ok("topic: "+msg) if got and exp in got else fail("topic: "+msg, "got="+str(got))

print("\n[3] intent with context")
h = [{"role":"user","content":"Present Perfect calisalim"},{"role":"assistant","content":"Tamam..."}]
for msg, fam in [("anlat","grammar"),("bir ornek ver","grammar"),("beni test et","quiz"),("devam","grammar")]:
    got = orch._intent_with_context(msg, h)
    families = {"grammar":{"grammar","correction","english"},"quiz":{"quiz","grammar","english"}}
    ok("ctx: "+msg+" -> "+got) if got in families.get(fam,{got}) else fail("ctx: "+msg, "got="+got)

print("\n[4] study_plan intent")
for msg in ["buguen ne calisayim","bu gun ne calisayim","bana calisma plani yap","buguen ne yapayim"]:
    got = orch._intent_with_context(msg, [])
    ok("sp: "+msg) if got == "study_plan" else fail("sp: "+msg, "got="+got)

print("\n[5] ConversationState")
SID = "test-001"
clear_state(SID)
s = get_state(SID)
s.update_topic("present perfect","grammar","explanation")
ok("topic set") if s.active_topic == "present perfect" else fail("topic set")
ok("mode teacher") if s.active_mode == "teacher" else fail("mode teacher")
ok("skill grammar") if s.active_skill == "grammar" else fail("skill grammar")

print("\n[6] context_block")
s.last_question = "Have you ever been to London?"
s.last_answer = "Yes I have went."
b = s.to_context_block()
for field in ["ACTIVE_TOPIC","ACTIVE_TASK","LAST_QUESTION","LAST_ANSWER"]:
    ok(field) if field in b else fail(field)

print("\n[7] study_plan in block")
s.study_plan_tasks = [{"concept":"articles","exercise":"quiz"},{"concept":"present perfect","exercise":"quiz"}]
b2 = s.to_context_block()
ok("STUDY_PLAN") if "STUDY_PLAN" in b2 else fail("STUDY_PLAN")
ok("articles in plan") if "articles" in b2 else fail("articles in plan")

print("\n[8] non-English not misclassified")
for msg, exp in [("iPhone 18 ne kadar","current_info"),("sen kimsin","self_intro"),("merhaba","greeting")]:
    got = detect_intent(msg)
    ok("nc: "+msg) if got == exp else fail("nc: "+msg, "got="+got)

print("\n" + "="*60)
print("RESULTS: " + str(passed) + " passed, " + str(failed) + " failed out of " + str(passed+failed))
print("="*60)
''', encoding='utf-8')
print("OK — test file written:", out)