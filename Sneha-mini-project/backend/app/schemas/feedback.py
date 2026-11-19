from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class FeedbackCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    subject: Optional[str] = None
    message: str
    order_id: Optional[int] = None


class FeedbackOut(BaseModel):
    id: int
    user_id: int
    order_id: Optional[int] = None
    rating: int
    subject: Optional[str] = None
    message: str
    created_at: datetime

    class Config:
        from_attributes = True


class FeedbackOutWithUser(FeedbackOut):
    user_name: Optional[str] = None
    user_email: Optional[str] = None
