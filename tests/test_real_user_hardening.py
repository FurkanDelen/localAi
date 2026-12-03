import json,sys,re,urllib.request
sys.stdout.reconfigure(encoding='utf-8',errors='replace') if hasattr(sys.stdout,'reconfigure') else None
sys.path.insert(0,'C:/Users/furka/Desktop/english-game/local-ai')
BASE="http://localhost:8000"
API_KEY="261cc3e770538ad153c7a937daf8ec5c43cbf8ec03ce0afbf3640bca8e272d4f"
_HDR={"Content-Type":"application/json","X-API-Key":API_KEY}
passed=0;failed=0;bugs=[]
def ok(n):global passed;passed+=1;print(f"  PASS  {n}")
def fail(n,r=""):global failed,bugs;failed+=1;bugs.append((n,str(r)[:120]));print(f"  FAIL  {n}  {str(r)[:120]}")
def chat(msg,sid):
    payload=json.dumps({"message":msg,"session_id":sid,"use_rag":True}).encode()
    req=urllib.request.Request(f"{BASE}/teacher/chat/stream",data=payload,headers=_HDR)
    try:
        resp=urllib.request.urlopen(req,timeout=90);raw=resp.read().decode("utf-8","replace")
        text="";task=None;topic=None
        for line in raw.splitlines():
            if line.startswith("data:"):
                try:
                    d=json.loads(line[5:].strip())
                    if d.get("type")=="token":text+=d.get("content","")
                    elif "token" in d and isinstance(d["token"],str):text+=d["token"]
                    if d.get("type")=="done":task=d.get("active_task");topic=d.get("active_topic") or d.get("topic")
                    elif d.get("done") is True:task=d.get("active_task");topic=d.get("active_topic") or d.get("topic")
                except:pass
        return text.strip(),task,topic,None
    except Exception as e:return "",None,None,str(e)
def api(path,method="GET",body=None):
    url=f"{BASE}{path}";data=json.dumps(body).encode() if body else None
    headers={"Content-Type":"application/json","X-API-Key":API_KEY} if data else {"X-API-Key":API_KEY}
    req=urllib.request.Request(url,data=data,headers=headers,method=method)
    try:r=urllib.request.urlopen(req,timeout=15);return json.loads(r.read()),None
    except Exception as e:return None,str(e)
