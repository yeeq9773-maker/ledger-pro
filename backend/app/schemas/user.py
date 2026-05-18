from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    role: Literal["admin", "accountant", "viewer"]


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    role: Literal["admin", "accountant", "viewer"] | None = None
    is_active: bool | None = None


class UserOut(BaseModel):
    id: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    model_config = {"from_attributes": True}
