# server/intent.py
# Intent detection and routing for teacher chat.
# Rules are ordered from most-specific to most-general.
# A message must contain EXPLICIT signals to be classified as english_learning.
# General questions (price, weather, tech news) are NOT english_learning.

import re


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _m(pattern: str, text: str) -> bool:
    return bool(re.search(pattern, text, re.IGNORECASE))


# ---------------------------------------------------------------------------
# Pattern groups — order matters: checked top-to-bottom
# ---------------------------------------------------------------------------

SELF_INTRO_PATTERNS = [
    r"kendini\s*(bana\s*)?(tan[ıi]t|anlat|a[cç][ıi]kla)",
    r"sen\s*kimsin",
    r"nesin\s*sen",
    r"sen\s*ne(sin)?\??",
    r"bana\s*kendinden\s*bahset",
    r"who\s*are\s*you",
    r"what\s*are\s*you",
    r"introduce\s*yourself",
    r"tell\s*me\s*about\s*yourself",
    r"what\s*can\s*you\s*do",
    r"what\s*do\s*you\s*do",
    r"how\s*can\s*you\s*help",
    r"ne\s*yapabilirsin",
    r"neler\s*yapabilirsin",
    r"are\s*you\s*(an?\s*)?(ai|bot|robot|human|chatgpt|openai|gemini)",
    r"are\s*you\s*chatgpt",
    r"sen\s*(ai|bot|robot|insan)\s*m[ıi]s[ıi]n",
    r"hangi\s*(model|ai|sistem)",
    r"which\s*(model|ai|system)",
]

GREETING_PATTERNS = [
    r"^(merhaba|selam|hey|hi|hello|nasilsin|nas[ıi]ls[ıi]n|how\s*are\s*you|naber)[!\?\.]*$",
    r"^good\s*(morning|evening|afternoon)[!\?\.]*$",
]

CASUAL_PATTERNS = [
    r"^(tamam|ok|okay|te[sş]ekk[uü]r|thanks|thank\s*you|super|harika|great|nice)[!\?\.]*$",
    r"lets?\s*chat$",
    r"^konu[sş]al[ıi]m$",
]

# NOTE: ENGLISH_LEARNING_PATTERNS removed.
# Generic words like "explain", "correct", "anlat" must NOT classify
# every message as English learning. Use explicit CORRECTION_PATTERNS,
# GRAMMAR_PATTERNS, VOCAB_PATTERNS, READING_PATTERNS etc. instead.


# ---------------------------------------------------------------------------
# Explicit correction signals — user must clearly ask for correction
# ---------------------------------------------------------------------------
CORRECTION_PATTERNS = [
    r"\b(correct|fix|check|proofread)\s+(my|this|the)\s+(sentence|english|grammar|text|writing)",
    r"\b(is\s+this\s+(correct|right|wrong|grammatically))",
    r"\b(bu\s+cumle\s+(dogru|yanlis|yanlish))",
    r"\b(cumlem\s+(dogru|yanlis|yanlish))",
    r"\b(ingilizcemi\s+(duzenle|duzelt|kontrol))",
    r"\b(grammatically\s+correct)",
    r"correct\s+me\b",
    r"fix\s+my\s+english\b",
    r"check\s+my\s+(grammar|writing|sentence)",
    r"cumle.*dogru\s+mu",
    r"duzelt\b.*cumle",
    r"yanlis\s+mi\b",
    r"\b(bos[ls]uk|blank|gap).{0,20}(doldur|fill|tamamla)\b",
    r"\b(fill.{0,5}(in|the).{0,5}blank|gap\s+fill)\b",
    r"\b(cumle\s+tamamla|complete\s+the\s+sentence)\b",
    r"\b(cevab[ıi]m|my\s+answer\s+is|cevap\s+verdim|answer\s+is)\b",
    r"\b(yanlis\s+mi|dogru\s+mu|correct\s+mi|is\s+this\s+right)\b",
]

# Explicit vocabulary signals
VOCAB_PATTERNS = [
    r"\bwhat\s+does\s+\w+\s+mean\b",
    r"\bwhat\s+is\s+the\s+meaning\s+of\b",
    r"\b\w+\s+(kelimesi|ne\s+demek|anlam[ıi])\b",
    r"\bdefine\s+\w+\b",
    r"\bsynonm|synonym|antonym\b",
    r"\bword\s+for\b",
    r"\bcollocation\b",
    r"\bphrasal\s+verb\b",
    r"\bidiom\b",
    r"\b(vocabulary|vocab)\s+(list|exercise|practice|help)\b",
]

