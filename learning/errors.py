# learning/errors.py — Persistent Error Intelligence System
# STRICT EVIDENCE RULE: Only actual user messages are learner evidence.
from __future__ import annotations
import json, logging
from datetime import datetime
from typing import Optional
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from data.database import get_connection

logger = logging.getLogger(__name__)

SEVERITY_CRITICAL  = 3
SEVERITY_IMPORTANT = 2
SEVERITY_MINOR     = 1
STATUS_ACTIVE    = "active"
STATUS_IMPROVING = "improving"
STATUS_STABLE    = "stable"
STATUS_RESOLVED  = "resolved"

_CREATE_ERRORS = (
    "CREATE TABLE IF NOT EXISTS learner_errors ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT,"
    "concept TEXT NOT NULL,"
    "category TEXT NOT NULL DEFAULT 'grammar',"
    "cluster_id TEXT DEFAULT NULL,"
    "learner_text TEXT NOT NULL,"
    "corrected_text TEXT NOT NULL DEFAULT '',"
    "explanation TEXT NOT NULL DEFAULT '',"
    "severity INTEGER NOT NULL DEFAULT 2,"
    "frequency INTEGER NOT NULL DEFAULT 1,"
    "status TEXT NOT NULL DEFAULT 'active',"
    "confidence REAL NOT NULL DEFAULT 0.5,"
    "first_seen TEXT NOT NULL DEFAULT (datetime('now')),"
    "last_seen TEXT NOT NULL DEFAULT (datetime('now')),"
    "session_id TEXT DEFAULT '')"
)
_CREATE_CLUSTERS = (
    "CREATE TABLE IF NOT EXISTS error_clusters ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT,"
    "cluster_id TEXT NOT NULL UNIQUE,"
    "pattern TEXT NOT NULL,"
    "description TEXT NOT NULL DEFAULT '',"
    "frequency INTEGER NOT NULL DEFAULT 0,"
    "severity INTEGER NOT NULL DEFAULT 2,"
    "related_concepts TEXT NOT NULL DEFAULT '[]',"
    "examples TEXT NOT NULL DEFAULT '[]',"
    "first_seen TEXT NOT NULL DEFAULT (datetime('now')),"
    "last_seen TEXT NOT NULL DEFAULT (datetime('now')))"
)
_CREATE_STRATEGY = (
    "CREATE TABLE IF NOT EXISTS teaching_strategy_stats ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT,"
    "concept TEXT NOT NULL,"
    "strategy TEXT NOT NULL,"
    "attempts INTEGER NOT NULL DEFAULT 0,"
    "successes INTEGER NOT NULL DEFAULT 0,"
    "last_used TEXT NOT NULL DEFAULT (datetime('now')),"
    "UNIQUE(concept, strategy))"
)

def _ensure_tables():
    conn = get_connection()
    try:
        conn.execute(_CREATE_ERRORS)
        conn.execute(_CREATE_CLUSTERS)
        conn.execute(_CREATE_STRATEGY)
        conn.commit()
    finally:
        conn.close()

_ensure_tables()

_CLUSTERS = [
    {"cluster_id": "past_participle_confusion", "pattern": "have+wrong_form",
     "description": "Irregular past participle error",
     "examples": ["have went", "have saw", "have ate", "have drank", "have came", "have ran"],
     "concept": "present_perfect", "severity": SEVERITY_IMPORTANT},
    {"cluster_id": "copula_adj_pattern", "pattern": "am/is/are+verb",
     "description": "Adjective-verb confusion after copula",
     "examples": ["i am agree", "i am understand", "i am prefer", "i am know"],
     "concept": "verb_form", "severity": SEVERITY_IMPORTANT},
    {"cluster_id": "preposition_error", "pattern": "wrong_preposition",
     "description": "Preposition/collocation confusion",
     "examples": ["interested on", "afraid from", "married with", "depend of"],
     "concept": "prepositions", "severity": SEVERITY_IMPORTANT},
    {"cluster_id": "article_omission", "pattern": "missing_article",
     "description": "Missing article before noun",
     "examples": ["i went to hospital", "she is teacher", "he has car"],
     "concept": "articles", "severity": SEVERITY_IMPORTANT},
    {"cluster_id": "tense_confusion", "pattern": "past_simple_vs_present_perfect",
     "description": "Tense confusion: Past Simple vs Present Perfect",
     "examples": ["i have went yesterday", "i have seen him last year"],
     "concept": "tenses", "severity": SEVERITY_IMPORTANT},
]

