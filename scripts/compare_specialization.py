"""Demonstrate that the specialized system prompt measurably changes output.

This is the "fine-tuning / specialization" stretch feature (constrained
tone/style): the same question + retrieved context is answered twice — once with
the specialized pet-care system prompt used by the app, and once with a generic
"helpful assistant" prompt (baseline). The outputs differ measurably in tone,
format, citation use, and safety language.

Usage:
    python scripts/compare_specialization.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

import requests

from care_advisor.config import GENERATION_MODEL, OLLAMA_URL, REQUEST_TIMEOUT_SECONDS
from care_advisor.embeddings import Retriever
from care_advisor.knowledge_base import KnowledgeBase
from care_advisor.rag_pipeline import _SYSTEM_PROMPT, _build_prompt

QUESTION = "What foods are toxic to dogs?"
GENERIC_SYSTEM = "You are a helpful assistant."


def generate(system_prompt: str, prompt: str) -> str:
    resp = requests.post(
        f"{OLLAMA_URL}/api/generate",
        json={
            "model": GENERATION_MODEL,
            "system": system_prompt,
            "prompt": prompt,
            "stream": False,
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    resp.raise_for_status()
    return resp.json()["response"].strip()


def main() -> int:
    kb = KnowledgeBase.load()
    retriever = Retriever(kb)
    results = retriever.retrieve(QUESTION)
    prompt = _build_prompt(QUESTION, results)

    specialized = generate(_SYSTEM_PROMPT, prompt)
    generic = generate(GENERIC_SYSTEM, prompt)

    print(f"Q: {QUESTION}\n")
    print("SPECIALIZED (pet-care system prompt — used by the app):")
    print("-" * 52)
    print(specialized)
    print("\nGENERIC (baseline — no pet-care constraints):")
    print("-" * 52)
    print(generic)
    print("\nDifferences to look for: tone, citation of sources, safety wording.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
