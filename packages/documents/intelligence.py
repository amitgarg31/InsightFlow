from dataclasses import dataclass
from io import BytesIO

from docx import Document as DocxDocument
from pypdf import PdfReader


@dataclass
class ParsedChunk:
    index: int
    content: str
    page: int | None = None


def parse_pdf(content: bytes) -> list[ParsedChunk]:
    reader = PdfReader(BytesIO(content))
    chunks: list[ParsedChunk] = []
    for i, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        if text:
            chunks.append(ParsedChunk(index=len(chunks), content=text, page=i + 1))
    return chunks


def parse_docx(content: bytes) -> list[ParsedChunk]:
    doc = DocxDocument(BytesIO(content))
    text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return chunk_text(text)


def chunk_text(text: str, chunk_size: int = 1200, overlap: int = 200) -> list[ParsedChunk]:
    cleaned = text.strip()
    if not cleaned:
        return []
    chunks: list[ParsedChunk] = []
    start = 0
    idx = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        chunks.append(ParsedChunk(index=idx, content=cleaned[start:end]))
        idx += 1
        if end == len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return chunks
