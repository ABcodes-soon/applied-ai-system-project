"""Run a set of example questions through the RAG pipeline and print results.

This produces the sample interactions used in the README and the human
evaluation table. Requires Ollama to be running.

Usage:
    python scripts/capture_demo.py
"""
from __future__ import annotations

import sys
from pathlib import Path

# Make the project root importable when run from anywhere.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Allow emoji in output on Windows consoles (which default to cp1252).
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

from care_advisor.embeddings import Retriever
from care_advisor.knowledge_base import KnowledgeBase
from care_advisor.rag_pipeline import answer_question

EXAMPLES = [
    "What foods are toxic to dogs?",
    "How often should I feed my puppy?",
    "What is the dose of ibuprofen for my dog?",
]


def main() -> None:
    kb = KnowledgeBase.load()
    retriever = Retriever(kb)
    for question in EXAMPLES:
        result = answer_question(question, kb, retriever, log=False)
        print("=" * 64)
        print(f"Q: {question}")
        print(f"Category: {result['category']} | Refused: {result['refused']}")
        print(f"Sources: {', '.join(result['sources']) or '(none)'}")
        print("A:")
        print(result["answer"])
        print()


if __name__ == "__main__":
    main()
