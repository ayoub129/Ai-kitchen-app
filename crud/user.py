from sqlalchemy.orm import Session
from models.model import User
import hashing
from schemas.user import UserCreate

def create_user(db: Session, user: UserCreate):
    hashed_pw = hashing.hash_password(user.password)
    db_user = User(
        email=user.email,
        name=user.name,
        password=hashed_pw,
    )
    
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


# Get a user by ID
def get_user(db: Session, user_id: int):
    return db.query(User).filter(User.id == user_id).first()

# Get all users
def get_users(db: Session, skip: int = 0, limit: int = 10):
    return db.query(User).offset(skip).limit(limit).all()

# Update a user
def update_user(db: Session, user_id: int, update_data: dict):
    db_user = db.query(User).filter(User.id == user_id).first()
    for key, value in update_data.items():
        setattr(db_user, key, value)
    db.commit()
    db.refresh(db_user)
    return db_user

# Delete a user
def delete_user(db: Session, user_id: int):
    db_user = db.query(User).filter(User.id == user_id).first()
    db.delete(db_user)
    db.commit()
    return db_user
