import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.core.exceptions import ConflictError, ForbiddenError, NotFoundError, UnauthorizedError, ValidationError
from packages.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from packages.identity.models import MemberRole, Organization, OrganizationMember, User
from packages.identity.schemas import OrgCreate, UserRegister


async def register_user(db: AsyncSession, data: UserRegister) -> User:
    existing = await db.execute(select(User).where(User.email == data.email))
    if existing.scalar_one_or_none():
        raise ConflictError("Email already registered")
    user = User(email=data.email, password_hash=hash_password(data.password))
    db.add(user)
    await db.flush()
    return user


async def authenticate(db: AsyncSession, email: str, password: str) -> User:
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid email or password")
    if not user.is_active:
        raise UnauthorizedError("Account is inactive")
    return user


def issue_tokens(user: User) -> tuple[str, str]:
    subject = str(user.id)
    return create_access_token(subject), create_refresh_token(subject)


async def refresh_access_token(db: AsyncSession, refresh_token: str) -> str:
    payload = decode_token(refresh_token, "refresh")
    user_id = uuid.UUID(payload["sub"])
    result = await db.execute(select(User).where(User.id == user_id, User.is_active.is_(True)))
    user = result.scalar_one_or_none()
    if not user:
        raise UnauthorizedError("User not found")
    return create_access_token(str(user.id))


async def create_organization(db: AsyncSession, user: User, data: OrgCreate) -> Organization:
    existing = await db.execute(select(Organization).where(Organization.slug == data.slug))
    if existing.scalar_one_or_none():
        raise ConflictError("Organization slug already exists")
    org = Organization(name=data.name, slug=data.slug)
    db.add(org)
    await db.flush()
    member = OrganizationMember(org_id=org.id, user_id=user.id, role=MemberRole.owner)
    db.add(member)
    await db.flush()
    return org


async def list_user_orgs(db: AsyncSession, user_id: uuid.UUID) -> list[Organization]:
    result = await db.execute(
        select(Organization)
        .join(OrganizationMember)
        .where(OrganizationMember.user_id == user_id)
    )
    return list(result.scalars().all())


async def get_membership(
    db: AsyncSession, user_id: uuid.UUID, org_id: uuid.UUID
) -> OrganizationMember | None:
    result = await db.execute(
        select(OrganizationMember).where(
            OrganizationMember.user_id == user_id,
            OrganizationMember.org_id == org_id,
        )
    )
    return result.scalar_one_or_none()


async def require_membership(
    db: AsyncSession, user_id: uuid.UUID, org_id: uuid.UUID
) -> OrganizationMember:
    member = await get_membership(db, user_id, org_id)
    if not member:
        raise ForbiddenError("Not a member of this organization")
    return member


ROLE_HIERARCHY = {
    MemberRole.viewer: 0,
    MemberRole.analyst: 1,
    MemberRole.admin: 2,
    MemberRole.owner: 3,
}


def require_role(member: OrganizationMember, minimum: MemberRole) -> None:
    if ROLE_HIERARCHY[member.role] < ROLE_HIERARCHY[minimum]:
        raise ForbiddenError(f"Requires {minimum.value} role or higher")


async def add_member(
    db: AsyncSession, org_id: uuid.UUID, email: str, role: MemberRole
) -> OrganizationMember:
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user:
        raise NotFoundError(f"User with email {email} not found")
    existing = await get_membership(db, user.id, org_id)
    if existing:
        raise ConflictError("User is already a member")
    member = OrganizationMember(org_id=org_id, user_id=user.id, role=role)
    db.add(member)
    await db.flush()
    return member


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        raise ValidationError("Invalid organization name")
    return slug
