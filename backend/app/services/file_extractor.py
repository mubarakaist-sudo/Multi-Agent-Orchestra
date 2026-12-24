"""Server-side text extraction for uploaded PDF, Word, Excel, CSV, and text files."""
import csv
import io
from pathlib import Path
from typing import Tuple

MAX_FILE_SIZE_BYTES = 4 * 1024 * 1024  # 4 MB (under Vercel 4.5 MB limit & MongoDB 16 MB limit)
MAX_EXTRACTED_CHARS = 30_000

SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".xlsx",
    ".xlsm",
    ".csv",
    ".txt",
    ".md",
    ".json",
}

UNSUPPORTED_LEGACY_EXTENSIONS = {".doc", ".xls"}


def validate_file(filename: str, size_bytes: int) -> str:
    """Validates filename extension and size. Returns normalized lowercase extension."""
    ext = Path(filename or "").suffix.lower()
    if ext in UNSUPPORTED_LEGACY_EXTENSIONS:
        raise ValueError(
            f"Legacy '{ext}' format is not supported. Please save the file as '{ext}x' and upload again."
        )
    if ext not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(f"Unsupported file type '{ext or 'unknown'}'. Supported formats: {allowed}.")
    if size_bytes <= 0:
        raise ValueError("Uploaded file is empty.")
    if size_bytes > MAX_FILE_SIZE_BYTES:
        max_mb = MAX_FILE_SIZE_BYTES // (1024 * 1024)
        raise ValueError(f"File exceeds the {max_mb} MB size limit.")
    return ext


def _truncate(text: str) -> Tuple[str, bool]:
    if len(text) > MAX_EXTRACTED_CHARS:
        return text[:MAX_EXTRACTED_CHARS] + "\n\n[...content truncated due to length limit...]", True
    return text, False


def _extract_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    parts = []
    for idx, page in enumerate(reader.pages, start=1):
        page_text = (page.extract_text() or "").strip()
        if page_text:
            parts.append(f"[Page {idx}]\n{page_text}")
    return "\n\n".join(parts)


def _extract_docx(data: bytes) -> str:
    from docx import Document

    doc = Document(io.BytesIO(data))
    parts = []
    for p in doc.paragraphs:
        if p.text.strip():
            parts.append(p.text.strip())
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def _extract_xlsx(data: bytes) -> str:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    parts = []
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows = []
            for row in ws.iter_rows(values_only=True):
                vals = ["" if v is None else str(v) for v in row]
                if any(vals):
                    rows.append("\t".join(vals))
                if len(rows) >= 500:
                    rows.append("[...sheet rows truncated at 500...]")
                    break
            if rows:
                parts.append(f"[Sheet: {sheet_name}]\n" + "\n".join(rows))
    finally:
        wb.close()
    return "\n\n".join(parts)


def _extract_csv(data: bytes) -> str:
    decoded = data.decode("utf-8", errors="replace")
    reader = csv.reader(io.StringIO(decoded))
    rows = []
    for row in reader:
        if any(cell.strip() for cell in row):
            rows.append(", ".join(row))
        if len(rows) >= 1000:
            rows.append("[...CSV rows truncated at 1000...]")
            break
    return "\n".join(rows)


def extract_text(filename: str, data: bytes) -> Tuple[str, bool]:
    """
    Validates and extracts plain text from uploaded file bytes.
    Returns (extracted_text, truncated).
    """
    ext = validate_file(filename, len(data))
    try:
        if ext == ".pdf":
            raw = _extract_pdf(data)
        elif ext == ".docx":
            raw = _extract_docx(data)
        elif ext in (".xlsx", ".xlsm"):
            raw = _extract_xlsx(data)
        elif ext == ".csv":
            raw = _extract_csv(data)
        else:
            raw = data.decode("utf-8", errors="replace")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Could not read '{filename}': {type(exc).__name__}") from exc

    return _truncate(raw.strip())
