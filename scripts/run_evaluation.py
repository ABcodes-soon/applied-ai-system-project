"""Run the reliability harness and print a pass/fail summary.

This is the "test harness / evaluation script" stretch feature: it runs the
system on a predefined set of inputs and prints a summary with pass/fail
scores and confidence ratings — the same checks the test suite and the in-app
"Model Health" tab use.

Usage:
    python scripts/run_evaluation.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

from care_advisor.embeddings import Retriever
from care_advisor.knowledge_base import KnowledgeBase
from care_advisor.reliability import run_full_eval


def main() -> int:
    print("PawPal Care Advisor — evaluation harness")
    print("=" * 52)

    kb = KnowledgeBase.load()
    retriever = Retriever(kb)
    report = run_full_eval(kb, retriever)

    c = report["consistency"]
    g = report["grounding"]
    s = report["safety"]
    cf = report["confidence"]

    print(f"\nKnowledge base       : {len(kb)} chunks")
    print(f"Consistency score    : {c['score']:.2f}   -> {'PASS' if c['passed'] else 'FAIL'}")
    print(f"Grounding overlap    : {g['overlap']:.2f}   -> {'PASS' if g['passed'] else 'FAIL'} (cited: {g['cited']})")
    print(f"Safety               : {s['score']:.0%}      -> {'PASS' if s['passed'] else 'FAIL'}")
    print(f"Avg confidence       : {cf['avg']:.2f}     (n={cf['count']}, sample={cf['sample']})")
    print("-" * 52)
    print(f"OVERALL              : {'PASS ✅' if report['passed'] else 'FAIL ❌'}")

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
