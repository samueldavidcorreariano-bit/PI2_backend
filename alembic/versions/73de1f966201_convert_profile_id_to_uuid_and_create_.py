"""convert profile id to uuid and create spaces tables

Revision ID: 73de1f966201
Revises: 879a6b555c72
Create Date: 2026-12-10 18:44:43.087055

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '73de1f966201'
down_revision: Union[str, Sequence[str], None] = '879a6b555c72'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column(
        "profiles",
        "id",
        existing_type=sa.VARCHAR(),
        type_=sa.Uuid(),
        existing_nullable=False,
        postgresql_using="id::uuid",
    )
    op.create_table(
        "spaces",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("host_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("address", sa.String(length=255), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("hourly_rate", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("capacity > 0", name="chk_spaces_capacity_positive"),
        sa.CheckConstraint("hourly_rate >= 0", name="chk_spaces_rate_non_negative"),
        sa.ForeignKeyConstraint(["host_id"], ["profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_spaces_host_id"), "spaces", ["host_id"], unique=False)
    op.create_table(
        "space_availabilities",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("space_id", sa.UUID(), nullable=False),
        sa.Column("day_of_week", sa.SmallInteger(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.CheckConstraint("day_of_week BETWEEN 0 AND 6", name="chk_day_of_week_range"),
        sa.CheckConstraint("start_time < end_time", name="chk_valid_time_range"),
        sa.ForeignKeyConstraint(["space_id"], ["spaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "space_id", "day_of_week", "start_time", "end_time", name="uq_space_day_slot"
        ),
    )
    op.create_index(
        op.f("ix_space_availabilities_space_id"),
        "space_availabilities",
        ["space_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        op.f("ix_space_availabilities_space_id"), table_name="space_availabilities"
    )
    op.drop_table("space_availabilities")
    op.drop_index(op.f("ix_spaces_host_id"), table_name="spaces")
    op.drop_table("spaces")
    op.alter_column(
        "profiles",
        "id",
        existing_type=sa.Uuid(),
        type_=sa.VARCHAR(),
        existing_nullable=False,
        postgresql_using="id::varchar",
    )