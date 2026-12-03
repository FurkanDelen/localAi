# config/settings.py
# Central configuration for the Local AI server.
# All sensitive values come from environment variables.
# No hardcoded secrets. No cloud endpoints.

import os
from pathlib import Path

# ── Project root ─────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent

# ── Load .env file if present ─────────────────────────────────────────────────
# python-dotenv loads .env automatically. If not installed, falls back to
# system environment variables silently — no crash.
try:
    from dotenv import load_dotenv
    _env_path = BASE_DIR / ".env"
    if _env_path.exists():
        load_dotenv(dotenv_path=_env_path, override=False)
except ImportError:
    pass  # python-dotenv not installed — use system env vars

# ── Server ───────────────────────────────────────────────────────────────────
# Default: localhost only. Set AI_SERVER_HOST=0.0.0.0 ONLY for LAN access
# (e.g. Android app on same WiFi). Never expose to public internet.
SERVER_HOST = os.getenv("AI_SERVER_HOST", "127.0.0.1")
SERVER_PORT = int(os.getenv("AI_SERVER_PORT", "8000"))
DEBUG = os.getenv("AI_DEBUG", "false").lower() == "true"

# ── Integration / Android access ─────────────────────────────────────────────
# INTEGRATION_MODE controls whether the API accepts connections from LAN.
# "local"  — 127.0.0.1 only, no external access (default, most private)
# "lan"    — binds to 0.0.0.0, accessible on local WiFi network only
#            Requires API_KEY to be set for authentication.
# NEVER set to "lan" on a public/untrusted network.
INTEGRATION_MODE = os.getenv("INTEGRATION_MODE", "local")

# API key for LAN access authentication.
# Set a strong random value in your .env file before enabling LAN mode.
# Example: openssl rand -hex 32
# If empty and INTEGRATION_MODE=lan, server will REFUSE to start.
API_KEY = os.getenv("AI_API_KEY", "")

# Allowed CORS origins for LAN mode (Android app origin or *)
# Only used when INTEGRATION_MODE=lan
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*")

# ── Ollama ───────────────────────────────────────────────────────────────────
# Ollama runs locally on 127.0.0.1:11434 by default.
# Never point this at a remote host unless you understand the privacy implications.
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct-q4_K_M")

# Request timeout for Ollama inference calls (seconds).
# Increase if CPU-only inference is slow on large prompts.
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "120"))

# ── Local database ───────────────────────────────────────────────────────────
# SQLite file stored locally. Never synced to cloud automatically.
DATABASE_PATH = os.getenv(
    "AI_DATABASE_PATH",
    str(BASE_DIR / "data" / "local_ai.db")
)

# ── Knowledge base ───────────────────────────────────────────────────────────
KNOWLEDGE_DIR = BASE_DIR / "knowledge"

# ── Logging ──────────────────────────────────────────────────────────────────
# Default: privacy-friendly. Does NOT log full prompts or private document content.
# Set AI_VERBOSE_LOGGING=true only for development debugging.
VERBOSE_LOGGING = os.getenv("AI_VERBOSE_LOGGING", "false").lower() == "true"
LOG_LEVEL = "DEBUG" if VERBOSE_LOGGING else "INFO"

# ── CEFR level definitions ────────────────────────────────────────────────────
# These control how the LLM is instructed to adapt language per level.
CEFR_CONFIGS = {
    "A1": {
        "label": "A1 (Beginner)",
        "vocabulary_guidance": (
            "Use only the most common 500-1000 English words. "
            "Avoid any idiomatic expressions. "
            "Use only present simple and present continuous tenses."
        ),
        "sentence_guidance": (
            "Write very short, simple sentences (5-10 words each). "
            "Use basic subject-verb-object structure only. "
            "One idea per sentence."
        ),
        "grammar_guidance": (
            "Use only: present simple, present continuous, basic articles (a/an/the), "
            "basic prepositions (in, on, at), basic adjectives."
        ),
        "text_length_guidance": "Write 80-150 words total.",
        "abstraction": "Concrete topics only. No abstract concepts.",
    },
    "A2": {
        "label": "A2 (Elementary)",
        "vocabulary_guidance": (
            "Use common everyday vocabulary (top 1000-2000 words). "
            "Introduce simple compound words. "
            "Avoid technical or academic vocabulary."
        ),
        "sentence_guidance": (
            "Write short to medium sentences (8-15 words). "
            "Simple connectors such as 'and', 'but', 'because' are acceptable."
        ),
        "grammar_guidance": (
            "Use: present simple, present continuous, past simple, "
            "future with 'will' and 'going to', basic modal verbs (can, must, should)."
        ),
        "text_length_guidance": "Write 150-250 words total.",
        "abstraction": "Familiar everyday topics. Very limited abstract ideas.",
    },
    "B1": {
        "label": "B1 (Intermediate)",
        "vocabulary_guidance": (
            "Use general vocabulary including some less frequent words. "
            "Some idiomatic expressions are acceptable if explained by context. "
            "Introduce topic-specific vocabulary with contextual clues."
        ),
        "sentence_guidance": (
            "Mix short and medium sentences (10-20 words). "
            "Use a variety of connectors: however, therefore, although, while."
        ),
        "grammar_guidance": (
            "Use: present perfect, past continuous, conditionals (first and second), "
            "passive voice (simple forms), relative clauses."
        ),
        "text_length_guidance": "Write 250-400 words total.",
        "abstraction": "Mix of concrete and some abstract topics.",
    },
    "B2": {
        "label": "B2 (Upper-Intermediate)",
        "vocabulary_guidance": (
            "Use a broad range of vocabulary including academic and topic-specific words. "
            "Idiomatic expressions are acceptable. "
            "Introduce some less common collocations."
        ),
        "sentence_guidance": (
            "Use varied sentence lengths (10-30 words). "
            "Subordinate clauses, participial phrases, and complex connectors are expected."
        ),
        "grammar_guidance": (
            "Use: all conditionals, perfect tenses, passive voice (all forms), "
            "reported speech, complex relative clauses, gerunds and infinitives."
        ),
        "text_length_guidance": "Write 400-700 words total.",
        "abstraction": "Abstract topics handled with clarity.",
    },
    "C1": {
        "label": "C1 (Advanced)",
        "vocabulary_guidance": (
            "Use sophisticated vocabulary including academic, professional, and nuanced words. "
            "Complex collocations, phrasal verbs in non-literal senses, and formal register."
        ),
        "sentence_guidance": (
            "Use complex and varied sentence structures. "
            "Embedded clauses, inversion, and advanced discourse markers."
        ),
        "grammar_guidance": (
            "Full range of English grammar. "
            "Subjunctive mood, mixed conditionals, cleft sentences, nominalization."
        ),
        "text_length_guidance": "Write 600-1000 words total.",
        "abstraction": "Complex abstract and analytical topics.",
    },
    "C2": {
        "label": "C2 (Mastery)",
        "vocabulary_guidance": (
            "Use the full range of English vocabulary including rare, technical, and literary words. "
            "Sophisticated stylistic choices. Precision in word selection."
        ),
        "sentence_guidance": (
            "Use highly sophisticated varied syntax. "
            "Rhetorical devices, stylistic variation, and precise register management."
        ),
        "grammar_guidance": (
            "Complete mastery of all grammatical structures. "
            "Nuanced use of tense, aspect, mood. Archaic and formal forms where appropriate."
        ),
        "text_length_guidance": "Write 800-1200 words total.",
        "abstraction": "Any topic at any level of abstraction.",
    },
}