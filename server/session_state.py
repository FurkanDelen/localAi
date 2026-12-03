# server/session_state.py
from __future__ import annotations
import time, threading, unicodedata
from typing import Optional
from dataclasses import dataclass, field

TEACHER_INTENTS = {'grammar','vocabulary','correction','reading',
                   'quiz','english','speaking_practice','study_plan'}

def _intent_to_skill(intent):
    return {'grammar':'grammar','correction':'grammar','vocabulary':'vocabulary',
            'reading':'reading','quiz':'grammar','english':'general',
            'speaking_practice':'speaking'}.get(intent,'general')

@dataclass
class ConversationState:
    session_id: str
    active_topic: Optional[str] = None
    active_intent: Optional[str] = None
    active_task: Optional[str] = None
    active_skill: Optional[str] = None
    active_mode: str = 'general'
    last_question: Optional[str] = None
    last_answer: Optional[str] = None
    study_plan_tasks: list = field(default_factory=list)
    correction_intensity: str = 'medium'
    last_updated: float = field(default_factory=time.time)
    # Exercise state machine
    active_exercise: Optional[dict] = None   # {type,topic,question,expected_answer,accepted_answers,status}
    last_eval: Optional[dict] = None          # {answer,correct,explanation}
    explanation_depth: str = 'normal'         # normal | simpler | detailed
    response_length: str = 'normal'           # very_short | short | normal | detailed

    def update_topic(self, topic, intent, task='explanation'):
        self.active_topic = topic
        self.active_intent = intent
        self.active_task = task
        self.active_skill = _intent_to_skill(intent)
        self.active_mode = 'teacher' if intent in TEACHER_INTENTS else 'general'
        self.last_updated = time.time()

    def set_quiz(self, question):
        self.active_task = 'quiz'
        self.last_question = question
        self.last_updated = time.time()

    def set_answer(self, answer):
        self.last_answer = answer
        self.last_updated = time.time()

    def set_exercise(self, ex_type, question, expected_answer, accepted_answers=None, topic=None):
        self.active_exercise = {
            'type': ex_type,
            'topic': topic or self.active_topic or '',
            'question': question,
            'expected_answer': expected_answer,
            'accepted_answers': accepted_answers or [expected_answer],
            'status': 'waiting_answer',
        }
        self.active_task = ex_type
        self.last_question = question
        self.last_updated = time.time()

    def evaluate_answer(self, user_answer):
        if not self.active_exercise or self.active_exercise.get('status') != 'waiting_answer':
            return None
        ua = user_answer.strip().lower()
        accepted = [a.strip().lower() for a in self.active_exercise.get('accepted_answers', [])]
        correct = ua in accepted or ua == self.active_exercise.get('expected_answer','').lower()
        self.active_exercise['status'] = 'answered_correctly' if correct else 'answered_wrong'
        self.last_eval = {
            'answer': user_answer,
            'correct': correct,
            'expected': self.active_exercise.get('expected_answer',''),
            'question': self.active_exercise.get('question',''),
        }
        self.last_answer = user_answer
        self.last_updated = time.time()
        return self.last_eval

    def clear_exercise(self):
        self.active_exercise = None
        self.last_eval = None
        self.last_updated = time.time()

    def to_context_block(self):
        parts = []
        if self.active_topic:
            parts.append('ACTIVE_TOPIC: ' + self.active_topic)
        if self.active_task:
            parts.append('ACTIVE_TASK: ' + self.active_task)
        if self.active_mode != 'general':
            parts.append('MODE: ' + self.active_mode)
        if self.explanation_depth and self.explanation_depth != 'normal':
            parts.append('EXPLANATION_DEPTH: ' + self.explanation_depth)
        if self.active_exercise:
            ex = self.active_exercise
            parts.append('ACTIVE_EXERCISE_TYPE: ' + ex.get('type',''))
            parts.append('ACTIVE_EXERCISE_QUESTION: ' + ex.get('question',''))
            parts.append('ACTIVE_EXERCISE_STATUS: ' + ex.get('status',''))
            if ex.get('status') != 'waiting_answer':
                parts.append('ACTIVE_EXERCISE_ANSWER: ' + ex.get('expected_answer',''))
        if self.last_eval:
            ev = self.last_eval
            parts.append('LAST_EVAL_ANSWER: ' + str(ev.get('answer','')))
            parts.append('LAST_EVAL_CORRECT: ' + str(ev.get('correct','')))
            parts.append('LAST_EVAL_EXPECTED: ' + str(ev.get('expected','')))
        if self.last_question and not self.active_exercise:
            parts.append('LAST_QUESTION: ' + self.last_question)
        if self.last_answer and not self.active_exercise:
            parts.append('LAST_ANSWER: ' + self.last_answer)
        if self.study_plan_tasks:
            items = ', '.join(str(i+1)+'.'+t['concept'] for i,t in enumerate(self.study_plan_tasks[:5]))
            parts.append('STUDY_PLAN: ' + items)
        return chr(10).join(parts)

