"""Local token authentication and deterministic role-based access control."""
from dataclasses import dataclass
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from .config import settings

bearer = HTTPBearer(auto_error=False)
ROLE_PERMISSIONS = {
    "investigator": {"investigation:execute", "investigation:read", "agent:read"},
    "approver": {"investigation:read", "agent:read", "approval:read", "approval:decide"},
    "admin": {"investigation:execute", "investigation:read", "agent:read", "approval:read", "approval:decide", "platform:admin"},
    "viewer": {"investigation:read", "agent:read"},
}


@dataclass(frozen=True)
class Principal:
    user_id: str
    roles: tuple[str, ...]
    permissions: frozenset[str]


def authenticate(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> Principal:
    if credentials is None:
        raise HTTPException(status_code=401, detail={"code": "authentication_required", "message": "Bearer token required"}, headers={"WWW-Authenticate": "Bearer"})
    record = settings.tokens().get(credentials.credentials)
    if not record:
        raise HTTPException(status_code=401, detail={"code": "invalid_token", "message": "Token is invalid"}, headers={"WWW-Authenticate": "Bearer"})
    roles = tuple(record.get("roles", []))
    permissions = frozenset(p for role in roles for p in ROLE_PERMISSIONS.get(role, set()))
    return Principal(str(record["user_id"]), roles, permissions)


def require(permission: str):
    def dependency(principal: Principal = Depends(authenticate)) -> Principal:
        if permission not in principal.permissions:
            raise HTTPException(status_code=403, detail={"code": "permission_denied", "message": "Required permission is missing"})
        return principal
    return dependency
