"""Load, chunk, and hold the pet-care knowledge base.

The knowledge base is a folder of Markdown files under ``knowledge_base/``.
This module reads them and splits them into small, self-contained chunks that
the retrieval layer can search. Each chunk remembers which source file and
heading it came from so that answers can carry citations back to the original
document.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .config import CHUNK_SIZE, CUSTOM_DOCS_DIR, KNOWLEDGE_BASE_DIR


@dataclass(frozen=True)
class Chunk:
    """A single retrievable unit of knowledge."""

    id: str
    source: str      # e.g. "knowledge_base/toxic_foods.md"
    heading: str     # most recent markdown heading for context
    text: str


@dataclass
class KnowledgeBase:
    """In-memory collection of chunks loaded from markdown folders."""

    chunks: list[Chunk] = field(default_factory=list)

    @classmethod
    def load(
        cls,
        directory: Path | str = KNOWLEDGE_BASE_DIR,
        extra_dirs: list[Path | str] | None = None,
    ) -> "KnowledgeBase":
        """Load every ``*.md`` / ``*.txt`` file and chunk it.

        ``extra_dirs`` defaults to the project's ``custom_documents/`` folder so
        users can drop in their own documents (RAG Enhancement stretch feature).
        """
        kb = cls()
        dirs = [Path(directory)] + [Path(d) for d in (extra_dirs or [CUSTOM_DOCS_DIR])]
        for folder in dirs:
            if not folder.is_dir():
                continue
            for pattern in ("*.md", "*.txt"):
                for doc_file in sorted(folder.glob(pattern)):
                    kb.chunks.extend(_chunk_file(doc_file))
        return kb

    def __len__(self) -> int:
        return len(self.chunks)

    def summary(self) -> list[dict]:
        """Human-readable overview used by the UI."""
        by_source: dict[str, int] = {}
        for chunk in self.chunks:
            by_source[chunk.source] = by_source.get(chunk.source, 0) + 1
        return [
            {"source": source, "chunks": count}
            for source, count in sorted(by_source.items())
        ]


def _chunk_file(path: Path) -> list[Chunk]:
    """Split one Markdown file into a list of ``Chunk`` objects.

    Paragraphs (non-empty lines) are packed greedily into chunks up to
    ``CHUNK_SIZE`` characters. Each chunk carries the most recent ``#`` heading
    so retrieved snippets are still readable out of context.
    """
    text = path.read_text(encoding="utf-8")
    source = f"{path.parent.name}/{path.name}"

    blocks: list[str] = []
    heading_for_block: list[str] = []
    current_heading = ""

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            current_heading = line.lstrip("#").strip()
        blocks.append(line)
        heading_for_block.append(current_heading)

    chunks: list[Chunk] = []
    current_parts: list[str] = []
    current_heading = ""
    current_len = 0

    for block_heading, block in zip(heading_for_block, blocks):
        if block_heading:
            current_heading = block_heading
        block_len = len(block)

        if current_parts and current_len + block_len + 1 > CHUNK_SIZE:
            chunks.append(
                Chunk(
                    id=f"{path.stem}-{len(chunks)}",
                    source=source,
                    heading=current_heading,
                    text="\n".join(current_parts),
                )
            )
            current_parts = [block]
            current_len = block_len
        else:
            current_parts.append(block)
            current_len += block_len + 1

    if current_parts:
        chunks.append(
            Chunk(
                id=f"{path.stem}-{len(chunks)}",
                source=source,
                heading=current_heading,
                text="\n".join(current_parts),
            )
        )

    return chunks
