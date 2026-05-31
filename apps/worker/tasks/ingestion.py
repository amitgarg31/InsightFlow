import asyncio
from uuid import UUID

from apps.worker.celery_app import celery_app
from packages.core.database import async_session_factory
from packages.documents.service import ingest_document


@celery_app.task(name="documents.ingest")
def ingest(document_id: str):
    asyncio.run(_ingest(UUID(document_id)))


async def _ingest(document_id: UUID):
    async with async_session_factory() as db:
        await ingest_document(db, document_id)
        await db.commit()
