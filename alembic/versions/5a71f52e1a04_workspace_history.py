"""Support ordered, bounded workspace history on existing databases as well as fresh ones."""
from alembic import op

revision = '5a71f52e1a04'
down_revision = '59716348d8f4'
branch_labels = None
depends_on = None


def upgrade():
    # The original baseline uses current ORM metadata; a fresh DB may already have this index.
    op.create_index('ix_ai_analyses_recent_model', 'ai_analyses', ['model_name', 'created_at', 'id'], if_not_exists=True)


def downgrade():
    op.drop_index('ix_ai_analyses_recent_model', table_name='ai_analyses', if_exists=True)
