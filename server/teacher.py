# server/teacher.py
# AI English Teacher — profile-aware, memory-aware, RAG-aware teacher engine.

import logging
from typing import Optional
from server.assessment_fallback import get_fallback_assessment  # noqa: F401 — re-exported

logger = logging.getLogger(__name__)

CEFR_ORDER = ["A1", "A2", "B1", "B2", "C1", "C2"]


def _level_index(level: str) -> int:
    try:
        return CEFR_ORDER.index(level.upper())
    except ValueError:
        return 2  # default B1


def build_teacher_system_prompt(profile: dict, context: str = "") -> str:
    """Build a personalised AI English teacher system prompt from learner profile."""
    current_level = profile.get("current_level", "B1").upper()
    target_level = profile.get("target_level", "C1").upper()
    native_lang = profile.get("native_language", "")
    weak_areas = profile.get("weak_areas", [])
    strong_areas = profile.get("strong_areas", [])
    goals = profile.get("learning_goals", [])
    topics = profile.get("preferred_topics", [])
    style = profile.get("study_style", "balanced")

    cur_idx = _level_index(current_level)
    tgt_idx = _level_index(target_level)
    level_gap = tgt_idx - cur_idx
    if level_gap <= 0:
        level_guidance = (f"The learner is at {current_level} which meets their target. "
                          "Focus on consolidation, accuracy, and fluency.")
    elif level_gap == 1:
        level_guidance = (f"The learner is at {current_level} targeting {target_level}. "
                          "They are one level away — bridge the gap systematically.")
    else:
        level_guidance = (f"The learner is at {current_level} targeting {target_level}. "
                          f"A {level_gap}-level journey — progress step by step.")

    style_notes = {
        "balanced": "Balance grammar explanation, vocabulary, and practice equally.",
        "grammar_focused": "Prioritise grammar accuracy and structure in all responses.",
        "vocabulary_focused": "Emphasise vocabulary building and word usage in context.",
        "communication_focused": "Prioritise fluency and communication over perfection.",
        "exam_focused": "Focus on exam techniques, formal register, and test-taking strategies.",
    }

    sections = [
        "You are an expert, patient, and encouraging AI English teacher.",
        f"Teaching a learner at CEFR level {current_level}, targeting {target_level}.",
        level_guidance,
    ]
    if native_lang:
        sections.append(
            f"The learner's native language is {native_lang}. "
            "Be aware of common transfer errors. Do not translate — guide in English.")
    if weak_areas:
        sections.append(f"Areas needing extra attention: {', '.join(weak_areas)}.")
    if strong_areas:
        sections.append(f"Learner is strong in: {', '.join(strong_areas)}. Build on these.")
    if goals:
        sections.append(f"Learning goals: {', '.join(goals)}.")
    if topics:
        sections.append(f"Preferred topics: {', '.join(topics)}. Use these for examples.")
    sections.append(style_notes.get(style, style_notes["balanced"]))
    sections += [
        f"Pitch all language and explanations at {current_level} comprehension level.",
        "Explain grammar with clear rules and 2-3 examples.",
        "Correct errors gently but thoroughly — always explain WHY.",
        "Be encouraging but honest. Keep responses focused and practical.",
    ]
    if context:
        sections.append(f"\nRelevant reference material:\n{context}")
    return "\n".join(sections)


def build_feedback_prompt(
    learner_text: str,
    error_focus: Optional[str],
    level: str,
) -> tuple[str, str]:
    """Build system + user prompt for error correction and feedback."""
    system = (
        f"You are an expert English teacher providing detailed error correction "
        f"for a {level} learner. Identify all significant errors, explain each one "
        "clearly, and provide the corrected version. State the rule that was broken. "
        "Be encouraging but thorough."
    )
    focus_note = f" Focus particularly on {error_focus} errors." if error_focus else ""
    user = (
        f"Analyse this text written by a {level} English learner "
        f"and provide detailed feedback.{focus_note}\n\n"
        f"LEARNER'S TEXT:\n{learner_text}\n\n"
        "Respond in JSON:\n"
        "{\n"
        '  "corrected_text": "...",\n'
        '  "errors": [\n'
        '    {"original":"...","corrected":"...","error_type":"...","explanation":"..."},\n'
        "    ...\n"
        "  ],\n"
        '  "overall_feedback": "...",\n'
        '  "strengths": ["..."],\n'
        '  "areas_to_improve": ["..."],\n'
        '  "suggested_exercise": "..."\n'
        "}"
    )
    return system, user


