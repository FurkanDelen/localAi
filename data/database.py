# data/database.py
# Local SQLite database. All data stays on this machine. No cloud sync.

import sqlite3
import json
import logging
from pathlib import Path
from typing import Optional
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import DATABASE_PATH

logger = logging.getLogger(__name__)

_SCHEMA = [
    ("CREATE TABLE IF NOT EXISTS conversations ("
     "id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, "
     "role TEXT NOT NULL, content TEXT NOT NULL, "
     "created_at TEXT NOT NULL DEFAULT (datetime('now')), "
     "metadata TEXT DEFAULT '{}')"),
    ("CREATE TABLE IF NOT EXISTS readings ("
     "id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, "
     "level TEXT NOT NULL, topic TEXT NOT NULL, word_count INTEGER, "
     "text TEXT NOT NULL, vocabulary TEXT DEFAULT '[]', "
     "questions TEXT DEFAULT '[]', grammar_notes TEXT DEFAULT '', "
     "created_at TEXT NOT NULL DEFAULT (datetime('now')), "
     "feedback_score INTEGER DEFAULT NULL, feedback_notes TEXT DEFAULT '')"),
    ("CREATE TABLE IF NOT EXISTS vocabulary ("
     "id INTEGER PRIMARY KEY AUTOINCREMENT, word TEXT NOT NULL, "
     "base_form TEXT, definition TEXT, part_of_speech TEXT, level TEXT, "
     "example_sentence TEXT, context_sentence TEXT, "
     "source_reading_id INTEGER REFERENCES readings(id), "
     "created_at TEXT NOT NULL DEFAULT (datetime('now')), "
     "review_count INTEGER DEFAULT 0, last_reviewed TEXT DEFAULT NULL)"),
    ("CREATE TABLE IF NOT EXISTS quizzes ("
     "id INTEGER PRIMARY KEY AUTOINCREMENT, "
     "reading_id INTEGER REFERENCES readings(id), "
     "level TEXT NOT NULL, quiz_type TEXT NOT NULL, questions TEXT NOT NULL, "
     "created_at TEXT NOT NULL DEFAULT (datetime('now')), "
     "times_taken INTEGER DEFAULT 0)"),
    ("CREATE TABLE IF NOT EXISTS memory ("
     "id INTEGER PRIMARY KEY AUTOINCREMENT, memory_type TEXT NOT NULL, "
     "content TEXT NOT NULL, source TEXT DEFAULT '', "
     "confidence REAL DEFAULT 1.0, approved INTEGER DEFAULT 0, "
     "created_at TEXT NOT NULL DEFAULT (datetime('now')), "
     "last_accessed TEXT DEFAULT NULL, access_count INTEGER DEFAULT 0, "
     "tags TEXT DEFAULT '[]')"),
    ("CREATE TABLE IF NOT EXISTS preferences ("
     "id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL UNIQUE, "
     "value TEXT NOT NULL, "
     "updated_at TEXT NOT NULL DEFAULT (datetime('now')))"),
    ("CREATE TABLE IF NOT EXISTS training_examples ("
     "id INTEGER PRIMARY KEY AUTOINCREMENT, example_type TEXT NOT NULL, "
     "prompt TEXT NOT NULL, response TEXT NOT NULL, "
     "bad_response TEXT DEFAULT '', "
     "correction_notes TEXT DEFAULT '', "
     "quality_score REAL DEFAULT NULL, approved INTEGER DEFAULT 0, "
     "source TEXT DEFAULT 'conversation', "
     "cefr_level TEXT DEFAULT '', "
     "category TEXT DEFAULT '', "
     "language_area TEXT DEFAULT '', "
     "created_at TEXT NOT NULL DEFAULT (datetime('now')), "
     "notes TEXT DEFAULT '')"),
]

