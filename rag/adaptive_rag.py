# rag/adaptive_rag.py
# Adaptive RAG retrieval driven by learner profile.
# Biases queries toward weak_areas and preferred_topics.
# Applies metadata filters for language_area.
# All processing is local — no external API calls.

import logging
from typing import Optional

logger = logging.getLogger(__name__)

_WEAK_AREA_TO_LANGUAGE_AREA: dict[str, str] = {
    "article": "grammar", "articles": "grammar",
    "tense": "grammar", "tenses": "grammar",
    "verb": "grammar", "verbs": "grammar",
    "preposition": "grammar", "prepositions": "grammar",
    "conditional": "grammar", "conditionals": "grammar",
    "passive": "grammar", "modal": "grammar",
    "clause": "grammar", "relative": "grammar",
    "reported": "grammar", "agreement": "grammar",
    "phrasal": "vocabulary", "phrasal verbs": "vocabulary",
    "collocation": "vocabulary", "collocations": "vocabulary",
    "vocabulary": "vocabulary", "spelling": "vocabulary",
    "reading": "reading", "writing": "writing",
    "listening": "general", "speaking": "general",
}


def build_adaptive_query(
    base_query: str,
    weak_areas: list[str],
    preferred_topics: list[str],
    current_level: str = "B1",
) -> str:
    """Enrich base query with weak area and level context for better semantic matching."""
    parts = [base_query.strip()]
    if weak_areas:
        area_terms = [a for a in weak_areas[:2] if a]
        if area_terms:
            parts.append(f"Focus on: {', '.join(area_terms)}.")
    if current_level:
        parts.append(f"Level: {current_level}.")
    return " ".join(parts)


def resolve_language_area_filter(weak_areas: list[str]) -> Optional[str]:
    """Map first matching weak area to a language_area metadata value."""
    for area in weak_areas:
        key = area.lower().strip()
        if key in _WEAK_AREA_TO_LANGUAGE_AREA:
            return _WEAK_AREA_TO_LANGUAGE_AREA[key]
        for k, v in _WEAK_AREA_TO_LANGUAGE_AREA.items():
            if k in key or key in k:
                return v
    return None


def build_metadata_filter(
    weak_areas: list[str],
    current_level: str = "",
    force_language_area: str = "",
) -> Optional[dict]:
    """
    Build ChromaDB where-clause from profile data.
    Does NOT filter by cefr_level — knowledge base files rarely have level tags.
    Returns None for broad unfiltered search.
    """
    area = force_language_area or resolve_language_area_filter(weak_areas)
    if area:
        return {"language_area": area}
    return None


def adaptive_retrieve(
    pipeline,
    base_query: str,
    profile: dict,
    n_results: int = 4,
    force_language_area: str = "",
) -> dict:
    """
    Adaptive RAG retrieval using learner profile.
    Falls back to unfiltered search if filter returns 0 results.

    Returns dict with: chunks, adapted_query, filter_applied,
                       language_area_bias, fallback_used, result_count
    """
    weak_areas = profile.get("weak_areas", [])
    preferred_topics = profile.get("preferred_topics", [])
    current_level = profile.get("current_level", "B1")

    adapted_query = build_adaptive_query(
        base_query=base_query,
        weak_areas=weak_areas,
        preferred_topics=preferred_topics,
        current_level=current_level,
    )
    meta_filter = build_metadata_filter(
        weak_areas=weak_areas,
        current_level=current_level,
        force_language_area=force_language_area,
    )
    language_area_bias = (meta_filter or {}).get("language_area", "")
    fallback_used = False
    chunks = []
    try:
        vs = pipeline._get_vector_store()
        if vs.count() == 0:
            return _empty(adapted_query, meta_filter, language_area_bias)
        chunks = vs.search(adapted_query, n_results=n_results, filter_metadata=meta_filter)
        if not chunks and meta_filter:
            logger.debug("Adaptive RAG: filter 0 results, falling back to unfiltered.")
            chunks = vs.search(adapted_query, n_results=n_results, filter_metadata=None)
            fallback_used = True
    except Exception as e:
        logger.warning("Adaptive RAG retrieval error: %s", str(e))
        chunks = []
    return {
        "chunks": chunks,
        "adapted_query": adapted_query,
        "filter_applied": meta_filter,
        "language_area_bias": language_area_bias,
        "fallback_used": fallback_used,
        "result_count": len(chunks),
    }


def build_adaptive_context(
    pipeline,
    base_query: str,
    profile: dict,
    n_results: int = 3,
    max_chars: int = 1500,
    force_language_area: str = "",
) -> tuple[str, dict]:
    """
    Build prompt-injection context string using adaptive retrieval.
    Returns (context_string, adaptation_metadata).
    context_string is empty string if nothing found.
    """
    result = adaptive_retrieve(
        pipeline=pipeline,
        base_query=base_query,
        profile=profile,
        n_results=n_results,
        force_language_area=force_language_area,
    )
    chunks = result["chunks"]
    if not chunks:
        return "", result
    parts = ["Relevant context from local knowledge base:"]
    total_chars = 0
    for hit in chunks:
        text = hit["text"]
        source = hit.get("filename", hit.get("source", ""))
        heading = hit.get("heading", "")
        label = f"{source} — {heading}" if heading else source
        if total_chars + len(text) > max_chars:
            remaining = max_chars - total_chars
            if remaining > 100:
                text = text[:remaining] + "..."
            else:
                break
        parts.append(f"[{label}]\n{text}")
        total_chars += len(text)
    return "\n\n".join(parts), result


def _empty(adapted_query, meta_filter, language_area_bias):
    return {
        "chunks": [], "adapted_query": adapted_query,
        "filter_applied": meta_filter, "language_area_bias": language_area_bias,
        "fallback_used": False, "result_count": 0,
    }