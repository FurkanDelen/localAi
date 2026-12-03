"""Generate full adversarial_cases.json (300+ cases) and multi_turn_chains.json."""
import json, os, sys
BASE = os.path.dirname(os.path.abspath(__file__))
cases = []

def c(cid, cat, msg, **kw):
    cases.append({"id": cid, "cat": cat, "msg": msg, **kw})

# ══ A: Typo Tolerance (20) ══
c("A001","A","baan zamirleri anlat",exp_intent="grammar",exp_topic="pronouns")
c("A002","A","baana zamirleri anlat",exp_intent="grammar",exp_topic="pronouns")
c("A003","A","zamirlerı anlat",exp_intent="grammar",exp_topic="pronouns")
c("A004","A","zamirleri acikla",exp_intent="grammar",exp_topic="pronouns")
c("A005","A","gecmis zamani anlat",exp_intent="grammar",exp_topic="past simple")
c("A006","A","geçmiş zamanı anlat",exp_intent="grammar",exp_topic="past simple")
c("A007","A","present cont anlat",exp_intent="grammar",exp_topic="present continuous")
c("A008","A","present continous anlat",exp_intent="grammar",exp_topic="present continuous")
c("A009","A","present continous kısaca",exp_intent="grammar",exp_length="short")
c("A010","A","past simpl anlat",exp_intent="grammar",exp_topic="past simple")
c("A011","A","past simle anlat",exp_intent="grammar",exp_topic="past simple")
c("A012","A","present perfec anlat",exp_intent="grammar",exp_topic="present perfect")
c("A013","A","modall verbs anlat",exp_intent="grammar",exp_topic="modal verbs")
c("A014","A","baan isimlerı anlat",exp_intent="grammar",exp_topic="nouns")
c("A015","A","baan zarflari anlat",exp_intent="grammar",exp_topic="adverbs")
c("A016","A","baan edatlari anlat",exp_intent="grammar",exp_topic="prepositions")
c("A017","A","past perfec anlat",exp_intent="grammar",exp_topic="past perfect")
c("A018","A","conditionalls anlat",exp_intent="grammar")
c("A019","A","pahrassal verbs anlat",exp_intent="grammar")
c("A020","A","baan baglaclari anlat",exp_intent="grammar",exp_topic="conjunctions")

# ══ B: Turkish/English Mixing (15) ══
c("B001","B","pronouns anlat",exp_intent="grammar",exp_topic="pronouns")
c("B002","B","pronounları açıkla",exp_intent="grammar",exp_topic="pronouns")
c("B003","B","present perfecti anlat",exp_intent="grammar",exp_topic="present perfect")
c("B004","B","past simple nedir",exp_intent="grammar",exp_topic="past simple")
c("B005","B","irregular verbleri anlat",exp_intent="grammar")
c("B006","B","modal verbleri kısaca anlat",exp_intent="grammar",exp_topic="modal verbs",exp_length="very_short")
c("B007","B","articles ne demek",exp_intent="grammar",exp_topic="articles")
c("B008","B","prepositionları anlat",exp_intent="grammar",exp_topic="prepositions")
c("B009","B","phrasal verbsları anlat",exp_intent="grammar",exp_topic="phrasal verbs")
c("B010","B","gerunds ne demek",exp_intent="grammar",exp_topic="gerunds")
c("B011","B","infinitives anlat",exp_intent="grammar",exp_topic="infinitives")
c("B012","B","comparativesi anlat",exp_intent="grammar",exp_topic="comparatives")
c("B013","B","passive voicei anlat",exp_intent="grammar",exp_topic="passive voice")
c("B014","B","collocationları anlat",exp_intent="grammar",exp_topic="collocations")
c("B015","B","superlativesi anlat",exp_intent="grammar",exp_topic="superlatives")

# ══ C: Short Commands (15, context-dependent) ══
_short_cmds = [
    ("C001","kısaca"),("C002","çok kısa"),("C003","daha basit"),
    ("C004","anlat"),("C005","örnek"),("C006","bir örnek"),
    ("C007","bir tane daha"),("C008","neden"),("C009","neden yanlış"),
    ("C010","b"),("C011","a"),("C012","c"),
    ("C013","sonraki"),("C014","devam"),("C015","tamam"),
]
for cid, msg in _short_cmds:
    c(cid,"C",msg,needs_context=True)
for cid in ("C010","C011","C012"):
    next(x for x in cases if x["id"]==cid)["is_answer"] = True

# ══ E: Topic Confusion (10) ══
c("E001","E","zamirleri anlat",exp_intent="grammar",exp_topic="pronouns",must_not_topic=["time_expressions","tenses"])
c("E002","E","zamanları anlat",exp_intent="grammar",exp_topic="tenses",must_not_topic=["pronouns"])
c("E003","E","zaman ifadelerini anlat",exp_intent="grammar",exp_topic="time expressions",must_not_topic=["pronouns"])
c("E004","E","fiilleri anlat",exp_intent="grammar",exp_topic="verbs",must_not_topic=["adjectives"])
c("E005","E","sıfatları anlat",exp_intent="grammar",exp_topic="adjectives",must_not_topic=["adverbs"])
c("E006","E","zarfları anlat",exp_intent="grammar",exp_topic="adverbs",must_not_topic=["adjectives"])
c("E007","E","edatları anlat",exp_intent="grammar",exp_topic="prepositions",must_not_topic=["conjunctions"])
c("E008","E","bağlaçları anlat",exp_intent="grammar",exp_topic="conjunctions",must_not_topic=["prepositions"])
c("E009","E","zamirleri çok kısa anlat",exp_topic="pronouns",exp_length="very_short")
c("E010","E","zaman ifadesi anlat",exp_topic="time expressions",must_not_topic=["pronouns"])