def _match_cluster(learner_text: str) -> Optional[str]:
    lt = learner_text.lower().strip()
    for cp in _CLUSTERS:
        for ex in cp["examples"]:
            if ex.lower() in lt:
                return cp["cluster_id"]
    return None

def _update_cluster(cluster_id: str):
    cp = next((c for c in _CLUSTERS if c["cluster_id"] == cluster_id), None)
    if not cp:
        return
    conn = get_connection()
    try:
        now = datetime.utcnow().isoformat()
        row = conn.execute("SELECT id FROM error_clusters WHERE cluster_id=?", (cluster_id,)).fetchone()
        if row:
            conn.execute("UPDATE error_clusters SET frequency=frequency+1,last_seen=? WHERE cluster_id=?", (now, cluster_id))
        else:
            conn.execute(
                "INSERT INTO error_clusters (cluster_id,pattern,description,frequency,severity,related_concepts,examples) VALUES (?,?,?,1,?,?,?)",
                (cluster_id, cp["pattern"], cp["description"], cp["severity"],
                 json.dumps([cp["concept"]]), json.dumps(cp["examples"][:3])))
        conn.commit()
    finally:
        conn.close()

def record_error(learner_text, concept, corrected_text='', explanation='', category='grammar', severity=2, session_id=''):
    if not learner_text or not learner_text.strip():
        return {}
    cluster_id = _match_cluster(learner_text)
    if cluster_id:
        _update_cluster(cluster_id)
    import datetime as _dt
    now = _dt.datetime.utcnow().isoformat()
    conn = get_connection()
    try:
        existing = conn.execute('SELECT id,frequency,confidence FROM learner_errors WHERE concept=? AND learner_text=?', (concept.lower(), learner_text)).fetchone()
        if existing:
            freq = existing[1] + 1
            conf = min(0.99, existing[2] + 0.1)
            st = STATUS_ACTIVE if freq < 3 else STATUS_STABLE
            conn.execute('UPDATE learner_errors SET frequency=?,confidence=?,last_seen=?,cluster_id=?,status=? WHERE id=?', (freq, conf, now, cluster_id, st, existing[0]))
            conn.commit()
            row = conn.execute('SELECT * FROM learner_errors WHERE id=?', (existing[0],)).fetchone()
        else:
            conn.execute('INSERT INTO learner_errors (concept,category,cluster_id,learner_text,corrected_text,explanation,severity,frequency,status,confidence,session_id) VALUES (?,?,?,?,?,?,?,1,?,0.5,?)', (concept.lower(), category, cluster_id, learner_text, corrected_text, explanation, severity, STATUS_ACTIVE, session_id))
            conn.commit()
            row = conn.execute('SELECT * FROM learner_errors WHERE concept=? AND learner_text=? ORDER BY id DESC LIMIT 1', (concept.lower(), learner_text)).fetchone()
        return dict(row) if row else {}
    finally:
        conn.close()

def mark_error_improving(concept, learner_text=''):
    import datetime as _dt
    now = _dt.datetime.utcnow().isoformat()
    conn = get_connection()
    try:
        if learner_text:
            conn.execute('UPDATE learner_errors SET status=CASE WHEN status=? THEN ? WHEN status=? THEN ? WHEN status=? THEN ? ELSE status END,confidence=MIN(0.99,confidence+0.15),last_seen=? WHERE concept=? AND learner_text=?', (STATUS_ACTIVE,STATUS_IMPROVING,STATUS_IMPROVING,STATUS_STABLE,STATUS_STABLE,STATUS_RESOLVED,now,concept.lower(),learner_text))
        else:
            conn.execute('UPDATE learner_errors SET status=CASE WHEN status=? THEN ? WHEN status=? THEN ? WHEN status=? THEN ? ELSE status END,confidence=MIN(0.99,confidence+0.1),last_seen=? WHERE concept=? AND status!=?', (STATUS_ACTIVE,STATUS_IMPROVING,STATUS_IMPROVING,STATUS_STABLE,STATUS_STABLE,STATUS_RESOLVED,now,concept.lower(),STATUS_RESOLVED))
        conn.commit()
    finally:
        conn.close()

