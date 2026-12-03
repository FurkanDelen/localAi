"""Debug answer evaluation logic for T9 scenario"""
import json, urllib.request, sys
sys.path.insert(0, 'C:/Users/furka/Desktop/english-game/local-ai')

API_KEY = "261cc3e770538ad153c7a937daf8ec5c43cbf8ec03ce0afbf3640bca8e272d4f"
BASE = "http://localhost:8000"
HDR = {"Content-Type": "application/json", "X-API-Key": API_KEY}

def chat(msg, sid):
    payload = json.dumps({"message": msg, "session_id": sid, "use_rag": True}).encode()
    req = urllib.request.Request(f"{BASE}/teacher/chat/stream", data=payload, headers=HDR)
    resp = urllib.request.urlopen(req, timeout=90)
    raw = resp.read().decode("utf-8", "replace")
    text = ""; task = None; topic = None; done_d = {}
    for line in raw.splitlines():
        if line.startswith("data:"):
            try:
                d = json.loads(line[5:].strip())
                if "token" in d: text += d["token"]
                if d.get("done") is True: done_d = d; task = d.get("active_task"); topic = d.get("topic")
            except: pass
    return text.strip(), task, topic, done_d

SID = "eval_debug_99"

# Step 1: create fill blank exercise
print("Step 1: boşluk doldurma yap")
r1, task1, topic1, d1 = chat("Past Simple anlat.", SID)
print(f"  topic={topic1}, task={task1}")

r2, task2, topic2, d2 = chat("boşluk doldurma yap", SID)
print(f"  task={task2}, has_blank={'___' in r2}")
print(f"  Exercise: {r2[:200]}")
print(f"  done data keys: {list(d2.keys())}")

# Step 2: send WRONG answer "a" 
print("\nStep 2: send 'a' (wrong)")
r3, task3, topic3, d3 = chat("a", SID)
print(f"  Response: {r3[:200]}")
print(f"  done data: {d3}")

# Step 3: check what active_exercise looks like
sess_resp = urllib.request.urlopen(
    urllib.request.Request(f"{BASE}/session/{SID}", headers={"X-API-Key": API_KEY}),
    timeout=10
)
sess = json.loads(sess_resp.read())
print(f"\nSession state: active_task={sess.get('active_task')}")
print(f"active_exercise: {sess.get('active_exercise')}")