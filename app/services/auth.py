"""
Veyra Platform - Role-Based Access Control & User Context
Enforces permissions across Patient, Academy, and Clinical domains.
"""
import uuid
import hmac
import os
from typing import List, Optional
from fastapi import Depends, Header, HTTPException, Request, status
from pydantic import BaseModel

from app.models.enums import UserRole
from app.config import settings

class CurrentUser(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    role: UserRole

def get_current_user(
    request: Request,
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_user_role: Optional[str] = Header(None, alias="X-User-Role"),
    x_user_email: Optional[str] = Header(None, alias="X-User-Email"),
    x_user_name: Optional[str] = Header(None, alias="X-User-Name"),
    proxy_token: Optional[str] = Header(None, alias="X-Veyra-Proxy-Token", include_in_schema=False),
) -> CurrentUser:
    """Never trust role headers from a browser. The local runner is single-user only."""
    if settings.AUTH_MODE == 'local' and settings.APP_ENV == 'development':
        loopback = {'127.0.0.1', '::1', 'localhost'}
        origin = request.headers.get('origin')
        if (not request.client or request.client.host not in loopback or request.url.hostname not in loopback
                or (origin is not None and origin != f'{request.url.scheme}://{request.url.netloc}')
                or request.headers.get('sec-fetch-site') == 'cross-site'
                or any((x_user_id, x_user_role, x_user_email, x_user_name, proxy_token))):
            raise HTTPException(403, 'This research workspace accepts same-origin loopback requests only.')
        return CurrentUser(id=uuid.UUID('a0000000-0000-0000-0000-000000000001'),
                           name='Local researcher', email='local@example.invalid', role=UserRole.DOCTOR)

    # Upstream authenticates the human, strips client-supplied identity headers, and injects its own.
    # The browser never receives this token. Do not deploy local mode behind a proxy.
    expected = os.getenv('VEYRA_PROXY_TOKEN') if settings.AUTH_MODE == 'trusted-proxy' else None
    if (not expected or len(expected) < 32 or not proxy_token
            or not hmac.compare_digest(proxy_token.encode(), expected.encode()) or not x_user_id or not x_user_role):
        raise HTTPException(401, 'An authenticated workspace session is required.')

    try:
        user_uuid = uuid.UUID(x_user_id)
        role_enum = UserRole(x_user_role)
    except (ValueError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication headers or unrecognized role."
        )

    return CurrentUser(
        id=user_uuid,
        name=x_user_name or "Veyra User",
        email=x_user_email or "user@veyra.dev",
        role=role_enum
    )

def require_roles(allowed_roles: List[UserRole]):
    """Decorator dependency to enforce specific role access on endpoints."""
    def role_checker(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if current_user.role == UserRole.ADMIN:
            return current_user  # Admins always have access
            
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {[r.value for r in allowed_roles]}. Your role: {current_user.role.value}"
            )
        return current_user
    return role_checker
