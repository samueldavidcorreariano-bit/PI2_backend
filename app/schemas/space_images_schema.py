from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field


class SpaceImageBase(BaseModel):
    is_primary: bool = Field(
        default=False,
        description="Indica si es la imagen principal o de portada del espacio.",
    )
    display_order: int = Field(
        default=0,
        ge=0,
        description="Orden de visualización en la galería del espacio.",
    )


class SpaceImageResponse(SpaceImageBase):
    id: uuid.UUID
    space_id: uuid.UUID
    image_url: str
    storage_path: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)