from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.deps import get_current_org, require_min_role
from packages.core.database import get_db
from packages.identity.models import MemberRole, Organization
from packages.research.schemas import ReportRead
from packages.research.service import get_report, list_reports

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=list[ReportRead])
async def get_reports(
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
    org: Organization = Depends(get_current_org),
    _membership=Depends(require_min_role(MemberRole.viewer)),
    db: AsyncSession = Depends(get_db),
) -> list[ReportRead]:
    items = await list_reports(db, org.id, q=q, limit=limit, offset=offset)
    return [ReportRead.model_validate(item) for item in items]


@router.get("/{report_id}", response_model=ReportRead)
async def get_report_by_id(
    report_id: UUID,
    org: Organization = Depends(get_current_org),
    _membership=Depends(require_min_role(MemberRole.viewer)),
    db: AsyncSession = Depends(get_db),
) -> ReportRead:
    report = await get_report(db, report_id, org.id)
    return ReportRead.model_validate(report)
