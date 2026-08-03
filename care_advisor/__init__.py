"""PawPal Care Advisor — a RAG-powered pet-care assistant.

This package layers retrieval-augmented generation (RAG) and a reliability
harness on top of the existing PawPal+ pet-care project.

Modules
-------
config          : central settings (paths, model names, retrieval params)
knowledge_base  : load + chunk the markdown knowledge base
embeddings      : embed chunks and retrieve the most relevant ones (Retriever)
guardrails      : input validation, medical/emergency refusal, fallbacks
rag_pipeline    : retrieve -> compose -> generate grounded answers
logging_setup   : file logging + a JSONL audit trail of every interaction
reliability     : consistency / grounding / safety evaluation harness
"""

__version__ = "0.1.0"
