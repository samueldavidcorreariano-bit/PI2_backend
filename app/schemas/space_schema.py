from datetime import datetime, time
from decimal import Decimal
import uuid

from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.schemas.reservation_schema import PublicSpaceReservationResponse
from app.schemas.space_images_schema import SpaceImageResponse

class AvailabilitySlotBase(BaseModel):
    day_of_week: int = Field(
        ...,
        ge=0,
        le=6,
        description="Día de la semana (0 = Lunes ... 6 = Domingo)",
    )
    start_time: time = Field(..., description="Hora de inicio (ej. '08:00:00')")
    end_time: time = Field(..., description="Hora de fin (ej. '18:00:00')")

    @model_validator(mode="after")
    def validate_time_range(self) -> "AvailabilitySlotBase":
        if self.start_time >= self.end_time:
            raise ValueError("start_time debe ser anterior a end_time")
        return self


class AvailabilitySlotCreate(AvailabilitySlotBase):
    pass


class AvailabilitySlotResponse(AvailabilitySlotBase):
    id: uuid.UUID
    space_id: uuid.UUID
    model_config = ConfigDict(from_attributes=True)


class SpaceCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=150)
    description: str = Field(..., min_length=10)
    address: str = Field(..., min_length=5, max_length=255)
    city: str = Field(default="Medellín", min_length=2, max_length=100)
    capacity: int = Field(..., gt=0, description="Capacidad máxima de alojamiento")
    hourly_rate: Decimal = Field(..., ge=0, decimal_places=2)
    availabilities: list[AvailabilitySlotCreate] = Field(
        default_factory=list,
        description="Franjas horarias disponibles del sitio",
    )


class SpaceUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=150)
    description: str | None = Field(default=None, min_length=10)
    address: str | None = Field(default=None, min_length=5, max_length=255)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    capacity: int | None = Field(default=None, gt=0)
    hourly_rate: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    is_active: bool | None = None
    availabilities: list[AvailabilitySlotCreate] | None = None


class SpaceResponse(BaseModel):
    id: uuid.UUID
    host_id: uuid.UUID
    title: str
    description: str
    address: str
    city: str
    capacity: int
    hourly_rate: Decimal
    is_active: bool
    created_at: datetime
    updated_at: datetime
    availabilities: list[AvailabilitySlotResponse] = []
    reservations: list[PublicSpaceReservationResponse] = []
    images: list[SpaceImageResponse] = []

    model_config = ConfigDict(from_attributes=True)