# Explicit grammar signals
GRAMMAR_PATTERNS = [
    r"\b(present|past|future)\s+(perfect|simple|continuous|tense)\b",
    r"\b(modal\s+verb|passive\s+voice|conditionals?|relative\s+clause)\b",
    r"\b(grammar|gramer)\s+(rule|explain|kural|anlat|exercise)\b",
    r"\b(article|preposition|conjunction)\s+(use|usage|rule|explain)\b",
    r"\b(when\s+to\s+use|how\s+to\s+use)\s+(the|a|an|will|would|should)\b",
    r"\bzaman[ıi]\s+anlat\b",
    r"\b(present|past|future)\s+zaman\b",
    r"\b(grammar|gramer)\b.*\b(anlat|explain|soru|help)\b",
]

# Explicit reading/quiz/exercise signals
READING_PATTERNS = [
    r"\b(reading\s+passage|reading\s+text|okuma\s+par[cç]as[ıi])\b",
    r"\bgenerate\s+a?\s*(a1|a2|b1|b2|c1|c2)\s+reading\b",
    r"\b(a1|a2|b1|b2|c1|c2)\s+(level\s+)?(reading|passage|text)\b",
    r"\bwrite\s+(me\s+)?a\s+(short\s+)?(passage|text|article)\b",
    r"\b(reading|okuma)\s+(haz[ıi]rla|yaz|yapt[ıi]r)\b",
]

QUIZ_PATTERNS = [
    r"\b(quiz|test|exercise)\s*(yap|haz[ıi]rla|ver|sor|create|make|give)\b",
    r"\b(make|create|give)\s+(me\s+)?(a\s+)?(quiz|test|exercise)\b",
    r"\b\d+\s+(soruluk|question)\s+(quiz|test)\b",
    r"\bkelime\s+testi\b",
    r"\bvocabulary\s+quiz\b",
    r"\bbeni\s+test\s+et\b",
    r"\bbeni\s+smav\b",
    r"\btest\s+et\s+beni\b",
    r"\bsorularla\s+test\b",
    r"\bsinav\s+yap\b",
    r"\bquiz\s+me\b",
]

ENGLISH_PRACTICE_PATTERNS = [
    r"\b(ingilizce|english)\s+(c[aâ]l[ıi][sş]|practice|pratik|[oö][gğren])\b",
    r"\b(practice|pratik)\s+(english|ingilizce)\b",
    r"\blets?\s+(practice|learn)\s+english\b",
    r"\b(improve|geli[sş]tir)\s+(my\s+)?(english|ingilizce)\b",
    r"\bteach\s+me\b",
    r"\bhelp\s+me\s+(learn|improve|practice)\b",
]


def _normalize_turkish(s: str) -> str:
    """Normalize Turkish text: lowercase + remove diacritics for robust matching."""
    import unicodedata
    s = s.lower()
    # Turkish-specific replacements before NFKD
    s = s.replace('\u0131', 'i').replace('\u0130', 'i')  # dotless-i / dotted-I
    nfkd = unicodedata.normalize('NFKD', s)
    return ''.join(c for c in nfkd if not unicodedata.combining(c))


