# server/reading_generator.py
# Handles reading passage generation using the local LLM.
# No external API calls. All inference happens locally via Ollama.

import json
import logging
import re
from typing import Optional

from server.ollama_client import OllamaClient
from server.prompts import build_reading_prompt
from config.settings import CEFR_CONFIGS

logger = logging.getLogger(__name__)


def _extract_json(raw: str) -> dict:
    """
    Robustly extract JSON from LLM output.
    The model sometimes adds extra text, markdown fences, or whitespace.
    This handles the most common cases.
    """
    text = raw.strip()

    # Remove markdown code fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"\s*```$", "", text, flags=re.MULTILINE)
    text = text.strip()

    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find a JSON object within the text
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    # Try to repair truncated JSON by finding the largest parseable prefix
    # This handles the case where max_tokens cuts off mid-JSON
    brace_text = None
    start = text.find("{")
    if start != -1:
        brace_text = text[start:]
        # Try progressively shorter strings by trimming from the end
        for end in range(len(brace_text), 0, -1):
            candidate = brace_text[:end]
            # Only try if it could plausibly be closed
            if candidate.count("{") <= candidate.count("}") + 5:
                try:
                    return json.loads(candidate)
                except json.JSONDecodeError:
                    continue
            # Fast-path: try appending closing braces/brackets
            for suffix in ["}", "]}", "}]}", "}]}}"]:
                try:
                    return json.loads(candidate + suffix)
                except json.JSONDecodeError:
                    continue
            break  # stop after first attempt with suffix repair

    raise ValueError(
        "The local model did not return valid JSON. "
        "This can happen occasionally — please try the request again. "
        f"Raw response preview: {text[:300]}"
    )


def _validate_reading_response(data: dict, level: str, topic: str, word_count: int) -> dict:
    """
    Validate and normalize the LLM's JSON response.
    Fill in missing fields with safe defaults rather than crashing.
    """
    validated = {
        "title": data.get("title", f"Reading: {topic}"),
        "level": data.get("level", level).upper(),
        "topic": data.get("topic", topic),
        "word_count": data.get("word_count", word_count),
        "text": data.get("text", ""),
        "vocabulary": [],
        "questions": [],
        "grammar_notes": data.get("grammar_notes", ""),
    }

    if not validated["text"]:
        raise ValueError("The local model returned an empty reading text. Please try again.")

    # Validate vocabulary items
    for item in data.get("vocabulary", []):
        if isinstance(item, dict) and item.get("word") and item.get("definition"):
            validated["vocabulary"].append({
                "word": item.get("word", ""),
                "definition": item.get("definition", ""),
                "contextual_meaning": item.get("contextual_meaning", ""),
                "example_sentence": item.get("example_sentence", ""),
            })

    # Validate questions
    for q in data.get("questions", []):
        if isinstance(q, dict) and q.get("question") and q.get("answer"):
            validated["questions"].append({
                "question": q.get("question", ""),
                "answer": q.get("answer", ""),
                "question_type": q.get("question_type", "comprehension"),
            })

    return validated


class ReadingGenerator:
    """
    Generates CEFR-aligned English reading passages using the local LLM.
    All processing happens locally. No cloud services involved.
    """

    def __init__(self, client: Optional[OllamaClient] = None):
        self.client = client or OllamaClient()

    def generate(
        self,
        level: str,
        topic: str,
        word_count: int = 300,
        grammar_focus: str = "",
        style: str = "informative",
    ) -> dict:
        """
        Generate a reading passage.

        Args:
            level: CEFR level (A1, A2, B1, B2, C1, C2)
            topic: The topic of the reading passage
            word_count: Target word count
            grammar_focus: Optional grammar structure to emphasize
            style: Writing style (informative, narrative, descriptive, etc.)

        Returns:
            Structured dict with title, text, vocabulary, questions, etc.
        """
        level = level.upper()
        if level not in CEFR_CONFIGS:
            raise ValueError(
                f"Invalid CEFR level '{level}'. "
                f"Valid levels are: {', '.join(CEFR_CONFIGS.keys())}"
            )

        # Clamp word count to reasonable range
        word_count = max(50, min(word_count, 1500))

        logger.info(
            "Generating %s reading passage on topic '%s' (~%d words).",
            level, topic, word_count
        )

        system_prompt, user_prompt = build_reading_prompt(
            level=level,
            topic=topic,
            word_count=word_count,
            grammar_focus=grammar_focus,
            style=style,
        )

        # Use lower temperature for structured output to reduce hallucination
        raw_response = self.client.generate(
            prompt=user_prompt,
            system=system_prompt,
            temperature=0.6,
            max_tokens=3000,
        )

        try:
            data = _extract_json(raw_response)
        except ValueError as e:
            logger.error("JSON extraction failed: %s", str(e))
            raise

        result = _validate_reading_response(data, level, topic, word_count)

        actual_words = len(result["text"].split())
        logger.info(
            "Reading generated successfully: level=%s, topic='%s', actual_words=%d, "
            "vocabulary_items=%d, questions=%d.",
            result["level"], result["topic"], actual_words,
            len(result["vocabulary"]), len(result["questions"])
        )

        return result