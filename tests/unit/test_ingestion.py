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


def test_extract_pdf_text() -> None:
    content = b"BT /F1 12 Tf 20 100 Td (Refund policy) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode())
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode()
    )

    assert extract_text("policy.pdf", bytes(pdf)) == "Refund policy"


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
