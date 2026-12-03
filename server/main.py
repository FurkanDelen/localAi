# server/main.py
# Local AI FastAPI server. Bound to 127.0.0.1 only. No cloud AI.

import logging, sys, uuid
from pathlib import Path
from typing import Optional
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
import uvicorn, json

from config.settings import (SERVER_HOST, SERVER_PORT, LOG_LEVEL, OLLAMA_MODEL,
                             CEFR_CONFIGS, INTEGRATION_MODE, API_KEY, CORS_ORIGINS)
from server.ollama_client import OllamaClient
from server.reading_generator import ReadingGenerator, _extract_json
from server.prompts import (
    build_chat_system_prompt, build_word_explanation_prompt,
    build_vocabulary_extraction_prompt, build_quiz_prompt, build_reading_analysis_prompt,
)
from data.database import (
    init_database, save_message, get_conversation, list_sessions,
    save_reading, get_readings, save_vocabulary_items,
    save_memory, get_memories, delete_memory,
    set_preference, get_preference, get_all_preferences,
    save_training_example, get_training_examples, approve_training_example,
    delete_training_example, get_training_stats, export_training_jsonl,
    get_learner_profile, update_learner_profile, increment_profile_stat,
    save_assessment_result, get_assessment_history,
    get_progress_stats, update_weak_areas_from_progress,
    save_session_summary, get_session_summary, get_recent_session_summaries,
    add_vocabulary_item, get_vocabulary_list, mark_vocabulary_known,
    get_vocabulary_due_for_review, mark_vocabulary_seen,
    delete_vocabulary_item, get_vocabulary_stats,
)
from server.teacher import (
    build_teacher_system_prompt, build_feedback_prompt,
    build_assessment_prompt, build_explain_concept_prompt,
    validate_and_repair_assessment,
)
from server.assessment_fallback import get_fallback_assessment
from server.profile_adaptation import resolve_adaptation, build_weak_areas_note
from server.orchestrator import AIOrchestrator, OrchestratorRequest
from server.intent import detect_intent
from learning.mastery import (record_outcome, get_mastery, get_all_mastery,
                               get_weak_concepts, get_strong_concepts,
                               get_overdue_for_review, build_skill_graph)
from learning.planner import generate_study_plan, next_best_exercise, get_insights

logging.basicConfig(level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
logger = logging.getLogger(__name__)

app = FastAPI(title="Local English AI Server",
    description="Private local AI for English learning. All inference local. No data leaves this machine.",
    version="1.0.0")

# CORS: localhost only in local mode, configurable origins in LAN mode
_cors_origins = (
    CORS_ORIGINS.split(",") if INTEGRATION_MODE == "lan"
    else ["http://127.0.0.1", "http://localhost",
          f"http://127.0.0.1:{SERVER_PORT}", f"http://localhost:{SERVER_PORT}",
          "http://127.0.0.1:3000", "http://localhost:3000",
          "http://127.0.0.1:8080", "http://localhost:8080",
          "null"]  # allow file:// and local dev server origins
)
app.add_middleware(CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key", "Authorization"],
    expose_headers=["Content-Type"],
    max_age=600)

# API key auth middleware (only enforces in LAN mode)
from integration.auth import APIKeyMiddleware, validate_startup_config
app.add_middleware(APIKeyMiddleware)

@app.on_event("startup")
async def startup():
    init_database()
    try:
        validate_startup_config()
    except RuntimeError as e:
        logger.error("STARTUP CONFIG ERROR: %s", str(e))
        raise
    logger.info("Local English AI Server v1.0.0 started on %s:%d [mode=%s]",
                SERVER_HOST, SERVER_PORT, INTEGRATION_MODE)

ollama_client = OllamaClient()
reading_generator = ReadingGenerator(client=ollama_client)


class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    session_id: Optional[str] = None
    temperature: float = Field(0.7, ge=0.0, le=1.0)
    save_to_db: bool = True

class ChatResponse(BaseModel):
    reply: str
    model: str
    session_id: str

class ReadingRequest(BaseModel):
    level: Optional[str] = None       # None → use profile.current_level
    topic: Optional[str] = None       # None → use profile.preferred_topics
    word_count: int = Field(300, ge=50, le=1500)
    grammar_focus: Optional[str] = ""
    style: Optional[str] = "informative"
    save_to_db: bool = True

class VocabularyRequest(BaseModel):
    text: str
    level: Optional[str] = None       # None → use profile.current_level
    max_words: int = Field(10, ge=3, le=30)
    save_to_db: bool = True

class QuizRequest(BaseModel):
    text: str
    level: Optional[str] = None       # None → use profile.current_level
    num_questions: int = Field(5, ge=2, le=15)
    quiz_type: str = "multiple_choice"

class AnalyzeReadingRequest(BaseModel):
    text: str
    level: str = "B1"

class WordExplainRequest(BaseModel):
    word: str
    context: str = ""
    level: str = "B1"

class PreferenceRequest(BaseModel):
    key: str
    value: str


@app.get("/health")
async def health():
    return {"status":"ok","server":"Local English AI","version":"1.0.0",
            "model":OLLAMA_MODEL,"ollama":ollama_client.health(),
            "privacy":"All inference is local. No data leaves this machine."}

@app.get("/cefr-levels")
async def cefr_levels():
    return {level:{"label":cfg["label"],"text_length_guidance":cfg["text_length_guidance"],
                   "abstraction":cfg["abstraction"]} for level,cfg in CEFR_CONFIGS.items()}

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    if not request.messages:
        raise HTTPException(status_code=400, detail="messages list cannot be empty.")
    session_id = request.session_id or str(uuid.uuid4())
    messages = [{"role":"system","content":build_chat_system_prompt()}]
    for msg in request.messages:
        if msg.role not in ("user","assistant"):
            raise HTTPException(status_code=400, detail=f"Invalid role {msg.role}.")
        messages.append({"role":msg.role,"content":msg.content})
    try:
        reply = ollama_client.chat(messages=messages, temperature=request.temperature)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    if request.save_to_db:
        last_user = next((m for m in reversed(request.messages) if m.role=="user"), None)
        if last_user:
            save_message(session_id, "user", last_user.content)
        save_message(session_id, "assistant", reply)
    return ChatResponse(reply=reply, model=OLLAMA_MODEL, session_id=session_id)

@app.post("/generate-reading")
async def generate_reading(request: ReadingRequest):
    # Profile-driven adaptation
    profile = get_learner_profile()
    adaptation = resolve_adaptation(
        profile=profile,
        requested_level=request.level,
        requested_topic=request.topic,
        requested_grammar_focus=request.grammar_focus or "",
    )
    eff_level = adaptation["effective_level"]
    eff_topic = adaptation["effective_topic"]
    eff_grammar = adaptation["effective_grammar_focus"]

    # Inject weak areas note into grammar focus if not already set
    weak_note = build_weak_areas_note(adaptation["weak_areas_injected"], eff_level)
    full_grammar_focus = eff_grammar + weak_note

    try:
        result = reading_generator.generate(
            level=eff_level, topic=eff_topic,
            word_count=request.word_count,
            grammar_focus=full_grammar_focus,
            style=request.style or "informative")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))

    if request.save_to_db:
        reading_id = save_reading(result)
        result["id"] = reading_id
        if result.get("vocabulary"):
            save_vocabulary_items(result["vocabulary"], eff_level, reading_id)
        increment_profile_stat("total_readings_generated")

    # Attach adaptation metadata
    result["adaptation"] = {
        "profile_used": adaptation["profile_used"],
        "effective_level": eff_level,
        "selected_topic": eff_topic,
        "adaptation_reasons": adaptation["adaptation_reasons"],
    }

    # Auto-collect training example
    try:
        prompt = (f"Generate a {eff_level} level English reading passage "
                  f"about {eff_topic}. Target word count: {request.word_count}.")
        if eff_grammar:
            prompt += f" Grammar focus: {eff_grammar}."
        response_text = result.get("text", "")
        if response_text and len(response_text) > 100:
            save_training_example(
                example_type="reading", prompt=prompt, response=response_text,
                source="generate_reading_endpoint", cefr_level=eff_level,
                category="reading_generation", language_area="reading",
                notes=f"topic={eff_topic} words={request.word_count}",
            )
    except Exception:
        pass
    return result

@app.post("/extract-vocabulary")
async def extract_vocabulary(request: VocabularyRequest):
    if len(request.text.strip()) < 20:
        raise HTTPException(status_code=400, detail="Text is too short.")
    profile = get_learner_profile()
    adaptation = resolve_adaptation(profile=profile, requested_level=request.level)
    eff_level = adaptation["effective_level"]
    system_prompt, user_prompt = build_vocabulary_extraction_prompt(
        text=request.text, level=eff_level, max_words=request.max_words)
    try:
        raw = ollama_client.generate(prompt=user_prompt, system=system_prompt, temperature=0.3, max_tokens=600)
        data = _extract_json(raw)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    if request.save_to_db and data.get("vocabulary"):
        save_vocabulary_items(data["vocabulary"], eff_level)
    data["adaptation"] = {
        "profile_used": adaptation["profile_used"],
        "effective_level": eff_level,
        "adaptation_reasons": adaptation["adaptation_reasons"],
    }
    return data

@app.post("/explain-word")
async def explain_word(request: WordExplainRequest):
    system_prompt, user_prompt = build_word_explanation_prompt(
        word=request.word, context=request.context, level=request.level)
    try:
        raw = ollama_client.generate(prompt=user_prompt, system=system_prompt, temperature=0.4, max_tokens=800)
        return _extract_json(raw)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))

@app.post("/generate-quiz")
async def generate_quiz(request: QuizRequest):
    if len(request.text.strip()) < 50:
        raise HTTPException(status_code=400, detail="Text is too short for a quiz.")
    valid_types = ("multiple_choice","true_false","short_answer","mixed")
    if request.quiz_type not in valid_types:
        raise HTTPException(status_code=400, detail=f"quiz_type must be one of: {valid_types}")
    profile = get_learner_profile()
    adaptation = resolve_adaptation(profile=profile, requested_level=request.level)
    eff_level = adaptation["effective_level"]
    system_prompt, user_prompt = build_quiz_prompt(
        text=request.text, level=eff_level,
        num_questions=request.num_questions, quiz_type=request.quiz_type)
    try:
        raw = ollama_client.generate(prompt=user_prompt, system=system_prompt, temperature=0.4, max_tokens=700)
        data = _extract_json(raw)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    increment_profile_stat("total_quizzes_taken")
    data["adaptation"] = {
        "profile_used": adaptation["profile_used"],
        "effective_level": eff_level,
        "adaptation_reasons": adaptation["adaptation_reasons"],
    }
    return data

@app.post("/analyze-reading")
async def analyze_reading(request: AnalyzeReadingRequest):
    if len(request.text.strip()) < 30:
        raise HTTPException(status_code=400, detail="Text is too short to analyze.")
    system_prompt, user_prompt = build_reading_analysis_prompt(
        text=request.text, level=request.level.upper())
    try:
        raw = ollama_client.generate(prompt=user_prompt, system=system_prompt, temperature=0.3, max_tokens=500)
        return _extract_json(raw)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))

@app.get("/conversations")
async def conversations():
    return {"sessions": list_sessions()}

@app.get("/conversations/{session_id}")
async def get_conversation_history(session_id: str):
    messages = get_conversation(session_id)
    return {"session_id":session_id,"messages":messages,"count":len(messages)}

@app.get("/readings")
async def readings(level: Optional[str] = None, limit: int = 20):
    return {"readings": get_readings(level=level, limit=limit)}

@app.get("/memory")
async def memory(memory_type: Optional[str] = None, approved_only: bool = False):
    return {"memories": get_memories(memory_type=memory_type, approved_only=approved_only)}

