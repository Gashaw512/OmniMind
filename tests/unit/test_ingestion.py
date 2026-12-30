from io import BytesIO

import pytest
from openpyxl import Workbook

from packages.knowledge.ingestion import (
    CHUNK_OVERLAP,
    UnsupportedDocument,
    extract_text,
    normalize_text,
    split_chunks,
)


def test_extract_normalizes_text_and_splits_overlapping_chunks() -> None:
    content = extract_text("policy.md", b"Refunds   are available.\n\n\nContact support.")
    assert content == "Refunds are available.\n\nContact support."
    chunks = split_chunks("x" * 2500)
    assert len(chunks) == 3
    assert chunks[0][-CHUNK_OVERLAP:] == chunks[1][:CHUNK_OVERLAP]


def test_csv_and_xlsx_extract_tabular_values() -> None:
    assert "department | leave days" in extract_text(
        "policy.csv", b"department,leave days\nengineering,24\n"
    )
    workbook = Workbook()
    workbook.active.append(["department", "leave days"])
    workbook.active.append(["engineering", 24])
    buffer = BytesIO()
    workbook.save(buffer)
    extracted = extract_text("policy.xlsx", buffer.getvalue())
    assert "engineering | 24" in extracted


def test_reject_unsupported_file_and_invalid_office_archive() -> None:
    with pytest.raises(UnsupportedDocument):
        extract_text("script.exe", b"not a document")
    with pytest.raises(UnsupportedDocument):
        extract_text("policy.docx", b"PK but not an office archive")


def test_normalize_empty_content() -> None:
    assert normalize_text(" \n\t \n") == ""
