from datetime import UTC, datetime, timedelta

from sqlalchemy import delete

from apps.worker.celery_app import celery_app
from packages.core.database import async_session_factory
from packages.research.models import LLMUsageEvent


@celery_app.task(name="maintenance.cleanup_usage")
def cleanup_usage():
    import asyncio

    asyncio.run(_cleanup())


async def _cleanup():
    cutoff = datetime.now(UTC) - timedelta(days=365)
    async with async_session_factory() as db:
        await db.execute(delete(LLMUsageEvent).where(LLMUsageEvent.created_at < cutoff))
        await db.commit()
import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete

from apps.worker.celery_app import celery_app
from packages.core.database import async_session_factory
from packages.research.models import QAMessage


@celery_app.task(name="apps.worker.tasks.maintenance.purge_old_qa_messages")
def purge_old_qa_messages(days: int = 90) -> dict:
    async def _run() -> dict:
        cutoff = datetime.now(UTC) - timedelta(days=days)
        async with async_session_factory() as db:
            result = await db.execute(delete(QAMessage).where(QAMessage.created_at < cutoff))
            await db.commit()
            return {"deleted": result.rowcount or 0}

    return asyncio.run(_run())