@app.delete("/memory/{memory_id}")
async def remove_memory(memory_id: int):
    if not delete_memory(memory_id):
        raise HTTPException(status_code=404, detail=f"Memory {memory_id} not found.")
    return {"deleted":True,"memory_id":memory_id}

@app.get("/preferences")
async def preferences():
    return {"preferences": get_all_preferences()}

@app.post("/preferences")
async def set_pref(request: PreferenceRequest):
    set_preference(request.key, request.value)
    return {"key":request.key,"value":request.value,"saved":True}


# ── RAG request models ────────────────────────────────────────────────────────

class RAGAddDocumentRequest(BaseModel):
    file_path: str

class RAGAddDirectoryRequest(BaseModel):
    directory: str

class RAGSearchRequest(BaseModel):
    query: str
    n_results: int = Field(5, ge=1, le=20)
    cefr_level: Optional[str] = None
    language_area: Optional[str] = None
    doc_type: Optional[str] = None
    profile_adaptive: bool = False  # If True, bias query using learner profile

class MemoryStoreRequest(BaseModel):
    content: str
    memory_type: str = "general"
    source: str = ""
    tags: list = []


# ── RAG endpoints ─────────────────────────────────────────────────────────────

@app.get("/rag/status")
async def rag_status():
    """Check RAG pipeline availability and document count."""
    from rag.rag_pipeline import RAGPipeline
    return RAGPipeline().status()


@app.post("/rag/add-document")
async def rag_add_document(request: RAGAddDocumentRequest):
    """Add a local document to the RAG vector store."""
    try:
        from rag.rag_pipeline import RAGPipeline
        return RAGPipeline().add_document(request.file_path)
    except ImportError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/rag/add-directory")
async def rag_add_directory(request: RAGAddDirectoryRequest):
    """Add all supported documents from a local directory to the RAG vector store."""
    try:
        from rag.rag_pipeline import RAGPipeline
        return RAGPipeline().add_directory(request.directory)
    except ImportError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/rag/search")
async def rag_search(request: RAGSearchRequest):
    """
    Search the local knowledge base for relevant content.
    Optional filters: cefr_level, language_area, doc_type.
    Set profile_adaptive=true to bias query using learner profile.
    """
    try:
        from rag.rag_pipeline import RAGPipeline
        pipeline = RAGPipeline()

        # Profile-adaptive path
        if request.profile_adaptive:
            from rag.adaptive_rag import adaptive_retrieve
            profile = get_learner_profile()
            # Allow manual language_area to override profile detection
            result = adaptive_retrieve(
                pipeline=pipeline,
                base_query=request.query,
                profile=profile,
                n_results=request.n_results,
                force_language_area=request.language_area or "",
            )
            return {
                "query": request.query,
                "adapted_query": result["adapted_query"],
                "filters": {
                    "cefr_level": request.cefr_level,
                    "language_area": request.language_area,
                    "doc_type": request.doc_type,
                    "profile_adaptive": True,
                },
                "adaptation": {
                    "language_area_bias": result["language_area_bias"],
                    "filter_applied": result["filter_applied"],
                    "fallback_used": result["fallback_used"],
                },
                "results": result["chunks"],
                "count": result["result_count"],
            }

        # Standard path — explicit filters
        filter_meta = None
        filters = []
        if request.cefr_level:
            filters.append({"cefr_level": request.cefr_level.upper()})
        if request.language_area:
            filters.append({"language_area": request.language_area.lower()})
        if request.doc_type:
            filters.append({"doc_type": request.doc_type.lower()})
        if len(filters) == 1:
            filter_meta = filters[0]
        elif len(filters) > 1:
            filter_meta = {"$and": filters}
        if filter_meta:
            vs = pipeline._get_vector_store()
            results = vs.search(request.query, n_results=request.n_results,
                                filter_metadata=filter_meta)
        else:
            results = pipeline.retrieve(request.query, n_results=request.n_results)
        return {
            "query": request.query,
            "filters": {
                "cefr_level": request.cefr_level,
                "language_area": request.language_area,
                "doc_type": request.doc_type,
                "profile_adaptive": False,
            },
            "results": results,
            "count": len(results),
        }
    except ImportError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/rag/chat")
async def rag_chat(request: ChatRequest):
    """Chat with RAG context injected from the local knowledge base."""
    if not request.messages:
        raise HTTPException(status_code=400, detail="messages list cannot be empty.")
    session_id = request.session_id or str(uuid.uuid4())
    last_user = next((m for m in reversed(request.messages) if m.role == "user"), None)
    if not last_user:
        raise HTTPException(status_code=400, detail="No user message found.")
    rag_context = ""
    try:
        from rag.rag_pipeline import RAGPipeline
        rag_context = RAGPipeline().build_context(last_user.content, n_results=3)
    except Exception:
        pass
    system = build_chat_system_prompt()
    if rag_context:
        system = system + "\n\n" + rag_context
    messages = [{"role": "system", "content": system}]
    for msg in request.messages:
        messages.append({"role": msg.role, "content": msg.content})
    try:
        reply = ollama_client.chat(messages=messages, temperature=request.temperature)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    if request.save_to_db:
        save_message(session_id, "user", last_user.content)
        save_message(session_id, "assistant", reply)
    return ChatResponse(reply=reply, model=OLLAMA_MODEL, session_id=session_id)


# ── Memory management endpoints ───────────────────────────────────────────────

@app.post("/memory/store")
async def memory_store(request: MemoryStoreRequest):
    """Evaluate and optionally store a memory item via the local evaluator."""
    from memory.memory_manager import MemoryManager
    mgr = MemoryManager()
    return mgr.consider_for_long_term(
        content=request.content,
        memory_type=request.memory_type,
        source=request.source,
        tags=request.tags,
    )


