"""Writes data/database.py with correct content. Run: python scripts/write_database.py"""
import pathlib

part1 = '''\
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
     "quality_score REAL DEFAULT NULL, approved INTEGER DEFAULT 0, "
     "source TEXT DEFAULT 'conversation', "
     "created_at TEXT NOT NULL DEFAULT (datetime('now')), "
     "notes TEXT DEFAULT '')"),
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
        conn.commit()
        logger.info("Database initialized at %s", DATABASE_PATH)
    except Exception as e:
        logger.error("Database init failed: %s", str(e))
        raise
    finally:
        conn.close()

'''
part2 = '''\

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
'''

import pathlib
out = pathlib.Path("C:/Users/furka/Desktop/english-game/local-ai/data/database.py")
out.write_text(part1 + part2, encoding="utf-8")
print(f"Written {out} ({len(part1+part2)} bytes)")