# ── Assessment results schema ─────────────────────────────────────────────────
_SCHEMA_ASSESSMENT = (
    "CREATE TABLE IF NOT EXISTS assessment_results ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "level TEXT NOT NULL, "
    "total_questions INTEGER NOT NULL DEFAULT 5, "
    "grammar_score INTEGER DEFAULT NULL, "   # correct grammar answers (0-3)
    "vocabulary_score INTEGER DEFAULT NULL, " # correct vocab answers (0-2)
    "total_score INTEGER DEFAULT NULL, "      # total correct (0-5)
    "score_pct REAL DEFAULT NULL, "           # 0.0-1.0
    "error_areas TEXT DEFAULT '[]', "         # JSON list of weak grammar/vocab areas
    "source TEXT DEFAULT 'teacher_assess', "
    "session_id TEXT DEFAULT '', "
    "created_at TEXT NOT NULL DEFAULT (datetime('now')))"
)

# ── Progress sessions schema ───────────────────────────────────────────────────
_SCHEMA_PROGRESS = (
    "CREATE TABLE IF NOT EXISTS progress_sessions ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "session_date TEXT NOT NULL DEFAULT (date('now')), "
    "readings_generated INTEGER DEFAULT 0, "
    "quizzes_taken INTEGER DEFAULT 0, "
    "assessments_taken INTEGER DEFAULT 0, "
    "avg_score_pct REAL DEFAULT NULL, "
    "level TEXT DEFAULT '', "
    "created_at TEXT NOT NULL DEFAULT (datetime('now')))"
)

# ── Learner profile schema ────────────────────────────────────────────────────
_SCHEMA_LEARNER = (
    "CREATE TABLE IF NOT EXISTS learner_profile ("
    "id INTEGER PRIMARY KEY CHECK (id = 1), "  # single-row table
    "current_level TEXT DEFAULT 'B1', "
    "target_level TEXT DEFAULT 'C1', "
    "native_language TEXT DEFAULT '', "
    "learning_goals TEXT DEFAULT '[]', "
    "weak_areas TEXT DEFAULT '[]', "
    "strong_areas TEXT DEFAULT '[]', "
    "preferred_topics TEXT DEFAULT '[]', "
    "study_style TEXT DEFAULT 'balanced', "
    "daily_goal_minutes INTEGER DEFAULT 30, "
    "total_sessions INTEGER DEFAULT 0, "
    "total_readings_generated INTEGER DEFAULT 0, "
    "total_quizzes_taken INTEGER DEFAULT 0, "
    "last_active TEXT DEFAULT NULL, "
    "created_at TEXT NOT NULL DEFAULT (datetime('now')), "
    "updated_at TEXT NOT NULL DEFAULT (datetime('now')))"
)

# Migrations applied at startup — silently skipped if column already exists
_MIGRATIONS = [
    "ALTER TABLE training_examples ADD COLUMN bad_response TEXT DEFAULT ''",
    "ALTER TABLE training_examples ADD COLUMN correction_notes TEXT DEFAULT ''",
    "ALTER TABLE training_examples ADD COLUMN cefr_level TEXT DEFAULT ''",
    "ALTER TABLE training_examples ADD COLUMN category TEXT DEFAULT ''",
    "ALTER TABLE training_examples ADD COLUMN language_area TEXT DEFAULT ''",
    # Milestone B
    "CREATE TABLE IF NOT EXISTS assessment_results (id INTEGER PRIMARY KEY AUTOINCREMENT, level TEXT NOT NULL, total_questions INTEGER NOT NULL DEFAULT 5, grammar_score INTEGER DEFAULT NULL, vocabulary_score INTEGER DEFAULT NULL, total_score INTEGER DEFAULT NULL, score_pct REAL DEFAULT NULL, error_areas TEXT DEFAULT '[]', source TEXT DEFAULT 'teacher_assess', session_id TEXT DEFAULT '', created_at TEXT NOT NULL DEFAULT (datetime('now')))",
    "CREATE TABLE IF NOT EXISTS progress_sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, session_date TEXT NOT NULL DEFAULT (date('now')), readings_generated INTEGER DEFAULT 0, quizzes_taken INTEGER DEFAULT 0, assessments_taken INTEGER DEFAULT 0, avg_score_pct REAL DEFAULT NULL, level TEXT DEFAULT '', created_at TEXT NOT NULL DEFAULT (datetime('now')))",
    "ALTER TABLE learner_profile ADD COLUMN total_assessments_taken INTEGER DEFAULT 0",
    # Milestone D
    "CREATE TABLE IF NOT EXISTS session_summaries (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, summary TEXT NOT NULL DEFAULT '', topics_covered TEXT DEFAULT '[]', vocabulary_learned TEXT DEFAULT '[]', errors_corrected TEXT DEFAULT '[]', level TEXT DEFAULT '', duration_minutes INTEGER DEFAULT 0, created_at TEXT NOT NULL DEFAULT (datetime('now')))",
    # Milestone E
    "CREATE TABLE IF NOT EXISTS personal_vocabulary (id INTEGER PRIMARY KEY AUTOINCREMENT, word TEXT NOT NULL, base_form TEXT DEFAULT '', definition TEXT DEFAULT '', part_of_speech TEXT DEFAULT '', context_sentence TEXT DEFAULT '', example_sentence TEXT DEFAULT '', source TEXT DEFAULT '', cefr_level TEXT DEFAULT '', difficulty TEXT DEFAULT '', known INTEGER DEFAULT 0, review_interval_days INTEGER DEFAULT 1, review_count INTEGER DEFAULT 0, next_review_date TEXT DEFAULT (date('now')), last_seen_date TEXT DEFAULT (date('now')), created_at TEXT NOT NULL DEFAULT (datetime('now')))",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_personal_vocab_word ON personal_vocabulary(word COLLATE NOCASE)",
]