@app.post("/memory/approve/{memory_id}")
async def memory_approve(memory_id: int):
    """Approve a memory item so it is injected into future prompts."""
    from data.database import get_connection
    conn = get_connection()
    try:
        cur = conn.execute("UPDATE memory SET approved=1 WHERE id=?", (memory_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Memory {memory_id} not found.")
        return {"approved": True, "memory_id": memory_id}
    finally:
        conn.close()


@app.delete("/memory/clear-all")
async def memory_clear_all():
    """Delete ALL memory items. Irreversible."""
    from data.database import get_connection
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM memory")
        conn.commit()
        return {"cleared": True, "deleted_count": cur.rowcount}
    finally:
        conn.close()
# ── Chatbot endpoints ─────────────────────────────────────────────────────────

class ChatbotRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    temperature: float = Field(0.7, ge=0.0, le=1.0)
    use_rag: bool = False
    consider_for_memory: bool = True

class ChatbotResponse(BaseModel):
    reply: str
    session_id: str
    model: str
    turn: int


@app.post("/chatbot", response_model=ChatbotResponse)
async def chatbot(request: ChatbotRequest):
    """
    Stateful chatbot endpoint. Maintains conversation history per session.
    Uses adaptive RAG and injects profile + recent session summary at session start.
    """
    from server.chatbot import ChatbotEngine, _sessions
    engine = ChatbotEngine(ollama_client=ollama_client)

    profile = get_learner_profile()
    rag_context = ""
    if request.use_rag:
        try:
            from rag.rag_pipeline import RAGPipeline
            from rag.adaptive_rag import build_adaptive_context
            pipeline = RAGPipeline()
            if pipeline.is_available():
                rag_context, _ = build_adaptive_context(
                    pipeline=pipeline,
                    base_query=request.message,
                    profile=profile,
                    n_results=3,
                )
        except Exception as e:
            logger.debug("Adaptive RAG in /chatbot: %s", str(e))

    # Inject recent session summary into system prompt for new sessions
    session_context = ""
    sid = request.session_id
    if sid and sid not in _sessions:
        recent = get_recent_session_summaries(limit=1)
        if recent:
            s = recent[0]
            parts = [f"Previous session summary: {s['summary']}"]
            if s.get("topics_covered"):
                parts.append(f"Topics covered: {', '.join(s['topics_covered'])}")
            if s.get("vocabulary_learned"):
                parts.append(f"Vocabulary learned: {', '.join(s['vocabulary_learned'][:5])}")
            session_context = " | ".join(parts)

    full_rag = "\n\n".join(filter(None, [rag_context, session_context]))

    try:
        result = engine.chat(
            user_message=request.message,
            session_id=request.session_id,
            temperature=request.temperature,
            rag_context=full_rag,
            consider_for_memory=request.consider_for_memory,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))

    return ChatbotResponse(
        reply=result["reply"],
        session_id=result["session_id"],
        model=result["model"],
        turn=result["turn"],
    )


class SessionEndRequest(BaseModel):
    session_id: str
    summary: Optional[str] = None
    topics_covered: list[str] = []
    vocabulary_learned: list[str] = []
    errors_corrected: list[str] = []
    duration_minutes: int = 0


@app.post("/teacher/session-end")
async def teacher_session_end(req: SessionEndRequest):
    """
    End a teacher session. Saves a summary and promotes key learning
    points to long-term memory. Call this when the learner finishes a session.
    """
    from memory.memory_manager import MemoryManager
    profile = get_learner_profile()
    level = profile.get("current_level", "B1")

    summary_text = req.summary or "Session completed."

    result_id = save_session_summary(
        session_id=req.session_id,
        summary=summary_text,
        topics_covered=req.topics_covered,
        vocabulary_learned=req.vocabulary_learned,
        errors_corrected=req.errors_corrected,
        level=level,
        duration_minutes=req.duration_minutes,
    )

    # Add vocabulary to personal list
    for word in req.vocabulary_learned:
        try:
            add_vocabulary_item(word=word, source=f"session_end:{req.session_id}",
                                cefr_level=level)
        except Exception:
            pass

    # Promote vocabulary to long-term memory
    mgr = MemoryManager()
    memory_items = []
    for word in req.vocabulary_learned[:5]:
        mem = mgr.consider_for_long_term(
            content=f"Learner encountered vocabulary: {word}",
            memory_type="vocabulary",
            source=f"session_end:{req.session_id}",
        )
        if mem.get("stored"):
            memory_items.append(word)

    # Promote error corrections to memory
    for err in req.errors_corrected[:3]:
        mgr.consider_for_long_term(
            content=f"Learner error correction: {err}",
            memory_type="correction",
            source=f"session_end:{req.session_id}",
        )

    return {
        "saved": True,
        "summary_id": result_id,
        "session_id": req.session_id,
        "level": level,
        "vocabulary_to_memory": memory_items,
        "summary": summary_text,
    }


@app.get("/teacher/session-summary")
async def teacher_session_summary(session_id: Optional[str] = None):
    """
    Get the most recent session summary.
    If session_id is provided, returns that session's summary.
    Otherwise returns the 3 most recent summaries.
    """
    if session_id:
        summary = get_session_summary(session_id)
        if not summary:
            raise HTTPException(status_code=404,
                detail=f"No summary found for session {session_id}")
        return summary
    return {"summaries": get_recent_session_summaries(limit=3)}


@app.delete("/chatbot/{session_id}/clear")
async def chatbot_clear_session(session_id: str):
    """Clear the in-memory context of a chat session (history preserved in DB)."""
    from server.chatbot import ChatbotEngine
    engine = ChatbotEngine(ollama_client=ollama_client)
    cleared = engine.clear_session(session_id)
    return {"cleared": cleared, "session_id": session_id}


@app.get("/chatbot/sessions/active")
async def chatbot_active_sessions():
    """List currently active in-memory chat sessions."""
    from server.chatbot import _sessions
    return {"active_sessions": list(_sessions.keys()), "count": len(_sessions)}
# ── Learner profile endpoints ─────────────────────────────────────────────────

class ProfileUpdateRequest(BaseModel):
    current_level: Optional[str] = None
    target_level: Optional[str] = None
    native_language: Optional[str] = None
    learning_goals: Optional[list[str]] = None
    weak_areas: Optional[list[str]] = None
    strong_areas: Optional[list[str]] = None
    preferred_topics: Optional[list[str]] = None
    study_style: Optional[str] = None
    daily_goal_minutes: Optional[int] = None


VALID_LEVELS = {"A1", "A2", "B1", "B2", "C1", "C2"}
VALID_STYLES = {"balanced", "grammar_focused", "vocabulary_focused",
                "communication_focused", "exam_focused"}


@app.get("/profile")
async def get_profile():
    """Return the current learner profile."""
    return get_learner_profile()


@app.post("/profile")
async def set_profile(req: ProfileUpdateRequest):
    """Update learner profile fields. Only provided fields are changed."""
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided.")
    if "current_level" in updates:
        updates["current_level"] = updates["current_level"].upper()
        if updates["current_level"] not in VALID_LEVELS:
            raise HTTPException(status_code=400, detail=f"current_level must be one of {VALID_LEVELS}")
    if "target_level" in updates:
        updates["target_level"] = updates["target_level"].upper()
        if updates["target_level"] not in VALID_LEVELS:
            raise HTTPException(status_code=400, detail=f"target_level must be one of {VALID_LEVELS}")
    if "study_style" in updates and updates["study_style"] not in VALID_STYLES:
        raise HTTPException(status_code=400, detail=f"study_style must be one of {VALID_STYLES}")
    profile = update_learner_profile(**updates)
    return {"success": True, "profile": profile}


@app.delete("/profile/reset")
async def reset_profile():
    """Reset learner profile to defaults."""
    profile = update_learner_profile(
        current_level="B1", target_level="C1", native_language="",
        learning_goals=[], weak_areas=[], strong_areas=[],
        preferred_topics=[], study_style="balanced", daily_goal_minutes=30,
    )
    return {"success": True, "profile": profile}


# ── AI Teacher endpoints ───────────────────────────────────────────────────────

class TeacherChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    session_id: Optional[str] = None
    history: list = []
    use_rag: bool = True
    temperature: float = Field(0.7, ge=0.0, le=1.0)
    save_to_db: bool = True


class FeedbackRequest(BaseModel):
    text: str = Field(..., min_length=10)
    error_focus: Optional[str] = None
    save_example: bool = True


class AssessRequest(BaseModel):
    level: Optional[str] = None


class ConceptRequest(BaseModel):
    concept: str = Field(..., min_length=2)
    level: Optional[str] = None


@app.post("/teacher/chat")
async def teacher_chat(req: TeacherChatRequest):
    """Profile-aware AI teacher chat with adaptive RAG and memory injection."""
    profile = get_learner_profile()
    session_id = req.session_id or str(uuid.uuid4())
    rag_context = ""
    rag_meta: dict = {}
    if req.use_rag:
        try:
            from rag.rag_pipeline import RAGPipeline
            from rag.adaptive_rag import build_adaptive_context
            pipeline = RAGPipeline()
            if pipeline.is_available():
                rag_context, rag_meta = build_adaptive_context(
                    pipeline=pipeline,
                    base_query=req.message,
                    profile=profile,
                    n_results=3,
                    max_chars=1500,
                )
            else:
                rag_context = ""
        except Exception as e:
            logger.debug("Adaptive RAG error in teacher/chat: %s", str(e))
            rag_context = ""
    system = build_teacher_system_prompt(profile, context=rag_context)
    memories = get_memories(approved_only=True)
    if memories:
        mem_text = "\n".join(f"- {m['content']}" for m in memories[:5])
        system += f"\n\nWhat you know about this learner:\n{mem_text}"
    messages = [{"role": "system", "content": system}, {"role": "user", "content": req.message}]
    try:
        reply = ollama_client.chat(messages=messages, temperature=req.temperature)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    if req.save_to_db:
        save_message(session_id, "user", req.message)
        save_message(session_id, "assistant", reply)
        increment_profile_stat("total_sessions")
    return {
        "reply": reply,
        "model": OLLAMA_MODEL,
        "session_id": session_id,
        "profile_level": profile.get("current_level", "B1"),
        "rag_used": bool(rag_context),
        "rag_adaptation": {
            "adapted_query": rag_meta.get("adapted_query", req.message),
            "language_area_bias": rag_meta.get("language_area_bias", ""),
            "filter_applied": rag_meta.get("filter_applied"),
            "fallback_used": rag_meta.get("fallback_used", False),
            "chunks_retrieved": rag_meta.get("result_count", 0),
        } if rag_meta else None,
    }


# ── Training dataset endpoints ────────────────────────────────────────────────

@app.post("/teacher/feedback")
async def teacher_feedback(req: FeedbackRequest):
    """Detailed error correction and feedback on learner's written text."""
    profile = get_learner_profile()
    level = profile.get("current_level", "B1")
    system, user = build_feedback_prompt(req.text, req.error_focus, level)
    try:
        raw = ollama_client.generate(prompt=user, system=system, temperature=0.3, max_tokens=500)
        result = _extract_json(raw)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    # Validate and repair feedback output
    if not isinstance(result.get("errors"), list):
        result["errors"] = []
    if not result.get("corrected_text"):
        result["corrected_text"] = req.text  # fallback: return original if correction missing
    if not result.get("overall_feedback"):
        result["overall_feedback"] = "Please review your writing carefully."
    result.setdefault("strengths", [])
    result.setdefault("areas_to_improve", [])
    result.setdefault("suggested_exercise", "")
    result["error_count"] = len(result["errors"])
    result["level"] = level

    if req.save_example and result.get("errors"):
        try:
            save_training_example(
                example_type="correction",
                prompt=f"Correct this {level} learner's text:\n{req.text}",
                response=result.get("corrected_text", ""),
                bad_response=req.text,
                correction_notes=str(result.get("errors", [])),
                source="teacher_feedback", cefr_level=level,
                category="error_correction", language_area=req.error_focus or "general",
            )
        except Exception:
            pass
    return result


@app.post("/teacher/assess")
async def teacher_assess(req: AssessRequest):
    """
    Generate a validated CEFR diagnostic assessment.
    Always returns exactly 5 questions: 3 grammar + 2 vocabulary + 1 writing task.
    Retries once if the first attempt produces an invalid schema.
    """
    profile = get_learner_profile()
    level = (req.level or profile.get("current_level", "B1")).upper()
    if level not in VALID_LEVELS:
        raise HTTPException(status_code=400, detail=f"level must be one of {VALID_LEVELS}")
    native_lang = profile.get("native_language", "")
    system, user = build_assessment_prompt(level, native_lang)

    last_error = None
    validated = None
    for attempt in range(2):
        try:
            raw = ollama_client.generate(
                prompt=user, system=system,
                temperature=0.3 if attempt == 0 else 0.1,
                max_tokens=800)
            data = _extract_json(raw)
            validated = validate_and_repair_assessment(data, level)
            validated["source"] = "ai_generated"
            break
        except ValueError as e:
            last_error = str(e)
            logger.warning("Assessment attempt %d failed: %s", attempt + 1, last_error)
            continue
        except RuntimeError as e:
            raise HTTPException(status_code=503, detail=str(e))

    if validated is None:
        logger.warning("Assessment LLM failed after 2 attempts — using fallback. Error: %s", last_error)
        validated = get_fallback_assessment(level)

    # Auto-save assessment result if scores provided
    try:
        grammar_q = [q for q in validated.get("questions", []) if q.get("type") == "grammar"]
        vocab_q = [q for q in validated.get("questions", []) if q.get("type") == "vocabulary"]
        save_assessment_result(
            level=level,
            grammar_score=None,
            vocabulary_score=None,
            total_score=None,
            error_areas=[],
            source=validated.get("source", "teacher_assess"),
        )
        increment_profile_stat("total_assessments_taken")
    except Exception:
        pass  # Never block assessment delivery for tracking failure

    return validated


@app.post("/teacher/submit-assessment")
async def teacher_submit_assessment(req: dict):
    """
    Submit assessment answers and scores after learner completes an assessment.
    Updates progress tracking and auto-detects weak areas.

    Body:
      level: str
      grammar_score: int (0-3)
      vocabulary_score: int (0-2)
      total_score: int (0-5)
      error_areas: list[str]   optional
      session_id: str          optional
    """
    level = str(req.get("level", "B1")).upper()
    grammar_score = req.get("grammar_score")
    vocabulary_score = req.get("vocabulary_score")
    total_score = req.get("total_score")
    error_areas = req.get("error_areas", [])
    session_id = req.get("session_id", "")

    if level not in VALID_LEVELS:
        raise HTTPException(status_code=400, detail=f"level must be one of {VALID_LEVELS}")

    result_id = save_assessment_result(
        level=level,
        grammar_score=grammar_score,
        vocabulary_score=vocabulary_score,
        total_score=total_score,
        error_areas=error_areas,
        source="learner_submission",
        session_id=session_id,
    )
    increment_profile_stat("total_assessments_taken")
    updated_weak = update_weak_areas_from_progress()
    score_pct = round(total_score / 5.0, 2) if total_score is not None else None
    return {
        "saved": True,
        "result_id": result_id,
        "score_pct": score_pct,
        "level": level,
        "weak_areas_updated": updated_weak,
    }


@app.get("/progress")
async def get_progress():
    """
    Return unified learning progress: assessment history, trend, top error areas,
    recent sessions, reading/quiz counts.
    """
    return get_progress_stats()


@app.get("/progress/assessments")
async def get_assessment_history_endpoint(limit: int = 20):
    """Return recent assessment results."""
    return {"assessments": get_assessment_history(limit=limit)}


@app.post("/progress/detect-weak-areas")
async def detect_and_update_weak_areas():
    """
    Analyse assessment history and automatically update profile.weak_areas.
    Only adds new areas — never removes existing ones.
    Returns updated weak_areas list.
    """
    updated = update_weak_areas_from_progress()
    return {"weak_areas": updated, "count": len(updated)}


@app.post("/teacher/explain")
async def teacher_explain(req: ConceptRequest):
    """Explain a grammar or vocabulary concept at the learner's current level."""
    profile = get_learner_profile()
    level = (req.level or profile.get("current_level", "B1")).upper()
    system, user = build_explain_concept_prompt(req.concept, level)
    try:
        raw = ollama_client.generate(prompt=user, system=system, temperature=0.4, max_tokens=500)
        result = _extract_json(raw)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    try:
        save_training_example(
            example_type="concept_explanation",
            prompt=f"Explain '{req.concept}' for a {level} English learner.",
            response=str(result), source="teacher_explain",
            cefr_level=level, category="grammar_explanation", language_area="grammar",
        )
    except Exception:
        pass
    return result


class TrainingExampleRequest(BaseModel):
    example_type: str = Field(..., description="Type: reading, vocabulary, grammar, chat, quiz, correction")
    prompt: str = Field(..., min_length=5)
    response: str = Field(..., min_length=5)
    bad_response: str = ""
    correction_notes: str = ""
    quality_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    source: str = "manual"
    cefr_level: str = ""
    category: str = ""
    language_area: str = ""
    notes: str = ""


@app.post("/training/examples")
async def add_training_example(req: TrainingExampleRequest):
    """Save a new training example to the local dataset."""
    example_id = save_training_example(
        example_type=req.example_type,
        prompt=req.prompt,
        response=req.response,
        bad_response=req.bad_response,
        correction_notes=req.correction_notes,
        quality_score=req.quality_score,
        source=req.source,
        cefr_level=req.cefr_level,
        category=req.category,
        language_area=req.language_area,
        notes=req.notes,
    )
    return {"success": True, "id": example_id, "message": "Training example saved."}


@app.get("/training/examples")
async def list_training_examples(
    approved_only: bool = False,
    example_type: Optional[str] = None,
    cefr_level: Optional[str] = None,
    category: Optional[str] = None,
    language_area: Optional[str] = None,
    min_quality: Optional[float] = None,
    limit: int = 50,
    offset: int = 0,
):
    """List training examples with optional filters."""
    examples = get_training_examples(
        approved_only=approved_only,
        example_type=example_type,
        cefr_level=cefr_level,
        category=category,
        language_area=language_area,
        min_quality=min_quality,
        limit=limit,
        offset=offset,
    )
    return {"total": len(examples), "examples": examples}


@app.post("/training/examples/{example_id}/approve")
async def approve_example(example_id: int, quality_score: Optional[float] = None):
    """Approve a training example for use in fine-tuning."""
    success = approve_training_example(example_id, quality_score=quality_score)
    if not success:
        raise HTTPException(status_code=404, detail="Training example not found.")
    return {"success": True, "id": example_id, "approved": True}


@app.delete("/training/examples/{example_id}")
async def remove_training_example(example_id: int):
    """Delete a training example."""
    success = delete_training_example(example_id)
    if not success:
        raise HTTPException(status_code=404, detail="Training example not found.")
    return {"success": True, "id": example_id, "deleted": True}


@app.get("/training/stats")
async def training_stats():
    """Return summary statistics for the training dataset."""
    return get_training_stats()


@app.get("/training/export")
async def export_training(
    approved_only: bool = True,
    min_quality: Optional[float] = None,
    fmt: str = "chat",
):
    """
    Export training examples in JSONL-ready format.
    fmt: 'chat' (Qwen/OpenAI), 'alpaca', or 'raw'
    """
    if fmt not in ("chat", "alpaca", "raw"):
        raise HTTPException(status_code=400, detail="fmt must be 'chat', 'alpaca', or 'raw'")
    data = export_training_jsonl(approved_only=approved_only, min_quality=min_quality, fmt=fmt)
    return {
        "format": fmt,
        "total": len(data),
        "approved_only": approved_only,
        "min_quality": min_quality,
        "examples": data,
    }


@app.post("/training/export/file")
async def export_training_to_file(
    approved_only: bool = True,
    min_quality: Optional[float] = None,
    fmt: str = "chat",
    filename: Optional[str] = None,
):
    """
    Export training examples to a local JSONL file in the training/ directory.
    Returns the file path and record count.
    """
    import json as _json
    from datetime import datetime as _dt
    if fmt not in ("chat", "alpaca", "raw"):
        raise HTTPException(status_code=400, detail="fmt must be 'chat', 'alpaca', or 'raw'")
    data = export_training_jsonl(approved_only=approved_only, min_quality=min_quality, fmt=fmt)
    if not data:
        return {"success": False, "message": "No examples matched the filters.", "total": 0}
    training_dir = Path(__file__).resolve().parent.parent / "training"
    training_dir.mkdir(parents=True, exist_ok=True)
    if not filename:
        timestamp = _dt.now().strftime("%Y%m%d_%H%M%S")
        filename = f"dataset_{fmt}_{timestamp}.jsonl"
    if not filename.endswith(".jsonl"):
        filename += ".jsonl"
    output_path = training_dir / filename
    with open(output_path, "w", encoding="utf-8") as f:
        for entry in data:
            f.write(_json.dumps(entry, ensure_ascii=False) + "\n")
    logger.info("Exported %d training examples to %s", len(data), output_path)
    return {
        "success": True,
        "file": str(output_path),
        "filename": filename,
        "format": fmt,
        "total": len(data),
        "approved_only": approved_only,
    }


# ── Integration / Android info endpoints ──────────────────────────────────────

# ── Personal vocabulary endpoints ─────────────────────────────────────────────

class VocabularyAddRequest(BaseModel):
    word: str = Field(..., min_length=1)
    base_form: str = ""
    definition: str = ""
    part_of_speech: str = ""
    context_sentence: str = ""
    example_sentence: str = ""
    source: str = ""
    cefr_level: str = ""
    difficulty: str = ""


class VocabularyMarkRequest(BaseModel):
    known: bool = True


@app.get("/vocabulary/my-list")
async def vocabulary_my_list(
    known: Optional[bool] = None,
    cefr_level: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
):
    """Return personal vocabulary list. Filter by known status or CEFR level."""
    items = get_vocabulary_list(
        known=known, cefr_level=cefr_level or "", limit=limit, offset=offset)
    return {"items": items, "count": len(items)}


@app.post("/vocabulary/add")
async def vocabulary_add(req: VocabularyAddRequest):
    """Add a word to personal vocabulary list."""
    result = add_vocabulary_item(
        word=req.word, base_form=req.base_form, definition=req.definition,
        part_of_speech=req.part_of_speech, context_sentence=req.context_sentence,
        example_sentence=req.example_sentence, source=req.source,
        cefr_level=req.cefr_level, difficulty=req.difficulty,
    )
    return result


@app.post("/vocabulary/mark-known/{word_id}")
async def vocabulary_mark_known(word_id: int, req: VocabularyMarkRequest):
    """Mark a vocabulary item as known/unknown. Updates spaced repetition schedule."""
    result = mark_vocabulary_known(word_id, req.known)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "Not found"))
    return result


