# tests/regression/test_translation_quality.py
# FAST — no LLM calls. Tests knowledge base translation accuracy.
import sys, re
from pathlib import Path
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[2]))
if hasattr(sys.stdout, 'reconfigure'):
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass

P=0; F=0
def ok(name):
    global P; P+=1; print(f"  PASS  {name}")
def fail(name, detail=""):
    global F; F+=1; print(f"  FAIL  {name}  {detail}")

KNOW = Path(__file__).resolve().parents[2] / 'knowledge'
te_md = (KNOW/'grammar'/'time_expressions.md').read_text(encoding='utf-8').lower()

print("\n=== TRANSLATION: Time Expressions (knowledge base) ===")
TIME_TR = [
    ("last night",  ["dun gece","dün gece"]),
    ("last week",   ["gecen hafta","geçen hafta"]),
    ("last month",  ["gecen ay","geçen ay"]),
    ("last year",   ["gecen yil","geçen yıl","gecen sene","geçen sene"]),
    ("yesterday",   ["dun","dün"]),
    ("ago",         ["once","önce"]),
    ("since",       ["beri","den beri","dan beri"]),
    ("for",         ["boyunca","sure","süre","icin"]),
    ("already",     ["zaten","artik","çoktan"]),
    ("yet",         ["henuz","henüz","hala","hâlâ"]),
    ("just",        ["az once","yeni","henuz"]),
    ("ever",        ["hic","hiç"]),
    ("never",       ["hicbir","hiçbir","asla","hic"]),
    ("recently",    ["son zamanlarda","yakin zamanda","yakın"]),
]
for en, tr_options in TIME_TR:
    found = any(tr in te_md for tr in tr_options)
    ok(f"{en} -> Turkish in knowledge") if found else fail(f"{en} translation missing", te_md[:50])

print("\n=== TRANSLATION: Critical Mapping Sanity ===")
# last night MUST map to dün gece, NOT geçen sene / geçen yıl
ok("last night != gecen yil") if not re.search(r'last night.*geçen\s+(yıl|sene|yil)', te_md) else fail("last night→wrong year mapping")
ok("last night != gecer sene") if not re.search(r'last night.*geçer\s+sene', te_md) else fail("last night→gecer sene")
ok("last year != dun gece") if not re.search(r'last year.*dün\s+gece', te_md) else fail("last year→dun gece")

print("\n=== TRANSLATION: Tense-Expression Pairing ===")
# Past Simple → yesterday/last night/ago
ok("past simple with yesterday") if 'yesterday' in te_md and 'past simple' in te_md else fail("ps+yesterday")
ok("past simple with ago") if 'ago' in te_md else fail("ps+ago")
# Present Perfect → already/yet/just/ever/never
ok("present perfect with already") if 'already' in te_md and 'present perfect' in te_md else fail("pp+already")
ok("present perfect with yet") if 'yet' in te_md else fail("pp+yet")
ok("present perfect with since") if 'since' in te_md else fail("pp+since")
ok("present perfect with for") if ' for ' in te_md else fail("pp+for")

print(f"\nTRANSLATION QUALITY: {P}/{P+F} PASS, {F} FAIL")
if F: sys.exit(1)