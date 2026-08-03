# custom_documents/

Drop your **own** documents here (`.md` or `.txt`) and PawPal Care Advisor will
include them in retrieval (RAG Enhancement). This lets the assistant answer from
*your* information — for example, your vet's instructions, breed-specific notes,
or household care rules — not just the curated knowledge base.

## How it works

- The knowledge base loader reads every `*.md` and `*.txt` file in this folder
  in addition to the curated `knowledge_base/` documents.
- Retrieved custom documents are cited just like curated ones, e.g.
  `(source: custom_documents/my_vet_notes.txt)`.
- You can add, edit, or remove files anytime; just restart the app so the index
  is rebuilt.

## Example

See `sample_care_notes.txt` for a sample you can copy and adapt. A question like
*"How much food does my dog Biscuit eat?"* will then retrieve that document and
answer from it.

> Tip: keep files small and focused on one topic each — that makes retrieval
> more precise.