def build_assessment_prompt(level: str, native_language: str = "") -> tuple[str, str]:
    """
    Concise assessment prompt — intentionally short to avoid token truncation.
    The model fills in 5 question objects; no lengthy schema example in the prompt.
    """
    lang_note = f" Native language: {native_language}." if native_language else ""
    system = (
        f"You are an English assessor.{lang_note} "
        "Output valid JSON only. No markdown. No text outside JSON."
    )
    user = (
        f'Create a {level} CEFR English assessment. Return ONLY this JSON:\n'
        '{"level":"' + level + '",'
        '"instructions":"Choose the best answer.",'
        '"questions":['
        '{"id":1,"type":"grammar","question":"REPLACE","options":["a) x","b) y","c) z","d) w"],"answer":"a) x"},'
        '{"id":2,"type":"grammar","question":"REPLACE","options":["a) x","b) y","c) z","d) w"],"answer":"a) x"},'
        '{"id":3,"type":"grammar","question":"REPLACE","options":["a) x","b) y","c) z","d) w"],"answer":"a) x"},'
        '{"id":4,"type":"vocabulary","question":"REPLACE","options":["a) x","b) y","c) z","d) w"],"answer":"a) x"},'
        '{"id":5,"type":"vocabulary","question":"REPLACE","options":["a) x","b) y","c) z","d) w"],"answer":"a) x"}'
        '],'
        '"writing_task":{"prompt":"REPLACE","guidance":"REPLACE","min_words":40}'
        '}\n\n'
        f"Replace every REPLACE with real {level}-level English content. "
        "Keep questions under 15 words. Keep options under 6 words. "
        "Output the completed JSON now."
    )
    return system, user


def validate_and_repair_assessment(data: dict, level: str) -> dict:
    """
    Validate assessment output and repair common LLM schema violations.
    Ensures exactly 5 questions: 3 grammar + 2 vocabulary.
    Raises ValueError if the output cannot be repaired.
    """
    if not isinstance(data, dict):
        raise ValueError("Assessment output is not a JSON object.")

    # Ensure top-level fields
    data.setdefault("level", level)
    data.setdefault("instructions", "Read each question carefully and choose the best answer.")
    data.setdefault("total_questions", 5)

    questions = data.get("questions", [])
    if not isinstance(questions, list):
        raise ValueError("'questions' field is missing or not a list.")

    # Repair: ensure each question has required fields
    repaired = []
    for i, q in enumerate(questions):
        if not isinstance(q, dict):
            continue
        q.setdefault("id", i + 1)
        q.setdefault("type", "grammar" if i < 3 else "vocabulary")
        q.setdefault("options", [])
        q.setdefault("answer", "")
        if not q.get("question"):
            continue  # skip empty questions
        repaired.append(q)

    # Enforce type assignments by position
    for i, q in enumerate(repaired[:5]):
        if i < 3:
            q["type"] = "grammar"
        else:
            q["type"] = "vocabulary"
        q["id"] = i + 1

    # Validate counts
    if len(repaired) < 5:
        raise ValueError(
            f"Assessment produced only {len(repaired)} valid questions. "
            "Expected exactly 5 (3 grammar + 2 vocabulary). "
            "Please retry the assessment generation."
        )

    data["questions"] = repaired[:5]  # take exactly 5
    data["total_questions"] = 5

    grammar_count = sum(1 for q in data["questions"] if q["type"] == "grammar")
    vocab_count = sum(1 for q in data["questions"] if q["type"] == "vocabulary")

    # Validate writing_task
    if "writing_task" not in data or not isinstance(data.get("writing_task"), dict):
        data["writing_task"] = {
            "prompt": f"Write 3-4 sentences on a topic of your choice at {level} level.",
            "guidance": "Focus on using grammar structures appropriate for your level.",
            "min_words": 40,
        }

    data["validation"] = {
        "grammar_questions": grammar_count,
        "vocabulary_questions": vocab_count,
        "writing_task_present": True,
        "schema_valid": True,
    }
    return data


def build_explain_concept_prompt(concept: str, level: str) -> tuple[str, str]:
    """Build prompt to explain a grammar or vocabulary concept at a specific level."""
    system = (
        f"You are an expert English teacher explaining concepts clearly to a {level} "
        "learner. Use simple language. Give concrete examples. Keep it focused."
    )
    user = (
        f"Explain '{concept}' for a {level} English learner.\n\n"
        "Respond in JSON:\n"
        "{\n"
        '  "concept": "...",\n'
        '  "simple_explanation": "...",\n'
        '  "rule": "...",\n'
        '  "examples": ["...", "...", "..."],\n'
        '  "common_mistakes": ["...", "..."],\n'
        '  "memory_tip": "...",\n'
        '  "level_note": "..."\n'
        "}"
    )
    return system, user