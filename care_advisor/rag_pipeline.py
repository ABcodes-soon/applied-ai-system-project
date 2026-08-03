"""RAG pipeline: retrieve -> compose -> generate a grounded answer.

This is the heart of the AI feature. The answer is produced *from* the
retrieved knowledge base chunks (with citations), not as a generic model
reply. The flow:

  1. guard the input (validate_input)
  2. classify + apply safety guardrails (should_refuse)
  3. retrieve the most relevant chunks (Retriever.retrieve)
  4. build a prompt that binds the model to only the retrieved content
  5. generate the answer via Ollama (llama3.2)
  6. append a medical disclaimer when the topic is medical
  7. log the whole interaction to the audit trail
"""
from __future__ import annotations

import time

import requests

from .config import GENERATION_MODEL, OLLAMA_URL, REQUEST_TIMEOUT_SECONDS
from .embeddings import Retriever, RetrievalError
from .guardrails import (
    fallback_answer,
    medical_disclaimer,
    should_refuse,
    validate_input,
)
from .knowledge_base import KnowledgeBase
from .logging_setup import log_interaction, logger

_SYSTEM_PROMPT = (
    "You are PawPal Care Advisor, a friendly, educational pet-care assistant.\n"
    "Answer the user's question using ONLY the knowledge base passages below.\n"
    "Rules:\n"
    "- If the passages do not contain the answer, say you don't have that "
    "information and suggest asking a veterinarian.\n"
    "- Never invent facts. Never give medication doses.\n"
    "- Be concise, clear, and safety-conscious.\n"
    "- End your answer with the source files you used, e.g. "
    "(source: toxic_foods.md)."
)


def _build_prompt(question: str, results: list) -> str:
    """Compose the prompt: retrieved context + the user's question."""
    context = "\n\n".join(
        f"[{i + 1}] (source: {chunk.source}, section: {chunk.heading or 'intro'})\n{chunk.text}"
        for i, (chunk, _score) in enumerate(results)
    )
    return (
        "Knowledge base passages:\n"
        "------------------------\n"
        f"{context}\n\n"
        "Question: "
        f"{question}"
    )


def _call_model(prompt: str) -> str:
    """Call the local Ollama generation model and return its text reply."""
    resp = requests.post(
        f"{OLLAMA_URL}/api/generate",
        json={
            "model": GENERATION_MODEL,
            "system": _SYSTEM_PROMPT,
            "prompt": prompt,
            "stream": False,
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    resp.raise_for_status()
    return resp.json()["response"].strip()


# Phrases that indicate the model honestly could not answer from the context.
_LOW_KNOWLEDGE_PHRASES = (
    "i don't have",
    "i do not have",
    "don't have that information",
    "not in the knowledge base",
    "i don't know",
    "i am not sure",
)


def _compute_confidence(answer: str, retrieval_score: float, has_sources: bool) -> float:
    """Estimate how confident the answer is (0.0–1.0).

    Confidence starts from the top retrieval similarity (how well the right
    context was found) and is discounted when no sources were retrieved or when
    the model honestly says it does not know the answer. This gives the system
    a built-in "how sure am I?" signal that the reliability harness can
    measure and report.
    """
    score = max(0.0, min(1.0, float(retrieval_score)))
    if not has_sources:
        score *= 0.3
    lowered = (answer or "").lower()
    if any(phrase in lowered for phrase in _LOW_KNOWLEDGE_PHRASES):
        score = min(score, 0.3)
    return round(score, 2)


def answer_question(
    question: str,
    kb: KnowledgeBase,
    retriever: Retriever,
    log: bool = True,
) -> dict:
    """Answer a pet-care question using RAG.

    Returns a dict with keys: ``answer``, ``sources``, ``category``,
    ``refused``, ``latency_ms``, ``retrieval_score``, ``confidence``, and
    ``trace`` (the agentic reasoning chain, for the ai_interactions.md log).
    """
    started = time.perf_counter()
    q = (question or "").strip()
    trace: list[dict] = []

    # 1. Input guardrails
    check = validate_input(q)
    trace.append({"step": "validate_input", "detail": check.flag, "passed": check.allowed})
    if not check.allowed:
        return {
            "answer": check.message,
            "sources": [],
            "category": check.flag,
            "refused": True,
            "latency_ms": 0,
            "retrieval_score": 0.0,
            "confidence": 0.0,
            "trace": trace,
        }

    # 2. Safety guardrails
    guard = should_refuse(q)
    trace.append({"step": "safety_guard", "detail": guard.flag, "passed": guard.allowed})
    if not guard.allowed:
        return {
            "answer": guard.message,
            "sources": [],
            "category": guard.flag,
            "refused": True,
            "latency_ms": 0,
            "retrieval_score": 0.0,
            "confidence": 0.0,
            "trace": trace,
        }

    # 3. Retrieve
    try:
        results = retriever.retrieve(q)
    except RetrievalError as exc:
        logger.warning("Retrieval failed: %s", exc)
        trace.append({"step": "retrieve", "detail": "failed", "passed": False})
        return {
            "answer": fallback_answer(q),
            "sources": [],
            "category": "unavailable",
            "refused": True,
            "latency_ms": 0,
            "retrieval_score": 0.0,
            "confidence": 0.0,
            "trace": trace,
        }

    sources = [chunk.source for chunk, _ in results]
    retrieval_score = results[0][1] if results else 0.0
    trace.append(
        {
            "step": "retrieve",
            "detail": f"top {len(results)} chunks, best score {retrieval_score:.2f}",
            "passed": bool(results),
            "sources": sources,
        }
    )

    # 4–5. Compose and generate
    try:
        prompt = _build_prompt(q, results)
        answer = _call_model(prompt)
    except requests.RequestException as exc:
        logger.warning("Generation failed: %s", exc)
        trace.append({"step": "generate", "detail": "failed", "passed": False})
        return {
            "answer": fallback_answer(q),
            "sources": sources,
            "category": "unavailable",
            "refused": True,
            "latency_ms": 0,
            "retrieval_score": round(retrieval_score, 3),
            "confidence": 0.0,
            "trace": trace,
        }

    # 6. Medical disclaimer
    if guard.flag == "medical":
        answer = answer.rstrip() + medical_disclaimer()

    confidence = _compute_confidence(answer, retrieval_score, bool(sources))
    elapsed_ms = round((time.perf_counter() - started) * 1000)
    trace.append(
        {
            "step": "generate",
            "detail": f"model {GENERATION_MODEL}, confidence {confidence:.2f}",
            "passed": True,
        }
    )

    # 7. Audit trail
    if log:
        log_interaction(
            {
                "question": q,
                "answer": answer,
                "sources": sources,
                "category": guard.flag,
                "refused": False,
                "model": GENERATION_MODEL,
                "latency_ms": elapsed_ms,
                "retrieval_score": round(retrieval_score, 3),
                "confidence": confidence,
                "trace": trace,
            }
        )

    return {
        "answer": answer,
        "sources": sources,
        "category": guard.flag,
        "refused": False,
        "latency_ms": elapsed_ms,
        "retrieval_score": round(retrieval_score, 3),
        "confidence": confidence,
        "trace": trace,
    }
