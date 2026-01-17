# api/endpoints/user.py
from fastapi import APIRouter, Depends, status, HTTPException, Response, Form, UploadFile, File, Request,Body
from sqlalchemy.orm import Session
from oauth2 import get_current_user
from schemas.contact_us import ContactResponse
from sqlalchemy import func
from database.database import get_db
from models import model 
from crud.contact_us import create_contact_us
from crud.newsletter import create_newsletter_subscription
from schemas import contact_us
from schemas.newsletter import NewsletterCreate, NewsletterResponse
router = APIRouter(prefix="/api", tags=["API"])
@router.post("/contact-us", response_model=ContactResponse)
async def create_contact_us_endpoint(
    contact: contact_us.ContactUsCreate,  
    db: Session = Depends(get_db)
):
    try:
        db_contact = create_contact_us(db, contact)
        return ContactResponse.from_orm(db_contact)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/newsletter", response_model=NewsletterResponse)
async def subscribe_newsletter(
    newsletter: NewsletterCreate,
    db: Session = Depends(get_db)
):
    try:
        db_newsletter = create_newsletter_subscription(db, newsletter)
        return NewsletterResponse.from_orm(db_newsletter)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))