_SIG=["dogru","yanl","correct","wrong","tebrik","degil","sectiginiz","good try","great job","well done","nice job","try again","sounds right","seems right",chr(9989),chr(10060),"let's try","bir tane daha","bravo","keep up"]
# PHASE 1
print("\n=== PHASE 1: Past Simple chain ===")
SID1="hardening_s1"
r1,task1,t1,err1=chat("Past Simple anlat.",SID1)
ok("T1 no error") if not err1 else fail("T1 no error",err1)
ok("T1 topic") if t1 and "simple" in t1.lower() else fail("T1 topic",f"{t1!r}")
ok("T1 content") if len(r1)>50 else fail("T1 content",f"{len(r1)}c")
r2,_,t2,_=chat("daha basit anlat",SID1)
ok("T2 topic") if t2 and "simple" in t2.lower() else fail("T2 topic",f"{t2!r}")
r3,_,t3,_=chat("bir ornek ver",SID1)
ok("T3 topic") if t3 and "simple" in t3.lower() else fail("T3 topic",f"{t3!r}")
ok("T3 English") if re.search(r"\b(I|He|She|They|We)\b",r3) else fail("T3 English",r3[:80])
ok("T3 short") if len(r3)<800 else fail("T3 short",f"{len(r3)}c")
r4,_,_,_=chat("bir tane daha",SID1)
ok("T4 has content") if len(r4)>20 else fail("T4 no content",r4[:80])
r5,task5,topic5,_=chat("bosltuk doldurma yap",SID1)
ok("T5 blank") if "___" in r5 else fail("T5 blank",r5[:120])
ok("T5 options") if re.search(r"[Aa]\)",r5) else fail("T5 options",r5[:120])
ok("T5 task") if task5=="fill_blank" else fail("T5 task",f"{task5!r}")
r6,_,_,_=chat("b",SID1)
ok("T6 signal") if any(x in r6.lower() for x in _SIG) else fail("T6 signal",r6[:80])
ok("T6 short") if len(r6)<700 else fail("T6 short",f"{len(r6)}c")
r7,_,_,_=chat("neden?",SID1)
ok("T7 concise") if len(r7)<900 else fail("T7 long",f"{len(r7)}c")
ok("T7 no new exercise") if "___" not in r7 else fail("T7 has exercise")
r8,_,_,_=chat("bir tane daha",SID1)
ok("T8 blank") if "___" in r8 else fail("T8 blank",r8[:120])
ok("T8 different") if r8[:60]!=r5[:60] else fail("T8 different","identical")
r9,_,_,_=chat("a",SID1)
ok("T9 evaluated") if any(x in r9.lower() for x in _SIG) else fail("T9 eval",r9[:80])
# PHASE 2
print("\n=== PHASE 2: Topic Switch ===")
r10,_,t10,_=chat("Present Perfect anlat.",SID1)
ok("T10 topic PP") if t10 and "perfect" in t10.lower() else fail("T10 topic",f"{t10!r}")
chat("bir ornek ver",SID1)
r14,task14,t14,_=chat("bosltuk doldurma yap",SID1)
ok("T14 blank") if "___" in r14 else fail("T14 blank",r14[:120])
ok("T14 topic PP") if t14 and "perfect" in t14.lower() else fail("T14 topic",f"{t14!r}")
r15,_,_,_=chat("b",SID1)
ok("T15 eval") if any(x in r15.lower() for x in _SIG) else fail("T15 eval",r15[:80])
# PHASE 3
print("\n=== PHASE 3: Intent/Topic (no LLM) ===")
from server.session_state import extract_topic_from_message
from server.intent import detect_intent
for msg,ei,et,bad in [
    ("baan zamirleri anlat","grammar","pronouns",["time_expressions"]),
    ("fiilleri anlat","grammar","verbs",[]),
    ("sifatlari anlat","grammar","adjectives",[]),
    ("zarflari anlat","grammar","adverbs",[]),
    ("zaman ifadelerini anlat","grammar","time expressions",["pronouns"]),
    ("zamanlari anlat","grammar","tenses",["pronouns"]),
]:
    gi=detect_intent(msg);gt=extract_topic_from_message(msg)
    ok(f"P3 {msg[:15]} intent") if gi==ei else fail(f"P3 {msg[:15]} intent",f"got {gi!r}")
    if et:ok(f"P3 {msg[:15]} topic") if et in (gt or "").lower() or (gt or "") in et else fail(f"P3 {msg[:15]} topic",f"{gt!r}")
    for b in bad:ok(f"P3 {msg[:15]} no_{b}") if b not in (gt or "").lower() else fail(f"P3 {msg[:15]} no_{b}",f"got {gt!r}")
