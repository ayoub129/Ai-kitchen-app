from pydantic import BaseModel, EmailStr
from datetime import datetime

class ContactUsBase(BaseModel):
    email: EmailStr
    subject: str

class ContactUsCreate(ContactUsBase):
    message: str  

class ContactResponse(BaseModel):
    id: int
    email: str
    subject: str
    message: str

    class Config:
        from_attributes = True  

class ContactUsUpdate(BaseModel):
    email: EmailStr | None = None
    subject: str | None = None
    message: str | None = None