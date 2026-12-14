from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, model_validator


ReservationStatus = Literal["confirmed", "cancelled"]


class ReservationBase(BaseModel):
    booking_date: date = Field(..., description="Fecha de la reserva (YYYY-MM-DD)")
    start_time: time = Field(..., description="Hora de inicio de la franja (HH:MM[:SS])")
    end_time: time = Field(..., description="Hora de fin de la franja (HH:MM[:SS])")

    @model_validator(mode="after")
    def validate_time_range(self) -> "ReservationBase":
        if self.start_time >= self.end_time:
            raise ValueError("start_time debe ser menor que end_time.")
        return self


class ReservationCreate(ReservationBase):
    space_id: uuid.UUID = Field(..., description="ID del espacio a reservar")

    @model_validator(mode="after")
    def validate_not_past_date(self) -> "ReservationCreate":
        if self.booking_date < date.today():
            raise ValueError("No se pueden crear reservas en fechas pasadas.")
        return self


class ReservationResponse(ReservationBase):
    id: uuid.UUID
    space_id: uuid.UUID
    user_id: uuid.UUID
    status: ReservationStatus | str
    total_price: Decimal
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class PublicSpaceReservationResponse(ReservationBase):
    id: uuid.UUID
    status: ReservationStatus | str

    model_config = ConfigDict(from_attributes=True)