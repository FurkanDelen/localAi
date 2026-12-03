# learning/mastery.py
# Knowledge tracing and mastery scoring for each English concept/skill.
from __future__ import annotations
import math, logging
from datetime import datetime, timedelta
from typing import Optional
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from data.database import get_connection

logger = logging.getLogger(__name__)

MASTERY_THRESHOLD = 0.85
WEAK_THRESHOLD    = 0.50
DECAY_HALF_LIFE   = 14
MIN_MASTERY       = 0.05
MAX_MASTERY       = 0.99

LR = {
    ("correct","easy"):   0.06, ("correct","medium"): 0.10, ("correct","hard"): 0.14,
    ("wrong",  "easy"):  -0.14, ("wrong",  "medium"): -0.10, ("wrong",  "hard"): -0.06,
}
DIFF_MAP = {"a1":"easy","a2":"easy","b1":"medium","b2":"medium","c1":"hard","c2":"hard",
            "easy":"easy","medium":"medium","hard":"hard"}


def _ensure_tables():
    conn = get_connection()
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS concept_mastery (
            id INTEGER PRIMARY KEY AUTOINCREMENT, concept TEXT NOT NULL UNIQUE,
            skill_area TEXT NOT NULL DEFAULT 'grammar',
            mastery REAL NOT NULL DEFAULT 0.3, confidence REAL NOT NULL DEFAULT 0.5,
            correct_count INTEGER NOT NULL DEFAULT 0, wrong_count INTEGER NOT NULL DEFAULT 0,
            streak INTEGER NOT NULL DEFAULT 0,
            last_practiced TEXT DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now')))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS mastery_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, concept TEXT NOT NULL,
            mastery REAL NOT NULL, event_type TEXT NOT NULL DEFAULT 'practice',
            created_at TEXT NOT NULL DEFAULT (datetime('now')))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS learning_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, concept TEXT NOT NULL,
            skill_area TEXT NOT NULL DEFAULT 'grammar',
            event_type TEXT NOT NULL, outcome TEXT NOT NULL DEFAULT 'unknown',
            difficulty TEXT NOT NULL DEFAULT 'medium',
            session_id TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now')))""")
        conn.commit()
    finally:
        conn.close()

_ensure_tables()
def _get_or_create(concept: str, skill_area: str = "grammar") -> dict:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM concept_mastery WHERE concept=?",
                           (concept.lower(),)).fetchone()
        if row:
            return dict(row)
        conn.execute("INSERT INTO concept_mastery (concept,skill_area) VALUES (?,?)",
                     (concept.lower(), skill_area))
        conn.commit()
        return dict(conn.execute("SELECT * FROM concept_mastery WHERE concept=?",
                                 (concept.lower(),)).fetchone())
    finally:
        conn.close()


def _save(concept: str, mastery: float, confidence: float,
          correct: int, wrong: int, streak: int):
    mastery = max(MIN_MASTERY, min(MAX_MASTERY, mastery))
    now = datetime.utcnow().isoformat()
    conn = get_connection()
    try:
        conn.execute(
            """UPDATE concept_mastery
               SET mastery=?,confidence=?,correct_count=?,wrong_count=?,
                   streak=?,last_practiced=?,updated_at=?
               WHERE concept=?""",
            (round(mastery,4), round(confidence,4), correct, wrong,
             streak, now, now, concept.lower()))
        conn.execute(
            "INSERT INTO mastery_history (concept,mastery) VALUES (?,?)",
            (concept.lower(), round(mastery,4)))
        conn.commit()
    finally:
        conn.close()


def _decay(mastery: float, last: Optional[str]) -> float:
    if not last:
        return mastery
    try:
        days = (datetime.utcnow() - datetime.fromisoformat(last)).days
    except ValueError:
        return mastery
    if days < 1:
        return mastery
    decayed = mastery * math.pow(0.5, days / DECAY_HALF_LIFE)
    return max(mastery * 0.20, decayed)


