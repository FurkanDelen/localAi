import sys, time, json, urllib.request
BASE = 'http://127.0.0.1:11434/api/generate'
MODEL = 'qwen2.5:7b-instruct-q4_K_M'

def gen(prompt, num_predict=400, num_ctx=2048, keep_alive='30m'):
    data = json.dumps({
        'model': MODEL,
        'prompt': prompt,
        'stream': False,
        'keep_alive': keep_alive,
        'options': {'num_predict': num_predict, 'num_ctx': num_ctx, 'temperature': 0.7}
    }).encode()
    t0 = time.time()
    r = urllib.request.urlopen(
        urllib.request.Request(BASE, data, {'Content-Type': 'application/json'}),
        timeout=120
    )
    d = json.loads(r.read())
    t1 = time.time()
    return {
        'total_ms': round((t1-t0)*1000),
        'eval_count': d.get('eval_count', 0),
        'eval_ms': round(d.get('eval_duration', 0)/1e6),
        'prompt_ms': round(d.get('prompt_eval_duration', 0)/1e6),
        'load_ms': round(d.get('load_duration', 0)/1e6),
        'tok_sec': round(d.get('eval_count', 1) / max(d.get('eval_duration', 1), 1) * 1e9, 1),
    }

sys_p = ('You are an expert English teacher. The student is at B1 level. '
         'Native language: Turkish. Weak areas: articles, phrasal verbs. '
         'Teach clearly, use simple examples.')
rag_p = ('Relevant knowledge:\n'
         'Present perfect is used for past actions connected to now. '
         'Signal words: already, yet, ever, never, just, for, since.')
full_p = f'{sys_p}\n\n{rag_p}\n\nStudent: Explain present perfect\nTeacher:'

print('=== RUN 1: first call with keep_alive=30m ===')
r1 = gen(full_p, num_predict=400, keep_alive='30m')
for k,v in r1.items(): print(f'  {k}: {v}')

print('\n=== RUN 2: second call (model warm in VRAM) ===')
r2 = gen(full_p, num_predict=400, keep_alive='30m')
for k,v in r2.items(): print(f'  {k}: {v}')

print('\n=== RUN 3: third call (model warm) ===')
r3 = gen(full_p, num_predict=400, keep_alive='30m')
for k,v in r3.items(): print(f'  {k}: {v}')

print('\n=== SUMMARY ===')
print(f'  run1 total={r1["total_ms"]}ms  load={r1["load_ms"]}ms  tok/s={r1["tok_sec"]}')
print(f'  run2 total={r2["total_ms"]}ms  load={r2["load_ms"]}ms  tok/s={r2["tok_sec"]}')
print(f'  run3 total={r3["total_ms"]}ms  load={r3["load_ms"]}ms  tok/s={r3["tok_sec"]}')
if r2["load_ms"] < 1000:
    print('  keep_alive WORKING: model stays in VRAM between calls')
else:
    print('  WARNING: model still reloading between calls')