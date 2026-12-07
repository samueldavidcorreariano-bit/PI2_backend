from sqlalchemy import Column, Integer, String
from app.database import Base
from datetime import datetime as DateTime

class ProfileDB(Base):
    __tablename__ = "profiles"
    id = Column(String, primary_key=True)
    email = Column(String, unique=True ,nullable=False)
    full_name = Column(String)
    is_host = Column(bool,default=False)
    crated_at = Column(DateTime, default=DateTime.now())