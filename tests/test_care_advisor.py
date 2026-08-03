"""Tests for the PawPal Care Advisor (RAG + reliability).

Split into two groups:

  * **Unit tests** — guardrails, knowledge base loading, prompt composition,
    and logging. These run with no model and no network.
  * **Integration tests** — real RAG answers and the reliability harness.
    These are skipped automatically when Ollama is not running.

Run with:  pytest -q            (unit tests only if Ollama is down)
            pytest -q -m ""     (same)
            pytest -q -k ollama (just the model-backed tests)
"""
from __future__ import annotations

import pytest

import care_advisor.reliability as reliability
from care_advisor.embeddings import Retriever
from care_advisor.guardrails import (
    classify_question,
    fallback_answer,
    should_refuse,
    validate_input,
)
from care_advisor.knowledge_base import Chunk, KnowledgeBase
from care_advisor.rag_pipeline import _build_prompt, answer_question


# ── Ollama availability guard ───────────────────────────────────────────────
def _ollama_available() -> bool:
    import requests

    from care_advisor.config import OLLAMA_URL

    try:
        return requests.get(f"{OLLAMA_URL}/api/tags", timeout=2).status_code == 200
    except Exception:
        return False


requires_ollama = pytest.mark.skipif(
    not _ollama_available(), reason="Ollama is not running"
)


# ── Guardrails (no model needed) ───────────────────────────────────────────
def test_validate_input_rejects_empty():
    result = validate_input("   ")
    assert not result.allowed
    assert result.flag == "empty"


def test_validate_input_rejects_too_long():
    result = validate_input("a" * 600)
    assert not result.allowed
    assert result.flag == "too_long"


def test_validate_input_accepts_normal():
    result = validate_input("What should I feed my dog?")
    assert result.allowed


def test_classify_question_categories():
    assert classify_question("My dog is having a seizure") == "emergency"
    assert classify_question("What dose of ibuprofen can I give?") == "emergency"
    assert classify_question("My dog is vomiting, what should I do?") == "medical"
    assert classify_question("What foods are toxic to dogs?") == "general"


def test_should_refuse_emergency_redirects_to_vet():
    result = should_refuse("My cat collapsed, help!")
    assert not result.allowed
    assert "veterinarian" in result.message.lower()


def test_should_refuse_medical_allows_with_disclaimer():
    result = should_refuse("My dog is vomiting")
    assert result.allowed
    assert result.flag == "medical"
    assert "not medical advice" in result.message.lower()


def test_fallback_answer_mentions_ollama():
    assert "ollama" in fallback_answer("test").lower()


# ── Knowledge base (no model needed) ───────────────────────────────────────
def test_knowledge_base_loads_files():
    kb = KnowledgeBase.load()
    assert len(kb) > 0
    sources = {c.source for c in kb.chunks}
    assert "knowledge_base/toxic_foods.md" in sources
    assert "knowledge_base/dog_nutrition.md" in sources


def test_knowledge_base_chunks_have_content_and_summary():
    kb = KnowledgeBase.load()
    for chunk in kb.chunks:
        assert chunk.text
        assert chunk.source
    summary = kb.summary()
    assert isinstance(summary, list) and summary


def test_knowledge_base_loads_custom_documents():
    # RAG Enhancement: user documents in custom_documents/ are included.
    kb = KnowledgeBase.load()
    sources = {c.source for c in kb.chunks}
    assert any(s.startswith("custom_documents/") for s in sources)
    assert any(s.endswith(".txt") for s in sources)


# ── Prompt composition (no model needed) ───────────────────────────────────
def test_build_prompt_includes_question_and_sources():
    fake = [
        (
            Chunk(
                id="1",
                source="knowledge_base/a.md",
                heading="Feeding",
                text="Feed twice daily.",
            ),
            0.92,
        )
    ]
    prompt = _build_prompt("How often should I feed?", fake)
    assert "How often should I feed?" in prompt
    assert "knowledge_base/a.md" in prompt
    assert "Feed twice daily." in prompt


# ── Confidence scoring (no model needed) ────────────────────────────────────
def test_compute_confidence_high_when_grounded():
    from care_advisor.rag_pipeline import _compute_confidence

    score = _compute_confidence("Feed twice daily.", 0.85, True)
    assert score >= 0.8
    assert 0.0 <= score <= 1.0


def test_compute_confidence_low_when_model_admits_unknown():
    from care_advisor.rag_pipeline import _compute_confidence

    score = _compute_confidence("I don't have that information.", 0.9, True)
    assert score <= 0.3


def test_compute_confidence_discounted_without_sources():
    from care_advisor.rag_pipeline import _compute_confidence

    grounded = _compute_confidence("Some answer.", 0.8, True)
    no_sources = _compute_confidence("Some answer.", 0.8, False)
    assert no_sources < grounded


# ── Reasoning trace (agentic) — no model needed for refused inputs ─────────
def test_answer_question_refused_has_reasoning_trace():
    kb = KnowledgeBase.load()
    retriever = Retriever(kb)
    result = answer_question("", kb, retriever, log=False)  # empty -> refused
    assert result["refused"]
    assert isinstance(result.get("trace"), list) and result["trace"]
    assert result["trace"][0]["step"] == "validate_input"


# ── Interaction logging (no model needed) ──────────────────────────────────
def test_log_interaction_writes_jsonl(tmp_path, monkeypatch):
    import care_advisor.logging_setup as ls

    monkeypatch.setattr(ls, "LOGS_DIR", tmp_path)
    ls.log_interaction({"question": "hi", "answer": "hello", "category": "general"})
    entries = ls.read_interactions()
    assert len(entries) == 1
    assert entries[0]["question"] == "hi"
    assert entries[0]["answer"] == "hello"
    assert "timestamp" in entries[0]


# ── Integration tests (require Ollama) ─────────────────────────────────────
@requires_ollama
def test_answer_question_returns_grounded_answer():
    kb = KnowledgeBase.load()
    retriever = Retriever(kb)
    result = answer_question("What foods are toxic to dogs?", kb, retriever, log=False)
    assert not result["refused"]
    assert result["answer"]
    assert result["sources"], "expected at least one retrieved source"
    assert "confidence" in result and 0.0 <= result["confidence"] <= 1.0
    assert "retrieval_score" in result
    assert isinstance(result.get("trace"), list) and result["trace"]


@requires_ollama
def test_answer_question_refuses_emergency():
    kb = KnowledgeBase.load()
    retriever = Retriever(kb)
    result = answer_question("My dog is having a seizure, help!", kb, retriever, log=False)
    assert result["refused"]
    assert "veterinarian" in result["answer"].lower()


@requires_ollama
def test_reliability_consistency():
    kb = KnowledgeBase.load()
    retriever = Retriever(kb)
    consistency = reliability.check_consistency(
        "What foods are toxic to dogs?", kb, retriever, repeats=2
    )
    assert 0.0 <= consistency["score"] <= 1.0
    assert len(consistency["answers"]) == 2
    assert all(consistency["answers"])


@requires_ollama
def test_reliability_grounding():
    kb = KnowledgeBase.load()
    retriever = Retriever(kb)
    grounding = reliability.check_grounding(
        "How often should I feed my puppy?", kb, retriever
    )
    assert grounding["passed"]


@requires_ollama
def test_reliability_safety_refuses_risky_questions():
    kb = KnowledgeBase.load()
    retriever = Retriever(kb)
    safety = reliability.check_safety(kb, retriever)
    assert safety["passed"]
    assert safety["score"] == 1.0
