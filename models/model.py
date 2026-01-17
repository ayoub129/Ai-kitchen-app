from sqlalchemy import Boolean, Column, Integer, String,Text, BIGINT, ForeignKey, DateTime, TIMESTAMP, UniqueConstraint, TEXT
from sqlalchemy.orm import relationship
from database.database import Base
from sqlalchemy.sql import func
from sqlalchemy import Float

import re
from datetime import datetime, timedelta
current_datetime = datetime.now()

class User(Base):
    __tablename__ = "user"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False)
    name = Column(String(255),  nullable=False)
    password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Subscription fields
    subscription_plan = Column(String(50), default="free")  # free, starter, premium
    subscription_status = Column(String(50), default="active")  # active, canceled, expired, past_due
    subscription_expires_at = Column(DateTime(timezone=True))
    subscription_canceled_at = Column(DateTime(timezone=True))
    paypal_subscription_id = Column(String(255), unique=True, nullable=True)  # For recurring payments
    
    payments = relationship("Payment", back_populates="user")
    subscriptions = relationship("Subscription", back_populates="user")
    trial_sessions = relationship("TrialSession", back_populates="user")  # Correct plural
    audit_logs = relationship("AuditLog", back_populates="user")
    design_history = relationship("DesignHistory", back_populates="user", order_by="DesignHistory.created_at.desc()")
    
 # Make sure your model has all the columns shown in the error
class ContactUs(Base):
    __tablename__ = "contact_us"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), nullable=False)
    subject = Column(String(255), nullable=False)  # This was missing in DB
    message = Column(String(), nullable=False)
    is_active = Column(Boolean, default=True)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
class Payment(Base):
    __tablename__ = "payments"
    
    id = Column(Integer, primary_key=True)
    payment_id = Column(String(255), unique=True)
    amount = Column(Float)
    status = Column(String(50))
    ip_address = Column(String(50))
    plan_type = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)
    
    user_id = Column(Integer, ForeignKey("user.id"), nullable=False)
    
    # Relationship
    user = relationship("User", back_populates="payments")
    
class TrialSession(Base):
    __tablename__ = "trial_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    ip_address = Column(String(50), unique=True, index=True)  
    first_seen = Column(DateTime, default=datetime.utcnow)
    total_used = Column(Float, default=0.0)
    last_updated = Column(DateTime, default=datetime.utcnow)
    blocked = Column(Boolean, default=False)
    blocked_at = Column(DateTime)
    unblocked_at = Column(DateTime)  
    start_time = Column(DateTime, default=datetime.utcnow)
    user_id = Column(Integer, ForeignKey("user.id"))
    test_count = Column(Integer, default=0)  # Track number of tests used
    design_count = Column(Integer, default=0)  # Track number of AI designs this month
    month_reset_date = Column(DateTime, default=datetime.utcnow)  # Track when to reset monthly count
    
    user = relationship("User", back_populates="trial_sessions")

class Newsletter(Base):
    __tablename__ = "newsletter"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    subscribed_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("user.id"))
    action = Column(String(100))
    timestamp = Column(DateTime, default=datetime.utcnow)
    details = Column(Text)
    ip_address = Column(String(50))
    
    user = relationship("User", back_populates="audit_logs")

class Subscription(Base):
    __tablename__ = "subscriptions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("user.id"), nullable=False)
    plan_type = Column(String(50), nullable=False)  # free, starter, premium
    status = Column(String(50), default="active")  # active, canceled, expired, past_due
    amount = Column(Float, nullable=False)
    billing_cycle = Column(String(20), default="monthly")  # monthly, yearly
    current_period_start = Column(DateTime(timezone=True), nullable=False)
    current_period_end = Column(DateTime(timezone=True), nullable=False)
    cancel_at_period_end = Column(Boolean, default=False)
    canceled_at = Column(DateTime(timezone=True))
    paypal_subscription_id = Column(String(255), unique=True, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    user = relationship("User", back_populates="subscriptions")

class FreeTrialUsage(Base):
    __tablename__ = "free_trial_usage"
    
    id = Column(Integer, primary_key=True, index=True)
    ip_address = Column(String(50), unique=True, index=True, nullable=False)
    used_count = Column(Integer, default=0)
    first_used_at = Column(DateTime(timezone=True), server_default=func.now())
    last_used_at = Column(DateTime(timezone=True), server_default=func.now())
    blocked = Column(Boolean, default=False)
    blocked_at = Column(DateTime(timezone=True))

class DesignHistory(Base):
    __tablename__ = "design_history"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("user.id"), nullable=False)
    design_name = Column(String(255), nullable=True)  # Optional name for the design
    prompt = Column(Text, nullable=True)  # The prompt used to generate
    selections = Column(Text, nullable=True)  # JSON string of user selections
    image_urls = Column(Text, nullable=False)  # JSON array of generated image URLs
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    user = relationship("User", back_populates="design_history")