@app.post("/vocabulary/mark-seen/{word_id}")
async def vocabulary_mark_seen(word_id: int):
    """Mark a vocabulary item as seen without changing known status."""
    result = mark_vocabulary_seen(word_id)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "Not found"))
    return result


@app.get("/vocabulary/review-due")
async def vocabulary_review_due(limit: int = 20):
    """Return vocabulary items due for review today or overdue."""
    items = get_vocabulary_due_for_review(limit=limit)
    return {"items": items, "count": len(items)}


@app.get("/vocabulary/stats")
async def vocabulary_stats():
    """Return summary statistics for personal vocabulary."""
    return get_vocabulary_stats()


@app.delete("/vocabulary/{word_id}")
async def vocabulary_delete(word_id: int):
    """Remove a word from personal vocabulary list."""
    result = delete_vocabulary_item(word_id)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=f"Word id {word_id} not found")
    return result


@app.get("/integration/info")
async def integration_info():
    """Connection info for LinguaForge Android setup. Contains no secrets."""
    from integration.network_info import get_connection_info_dict
    return get_connection_info_dict()


@app.get("/integration/status")
async def integration_status():
    """Quick reachability check — shows mode and LAN readiness."""
    return {
        "reachable": True,
        "mode": INTEGRATION_MODE,
        "version": "0.9.0",
        "lan_ready": INTEGRATION_MODE == "lan" and bool(API_KEY),
        "api_key_required": INTEGRATION_MODE == "lan",
    }


@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """Streaming version of /chat — returns tokens as they arrive via SSE."""
    session_id = str(uuid.uuid4())
    messages = []
    if request.messages:
        for msg in request.messages:
            if msg.role not in ("user", "assistant"):
                raise HTTPException(status_code=400, detail=f"Invalid role {msg.role}.")
            messages.append({"role": msg.role, "content": msg.content})

    async def event_stream():
        full_reply = []
        try:
            for token in ollama_client.chat_stream(
                messages=messages,
                temperature=request.temperature,
                max_tokens=max_tok,
            ):
                full_reply.append(token)
                yield f"data: {json.dumps({'token': token})}\n\n"
            # Post-stream: extract exercise from reply
            import re as _re_ex
            reply_text = ''.join(full_reply)
            action_h = _resolve_followup_action(request.message, st) if (st and follow_up) else ''
            is_fill = ('fill_blank' in action_h or 'bosluk' in request.message.lower() or '___' in reply_text)
            if is_fill and st and active_topic:
                q_match = _re_ex.search(r'([A-Z][^.!?\n]*_+[^.!?\n]*)', reply_text)
                if q_match:
                    question = q_match.group(1).strip()
                    options = _re_ex.findall(r'[ABC]\)\s*(\w+)', reply_text)
                    expected = options[1] if len(options) >= 2 else 'went'
                    st.set_exercise('fill_blank', question, expected, options or [expected], active_topic)
            yield f"data: {json.dumps({'done': True, 'session_id': session_id, 'intent': intent, 'active_topic': active_topic or '', 'active_task': st.active_task if st else ''})}\n\n"
        except RuntimeError as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def _detect_response_length(message: str) -> str:
    """Detect explicit brevity/detail request from user message."""
    msg = message.lower()
    _very_short_kw = (
        'cok kisa', 'çok kısa', 'tek cumle', 'tek cümle',
        'bir cumle', 'bir cümle', 'kisaca anlat', 'kısaca anlat',
        'uzatma', 'ozetle', 'özetle', 'kisa aciklama', 'kısa açıklama',
        'kisa olsun', 'kısa olsun',
    )
    _short_kw = (
        'kisa anlat', 'kısa anlat', 'kisaca', 'kısaca',
        'brief', 'briefly', 'in short',
    )
    _detailed_kw = (
        'detayli anlat', 'detaylı anlat', 'ayrintili', 'ayrıntılı',
        'detailed', 'in detail', 'fully explain', 'tam anlat',
        'kapsamli', 'kapsamlı',
    )
    if any(kw in msg for kw in _very_short_kw):
        return 'very_short'
    if any(kw in msg for kw in _detailed_kw):
        return 'detailed'
    if any(kw in msg for kw in _short_kw):
        return 'short'
    return 'normal'


def _detect_language_mode(message: str) -> str:
    """Detect if user is writing primarily in Turkish."""
    import re
    msg = message.lower().strip()
    turkish_chars = set('çğışöü')
    turkish_keywords = {'anlat','nedir','neydi','nasil','neden','hangi','beni','bana','bir','daha',
                        'basit','zor','kolay','ornek','ver','yap','gec','gecelim','gecebilir',
                        'devam','test','et','bakim','simdi','ne','bu','su','onu','bunu','evet',
                        'hayir','tamam','peki','goster','soyle','anlayamadim','ogren','alistir',
                        'tane','baska','farkli','sonraki','onceki','ikinci','birinci'}
    # Also detect Turkish-style romanized words (no diacritics)
    turkish_romanized = {'gecelelim','gecelim','anlatalim','baslayalim','ogrenelim',
                         'calisalim','konusalim','deneyelim'}
    has_turkish_chars = any(c in turkish_chars for c in msg)
    words = set(re.findall(r'[a-zçğışöü]+', msg))
    turkish_word_count = len(words & turkish_keywords) + len(words & turkish_romanized)
    if has_turkish_chars or turkish_word_count >= 1:
        return 'turkish'
    return 'english'


