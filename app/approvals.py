"""Simulation-only human approval workflow with role checks and compare-and-swap state."""
from datetime import datetime, timezone
from uuid import uuid4
from .models import Approval, ApprovalRequest, ApprovalStatus
from .observability import correlation_id_var
from .persistence import SQLiteStore


class ApprovalService:
    def __init__(self, store: SQLiteStore): self.store = store
    def request(self, request: ApprovalRequest, principal) -> Approval:
        now = datetime.now(timezone.utc)
        approval = Approval(approval_id=str(uuid4()), action_type=request.action_type, target=request.target, rationale=request.rationale, payload=request.payload, requested_by=principal.user_id, status=ApprovalStatus.pending, created_at=now, updated_at=now)
        self.store.create_approval(approval.model_dump(mode="json"))
        self.store.audit(principal.user_id, "approval.requested", approval.approval_id, correlation_id_var.get(), now.isoformat(), {"action_type": request.action_type})
        return approval
    def decide(self, approval_id: str, approve: bool, principal) -> Approval:
        raw = self.store.get_approval(approval_id)
        if raw is None: raise KeyError(approval_id)
        approval = Approval.model_validate(raw)
        if approval.status is not ApprovalStatus.pending: raise ValueError("Approval is not pending; replay blocked")
        if approval.requested_by == principal.user_id: raise PermissionError("Requester cannot approve their own request")
        expected = approval.version
        approval.status = ApprovalStatus.approved if approve else ApprovalStatus.rejected
        approval.approved_by = principal.user_id
        approval.updated_at = datetime.now(timezone.utc)
        approval.version += 1
        if not self.store.update_approval(approval_id, expected, approval.model_dump(mode="json")):
            raise ValueError("Approval changed concurrently; reload and retry")
        self.store.audit(principal.user_id, "approval.decided", approval_id, correlation_id_var.get(), approval.updated_at.isoformat(), {"status": approval.status.value})
        return approval