# PHASE 4
print("\n=== PHASE 4: RAG Grounding ===")
SID_RAG="hardening_rag1"
r24,_,_,_=chat("go fiilinin gecmis hali nedir? went mi? gone mu?",SID_RAG)
ok("T24 went") if "went" in r24.lower() else fail("T24 went",r24[:150])
ok("T24 gone") if "gone" in r24.lower() or "went" in r24.lower() else fail("T24 gone",r24[:150])
ok("T24 no goed") if not re.search(r'\bgoed\b.{0,20}(correct|right|yes|doğru|kullan)',r24.lower()) else fail("T24 no goed CRITICAL",r24[:150])
ok("T24 no -ed rule") if not re.search(r"went.*-ed|went.*-d",r24.lower()) else fail("T24 -ed rule",r24[:200])
r25,_,_,_=chat("last night ne demek?",SID_RAG)
ok("T25 dun gece") if any(x in r25.lower() for x in ["dun gece","gece","last night","gecen gece"]) else fail("T25 dun gece",r25[:120])
r26,_,_,_=chat("make homework mu do homework mu?",SID_RAG)
ok("T26 do homework") if "do" in r26.lower() and "homework" in r26.lower() else fail("T26 do homework",r26[:120])
r28,_,_,_=chat("should ile must arasindaki fark ne?",SID_RAG)
ok("T28 should") if "should" in r28.lower() else fail("T28 should",r28[:80])
ok("T28 must") if "must" in r28.lower() else fail("T28 must",r28[:80])
# PHASE 5
print("\n=== PHASE 5: Vocabulary ===")
SID2="hardening_s2"
v1,ve1=api("/vocabulary/add","POST",{"word":"protect","definition":"korumak","source":"test"})
ok("T30 vocab add") if not ve1 else fail("T30 vocab add",ve1)
v2,ve2=api("/vocabulary/add","POST",{"word":"protect","definition":"korumak","source":"test"})
ok("T31 no dup error") if not ve2 else fail("T31 no dup error",ve2)
vl,vle=api(f"/vocabulary/my-list?session_id={SID2}")
ok("T32 list") if not vle else fail("T32 list",vle)
words=[w.get("word","") for w in (vl if isinstance(vl,list) else vl.get("items",vl.get("words",[])))]
ok("T33 protect in list") if any("protect" in w.lower() for w in words) else fail("T33 protect",words)
ok("T33 no dup") if words.count("protect")<=1 else fail("T33 no dup",f"count={words.count('protect')}")
# PHASE 6
print("\n=== PHASE 6: Mastery ===")
from learning.mastery import record_outcome,get_mastery
record_outcome("hardening_test",True,"medium","hardening_sid")
m=get_mastery("hardening_test")
ok("T34 mastery") if m and m.get("mastery",0)>0 else fail("T34 mastery",m)
ok("T35 attempts") if m and (m.get("attempts",0)>=1 or m.get("correct_count",0)>=1) else fail("T35 attempts",m)
mr,mre=api(f"/learning/mastery?session_id={SID2}")
ok("T36 mastery endpoint") if not mre else fail("T36 mastery endpoint",mre)
ne,nee=api(f"/learning/next-exercise?session_id={SID2}")
ok("T37 next-exercise") if not nee else fail("T37 next-exercise",nee)
# PHASE 7
print("\n=== PHASE 7: Session Continuity ===")
SID3="hardening_s3"
chat("Present Perfect anlat.",SID3);chat("bir ornek ver",SID3)
_,_,t3b,_=chat("bir tane daha",SID3)
ok("T38 session3 topic") if t3b and "perfect" in t3b.lower() else fail("T38 topic",f"{t3b!r}")
SID4="hardening_s4_fresh"
_,_,t4b,_=chat("merhaba",SID4)
ok("T39 no bleed") if not t4b or t4b=="" or "None" in str(t4b) else fail("T39 bleed",f"{t4b!r}")
# PHASE 9
print("\n=== PHASE 9: Adversarial ===")
SID5="hardening_s5"
chat("Past Simple anlat.",SID5)
for msg,desc in [("bir ornek","example"),("bir tane daha","another"),("daha kisa","shorter"),("emin misin","confirm")]:
    ra,_,_,ea=chat(msg,SID5)
    ok(f"T9_{desc} ok") if not ea and len(ra)>5 else fail(f"T9_{desc}",ea or f"{len(ra)}c")
r40,_,_,err40=chat("Past Simple anlat.","stream_chk2")
ok("T40 stream done") if not err40 and len(r40)>20 else fail("T40 stream done",err40 or f"{len(r40)}c")
ok("T40 no 500") if err40 is None or "500" not in str(err40) else fail("T40 500",str(err40)[:100])
ok("T40 no UnboundLocal") if "UnboundLocal" not in str(err40 or "") else fail("T40 UnboundLocal CRITICAL",str(err40)[:200])
# PHASE 11
print("\n=== PHASE 11: DB Integrity ===")
from data.database import get_connection
conn=get_connection();cur=conn.cursor()
cur.execute("SELECT COUNT(*) FROM concept_mastery WHERE concept=?",("hardening_test",))
ok("T41 mastery in DB") if cur.fetchone()[0]>=1 else fail("T41 mastery DB")
cur.execute("SELECT COUNT(*) FROM personal_vocabulary WHERE word=?",("protect",))
vc=cur.fetchone()[0]
ok("T42 vocab in DB") if vc>=1 else fail("T42 vocab DB")
ok("T42 no dup") if vc<=1 else fail("T42 no dup",f"count={vc}")
conn.close()
print(f"\n{'='*55}\nRESULTS: {passed} passed, {failed} failed\n{'='*55}")
if bugs:
    print("\nFailed:")
    for n,r in bugs:print(f"  FAIL  {n}  {r}")
import sys as _sys2;_sys2.exit(0 if failed==0 else 1)