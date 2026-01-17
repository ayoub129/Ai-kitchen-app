from jose import JWTError, jwt
from datetime import datetime,timedelta
import schemas
import os
from settings.config import SECRET_KEY,ALGORITHM
from fastapi import HTTPException, status
ACCESS_TOKEN_EXPIRE_MINUTES = 30
SECRET_KEY = "09d25e094faa6ca2556c818166b7a9563b9397099f6f0f4caa6cf63b88e8d3e7"
ALGORITHM = "HS256"
credentials_exception = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)
def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(token: str):
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require_exp": True}
        )
        user_email = payload.get("sub")  
        if user_email is None:
            raise credentials_exception
        return payload
    except JWTError as e:
        raise credentials_exception from e