def _resolve_followup_action(message: str, state) -> str:
    """Resolve what action the follow-up message is requesting."""
    msg = message.lower().strip()
    if any(kw in msg for kw in ('daha basit', 'basit anlat', 'basitten', 'simpler', 'easier', 'daha kolay anlat')):
        return 'SIMPLIFY_EXPLANATION: Re-explain the same topic more simply. Do not change the topic.'
    if any(kw in msg for kw in ('daha zor', 'harder', 'zor soru', 'zorla')):
        return 'INCREASE_DIFFICULTY: Give a harder exercise or question on the same topic.'
    import unicodedata as _ud
    def _denorm(s):
        return ''.join(c for c in _ud.normalize('NFKD',s) if not _ud.combining(c)).lower()
    msg_dn = _denorm(msg)
    if any(kw in msg_dn for kw in ('bosluk doldur','bosluk doldurmak','bosltuk','fill blank','fill in','gap fill','fill-in')) or 'doldurma' in msg_dn:
        active = getattr(state, 'active_topic', 'the current topic') or 'the current topic'
        return (f'FILL_IN_THE_BLANK for {active}. '
                f'Rules: 1) Write ONE sentence with ___ as the blank. '
                f'2) Give options A) B) C) — only one is correct. '
                f'3) NEVER write the correct answer in the same message. '
                f'4) End with "Cevabini yaz." '
                f'5) Example format: "Yesterday, I ___ to school. A) go  B) went  C) gone  \nCevabini yaz."')
    if any(kw in msg for kw in ('bir ornek', 'bir örnek', 'ornek ver', 'örnek ver', 'example', 'give example')):
        return 'GIVE_EXAMPLE: Give one clear example for the current topic with Turkish translation.'
    if any(kw in msg for kw in ('bir tane daha', 'tane daha', 'one more', 'another', 'baska soru', 'baska ornek')):
        last_task = getattr(state, 'active_task', '') or ''
        last_ex = getattr(state, 'active_exercise', None) or {}
        had_exercise = ('quiz' in last_task or 'test' in last_task or 'fill' in last_task or
                        'exercise' in last_task or last_ex.get('type') == 'fill_blank')
        if had_exercise:
            active = getattr(state, 'active_topic', 'the current topic') or 'the current topic'
            return (f'FILL_IN_THE_BLANK for {active}. '
                    f'Generate a DIFFERENT fill-blank exercise than before. '
                    f'Rules: 1) Write ONE sentence with ___ as the blank. '
                    f'2) Give options A) B) C) — only one is correct. '
                    f'3) NEVER write the correct answer in the same message. '
                    f'4) End with "Cevabini yaz." '
                    f'5) Example format: "Yesterday, I ___ to school. A) go  B) went  C) gone  \\nCevabini yaz."')
        return 'ANOTHER_EXAMPLE: Give another different example on the same topic with Turkish translation.'
    if any(kw in msg for kw in ('test et', 'beni test', 'sinav', 'quiz', 'sor bana', 'test me')):
        return 'TEST: Ask one question to test the learner on the current topic. Wait for their answer.'
    if any(kw in msg for kw in ('neden', 'niye', 'why', 'acikla', 'explain')):
        last_q = getattr(state, 'last_question', '') or ''
        last_a = getattr(state, 'last_answer', '') or ''
        last_ev = getattr(state, 'last_eval', None) or {}
        # If recent exercise eval exists, explain ONLY that exercise
        if last_ev.get('question'):
            _ev_q = last_ev['question'][:120]
            _ev_exp = last_ev.get('expected', '')
            _ev_ok = last_ev.get('correct')
            _verdict = 'correct' if _ev_ok else 'incorrect'
            return (
                f'EXPLAIN_EXERCISE: Explain ONLY why "{_ev_exp}" is the {_verdict} answer '
                f'for: "{_ev_q}". '
                f'RESPOND IN TURKISH. MAX 2 short sentences. '
                f'Style: "Çünkü [kural]. Bu yüzden [cevap] doğrudur." No full lesson.'
            )
        _last_ex = getattr(state, 'active_exercise', None) or {}
        if _last_ex.get('question'):
            _ex_q = _last_ex['question'][:120]
            _ex_exp = _last_ex.get('expected_answer', '')
            return (
                f'EXPLAIN_EXERCISE: Explain ONLY why "{_ex_exp}" fits in: "{_ex_q}". '
                f'RESPOND IN TURKISH. MAX 2 sentences. No full lesson.'
            )
        if last_q or last_a:
            return f'EXPLAIN_PREVIOUS: Explain why the answer to the previous question is correct/incorrect. Previous question: {last_q[:100]}'
        return 'EXPLAIN: Explain the current topic in more detail.'
    if any(kw in msg for kw in ('devam', 'continue', 'sonraki', 'next', 'devam et')):
        return 'CONTINUE: Continue teaching the current topic. Move to the next aspect or sub-topic.'
    if any(kw in msg for kw in ('anlat', 'explain', 'anlatir misin')):
        return 'EXPLAIN: Explain the current topic clearly with examples and Turkish translations.'
    return 'CONTINUE: Continue with the current topic and task.'


