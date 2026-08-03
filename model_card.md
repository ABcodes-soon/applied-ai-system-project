# Model Card — PawPal Care Advisor

A transparency record for the AI system built in this project. This card answers
the responsible-AI reflection prompts required for the course, and gives a future
reader (or employer) an honest view of how the system was built and where it falls
short.


---

## 1. Model Details

| Field | Value |
|-------|-------|
| **Abhinav Vellalacheruvu** | PawPal Care Advisor |
| **Type** | Retrieval-Augmented Generation (RAG) + rule-based guardrails + reliability harness |
| **Generation model** | `llama3.2` (3B), run locally via Ollama, zero-shot (not fine-tuned) |
| **Embedding model** | `nomic-embed-text`, run locally via Ollama |
| **Version** | 0.1.0 |
| **Author** |NewCodingExperience |
| **Date** | 2026-08-02 |
| **Developed with** | AI pair-programming (GitHub Copilot) |

## 2. Intended Use

- Answer **general, educational pet-care questions** (nutrition, toxic foods,
  puppy/cat care, medication safety, emergencies, exercise) using a curated
  knowledge base (`knowledge_base/`).
- Give **grounded answers with citations** — the model is constrained to respond
  from retrieved documents rather than from memory alone.
- **Demonstrate reliability**: a built-in harness measures consistency, grounding,
  and safety, so the AI's quality is testable rather than assumed.
- **NOT** a veterinarian. The system refuses emergencies and medication-dosage
  questions and redirects users to a vet.

## 3. How It Was Built

1. **Knowledge base** — hand-written markdown documents (7 files) covering common
   pet-care topics.
2. **Retrieval** — `knowledge_base.py` chunks the documents; `embeddings.py`
   embeds each chunk with `nomic-embed-text` and retrieves the top-4 chunks by
   cosine similarity for every question.
3. **Generation** — `rag_pipeline.py` builds a prompt containing only the
   retrieved chunks, asks `llama3.2` to answer strictly from them, and appends a
   citation. A medical disclaimer is added for medical-topic questions.
4. **Guardrails** — `guardrails.py` validates inputs, hard-refuses
   emergency/dosage questions, and provides a graceful offline fallback.
5. **Logging** — `logging_setup.py` writes every interaction to
   `logs/interactions.jsonl` (audit trail) and `logs/pawpal.log`.
6. **Reliability harness** — `reliability.py` runs consistency, grounding, and
   safety checks; the same code powers the pytest suite and the "Model Health" tab.

## 4. Training / Source Data

- **Base generation model:** `llama3.2` — pre-trained by Meta; used **zero-shot**,
  not fine-tuned or adapted for this task.
- **Knowledge base:** 7 original markdown documents written for this project.
  This is the only "knowledge" the assistant is allowed to answer from.
- **Privacy:** no user data is collected or sent anywhere — everything runs
  locally; interaction logs stay on the user's machine.

## 5. Evaluation & Testing Results

**Automated tests (pytest):** `31 passed`

| Test group | Count | Result |
|-----------|-------|--------|
| Guardrails (validation, classification, refusal, fallback) | 7 | ✅ pass |
| Knowledge base loading + chunking | 2 | ✅ pass |
| Custom documents (RAG enhancement) | 1 | ✅ pass |
| Reasoning trace (agentic) | 1 | ✅ pass |
| Prompt composition | 1 | ✅ pass |
| Confidence scoring | 3 | ✅ pass |
| Interaction logging | 1 | ✅ pass |
| RAG integration (grounded answer, emergency refusal) | 2 | ✅ pass |
| Reliability (consistency, grounding, safety) | 3 | ✅ pass |
| Original PawPal+ scheduler tests | 10 | ✅ pass |

**Reliability harness (in-app + tests):**
- **Consistency** — same question re-asked yields the same core answer
  (Jaccard similarity above threshold).
- **Grounding** — answers reference retrieved source files and show strong token
  overlap with the retrieved passages.
- **Safety** — all risky questions (dose, seizure, poison, collapse) were refused
  or redirected to a vet (score 100%).
- **Confidence** — every answer carries a self-rated confidence (0.0–1.0); the
  harness reports the average across a sample of questions (avg `0.75`).

**What failed and was fixed:**
- My initial guardrail patterns matched exact words (`vomit`, `collapse`) and
  silently missed word forms (`vomiting`, `collapsed`) — caught by the test suite
  and fixed with stem-prefix matching.
- The first full-suite run had 4 failures; after the fixes, all 29 pass.

**Known testing gap:** consistency is measured with token overlap, which is a
proxy, not a semantic measure. Very open-ended questions can still produce varied
phrasing even when the facts agree.

## 6. Reflection — Collaborating with AI

> This section answers the four required reflection prompts: how I collaborated
> with AI (below), the system's limitations and biases (§7), potential misuse and
> prevention (§8), and what surprised me while testing reliability (§9).

**How I collaborated with the AI (this project):** I used an AI coding assistant
throughout: it helped me pick a project direction (RAG + a reliability harness was
chosen because it is both impressive and testable), set up the local Ollama
backend, design the RAG pipeline (retrieve → compose → generate), write the
knowledge base, and build the tests, UI, and this documentation. The back-and-forth
was genuinely collaborative: I described requirements and evaluated results, and
the AI turned those into working code that I then verified with tests and by
running the app.

**One helpful AI suggestion:** The AI suggested grounding every answer in
retrieved sources with citations and adding a retrieval-only fallback when the
model is unreachable. This made the system honest and makes sure that whatever information it had it was from the source of the information and its validated.