def get_connection():
    db_path = Path(DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_database():
    conn = get_connection()
    try:
        for statement in _SCHEMA:
            conn.execute(statement)
        conn.execute(_SCHEMA_LEARNER)
        conn.execute(_SCHEMA_ASSESSMENT)
        conn.execute(_SCHEMA_PROGRESS)
        conn.commit()
        # Apply migrations — silently skip if column already exists
        for migration in _MIGRATIONS:
            try:
                conn.execute(migration)
                conn.commit()
            except Exception:
                pass  # Column already exists — skip
        # Ensure default learner profile row exists
        conn.execute(
            "INSERT OR IGNORE INTO learner_profile (id) VALUES (1)"
        )
        conn.commit()
        logger.info("Database initialized at %s", DATABASE_PATH)
    except Exception as e:
        logger.error("Database init failed: %s", str(e))
        raise
    finally:
        conn.close()


def save_message(session_id, role, content, metadata="{}"):
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO conversations (session_id,role,content,metadata) VALUES (?,?,?,?)",
            (session_id, role, content, metadata))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_conversation(session_id, limit=50):
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT role,content,created_at FROM conversations "
            "WHERE session_id=? ORDER BY id ASC LIMIT ?",
            (session_id, limit)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def list_sessions():
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT session_id, COUNT(*) as message_count, "
            "MIN(created_at) as started_at, MAX(created_at) as last_message_at "
            "FROM conversations GROUP BY session_id ORDER BY last_message_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def save_reading(reading):
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO readings "
            "(title,level,topic,word_count,text,vocabulary,questions,grammar_notes) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (reading.get("title",""), reading.get("level",""), reading.get("topic",""),
             reading.get("word_count",0), reading.get("text",""),
             json.dumps(reading.get("vocabulary",[]), ensure_ascii=False),
             json.dumps(reading.get("questions",[]), ensure_ascii=False),
             reading.get("grammar_notes","")))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_readings(level=None, limit=20):
    conn = get_connection()
    try:
        if level:
            rows = conn.execute(
                "SELECT id,title,level,topic,word_count,created_at FROM readings "
                "WHERE level=? ORDER BY created_at DESC LIMIT ?",
                (level.upper(), limit)).fetchall()
        else:
            rows = conn.execute(
                "SELECT id,title,level,topic,word_count,created_at FROM readings "
                "ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def save_vocabulary_items(items, level, reading_id=None):
    conn = get_connection()
    try:
        count = 0
        for item in items:
            conn.execute(
                "INSERT INTO vocabulary "
                "(word,base_form,definition,part_of_speech,level,"
                "example_sentence,context_sentence,source_reading_id) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (item.get("word",""), item.get("base_form",item.get("word","")),
                 item.get("definition",""), item.get("part_of_speech",""), level,
                 item.get("example_sentence",""), item.get("context_sentence",""),
                 reading_id))
            count += 1
        conn.commit()
        return count
    finally:
        conn.close()


