"""
Veyra Platform - Admin Audit Logs Router
Search and inspect immutable audit logs for compliance, security monitoring, and PHI access auditing.
"""
import uuid
import math
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.enums import UserRole
from app.services.auth import CurrentUser, require_roles
from app.crud.audit import (
    get_audit_log_by_id,
    list_audit_logs,
)
from app.schemas.audit import AuditLogResponse
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix="/admin/audit-logs", tags=["Admin Audit Logs"])

@router.get(
    "",
    response_model=PaginatedResponse[AuditLogResponse],
    summary="Search and filter immutable audit records (Admin only)"
)
def list_logs(
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[uuid.UUID] = None,
    user_id: Optional[uuid.UUID] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    page: int = 1,
    page_size: int = 50,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.ADMIN])),
):
    """Provides audited, read-only search across system activity logs."""
    skip = (max(1, int(page)) - 1) * int(page_size)
    items, total = list_audit_logs(
        db=db,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        skip=skip,
        limit=int(page_size),
    )
    total_pages = math.ceil(total / int(page_size)) if total > 0 else 0
    return PaginatedResponse[AuditLogResponse](
        items=[AuditLogResponse.from_orm(log) for log in items],
        total=total,
        page=int(page),
        page_size=int(page_size),
        total_pages=total_pages,
    )

@router.get(
    "/{log_id}",
    response_model=AuditLogResponse,
    summary="Retrieve single audit log entry by UUID"
)
def get_log_detail(
    log_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles([UserRole.ADMIN])),
):
    log = get_audit_log_by_id(db, log_id)
    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Audit log entry {log_id} not found."
        )
    return log
