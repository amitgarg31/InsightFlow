import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from packages.core.exceptions import ConflictError, NotFoundError, ValidationError
from packages.documents.models import Document
from packages.identity.models import MemberRole
from packages.identity.service import require_membership, require_role
from packages.research.models import Report, ResearchRequest, ResearchStatus
from packages.research.schemas import ResearchRequestCreate


async def create_research_request(
    db: AsyncSession,
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    data: ResearchRequestCreate,
) -> ResearchRequest:
    member = await require_membership(db, user_id, org_id)
    require_role(member, MemberRole.analyst)

    if not any([data.company_name, data.startup_name, data.custom_query]):
        raise ValidationError("Provide company_name, startup_name, or custom_query")

    request = ResearchRequest(
        org_id=org_id,
        created_by=user_id,
        company_name=data.company_name,
        industry=data.industry,
        startup_name=data.startup_name,
        website=data.website,
        custom_query=data.custom_query,
        status=ResearchStatus.PENDING,
    )
    db.add(request)
    await db.flush()

    if data.document_ids:
        result = await db.execute(
            select(Document).where(
                Document.id.in_(data.document_ids),
                Document.org_id == org_id,
                Document.is_deleted.is_(False),
            )
        )
        docs = list(result.scalars().all())
        for doc in docs:
            doc.research_request_id = request.id

    await db.flush()
    return request


async def get_research_request(
    db: AsyncSession, request_id: uuid.UUID, org_id: uuid.UUID
) -> ResearchRequest:
    result = await db.execute(
        select(ResearchRequest).where(
            ResearchRequest.id == request_id,
            ResearchRequest.org_id == org_id,
        )
    )
    req = result.scalar_one_or_none()
    if not req:
        raise NotFoundError("Research request not found")
    return req


async def list_research_requests(
    db: AsyncSession,
    org_id: uuid.UUID,
    status: ResearchStatus | None = None,
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[ResearchRequest]:
    query = select(ResearchRequest).where(ResearchRequest.org_id == org_id)
    if status:
        query = query.where(ResearchRequest.status == status)
    if q:
        pattern = f"%{q}%"
        query = query.where(
            or_(
                ResearchRequest.company_name.ilike(pattern),
                ResearchRequest.startup_name.ilike(pattern),
                ResearchRequest.custom_query.ilike(pattern),
            )
        )
    query = query.order_by(ResearchRequest.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    return list(result.scalars().all())


async def cancel_research_request(
    db: AsyncSession, request_id: uuid.UUID, org_id: uuid.UUID
) -> ResearchRequest:
    req = await get_research_request(db, request_id, org_id)
    if req.status != ResearchStatus.PENDING:
        raise ConflictError("Only PENDING requests can be cancelled")
    req.status = ResearchStatus.FAILED
    req.error_message = "Cancelled by user"
    await db.flush()
    return req


async def get_report(db: AsyncSession, report_id: uuid.UUID, org_id: uuid.UUID) -> Report:
    result = await db.execute(
        select(Report)
        .options(selectinload(Report.research_request))
        .where(Report.id == report_id, Report.org_id == org_id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise NotFoundError("Report not found")
    return report


async def list_reports(
    db: AsyncSession, org_id: uuid.UUID, q: str | None = None, limit: int = 50, offset: int = 0
) -> list[Report]:
    query = select(Report).where(Report.org_id == org_id)
    if q:
        query = query.where(
            Report.sections["executive_summary"].astext.ilike(f"%{q}%")
        )
    query = query.order_by(Report.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_report_by_request(
    db: AsyncSession, request_id: uuid.UUID, org_id: uuid.UUID
) -> Report | None:
    result = await db.execute(
        select(Report).where(
            Report.research_request_id == request_id,
            Report.org_id == org_id,
        )
    )
    return result.scalar_one_or_none()
