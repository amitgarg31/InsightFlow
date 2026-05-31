from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.documents.service import retrieve_context
from packages.research.agents import run_agent
from packages.research.models import AgentRun, AgentRunStatus, AgentType, LLMUsageEvent, Report, ResearchRequest, ResearchStatus


async def run_pipeline(db: AsyncSession, request: ResearchRequest) -> None:
    request.status = ResearchStatus.PROCESSING
    subject = request.company_name or request.startup_name or request.custom_query or "unknown"
    context_hits = await retrieve_context(db=db, org_id=request.org_id, query=subject, limit=8)
    context = "\n\n".join([hit["payload"].get("content", "") for hit in context_hits])

    outputs: dict[str, dict] = {}
    for agent_type in [AgentType.research, AgentType.competitor, AgentType.risk, AgentType.opportunity]:
        run = AgentRun(research_request_id=request.id, agent_type=agent_type, status=AgentRunStatus.RUNNING)
        db.add(run)
        await db.flush()
        result = await run_agent(agent_type, subject, context)
        run.status = AgentRunStatus.COMPLETED
        run.output = result.output
        run.input_tokens = result.input_tokens
        run.output_tokens = result.output_tokens
        run.completed_at = datetime.now(UTC)
        outputs[agent_type.value] = result.output
        db.add(
            LLMUsageEvent(
                org_id=request.org_id,
                research_request_id=request.id,
                provider=result.provider,
                model=result.model,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
                cost_usd=0,
            )
        )

    report_run = AgentRun(research_request_id=request.id, agent_type=AgentType.report, status=AgentRunStatus.RUNNING)
    db.add(report_run)
    await db.flush()
    report_result = await run_agent(AgentType.report, subject, str(outputs))
    report_run.status = AgentRunStatus.COMPLETED
    report_run.output = report_result.output
    report_run.input_tokens = report_result.input_tokens
    report_run.output_tokens = report_result.output_tokens
    report_run.completed_at = datetime.now(UTC)

    sections = {
        "executive_summary": report_result.output.get("summary", ""),
        "business_overview": outputs.get("research", {}).get("summary", ""),
        "market_analysis": outputs.get("research", {}).get("summary", ""),
        "competitor_analysis": outputs.get("competitor", {}),
        "swot": {"strengths": [], "weaknesses": [], "opportunities": [], "threats": []},
        "risks": outputs.get("risk", {}).get("key_points", []),
        "opportunities": outputs.get("opportunity", {}).get("key_points", []),
        "recommendations": report_result.output.get("key_points", []),
        "confidence_score": report_result.output.get("confidence", 0.7),
    }
    report = (
        await db.execute(select(Report).where(Report.research_request_id == request.id))
    ).scalar_one_or_none()
    if not report:
        report = Report(
            research_request_id=request.id,
            org_id=request.org_id,
            sections=sections,
            confidence_score=sections["confidence_score"],
            citations=[{"chunk_id": str(h["payload"].get("chunk_id"))} for h in context_hits],
        )
        db.add(report)
    else:
        report.sections = sections
        report.confidence_score = sections["confidence_score"]
    request.status = ResearchStatus.COMPLETED
