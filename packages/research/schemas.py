from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from packages.research.models import AgentRunStatus, AgentType, ResearchStatus


class ResearchRequestCreate(BaseModel):
    company_name: str | None = None
    industry: str | None = None
    startup_name: str | None = None
    website: str | None = None
    custom_query: str | None = None
    document_ids: list[UUID] = Field(default_factory=list)


class ResearchRequestRead(BaseModel):
    id: UUID
    org_id: UUID
    created_by: UUID
    status: ResearchStatus
    company_name: str | None
    industry: str | None
    startup_name: str | None
    website: str | None
    custom_query: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ReportSections(BaseModel):
    executive_summary: str = ""
    business_overview: str = ""
    market_analysis: str = ""
    competitor_analysis: dict = Field(default_factory=dict)
    swot: dict = Field(default_factory=dict)
    risks: list = Field(default_factory=list)
    opportunities: list = Field(default_factory=list)
    recommendations: list = Field(default_factory=list)
    confidence_score: float = 0.0
    citations: list = Field(default_factory=list)


class ReportRead(BaseModel):
    id: UUID
    research_request_id: UUID
    org_id: UUID
    sections: dict
    confidence_score: float | None
    citations: list | None
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentRunRead(BaseModel):
    id: UUID
    research_request_id: UUID
    agent_type: AgentType
    status: AgentRunStatus
    output: dict | None
    input_tokens: int
    output_tokens: int
    created_at: datetime

    model_config = {"from_attributes": True}


class QARequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class Citation(BaseModel):
    chunk_id: str
    document_id: str
    snippet: str
    page: int | None = None
    source_filename: str | None = None


class QAResponse(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    confidence: float = 0.0
    session_id: UUID | None = None


class QAMessageRead(BaseModel):
    id: UUID
    role: str
    content: str
    citations: list | None
    confidence: float | None
    created_at: datetime

    model_config = {"from_attributes": True}


class UsageSummary(BaseModel):
    org_id: UUID
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float
    event_count: int