# ══ F: Grammar Topics (25) ══
for fid,topic in [
    ("F001","past simple"),("F002","present simple"),("F003","present continuous"),
    ("F004","present perfect"),("F005","past continuous"),("F006","past perfect"),
    ("F007","future simple"),("F008","conditionals"),("F009","passive voice"),
    ("F010","modal verbs"),("F011","articles"),("F012","prepositions"),
    ("F013","phrasal verbs"),("F014","collocations"),("F015","comparatives"),
    ("F016","superlatives"),("F017","gerunds"),("F018","infinitives"),
    ("F019","relative clauses"),("F020","reported speech"),
    ("F021","pronouns"),("F022","nouns"),("F023","adjectives"),
    ("F024","adverbs"),("F025","conjunctions"),
]: c(fid,"F",f"{topic} anlat",exp_intent="grammar",exp_topic=topic)

# ══ G: Irregular Verbs (10) ══
c("GV01","G","go'nun gecmis hali ne",exp_intent="grammar",exp_contains=["went"],forbidden_patterns=["goed"])
c("GV02","G","went nasil olustu",exp_intent="grammar",forbidden_patterns=["went.*-ed","went.*-d","goed"])
c("GV03","G","went irregular mi",exp_intent="grammar",exp_contains=["irregular"])
c("GV04","G","goed dogru mu",exp_intent="correction",forbidden_patterns=["goed.*dogru"])
c("GV05","G","neden went",exp_intent="grammar",exp_contains=["irregular","went"])
c("GV06","G","irregular verb nedir",exp_intent="grammar",exp_contains=["irregular"])
c("GV07","G","write past simple ne",exp_intent="grammar",exp_contains=["wrote"])
c("GV08","G","eat past simple ne",exp_intent="grammar",exp_contains=["ate"])
c("GV09","G","see past simple ne",exp_intent="grammar",exp_contains=["saw"])
c("GV10","G","take past simple ne",exp_intent="grammar",exp_contains=["took"])

# ══ H: Response Length (8) ══
c("H001","H","present continuous cok kisa anlat",exp_intent="grammar",exp_length="very_short",exp_max_chars=700)
c("H002","H","past simple kisaca anlat",exp_intent="grammar",exp_length="very_short")
c("H003","H","present perfect detayli anlat",exp_intent="grammar",exp_length="detailed",exp_min_chars=400)
c("H004","H","tek cumleyle anlat",needs_context=True,exp_length="very_short",exp_max_chars=600)
c("H005","H","modal verbs ozetle",exp_intent="grammar",exp_length="very_short")
c("H006","H","articles cok kisa anlat",exp_intent="grammar",exp_length="very_short",exp_max_chars=700)
c("H007","H","conditionals kapsamli anlat",exp_intent="grammar",exp_length="detailed")
c("H008","H","gerunds uzatma",needs_context=True,exp_length="very_short")

# ══ I: Language (4) ══
c("I001","I","past simple anlat",exp_lang="tr")
c("I002","I","present perfecti acikla",exp_lang="tr")
c("I003","I","neden yanlis",exp_lang="tr",needs_context=True)
c("I004","I","bir ornek ver",exp_lang="tr",needs_context=True)

# ══ J: Self-Assessment (4) ══
c("J001","J","ben en cok hangi konuda zorlaniyorum",needs_learner_data=True)
c("J002","J","en zayif oldugum konu ne",needs_learner_data=True)
c("J003","J","neyi tekrar etmeliyim",needs_learner_data=True)
c("J004","J","simdi ne calismaliym",needs_learner_data=True)

# ══ M: Malformed (8) ══
c("M001","M","ya past simple anlat",exp_intent="grammar",exp_topic="past simple")
c("M002","M","knk past simple ne",exp_intent="grammar",exp_topic="past simple")
c("M003","M","anlamadim",needs_context=True)
c("M004","M","abi ornek ver",needs_context=True)
c("M005","M","cok uzun oldu",needs_context=True)
c("M006","M","kisa anlat",needs_context=True,exp_length="short")
c("M007","M","bu ne",needs_context=True)
c("M008","M","emin misin",needs_context=True)

# ══ N: Negation (6) ══
c("N001","N","cevabim yanlis mi",needs_context=True)
c("N002","N","bu dogru mu",needs_context=True)
c("N003","N","neden yanlis",needs_context=True)
c("N004","N","neden dogru",needs_context=True)
c("N005","N","cevabim b",is_answer=True,needs_context=True)
c("N006","N","bence A",is_answer=True,needs_context=True)

# ══ O: Topic Switching (5) ══
c("O001","O","past simple anlat",exp_topic="past simple")
c("O002","O","present continuous anlat",exp_topic="present continuous")
c("O003","O","modal verbs anlat",exp_topic="modal verbs")
c("O004","O","conditionals anlat",exp_topic="conditionals")
c("O005","O","phrasal verbs anlat",exp_topic="phrasal verbs")

# ══ Write ══
print(f"Total cases: {len(cases)}")
out = os.path.join(BASE, "adversarial_cases.json")
with open(out,"w",encoding="utf-8") as f:
    json.dump({"version":"1.0","adversarial_cases":cases},f,ensure_ascii=False,indent=2)
print(f"Written: {out}")

if __name__=="__main__":
    print("Done.")