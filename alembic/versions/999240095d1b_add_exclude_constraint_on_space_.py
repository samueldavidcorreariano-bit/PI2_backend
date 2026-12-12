"""add exclude constraint on space availabilities

Revision ID: 999240095d1b
Revises: 73de1f966201
Create Date: 2026-12-10 22:36:07.240046

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '999240095d1b'
down_revision: Union[str, Sequence[str], None] = '73de1f966201'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist;")
    op.execute(
        """
        ALTER TABLE space_availabilities
        ADD CONSTRAINT excl_space_availability_overlap
        EXCLUDE USING gist (
            space_id WITH =,
            day_of_week WITH =,
            tsrange(
                ('2000-01-01'::date + start_time),
                ('2000-01-01'::date + end_time),
                '[)'
            ) WITH &&
        );
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        """
        ALTER TABLE space_availabilities
        DROP CONSTRAINT IF EXISTS excl_space_availability_overlap;
        """
    )