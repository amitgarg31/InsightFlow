from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from packages.documents.models import DocumentStatus


class DocumentRead(BaseModel):
    id: UUID
    org_id: UUID
    research_request_id: UUID | None
    uploaded_by: UUID
    filename: str
    mime_type: str
    status: DocumentStatus
    error_message: str | None
    created_at: datetime

    model_config = {"from_attributes": True}