def save_memory(memory_type, content, source="", tags=None):
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO memory (memory_type,content,source,tags) VALUES (?,?,?,?)",
            (memory_type, content, source, json.dumps(tags or [])))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_memories(memory_type=None, approved_only=False):
    conn = get_connection()
    try:
        query = "SELECT * FROM memory WHERE 1=1"
        params = []
        if memory_type:
            query += " AND memory_type=?"
            params.append(memory_type)
        if approved_only:
            query += " AND approved=1"
        query += " ORDER BY created_at DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def delete_memory(memory_id):
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM memory WHERE id=?", (memory_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def set_preference(key, value):
    conn = get_connection()
    try:
        now_sql = "datetime('now')"
        conn.execute(
            "INSERT INTO preferences (key,value,updated_at) VALUES (?,?," + now_sql + ") "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at",
            (key, value))
        conn.commit()
    finally:
        conn.close()


def get_preference(key, default=""):
    conn = get_connection()
    try:
        row = conn.execute("SELECT value FROM preferences WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default
    finally:
        conn.close()


def get_all_preferences():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT key, value FROM preferences").fetchall()
        return {r["key"]: r["value"] for r in rows}
    finally:
        conn.close()


# ── Training examples ─────────────────────────────────────────────────────────

def save_training_example(
    example_type: str,
    prompt: str,
    response: str,
    bad_response: str = "",
    correction_notes: str = "",
    quality_score: float = None,
    source: str = "conversation",
    cefr_level: str = "",
    category: str = "",
    language_area: str = "",
    notes: str = "",
) -> int:
    """Save a training example. Returns the new row id."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO training_examples "
            "(example_type, prompt, response, bad_response, correction_notes, "
            "quality_score, source, cefr_level, category, language_area, notes) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (example_type, prompt, response, bad_response, correction_notes,
             quality_score, source, cefr_level.upper() if cefr_level else "",
             category, language_area, notes))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_training_examples(
    approved_only: bool = False,
    example_type: str = None,
    cefr_level: str = None,
    category: str = None,
    language_area: str = None,
    min_quality: float = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict]:
    """Retrieve training examples with optional filters."""
    conn = get_connection()
    try:
        query = "SELECT * FROM training_examples WHERE 1=1"
        params = []
        if approved_only:
            query += " AND approved=1"
        if example_type:
            query += " AND example_type=?"
            params.append(example_type)
        if cefr_level:
            query += " AND cefr_level=?"
            params.append(cefr_level.upper())
        if category:
            query += " AND category=?"
            params.append(category)
        if language_area:
            query += " AND language_area=?"
            params.append(language_area)
        if min_quality is not None:
            query += " AND quality_score>=?"
            params.append(min_quality)
        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def approve_training_example(example_id: int, quality_score: float = None) -> bool:
    """Approve a training example for use in fine-tuning."""
    conn = get_connection()
    try:
        if quality_score is not None:
            cur = conn.execute(
                "UPDATE training_examples SET approved=1, quality_score=? WHERE id=?",
                (quality_score, example_id))
        else:
            cur = conn.execute(
                "UPDATE training_examples SET approved=1 WHERE id=?", (example_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def delete_training_example(example_id: int) -> bool:
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM training_examples WHERE id=?", (example_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def get_training_stats() -> dict:
    """Return summary statistics for the training dataset."""
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) FROM training_examples").fetchone()[0]
        approved = conn.execute(
            "SELECT COUNT(*) FROM training_examples WHERE approved=1").fetchone()[0]
        by_type = conn.execute(
            "SELECT example_type, COUNT(*) as cnt FROM training_examples "
            "GROUP BY example_type ORDER BY cnt DESC").fetchall()
        by_level = conn.execute(
            "SELECT cefr_level, COUNT(*) as cnt FROM training_examples "
            "WHERE cefr_level!='' GROUP BY cefr_level ORDER BY cefr_level").fetchall()
        avg_q = conn.execute(
            "SELECT AVG(quality_score) FROM training_examples "
            "WHERE quality_score IS NOT NULL").fetchone()[0]
        return {
            "total": total,
            "approved": approved,
            "pending": total - approved,
            "avg_quality_score": round(avg_q, 2) if avg_q else None,
            "by_type": {r["example_type"]: r["cnt"] for r in by_type},
            "by_cefr_level": {r["cefr_level"]: r["cnt"] for r in by_level},
        }
    finally:
        conn.close()


# ── Learner profile ───────────────────────────────────────────────────────────

def get_learner_profile() -> dict:
    """Return the single learner profile row."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM learner_profile WHERE id=1").fetchone()
        if not row:
            return {}
        profile = dict(row)
        # Deserialize JSON fields
        for field in ("learning_goals", "weak_areas", "strong_areas", "preferred_topics"):
            try:
                profile[field] = json.loads(profile[field])
            except Exception:
                profile[field] = []
        return profile
    finally:
        conn.close()