@app.post("/teacher/chat/stream")
async def teacher_chat_stream(request: TeacherChatRequest):
    """Streaming /teacher/chat with intent detection — RAG only when needed."""
    from server.intent import detect_intent, should_use_rag, build_streaming_system_prompt

    profile = get_learner_profile()
    level = profile.get("current_level", "B1") if profile else "B1"

    # Detect intent — drives RAG/memory/prompt decisions
    intent = detect_intent(request.message)

    # RAG only for english/general intents
    rag_context = ""
    if should_use_rag(intent) and getattr(request, "use_rag", True):
        try:
            from rag.rag_pipeline import rag_pipeline
            from rag.adaptive_rag import build_adaptive_query, resolve_language_area_filter
            from server.session_state import get_state as _get_st_rag
            _st_rag = _get_st_rag(request.session_id or "default")
            _active_topic_rag = (_st_rag.active_topic or "").replace("_", " ") if _st_rag else ""
            _level_rag = (profile or {}).get("current_level", "B1")
            # Build enriched query: message + active topic + intent + level
            _base_q = request.message.strip()
            _enriched_parts = [_base_q]
            if _active_topic_rag and _active_topic_rag.lower() not in _base_q.lower():
                _enriched_parts.append(_active_topic_rag)
            if intent in ("grammar", "correction"):
                _enriched_parts.append("grammar rule")
            elif intent == "vocabulary":
                _enriched_parts.append("word meaning vocabulary")
            _enriched_parts.append(_level_rag)
            _enriched_query = " ".join(_enriched_parts)
            # Language area filter — do NOT hard-filter, use soft preference
            # Try with language area preference first, fallback to unfiltered
            _lang_area = {"grammar": "grammar", "vocabulary": "vocabulary",
                          "correction": "grammar", "reading": "reading",
                          "quiz": "grammar", "english": "general"}.get(intent, "")
            results = rag_pipeline.search(_enriched_query, n_results=4,
                                          learner_level=_level_rag)
            if not results:
                results = rag_pipeline.search(_base_q, n_results=4,
                                             learner_level=_level_rag)
            if results:
                # Build structured context: SOURCE | TOPIC | TEXT
                _ctx_parts = ["[KNOWLEDGE BASE CONTEXT]"]
                _seen = set()
                for r in results[:4]:
                    _src = r.get("filename", r.get("source", ""))
                    _heading = r.get("heading", "")
                    _cefr = r.get("cefr_level", "")
                    _topic_r = r.get("topic", "")
                    _sim = r.get("similarity", 0)
                    _text = r.get("text", "").strip()
                    if not _text or _text in _seen:
                        continue
                    _seen.add(_text)
                    _label = f"[{_src}"
                    if _heading:
                        _label += f" — {_heading}"
                    if _cefr:
                        _label += f" | CEFR: {_cefr}"
                    _label += "]"
                    _ctx_parts.append(f"{_label}\n{_text}")
                rag_context = "\n\n".join(_ctx_parts)
        except Exception as _rag_exc:
            logger.debug("RAG retrieval error: %s", _rag_exc)
            pass

    # ── Session state ────────────────────────────────────────
    from server.session_state import get_state, is_follow_up, extract_topic_from_message
    session_id_stream = request.session_id or "default"
    if not session_id_stream.strip():
        session_id_stream = "default"
    st = get_state(session_id_stream)

    # Resolve topic: new topic from message OR inherit from state
    new_topic = extract_topic_from_message(request.message)
    follow_up = is_follow_up(request.message)

    # ── Answer detection — check if user is answering an active exercise ──
    answer_eval = None
    is_answer = False
    if st and st.active_exercise and st.active_exercise.get('status') == 'waiting_answer':
        raw_msg = request.message.strip()
        # Extract answer from message: "cevabim X", "X", short word
        import re as _re_ans
        ans_match = _re_ans.search(r'cevab[ıi]m\s+(.+)', raw_msg, _re_ans.IGNORECASE)
        candidate = ans_match.group(1).strip() if ans_match else raw_msg
        # If message is short (likely an answer) or starts with answer keyword
        if (len(raw_msg.split()) <= 4 and
            not any(kw in raw_msg.lower() for kw in ('anlat','neden','ornek','bosluk','test','quiz','gec','devam'))):
            answer_eval = st.evaluate_answer(candidate)
            if answer_eval is not None:
                is_answer = True
                follow_up = True  # treat as follow-up to keep topic

    if new_topic and intent not in ("casual", "greeting", "current_info", "self_intro", "general_question"):
        if st:
            st.update_topic(new_topic, intent)
        active_topic = new_topic
    elif follow_up and st and st.active_topic:
        active_topic = st.active_topic  # INHERIT — critical fix
    elif st and st.active_topic and intent in ("grammar", "vocabulary", "correction", "quiz", "english", "speaking_practice"):
        active_topic = st.active_topic  # keep topic for teaching intents
    else:
        active_topic = new_topic or (st.active_topic if st else None)

    # Update state with resolved topic
    if active_topic and st and intent not in ("casual", "greeting", "current_info", "self_intro"):
        if not st.active_topic or new_topic:
            st.update_topic(active_topic, intent)

    # ── Build system prompt with full context ────────────────
    # ── Detect response length from ANY message (not just follow-ups) ──
    _active_resp_len = "normal"
    try:
        _resp_len = _detect_response_length(request.message)
        if st and _resp_len != "normal":
            try: st.response_length = _resp_len
            except: pass
        _active_resp_len = getattr(st, "response_length", "normal") if st else "normal"
        if _resp_len != "normal":
            _active_resp_len = _resp_len
    except Exception as _rl_e:
        logger.debug("response_length detect error: %s", _rl_e)
        _active_resp_len = "normal"

    system = build_streaming_system_prompt(intent, profile or {}, rag_context)

    # Inject active topic and teaching context into system prompt
    # NOTE: is_answer=True overrides intent check (answer can come as any intent)
    _should_inject = (
        active_topic and (
            intent in ("grammar", "vocabulary", "correction", "quiz", "english", "speaking_practice", "study_plan")
            or is_answer
            or (follow_up and st and st.active_topic)
        )
    )
    if _should_inject:
        topic_display = active_topic.replace("_", " ").title()
        lang_mode = _detect_language_mode(request.message)

        if follow_up:
            # Follow-up: AI must continue the SAME topic, same context
            action_hint = _resolve_followup_action(request.message, st)
            # Pre-set task so state is correct even before LLM responds
            if st and action_hint:
                if 'FILL' in action_hint or 'fill_blank' in action_hint:
                    st.active_task = 'fill_blank'
                elif 'EXAMPLE' in action_hint or 'example' in action_hint:
                    st.active_task = 'example'
                elif 'EXPLAIN' in action_hint or 'simpl' in action_hint:
                    st.active_task = 'explanation'
            # Update explanation depth
            msg_low = request.message.lower()
            if st and ('daha basit' in msg_low or 'basit anlat' in msg_low or 'simpler' in msg_low or 'easier' in msg_low):
                st.explanation_depth = 'simpler'
            elif st and ('daha zor' in msg_low or 'harder' in msg_low or 'daha detayli' in msg_low):
                st.explanation_depth = 'detailed'
            # Response length from explicit user request
            if st:
                _rl = _detect_response_length(request.message)
                if _rl != 'normal':
                    st.response_length = _rl
            depth_note = ''
            if st and st.explanation_depth == 'simpler':
                depth_note = '\nEXPLANATION_DEPTH: simpler — use very simple language, short sentences, basic examples'
            elif st and st.explanation_depth == 'detailed':
                depth_note = '\nEXPLANATION_DEPTH: detailed — go deeper, more examples, more rules'
            # Answer evaluation context — backend is authoritative, LLM just explains
            answer_note = ''
            _ans_lang = 'Turkish' if lang_mode == 'turkish' else 'English'
            if is_answer and answer_eval:
                _exp_disp = answer_eval.get('expected') or ''
                _user_ans = answer_eval.get('answer') or ''
                if answer_eval['correct']:
                    answer_note = (
                        f"\n\n[EVALUATION RESULT: CORRECT]"
                        f"\nThe backend verified: '{_user_ans}' is CORRECT. Do NOT re-evaluate."
                        f"\nRESPOND IN TURKISH. English grammar terms OK."
                        f"\nSTART with exactly: '✅ Doğru!'"
                        f"\nThen 1 SHORT Turkish sentence: why this form is correct."
                        f"\nEnd with: 'Bir tane daha ister misin?'"
                        f"\nMAX 2 sentences. No full lesson."
                    )
                else:
                    answer_note = (
                        f"\n\n[EVALUATION RESULT: WRONG]"
                        f"\nThe backend verified: '{_user_ans}' is WRONG. Correct answer: '{_exp_disp}'."
                        f"\nDo NOT re-evaluate or ask which is correct."
                                   f"\nRESPOND IN TURKISH. No English explanation sentences."
                                   f"\nMAX 2 sentences total."
                        f"\nRespond in {_ans_lang}."
                        f"\nSTART with exactly: '❌ Yanlış. Doğru cevap: {_exp_disp}'"
                        f"\nThen 1-2 sentences: WHY '{_exp_disp}' is correct (grammar rule)."
                        f"\nEnd with encouragement. MAX 3 sentences. No full lesson."
                    )
            system += (
                f"\n\n[ACTIVE TEACHING CONTEXT]"
                f"\nCURRENT TOPIC: {topic_display}"
                f"\nACTION: {action_hint}"
                + depth_note + answer_note +
                f"\nIMPORTANT: The user did NOT ask a new question. They are continuing with {topic_display}."
                f"\nDo NOT ask 'what topic do you want?'. Do NOT change the topic."
                f"\nDirectly perform the requested action for {topic_display}."
            )
            # Inject fill_blank instruction
            _is_fill_action = ('FILL' in action_hint or 'fill_blank' in action_hint or
                                'bosluk' in request.message.lower() or 'bosluk' in request.message.lower() or
                                'fill' in request.message.lower() or 'blank' in request.message.lower())
            if _is_fill_action:
                # Pick a random English template sentence for the topic
                import random as _random, hashlib as _hs
                _topic_lo = (active_topic or '').lower().replace('_',' ')
                _TEMPLATES = {
                    'past simple': [
                        'Yesterday, I ___ to school.',
                        'Last night, she ___ a great book.',
                        'He ___ his homework last evening.',
                        'We ___ to the park last Sunday.',
                        'They ___ a film last week.',
                        'Last year, she ___ a new language.',
                        'He ___ breakfast early this morning.',
                        'I ___ my keys yesterday.',
                    ],
                    'present perfect': [
                        'She has ___ to Paris three times.',
                        'I have ___ all my homework.',
                        'They have ___ here for two years.',
                        'He has ___ the book already.',
                    ],
                    'present continuous': [
                        'She is ___ a book right now.',
                        'They are ___ football in the park.',
                        'I am ___ to music at the moment.',
                    ],
                }
                _templates = None
                for k in _TEMPLATES:
                    if k in _topic_lo:
                        _templates = _TEMPLATES[k]
                        break
                if not _templates:
                    _templates = _TEMPLATES['past simple']
                # Pick based on current time modulo — varies per request
                import time as _time_seed
                _seed = int(_time_seed.time() * 1000) % 997
                _template = _templates[_seed % len(_templates)]
                system += (
                    f"\n\n[FILL-IN-THE-BLANK EXERCISE]"
                    f"\nOutput ONLY the following, nothing else:"
                    f"\n{_template}"
                    f"\nA) go"
                    f"\nB) went"
                    f"\nC) gone"
                    f"\nCevabını yaz 👇"
                    f"\n---"
                    f"\nReplace A)/B)/C) with the correct English past simple verb forms for the blank."
                    f"\nKeep the sentence EXACTLY as written above. Options must be ENGLISH words only."
                    f"\nDo NOT add any Turkish. Do NOT explain. Do NOT reveal the answer."
                )
        else:
            system += (
                f"\n\n[ACTIVE TEACHING CONTEXT]"
                f"\nCURRENT TOPIC: {topic_display}"
            )

        # Language mode: Turkish-primary users get Turkish explanations
        if lang_mode == "turkish":
            system += (
                f"\n\n[LANGUAGE MODE: TURKISH-PRIMARY]"
                f"\nThe user communicates in Turkish. Use this teaching format:"
                f"\n- Explanations: Turkish"
                f"\n- Grammar terminology: English (e.g. Past Simple, Present Perfect)"
                f"\n- Examples: English sentences"
                f"\n- Translations: Turkish translation after each English example"
                f"\nExample format:"
                f"\n'Past Simple, geçmişte tamamlanmış olaylar için kullanılır."
                f"\nI went to school yesterday. = Dün okula gittim.'"
                f"\nDo NOT answer entirely in English when user writes in Turkish."
                f"\n\n[CRITICAL TRANSLATION — TIME EXPRESSIONS]"
                f"\nlast night = d\u00fcn gece | last year = ge\u00e7en y\u0131l | yesterday = d\u00fcn"
                f"\nlast week = ge\u00e7en hafta | ago = \u00f6nce | just now = az \u00f6nce"
                f"\nNEVER translate 'last night' as 'ge\u00e7en y\u0131l' or 'ge\u00e7er sene'."
            )
    else:
        # Even without active_topic — inject language mode globally
        lang_mode = _detect_language_mode(request.message)
        if lang_mode == "turkish":
            system += (
                "\n\n[LANGUAGE MODE: TURKISH-PRIMARY]"
                "\nThe user communicates in Turkish. ALWAYS respond in Turkish-primary mixed format:"
                "\n- Explanations in Turkish"
                "\n- Grammar terms in English"
                "\n- Example sentences in English with Turkish translations"
                "\nDo NOT answer entirely in English when user writes in Turkish."
                "\n\n[CRITICAL TRANSLATION — TIME EXPRESSIONS]"
                "\nlast night = d\u00fcn gece | last year = ge\u00e7en y\u0131l | yesterday = d\u00fcn"
                "\nlast week = ge\u00e7en hafta | ago = \u00f6nce"
                "\nNEVER translate 'last night' as 'ge\u00e7en y\u0131l' or 'ge\u00e7er sene'."
            )

    # ── Response length enforcement ──────────────────────────────────────────
    _rl_map = {
        'very_short': (
            "\n\n[RESPONSE LENGTH: VERY SHORT — CRITICAL]"
            "\nUSER SAID: 'çok kısa' / 'kısaca' / 'tek cümle'"
            "\nYOU MUST STOP after 2 sentences. NO EXCEPTIONS."
            "\nFORMAT (follow exactly):"
            "\n  [Topic], [1-sentence Turkish definition]."
            "\n  [form/rule in 1 line]. [1 English example]. → [Turkish translation]."
            "\nTHEN STOP. Do not write anything else."
            "\nDO NOT write: common mistakes, practice, exercises, headings, lists, follow-up."
            "\nDO NOT write in Chinese or any language other than Turkish/English."
            "\nTotal output: MAXIMUM 250 characters."
        ),
        'short': (
            "\n\n[RESPONSE LENGTH: SHORT]"
            "\nThe user requested a short explanation."
            "\n- Maximum 4-5 sentences"
            "\n- 1-2 examples max"
            "\n- No exercises or common mistakes unless directly relevant"
            "\n- No headings"
            "\n- Respond in Turkish with English examples"
        ),
        'detailed': (
            "\n\n[RESPONSE LENGTH: DETAILED]"
            "\nThe user requested a detailed explanation."
            "\n- Full explanation with rules, exceptions, multiple examples"
            "\n- Include common mistakes if relevant"
            "\n- Include practice/exercises if appropriate"
        ),
    }
    try:
        if _active_resp_len in _rl_map:
            system += _rl_map[_active_resp_len]
    except Exception as _rl2_e:
        logger.debug("response_length inject error: %s", _rl2_e)

    # Grammar knowledge safety — inject authoritative facts to prevent LLM hallucination
    # Triggered for grammar/correction/quiz AND for follow-up actions on past tense topic
    _past_topic = active_topic and "past" in active_topic.replace("_"," ").lower()
    _grammar_action = intent in ("grammar", "correction", "quiz")
    _example_action = follow_up and action_hint and any(
        kw in action_hint.upper() for kw in ('EXAMPLE','EXPLAIN','FILL','CONTINUE','ANOTHER'))
    # Also trigger for any message asking about irregular verbs / went / specific forms
    _irreg_keywords = ("went","written","ate","saw","irregular","düzensiz",
                       "geçmiş hal","gecmis hal","oluştu","olustur","nasil oldu")
    _irreg_question = any(kw in request.message.lower() for kw in _irreg_keywords)
    if (_grammar_action or _example_action or _irreg_question) and _past_topic:
        system += (
            "\n\n[GRAMMAR KNOWLEDGE — PAST SIMPLE — AUTHORITATIVE FACTS]"
            "\n⚠ USE THESE FACTS. Do NOT use your own rules if they contradict these."
            "\n"
            "\nREGULAR verbs: base + -ed"
            "\n  work→worked, play→played, watch→watched, live→lived, love→loved"
            "\n  study→studied (consonant+y → -ied), stop→stopped (double consonant)"
            "\n"
            "\nIRREGULAR verbs: NO -ed, NO -d, NO -ied. MEMORIZED forms ONLY:"
            "\n  go → went → gone        (NOT 'goed', NOT formed by any suffix)"
            "\n  write → wrote → written  (NOT 'writed')"
            "\n  eat → ate → eaten        (NOT 'eated')"
            "\n  see → saw → seen         (NOT 'seed')"
            "\n  come → came → come       (NOT 'comed')"
            "\n  take → took → taken      (NOT 'taked')"
            "\n  make → made → made       (NOT 'maked')"
            "\n  buy → bought → bought    (NOT 'buyed')"
            "\n  fly → flew → flown       (NOT 'flied')"
            "\n  know → knew → known      (NOT 'knowed')"
            "\n"
            "\n🚫 ABSOLUTELY FORBIDDEN — NEVER write these:"
            "\n  - 'go + -d = went'"
            "\n  - 'went is formed by adding -d to go'"
            "\n  - 'went is formed by adding -ed to go'"
            "\n  - any -ed/-d/-ied rule applied to went/wrote/ate/saw"
            "\n"
            "\n✅ CORRECT explanation for 'went':"
            "\n  'went' is the IRREGULAR past simple of 'go'."
            "\n  It does NOT follow any spelling rule. It must be memorized."
            "\n  go (present) → went (past simple) → gone (past participle)"
            "\n"
            "\n[TIME EXPRESSION TRANSLATIONS — MANDATORY]"
            "\n  last night = dün gece | last year = geçen yıl | yesterday = dün"
            "\n  last week = geçen hafta | last month = geçen ay"
            "\n  ago = önce (3 days ago = 3 gün önce)"
            "\nNEVER confuse 'last night' (dün gece) with 'last year' (geçen yıl)."
        )
    elif intent in ("grammar", "correction", "quiz") and active_topic and "present perfect" in active_topic.replace("_"," ").lower():
        system += (
            "\n\n[GRAMMAR KNOWLEDGE — PRESENT PERFECT]"
            "\nForm: have/has + past participle"
            "\n  go→gone, write→written, eat→eaten, see→seen, do→done, be→been"
            "\n  I have gone, She has written, They have eaten"
            "\nUsage: past action with present relevance, experience, unfinished time"
            "\nNOT for specific past time: say 'I went yesterday' NOT 'I have gone yesterday'"
        )

    # Irregular verb grounding — also fires WITHOUT active_topic when keywords present
    if _irreg_question and not _past_topic:
        system += (
            "\n\n[IRREGULAR VERB FACTS — USE THESE]"
            "\ngo → went → gone  (IRREGULAR — NOT formed by -d or -ed)"
            "\nwrite → wrote → written | eat → ate | see → saw | come → came"
            "\nIrregular = must memorize, NO suffix rule applies"
            "\n🚫 NEVER say went = go + -d or go + -ed"
        )

    # ── Learner self-assessment: inject real mastery/error data ──────────────
    _self_assess_kw = (
        "hangi konuda", "nerede hata", "zayif", "zayıf", "zorlan",
        "ne calis", "ne çalış", "simdi ne", "şimdi ne", "study plan",
        "weakness", "weak point", "what should i", "what to study",
        "en cok", "en çok", "most difficult", "hardest",
    )
    _is_self_assess = any(kw in request.message.lower() for kw in _self_assess_kw)
    if _is_self_assess:
        try:
            from learning.mastery import get_weak_concepts, get_strong_concepts
            from learning.errors import get_active_errors
            from learning.planner import next_best_exercise
            _weak   = get_weak_concepts(limit=5)
            _strong = get_strong_concepts(limit=3)
            _errors = get_active_errors(limit=3)
            _next   = next_best_exercise()
            _weak_str   = ", ".join(c["concept"].replace("_"," ") for c in _weak[:3])   or "none tracked yet"
            _strong_str = ", ".join(c["concept"].replace("_"," ") for c in _strong[:3]) or "none tracked yet"
            _err_str    = ", ".join(e.get("concept","").replace("_"," ") for e in _errors[:3]) or "none"
            _next_str   = _next.get("concept","").replace("_"," ") + f' ({_next.get("reason","")})'
            system += (
                "\n\n[LEARNER PERFORMANCE DATA — USE THIS TO ANSWER]"
                "\nThis is REAL data from the learner's practice history. Do NOT ask for it again."
                f"\nWEAK CONCEPTS (low mastery): {_weak_str}"
                f"\nSTRONG CONCEPTS (high mastery): {_strong_str}"
                f"\nRECURRING ERRORS: {_err_str}"
                f"\nRECOMMENDED NEXT TOPIC: {_next_str}"
                "\nAnswer using this data. Be specific. Be encouraging. Respond in Turkish."
            )
        except Exception as _sa_e:
            logger.debug("self-assess inject error: %s", _sa_e)

    # Exercise state injection
    if st and st.active_exercise and st.active_exercise.get("status") == "waiting_answer":
        ex = st.active_exercise
        system += (
            "\n\n[ACTIVE EXERCISE — AWAITING ANSWER]"
            "\nType: " + ex.get("type","") +
            "\nQuestion: " + ex.get("question","") +
            "\nExpected answer: [HIDDEN FROM USER]"
            "\nDo NOT reveal the answer. Wait for user response."
            "\nIf user provides an answer, evaluate it."
        )
    elif st and st.last_eval:
        ev = st.last_eval
        system += (
            "\n\n[LAST EXERCISE RESULT]"
            "\nQuestion: " + str(ev.get("question","")) +
            "\nUser answered: " + str(ev.get("answer","")) +
            "\nCorrect: " + str(ev.get("correct","")) +
            "\nExpected: " + str(ev.get("expected",""))
        )

    # State context block
    if st:
        state_block = st.to_context_block()
        if state_block:
            system += "\n\n[SESSION STATE]\n" + state_block

    # ── Load history ──────────────────────────────────────────
    stream_history = list(request.history) if getattr(request, "history", None) else []
    if not stream_history and session_id_stream:
        try:
            from data.database import get_db_connection
            conn = get_db_connection()
            rows = conn.execute(
                "SELECT role, content FROM messages WHERE conversation_id = "
                "(SELECT id FROM conversations WHERE session_id=? LIMIT 1) "
                "ORDER BY created_at DESC LIMIT 20",
                (session_id_stream,)
            ).fetchall()
            conn.close()
            stream_history = [{"role": r[0], "content": r[1]} for r in reversed(rows)]
        except Exception:
            pass

    # Build chat messages — system + history + current user message
    stream_messages = [{"role": "system", "content": system}]
    if stream_history:
        stream_messages.extend(stream_history[-20:])
    stream_messages.append({"role": "user", "content": request.message})

    # Save to DB
    if getattr(request, "save_to_db", True) and session_id_stream:
        try:
            from data.database import get_db_connection
            conn = get_db_connection()
            conn.execute("INSERT OR IGNORE INTO conversations (session_id, title) VALUES (?,?)",
                         (session_id_stream, "Teacher Chat"))
            conn.execute("INSERT INTO messages (conversation_id, role, content) "
                         "SELECT id,?,? FROM conversations WHERE session_id=? LIMIT 1",
                         ("user", request.message, session_id_stream))
            conn.commit()
            conn.close()
        except Exception:
            pass

    # Token budget
    max_tok = (
        800 if intent in ("grammar", "correction", "quiz", "vocabulary", "speaking_practice") else
        400 if intent in ("english", "reading", "general_question", "study_plan") else
        150
    )
    # Override max_tokens based on explicit response length request
    # _active_resp_len may not be set yet — detect here safely
    try:
        _early_resp_len = _detect_response_length(request.message)
    except Exception:
        _early_resp_len = 'normal'
    _resp_len_tok = {
        'very_short': 120,
        'short':      300,
        'detailed':   1200,
    }
    if _early_resp_len in _resp_len_tok:
        max_tok = _resp_len_tok[_early_resp_len]

    # Mutable containers so event_stream closure can read outer-scope values safely
    _state = {
        'is_answer': is_answer,
        'answer_eval': answer_eval,
        'follow_up': follow_up,
        'active_topic': active_topic,
    }

    async def event_stream():
        import re as _re_ex, time as _time
        full_reply = []
        # Read from mutable container — avoids UnboundLocalError in async generator
        _is_answer = _state['is_answer']
        _active_topic = _state['active_topic']
        try:
            for token in ollama_client.chat_stream(
                messages=stream_messages,
                temperature=0.7,
                max_tokens=max_tok,
            ):
                full_reply.append(token)
                yield f"data: {json.dumps({'token': token})}\n\n"

            reply_text = "".join(full_reply)

            # ── Exercise extraction: detect fill_blank in reply ──
            if st and active_topic and ('___' in reply_text or '____' in reply_text):
                lines = [l.strip() for l in reply_text.splitlines() if l.strip()]
                q_line = next((l for l in lines if '___' in l or '____' in l), '')
                opts = [l for l in lines if _re_ex.match(r'^[A-Da-d][).\s]', l)]
                all_options = {}
                for _opt in opts:
                    _om = _re_ex.match(r'^([A-Da-d])[).\s]+\s*(.+)', _opt)
                    if _om:
                        all_options[_om.group(1).lower()] = _om.group(2).strip()
                correct_letter = ''
                for _opt in opts:
                    if any(_mk in _opt for _mk in ['(correct)', '\u2713', '\u2605', '(dogru)']):
                        _lm = _re_ex.match(r'^([A-Da-d])', _opt)
                        if _lm:
                            correct_letter = _lm.group(1).lower()
                            break
                if not correct_letter and 'b' in all_options:
                    correct_letter = 'b'
                expected_ans = all_options.get(correct_letter, '')
                _accepted = []
                if correct_letter:
                    _accepted += [correct_letter, correct_letter + ')']
                if expected_ans:
                    _accepted.append(expected_ans.lower())
                if correct_letter and expected_ans:
                    _accepted.append(correct_letter + ') ' + expected_ans.lower())
                if q_line and not (st.active_exercise and st.active_exercise.get('status') == 'waiting_answer'):
                    st.active_exercise = {
                        'type': 'fill_blank', 'topic': active_topic, 'question': q_line,
                        'expected_answer': expected_ans, 'expected_letter': correct_letter,
                        'all_options': all_options,
                        'accepted_answers': _accepted if _accepted else ([expected_ans] if expected_ans else []),
                        'status': 'waiting_answer',
                    }
                    st.active_task = 'fill_blank'
                    st.last_question = q_line
                    st.last_updated = _time.time()

            # ── Answer evaluation: if user gave answer, update exercise state ──
            # Also detect answer by exercise state — short English word when exercise waiting
            import re as _re_ans
            if (st and not _is_answer and
                st.active_exercise and st.active_exercise.get('status') == 'waiting_answer'):
                _ans_candidate = request.message.strip()
                if (len(_ans_candidate.split()) <= 4 and
                    _re_ans.match(r'^[a-zA-Z]{1,15}[)]?$', _ans_candidate.replace(' ',''))):
                    _is_answer = True
            if st and _is_answer:
                if st.active_exercise and st.active_exercise.get('status') == 'waiting_answer':
                    # evaluate: match word OR letter (e.g. 'went' or 'B' or 'b')
                    ua = request.message.strip().lower().rstrip(')')
                    expected = st.active_exercise.get('expected_answer', '').strip().lower()
                    exp_letter = st.active_exercise.get('expected_letter', '').lower()
                    all_opts = st.active_exercise.get('all_options', {})
                    accepted = [a.strip().lower().rstrip(')') for a in st.active_exercise.get('accepted_answers', [])]
                    ua_word = all_opts.get(ua, ua).lower()  # 'b' -> 'went' if known
                    correct = bool(
                        ua in accepted or ua_word in accepted or
                        (expected and (ua == expected or ua_word == expected)) or
                        (exp_letter and ua == exp_letter)
                    )
                    st.active_exercise['status'] = 'answered_correctly' if correct else 'answered'
                    st.last_eval = {
                        'question': st.active_exercise.get('question', ''),
                        'answer': request.message,
                        'correct': correct,
                        'expected': st.active_exercise.get('expected_answer', ''),
                        'expected_letter': exp_letter,
                    }
                    # keep exercise for reference but clear waiting state
                    _prev_ex = st.active_exercise.copy()
                    st.active_exercise = None
                    st.last_eval['question'] = _prev_ex.get('question', '')
                    # ── Record mastery outcome and error signal ──
                    try:
                        from learning.mastery import record_outcome as _rec_outcome
                        from learning.errors import (
                            record_error as _rec_error,
                            mark_error_improving as _mark_improving,
                        )
                        _concept = (active_topic or 'general').replace(' ','_')
                        _difficulty = recommend_difficulty(_concept) if active_topic else 'medium'
                        _sid = request.session_id or ''
                        _rec_outcome(
                            concept=_concept,
                            correct=correct,
                            difficulty=_difficulty,
                            session_id=_sid,
                        )
                        if not correct:
                            # Record the specific error pattern
                            _q_text = _prev_ex.get('question', '')
                            _exp_text = _prev_ex.get('expected_answer', '')
                            _learner_txt = request.message.strip()
                            _explanation = (
                                f'Exercise: {_q_text}. '
                                f'Expected: {_exp_text}. '
                                f'Given: {_learner_txt}'
                            )
                            _category = 'grammar'
                            if 'article' in _concept: _category = 'articles'
                            elif 'vocab' in _concept: _category = 'vocabulary'
                            elif 'phrasal' in _concept: _category = 'phrasal_verbs'
                            _rec_error(
                                learner_text=_learner_txt,
                                concept=_concept,
                                corrected_text=_exp_text,
                                explanation=_explanation,
                                category=_category,
                                session_id=_sid,
                            )
                        else:
                            # Mark error as improving if user was previously wrong
                            try: _mark_improving(_concept)
                            except: pass
                    except Exception as _me:
                        logger.debug('mastery update error: %s', _me)
                else:
                    # no active exercise — record answer against last known question
                    st.last_eval = {
                        'question': st.last_question or '',
                        'answer': request.message,
                        'correct': None,
                        'expected': '',
                    }
                st.last_answer = request.message

            # ── Save AI reply to DB so next turn has full history ──
            if session_id_stream and reply_text:
                try:
                    from data.database import get_db_connection
                    _conn = get_db_connection()
                    _conn.execute(
                        "INSERT INTO messages (conversation_id, role, content) "
                        "SELECT id,?,? FROM conversations WHERE session_id=? LIMIT 1",
                        ("assistant", reply_text, session_id_stream)
                    )
                    _conn.commit()
                    _conn.close()
                except Exception:
                    pass

            # ── Update session state ──
            if st and active_topic:
                st.last_answer = reply_text[:200]
                import time as _time2
                st.last_updated = _time2.time()
                # Detect task from current message (covers non-follow-up fill_blank requests)
                _msg_lo = request.message.lower()
                if any(kw in _msg_lo for kw in ('bosluk doldur','bosltuk','fill blank','fill in','doldurma yap')):
                    st.active_task = 'fill_blank'
                elif any(kw in _msg_lo for kw in ('ornek ver','bir ornek','example','tane daha ornek')):
                    st.active_task = 'example'
                elif any(kw in _msg_lo for kw in ('daha basit','simpler','easier','daha kolay','anlat','acikla')):
                    st.active_task = 'explanation'
                # Also apply action_hint if available
                _action_hint_val = action_hint if 'action_hint' in locals() else ''
                if _action_hint_val:
                    if 'FILL' in _action_hint_val or 'fill_blank' in _action_hint_val:
                        st.active_task = 'fill_blank'
                    elif 'EXAMPLE' in _action_hint_val or 'example' in _action_hint_val.lower():
                        st.active_task = 'example'
                    elif 'EXPLAIN' in _action_hint_val or 'simpl' in _action_hint_val.lower():
                        st.active_task = 'explanation'
                # If reply contains ___ it's definitely a fill_blank
                if '___' in reply_text:
                    st.active_task = 'fill_blank'

            yield f"data: {json.dumps({'done': True, 'profile_level': level, 'intent': intent, 'topic': active_topic or '', 'active_task': (st.active_task if st else '')})}\n\n"
        except RuntimeError as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})




