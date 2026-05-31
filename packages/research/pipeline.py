import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.documents.models import Document
from packages.observability.metrics import LLM_TOKENS
from packages.research.agents import run_agent
from packages.research.models import (
    AgentRun,
    AgentRunStatus,
    AgentType,
    LLMUsageEvent,
    Report,
    ResearchRequest,
    ResearchStatus,
)


async def _create_agent_run(
    db: AsyncSession,
    *,
    request_id: uuid.UUID,
    agent_type: AgentType,
) -> AgentRun:
    run = AgentRun(
        research_request_id=request_id,
        agent_type=agent_type,
        status=AgentRunStatus.RUNNING,
        prompt_version="v1",
    )
    db.add(run)
    await db.flush()
    return run


async def _track_usage(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    request_id: uuid.UUID,
    provider: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
) -> None:
    event = LLMUsageEvent(
        org_id=org_id,
        research_request_id=request_id,
        provider=provider,
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=Decimal("0"),
    )
    db.add(event)


async def orchestrate_research(db: AsyncSession, request_id: uuid.UUID) -> Report:
    req = await db.get(ResearchRequest, request_id)
    if not req:
        raise ValueError("Research request not found")
    req.status = ResearchStatus.PROCESSING
    await db.flush()

    docs_result = await db.execute(
        select(Document).where(Document.research_request_id == request_id, Document.is_deleted.is_(False))
    )
    docs = list(docs_result.scalars().all())
    doc_context = "\n".join(f"{d.filename} ({d.status.value})" for d in docs)
    subject = req.company_name or req.startup_name or req.custom_query or "Unknown subject"

    outputs: dict[str, dict] = {}
    for agent_type in [
        AgentType.research,
        AgentType.competitor,
        AgentType.risk,
        AgentType.opportunity,
        AgentType.report,
    ]:
        run = await _create_agent_run(db, request_id=request_id, agent_type=agent_type)
        try:
            result = await run_agent(agent_type, subject=subject, context=doc_context)
            outputs[agent_type.value] = result.output
            run.status = AgentRunStatus.COMPLETED
            run.output = result.output
            run.input_tokens = result.input_tokens
            run.output_tokens = result.output_tokens
            run.completed_at = datetime.now(UTC)
            await _track_usage(
                db,
                org_id=req.org_id,
                request_id=req.id,
                provider=result.provider,
                model=result.model,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
            )
            LLM_TOKENS.labels(provider=result.provider, model=result.model, type="input").inc(
                result.input_tokens
            )
            LLM_TOKENS.labels(provider=result.provider, model=result.model, type="output").inc(
                result.output_tokens
            )
        except Exception as exc:  # noqa: BLE001
            run.status = AgentRunStatus.FAILED
            run.error_message = str(exc)
            run.completed_at = datetime.now(UTC)
            req.status = ResearchStatus.FAILED
            req.error_message = str(exc)
            await db.flush()
            raise
        await db.flush()

    report = Report(
        research_request_id=req.id,
        org_id=req.org_id,
        sections={
            "executive_summary": outputs.get("report", {}).get("summary", ""),
            "business_overview": outputs.get("research", {}).get("summary", ""),
            "market_analysis": outputs.get("research", {}).get("summary", ""),
            "competitor_analysis": outputs.get("competitor", {}),
            "swot": {
                "risks": outputs.get("risk", {}).get("key_points", []),
                "opportunities": outputs.get("opportunity", {}).get("key_points", []),
            },
            "risks": outputs.get("risk", {}).get("key_points", []),
            "opportunities": outputs.get("opportunity", {}).get("key_points", []),
            "recommendations": outputs.get("report", {}).get("key_points", []),
        },
        confidence_score=float(outputs.get("report", {}).get("confidence", 0.0) or 0.0),
        citations=outputs.get("report", {}).get("citations", []),
    )
    db.add(report)
    req.status = ResearchStatus.COMPLETED
    await db.flush()
    return report
