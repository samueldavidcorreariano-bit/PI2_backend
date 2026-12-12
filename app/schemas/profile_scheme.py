from datetime import datetime
import uuid
from pydantic import BaseModel, ConfigDict, EmailStr, Field

# creacion de los esqumas que van a manejar los perfiles dentro y fuera de la API

class ProfileBase(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    is_host: bool = False


class ProfileCreate(ProfileBase):
    id: uuid.UUID = Field(...)
    email: EmailStr

class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    is_host: bool | None = None


class ProfileResponse(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str | None = None
    is_host: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)