def detect_intent(message: str) -> str:
    """
    Classify message intent. Returns one of:
      self_intro, greeting, casual, correction, vocabulary,
      grammar, reading, quiz, english, general_question, current_info,
      study_plan, progress, current_info
    """
    msg = message.lower().strip()
    msg_norm = _normalize_turkish(message)  # accent-free version for Turkish patterns

    # -1. Creative writing — before follow-up check
    import re as _re_cr
    if _re_cr.search(r'\b(hikaye|story|masal|roman|yaz|write|compose|create).{0,20}(yaz|write|anlat|oluştur)', msg):
        return "creative"
    if _re_cr.search(r'\b(bir hikaye|bir masal|short story|creative writing)\b', msg):
        return "creative"

    # 0. Follow-up teaching commands — must return grammar/quiz before anything else
    _FU_GRAMMAR_EXACT = {'anlat','acikla','goster','soyle','anlat bakim','anlat bakayim',
                         'ornek ver','bir ornek ver','bir tane daha','tane daha',
                         'daha basit anlat','daha basit','daha zor','daha kolay',
                         'daha kolay anlat','daha zor anlat','basit anlat',
                         'bosluk doldur','bosluk doldurma yap','fill blank','fill in the blank',
                         'neden','neden yanlis','neden dogru','neden hatali',
                         'neden?','why?','why','devam','devam et',
                         'bir ornek daha','baska ornek','farkli ornek',
                         'sonrakine gec','sonraki','ikincisine gec','oncekine don',
                         'turkce anlat','ingilizce anlat','simdi anlat'}
    import re as _re0
    _fu_starts = ('daha ','bir ','baska ','bosluk','neden','devam','anlat','acikla',
                  'ornek','sonrak','oncek','fill','why','simpler','easier','harder','more ')
    if (msg in _FU_GRAMMAR_EXACT or
        any(msg.startswith(s) for s in _fu_starts) or
        _re0.match(r'^(daha|bir|baska|ornek|neden|devam|anlat|acikla|goster)', msg)):
        # Make sure it is NOT a topic introduction or general question
        _is_topic_intro = any(t in msg for t in ('past simple','present perfect','past perfect',
                              'present simple','present continuous','past continuous',
                              'future','conditional','passive','modal','article','phrasal'))
        if not _is_topic_intro:
            return "grammar"

    # 0b. Tamam/ok alone = casual, not follow-up
    _PURE_CASUAL = {'tamam','ok','okay','super','harika','great','nice','peki',
                    'heh','aynen','vay','wow','ah','oh','hmm','tamamdir','anladim'}
    if msg.strip() in _PURE_CASUAL:
        return "casual"

    # 1. Self-introduction — highest priority
    for p in SELF_INTRO_PATTERNS:
        if _m(p, msg):
            return "self_intro"
    # Extra self-intro: "ne yapabilirsin/yorsun"
    if _m(r"\bne\s+(yapabilir|yapabiliyor|yapıyor)\s*(sin|sun|sun|sın|sın)?\b", msg):
        return "self_intro"

    # 2. Greeting — standalone only
    for p in GREETING_PATTERNS:
        if _m(p, msg):
            return "greeting"

    # 3. Study plan / learning recommendation — before casual check
    # Use msg_norm (accent-free) for Turkish pattern matching
    _sp_patterns = [
        r"\b(bugun)\s+(ne|neler)\s+(calis|ogren)\b",
        r"\b(ne\s+calisayim|ne\s+ogreneyim|ne\s+calismaliyim)\b",
        r"\b(calisma\s*plani|study\s*plan|learning\s*plan|ogrenme\s*plani)\b",
        r"\b(bugun\s+ne).{0,20}(calis|ogren|pratik)\b",
        r"\b(nereden\s+baslayim|ne\s+ogrenmem\s+gerek|hangi\s+konuyu?\s+calis)\b",
        r"\b(bana\s+(calisma|ogren|pratik))\b",
        r"\b(what\s+should\s+i\s+(study|learn|practice)|recommend\s+(something|a\s+topic))\b",
    ]
    for _p in _sp_patterns:
        if _m(_p, msg_norm):
            return "study_plan"

    # 3. Casual / one-word acknowledgement
    # Exclude messages that are learning commands
    _LEARNING_CMDS = {'anlat','acikla','anlayamadim','ornek','ver','yap','sor','test','devam',
                      'goster','soyle','dene','tekrar','explain','continue','next','more',
                      'example','practice','show','tell','try','repeat','bosluk','doldur'}
    _has_grammar = any(kw in msg for kw in ('bosluk','doldur','fill','blank','neden yanlis','neden dogru',
                                              'neden wrong','neden right','ingilizce','english','grammar',
                                              'vocabulary','konusalim','konusma','speaking'))
    _is_cmd = msg.strip() in _LEARNING_CMDS or msg.strip().split()[0] in _LEARNING_CMDS if msg.strip() else False
    if not _has_grammar and not _is_cmd:
        for p in CASUAL_PATTERNS:
            if _m(p, msg):
                return "casual"

    # 3a. Speaking practice — BEFORE english check
    import re as _re2
    if _re2.search(r'benimle.{0,15}(ingilizce|english).{0,15}(konus|chat|speak|talk|pratik|practice)', msg):
        return 'speaking_practice'
    if _re2.search(r'(biraz|hadi|gel).{0,10}(ingilizce|english).{0,10}(konus|chat|speak|talk)', msg):
        return 'speaking_practice'
    if _re2.search(r'lets?\s+(speak|chat|talk|practice)\s+(english|ingilizce)', msg):
        return 'speaking_practice'
    if _re2.search(r'(speaking|konusma)\s+(practice|pratik|alıstırma|alistirma)', msg):
        return 'speaking_practice'
    if _re2.search(r'ingilizce\s+(konus|konuş|chat|talk)', msg):
        return 'speaking_practice'
    # 3b. English practice explicit signals — before correction check
    if _m(r"\b(ingilizce|english)\s*(ile|de|konuş|konu[sş]|prati[kğ]|[cç]al[ıi][sş]|[öo][gğ]ren)\b", msg):
        return "english"
    if _m(r"\b(ingilizcem[iy]?|my\s+english)\s*(geli[sş]tir|improve|pratiğ|practice)\b", msg):
        return "english"
    if _m(r"\b(geli[sş]tirmek\s+istiyorum)\b.*\b(ingilizce|english)\b", msg):
        return "english"
    if _m(r"\b(ingilizce|english).{0,20}(geli[sş]tir|improve)\b", msg):
        return "english"
    if _m(r"\b(ingilizcem[iy]?).{0,20}(geli[sş]tir|improve|[cç]al[ıi][sş])\b", msg):
        return "english"
    if _m(r"(geli[sş]tirmek).{0,10}istiyorum", msg):
        if _m(r"\b(ingilizce|english|ingilizcemi|ingilizcem)\b", msg):
            return "english"
    # "ingilizcemi gelistirmek istiyorum" — normalized check
    if _m(r"ingilizce\w*\s+(geli[sş]tirmek|[cç]al[ıi][sş]mak|[öo][gğ]renmek|pratik)", msg):
        return "english"

    # 3b2. Topic switch — "X'e gecelim / X anlat / X'e gec"
    _switch_patterns = [
        r'(present perfect|past simple|past perfect|present simple|present continuous|past continuous|'
        r'future simple|future perfect|conditionals|passive voice|modal verbs|articles|prepositions|'
        r'phrasal verbs|gerunds|infinitives|reported speech|relative clauses).{0,20}'
        r'(ge[cç]|ge[cç]elim|anlat|ba[sş]la|[öo][gğ]ren)',
        r'(ge[cç]|ge[cç]elim|switch).{0,15}(present|past|future|perfect|simple|continuous|perfect)',
    ]
    import re as _re3
    for _sp in _switch_patterns:
        if _re3.search(_sp, msg, _re3.IGNORECASE):
            return 'grammar'

    # 3c. Explicit grammar exercise keywords — before general_question catch
    if any(kw in msg for kw in ('bosluk doldur','bosltuk doldur','fill in','fill-in','gap fill',
                                  'cumle tamamla','complete the sentence','bosluk')):
        return 'grammar'
    if any(kw in msg for kw in ('neden yanlis','neden dogru','neden wrong','neden right',
                                  'neden hatali','why is it wrong','why wrong','why correct')):
        return 'grammar'
    if any(kw in msg for kw in ('past simple anlat','present perfect anlat','past perfect anlat',
                                  'present continuous anlat','past continuous anlat')):
        return 'grammar'
    # 3d. Turkish + English grammar topic keywords → grammar intent
    _TR_GRAMMAR_KW = (
        # Turkish grammar terms
        'zamir','zamirler','zamirleri','zamirlerin',
        'fiil','fiiller','fiilleri',
        'sifat','sıfat','sifatlar','sıfatlar','sifatlari','sıfatları',
        'zarf','zarflar','zarflari',
        'edat','edatlar','edatlari',
        'baglac','bağlaç','baglaçlar','bağlaçlar',
        'isim','isimler','isimleri',
        'kip','kipler',
        'gecmis zaman','geçmiş zaman','gecmis','simdiki zaman','gelecek zaman',
        'zaman ifadesi','zaman ifadeleri','zaman ifadelerini','zamanlar','zamanları',
        'zaman',
        # English grammar terms (exact + common typos)
        'pronoun','pronouns',
        'noun','nouns',
        'adjective','adjectives',
        'adverb','adverbs',
        'preposition','prepositions','prepositionl',
        'conjunction','conjunctions',
        'article','articles',
        'collocation','collocations','collocationl',
        'gerund','gerunds',
        'infinitive','infinitives',
        'comparative','comparatives','comparativesi',
        'superlative','superlatives','superlativesi',
        'conditional','conditionals','conditionall',
        'passive voice','passive',
        'phrasal verb','phrasal verbs','phrasal','phrassal','pahrassal','phrassal',
        'modal verb','modal verbs','modal',
        'relative clause','relative clauses',
        'reported speech',
        'irregular verb','irregular verbs','irregular',
        # Typo-tolerant English tense keywords
        'present cont','present contin','present perfect','present perf',
        'past simpl','past simle','past simp','past perf',
        'future simpl','future perf',
        # Standalone action words with grammar context
        'ozetle','ozet',
        # go/went/gone type queries
        'went','gone','irregular mi','irregular',
    )
    if any(kw in msg for kw in _TR_GRAMMAR_KW):
        return 'grammar'

    # 3e. Grammar action verbs on any content word — catch "X anlat/açıkla/nedir/ne demek"
    import re as _re3e
    _GRAMMAR_ACTIONS = r'\b(anlat|acikla|açıkla|nedir|ne demek|ogren|öğren|anlayamadim|anlayamadım|ozetle|özetle|kaç|nasıl|nasil)\b'
    _GRAMMAR_CONTENT = r'\b(tense|tenses|verb|noun|pronoun|article|preposition|conjunction|gerund|infinitive|collocation|phrasal|modal|passive|conditional|comparative|superlative|irregular|relative|reported|clause|speech|adjective|adverb|went|gone|wrote|ate|saw|took|made|came|got|gave|knew)\b'
    if _re3e.search(_GRAMMAR_ACTIONS, msg, _re3e.I) and _re3e.search(_GRAMMAR_CONTENT, msg, _re3e.I):
        return 'grammar'

    # 4. Explicit correction request
    # "X doğru mu?" pattern for English sentences
    if _m(r"[a-zA-Z].{5,}\s+(doğru\s+mu|dogru\s+mu|correct\?|right\?)", msg):
        return "correction"
    for p in CORRECTION_PATTERNS:
        if _m(p, msg):
            return "correction"

    # 5. Explicit vocabulary question
    for p in VOCAB_PATTERNS:
        if _m(p, msg):
            return "vocabulary"

    # 6. Explicit grammar question
    for p in GRAMMAR_PATTERNS:
        if _m(p, msg):
            return "grammar"

    # 7. Reading passage request
    for p in READING_PATTERNS:
        if _m(p, msg):
            return "reading"

    # 8. Quiz request
    for p in QUIZ_PATTERNS:
        if _m(p, msg):
            return "quiz"

    # 9. English learning / practice (general)
    for p in ENGLISH_PRACTICE_PATTERNS:
        if _m(p, msg):
            return "english"

    # 9b. Speaking practice
    if _m(r'benimle.{0,10}(ingilizce|english).{0,10}(konus|chat|speak|talk|pratic)', msg):
        return 'speaking_practice'
    
    if _m(r'\\bbenimle\\s+ingilizce\\s+konus', msg) or _m(r'\\blets?\\s+speak\\s+english\\b', msg) or _m(r'\\bspeaking\\s+practice\\b', msg) or _m(r'\\benglish\\s+conversation\\s+practice\\b', msg):
        return 'speaking_practice'

    # 9c. Progress
    import unicodedata as _ud
    def _n2(s):
        s=s.lower()
        nfkd=_ud.normalize('NFKD',s)
        return ''.join(c for c in nfkd if not _ud.combining(c))
    _mn = _n2(message)
    if any(p in _mn for p in ['ne kadar ilerledim','ilerleme kaydettim','progress','gelisimim','seviyem ne oldu','kac ilerledi','istatistik','learning stats','my progress','how much progress']):
        return 'progress'

    # 10. Coding signals
    if _m(r"\b(kod|code|program|script|function|class|debug|syntax|python|javascript|java|sql|html|css|algorithm)\b", msg):
        return "coding"

    # 10b. Calculation signals
    if _m(r"\b(\d+\s*[\+\-\*\/]\s*\d+|hesapla|calculate|kaç\s+eder|topla|çarp|böl|çıkar)\b", msg):
        return "calculation"

    # 10c. Creative signals
    if _m(r"\b(hikaye|story|poem|şiir|yaz\s+bana|write\s+me|bir\s+hikaye|roman|masal|şaka|joke|fıkra)\b", msg):
        return "creative"

    # 11. Current information signals — only when combined with price/weather/news topic
    if _m(r"\b(fiyat[ıi]?|ne\s+kadar|ka[cç]\s+para|ucuz|pahal[ıi])\b", msg):
        return "current_info"
    if _m(r"\b(hava\s+nas[ıi]l|weather|temperature|s[ıi]cakl[ıi]k|derece)\b", msg):
        return "current_info"
    if _m(r"\b(son\s+dakika|breaking\s+news|güncel\s+haber|latest\s+news)\b", msg):
        return "current_info"
    # "bugün" alone is NOT current_info — needs context (hava, borsa, döviz etc.)
    if _m(r"\b(döviz|kur|dolar|euro|borsa|bitcoin|kripto)\b", msg):
        return "current_info"

    # 11. General question — who/what/where/when/why/how questions not about English
    if _m(r"^(ne(dir|y?i?[mn]?)?|nedir|nerede|kim|hangi|ka[cç]|nasil|ne\s+zaman)\b", msg):
        return "general_question"
    if _m(r"^(what|who|where|when|why|how|which)\s+is\b", msg):
        return "general_question"

    # 12. "X nedir?" / "What is X?" → general_question regardless of topic
    if _m(r"\bnedir\b", msg) or _m(r"\bne\s+demek\b", msg):
        # but "ne demek" for a word is vocabulary
        if _m(r"\b(ne\s+demek|what\s+does\s+\w+\s+mean|meaning\s+of)\b", msg):
            return "vocabulary"
        return "general_question"

    # 13. Short messages → casual (only if no grammar/learning keyword)
    _GRAMMAR_COMMANDS = {'anlat','acikla','goster','soyle','anlayamadim','ogren',
                         'explain','describe','show','tell','teach',
                         'ornek','example','test','quiz','sor','alistir','practice',
                         'bosluk','doldur','fill','blank','devam','continue',
                         'gec','switch','change','next','sonraki','onceki'}
    _CASUAL_ONLY = {'tamam','ok','okay','super','harika','mükemmel','great','nice',
                    'peki','he','heh','aynen','vay','wow','ah','oh','hmm'}
    if len(msg.split()) <= 3:
        first = msg.strip().split()[0] if msg.strip() else ''
        if msg.strip() in _CASUAL_ONLY or first in _CASUAL_ONLY:
            return "casual"
        if first in _GRAMMAR_COMMANDS or msg.strip() in _GRAMMAR_COMMANDS:
            return "grammar"
        _learning_kws = ('bosluk','doldur','fill','blank','neden','why','because',
                         'grammar','vocabulary','ingilizce','english','past','present',
                         'future','tense','article','preposition','modal','gerund',
                         'yanlis','dogru','correct','wrong','hangi','nasil','ne zaman',
                         'test','quiz','soru','exercise','ornek','example','anlat')
        if not any(kw in msg for kw in _learning_kws):
            return "casual"

    return "general_question"


