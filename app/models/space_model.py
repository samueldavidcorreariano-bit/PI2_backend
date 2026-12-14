from datetime import datetime, time, timezone
from decimal import Decimal
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from typing import TYPE_CHECKING
from app.database import Base 
from app.models.reservation_model import ReservationDB
from app.models.space_image_model import SpaceImageDB



class SpaceDB(Base):
    __tablename__ = "spaces"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="chk_spaces_capacity_positive"),
        CheckConstraint("hourly_rate >= 0", name="chk_spaces_rate_non_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    host_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False, default="Medellín")
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    hourly_rate: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    availabilities: Mapped[list["SpaceAvailabilityDB"]] = relationship(
        back_populates="space",
        cascade="all, delete-orphan",
        order_by="SpaceAvailabilityDB.day_of_week, SpaceAvailabilityDB.start_time",
    )
    reservations: Mapped[list["ReservationDB"]] = relationship(
        back_populates="space",
        cascade="all, delete-orphan",
    )
    images: Mapped[list["SpaceImageDB"]] = relationship(
    back_populates="space",
    cascade="all, delete-orphan",
    order_by=lambda: SpaceImageDB.display_order,
)

class SpaceAvailabilityDB(Base):
    __tablename__ = "space_availabilities"
    __table_args__ = (
        CheckConstraint("day_of_week BETWEEN 0 AND 6", name="chk_day_of_week_range"),
        CheckConstraint("start_time < end_time", name="chk_valid_time_range"),
        UniqueConstraint(
            "space_id", "day_of_week", "start_time", "end_time",
            name="uq_space_day_slot",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    space_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("spaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    day_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)

    space: Mapped["SpaceDB"] = relationship(back_populates="availabilities")