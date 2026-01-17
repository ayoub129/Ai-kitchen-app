from pydantic import BaseModel, EmailStr
from datetime import datetime

class NewsletterCreate(BaseModel):
    email: EmailStr

class NewsletterResponse(BaseModel):
    id: int
    email: str
    subscribed_at: datetime
    is_active: bool

    class Config:
        from_attributes = True
