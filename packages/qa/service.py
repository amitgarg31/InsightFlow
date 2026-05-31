import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from packages.documents.service import retrieve_context
from packages.llm.factory import get_llm_provider
from packages.observability.metrics import LLM_TOKENS
from packages.research.models import LLMUsageEvent, QAMessage, QASession, Report
from packages.research.schemas import Citation, QAResponse


async def answer_question(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    report_id: uuid.UUID,
    user_id: uuid.UUID,
    question: str,
    session_id: uuid.UUID | None = None,
) -> QAResponse:
    result = await db.execute(
        select(Report)
        .options(selectinload(Report.qa_sessions))
        .where(Report.id == report_id, Report.org_id == org_id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise ValueError("Report not found")

    if session_id:
        session = await db.get(QASession, session_id)
    else:
        session = None
    if not session:
        session = QASession(report_id=report.id, user_id=user_id)
        db.add(session)
        await db.flush()

    hits = await retrieve_context(db=db, org_id=org_id, query=question, limit=8)
    excerpts = [h["payload"]["content"][:500] for h in hits]
    context = "\n\n".join(excerpts)
    llm = get_llm_provider()
    llm_response = await llm.complete(
        [
            {"role": "system", "content": "Answer with concise strategic insights and cite evidence."},
            {
                "role": "user",
                "content": f"Report summary:\n{report.sections}\n\nQuestion: {question}\n\nContext:\n{context}",
            },
        ]
    )
    db.add(
        LLMUsageEvent(
            org_id=org_id,
            research_request_id=report.research_request_id,
            provider=llm_response.provider,
            model=llm_response.model,
            input_tokens=llm_response.input_tokens,
            output_tokens=llm_response.output_tokens,
        )
    )
    LLM_TOKENS.labels(provider=llm_response.provider, model=llm_response.model, type="input").inc(
        llm_response.input_tokens
    )
    LLM_TOKENS.labels(provider=llm_response.provider, model=llm_response.model, type="output").inc(
        llm_response.output_tokens
    )
    citations = [
        Citation(
            chunk_id=str(h["payload"].get("chunk_id")),
            document_id=str(h["payload"].get("document_id")),
            snippet=h["payload"].get("content", "")[:240],
            page=h["payload"].get("page"),
            source_filename=h["payload"].get("filename"),
        )
        for h in hits
    ]
    db.add(
        QAMessage(
            session_id=session.id,
            role="user",
            content=question,
        )
    )
    db.add(
        QAMessage(
            session_id=session.id,
            role="assistant",
            content=llm_response.content,
            citations=[c.model_dump() for c in citations],
            confidence=0.7,
        )
    )
    await db.flush()
    return QAResponse(
        answer=llm_response.content,
        citations=citations,
        confidence=0.7,
        session_id=session.id,
    )
