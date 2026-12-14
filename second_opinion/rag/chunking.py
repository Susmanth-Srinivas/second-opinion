"""Splits a policy document into small pieces (chunks) for search.

A policy file is plain text with one "## " heading per section. Each section
is cut into chunks of a few paragraphs. Every chunk remembers which document
and section it came from, so an answer can cite its source.
"""

from pathlib import Path

MAX_CHUNK_CHARACTERS = 1500   # roughly 250 words
OVERLAP_PARAGRAPHS = 1        # paragraphs repeated at the start of the next chunk


def split_into_sections(text: str) -> tuple[str, list[tuple[str, list[str]]]]:
    """Return the document title and a list of (section heading, paragraphs)."""
    title = ""
    sections = []
    for block in text.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        if block.startswith("# "):
            title = block[2:].split("\n")[0]
        elif block.startswith("## "):
            sections.append((block[3:], []))
        elif sections:
            sections[-1][1].append(block)
    return title, sections


def pack_paragraphs(paragraphs: list[str], max_characters: int, overlap: int) -> list[str]:
    """Group paragraphs into chunks that stay under the size limit."""
    chunks = []
    current = []
    for paragraph in paragraphs:
        size = sum(len(p) for p in current) + len(paragraph)
        if current and size > max_characters:
            chunks.append("\n\n".join(current))
            # Start the next chunk with the end of this one, so a rule that
            # runs across the cut is not lost.
            current = current[-overlap:] if overlap else []
        current.append(paragraph)
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def chunk_document(
    path: Path,
    max_characters: int = MAX_CHUNK_CHARACTERS,
    overlap: int = OVERLAP_PARAGRAPHS,
) -> list[dict]:
    """Return the chunks of one policy file, each with its source details."""
    path = Path(path)
    title, sections = split_into_sections(path.read_text(encoding="utf-8"))

    chunks = []
    for section, paragraphs in sections:
        for text in pack_paragraphs(paragraphs, max_characters, overlap):
            chunks.append(
                {
                    "id": f"{path.stem}-{len(chunks):04d}",
                    "document": title,
                    "section": section,
                    "source_file": path.name,
                    # The heading is put in front of the text, so the chunk
                    # still makes sense when read on its own.
                    "text": f"{section}\n\n{text}",
                }
            )
    return chunks


def chunk_folder(folder: Path) -> list[dict]:
    """Return the chunks of every policy file in a folder."""
    chunks = []
    for path in sorted(Path(folder).glob("*.md")):
        if path.name != "README.md":
            chunks += chunk_document(path)
    return chunks
