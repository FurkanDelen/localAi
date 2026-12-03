# server/orchestrator.py
# Central AI Brain — routes every user message through a unified pipeline.
#
# Pipeline:
#   message → intent → context planner → memory → profile → RAG
#           → tool check → system prompt → LLM → evaluator
#           → memory/training update → response

from __future__ import annotations
from server.session_state import get_state, is_follow_up, extract_topic_from_message
import logging, time, uuid
from typing import Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class OrchestratorRequest:
    message: str
    session_id: Optional[str] = None
    history: list = field(default_factory=list)
    profile: Optional[dict] = None
    use_rag: bool = True
    use_memory: bool = True
    stream: bool = False
    temperature: float = 0.7
    max_tokens: int = 350


@dataclass
class OrchestratorResult:
    reply: str
    intent: str
    session_id: str
    rag_used: bool = False
    memory_used: bool = False
    tool_used: Optional[str] = None
    rag_sources: list = field(default_factory=list)
    tokens_estimated: int = 0
    latency_ms: int = 0
    profile_level: Optional[str] = None
    quality_score: Optional[float] = None


class ToolRouter:
    """Routes current_info intent to a stub. Extensible for web_search later."""
    TOOL_INTENTS = {"current_info"}

    def route(self, intent: str, message: str):
        if intent not in self.TOOL_INTENTS:
            return None, None
        return "no_live_data", (
            "I don't have access to real-time data (live prices, weather, news). "
            "Please check a search engine or relevant website for current information."
        )


class ResponseEvaluator:
    """Lightweight quality scorer — only runs on teacher intents."""
    TEACHER_INTENTS = {"grammar", "vocabulary", "correction", "reading", "quiz", "english"}
    HALLUCINATION = ["i'm chatgpt", "i'm openai", "i'm google", "as an ai language model"]

    def evaluate(self, intent: str, reply: str) -> Optional[float]:
        if intent not in self.TEACHER_INTENTS:
            return None
        score = 1.0
        if len(reply.strip()) < 40:
            score -= 0.3
        for sig in self.HALLUCINATION:
            if sig in reply.lower():
                score -= 0.4
                break