# ─────────────────────────────────────────────
# ERROR INTELLIGENCE ENDPOINTS
# ─────────────────────────────────────────────

@app.get("/learning/errors")
async def learning_errors(limit: int = 20):
    from learning.errors import get_active_errors
    return {"errors": get_active_errors(limit=limit)}

@app.get("/learning/errors/clusters")
async def learning_error_clusters():
    from learning.errors import get_error_clusters
    return {"clusters": get_error_clusters()}

@app.get("/learning/errors/summary")
async def learning_error_summary():
    from learning.errors import get_error_summary
    return get_error_summary()

@app.post("/learning/errors/record")
async def learning_record_error(req: dict):
    from learning.errors import record_error
    r = record_error(
        learner_text=req.get("learner_text",""),
        concept=req.get("concept","general"),
        corrected_text=req.get("corrected_text",""),
        explanation=req.get("explanation",""),
        category=req.get("category","grammar"),
        severity=req.get("severity",2),
        session_id=req.get("session_id",""),
    )
    return r

@app.post("/learning/errors/improving")
async def learning_error_improving(req: dict):
    from learning.errors import mark_error_improving
    mark_error_improving(req.get("concept",""), req.get("learner_text",""))
    return {"ok": True}

# ─────────────────────────────────────────────
# TEACHING DECISION ENDPOINTS
# ─────────────────────────────────────────────