def update_learner_profile(**kwargs) -> dict:
    """
    Update learner profile fields. Only provided fields are updated.
    JSON list fields (learning_goals, weak_areas, etc.) should be passed as Python lists.
    Returns the updated profile.
    """
    if not kwargs:
        return get_learner_profile()
    json_fields = {"learning_goals", "weak_areas", "strong_areas", "preferred_topics"}
    conn = get_connection()
    try:
        set_clauses = []
        params = []
        for key, value in kwargs.items():
            if key in json_fields and isinstance(value, list):
                value = json.dumps(value)
            set_clauses.append(f"{key}=?")
            params.append(value)
        set_clauses.append("updated_at=datetime('now')")
        params.append(1)
        conn.execute(
            f"UPDATE learner_profile SET {', '.join(set_clauses)} WHERE id=?",
            params
        )
        conn.commit()
        return get_learner_profile()
    finally:
        conn.close()


def increment_profile_stat(field: str, amount: int = 1) -> None:
    """Increment a numeric stat field (total_sessions, total_readings_generated, etc.)"""
    allowed = {"total_sessions", "total_readings_generated", "total_quizzes_taken"}
    if field not in allowed:
        return
    conn = get_connection()
    try:
        conn.execute(
            f"UPDATE learner_profile SET {field}={field}+?, "
            f"last_active=datetime('now'), updated_at=datetime('now') WHERE id=1",
            (amount,)
        )
        conn.commit()
    finally:
        conn.close()


# ── Assessment results ────────────────────────────────────────────────────────

def save_assessment_result(
    level: str,
    grammar_score: int = None,
    vocabulary_score: int = None,
    total_score: int = None,
    error_areas: list = None,
    source: str = "teacher_assess",
    session_id: str = "",
) -> int:
    """Save a completed assessment result. Returns new row id."""
    score_pct = round(total_score / 5.0, 2) if total_score is not None else None
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO assessment_results "
            "(level, grammar_score, vocabulary_score, total_score, score_pct, "
            "error_areas, source, session_id) VALUES (?,?,?,?,?,?,?,?)",
            (level.upper(), grammar_score, vocabulary_score, total_score, score_pct,
             json.dumps(error_areas or []), source, session_id))
        conn.commit()
        result_id = cur.lastrowid
        _upsert_progress_session(conn, level, score_pct, assessments_delta=1)
        conn.commit()
        return result_id
    finally:
        conn.close()


