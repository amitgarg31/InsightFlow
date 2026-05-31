from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.deps import get_current_user, require_min_role, require_org_member
from packages.core.database import get_db
from packages.identity.models import MemberRole, OrganizationMember, User
from packages.identity.schemas import MemberInvite, MemberRead, OrgCreate, OrgRead
from packages.identity.service import add_member, create_organization, list_user_orgs

router = APIRouter(prefix="/orgs", tags=["orgs"])


@router.get("", response_model=list[OrgRead])
async def list_orgs(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> list[OrgRead]:
    return [OrgRead.model_validate(org) for org in await list_user_orgs(db, user.id)]


@router.post("", response_model=OrgRead)
async def create_org(
    payload: OrgCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrgRead:
    org = await create_organization(db, user, payload)
    return OrgRead.model_validate(org)


@router.post("/members", response_model=MemberRead)
async def invite_member(
    payload: MemberInvite,
    membership=Depends(require_min_role(MemberRole.admin)),
    db: AsyncSession = Depends(get_db),
) -> MemberRead:
    member = await add_member(db, membership.org_id, payload.email, payload.role)
    result = await db.execute(select(User).where(User.id == member.user_id))
    user = result.scalar_one_or_none()
    out = MemberRead.model_validate(member)
    out.email = user.email if user else None
    return out


@router.get("/members", response_model=list[MemberRead])
async def list_members(membership=Depends(require_org_member), db: AsyncSession = Depends(get_db)) -> list[MemberRead]:
    result = await db.execute(
        select(OrganizationMember, User.email)
        .join(User, User.id == OrganizationMember.user_id)
        .where(OrganizationMember.org_id == membership.org_id)
    )
    members: list[MemberRead] = []
    for member, email in result.all():
        item = MemberRead.model_validate(member)
        item.email = email
        members.append(item)
    return members
