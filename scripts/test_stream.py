import json, urllib.request

BASE = 'http://127.0.0.1:11434'
MODEL = 'qwen2.5:7b-instruct-q4_K_M'

print('=== Test 1: /api/generate stream=True ===')
try:
    data = json.dumps({
        'model': MODEL,
        'prompt': 'Say hello in one sentence.',
        'stream': True,
        'keep_alive': '30m',
        'options': {'num_predict': 20, 'num_ctx': 512}
    }).encode()
    req = urllib.request.Request(f'{BASE}/api/generate', data,
                                  {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        count = 0
        for line in r:
            line = line.decode().strip()
            if not line:
                continue
            try:
                chunk = json.loads(line)
                tok = chunk.get('response', '')
                if tok:
                    print(repr(tok), end='', flush=True)
                    count += 1
                if chunk.get('done'):
                    print(f'\nDone. tokens={count}')
                    break
            except Exception as e:
                print(f'\nJSON error: {e}, line={line[:80]}')
except Exception as e:
    print(f'FAILED: {e}')

print('\n=== Test 2: /api/generate stream=False ===')
try:
    data = json.dumps({
        'model': MODEL,
        'prompt': 'Say hello in one sentence.',
        'stream': False,
        'keep_alive': '30m',
        'options': {'num_predict': 20, 'num_ctx': 512}
    }).encode()
    req = urllib.request.Request(f'{BASE}/api/generate', data,
                                  {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.loads(r.read())
        print('response:', d.get('response','')[:80])
        print('OK')
except Exception as e:
    print(f'FAILED: {e}')

print('\n=== Test 3: /api/chat stream=True ===')
try:
    data = json.dumps({
        'model': MODEL,
        'messages': [{'role': 'user', 'content': 'Say hello in one sentence.'}],
        'stream': True,
        'keep_alive': '30m',
        'options': {'num_predict': 20, 'num_ctx': 512}
    }).encode()
    req = urllib.request.Request(f'{BASE}/api/chat', data,
                                  {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        count = 0
        for line in r:
            line = line.decode().strip()
            if not line:
                continue
            try:
                chunk = json.loads(line)
                tok = chunk.get('message', {}).get('content', '')
                if tok:
                    print(repr(tok), end='', flush=True)
                    count += 1
                if chunk.get('done'):
                    print(f'\nDone. tokens={count}')
                    break
            except Exception as e:
                print(f'\nJSON error: {e}, line={line[:80]}')
except Exception as e:
    print(f'FAILED: {e}')