def get_active_errors(limit=10):
    conn = get_connection()
    try:
        rows = conn.execute('SELECT * FROM learner_errors WHERE status IN (?,?,?) ORDER BY frequency DESC,severity DESC,last_seen DESC LIMIT ?', (STATUS_ACTIVE,STATUS_IMPROVING,STATUS_STABLE,limit)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()

def get_errors_for_concept(concept):
    conn = get_connection()
    try:
        rows = conn.execute('SELECT * FROM learner_errors WHERE concept=? ORDER BY frequency DESC', (concept.lower(),)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()

def get_error_clusters():
    import json as _json
    conn = get_connection()
    try:
        rows = conn.execute('SELECT * FROM error_clusters ORDER BY frequency DESC').fetchall()
        result = []
        for r in rows:
            d = dict(r)
            try:
                d['related_concepts'] = _json.loads(d.get('related_concepts','[]'))
                d['examples'] = _json.loads(d.get('examples','[]'))
            except Exception:
                pass
            result.append(d)
        return result
    finally:
        conn.close()

def get_error_summary():
    conn = get_connection()
    try:
        total = conn.execute('SELECT COUNT(*) FROM learner_errors').fetchone()[0]
        active = conn.execute('SELECT COUNT(*) FROM learner_errors WHERE status=?', (STATUS_ACTIVE,)).fetchone()[0]
        improving = conn.execute('SELECT COUNT(*) FROM learner_errors WHERE status=?', (STATUS_IMPROVING,)).fetchone()[0]
        resolved = conn.execute('SELECT COUNT(*) FROM learner_errors WHERE status=?', (STATUS_RESOLVED,)).fetchone()[0]
        top = conn.execute('SELECT concept,SUM(frequency) as tf FROM learner_errors WHERE status!=? GROUP BY concept ORDER BY tf DESC LIMIT 5', (STATUS_RESOLVED,)).fetchall()
        return {'total_errors':total,'active':active,'improving':improving,'resolved':resolved,'top_error_concepts':[{'concept':r[0],'frequency':r[1]} for r in top]}
    finally:
        conn.close()

def detect_errors_in_text(user_text, concept=''):
    lt = user_text.lower().strip()
    found = []
    for cp in _CLUSTERS:
        for ex in cp['examples']:
            if ex.lower() in lt:
                found.append({'cluster_id':cp['cluster_id'],'pattern':cp['pattern'],'found_text':ex,'description':cp['description'],'concept':cp['concept'],'severity':cp['severity']})
                break
    return found

def record_strategy_outcome(concept, strategy, success):
    import datetime as _dt
    now = _dt.datetime.utcnow().isoformat()
    conn = get_connection()
    try:
        row = conn.execute('SELECT id,attempts,successes FROM teaching_strategy_stats WHERE concept=? AND strategy=?', (concept.lower(), strategy)).fetchone()
        if row:
            conn.execute('UPDATE teaching_strategy_stats SET attempts=?,successes=?,last_used=? WHERE id=?', (row[1]+1, row[2]+(1 if success else 0), now, row[0]))
        else:
            conn.execute('INSERT INTO teaching_strategy_stats (concept,strategy,attempts,successes,last_used) VALUES (?,?,1,?,?)', (concept.lower(), strategy, 1 if success else 0, now))
        conn.commit()
    finally:
        conn.close()

def get_best_strategy(concept):
    conn = get_connection()
    try:
        rows = conn.execute('SELECT strategy,attempts,successes FROM teaching_strategy_stats WHERE concept=? AND attempts>=2', (concept.lower(),)).fetchall()
        if not rows:
            return None
        best = max(rows, key=lambda r: r[2]/r[1] if r[1] else 0)
        return best[0]
    finally:
        conn.close()
