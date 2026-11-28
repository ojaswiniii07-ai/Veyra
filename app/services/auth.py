"""
Veyra Platform - Role-Based Access Control & User Context
Enforces permissions across Patient, Academy, and Clinical domains.
"""
import uuid
from typing import List, Optional
from fastapi import Header, HTTPException, status
from pydantic import BaseModel

from app.models.enums import UserRole

class CurrentUser(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    role: UserRole

def get_current_user(
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_user_role: Optional[str] = Header(None, alias="X-User-Role"),
    x_user_email: Optional[str] = Header(None, alias="X-User-Email"),
    x_user_name: Optional[str] = Header(None, alias="X-User-Name"),
) -> CurrentUser:
    """
    Extracts authenticated user context from request headers.
    In production: Validates JWT Bearer tokens from Auth0/Cognito/Keycloak.
    """
    if not x_user_id or not x_user_role:
        # Default mock admin user for local development if headers are omitted
        return CurrentUser(
            id=uuid.UUID("a0000000-0000-0000-0000-000000000001"),
            name="Veyra System Admin",
            email="admin@veyra.dev",
            role=UserRole.ADMIN
        )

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
    def role_checker(current_user: CurrentUser = get_current_user) -> CurrentUser:
        if current_user.role == UserRole.ADMIN:
            return current_user  # Admins always have access
            
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {[r.value for r in allowed_roles]}. Your role: {current_user.role.value}"
            )
        return current_user
    return role_checker
