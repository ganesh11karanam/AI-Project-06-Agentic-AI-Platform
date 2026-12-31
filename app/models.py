"""Shared typed contracts used across the platform."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Status(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    partial = "partial"
    failed = "failed"
    blocked = "blocked"
    skipped = "skipped"


class Evidence(BaseModel):
    source: str
    reference: str | None = None
    kind: str = "enterprise_record"
    verified: bool = True
    details: dict[str, Any] = Field(default_factory=dict)


class AgentResult(BaseModel):
    investigation_id: str
    task_id: str
    agent_id: str
    agent_name: str
    status: Status
    input_summary: str
    data: dict[str, Any] = Field(default_factory=dict)
    findings: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
    source: str = ""
    errors: list[dict[str, Any]] = Field(default_factory=list)
    started_at: datetime
    completed_at: datetime
    execution_ms: int = 0


class PlanTask(BaseModel):
    task_id: str = Field(default_factory=lambda: str(uuid4()))
    agent_id: str
    objective: str
    depends_on: list[str] = Field(default_factory=list)
    capability: str


class InvestigationPlan(BaseModel):
    intent: str
    business_domain: str
    tasks: list[PlanTask]
    reasoning_source: str
    limits: dict[str, int] = Field(default_factory=dict)


class InvestigationRequest(BaseModel):
    objective: str = Field(min_length=4, max_length=4000)
    conversation_id: str | None = None


class Investigation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    investigation_id: str
    correlation_id: str
    user_id: str
    objective: str
    status: Status
    plan: InvestigationPlan
    results: list[AgentResult] = Field(default_factory=list)
    answer: str = ""
    created_at: datetime
    completed_at: datetime | None = None


class ApprovalStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    expired = "expired"
    cancelled = "cancelled"
    executed = "executed"


class ApprovalRequest(BaseModel):
    action_type: str
    target: str
    rationale: str
    payload: dict[str, Any] = Field(default_factory=dict)
    investigation_id: str | None = None


class Approval(BaseModel):
    approval_id: str
    action_type: str
    target: str
    rationale: str
    payload: dict[str, Any]
    requested_by: str
    status: ApprovalStatus
    approved_by: str | None = None
    created_at: datetime
    updated_at: datetime
    version: int = 1


class ErrorCategory(str, Enum):
    business = "business"
    validation = "validation"
    authorization = "authorization"
    technical = "technical"


class PlatformError(BaseModel):
    category: ErrorCategory
    code: str
    message: str
    retryable: bool = False
    correlation_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class ToolInvocation(BaseModel):
    tool_id: str
    input: dict[str, Any] = Field(default_factory=dict)


class ToolResult(BaseModel):
    tool_id: str
    status: Status
    data: dict[str, Any] = Field(default_factory=dict)
    source: str
    duration_ms: int
    retries: int = 0
    error: PlatformError | None = None