def _upsert_progress_session(
    conn, level: str, score_pct: float = None,
    readings_delta: int = 0, quizzes_delta: int = 0, assessments_delta: int = 0
):
    """Upsert today's progress session row (called within an open connection)."""
    row = conn.execute(
        "SELECT id, assessments_taken, avg_score_pct FROM progress_sessions "
        "WHERE session_date=date('now') ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if row:
        new_avg = row["avg_score_pct"]
        if score_pct is not None:
            taken = (row["assessments_taken"] or 0) + assessments_delta
            if taken > 0 and row["avg_score_pct"] is not None:
                new_avg = round(
                    (row["avg_score_pct"] * (row["assessments_taken"] or 0) + score_pct)
                    / taken, 3)
            else:
                new_avg = score_pct
        conn.execute(
            "UPDATE progress_sessions SET "
            "readings_generated=readings_generated+?, "
            "quizzes_taken=quizzes_taken+?, "
            "assessments_taken=assessments_taken+?, "
            "avg_score_pct=?, level=? WHERE id=?",
            (readings_delta, quizzes_delta, assessments_delta, new_avg, level, row["id"]))
    else:
        conn.execute(
            "INSERT INTO progress_sessions "
            "(session_date,readings_generated,quizzes_taken,assessments_taken,avg_score_pct,level) "
            "VALUES (date('now'),?,?,?,?,?)",
            (readings_delta, quizzes_delta, assessments_delta, score_pct, level))


def get_assessment_history(limit: int = 20) -> list[dict]:
    """Return recent assessment results, newest first."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM assessment_results ORDER BY created_at DESC LIMIT ?",
            (limit,)).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            try:
                d["error_areas"] = json.loads(d["error_areas"])
            except Exception:
                d["error_areas"] = []
            result.append(d)
        return result
    finally:
        conn.close()


def get_progress_stats() -> dict:
    """Return unified learning progress statistics."""
    conn = get_connection()
    try:
        total_assessments = conn.execute(
            "SELECT COUNT(*) FROM assessment_results").fetchone()[0]
        avg_score = conn.execute(
            "SELECT AVG(score_pct) FROM assessment_results WHERE score_pct IS NOT NULL"
        ).fetchone()[0]
        last5 = conn.execute(
            "SELECT score_pct, level, created_at FROM assessment_results "
            "ORDER BY created_at DESC LIMIT 5").fetchall()
        last5_list = [{"score_pct": r["score_pct"], "level": r["level"],
                       "created_at": r["created_at"]} for r in last5]
        trend = "not_enough_data"
        if len(last5_list) >= 3:
            scores = [r["score_pct"] for r in last5_list if r["score_pct"] is not None]
            if len(scores) >= 3:
                mid = len(scores) // 2
                recent = sum(scores[:mid]) / mid if mid else 0
                older = sum(scores[mid:]) / (len(scores) - mid) if (len(scores) - mid) > 0 else 0
                if recent > older + 0.05:
                    trend = "improving"
                elif recent < older - 0.05:
                    trend = "declining"
                else:
                    trend = "stable"
        error_rows = conn.execute(
            "SELECT error_areas FROM assessment_results ORDER BY created_at DESC LIMIT 10"
        ).fetchall()
        area_counts: dict[str, int] = {}
        for row in error_rows:
            try:
                for a in json.loads(row["error_areas"]):
                    area_counts[a] = area_counts.get(a, 0) + 1
            except Exception:
                pass
        top_errors = sorted(area_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        sessions = conn.execute(
            "SELECT * FROM progress_sessions ORDER BY session_date DESC LIMIT 7"
        ).fetchall()
        profile = conn.execute(
            "SELECT current_level, total_readings_generated, total_quizzes_taken, "
            "total_sessions FROM learner_profile WHERE id=1"
        ).fetchone()
        return {
            "total_assessments": total_assessments,
            "avg_score_pct": round(avg_score, 3) if avg_score else None,
            "trend": trend,
            "last_5_assessments": last5_list,
            "top_error_areas": [{"area": a, "count": c} for a, c in top_errors],
            "recent_sessions": [dict(s) for s in sessions],
            "total_readings_generated": profile["total_readings_generated"] if profile else 0,
            "total_quizzes_taken": profile["total_quizzes_taken"] if profile else 0,
            "total_sessions": profile["total_sessions"] if profile else 0,
            "current_level": profile["current_level"] if profile else "B1",
        }
    finally:
        conn.close()


def detect_weak_areas_from_assessments(min_occurrences: int = 2) -> list[str]:
    """Analyse recent assessment error_areas and return frequently occurring ones."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT error_areas FROM assessment_results ORDER BY created_at DESC LIMIT 10"
        ).fetchall()
        counts: dict[str, int] = {}
        for row in rows:
            try:
                seen: set[str] = set()
                for a in json.loads(row["error_areas"]):
                    if a and a not in seen:
                        counts[a] = counts.get(a, 0) + 1
                        seen.add(a)
            except Exception:
                pass
        return [area for area, cnt in counts.items() if cnt >= min_occurrences]
    finally:
        conn.close()


# ── Session summaries ─────────────────────────────────────────────────────────

# ── Personal vocabulary list + spaced repetition ──────────────────────────────

# SM-2-inspired intervals (days): [1, 3, 7, 14, 30, 60]
_REVIEW_INTERVALS = [1, 3, 7, 14, 30, 60]


