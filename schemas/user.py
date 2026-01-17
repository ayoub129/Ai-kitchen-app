from pydantic import BaseModel, EmailStr, Field
from typing import Optional,Union
from datetime import datetime

class UserBase(BaseModel):
    email: EmailStr
    name: str  

class UserCreate(UserBase):
    password: str  
    
class UserLogin(BaseModel):
    email: EmailStr
    password: str
    
class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    password: Optional[str] = None
    is_active: Optional[bool] = True

class UserShow(UserBase):
    id: int
    is_active: bool
    password: Optional[str] = None
    is_active: Optional[bool] = True



class UserOut(UserBase):
    id: int
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

  

class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    user: Union[dict, None] = None