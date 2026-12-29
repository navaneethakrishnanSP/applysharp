"""Reading CVs from PDF or DOCX, and writing results to DOCX."""

import io
import re
import zipfile

import pdfplumber
from docx import Document
from docx.shared import Pt
from docx.table import Table

MIN_TEXT = 30
MAX_PAGES = 30
MAX_UNZIPPED = 50 * 1024 * 1024
BULLET = re.compile(r"^\s*[-*•–]\s+")
HEADINGS = {
    "summary", "profile", "experience", "work experience", "professional experience", "education",
    "skills", "technical skills", "projects", "certifications", "languages", "awards",
    "publications", "volunteering", "interests", "references",
}


class DocumentError(ValueError):
    """The upload cannot be used; the message is safe to show to the user."""


def _pdf_text(data: bytes) -> str:
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        if len(pdf.pages) > MAX_PAGES:
            raise DocumentError(f"has more than {MAX_PAGES} pages.")
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
            raise DocumentError("is too large once unpacked.")
    lines: list[str] = []
    for block in Document(io.BytesIO(data)).iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                cells = list(dict.fromkeys(c.text.strip() for c in row.cells))  # merged cells repeat
                lines.append(" | ".join(c for c in cells if c))
        else:
            lines.append(block.text)
    return "\n".join(lines)


def extract_text(filename: str, data: bytes, label: str) -> str:
    """Return the text of a PDF or DOCX file, or raise DocumentError."""
    is_pdf, is_docx = data.startswith(b"%PDF"), data.startswith(b"PK")
    if not (is_pdf or (is_docx and filename.lower().endswith(".docx"))):
        raise DocumentError(f"{label} must be a PDF or DOCX file.")
    try:
        text = (_pdf_text(data) if is_pdf else _docx_text(data)).strip()
    except DocumentError as e:
        raise DocumentError(f"{label} {e}") from e
    except Exception as e:  # parsers raise many types on damaged files
        raise DocumentError(f"{label} could not be opened. The file may be damaged or encrypted.") from e
    if len(text) < MIN_TEXT:
        raise DocumentError(f"{label} contains no readable text. Scanned images are not supported.")
    return text


def _is_heading(line: str) -> bool:
    name = line.strip().rstrip(":")
    return name.lower() in HEADINGS or (name.isupper() and 3 < len(name) <= 40)


def to_docx(text: str) -> bytes:
    """Lay out plain text as a single-column, ATS-friendly document."""
    # XML cannot hold most control characters
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)
    for line in (raw.rstrip() for raw in text.splitlines()):
        if not line:
            continue
        if _is_heading(line):
            doc.add_heading(line.strip().rstrip(":"), level=2)
        elif BULLET.match(line):
            doc.add_paragraph(BULLET.sub("", line), style="List Bullet")
        else:
            doc.add_paragraph(line)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()
