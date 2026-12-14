"""Checks on splitting policy documents into chunks."""

from pathlib import Path

from second_opinion.rag import chunking

POLICY_FOLDER = Path("second_opinion/domains/lending/policies")

EXAMPLE = """# Example Rule

Source: https://example.org

## Section 1 Notices

First paragraph.

Second paragraph.

## Section 2 Records

Keep records for 25 months.
"""


def write_example(tmp_path):
    path = tmp_path / "example_rule.md"
    path.write_text(EXAMPLE)
    return path


def test_each_section_becomes_its_own_chunk(tmp_path):
    chunks = chunking.chunk_document(write_example(tmp_path))

    assert [chunk["section"] for chunk in chunks] == ["Section 1 Notices", "Section 2 Records"]
    assert chunks[0]["document"] == "Example Rule"
    assert chunks[0]["source_file"] == "example_rule.md"
    assert [chunk["id"] for chunk in chunks] == ["example_rule-0000", "example_rule-0001"]


def test_chunk_text_starts_with_its_heading(tmp_path):
    chunks = chunking.chunk_document(write_example(tmp_path))
    assert chunks[1]["text"] == "Section 2 Records\n\nKeep records for 25 months."


def test_text_before_the_first_section_is_left_out(tmp_path):
    chunks = chunking.chunk_document(write_example(tmp_path))
    assert not any("example.org" in chunk["text"] for chunk in chunks)


def test_long_sections_are_cut_with_one_paragraph_of_overlap():
    paragraphs = ["a" * 40, "b" * 40, "c" * 40, "d" * 40]
    chunks = chunking.pack_paragraphs(paragraphs, max_characters=100, overlap=1)

    assert chunks == [
        "a" * 40 + "\n\n" + "b" * 40,
        "b" * 40 + "\n\n" + "c" * 40,
        "c" * 40 + "\n\n" + "d" * 40,
    ]


def test_no_overlap_when_turned_off():
    chunks = chunking.pack_paragraphs(["a" * 60, "b" * 60], max_characters=100, overlap=0)
    assert chunks == ["a" * 60, "b" * 60]


def test_lending_policies_produce_usable_chunks():
    chunks = chunking.chunk_folder(POLICY_FOLDER)

    assert len(chunks) > 100
    ids = [chunk["id"] for chunk in chunks]
    assert len(ids) == len(set(ids))
    assert all(chunk["document"] and chunk["section"] for chunk in chunks)
    # No chunk is so long that the embedding model would cut it off.
    assert max(len(chunk["text"]) for chunk in chunks) < 4000


def test_the_rule_on_adverse_action_notices_is_in_the_chunks():
    chunks = chunking.chunk_folder(POLICY_FOLDER)
    assert any(
        "1002.9" in chunk["section"] and "statement of specific reasons" in chunk["text"].lower()
        for chunk in chunks
    )
