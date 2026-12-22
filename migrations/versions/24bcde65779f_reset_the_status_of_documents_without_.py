"""Reset the status of documents without summaries

Revision ID: 24bcde65779f
Revises: a357aad5720b
Create Date: 2026-12-22 16:14:48.679322

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '24bcde65779f'
down_revision: Union[str, Sequence[str], None] = 'a357aad5720b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute(
        "UPDATE documents SET status = 'pending' "
        "WHERE status = 'summarized' "
        "AND id NOT IN (SELECT document_id FROM summaries)"
    )


def downgrade() -> None:
    """Downgrade schema."""
    pass
