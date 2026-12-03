# server/profile_adaptation.py
# Centralised profile-driven content adaptation.
# All endpoints that generate content use this module to resolve
# effective level, topic, and prompt enrichment from the learner profile.
# Never raises — always returns safe defaults.

import random
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Default fallback values when profile is empty or missing
_DEFAULT_LEVEL = "B1"
_DEFAULT_TOPICS = [
    "everyday life", "technology", "nature", "travel", "health",
    "education", "science", "culture", "sports", "food",
]

# Per-level topic pools for diverse automatic selection
_LEVEL_TOPICS: dict[str, list[str]] = {
    "A1": ["family", "home", "food", "colours", "numbers", "animals", "school", "weather"],
    "A2": ["shopping", "hobbies", "daily routine", "transport", "holidays", "jobs", "sports"],
    "B1": ["technology", "environment", "travel", "health", "education", "music", "social media"],
    "B2": ["artificial intelligence", "climate change", "globalisation", "psychology", "economics", "media"],
    "C1": ["philosophy", "geopolitics", "neuroscience", "ethics", "literature", "urban development"],
    "C2": ["epistemology", "postcolonialism", "quantum computing", "linguistic relativity", "bioethics"],
}


def resolve_adaptation(
    profile: dict,
    requested_level: Optional[str] = None,
    requested_topic: Optional[str] = None,
    requested_grammar_focus: Optional[str] = None,
) -> dict:
    """
    Resolve effective level, topic, grammar_focus and adaptation metadata
    from the learner profile and explicit request parameters.

    Priority:
      - Explicit request values always win over profile values.
      - Profile values fill in missing request values.
      - Safe defaults are used when both are absent.

    Returns a dict with:
      effective_level, effective_topic, effective_grammar_focus,
      profile_used, adaptation_reasons, selected_topic, weak_areas_injected
    """
    reasons: list[str] = []
    profile_used = bool(profile)

    # ── Level resolution ──────────────────────────────────────────────────────
    if requested_level:
        effective_level = requested_level.upper()
        reasons.append(f"level='{effective_level}' (from request)")
    elif profile.get("current_level"):
        effective_level = profile["current_level"].upper()
        reasons.append(f"level='{effective_level}' (from profile.current_level)")
    else:
        effective_level = _DEFAULT_LEVEL
        reasons.append(f"level='{effective_level}' (default fallback)")

    # ── Topic resolution ──────────────────────────────────────────────────────
    if requested_topic:
        effective_topic = requested_topic
        reasons.append(f"topic='{effective_topic}' (from request)")
    else:
        preferred = profile.get("preferred_topics", [])
        if preferred:
            effective_topic = random.choice(preferred)
            reasons.append(f"topic='{effective_topic}' (from profile.preferred_topics)")
        else:
            level_pool = _LEVEL_TOPICS.get(effective_level, _DEFAULT_TOPICS)
            effective_topic = random.choice(level_pool)
            reasons.append(f"topic='{effective_topic}' (auto-selected for {effective_level})")

    # ── Grammar focus resolution ──────────────────────────────────────────────
    weak_areas = profile.get("weak_areas", [])
    if requested_grammar_focus:
        effective_grammar_focus = requested_grammar_focus
        reasons.append(f"grammar_focus='{effective_grammar_focus}' (from request)")
    elif weak_areas:
        # Pick the first grammar-related weak area if available
        grammar_weak = [w for w in weak_areas if any(
            kw in w.lower() for kw in
            ["tense", "article", "verb", "grammar", "preposition", "clause",
             "conditional", "passive", "modal", "relative", "phrase"]
        )]
        effective_grammar_focus = grammar_weak[0] if grammar_weak else ""
        if effective_grammar_focus:
            reasons.append(f"grammar_focus='{effective_grammar_focus}' (from profile.weak_areas)")
    else:
        effective_grammar_focus = ""

    # ── Weak areas context ────────────────────────────────────────────────────
    weak_areas_injected = weak_areas[:3] if weak_areas else []
    if weak_areas_injected:
        reasons.append(f"weak_areas injected: {weak_areas_injected}")

    return {
        "effective_level": effective_level,
        "effective_topic": effective_topic,
        "effective_grammar_focus": effective_grammar_focus,
        "profile_used": profile_used,
        "selected_topic": effective_topic,
        "weak_areas_injected": weak_areas_injected,
        "adaptation_reasons": reasons,
    }


def build_weak_areas_note(weak_areas: list[str], level: str) -> str:
    """
    Build a prompt note about the learner's weak areas.
    Injected into reading/quiz prompts so the LLM naturally targets these areas.
    Returns empty string if no weak areas.
    """
    if not weak_areas:
        return ""
    areas_str = ", ".join(weak_areas)
    return (
        f"\nLEARNER CONTEXT: This content is for a {level} learner who struggles with: {areas_str}. "
        "Where natural and appropriate, include examples that help practise these areas."
    )