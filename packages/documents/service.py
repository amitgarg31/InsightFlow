import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from packages.core.exceptions import NotFoundError, ValidationError
from packages.core.storage import delete_file, download_file, upload_file
from packages.documents.intelligence import chunk_text, parse_docx, parse_pdf
from packages.documents.models import Document, DocumentChunk, DocumentStatus
from packages.documents.vector_store import query_chunks, upsert_chunks
from packages.llm.factory import get_llm_provider


async def create_document(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    filename: str,
    mime_type: str,
    content: bytes,
) -> Document:
    storage_key = upload_file(content, filename, mime_type)
    doc = Document(
        org_id=org_id,
        uploaded_by=user_id,
        filename=filename,
        storage_key=storage_key,
        mime_type=mime_type,
        status=DocumentStatus.UPLOADED,
    )
    db.add(doc)
    await db.flush()
    return doc


async def get_document(db: AsyncSession, document_id: uuid.UUID, org_id: uuid.UUID) -> Document:
    result = await db.execute(
        select(Document)
        .options(selectinload(Document.chunks))
        .where(Document.id == document_id, Document.org_id == org_id, Document.is_deleted.is_(False))
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise NotFoundError("Document not found")
    return doc


async def list_documents(db: AsyncSession, org_id: uuid.UUID) -> list[Document]:
    result = await db.execute(
        select(Document)
        .where(Document.org_id == org_id, Document.is_deleted.is_(False))
        .order_by(Document.created_at.desc())
    )
    return list(result.scalars().all())


async def soft_delete_document(db: AsyncSession, document_id: uuid.UUID, org_id: uuid.UUID) -> None:
    doc = await get_document(db, document_id, org_id)
    doc.is_deleted = True
    delete_file(doc.storage_key)


async def ingest_document(db: AsyncSession, document_id: uuid.UUID) -> Document:
    result = await db.execute(select(Document).where(Document.id == document_id, Document.is_deleted.is_(False)))
    doc = result.scalar_one_or_none()
    if not doc:
        raise NotFoundError("Document not found")
    doc.status = DocumentStatus.PARSING
    content = download_file(doc.storage_key)

    if doc.mime_type in {"application/pdf"} or doc.filename.lower().endswith(".pdf"):
        parsed = parse_pdf(content)
    elif (
        doc.mime_type
        in {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
        or doc.filename.lower().endswith(".docx")
    ):
        parsed = parse_docx(content)
    else:
        parsed = chunk_text(content.decode("utf-8", errors="ignore"))
    if not parsed:
        raise ValidationError("Unable to parse document content")

    doc.status = DocumentStatus.CHUNKING
    await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
    await db.flush()
    for chunk in parsed:
        db.add(
            DocumentChunk(
                document_id=doc.id,
                chunk_index=chunk.index,
                content=chunk.content,
                page=chunk.page,
            )
        )
    await db.flush()

    doc.status = DocumentStatus.EMBEDDING
    llm = get_llm_provider()
    chunks_result = await db.execute(
        select(DocumentChunk).where(DocumentChunk.document_id == doc.id).order_by(DocumentChunk.chunk_index.asc())
    )
    chunks = list(chunks_result.scalars().all())
    embeddings = await llm.embed([c.content for c in chunks])
    points = []
    for chunk, emb in zip(chunks, embeddings, strict=False):
        point_id = str(uuid.uuid4())
        chunk.qdrant_point_id = point_id
        points.append(
            (
                point_id,
                emb,
                {
                    "org_id": str(doc.org_id),
                    "document_id": str(doc.id),
                    "chunk_id": str(chunk.id),
                    "content": chunk.content,
                    "page": chunk.page,
                    "filename": doc.filename,
                },
            )
        )
    upsert_chunks(points)
    doc.status = DocumentStatus.READY
    return doc


async def retrieve_context(
    *,
    db: AsyncSession,
    org_id: uuid.UUID,
    query: str,
    limit: int = 8,
) -> list[dict]:
    llm = get_llm_provider()
    vector = (await llm.embed([query]))[0]
    hits = query_chunks(vector, org_id=org_id, limit=limit)
    return hits
