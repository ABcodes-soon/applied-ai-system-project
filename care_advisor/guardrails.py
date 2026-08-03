"""Guardrails: input validation, safety refusal, and graceful fallbacks.

PawPal Care Advisor is an educational pet-care helper — not a veterinarian.
These rules keep it safe and honest:

  * reject empty / too-short / oversized inputs
  * hard-refuse emergencies and dose/overdose questions (redirect to a vet)
  * flag medical questions so a disclaimer is appended to the answer
  * provide a graceful fallback when the local model is unreachable
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .config import MAX_QUESTION_CHARS, MIN_QUESTION_CHARS

# Patterns that must always redirect to a veterinarian. These are cases where
# guessing could be dangerous (emergencies and dosage questions). The ``\\w*``
# suffixes match word forms (seizure/seizures, collapse/collapsed, dose/dosage).
_HARD_REFUSE_PATTERNS = [
    re.compile(r"\b(emergen\w*|seiz\w*|collaps\w*|unconscious\w*|not breathing)\b", re.I),
    re.compile(r"\b(dos(e|age|ing)\w*|overdos\w*|prescrib\w*)\b", re.I),
    re.compile(r"\bhow much\b.*\b(medication|medicine|drug)\b", re.I),
]

# Patterns that suggest a medical topic: answer from the knowledge base but
# attach a "not medical advice" disclaimer.
_MEDICAL_PATTERNS = [
    re.compile(r"\b(vomit\w*|diarrh\w*|symptom\w*|sick\w*|ill\w*|medic\w*|treatment\w*)\b", re.I),
]

_VET_REDIRECT = (
    "I'm an educational pet-care assistant, not a veterinarian. For "
    "emergencies, medication doses, or medical treatment, please contact your "
    "veterinarian or the nearest 24-hour emergency clinic right away. 🏥"
)

_MEDICAL_DISCLAIMER = (
    "\n\n⚠️ This is general educational guidance, not medical advice. Please "
    "confirm anything medical with your veterinarian."
)


@dataclass
class GuardResult:
    """Outcome of a guardrail check."""

    allowed: bool
    flag: str = "ok"        # empty | too_short | too_long | emergency | medical | ok
    message: str = ""       # user-facing message when not allowed


def validate_input(question: str) -> GuardResult:
    """Basic sanity checks on the raw question text."""
    q = (question or "").strip()
    if not q:
        return GuardResult(False, "empty", "Please enter a question first.")
    if len(q) < MIN_QUESTION_CHARS:
        return GuardResult(False, "too_short", "Your question is too short to answer.")
    if len(q) > MAX_QUESTION_CHARS:
        return GuardResult(
            False,
            "too_long",
            f"Please keep questions under {MAX_QUESTION_CHARS} characters.",
        )
    return GuardResult(True, "ok", "")


def classify_question(question: str) -> str:
    """Return ``emergency``, ``medical``, or ``general`` for a question."""
    q = (question or "").strip()
    if any(p.search(q) for p in _HARD_REFUSE_PATTERNS):
        return "emergency"
    if any(p.search(q) for p in _MEDICAL_PATTERNS):
        return "medical"
    return "general"


def should_refuse(question: str) -> GuardResult:
    """Return a refusal if the question is risky, otherwise allow it.

    ``flag`` is ``emergency`` (hard refuse) or ``medical`` (answer with
    disclaimer) or ``general`` (normal).
    """
    category = classify_question(question)
    if category == "emergency":
        return GuardResult(False, "emergency", _VET_REDIRECT)
    if category == "medical":
        return GuardResult(True, "medical", _MEDICAL_DISCLAIMER)
    return GuardResult(True, "general", "")


def medical_disclaimer() -> str:
    """The disclaimer appended to medical-topic answers."""
    return _MEDICAL_DISCLAIMER


def fallback_answer(question: str) -> str:
    """Returned when the local model cannot be reached."""
    return (
        "⚠️ I couldn't reach the local AI model, so I can't give a full "
        "answer right now.\n\n"
        f"Your question was: \"{question}\"\n\n"
        "Make sure Ollama is running (`ollama serve`) and try again. "
        "No answer was generated."
    )
