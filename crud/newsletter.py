from sqlalchemy.orm import Session
from models.model import Newsletter
from schemas.newsletter import NewsletterCreate
from sqlalchemy.exc import IntegrityError

def create_newsletter_subscription(db: Session, newsletter: NewsletterCreate):
    # Check if email already exists
    existing = db.query(Newsletter).filter(Newsletter.email == newsletter.email).first()
    if existing:
        # If exists but inactive, reactivate it
        if not existing.is_active:
            existing.is_active = True
            db.commit()
            db.refresh(existing)
            return existing
        # If already active, return existing
        return existing
    
    # Create new subscription
    db_newsletter = Newsletter(
        email=newsletter.email,
        is_active=True
    )
    db.add(db_newsletter)
    db.commit()
    db.refresh(db_newsletter)
    return db_newsletter
