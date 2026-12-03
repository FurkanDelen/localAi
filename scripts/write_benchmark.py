"""Write benchmark_teacher.py — run this once to generate the script."""
import pathlib

code = r"""
import sys, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from server.intent import detect_intent, should_use_rag
from server.session_state import get_state, is_follow_up, extract_topic_from_message
from learning.mastery import record_outcome, get_mastery
from learning.planner import generate_study_plan, next_best_exercise

results = {}

INTENT_CASES = [
    ("merhaba","greeting"),("sen kimsin","self_intro"),("python nedir","coding"),
    ("iphone 18 ne kadar","current_info"),("buguen hava nasil","current_info"),
    ("present perfect nedir","grammar"),("improve ne demek","vocabulary"),
    ("bu cumle dogru mu i has went","correction"),("bana b1 reading hazirla","reading"),
    ("quiz yap","quiz"),("benimle ingilizce konus","speaking_practice"),
    ("buguen ne calisayim","study_plan"),("bana calisma plani yap","study_plan"),
    ("ne kadar ilerleme kaydettim","progress"),("bir hikaye yaz","creative"),
]
correct = sum(1 for m,e in INTENT_CASES if detect_intent(m)==e)
wrong   = [(m,e,detect_intent(m)) for m,e in INTENT_CASES if detect_intent(m)!=e]
results["intent_accuracy"] = round(correct/len(INTENT_CASES)*100,1)

FU = [("anlat",True),("devam",True),("bir ornek ver",True),("test et beni",True),
      ("neden",True),("evet",True),("continue",True),("why",True),
      ("iphone fiyati",False),("python nedir",False),("merhaba dunya",False)]
results["followup_detection"] = round(sum(1 for m,e in FU if is_follow_up(m)==e)/len(FU)*100,1)

TOPIC = [("present perfect tense","present perfect"),("past simple calisalim","past simple"),
         ("articles konusu","articles"),("merhaba",None),("iphone",None)]
tc = 0
for msg,exp in TOPIC:
    got = extract_topic_from_message(msg)
    if exp is None and (got is None or len(str(got))>20): tc+=1
    elif exp and got and exp in str(got): tc+=1
results["topic_extraction"] = round(tc/len(TOPIC)*100,1)

sid = str(uuid.uuid4())
state = get_state(sid)
state.update_topic("present perfect","grammar")
state.set_quiz("Have you ever visited London?")
state.set_answer("Yes, I have went")
ctx = state.to_context_block()
st = [state.active_topic=="present perfect", state.active_mode=="teacher",
      state.active_skill=="grammar","ACTIVE_TOPIC" in ctx,"LAST_QUESTION" in ctx,"LAST_ANSWER" in ctx]
results["conversation_state"] = round(sum(st)/len(st)*100,1)

RAG = [("grammar",True),("vocabulary",True),("correction",True),("reading",True),
       ("casual",False),("greeting",False),("self_intro",False),("current_info",False),("coding",False)]
results["rag_routing"] = round(sum(1 for i,e in RAG if should_use_rag(i)==e)/len(RAG)*100,1)

record_outcome("bm_test",True,"easy","grammar")
record_outcome("bm_test",True,"medium","grammar")
record_outcome("bm_test",False,"medium","grammar")
m = get_mastery("bm_test")
mt = ["mastery" in m, 0<=m["mastery"]<=1, m.get("attempts",0)>=3, "trend" in m]
results["mastery_engine"] = round(sum(mt)/len(mt)*100,1)

plan = generate_study_plan(max_items=5)
nxt  = next_best_exercise()
pt = [len(plan.get("tasks",[]))>0,"level" in plan,"concept" in nxt,"reason" in nxt]
results["study_planner"] = round(sum(pt)/len(pt)*100,1)

W = {"intent_accuracy":0.30,"followup_detection":0.15,"topic_extraction":0.10,
     "conversation_state":0.15,"rag_routing":0.15,"mastery_engine":0.10,"study_planner":0.05}
results["overall_score"] = round(sum(results[k]*W[k] for k in W),1)

print("="*50)
print("LinguaForge AI Teacher Benchmark")
print("="*50)
for k,v in results.items():
    if k!="overall_score":
        print("  "+k.ljust(25)+str(v).rjust(6)+"%")
print()
print("  "+"OVERALL SCORE".ljust(25)+str(results["overall_score"]).rjust(6)+"%")
print("="*50)
if wrong:
    print("\nIntent misses:")
    for m,e,g in wrong:
        print("  ["+m+"] expected="+e+" got="+g)
print("\nBENCHMARK SCORE: "+str(results["overall_score"])+"/100")
""".strip()

out = pathlib.Path(__file__).parent / "benchmark_teacher.py"
out.write_text(code, encoding="utf-8")
print("WRITTEN:", out, "-", out.stat().st_size, "bytes")