_LOCK = threading.Lock()
_STORE = {}
_TTL = 3600 * 4

def get_state(session_id):
    with _LOCK:
        _cleanup()
        if session_id not in _STORE:
            _STORE[session_id] = ConversationState(session_id=session_id)
        return _STORE[session_id]

def clear_state(session_id):
    with _LOCK:
        _STORE.pop(session_id, None)

def _cleanup():
    now = time.time()
    expired = [k for k,v in _STORE.items() if now - v.last_updated > _TTL]
    for k in expired:
        del _STORE[k]

_FU_TR = {'anlat','devam','devam et','bir ornek ver','ornek ver','ornek','bir tane daha','bir tane','tane daha','baska bir soru','baska soru','soru sor','daha zor olsun','daha kolay','basit anlat','basitten anlat','anlat bana','anlat bakalim',
          'beni test et','test et','test','quiz yap','quiz','sor bana',
          'ilkinden baslayalim','ilkinden basla','neden','neden yanlis',
          'daha basit','daha zor','tekrar','peki','evet','hayir','tamam',
          'ok','anladim','dogru mu','yanlis mi','cevabim','cevap'}
_FU_EN = {'explain','continue','go on','next','more','another','example',
          'give an example','test me','quiz me','why','simpler','easier',
          'harder','yes','no','ok','okay','i see','got it','my answer is',
          'my answer','correct?','is this right','check my answer',
          'next one','move on','go to next','switch to','the second one',
          'the first one','go back','previous one'}

_FU_TR_EXTRA = {'sonrakine gec','sonrakine','ikincisine gec','ikincisine',
                'oncekini','onceki','ilkine don','ilkine','niye','bunu',
                'onu','aynen','gec','atla','hayir onu demedim',
                'cevabim','cevap verdim','nastl','nastl yaptim',
                'nasil','nasil yaptim','devam edelim','hadi devam',
                'simdi ne','ne yapayim','anlat bakim','anlat bakayim',
                'bosluk doldurma yap','bosluk doldur','bosltuk doldurma',
                'fill blank','fill in the blank','fill-in-the-blank',
                'egzersiz yap','alıştırma yap','alistirma yap',
                'cumle tamamla','cumle yaz','ornek cumle',
                'daha zor bir soru','daha kolay bir soru',
                'bir soru daha','soru sor','yeni soru',
                'bir alistirma','pratik yap','pratik ver'}

def _norm(s):
    s = s.lower().strip()
    nfkd = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in nfkd if not unicodedata.combining(c))
    return s.replace('i','i').replace('g','g').replace('s','s')

_TOPIC_ANCHORS = {'past simple','present perfect','past perfect','present continuous',
                  'past continuous','future','conditional','passive','modal','article',
                  'preposition','phrasal verb','gerund','infinitive','relative clause',
                  'reported speech','present simple','future simple','future perfect',
                  'past simple anlat','present perfect anlat'}

def _phrase_match(phrase, s):
    import re as _re
    # Use word boundary for short phrases to avoid substring false positives
    if len(phrase) <= 4:
        return bool(_re.search(r'(?<![a-z])' + _re.escape(phrase) + r'(?![a-z])', s))
    return phrase in s

# Messages that are NEVER follow-ups regardless of other matches
_NOT_FOLLOW_UP = {
    'tamam','ok','okay','super','harika','great','nice','peki','heh','aynen',
    'vay','wow','ah','oh','hmm','tamamdir','anladim','iyi','guzel','merhaba',
    'selam','hi','hello','hey','thanks','tesekkur','sagol',
}

# Patterns that indicate a new topic/general question — not a follow-up
_NOT_FU_PATTERNS = [
    r'^(bugun|bugün)\s+(hava|ne kadar|nasil|nerede)',
    r'^(turkiye|istanbul|ankara)',
    r'^(iphone|android|telefon|bilgisayar)',
    r'^(dolar|euro|para|fiyat)',
    r'^\d+',
]

