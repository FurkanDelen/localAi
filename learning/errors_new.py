# learning/errors.py — Persistent Error Intelligence System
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

def _ensure_tables():
    conn = get_connection()
    try:
        conn.execute(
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
        conn.execute(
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
        conn.execute(
            "CREATE TABLE IF NOT EXISTS teaching_strategy_stats ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "concept TEXT NOT NULL,"
            "strategy TEXT NOT NULL,"
            "attempts INTEGER NOT NULL DEFAULT 0,"
            "successes INTEGER NOT NULL DEFAULT 0,"
            "last_used TEXT NOT NULL DEFAULT (datetime('now')),"
            "UNIQUE(concept, strategy))"
        )
        conn.commit()
    finally:
        conn.close()

_ensure_tables()

_CLUSTERS = [
    {"cluster_id":"past_participle_confusion","pattern":"have+wrong_form",
     "description":"Irregular past participle error",
     "examples":["have went","have saw","have ate","have drank","have came","have ran"],
     "concept":"present_perfect","severity":SEVERITY_IMPORTANT},
    {"cluster_id":"copula_adj_pattern","pattern":"am/is/are+verb",
     "description":"Adjective-verb confusion",
     "examples":["i am agree","i am understand","i am prefer","i am know"],
     "concept":"verb_form","severity":SEVERITY_IMPORTANT},
    {"cluster_id":"preposition_error","pattern":"wrong_preposition",
     "description":"Preposition/collocation confusion",
     "examples":["interested on","afraid from","married with","depend of"],
     "concept":"prepositions","severity":SEVERITY_IMPORTANT},
    {"cluster_id":"article_omission","pattern":"missing_article",
     "description":"Missing article before noun",
     "examples":["i went to hospital","she is teacher","he has car","at end of"],
     "concept":"articles","severity":SEVERITY_IMPORTANT},
    {"cluster_id":"tense_confusion","pattern":"past_simple_vs_present_perfect",
     "description":"Tense confusion",
     "examples":["i have went yesterday","i have seen him last year","i have finished it in 2020"],
     "concept":"tenses","severity":SEVERITY_IMPORTANT},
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
                "INSERT INTO error_clusters (cluster_id,pattern,description,frequency,severity,related_concepts,examples) "
                "VALUES (?,?,?,1,?,?,?)",
                (cluster_id, cp["pattern"], cp["description"], cp["severity"],
                 json.dumps([cp["concept"]]), json.dumps(cp["examples"][:3])))
        conn.commit()
    finally:
        conn.close()