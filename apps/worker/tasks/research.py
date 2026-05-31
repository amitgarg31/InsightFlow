import asyncio
from uuid import UUID

from sqlalchemy import select

from apps.worker.celery_app import celery_app
from packages.core.database import async_session_factory
from packages.research.models import ResearchRequest, ResearchStatus
from packages.research.orchestrator import run_pipeline


@celery_app.task(name="research.run")
def run_research(request_id: str):
    asyncio.run(_run_research(UUID(request_id)))


async def _run_research(request_id: UUID):
    async with async_session_factory() as db:
        request = (
            await db.execute(select(ResearchRequest).where(ResearchRequest.id == request_id))
        ).scalar_one_or_none()
        if not request:
            return
        try:
            await run_pipeline(db, request)
            await db.commit()
        except Exception as exc:
            request.status = ResearchStatus.FAILED
            request.error_message = str(exc)
            await db.commit()
import asyncio
from uuid import UUID

from apps.worker.celery_app import celery_app
from packages.core.database import async_session_factory
from packages.research.pipeline import orchestrate_research


@celery_app.task(name="apps.worker.tasks.research.run_research_pipeline")
def run_research_pipeline(request_id: str) -> dict:
    async def _run() -> dict:
        async with async_session_factory() as db:
            report = await orchestrate_research(db, UUID(request_id))
            await db.commit()
            return {"report_id": str(report.id), "request_id": request_id}

    return asyncio.run(_run())
