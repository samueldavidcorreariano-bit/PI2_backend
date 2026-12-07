from pydantic import BaseModel, ConfigDict
from datetime import datetime as DateTime

class ProfileBase(BaseModel):
    id: str
    email: str
    full_name: str|None
    is_host: bool = False
    created_at: DateTime

class ProfileResponse(ProfileBase):
    model_config = ConfigDict(from_attributes=True)