# server/conv_state.py — Conversation state tracker
from __future__ import annotations
import time, logging, unicodedata
from typing import Optional
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)


@dataclass
class ConvState:
    session_id: str
    active_topic: Optional[str] = None
    active_skill: Optional[str] = None
    active_task: Optional[str] = None
    active_mode: Optional[str] = None
    active_cefr: Optional[str] = None
    previous_question: Optional[str] = None
    previous_answer: Optional[str] = None
    previous_ai_reply: Optional[str] = None
    study_plan_tasks: list = field(default_factory=list)
    current_task_index: int = 0
    correction_intensity: str = "medium"
    conversation_turn: int = 0
    last_updated: float = field(default_factory=time.time)

    def to_dict(self): return asdict(self)

    @classmethod
    def from_dict(cls, d):
        d2 = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(**d2)


class ConvStateManager:
    TTL = 4 * 3600

    def __init__(self): self._store: dict = {}

    def get(self, sid: str) -> ConvState:
        self._evict()
        if sid not in self._store:
            self._store[sid] = ConvState(session_id=sid)
        return self._store[sid]

    def update(self, s: ConvState):
        s.last_updated = time.time()
        self._store[s.session_id] = s

    def clear(self, sid: str): self._store.pop(sid, None)

    def _evict(self):
        now = time.time()
        dead = [k for k, v in self._store.items() if now - v.last_updated > self.TTL]
        for k in dead:
            del self._store[k]


_mgr = ConvStateManager()


def get_conv_state(sid: str) -> ConvState: return _mgr.get(sid)
def save_conv_state(s: ConvState): _mgr.update(s)
def clear_conv_state(sid: str): _mgr.clear(sid)


SHORT_REFS = {
    "anlat", "anlatın", "acikla", "devam", "devam et", "ornek ver",
    "bir ornek", "baska ornek", "bir tane daha", "bir daha",
    "beni test et", "test et", "soru sor", "neden", "nasil",
    "ne demek", "tamam", "anladim", "ok", "peki", "daha basit",
    "daha kolay", "daha zor", "yanlis mi", "dogru mu",
    "ilkinden baslayalim", "bir sonraki", "sonraki", "tekrar anlat",
    "explain", "continue", "go on", "next", "give an example",
    "example", "another example", "test me", "quiz me", "why",
    "how", "simpler", "easier", "harder", "is this correct",
    "am i right", "got it", "i see", "understood",
}


def _norm(s: str) -> str:
    nfkd = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def is_short_reference(message: str) -> bool:
    m = _norm(message.strip())
    if m in SHORT_REFS:
        return True
    if len(message.split()) <= 3:
        for ref in SHORT_REFS:
            if m.startswith(ref):
                return True
    return False


def resolve_reference(message: str, state: ConvState, history: list) -> dict:
    m = _norm(message.strip())
    resolved = dict(
        topic=state.active_topic,
        skill=state.active_skill,
        task=state.active_task,
        mode=state.active_mode,
        cefr=state.active_cefr,
        extra_context=""
    )

    def ctx():
        p = []
        if state.active_topic: p.append("Topic: " + state.active_topic)
        if state.active_skill: p.append("Skill: " + state.active_skill)
        if state.active_cefr:  p.append("CEFR: " + state.active_cefr)
        return " | ".join(p)

    if any(w in m for w in ["anlat", "explain", "acikla"]):
        resolved["task"] = "explanation"
        resolved["extra_context"] = ctx()
    elif any(w in m for w in ["ornek", "example"]):
        resolved["task"] = "example"
        resolved["extra_context"] = ctx()
    elif any(w in m for w in ["test", "quiz", "soru sor", "sina"]):
        resolved["task"] = "quiz"
        resolved["extra_context"] = ctx()
    elif any(w in m for w in ["devam", "continue", "go on", "next"]):
        resolved["task"] = state.active_task or "explanation"
        tail = state.previous_ai_reply[-200:] if state.previous_ai_reply else ""
        resolved["extra_context"] = "Continue from: " + (state.active_topic or "") + " | " + tail
    elif any(w in m for w in ["neden", "why", "nasil", "how"]):
        prev = state.previous_ai_reply[-300:] if state.previous_ai_reply else ""
        resolved["task"] = "explanation"
        resolved["extra_context"] = "User asks why/how. Previous reply: " + (prev or state.active_topic or "")
    elif any(w in m for w in ["basit", "kolay", "simpler", "easier"]):
        resolved["task"] = "explanation"
        resolved["extra_context"] = "Explain " + (state.active_topic or "the topic") + " more simply."
    elif any(w in m for w in ["ilkinden", "baslayalim", "first"]):
        if state.study_plan_tasks:
            first = state.study_plan_tasks[0]
            resolved["topic"] = first
            resolved["task"] = "start_lesson"
            resolved["extra_context"] = "Start lesson on: " + first
    elif any(w in m for w in ["yanlis", "dogru", "correct", "right", "wrong"]):
        q = state.previous_question or ""
        a = state.previous_answer or ""
        resolved["task"] = "evaluate_answer"
        resolved["extra_context"] = "Question: " + q + " | User answer: " + a
    return resolved