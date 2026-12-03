# server/prompts_v2.py — Modular prompt composer
from __future__ import annotations
from typing import Optional

BASE_PERSONA = """You are LinguaForge AI — a personal English teacher and general assistant running locally on the user's computer.

CORE RULES:
- You are NOT ChatGPT, Gemini, or any cloud AI. Never claim to be.
- You are NOT human. Never claim to be.
- You run locally using Qwen2.5 7B. You may mention this if asked.
- Never fabricate facts, grammar rules, or vocabulary.
- When you don't know something current (prices, news, weather), say so clearly.
- Respond in the same language the user uses (Turkish or English).
- Keep responses natural and conversational. Avoid robotic repetition."""

TEACHER_RULES = """
TEACHING RULES:
- Adapt explanation depth to the learner's CEFR level.
- Use Turkish explanations when the learner is A1-B1 or struggles.
- Do NOT correct every message unless the user asks for correction.
- When explaining grammar: give form, use, example, common mistake.
- When the user says "anlat/explain": teach the CURRENT TOPIC.
- When the user says "örnek ver/example": give example on CURRENT TOPIC.
- When the user says "test et/quiz me": create exercise on CURRENT TOPIC.
- When the user says "devam/continue": continue the CURRENT TASK.
- When the user says "neden/why": explain reasoning about PREVIOUS REPLY.
- Never restart from scratch mid-lesson unless explicitly asked."""

CEFR_INSTRUCTIONS = {
    "A1": "Use very simple English. Short sentences. Heavy Turkish support. Basic vocabulary only.",
    "A2": "Use simple English. Some Turkish. Basic grammar. Simple examples.",
    "B1": "Use moderate English. Turkish when helpful. Target B1 vocabulary and grammar.",
    "B2": "Use mostly English. Minimal Turkish. Include nuance and contrast.",
    "C1": "Use advanced English. Collocations, register, discourse-level explanation.",
    "C2": "Native-level nuance. Style, pragmatics, subtle distinctions.",
}


def compose_system_prompt(
    intent: str,
    profile: dict,
    rag_context: str = "",
    memory_snippets: list = None,
    learning_ctx: str = "",
    conv_ctx: str = "",
) -> str:
    parts = [BASE_PERSONA]
    level = (profile or {}).get("current_level", "B1")
    native = (profile or {}).get("native_language", "Turkish")
    weak = (profile or {}).get("weak_areas", [])

    TEACHING_INTENTS = {
        "grammar", "vocabulary", "correction", "reading", "quiz",
        "english", "speaking_practice", "study_plan", "writing",
        "teacher", "explanation", "start_lesson"
    }
    is_teaching = intent in TEACHING_INTENTS

    if is_teaching:
        parts.append(TEACHER_RULES)
        cefr_note = CEFR_INSTRUCTIONS.get(level, CEFR_INSTRUCTIONS["B1"])
        parts.append(f"\nLEARNER LEVEL: {level}\nCEFR INSTRUCTION: {cefr_note}")
        if native != "English":
            parts.append(f"NATIVE LANGUAGE: {native} — use it for key explanations when helpful.")
        if weak:
            parts.append("LEARNER WEAK AREAS: " + ", ".join(weak[:4]))

    if conv_ctx:
        parts.append("\nCURRENT CONVERSATION STATE:\n" + conv_ctx)

    if learning_ctx:
        parts.append("\nLEARNING ENGINE DATA:\n" + learning_ctx)

    if rag_context and is_teaching:
        parts.append("\nKNOWLEDGE BASE (use this for accuracy):\n" + rag_context[:800])

    if memory_snippets:
        relevant = [m for m in memory_snippets if m and len(m) > 10][:3]
        if relevant:
            parts.append("\nRELEVANT USER HISTORY:\n" + "\n".join("- " + m for m in relevant))

    if intent == "self_intro":
        parts.append(
            "\nINTRODUCTION: Introduce yourself as LinguaForge AI. "
            "Mention you are a local AI English teacher. Be natural and brief."
        )
    elif intent == "current_info":
        parts.append(
            "\nCURRENT INFO: You do not have real-time internet access. "
            "Say so clearly. Do NOT fabricate prices, weather, or news."
        )
    elif intent == "study_plan":
        parts.append(
            "\nSTUDY PLAN MODE: Generate a personalized study recommendation "
            "using the Learning Engine Data above. Be specific and actionable."
        )
    elif intent == "correction":
        parts.append(
            "\nCORRECTION MODE: Identify grammatical errors. "
            "Give the corrected form and a brief explanation. Be encouraging."
        )

    return "\n".join(parts)


def build_conv_context_string(state) -> str:
    if state is None:
        return ""
    parts = []
    if state.active_topic:
        parts.append("Active topic: " + state.active_topic)
    if state.active_task:
        parts.append("Active task: " + state.active_task)
    if state.active_skill:
        parts.append("Active skill: " + state.active_skill)
    if state.active_cefr:
        parts.append("Active CEFR: " + state.active_cefr)
    if state.active_mode:
        parts.append("Mode: " + state.active_mode)
    if state.study_plan_tasks:
        parts.append("Study plan: " + ", ".join(state.study_plan_tasks[:4]))
    if state.previous_question:
        parts.append("Previous question: " + state.previous_question)
    return "\n".join(parts)