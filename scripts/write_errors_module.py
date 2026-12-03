# scripts/write_errors_module.py
import pathlib

PART1 = r"""# learning/errors.py
from __future__ import annotations
import re, json, logging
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
        conn.execute("""CREATE TABLE IF NOT EXISTS learner_errors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            concept TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'grammar',
            cluster_id TEXT DEFAULT NULL,
            learner_text TEXT NOT NULL,
            corrected_text TEXT NOT NULL DEFAULT '',
            explanation TEXT NOT NULL DEFAULT '',
            severity INTEGER NOT NULL DEFAULT 2,
            frequency INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'active',
            confidence REAL NOT NULL DEFAULT 0.5,
            first_seen TEXT NOT NULL DEFAULT (datetime('now')),
            last_seen TEXT NOT NULL DEFAULT (datetime('now')),
            resolved_at TEXT DEFAULT NULL,
            session_id TEXT DEFAULT '')""")
        conn.execute("""CREATE TABLE IF NOT EXISTS error_clusters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cluster_id TEXT NOT NULL UNIQUE,
            pattern TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            frequency INTEGER NOT NULL DEFAULT 0,
            severity INTEGER NOT NULL DEFAULT 2,
            status TEXT NOT NULL DEFAULT 'active',
            related_concepts TEXT NOT NULL DEFAULT '[]',
            examples TEXT NOT NULL DEFAULT '[]',
            first_seen TEXT NOT NULL DEFAULT (datetime('now')),
            last_seen TEXT NOT NULL DEFAULT (datetime('now')))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS teaching_strategy_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            concept TEXT NOT NULL,
            strategy TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            successes INTEGER NOT NULL DEFAULT 0,
            last_used TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(concept, strategy))""")
        conn.commit()
    finally:
        conn.close()

_ensure_tables()

_CLUSTERS = [
    {"cluster_id":"past_participle_confusion","pattern":"irregular_past_participle",
     "examples":["have went","have saw","have ate","have drank","have took"],
     "concept":"grammar.present_perfect","severity":SEVERITY_IMPORTANT,
     "description":"Uses simple past instead of past participle after have/has"},
    {"cluster_id":"copula_adjective_confusion","pattern":"stative_verb_progressive",
     "examples":["i am agree","i am understand","i am prefer","i am know"],
     "concept":"grammar.stative_verbs","severity":SEVERITY_IMPORTANT,
     "description":"Uses be+verb instead of simple present for stative verbs"},
    {"cluster_id":"preposition_confusion","pattern":"wrong_preposition_collocation",
     "examples":["interested on","good in mathematics","afraid from","depend of"],
     "concept":"grammar.prepositions","severity":SEVERITY_MINOR,
     "description":"Uses incorrect preposition in common collocations"},
    {"cluster_id":"article_confusion","pattern":"missing_or_wrong_article",
     "examples":["she is teacher","i saw movie","he is engineer"],
     "concept":"grammar.articles","severity":SEVERITY_IMPORTANT,
     "description":"Missing, extra, or wrong article usage"},
    {"cluster_id":"tense_confusion_pp_ps","pattern":"present_perfect_vs_past_simple",
     "examples":["have seen him yesterday","have went last week","have visited last year"],
     "concept":"grammar.present_perfect","severity":SEVERITY_IMPORTANT,
     "description":"Confuses present perfect and past simple"},
    {"cluster_id":"third_person_s","pattern":"missing_third_person_s",
     "examples":["she go to","he want to","it look like","she live in"],
     "concept":"grammar.present_simple","severity":SEVERITY_IMPORTANT,
     "description":"Missing -s/-es in third person singular"},
]
"""