class ContextBudget:
    """Decides history/memory/RAG token allocation per intent."""
    BUDGETS = {
        "self_intro":        {"history": 0,   "memory": 0,   "rag": 0},
        "greeting":          {"history": 200, "memory": 0,   "rag": 0},
        "casual":            {"history": 300, "memory": 0,   "rag": 0},
        "current_info":      {"history": 200, "memory": 0,   "rag": 0},
        "general_question":  {"history": 400, "memory": 200, "rag": 0},
        "creative":          {"history": 400, "memory": 0,   "rag": 0},
        "coding":            {"history": 400, "memory": 0,   "rag": 0},
        "calculation":       {"history": 200, "memory": 0,   "rag": 0},
        "grammar":           {"history": 400, "memory": 300, "rag": 600},
        "vocabulary":        {"history": 300, "memory": 200, "rag": 500},
        "correction":        {"history": 400, "memory": 300, "rag": 400},
        "reading":           {"history": 200, "memory": 200, "rag": 500},
        "quiz":              {"history": 200, "memory": 200, "rag": 400},
        "english":           {"history": 400, "memory": 300, "rag": 500},
        "speaking_practice": {"history": 600, "memory": 200, "rag": 200},
    }
    DEFAULT = {"history": 400, "memory": 200, "rag": 300}

    def get(self, intent: str) -> dict:
        return self.BUDGETS.get(intent, self.DEFAULT)

    def history_turns(self, intent: str) -> int:
        return max(0, self.get(intent)["history"] // 50)
class AIOrchestrator:
    """Central pipeline: intent → context → RAG → memory → LLM → evaluate."""

    INTENT_TOKENS = {
        "self_intro": 200, "greeting": 80, "casual": 120,
        "current_info": 150, "general_question": 300,
        "creative": 400, "coding": 400, "calculation": 100,
        "grammar": 350, "vocabulary": 250, "correction": 300,
        "reading": 700, "quiz": 500, "english": 350,
        "speaking_practice": 200, "progress": 200,
    }
    LANG_AREA = {
        "grammar": "grammar", "vocabulary": "vocabulary",
        "correction": "grammar", "reading": "reading", "quiz": "grammar",
    }

    def __init__(self, ollama_client, rag_pipeline=None, memory_manager=None):
        self.ollama = ollama_client
        self.rag = rag_pipeline
        self.memory = memory_manager
        self.tool_router = ToolRouter()
        self.evaluator = ResponseEvaluator()
        self.budget = ContextBudget()

    def _load_session_history(self, session_id: str, max_turns: int = 10) -> list:
        try:
            from data.database import get_db_connection
            conn = get_db_connection()
            rows = conn.execute(
                "SELECT role, content FROM messages WHERE conversation_id = "
                "(SELECT id FROM conversations WHERE session_id=? LIMIT 1) "
                "ORDER BY created_at DESC LIMIT ?",
                (session_id, max_turns * 2)
            ).fetchall()
            conn.close()
            return [{"role": r[0], "content": r[1]} for r in reversed(rows)]
        except Exception as e:
            logger.warning("load_history error: %s", e)
            return []

    def _save_turn(self, session_id: str, role: str, content: str):
        try:
            from data.database import get_db_connection
            conn = get_db_connection()
            conn.execute(
                "INSERT OR IGNORE INTO conversations (session_id, title) VALUES (?,?)",
                (session_id, "AI Chat"))
            conn.execute(
                "INSERT INTO messages (conversation_id, role, content) "
                "SELECT id,?,? FROM conversations WHERE session_id=? LIMIT 1",
                (role, content, session_id))
            conn.commit()
            conn.close()
        except Exception as e:
            logger.warning("save_turn error: %s", e)

    def _get_learning_context(self, intent: str) -> str:
        if intent not in ("study_plan", "learning_recommendation", "progress",
                          "english", "grammar", "vocabulary", "correction",
                          "reading", "quiz", "speaking_practice",
                          "general_question", "casual"):
            return ""
        # For casual/general, only inject if there are real weak concepts
        if intent in ("casual", "general_question"):
            try:
                from learning.mastery import get_weak_concepts
                weak = get_weak_concepts(limit=1)
                if not weak:
                    return ""
            except Exception:
                return ""
        try:
            from learning.mastery import get_weak_concepts
            from learning.planner import generate_study_plan, next_best_exercise
            weak = get_weak_concepts(limit=3)
            plan = generate_study_plan(max_items=4)
            nxt  = next_best_exercise()
            lines = ["[Learning Engine Data]"]
            if weak:
                lines.append("Weak: " + ", ".join(
                    f"{w['concept']} {int(w['mastery']*100)}%" for w in weak))
            if nxt.get("concept"):
                lines.append(f"Next: {nxt['concept']} ({nxt['reason']})")
            if plan.get("tasks"):
                lines.append("Study plan:")
                for i, t in enumerate(plan["tasks"][:4], 1):
                    lines.append(
                        f"  {i}. {t['concept']} - {t['exercise']} "
                        f"({t['duration_min']}min, {int(t['mastery']*100)}%)")
            return "\n".join(lines)
        except Exception as e:
            logger.warning("learning_context error: %s", e)
            return ""

    def _intent_with_context(self, message: str, history: list) -> str:
        from server.intent import detect_intent
        STUDY_PLAN_PHRASES = [
            'bugun ne calisayim', 'buguen ne calisayim',
            'ne calisayim', 'ne calismaliyim',
            'bugun ne yapayim', 'buguen ne yapayim',
            'ne yapayim', 'ne yapmaliyim',
            'calisma plani',
            'study plan', 'what should i study', 'what to study',
            'ne ogreneyim', 'ne ogrenmeliyim', 'hangi konuyu',
            'bana plan yap', 'bana calisma', 'recommend',
        ]
        import unicodedata
        def norm(s):
            s = s.lower()
            replacements = [('u0131','i'),('u00fc','u'),('u00f6','o'),('u015f','s'),('u011f','g'),('u00e7','c'),('u0130','i'),('u00dc','u'),('u00d6','o'),('u015e','s'),('u011e','g'),('u00c7','c')]
            nfkd = unicodedata.normalize('NFKD', s)
            return ''.join(c for c in nfkd if not unicodedata.combining(c))
        msg_norm = norm(message)
        for phrase in STUDY_PLAN_PHRASES:
            if phrase in msg_norm:
                return 'study_plan'
        SHORT = {
            "anlat","devam","evet","hayir","tamam","peki","neden","nasil",
            "ornek ver","örnek ver","test et","test et beni","bir tane daha",
            "daha zor","daha kolay","continue","yes","no","ok","go on","next",
            "more","explain","ilkinden baslayalim","baslayalim","ilkinden",
            "ikinciden","devam edelim","anladim","anladım","peki ya","ne demek",
            "bir daha","tekrar","niye","nasıl","neden","hangi","hangisi",
            "show me","give me","try again","another one","one more",
            "got it","i see","really","why","how","what about",
            "doğru mu","dogru mu","yanlış mı","yanlis mi","emin misin",
        }
        STUDY_PLAN_PHRASES = {
            "bugün ne çalışayım", "bugun ne calisayim",
            "ne çalışayım", "ne calisayim",
            "bugün ne yapayım", "bugun ne yapayim",
            "çalışma planı", "calisma plani",
            "study plan", "what should i study",
            "what to study", "ne öğreneyim", "ne ogreneyim",
            "önerir misin", "onerir misin", "recommend",
        }
        msg_lower = message.strip().lower()
        for phrase in STUDY_PLAN_PHRASES:
            if phrase in msg_lower:
                return "study_plan"
        is_short = len(message.split()) <= 4 or msg_lower in SHORT
        if is_short and history:
            prev_user = next(
                (h["content"] for h in reversed(history)
                 if h.get("role") == "user" and h["content"] != message), "")
            combined = f"{prev_user} {message}".strip()
            intent = detect_intent(combined)
            return intent
        return detect_intent(message)

    def process(self, req: OrchestratorRequest) -> OrchestratorResult:
        t0 = time.time()
        session_id = req.session_id or str(uuid.uuid4())
        from server.intent import build_streaming_system_prompt
        db_history = self._load_session_history(session_id)
        history = req.history if req.history else db_history
        intent = self._intent_with_context(req.message, history)
        logger.debug("Orchestrator intent=%s msg=%r", intent, req.message[:80])

        # --- Session state: resolve follow-up references ---
        state = get_state(session_id)
        if is_follow_up(req.message) and state.active_topic:
            # Short follow-up — use active topic to enrich intent
            if intent in ('casual', 'general_question', 'greeting'):
                intent = state.active_intent or intent
        else:
            # New topic mentioned — update state
            new_topic = extract_topic_from_message(req.message)
            if new_topic and intent not in ('casual', 'greeting', 'current_info', 'self_intro'):
                state.update_topic(new_topic, intent)
            elif intent == 'study_plan':
                # Will be populated after learning context fetched
                state.active_mode = 'teacher'
                state.active_task = 'study_plan'
                state.last_updated = __import__('time').time()

        tool_name, tool_result = self.tool_router.route(intent, req.message)
        if tool_result:
            return OrchestratorResult(
                reply=tool_result, intent=intent, session_id=session_id,
                tool_used=tool_name, latency_ms=int((time.time()-t0)*1000))

        budget = self.budget.get(intent)
        max_turns = self.budget.history_turns(intent)

        memory_snippets: list = []
        memory_used = False
        if req.use_memory and self.memory and budget["memory"] > 0:
            try:
                mems = self.memory.get_relevant_memories(req.message, limit=3)
                memory_snippets = [m.get("content","") for m in mems if m.get("content")]
                memory_used = bool(memory_snippets)
            except Exception as e:
                logger.warning("Memory retrieval failed: %s", e)

        rag_context = ""
        rag_used = False
        rag_sources: list = []
        if req.use_rag and self.rag and budget["rag"] > 0:
            try:
                lang_area = self.LANG_AREA.get(intent)
                results = self.rag.search(req.message, n_results=3,
                                          language_area=lang_area)
                if results:
                    rag_context = "\n\n".join(r.get("text","") for r in results[:3])
                    rag_sources = list({r.get("filename","") for r in results
                                        if r.get("filename")})
                    rag_used = True
            except Exception as e:
                logger.warning("RAG retrieval failed: %s", e)

        learning_ctx = self._get_learning_context(intent)

        # --- Teaching Decision Engine ---
        teaching_instruction = ''
        if intent in ('grammar','vocabulary','correction','reading','quiz','english','speaking_practice'):
            try:
                from learning.mastery import get_mastery, record_outcome
                from learning.errors import detect_errors_in_text, record_error, get_errors_for_concept, get_best_strategy
                from learning.teaching_decision import build_teaching_context, format_action_instruction
                topic = state.active_topic or ''
                if topic:
                    mastery_data = get_mastery(topic)
                    active_errors = get_errors_for_concept(topic)
                    best_strat = get_best_strategy(topic) or ''
                    last_action = getattr(state, 'active_task', '') or ''
                    turn_count = getattr(state, 'conversation_turn', 0) or 0
                    level = (req.profile or {}).get('current_level', 'B1')
                    teach_ctx = build_teaching_context(
                        concept=topic, mastery_data=mastery_data,
                        errors=active_errors, last_action=last_action,
                        turn_count=turn_count, level=level, best_strategy=best_strat)
                    teaching_instruction = format_action_instruction(teach_ctx)
                    # Detect errors in current message (evidence rule: only actual user text)
                    msg_errors = detect_errors_in_text(req.message, topic)
                    for e in msg_errors:
                        record_error(req.message, e['concept'],
                                     explanation=e['description'],
                                     category='grammar', session_id=session_id)
            except Exception as _te:
                logger.debug('Teaching decision error: %s', _te)

        system_prompt = build_streaming_system_prompt(
            intent=intent, profile=req.profile or {}, rag_context=rag_context)
        if teaching_instruction:
            system_prompt += '\n\n[TEACHING INSTRUCTION]\n' + teaching_instruction
        if learning_ctx:
            system_prompt += f'\n\n{learning_ctx}'
        # Inject conversation state context
        state_block = state.to_context_block() if 'state' in dir() else ''
        if state_block:
            system_prompt += '\n\n[Conversation State]\n' + state_block
        if memory_snippets:
            mem_block = "\n".join(f"- {m}" for m in memory_snippets[:3])
            system_prompt += f"\n\nRelevant user history:\n{mem_block}"

        messages = [{"role": "system", "content": system_prompt}]
        if max_turns > 0 and history:
            messages.extend(history[-(max_turns * 2):])
        messages.append({"role": "user", "content": req.message})

        num_predict = self.INTENT_TOKENS.get(intent, 300)
        try:
            response = self.ollama.chat(
                messages=messages, temperature=req.temperature,
                num_predict=num_predict)
            reply = response.get("message", {}).get("content", "").strip()
            if not reply:
                reply = response.get("response", "").strip()
        except Exception as e:
            logger.error("LLM call failed: %s", e)
            reply = "I'm sorry, I couldn't generate a response right now. Please try again."

        # Update session state after response
        try:
            if 'state' in dir():
                if intent == 'quiz' and reply:
                    state.set_quiz(reply[:200])
                elif req.message and len(req.message.split()) <= 8:
                    state.set_answer(req.message)
        except Exception:
            pass

        quality_score = None
        try:
            quality_score = self.evaluator.evaluate(intent, reply)
        except Exception:
            pass

        # Save conversation turns to DB for session continuity
        self._save_turn(session_id, "user", req.message)
        self._save_turn(session_id, "assistant", reply)

        return OrchestratorResult(
            reply=reply, intent=intent, session_id=session_id,
            rag_used=rag_used, memory_used=memory_used,
            tool_used=tool_name, rag_sources=rag_sources,
            tokens_estimated=num_predict,
            latency_ms=int((time.time()-t0)*1000),
            profile_level=(req.profile or {}).get("current_level"),
            quality_score=quality_score,
        )