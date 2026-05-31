from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.deps import get_current_org, get_current_user, require_min_role
from packages.core.database import get_db
from packages.identity.models import MemberRole, Organization, User
from packages.qa.service import answer_question
from packages.research.schemas import QARequest, QAResponse

router = APIRouter(prefix="/qa", tags=["qa"])


@router.post("/reports/{report_id}", response_model=QAResponse)
async def ask_question(
    report_id: UUID,
    payload: QARequest,
    session_id: UUID | None = None,
    user: User = Depends(get_current_user),
    org: Organization = Depends(get_current_org),
    _membership=Depends(require_min_role(MemberRole.viewer)),
    db: AsyncSession = Depends(get_db),
) -> QAResponse:
    return await answer_question(
        db,
        org_id=org.id,
        report_id=report_id,
        user_id=user.id,
        question=payload.question,
        session_id=session_id,
    )