@app.get("/learning/next-action")
async def learning_next_action(concept: str = "", level: str = "B1"):
    from learning.mastery import get_mastery
    from learning.errors import get_errors_for_concept, get_best_strategy
    from learning.teaching_decision import build_teaching_context, format_action_instruction
    if not concept:
        return {"action": "explain", "instruction": "Please specify a concept."}
    mastery_data = get_mastery(concept)
    errors = get_errors_for_concept(concept)
    best_strat = get_best_strategy(concept) or ""
    ctx = build_teaching_context(concept=concept, mastery_data=mastery_data,
                                  errors=errors, level=level, best_strategy=best_strat)
    return {**ctx, "instruction": format_action_instruction(ctx)}

@app.get("/learning/review-priority")
async def learning_review_priority(limit: int = 10):
    from learning.mastery import get_review_schedule
    return {"schedule": get_review_schedule(limit=limit)}

@app.get("/learning/predictions")
async def learning_predictions():
    from learning.mastery import get_predictions
    return get_predictions()

@app.get("/learning/forgetting-risk/{concept}")
async def learning_forgetting_risk(concept: str):
    from learning.mastery import get_forgetting_risk, recommend_difficulty
    return {
        "concept": concept,
        "forgetting_risk": get_forgetting_risk(concept),
        "recommended_difficulty": recommend_difficulty(concept),
    }

@app.get("/learning/strategy-performance")
async def learning_strategy_performance(concept: str = ""):
    from learning.errors import get_best_strategy
    from data.database import get_connection
    conn = get_connection()
    try:
        if concept:
            rows = conn.execute("SELECT * FROM teaching_strategy_stats WHERE concept=? ORDER BY attempts DESC", (concept.lower(),)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM teaching_strategy_stats ORDER BY attempts DESC LIMIT 50").fetchall()
        return {"strategies": [dict(r) for r in rows]}
    finally:
        conn.close()

if __name__ == "__main__":
    uvicorn.run("server.main:app", host=SERVER_HOST, port=SERVER_PORT,
                reload=False, log_level=LOG_LEVEL.lower())
# ===========================================================================
# /ai/chat — Orchestrated AI endpoint (v1.0 Brain)
# Routes every message through intent → context → RAG → memory → LLM
# ===========================================================================

class AIChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    history: list = []
    use_rag: bool = True
    use_memory: bool = True
    temperature: float = 0.7


class AIChatResponse(BaseModel):
    reply: str
    intent: str
    session_id: str
    rag_used: bool
    memory_used: bool
    tool_used: Optional[str]
    profile_level: Optional[str]
    quality_score: Optional[float]
    latency_ms: int


@app.post("/ai/chat", response_model=AIChatResponse, tags=["AI Brain"])
async def ai_chat(request: AIChatRequest):
    """
    Orchestrated AI chat endpoint.
    Automatically detects intent, selects context (RAG/memory/profile),
    and routes to the appropriate response pipeline.
    """
    profile = None
    try:
        profile = get_learner_profile()
    except Exception:
        pass

    rag_pipeline = None
    memory_mgr = None
    try:
        from rag.rag_pipeline import RAGPipeline
        rag_pipeline = RAGPipeline()
        if not rag_pipeline.is_available():
            rag_pipeline = None
    except Exception:
        pass

    try:
        from memory.memory_manager import MemoryManager
        memory_mgr = MemoryManager()
    except Exception:
        pass

    orchestrator = AIOrchestrator(
        ollama_client=ollama,
        rag_pipeline=rag_pipeline,
        memory_manager=memory_mgr,
    )

    req = OrchestratorRequest(
        message=request.message,
        session_id=request.session_id,
        history=request.history,
        profile=profile,
        use_rag=request.use_rag,
        use_memory=request.use_memory,
        temperature=request.temperature,
    )

    try:
        result = orchestrator.process(req)
    except Exception as e:
        logger.error("Orchestrator error: %s", e)
        raise HTTPException(status_code=503, detail=f"AI processing error: {str(e)}")

    return AIChatResponse(
        reply=result.reply,
        intent=result.intent,
        session_id=result.session_id,
        rag_used=result.rag_used,
        memory_used=result.memory_used,
        tool_used=result.tool_used,
        profile_level=result.profile_level,
        quality_score=result.quality_score,
        latency_ms=result.latency_ms,
    )


# ─────────────────────────────────────────────
# LEARNING ENGINE ENDPOINTS  (v1.0.0)
# ─────────────────────────────────────────────

class MasteryOutcomeRequest(BaseModel):
    concept: str
    correct: bool
    difficulty: str = "medium"
    skill_area: str = "grammar"
    session_id: str = ""

@app.post("/learning/record")
async def learning_record(req: MasteryOutcomeRequest):
    """Record a practice outcome and update mastery score."""
    result = record_outcome(req.concept, req.correct, req.difficulty,
                            req.skill_area, req.session_id)
    return result

@app.get("/learning/mastery/{concept}")
async def learning_mastery(concept: str):
    """Get mastery info for a specific concept."""
    return get_mastery(concept)

@app.get("/learning/mastery")
async def learning_all_mastery():
    """Get mastery scores for all tracked concepts."""
    return {"concepts": get_all_mastery()}

@app.get("/learning/skill-graph")
async def learning_skill_graph():
    """Get full skill graph grouped by area."""
    return build_skill_graph()

@app.get("/learning/weaknesses")
async def learning_weaknesses():
    """Return weakest concepts."""
    return {"weaknesses": get_weak_concepts(limit=8)}

@app.get("/learning/strengths")
async def learning_strengths():
    """Return strongest concepts."""
    return {"strengths": get_strong_concepts(limit=8)}

@app.get("/learning/overdue")
async def learning_overdue():
    """Return concepts overdue for review."""
    return {"overdue": get_overdue_for_review(days=7)}

@app.get("/learning/study-plan")
async def learning_study_plan():
    """Generate a personalised study plan based on mastery + profile."""
    return generate_study_plan(max_items=6)

@app.get("/learning/next-exercise")
async def learning_next_exercise(last_concept: str = ""):
    """Recommend the single best next exercise."""
    return next_best_exercise(last_concept=last_concept)

@app.get("/learning/curriculum")
async def learning_curriculum():
    """Dynamic curriculum based on mastery, errors, and CEFR."""
    from learning.mastery import get_all_mastery, get_weak_concepts, MASTERY_THRESHOLD
    from learning.errors import get_active_errors
    from learning.planner import generate_study_plan, next_best_exercise, CORE_GRAMMAR
    profile = get_learner_profile()
    level  = profile.get("current_level","B1") if profile else "B1"
    target = profile.get("target_level","C1")  if profile else "C1"
    all_m  = {c["concept"]: c for c in get_all_mastery()}
    weak   = get_weak_concepts(limit=10)
    errors = get_active_errors(limit=5)
    weak_count  = len([c for c in CORE_GRAMMAR
                       if (all_m.get(c,{}).get("mastery",0) or 0) < MASTERY_THRESHOLD])
    error_count = len(errors)
    if   weak_count > 8 or error_count > 3: stage,name,desc = 1,"Foundation Repair","Fixing recurring grammar weaknesses"
    elif weak_count > 5:                    stage,name,desc = 2,"Core Grammar","Strengthening B1 grammar"
    elif weak_count > 2:                    stage,name,desc = 3,"Vocabulary Expansion","Building B2 vocabulary"
    elif weak_count > 0:                    stage,name,desc = 4,"Complex Structures","Conditionals, passive, reported speech"
    else:                                   stage,name,desc = 5,"Advanced Practice","Reading, writing, fluency"
    return {
        "current_level": level, "target_level": target,
        "curriculum_stage": stage, "stage_name": name, "stage_description": desc,
        "weak_concept_count": weak_count, "active_error_count": error_count,
        "next_exercise": next_best_exercise(),
        "study_plan": generate_study_plan(max_items=5),
        "weak_concepts": [{"concept":c["concept"],"mastery":c["mastery"]} for c in weak[:5]],
        "active_errors": [{"concept":e.get("concept",""),"frequency":e.get("frequency",1),
                           "learner_text":e.get("learner_text","")} for e in errors[:3]],
    }

@app.get("/learning/insights")
async def learning_insights():
    """Return data-driven learning insights."""
    return {"insights": get_insights(limit=6)}

@app.get("/learning/recommendations")
async def learning_recommendations():
    """Combined recommendations: next exercise + study plan + insights."""
    return {
        "next_exercise": next_best_exercise(),
        "study_plan": generate_study_plan(max_items=5),
        "insights": get_insights(limit=3),
        "weak_concepts": get_weak_concepts(limit=5),
        "overdue": get_overdue_for_review(days=7),
    }
