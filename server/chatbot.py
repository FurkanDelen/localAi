# server/chatbot.py
# Chatbot session manager for the Local English AI.
# Manages multi-turn conversations with memory integration.
# All inference is local via Ollama.

import logging
import uuid
from typing import Optional

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server.ollama_client import OllamaClient
from server.prompts import build_chat_system_prompt
from memory.memory_manager import MemoryManager
from data.database import save_message, get_conversation
from config.settings import OLLAMA_MODEL

logger = logging.getLogger(__name__)

# Global in-memory session store (cleared on server restart)
# Sessions are also persisted to SQLite for history retrieval
_sessions: dict[str, "ChatSession"] = {}


class ChatSession:
    """
    Represents a single conversation session.
    Manages context window, memory injection, and persistence.
    """

    def __init__(self, session_id: str, system_prompt: str = None):
        self.session_id = session_id
        self.system_prompt = system_prompt or build_chat_system_prompt()
        self.memory_manager = MemoryManager()
        self.turn_count = 0

    def add_message(self, role: str, content: str) -> None:
        """Add a message to both in-memory and SQLite storage."""
        self.memory_manager.add_to_conversation(role, content)
        save_message(self.session_id, role, content)

    def get_messages_for_llm(self, rag_context: str = "") -> list[dict]:
        """
        Build the full message list to send to the LLM.
        Includes system prompt, long-term memory context, RAG context,
        and recent conversation history.
        """
        system = self.system_prompt

        # Inject approved long-term memories
        memory_context = self.memory_manager.get_relevant_context_for_prompt()
        if memory_context:
            system = system + "\n\n" + memory_context

        # Inject RAG context if provided
        if rag_context:
            system = system + "\n\n" + rag_context

        messages = [{"role": "system", "content": system}]
        messages.extend(self.memory_manager.get_conversation_context())
        return messages

    def increment_turn(self) -> None:
        self.turn_count += 1

    def consider_memory(self, content: str, source: str = "chat") -> dict:
        """Evaluate whether a message should be stored in long-term memory."""
        return self.memory_manager.consider_for_long_term(
            content=content, source=source)

    def clear(self) -> None:
        """Clear the conversation context."""
        self.memory_manager.clear_conversation()
        self.turn_count = 0


class ChatbotEngine:
    """
    High-level chatbot interface.
    Manages sessions and orchestrates LLM calls.
    """

    def __init__(self, ollama_client: OllamaClient = None):
        self.client = ollama_client or OllamaClient()

    def get_or_create_session(self, session_id: str = None) -> tuple[str, ChatSession]:
        """Get existing session or create a new one."""
        if session_id and session_id in _sessions:
            return session_id, _sessions[session_id]

        sid = session_id or str(uuid.uuid4())
        session = ChatSession(session_id=sid)

        # Load recent history from DB if session existed before
        if session_id:
            history = get_conversation(session_id, limit=20)
            for msg in history:
                session.memory_manager.short_term.add(msg["role"], msg["content"])

        _sessions[sid] = session
        logger.info("Chat session created/loaded: %s", sid)
        return sid, session

    def chat(
        self,
        user_message: str,
        session_id: str = None,
        temperature: float = 0.7,
        rag_context: str = "",
        consider_for_memory: bool = True,
    ) -> dict:
        """
        Send a user message and get an AI response.

        Returns dict with reply, session_id, model, and memory status.
        """
        sid, session = self.get_or_create_session(session_id)

        # Add user message to session
        session.add_message("user", user_message)

        # Build message list with all context
        messages = session.get_messages_for_llm(rag_context=rag_context)

        # Get response from local LLM
        try:
            reply = self.client.chat(messages=messages, temperature=temperature)
        except RuntimeError as e:
            logger.error("LLM call failed: %s", str(e))
            raise

        # Add assistant response to session
        session.add_message("assistant", reply)
        session.increment_turn()

        # Optionally evaluate user message for long-term memory
        memory_result = None
        if consider_for_memory and len(user_message) > 20:
            memory_result = session.consider_memory(user_message, source=f"session:{sid}")

        return {
            "reply": reply,
            "session_id": sid,
            "model": OLLAMA_MODEL,
            "turn": session.turn_count,
            "memory_evaluated": memory_result,
        }

    def clear_session(self, session_id: str) -> bool:
        """Clear a session's in-memory context."""
        if session_id in _sessions:
            _sessions[session_id].clear()
            return True
        return False

    def end_session(self, session_id: str) -> bool:
        """Remove session from in-memory store (history preserved in SQLite)."""
        if session_id in _sessions:
            del _sessions[session_id]
            logger.info("Session ended: %s", session_id)
            return True
        return False

    def list_active_sessions(self) -> list[str]:
        """List all currently active in-memory sessions."""
        return list(_sessions.keys())