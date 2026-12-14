"""add exclude constraint on reservations

Revision ID: 7da72b4e9511
Revises: 59329c2f8cd1
Create Date: 2026-12-13 12:13:28.056439

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7da72b4e9511'
down_revision: Union[str, Sequence[str], None] = '59329c2f8cd1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist;")
    op.execute(
        """
        ALTER TABLE reservations
        ADD CONSTRAINT excl_reservation_overlap
        EXCLUDE USING gist (
            space_id WITH =,
            booking_date WITH =,
            tsrange(
                ('2000-01-01'::date + start_time),
                ('2000-01-01'::date + end_time),
                '[)'
            ) WITH &&
        )
        WHERE (status <> 'cancelled');
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        """
        ALTER TABLE reservations
        DROP CONSTRAINT IF EXISTS excl_reservation_overlap;
        """
    )