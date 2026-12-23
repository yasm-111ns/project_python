from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class UserCreate(BaseModel):
    username: str

class UserOut(BaseModel):
    id: int
    username: str
    class Config:
        from_attributes = True

class RoomCreate(BaseModel):
    name: str
    username: str

class RoomOut(BaseModel):
    id: int
    name: str
    members: list[str] = []
    class Config:
        from_attributes = True

class FileOut(BaseModel):
    id: int
    original_name: str
    content_type: str
    size: int
    url: str
    class Config:
        from_attributes = True

class MessageOut(BaseModel):
    id: int
    room_id: int
    user_id: int
    username: str
    content: str
    created_at: datetime
    is_edited: bool
    is_deleted: bool
    file: Optional[FileOut] = None
    class Config:
        from_attributes = True