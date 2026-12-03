import sys, time, json, urllib.request
sys.path.insert(0, '.')

BASE = 'http://127.0.0.1:11434/api/generate'
MODEL = 'qwen2.5:7b-instruct-q4_K_M'

def gen(prompt, num_predict=150, num_ctx=2048):
    data = json.dumps({
        'model': MODEL,
        'prompt': prompt,
        'stream': False,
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
        'prompt_tokens': d.get('prompt_eval_count', 0),
        'response': d.get('response', '')[:80]
    }

# --- Test 1: short prompt, baseline ---
print('\n=== BASELINE: short prompt, 150 tokens ===')
r = gen('Explain present perfect tense briefly.', num_predict=150, num_ctx=2048)
for k,v in r.items(): print(f'  {k}: {v}')

# --- Test 2: simulate full teacher/chat prompt ---
sys_p = ('You are an expert English teacher. The student is at B1 level. '
         'Native language: Turkish. Weak areas: articles, phrasal verbs. '
         'Teach clearly, use simple examples.')
rag_p = ('Relevant knowledge:\n'
         'Present perfect is used for past actions connected to now. '
         'Signal words: already, yet, ever, never, just, for, since.\n'
         'Common mistake: using past simple instead of present perfect with "ever".')
mem_p = 'Student preference: prefers short clear explanations with examples.'
full_p = f'{sys_p}\n\n{rag_p}\n\n{mem_p}\n\nStudent: Explain present perfect\nTeacher:'
print(f'\n=== FULL TEACHER PROMPT ===')
print(f'  prompt_chars: {len(full_p)}')
print(f'  est_tokens: {round(len(full_p)/4)}')
r2 = gen(full_p, num_predict=200, num_ctx=2048)
for k,v in r2.items(): print(f'  {k}: {v}')

# --- Test 3: num_ctx=4096 vs 2048 impact ---
print('\n=== num_ctx=4096 (same prompt) ===')
r3 = gen(full_p, num_predict=200, num_ctx=4096)
for k,v in r3.items(): print(f'  {k}: {v}')

# --- Test 4: reduced num_predict=100 ---
print('\n=== num_predict=100, num_ctx=2048 ===')
r4 = gen(full_p, num_predict=100, num_ctx=2048)
for k,v in r4.items(): print(f'  {k}: {v}')

print('\n=== SUMMARY ===')
print(f'  baseline tok/sec:        {r["tok_sec"]}')
print(f'  full_prompt tok/sec:     {r2["tok_sec"]}')
print(f'  num_ctx=4096 tok/sec:    {r3["tok_sec"]}')
print(f'  num_predict=100 tok/sec: {r4["tok_sec"]}')
print(f'  bottleneck: prompt_eval={r2["prompt_ms"]}ms  gen={r2["eval_ms"]}ms')