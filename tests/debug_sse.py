import json, urllib.request, sys
sys.path.insert(0, 'C:/Users/furka/Desktop/english-game/local-ai')

API_KEY = "261cc3e770538ad153c7a937daf8ec5c43cbf8ec03ce0afbf3640bca8e272d4f"
url = "http://localhost:8000/teacher/chat/stream"
headers = {"Content-Type": "application/json", "X-API-Key": API_KEY}

payload = json.dumps({"message": "Past Simple anlat.", "session_id": "debug_s99", "use_rag": True}).encode()
req = urllib.request.Request(url, data=payload, headers=headers)
resp = urllib.request.urlopen(req, timeout=90)
raw = resp.read().decode("utf-8", "replace")

lines = [l for l in raw.splitlines() if l.startswith("data:")]
print(f"Total SSE lines: {len(lines)}")
print("First 3 raw lines:")
for l in lines[:3]:
    print(repr(l[:120]))
print("Last 5 raw lines:")
for l in lines[-5:]:
    print(repr(l[:200]))