"""Central configuration for PawPal Care Advisor.

All tunable settings (paths, model names, retrieval parameters, guardrail
limits) live here so the rest of the package reads from a single source of
truth. Every value can be overridden with an environment variable, which keeps
tests and CI reproducible without editing code.
"""
from __future__ import annotations

import os
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_BASE_DIR = Path(os.getenv("PAWPAL_KB_DIR", str(PROJECT_ROOT / "knowledge_base")))
CUSTOM_DOCS_DIR = Path(os.getenv("PAWPAL_CUSTOM_DIR", str(PROJECT_ROOT / "custom_documents")))
LOGS_DIR = Path(os.getenv("PAWPAL_LOGS_DIR", str(PROJECT_ROOT / "logs")))

# ── Ollama connection ──────────────────────────────────────────────────────
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
GENERATION_MODEL = os.getenv("PAWPAL_GEN_MODEL", "llama3.2")
EMBEDDING_MODEL = os.getenv("PAWPAL_EMBED_MODEL", "nomic-embed-text")
REQUEST_TIMEOUT_SECONDS = float(os.getenv("PAWPAL_TIMEOUT", "60"))

# ── Retrieval / RAG ────────────────────────────────────────────────────────
CHUNK_SIZE = 600    # max characters per knowledge chunk
TOP_K = 4           # number of chunks retrieved per question

# ── Guardrails ─────────────────────────────────────────────────────────────
MIN_QUESTION_CHARS = 2
MAX_QUESTION_CHARS = 500

# ── Reliability harness ────────────────────────────────────────────────────
CONSISTENCY_REPEATS = 3          # how many times a question is re-asked
CONSISTENCY_THRESHOLD = 0.40     # min average Jaccard similarity to pass
GROUNDING_THRESHOLD = 0.10       # min token overlap with retrieved chunks