def is_follow_up(message):
    import re as _re_fu
    s = _norm(message)
    # Hard exclusions — never follow-up
    if s.strip() in _NOT_FOLLOW_UP:
        return False
    for pat in _NOT_FU_PATTERNS:
        if _re_fu.search(pat, s):
            return False
    s = _norm(message)
    # If message explicitly introduces a new topic, it is NOT a follow-up
    for anchor in _TOPIC_ANCHORS:
        if anchor in s and len(message.split()) <= 5:
            if not any(fu in s for fu in ('daha','tekrar','yine','once more','again')):
                return False
    if s in _FU_TR or s in _FU_EN or s in _FU_TR_EXTRA:
        return True
    if len(message.split()) <= 6:
        for phrase in list(_FU_TR) + list(_FU_EN) + list(_FU_TR_EXTRA):
            if _phrase_match(phrase, s):
                return True
    return False


# Turkish grammar term -> English topic mapping
_TR_TOPIC_MAP = {
    # Pronouns
    'zamir':'pronouns','zamirler':'pronouns','zamirleri':'pronouns',
    'zamirlerin':'pronouns','zamiri':'pronouns','zamire':'pronouns',
    # Verbs
    'fiil':'verbs','fiiller':'verbs','fiilleri':'verbs','filler':'verbs',
    # Nouns
    'isim':'nouns','isimler':'nouns','isimleri':'nouns',
    # Adjectives (with/without Turkish chars)
    'sifat':'adjectives','sifatlar':'adjectives','sifatlari':'adjectives','sifatlara':'adjectives',
    'sıfat':'adjectives','sıfatlar':'adjectives','sıfatları':'adjectives','sıfatlara':'adjectives',
    # Adverbs
    'zarf':'adverbs','zarflar':'adverbs','zarflari':'adverbs','zarfları':'adverbs',
    # Prepositions
    'edat':'prepositions','edatlar':'prepositions','edatlari':'prepositions','edatları':'prepositions',
    # Conjunctions (with/without Turkish chars)
    'baglac':'conjunctions','baglaç':'conjunctions','baglaçlar':'conjunctions',
    'bağlaç':'conjunctions','bağlaçlar':'conjunctions','bağlaçları':'conjunctions',
    'baglaçlar':'conjunctions','baglaçları':'conjunctions',
    # Time expressions
    'zaman ifadesi':'time expressions','zaman ifadeleri':'time expressions',
    'zaman ifadelerini':'time expressions','zaman ifadesini':'time expressions',
    # Tenses
    'zamanlar':'tenses','zamanları':'tenses','zamanların':'tenses',
    # Past Simple
    'gecmis':'past simple','geçmiş':'past simple','gecmis zaman':'past simple',
    'geçmiş zaman':'past simple','gecmis zamanı':'past simple','geçmiş zamanı':'past simple',
    # Present Simple
    'simdiki zaman':'present simple','şimdiki zaman':'present simple',
    # Future
    'gelecek zaman':'future simple','gelecek':'future simple',
    # Modal verbs
    'kip':'modal verbs','kipler':'modal verbs',
    'modal verbleri':'modal verbs','modal verblerini':'modal verbs',
    # Articles
    'artikel':'articles','tanımlik':'articles','tanımlık':'articles',
    # Conditionals
    'sart':'conditionals','şart':'conditionals','kosul':'conditionals','koşul':'conditionals',
    # Passive voice
    'edilgen':'passive voice','pasif':'passive voice',
    # Comparatives
    'karsilastirma':'comparatives','karşılaştırma':'comparatives',
    # Gerunds
    'ulac':'gerunds','ulaç':'gerunds',
    # Collocations
    'eslesme':'collocations','eşleşme':'collocations',
    # Phrasal verbs (Turkish suffixed)
    'phrasal verbsları':'phrasal verbs','phrasal verbleri':'phrasal verbs',
    'prepositionları':'prepositions','prepositionleri':'prepositions',
    'pronounları':'pronouns','pronounleri':'pronouns',
    'collocationları':'collocations','collocationleri':'collocations',
    # Irregular verbs (English+Turkish suffix)
    'irregular verbleri':'irregular verbs','irregular verblerini':'irregular verbs',
    'irregular':'irregular verbs',
    # Phrasal verbs
    'phrasal verbs':'phrasal verbs',
    # Aynen / onay kelimeleri — topic değil
}

def _normalize_typo(word):
    import re
    # collapse 3+ repeated identical chars: 'baan'->'ban', 'baaan'->'ban'
    return re.sub(r'(.){2,}', r'\1', word.lower())

def _strip_tr_suffix(word):
    for suf in ('leri','lari','lara','lere','ler','lar','ini','ını',
                'yi','yı','de','da','den','dan','in','ın','i','ı',
                'e','a','ni','nı','yi','yu','yü'):
        if word.endswith(suf) and len(word)-len(suf) >= 3:
            return word[:-len(suf)]
    return word

