from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.deps import get_current_org, get_current_user, require_min_role
from apps.worker.tasks.research import run_research_pipeline
from packages.core.database import get_db
from packages.core.rate_limit import check_research_rate_limit
from packages.identity.models import MemberRole, Organization, User
from packages.research.models import ResearchStatus
from packages.research.schemas import ResearchRequestCreate, ResearchRequestRead
from packages.research.service import (
    cancel_research_request,
    create_research_request,
    get_research_request,
    list_research_requests,
)

router = APIRouter(prefix="/research", tags=["research"])


@router.post("", response_model=ResearchRequestRead)
async def create_request(
    payload: ResearchRequestCreate,
    user: User = Depends(get_current_user),
    org: Organization = Depends(get_current_org),
    _membership=Depends(require_min_role(MemberRole.analyst)),
    db: AsyncSession = Depends(get_db),
) -> ResearchRequestRead:
    await check_research_rate_limit(str(org.id))
    req = await create_research_request(db, org.id, user.id, payload)
    run_research_pipeline.delay(str(req.id))
    return ResearchRequestRead.model_validate(req)


@router.get("", response_model=list[ResearchRequestRead])
async def list_requests(
    status: ResearchStatus | None = None,
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
    org: Organization = Depends(get_current_org),
    _membership=Depends(require_min_role(MemberRole.viewer)),
    db: AsyncSession = Depends(get_db),
) -> list[ResearchRequestRead]:
    requests = await list_research_requests(db, org.id, status=status, q=q, limit=limit, offset=offset)
    return [ResearchRequestRead.model_validate(item) for item in requests]


@router.get("/{request_id}", response_model=ResearchRequestRead)
async def get_request(
    request_id: UUID,
    org: Organization = Depends(get_current_org),
    _membership=Depends(require_min_role(MemberRole.viewer)),
    db: AsyncSession = Depends(get_db),
) -> ResearchRequestRead:
    req = await get_research_request(db, request_id, org.id)
    return ResearchRequestRead.model_validate(req)


@router.post("/{request_id}/cancel", response_model=ResearchRequestRead)
async def cancel_request(
    request_id: UUID,
    org: Organization = Depends(get_current_org),
    _membership=Depends(require_min_role(MemberRole.analyst)),
    db: AsyncSession = Depends(get_db),
) -> ResearchRequestRead:
    req = await cancel_research_request(db, request_id, org.id)
    return ResearchRequestRead.model_validate(req)