def get_status(m: float) -> str:
    if m >= MASTERY_THRESHOLD: return "mastered"
    if m >= 0.70: return "strong"
    if m >= WEAK_THRESHOLD: return "developing"
    if m >= 0.30: return "weak"
    return "unknown"


def get_trend(concept: str, window: int = 5) -> str:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT mastery FROM mastery_history WHERE concept=? "
            "ORDER BY created_at DESC LIMIT ?",
            (concept.lower(), window)).fetchall()
    finally:
        conn.close()
    if len(rows) < 2:
        return "unknown"
    scores = [r["mastery"] for r in reversed(rows)]
    mid = len(scores)//2
    a = sum(scores[:mid])/max(1,mid)
    b = sum(scores[mid:])/max(1,len(scores)-mid)
    if b >= MASTERY_THRESHOLD: return "mastered"
    if b - a > 0.05: return "improving"
    if b - a < -0.05: return "declining"
    return "stable"
def record_outcome(concept: str, correct: bool, difficulty: str = "medium",
                   skill_area: str = "grammar", session_id: str = "") -> dict:
    diff    = DIFF_MAP.get(difficulty.lower(), "medium")
    rec     = _get_or_create(concept, skill_area)
    m       = _decay(rec["mastery"], rec["last_practiced"])
    outcome = "correct" if correct else "wrong"
    lr      = LR[(outcome, diff)]
    streak  = (rec["streak"]+1) if correct else max(0, rec["streak"]-1)
    if correct and streak >= 3:
        lr *= 1.2
    c_cnt = rec["correct_count"] + (1 if correct else 0)
    w_cnt = rec["wrong_count"]   + (0 if correct else 1)
    conf  = min(0.99, (c_cnt+w_cnt) / (c_cnt+w_cnt+5))
    _save(concept, m+lr, conf, c_cnt, w_cnt, streak)
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO learning_events "
            "(concept,skill_area,event_type,outcome,difficulty,session_id) "
            "VALUES (?,?,?,?,?,?)",
            (concept.lower(), skill_area, "practice", outcome, diff, session_id))
        conn.commit()
    finally:
        conn.close()
    upd = _get_or_create(concept, skill_area)
    return {"concept": concept, "mastery": round(upd["mastery"],3),
            "confidence": round(upd["confidence"],3),
            "trend": get_trend(concept), "status": get_status(upd["mastery"])}


def get_mastery(concept: str) -> dict:
    rec = _get_or_create(concept)
    m   = _decay(rec["mastery"], rec["last_practiced"])
    return {"concept": concept, "mastery": round(m,3),
            "confidence": round(rec["confidence"],3),
            "correct_count": rec["correct_count"],
            "wrong_count": rec["wrong_count"],
            "streak": rec["streak"],
            "last_practiced": rec["last_practiced"],
            "status": get_status(m), "trend": get_trend(concept)}


def get_all_mastery() -> list:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM concept_mastery ORDER BY mastery ASC").fetchall()
    finally:
        conn.close()
    result = []
    for row in rows:
        d = dict(row)
        m = _decay(d["mastery"], d["last_practiced"])
        result.append({"concept": d["concept"], "skill_area": d["skill_area"],
                        "mastery": round(m,3), "confidence": round(d["confidence"],3),
                        "status": get_status(m), "trend": get_trend(d["concept"]),
                        "last_practiced": d["last_practiced"]})
    return result


def get_weak_concepts(limit: int = 5) -> list:
    return [c for c in get_all_mastery() if c["mastery"] < WEAK_THRESHOLD][:limit]


def get_strong_concepts(limit: int = 5) -> list:
    return [c for c in reversed(get_all_mastery()) if c["mastery"] >= 0.70][:limit]


