import asyncio
from uuid import UUID

from sqlalchemy import select

from apps.worker.celery_app import celery_app
from packages.core.database import async_session_factory
from packages.documents.models import Document, DocumentStatus
from packages.documents.service import ingest_document


@celery_app.task(name="apps.worker.tasks.documents.ingest_document")
def ingest_document_task(document_id: str) -> dict:
    async def _run() -> dict:
        async with async_session_factory() as db:
            doc = await ingest_document(db, UUID(document_id))
            await db.commit()
            return {"document_id": str(doc.id), "status": doc.status.value}

    return asyncio.run(_run())


@celery_app.task(name="apps.worker.tasks.documents.reingest_stuck_documents")
def reingest_stuck_documents() -> dict:
    async def _run() -> dict:
        async with async_session_factory() as db:
            docs = (
                await db.execute(
                    select(Document).where(
                        Document.status.in_(
                            [DocumentStatus.PARSING, DocumentStatus.CHUNKING, DocumentStatus.EMBEDDING]
                        )
                    )
                )
            ).scalars()
            count = 0
            for doc in docs:
                try:
                    await ingest_document(db, doc.id)
                    count += 1
                except Exception:  # noqa: BLE001
                    doc.status = DocumentStatus.FAILED
            await db.commit()
            return {"reprocessed": count}

    return asyncio.run(_run())
