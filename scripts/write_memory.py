"""Writes memory/memory_manager.py. Run: python scripts/write_memory.py"""
import pathlib

part1 = '''\
# memory/memory_manager.py
# Local memory system. All storage is local SQLite. Nothing sent externally.
#
# MEMORY LAYERS:
#   SHORT-TERM  - current conversation context (in-process)
#   LONG-TERM   - important facts persisted to SQLite
#   KNOWLEDGE   - documents loaded via RAG (vector DB)

import logging
from datetime import datetime
from typing import Optional
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from data.database import save_memory, get_memories, delete_memory

logger = logging.getLogger(__name__)


class ShortTermMemory:
    """Holds current conversation context. Cleared on restart."""
    def __init__(self, max_turns=20):
        self.max_turns = max_turns
        self._messages = []

    def add(self, role, content):
        self._messages.append({
            "role": role, "content": content,
            "timestamp": datetime.utcnow().isoformat(),
        })
        if len(self._messages) > self.max_turns:
            self._messages = self._messages[-self.max_turns:]

    def get_messages(self):
        return [{"role": m["role"], "content": m["content"]} for m in self._messages]

    def clear(self):
        self._messages = []
        logger.info("Short-term memory cleared.")

    def __len__(self):
        return len(self._messages)


class LongTermMemory:
    """Persists important information to local SQLite."""
    TYPE_USER_PREFERENCE = "user_preference"
    TYPE_LEARNING_GOAL = "learning_goal"
    TYPE_VOCABULARY = "vocabulary_note"
    TYPE_GRAMMAR_NOTE = "grammar_note"
    TYPE_GENERAL = "general"

    def store(self, content, memory_type=None, source="", tags=None, auto_approve=False):
        if memory_type is None:
            memory_type = self.TYPE_GENERAL
        if not content or len(content.strip()) < 5:
            logger.warning("Skipped storing empty memory.")
            return -1
        memory_id = save_memory(
            memory_type=memory_type, content=content.strip(),
            source=source, tags=tags or [])
        logger.info("Stored memory id=%d type=%s", memory_id, memory_type)
        return memory_id

    def retrieve(self, memory_type=None, approved_only=False, limit=10):
        items = get_memories(memory_type=memory_type, approved_only=approved_only)
        return items[:limit]

    def delete(self, memory_id):
        result = delete_memory(memory_id)
        if result:
            logger.info("Deleted memory id=%d", memory_id)
        return result

    def retrieve_as_context(self, memory_type=None, approved_only=True, limit=5):
        items = self.retrieve(memory_type=memory_type, approved_only=approved_only, limit=limit)
        if not items:
            return ""
        lines = ["Relevant information from memory:"]
        for item in items:
            lines.append(f"- [{item[\"memory_type\"]}] {item[\"content\"]}")
        return "\n".join(lines)

'''
part2 = '''\

class MemoryEvaluator:
    """Rule-based evaluator for memory candidates."""
    FILLER_PHRASES = {
        "ok","okay","yes","no","thanks","thank you","hello","hi",
        "bye","goodbye","sure","got it","i see","understood",
        "great","good","nice","cool","wow","oh","hmm",
    }
    def should_store(self, content, existing_memories=None):
        content = content.strip()
        if len(content) < 10:
            return False, "Too short."
        normalized = content.lower().strip(".,!?")
        if normalized in self.FILLER_PHRASES:
            return False, "Filler phrase."
        if existing_memories:
            for mem in existing_memories:
                if content.lower() in mem.get("content","").lower():
                    return False, "Duplicate."
        positive_keywords = [
            "prefer","like","want","goal","level","cefr","study",
            "learn","practice","grammar","vocabulary","mistake","remember",
            "native","language","topic","interest","job","work",
        ]
        if any(kw in content.lower() for kw in positive_keywords):
            return True, "Contains learning-relevant information."
        if len(content) > 50:
            return True, "Substantial content."
        return False, "No strong signal for long-term relevance."


class MemoryManager:
    """Top-level memory interface used by the server."""
    def __init__(self):
        self.short_term = ShortTermMemory(max_turns=20)
        self.long_term = LongTermMemory()
        self.evaluator = MemoryEvaluator()

    def add_to_conversation(self, role, content):
        self.short_term.add(role, content)

    def get_conversation_context(self):
        return self.short_term.get_messages()

    def consider_for_long_term(self, content, memory_type=None, source="", tags=None):
        if memory_type is None:
            memory_type = LongTermMemory.TYPE_GENERAL
        existing = self.long_term.retrieve(approved_only=False, limit=50)
        should_store, reason = self.evaluator.should_store(content, existing)
        if should_store:
            memory_id = self.long_term.store(
                content=content, memory_type=memory_type,
                source=source, tags=tags or [], auto_approve=False)
            return {"stored": True, "memory_id": memory_id, "reason": reason,
                    "approved": False, "note": "Requires approval before use in strict mode."}
        return {"stored": False, "memory_id": None, "reason": reason}

    def get_relevant_context_for_prompt(self):
        return self.long_term.retrieve_as_context(approved_only=True, limit=5)

    def clear_conversation(self):
        self.short_term.clear()
'''

import pathlib
out = pathlib.Path("C:/Users/furka/Desktop/english-game/local-ai/memory/memory_manager.py")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(part1 + part2, encoding="utf-8")
print(f"Written {out} ({len(part1+part2)} bytes)")