def get_overdue_for_review(days: int = 7) -> list:
    cutoff = (datetime.utcnow()-timedelta(days=days)).isoformat()
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM concept_mastery "
            "WHERE (last_practiced IS NULL OR last_practiced<?) AND mastery<?",
            (cutoff, MASTERY_THRESHOLD)).fetchall()
    finally:
        conn.close()
    return [{"concept": r["concept"], "mastery": round(r["mastery"],3),
             "last_practiced": r["last_practiced"]} for r in rows]


def build_skill_graph() -> dict:
    graph: dict = {a:{} for a in
                   ["grammar","vocabulary","reading","writing","speaking","other"]}
    for c in get_all_mastery():
        area = c.get("skill_area","other")
        if area not in graph:
            area = "other"
        graph[area][c["concept"]] = {
            "mastery": c["mastery"], "status": c["status"], "trend": c["trend"]}
    summary = {}
    for area, concepts in graph.items():
        if concepts:
            avg = sum(v["mastery"] for v in concepts.values()) / len(concepts)
            summary[area] = {"average_mastery": round(avg,3),
                             "status": get_status(avg), "concepts": concepts}
    return summary

def get_forgetting_risk(concept: str) -> float:
    rec = _get_or_create(concept)
    if not rec.get('last_practiced'):
        return 0.8
    try:
        days = (datetime.utcnow() - datetime.fromisoformat(rec['last_practiced'])).days
    except Exception:
        return 0.5
    m = rec['mastery']
    decay_rate = math.pow(0.5, days / DECAY_HALF_LIFE)
    risk = (1.0 - m) * (1.0 - decay_rate) + (days / 30.0) * 0.2
    return round(min(0.99, max(0.0, risk)), 3)

def get_review_priority(concept: str) -> float:
    m = get_mastery(concept)
    mastery_val = m.get('mastery', 0.5)
    risk = get_forgetting_risk(concept)
    trend_penalty = 0.1 if m.get('trend') == 'declining' else 0.0
    priority = (1.0 - mastery_val) * 0.5 + risk * 0.4 + trend_penalty + 0.1
    return round(min(1.0, priority), 3)

def recommend_difficulty(concept: str) -> str:
    m = get_mastery(concept)
    mastery_val = m.get('mastery', 0.3)
    streak = _get_or_create(concept).get('streak', 0)
    if mastery_val >= 0.85:
        return 'hard'
    if mastery_val >= 0.65 and streak >= 2:
        return 'hard'
    if mastery_val >= 0.50:
        return 'medium'
    if mastery_val >= 0.30 and streak >= 3:
        return 'medium'
    return 'easy'

def get_review_schedule(limit: int = 10) -> list:
    all_concepts = get_all_mastery()
    result = []
    for c in all_concepts:
        if c.get('mastery', 1.0) >= MASTERY_THRESHOLD and c.get('trend') != 'declining':
            continue
        priority = get_review_priority(c['concept'])
        risk = get_forgetting_risk(c['concept'])
        result.append({
            'concept': c['concept'],
            'mastery': c['mastery'],
            'status': c['status'],
            'trend': c['trend'],
            'forgetting_risk': risk,
            'review_priority': priority,
            'recommended_difficulty': recommend_difficulty(c['concept']),
        })
    result.sort(key=lambda x: x['review_priority'], reverse=True)
    return result[:limit]

def get_predictions(limit: int = 5) -> dict:
    all_m = get_all_mastery()
    high_risk = sorted(
        [{'concept': c['concept'], 'mastery': c['mastery'], 'forgetting_risk': get_forgetting_risk(c['concept'])}
         for c in all_m],
        key=lambda x: x['forgetting_risk'], reverse=True)[:limit]
    declining = [c for c in all_m if c.get('trend') == 'declining'][:limit]
    weak = [c for c in all_m if c.get('mastery', 1) < WEAK_THRESHOLD][:limit]
    return {
        'high_forgetting_risk': high_risk,
        'declining_concepts': declining,
        'weak_concepts': weak,
    }
