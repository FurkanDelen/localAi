# tests/regression/test_grammar_accuracy.py
# FAST — no LLM calls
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

IRREGULAR = {
    "go":("went","gone"),"see":("saw","seen"),"eat":("ate","eaten"),
    "take":("took","taken"),"write":("wrote","written"),"come":("came","come"),
    "make":("made","made"),"do":("did","done"),"have":("had","had"),
    "know":("knew","known"),"give":("gave","given"),"find":("found","found"),
    "think":("thought","thought"),"tell":("told","told"),"leave":("left","left"),
    "feel":("felt","felt"),"bring":("brought","brought"),"begin":("began","begun"),
    "run":("ran","run"),"buy":("bought","bought"),"send":("sent","sent"),
    "meet":("met","met"),"sit":("sat","sat"),"stand":("stood","stood"),
    "read":("read","read"),"fall":("fell","fallen"),"hold":("held","held"),
    "break":("broke","broken"),"win":("won","won"),"fly":("flew","flown"),
    "drive":("drove","driven"),"grow":("grew","grown"),"cut":("cut","cut"),
    "put":("put","put"),"let":("let","let"),"keep":("kept","kept"),
    "build":("built","built"),"spend":("spent","spent"),"sell":("sold","sold"),
    "hear":("heard","heard"),"lose":("lost","lost"),"pay":("paid","paid"),
    "sleep":("slept","slept"),"wear":("wore","worn"),"draw":("drew","drawn"),
    "sing":("sang","sung"),"swim":("swam","swum"),"drink":("drank","drunk"),
    "steal":("stole","stolen"),"choose":("chose","chosen"),"forget":("forgot","forgotten"),
    "get":("got","got/gotten"),"catch":("caught","caught"),"teach":("taught","taught"),
    "fight":("fought","fought"),"seek":("sought","sought"),
}

print("\n=== GRAMMAR: Irregular Verb Count ===")
try:
    from knowledge.grammar.irregular_verbs_data import IRREGULAR_VERBS_DB as _ext
    IRREGULAR.update(_ext)
    ok("external irregular_verbs_data loaded")
except ImportError:
    ok("using embedded irregular verb dict (no external module)")

ok(f"irregular count >= 50") if len(IRREGULAR) >= 50 else fail("count", len(IRREGULAR))

print("\n=== GRAMMAR: Critical Irregular Spot-Check ===")
for base,(ps,pp) in [("go",("went","gone")),("see",("saw","seen")),
                     ("eat",("ate","eaten")),("write",("wrote","written")),
                     ("do",("did","done")),("make",("made","made")),
                     ("take",("took","taken")),("come",("came","come"))]:
    ok(f"{base}->{ps}->{pp}") if IRREGULAR.get(base)==(ps,pp) else fail(base,IRREGULAR.get(base))

KNOW = Path(__file__).resolve().parents[2] / 'knowledge'

print("\n=== GRAMMAR: Knowledge Base Files ===")
irreg_md = (KNOW/'grammar'/'irregular_verbs.md').read_text(encoding='utf-8')
for w in ['went','gone','saw','ate','wrote','made','took','did','knew','gave']:
    ok(f"irreg_md has {w}") if w in irreg_md else fail(f"irreg_md {w}")

tenses_md = (KNOW/'grammar'/'tenses_complete.md').read_text(encoding='utf-8')
ok("tenses: past simple") if 'past simple' in tenses_md.lower() else fail("tenses past simple")
ok("tenses: present perfect") if 'present perfect' in tenses_md.lower() else fail("tenses present perfect")
ok("tenses: present continuous") if 'present continuous' in tenses_md.lower() else fail("tenses present continuous")
ok("tenses: future") if 'future' in tenses_md.lower() else fail("tenses future")

modal_md = (KNOW/'grammar'/'modal_verbs.md').read_text(encoding='utf-8')
for m in ['can','could','should','must','would','may','might']:
    ok(f"modal {m}") if m in modal_md.lower() else fail(f"modal {m}")

cm = (KNOW/'grammar'/'common_mistakes.md').read_text(encoding='utf-8')
ok("common_mistakes: articles") if 'article' in cm.lower() else fail("articles")
ok("common_mistakes: countable") if 'countable' in cm.lower() else fail("countable")
ok("common_mistakes: preposition") if 'preposition' in cm.lower() else fail("prepositions")
ok("common_mistakes: subject verb agreement") if 'agreement' in cm.lower() else fail("sva")

tr_md = (KNOW/'grammar'/'turkish_learner_errors.md').read_text(encoding='utf-8')
ok("turkish_errors: articles") if 'article' in tr_md.lower() else fail("tr articles")
ok("turkish_errors: present perfect") if 'perfect' in tr_md.lower() else fail("tr pp")
ok("turkish_errors: make/do") if 'make' in tr_md.lower() and 'do' in tr_md.lower() else fail("tr make/do")
ok("turkish_errors: say/tell") if 'say' in tr_md.lower() and 'tell' in tr_md.lower() else fail("tr say/tell")

print("\n=== GRAMMAR: Forbidden Pattern Check (static) ===")
FORBIDDEN = [
    ("went=go+ed", r"went\s*=\s*go\s*\+\s*ed"),
    ("went=go+d",  r"went\s*=\s*go\s*\+\s*d"),
    # goed check: only fail if "goed" appears as a standalone valid form (not in error correction context)
    ("goed as valid form", r"(use|kullan|correct form|doğru form)[^.]{0,40}\bgoed\b"),
]
# Check these patterns do NOT appear in knowledge base files
for fname, md in [("tenses_complete.md", tenses_md),
                  ("irregular_verbs.md", irreg_md),
                  ("common_mistakes.md", cm)]:
    for name, pat in FORBIDDEN:
        ok(f"{fname} no {name}") if not re.search(pat, md.lower()) else fail(f"{fname} has {name}")

print(f"\nGRAMMAR ACCURACY: {P}/{P+F} PASS, {F} FAIL")
if F: sys.exit(1)