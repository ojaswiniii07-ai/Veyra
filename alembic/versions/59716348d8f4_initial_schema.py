"""initial_schema
Veyra Platform - Initial Schema Migration
Creates all approved models, relationships, and PostgreSQL UUID/JSONB tables.

Revision ID: 59716348d8f4
Revises: 
Create Date: 2026-11-29 00:02:30.391220
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from app.database import Base
import app.models  # Ensures all models are registered on Base.metadata

# revision identifiers, used by Alembic.
revision: str = '59716348d8f4'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade database schema: creates all core tables defined in app.models."""
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    """Downgrade schema: safely drops tables in reverse dependency order."""
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
