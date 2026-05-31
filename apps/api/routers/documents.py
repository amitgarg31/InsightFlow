from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.deps import get_current_org, get_current_user, require_min_role
from apps.worker.tasks.documents import ingest_document_task
from packages.core.database import get_db
from packages.documents.schemas import DocumentRead
from packages.documents.service import create_document, list_documents, soft_delete_document
from packages.identity.models import MemberRole, Organization, User

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentRead)
async def upload_document(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    org: Organization = Depends(get_current_org),
    _membership=Depends(require_min_role(MemberRole.analyst)),
    db: AsyncSession = Depends(get_db),
) -> DocumentRead:
    content = await file.read()
    doc = await create_document(
        db,
        org_id=org.id,
        user_id=user.id,
        filename=file.filename or "document.bin",
        mime_type=file.content_type or "application/octet-stream",
        content=content,
    )
    ingest_document_task.delay(str(doc.id))
    return DocumentRead.model_validate(doc)


@router.get("", response_model=list[DocumentRead])
async def get_documents(
    org: Organization = Depends(get_current_org),
    _membership=Depends(require_min_role(MemberRole.viewer)),
    db: AsyncSession = Depends(get_db),
) -> list[DocumentRead]:
    docs = await list_documents(db, org.id)
    return [DocumentRead.model_validate(doc) for doc in docs]


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: UUID,
    org: Organization = Depends(get_current_org),
    _membership=Depends(require_min_role(MemberRole.analyst)),
    db: AsyncSession = Depends(get_db),
) -> None:
    await soft_delete_document(db, document_id, org.id)
