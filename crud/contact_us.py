from sqlalchemy.orm import Session
from models.model import ContactUs
import hashing
from schemas.contact_us import ContactUsCreate

def create_contact_us(db: Session, contact: ContactUsCreate):
    db_contact = ContactUs(
        email=contact.email,
        subject=contact.subject,
        message=contact.message,
    )
    db.add(db_contact)
    db.commit()
    db.refresh(db_contact)
    return db_contact