def should_use_rag(intent: str) -> bool:
    """RAG only for intents that genuinely need English knowledge base."""
    return intent in ("english", "grammar", "vocabulary", "correction", "reading", "quiz")


def should_use_memory(intent: str) -> bool:
    """Memory injection for learning intents only."""
    return intent in ("english", "grammar", "vocabulary", "correction",
                      "reading", "quiz", "general_question")


def build_streaming_system_prompt(intent: str, profile: dict, rag_context: str = "") -> str:
    """Build a focused system prompt based on intent.

    General questions get a general assistant prompt.
    English learning intents get the full teacher prompt.
    Self-intro / greeting stay minimal.
    """
    level = profile.get("current_level", "B1") if profile else "B1"
    native = profile.get("native_language", "Turkish") if profile else "Turkish"
    weak = profile.get("weak_areas", []) if profile else []
    target = profile.get("target_level", "C1") if profile else "C1"

    # Core persona — always present
    persona = (
        "You are LinguaForge Assistant, a private local AI running on Qwen2.5 7B "
        "entirely on the user's computer — no data leaves the machine. "
        "You are NOT ChatGPT, OpenAI, Gemini, Claude, or any cloud AI. "
        "Never claim to be human. Never invent information you do not have. "
        "If you lack current/live data (prices, weather, news), say so clearly — do NOT guess. "
        f"The user's native language is {native}. "
        "If the user writes in Turkish, respond naturally in Turkish. "
        "If the user writes in English, respond in English. "
        "You are specialised in English learning but can help with general questions too."
    )

    # --- Self introduction ---
    if intent == "self_intro":
        return persona + (
            "\n\nThe user is asking who you are. Give a warm, clear self-introduction. "
            "Say: you are LinguaForge Assistant, running locally on their computer. "
            "You specialise in English learning (grammar, vocabulary, reading, writing, "
            "conversation practice, CEFR A1-C2) but can also help with general questions. "
            "Keep it concise. Do NOT mention ports, file paths, or server internals."
        )

    # --- Greeting / casual ---
    if intent in ("greeting", "casual"):
        return persona + (
            "\n\nThis is a casual message. Respond naturally and warmly. "
            "Keep the reply brief. Do NOT launch into English lessons unprompted."
        )

    # --- Current information ---
    if intent == "current_info":
        return persona + (
            "\n\nThe user is asking about current/live information (prices, weather, news, etc.). "
            "You do NOT have access to real-time data or the internet. "
            "Clearly explain that you cannot provide up-to-date information on this topic "
            "and suggest where they can find it (e.g. a search engine). "
            "Do NOT make up prices, exchange rates, weather, or news."
        )

    # --- General question (not English learning) ---
    if intent == "general_question":
        return persona + (
            "\n\nThe user has a general question. Answer it helpfully and accurately. "
            "Do NOT turn this into an English lesson unless the user explicitly asks. "
            "If you are unsure, say so honestly."
        )

    # --- Writing / creative ---
    if intent in ("writing", "creative"):
        return persona + (
            "\n\nThe user wants creative or writing assistance. "
            "Help them write, create, or brainstorm as requested. "
            "Do not add unsolicited grammar corrections."
        )

    # --- Coding ---
    if intent == "coding":
        return persona + (
            "\n\nThe user has a coding or programming question. "
            "Answer it clearly and accurately. Provide working code examples where helpful. "
            "Do NOT turn this into an English lesson unless explicitly asked."
        )

    # --- Calculation ---
    if intent == "calculation":
        return persona + (
            "\n\nThe user needs a calculation or math answer. "
            "Compute it accurately and show your working if helpful. "
            "Do NOT turn this into an English lesson."
        )

    # --- English learning intents: grammar, vocabulary, correction, reading, quiz, english ---
    sections = [
        persona,
        f"\nYou are now acting as English Teacher mode.",
        f"Teaching context: CEFR {level} → {target}.",
    ]
    if weak:
        sections.append(f"The learner's weak areas: {', '.join(weak)}.")

    if intent == "correction":
        sections.append(
            "The user wants grammar/writing correction. "
            "Identify ALL errors clearly. Explain WHY each is wrong. "
            "Provide the corrected version. Be encouraging."
        )
    elif intent == "vocabulary":
        sections.append(
            "The user has a vocabulary question. "
            f"Explain at CEFR {level} level. Give definition, usage, and 2-3 example sentences."
        )
    elif intent == "grammar":
        sections.append(
            f"The user has a grammar question. Explain clearly at {level} level. "
            "Give the rule, common mistakes, and 2-3 examples."
        )
    elif intent == "reading":
        sections.append(
            f"Generate a reading passage at CEFR {level} level as requested. "
            "Include vocabulary highlights and comprehension questions."
        )
    elif intent == "quiz":
        sections.append(
            f"Create an English quiz appropriate for CEFR {level}. "
            "Follow the user's instructions for question count and type."
        )
    else:  # english / general english practice
        sections.append(
            "Help the user practise English. Be encouraging, clear, and practical. "
            "Correct errors gently — always explain WHY."
        )

    if rag_context:
        sections.append(
            "\n[KNOWLEDGE BASE — USE THIS AS PRIMARY SOURCE]"
            "\nThe following verified reference material has been retrieved for this question."
            "\nFor grammar rules, verb forms, tense usage, collocations, and common mistakes:"
            "\n  - TRUST the knowledge base information OVER your parametric training."
            "\n  - Do NOT contradict facts in the knowledge base (irregular verb forms, time expression translations, etc.)."
            "\n  - If the knowledge base contains the answer, use it directly — do NOT hallucinate alternatives."
            "\n  - If the knowledge base does NOT contain the specific answer, say so briefly, then give your best answer."
            f"\n\n{rag_context}"
            "\n[END KNOWLEDGE BASE]"
        )
    return "\n".join(sections)