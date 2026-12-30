import csv
import io
import re
import zipfile
from pathlib import PurePath

from docx import Document as DocxDocument
from openpyxl import load_workbook
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".markdown", ".csv", ".xlsx"}
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 150
MAX_EXTRACTED_CHARS = 5_000_000
MAX_ARCHIVE_EXPANDED_BYTES = 100 * 1024 * 1024


class UnsupportedDocument(ValueError):
    pass


def extract_text(filename: str, data: bytes) -> str:
    suffix = PurePath(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise UnsupportedDocument("Supported files: PDF, DOCX, TXT, Markdown, CSV, XLSX")
    if suffix in {".docx", ".xlsx"}:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                entries = archive.infolist()
                required = "word/document.xml" if suffix == ".docx" else "xl/workbook.xml"
                if (
                    required not in archive.namelist()
                    or sum(item.file_size for item in entries) > MAX_ARCHIVE_EXPANDED_BYTES
                ):
                    raise UnsupportedDocument(
                        "Office document is invalid or expands beyond the extraction limit"
                    )
                if any(
                    item.file_size > 0 and item.file_size / max(item.compress_size, 1) > 200
                    for item in entries
                ):
                    raise UnsupportedDocument(
                        "Office document compression ratio exceeds the safety limit"
                    )
        except zipfile.BadZipFile as exc:
            raise UnsupportedDocument("Office document is not a valid ZIP package") from exc
    if suffix in {".txt", ".md", ".markdown"}:
        text = data.decode("utf-8-sig")
    elif suffix == ".pdf":
        text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
    elif suffix == ".docx":
        doc = DocxDocument(io.BytesIO(data))
        text = "\n".join(
            [p.text for p in doc.paragraphs]
            + [
                " | ".join(cell.text for cell in row.cells)
                for table in doc.tables
                for row in table.rows
            ]
        )
    elif suffix == ".csv":
        rows = csv.reader(io.StringIO(data.decode("utf-8-sig")))
        text = "\n".join(" | ".join(cell.strip() for cell in row) for row in rows)
    else:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        try:
            text = "\n".join(
                f"[{sheet.title}]\n"
                + "\n".join(
                    " | ".join("" if cell is None else str(cell) for cell in row)
                    for row in sheet.iter_rows(values_only=True)
                )
                for sheet in workbook.worksheets
            )
        finally:
            workbook.close()
    normalized = normalize_text(text)
    if len(normalized) > MAX_EXTRACTED_CHARS:
        raise UnsupportedDocument("Extracted document text exceeds the configured processing limit")
    return normalized


def normalize_text(text: str) -> str:
    lines = [re.sub(r"[\t\u00a0 ]+", " ", line).strip() for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def split_chunks(text: str) -> list[str]:
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text):
            boundary = text.rfind("\n", start + CHUNK_SIZE // 2, end)
            if boundary > start:
                end = boundary
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end == len(text):
            break
        start = max(start + 1, end - CHUNK_OVERLAP)
    return chunks
