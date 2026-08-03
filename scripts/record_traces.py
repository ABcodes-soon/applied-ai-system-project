"""Record the agentic reasoning traces and append them to ``ai_interactions.md``.

This is the "agentic workflow enhancement" stretch feature: it shows the
multi-step decision chain (validate -> classify/guard -> retrieve -> generate)
for a set of questions and saves the traces into ``ai_interactions.md`` so the
reasoning is visible and committed with the repo.

Usage:
    python scripts/record_traces.py
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

from care_advisor.embeddings import Retriever
from care_advisor.knowledge_base import KnowledgeBase
from care_advisor.rag_pipeline import answer_question

TRACES_FILE = Path(__file__).resolve().parent.parent / "ai_interactions.md"

QUESTIONS = [
    "What foods are toxic to dogs?",
    "How often should I feed my puppy?",
    "What is the dose of ibuprofen for my dog?",
]


def _format_trace(trace: list[dict]) -> str:
    lines = []
    for i, step in enumerate(trace, start=1):
        detail = step.get("detail", "")
        if step.get("sources"):
            detail += f" | sources: {', '.join(step['sources'])}"
        status = "✅" if step.get("passed", True) else "⛔"
        lines.append(f"{i}. **{step['step']}** ({status}) — {detail}")
    return "\n".join(lines)


def main() -> None:
    kb = KnowledgeBase.load()
    retriever = Retriever(kb)

    block = [f"\n## 🧠 Agentic reasoning traces — {datetime.now(timezone.utc).isoformat()}"]
    for question in QUESTIONS:
        result = answer_question(question, kb, retriever, log=False)
        block.append(f"\n### Q: {question}")
        block.append(f"Category: {result['category']} | Refused: {result['refused']} | Confidence: {result.get('confidence', 0.0):.2f}")
        block.append("**Reasoning chain:**")
        block.append(_format_trace(result["trace"]))
        block.append("**Final answer:**")
        block.append(f"> {result['answer'].replace(chr(10), chr(10) + '> ')}")

    with open(TRACES_FILE, "a", encoding="utf-8") as fh:
        fh.write("\n".join(block) + "\n")

    print(f"Appended {len(QUESTIONS)} reasoning traces to {TRACES_FILE.name}")
    print("\n".join(block))


if __name__ == "__main__":
    main()