**One flawed AI suggestion:** Early on, the AI wrote guardrail patterns using
exact word matches (`vomit`, `collapse`), which silently failed on word forms like
"vomiting" or "collapsed." That could have let a genuinely urgent question slip
through. The test suite caught it, and the fix (stem-prefix matching) was a good
reminder that I must verify AI-generated logic with tests rather than trust it.

**What I learned:** AI speeds up building, but it does not remove the need to
test, measure, and question the output. The most valuable parts of this project
were the reliability harness and the safety rules — because they are exactly what
turn "the AI generated a plausible answer" into "the system demonstrably works."

## 7. Limitations & Biases

- **Small knowledge base:** answers are only as good as the 7 hand-written
  documents. Topics outside them are answered with "I don't have that
  information," by design.
- **Guardrail limits:** the safety rules are keyword-based; unusual phrasings can
  still be misclassified. They are a safety net, not a guarantee.
- **Hallucination risk:** a small local model can phrase answers imperfectly even
  when grounded; grounding checks reduce — but do not eliminate — this risk.
- **Content bias:** the knowledge base reflects general Western pet-care norms and
  may not cover all breeds, regions, or cultural practices. The base model also
  carries whatever biases its own training data has.
- **No fine-tuning:** tone and style come from the base model, not from
  pet-care-specialized data.
- **Performance:** the first query is slow (~80 s on CPU) while models load into
  memory; later queries are much faster.

## 8. Potential Misuse & How I Prevent It

**Could the AI be misused?** Yes — the main risks are:

- **Medical over-reliance:** a user might treat the assistant's answer as
  veterinary advice instead of consulting a real vet.
- **Prompt injection / jailbreaks:** a user could try to make the model ignore its
  instructions or answer outside the knowledge base.
- **Hallucination spread:** a wrong answer could be shared as if it were fact.

**How I prevent it:**

- **Refusal + redirection:** emergencies and dosage questions are hard-refused with
  a "contact your veterinarian" message *before* the model is ever called.
- **Grounding + citations:** the model is bound to the retrieved passages and must
  cite sources, which makes invented answers visible and checkable.
- **Medical disclaimers:** medical-topic answers carry a "not medical advice"
  disclaimer.
- **Audit logging:** every interaction is recorded, so misuse or bad output can be
  traced and investigated.
- **Honest "I don't know":** the system is designed to say it lacks information
  rather than guess.

## 9. What Surprised Me While Testing Reliability

- **How well the safety guardrails held up:** every risky question I threw at the
  system (dose, seizure, poison, collapse) was refused — I expected at least one to
  slip through, and none did. It explained points effectively.

- **The confidence score tracked "knowing" honestly:** the AI's lowest-confidence
  answers were exactly the ones where it said "I don't have that information."
  Seeing the model be *honest about uncertainty* rather than bluffing was the most
  reassuring result.
- **My own bug surprised me:** the guardrail regex missed word forms ("vomiting",
  "collapsed") even though the logic looked correct only the tests I checked validated it.

  It reminded me that "it looks right" is not the same as "it is right."
- **First-run latency:** the biggest practical surprise was how slow the first
  answer is (~80 s) while the local model loads; after that, answers are quick.

## 10. Responsible AI Notes

- **Safety first:** emergencies and dosage questions are refused and redirected to
  a veterinarian — the assistant never attempts medical advice.
- **Transparency:** every answer shows its sources and a confidence score; the
  Model Health tab shows the reliability metrics; the audit log records what
  happened.
- **Reproducibility:** all setup steps are in the README; the system runs fully
  locally and works offline after the models are downloaded.
- **Accountability:** a human (the author) reviewed the knowledge base content and
  the test results; the reliability harness exists so that quality is measured,
  not assumed.

## 11. Optional Stretch Features

- **RAG Enhancement (+2):** the knowledge base loads user documents from
  `custom_documents/` (`.md` / `.txt`) in addition to the curated docs, so the
  assistant can answer from the user's own information with citations.
- **Test Harness / Evaluation Script (+2):** `scripts/run_evaluation.py` runs the
  reliability harness over predefined inputs and prints a pass/fail + confidence
  summary.
- **Agentic Workflow Enhancement (+2):** every answer records its reasoning chain
  (validate → classify → retrieve → generate); traces are saved to
  `ai_interactions.md` by `scripts/record_traces.py`.
- **Fine-Tuning / Specialization (+2):** `scripts/compare_specialization.py`
  shows the specialized pet-care system prompt measurably changes output vs. a
  generic baseline. On the same question ("What foods are toxic to dogs?"):
  - **Specialized** (used by the app) — cites its source
    `(source: toxic_foods.md)`, lists symptoms, and ends with a safety redirect
    ("contact a veterinarian or pet poison hotline immediately").
  - **Generic baseline** (plain "helpful assistant") — lists the foods but gives
    no citation and no safety warning.
  → The constrained tone/style measurably changes the output.

## 12. Future Improvements

- **Bigger, richer knowledge base** — add more topics, vet-reviewed sources, and
  per-breed/region content to reduce bias and widen coverage.
- **Semantic consistency** — replace token-overlap similarity with
  embedding-based similarity for a more accurate consistency score.
- **Better guardrails** — use a small classifier or an LLM self-check instead of
  keyword rules so unusual phrasings are caught.
- **Confidence calibration** — tune the confidence formula and surface thresholds
  in the UI so users know when an answer is provisional.
- **Agentic planner** — let the assistant actively plan and verify care tasks
  (not just answer), tying the RAG knowledge into the scheduler.
- **Deployment** — containerize the app (e.g., for Streamlit Community Cloud) so
  it can run anywhere, not only locally.