def _next_interval(review_count: int, known: bool) -> int:
    if not known:
        return 1
    idx = min(review_count, len(_REVIEW_INTERVALS) - 1)
    return _REVIEW_INTERVALS[idx]


def add_vocabulary_item(
    word: str,
    base_form: str = "",
    definition: str = "",
    part_of_speech: str = "",
    context_sentence: str = "",
    example_sentence: str = "",
    source: str = "",
    cefr_level: str = "",
    difficulty: str = "",
) -> dict:
    """Add a word to personal vocabulary. Ignores duplicate words (case-insensitive)."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT OR IGNORE INTO personal_vocabulary "
            "(word, base_form, definition, part_of_speech, context_sentence, "
            "example_sentence, source, cefr_level, difficulty) VALUES (?,?,?,?,?,?,?,?,?)",
            (word.strip(), base_form, definition, part_of_speech,
             context_sentence, example_sentence, source, cefr_level.upper(), difficulty))
        conn.commit()
        inserted = cur.rowcount > 0
        row = conn.execute(
            "SELECT * FROM personal_vocabulary WHERE word=? COLLATE NOCASE",
            (word.strip(),)).fetchone()
        return {"inserted": inserted, "item": dict(row) if row else None}
    finally:
        conn.close()


def get_vocabulary_list(
    known: Optional[bool] = None,
    cefr_level: str = "",
    limit: int = 100,
    offset: int = 0,
) -> list[dict]:
    """Return personal vocabulary list with optional filters."""
    conn = get_connection()
    try:
        conditions = []
        params: list = []
        if known is not None:
            conditions.append("known=?")
            params.append(1 if known else 0)
        if cefr_level:
            conditions.append("cefr_level=?")
            params.append(cefr_level.upper())
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        params += [limit, offset]
        rows = conn.execute(
            f"SELECT * FROM personal_vocabulary {where} "
            "ORDER BY created_at DESC LIMIT ? OFFSET ?", params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def mark_vocabulary_known(word_id: int, known: bool = True) -> dict:
    """Mark a vocabulary item as known/unknown and update spaced repetition schedule."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT review_count, known FROM personal_vocabulary WHERE id=?",
            (word_id,)).fetchone()
        if not row:
            return {"success": False, "error": f"Word id {word_id} not found"}
        new_count = (row["review_count"] + 1) if known else 0
        interval = _next_interval(new_count, known)
        conn.execute(
            "UPDATE personal_vocabulary SET known=?, review_count=?, "
            "review_interval_days=?, "
            "next_review_date=date('now', ? || ' days'), "
            "last_seen_date=date('now') WHERE id=?",
            (1 if known else 0, new_count, interval, f"+{interval}", word_id))
        conn.commit()
        updated = dict(conn.execute(
            "SELECT * FROM personal_vocabulary WHERE id=?", (word_id,)).fetchone())
        return {"success": True, "item": updated, "next_review_in_days": interval}
    finally:
        conn.close()


def get_vocabulary_due_for_review(limit: int = 20) -> list[dict]:
    """Return vocabulary items due for review today or overdue."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM personal_vocabulary "
            "WHERE known=0 OR next_review_date <= date('now') "
            "ORDER BY next_review_date ASC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def mark_vocabulary_seen(word_id: int) -> dict:
    """Mark a word as seen (viewed) without changing known status. Updates last_seen_date."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE personal_vocabulary SET last_seen_date=date('now') WHERE id=?",
            (word_id,))
        conn.commit()
        if cur.rowcount == 0:
            return {"success": False, "error": f"Word id {word_id} not found"}
        return {"success": True, "word_id": word_id}
    finally:
        conn.close()


