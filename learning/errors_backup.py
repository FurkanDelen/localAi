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

CREATE_ERRORS_SQL = (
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
CREATE_CLUSTERS_SQL = (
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
CREATE_STRATEGY_SQL = (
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
        conn.execute(CREATE_ERRORS_SQL)
        conn.execute(CREATE_CLUSTERS_SQL)
        conn.execute(CREATE_STRATEGY_SQL)
        conn.commit()
    finally:
        conn.close()


_ensure_tables()