def extract_topic_from_message(message):
    import re as _re
    msg = message.lower().strip()
    msg_norm = _re.sub(r'(.)\1{2,}', r'\1', msg)  # baan->ban typo fix
    STOP_WORDS = {'merhaba','selam','hi','hello','hey','tamam','ok','evet','hayir',
                  'nedir','nasil','anlat','acikla','explain','what','how','why',
                  'is','are','do','does','can','please','bana','benim','beni',
                  'ban','baan','baana'}
    TOPICS = ['present perfect','past simple','past perfect','present simple',
              'present continuous','past continuous','future simple','future perfect',
              'conditionals','passive voice','reported speech','relative clauses',
              'modal verbs','articles','prepositions','conjunctions',
              'phrasal verbs','idioms','collocations','comparatives',
              'superlatives','gerunds','infinitives','pronunciation',
              'vocabulary','reading','writing','speaking','listening',
              'pronouns','verbs','nouns','adjectives','adverbs',
              'time expressions','tenses']
    # 1. English topic direct match
    for t in TOPICS:
        if t in msg_norm or t in msg:
            return t

    # 1b. Typo-tolerant tense prefix matching
    # e.g. "present cont" → present continuous, "past simpl" → past simple
    _TENSE_PREFIXES = [
        ('present cont', 'present continuous'),
        ('present perf', 'present perfect'),
        ('present sim',  'present simple'),
        ('past sim',     'past simple'),
        ('past cont',    'past continuous'),
        ('past perf',    'past perfect'),
        ('past perfec',  'past perfect'),
        ('future sim',   'future simple'),
        ('future perf',  'future perfect'),
        ('modal verb',   'modal verbs'),
        ('phrasal verb', 'phrasal verbs'),
        ('phrassal',     'phrasal verbs'),
        ('pahrassal',    'phrasal verbs'),
        ('passive voi',  'passive voice'),
        ('relative cla', 'relative clauses'),
        ('reported sp',  'reported speech'),
    ]
    for prefix, topic in _TENSE_PREFIXES:
        if msg_norm.startswith(prefix) or f' {prefix}' in msg_norm or \
           msg.startswith(prefix) or f' {prefix}' in msg:
            return topic
    # 2. Turkish multi-word & single-word lookup
    for tr_phrase, en_topic in _TR_TOPIC_MAP.items():
        if tr_phrase in msg or tr_phrase in msg_norm:
            return en_topic
    # 3. Word-level Turkish suffix-stripped lookup
    for word in msg_norm.split():
        if word in _TR_TOPIC_MAP:
            return _TR_TOPIC_MAP[word]
        root = _strip_tr_suffix(word)
        if root != word and root in _TR_TOPIC_MAP:
            return _TR_TOPIC_MAP[root]
    words = msg.split()
    words_norm = msg_norm.split()
    COMMAND_WORDS = {'daha','basit','zor','kolay','anlat','anlayamadim','ornek',
                     'ver','yap','sor','bosluk','bosltuk','doldur','test','beni','neden',
                     'devam','tane','gec','sonraki','onceki','ilki','ikinci',
                     'fill','blank','example','give','make','create','simple',
                     'easier','harder','another','one','more','why','next',
                     'previous','continue','switch','explain',
                     'bir','peki','evet','hayir','tamam','ok','yani','ne',
                     'hem','da','de','mi','mu','ya','bu','su','o','ben','sen',
                     'baska','yeni','ayni','tekrar','hadi','haydi','gel',
                     'aynen','kesinlikle','tabii','bilmiyorum','anladim',
                     'b','c','a','d','went','go','gone','done','been',
                     'ban','baan','baana'}
    FOLLOW_UP_PHRASES = {
        'bir tane daha','bir tane','tane daha','bir daha',
        'bir ornek','bir ornek daha','ornek ver',
        'baska bir soru','baska soru','soru daha',
        'bir soru daha','yeni soru','devam et',
        'one more','another one','give me another','next one',
    }
    if msg.strip() in FOLLOW_UP_PHRASES or msg_norm.strip() in FOLLOW_UP_PHRASES:
        return None
    if 1 <= len(words) <= 4 and all(c.isalpha() or c==' ' for c in msg_norm):
        first_w = words_norm[0] if words_norm else ''
        if (msg_norm.strip() not in STOP_WORDS and
            msg.strip() not in FOLLOW_UP_PHRASES and
            first_w not in COMMAND_WORDS and
            first_w not in STOP_WORDS and
            len(msg_norm.strip()) > 3):
            # If first word is typo stop-word, skip it and use rest
            if first_w in STOP_WORDS or first_w in COMMAND_WORDS:
                remainder = ' '.join(words[1:])
                return remainder if len(remainder) > 2 else None
            return msg_norm.strip()
    return None
