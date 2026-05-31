from collections.abc import Callable
from uuid import UUID

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.core.database import get_db
from packages.core.exceptions import ForbiddenError, NotFoundError, UnauthorizedError
from packages.core.security import get_user_id_from_token
from packages.identity.models import MemberRole, Organization, User
from packages.identity.service import get_membership, require_role

bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not credentials:
        raise UnauthorizedError("Authorization header missing")
    user_id = get_user_id_from_token(credentials.credentials)
    result = await db.execute(select(User).where(User.id == user_id, User.is_active.is_(True)))
    user = result.scalar_one_or_none()
    if not user:
        raise UnauthorizedError("User not found")
    return user


async def get_current_org(
    org_id: UUID = Header(alias="X-Org-Id"),
    db: AsyncSession = Depends(get_db),
) -> Organization:
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise NotFoundError("Organization not found")
    return org


async def require_org_member(
    user: User = Depends(get_current_user),
    org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
):
    membership = await get_membership(db, user.id, org.id)
    if not membership:
        raise ForbiddenError("Not a member of this organization")
    return membership


def require_min_role(role: MemberRole) -> Callable:
    async def dependency(membership=Depends(require_org_member)):
        require_role(membership, role)
        return membership

    return dependency