def delete_vocabulary_item(word_id: int) -> dict:
    """Remove a word from personal vocabulary list."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "DELETE FROM personal_vocabulary WHERE id=?", (word_id,))
        conn.commit()
        return {"success": cur.rowcount > 0, "word_id": word_id}
    finally:
        conn.close()


def get_vocabulary_stats() -> dict:
    """Return summary statistics for personal vocabulary."""
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) FROM personal_vocabulary").fetchone()[0]
        known = conn.execute(
            "SELECT COUNT(*) FROM personal_vocabulary WHERE known=1").fetchone()[0]
        due = conn.execute(
            "SELECT COUNT(*) FROM personal_vocabulary "
            "WHERE known=0 OR next_review_date <= date('now')").fetchone()[0]
        by_level = {}
        for row in conn.execute(
            "SELECT cefr_level, COUNT(*) as cnt FROM personal_vocabulary "
            "WHERE cefr_level != '' GROUP BY cefr_level").fetchall():
            by_level[row["cefr_level"]] = row["cnt"]
        return {
            "total": total, "known": known, "unknown": total - known,
            "due_for_review": due, "by_level": by_level,
        }
    finally:
        conn.close()


def save_session_summary(
    session_id: str,
    summary: str,
    topics_covered: list = None,
    vocabulary_learned: list = None,
    errors_corrected: list = None,
    level: str = "",
    duration_minutes: int = 0,
) -> int:
    """Save an end-of-session summary. Returns new row id."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO session_summaries "
            "(session_id, summary, topics_covered, vocabulary_learned, "
            "errors_corrected, level, duration_minutes) VALUES (?,?,?,?,?,?,?)",
            (session_id, summary,
             json.dumps(topics_covered or []),
             json.dumps(vocabulary_learned or []),
             json.dumps(errors_corrected or []),
             level, duration_minutes))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_session_summary(session_id: str) -> Optional[dict]:
    """Return the most recent summary for a session_id."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM session_summaries WHERE session_id=? "
            "ORDER BY created_at DESC LIMIT 1", (session_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        for field in ("topics_covered", "vocabulary_learned", "errors_corrected"):
            try:
                d[field] = json.loads(d[field])
            except Exception:
                d[field] = []
        return d
    finally:
        conn.close()


def get_recent_session_summaries(limit: int = 3) -> list[dict]:
    """Return the N most recent session summaries across all sessions."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM session_summaries ORDER BY created_at DESC LIMIT ?",
            (limit,)).fetchall()
        result = []
        for row in rows:
            d = dict(row)
            for field in ("topics_covered", "vocabulary_learned", "errors_corrected"):
                try:
                    d[field] = json.loads(d[field])
                except Exception:
                    d[field] = []
            result.append(d)
        return result
    finally:
        conn.close()


def update_weak_areas_from_progress() -> list[str]:
    """Detect weak areas from assessments and merge into profile. Never removes existing."""
    detected = detect_weak_areas_from_assessments(min_occurrences=2)
    if not detected:
        return get_learner_profile().get("weak_areas", [])
    profile = get_learner_profile()
    existing = profile.get("weak_areas", [])
    existing_lower = {w.lower() for w in existing}
    new_areas = [a for a in detected if a.lower() not in existing_lower]
    if new_areas:
        updated = existing + new_areas
        update_learner_profile(weak_areas=updated)
        logger.info("Auto-detected weak areas added: %s", new_areas)
        return updated
    return existing


def export_training_jsonl(
    approved_only: bool = True,
    min_quality: float = None,
    fmt: str = "chat",
) -> list[dict]:
    """
    Export training examples in JSONL-ready format for fine-tuning.
    fmt='chat'   -> {"messages": [...]}  (Qwen/OpenAI chat format)
    fmt='alpaca' -> {"instruction":..., "input":"", "output":...}
    fmt='raw'    -> raw database rows
    """
    examples = get_training_examples(
        approved_only=approved_only,
        min_quality=min_quality,
        limit=10000,
    )
    if fmt == "raw":
        return examples
    result = []
    for ex in examples:
        if fmt == "chat":
            entry = {
                "messages": [
                    {"role": "system",
                     "content": "You are a helpful English teacher."},
                    {"role": "user", "content": ex["prompt"]},
                    {"role": "assistant", "content": ex["response"]},
                ],
                "metadata": {
                    "id": ex["id"],
                    "example_type": ex["example_type"],
                    "cefr_level": ex["cefr_level"],
                    "category": ex["category"],
                    "quality_score": ex["quality_score"],
                    "source": ex["source"],
                }
            }
        else:  # alpaca
            entry = {
                "instruction": ex["prompt"],
                "input": "",
                "output": ex["response"],
                "metadata": {
                    "id": ex["id"],
                    "example_type": ex["example_type"],
                    "cefr_level": ex["cefr_level"],
                }
            }
        result.append(entry)
    return result
