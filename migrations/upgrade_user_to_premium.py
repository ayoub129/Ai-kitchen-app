#!/usr/bin/env python3
"""
Script to upgrade a user to premium subscription
Usage: python migrations/upgrade_user_to_premium.py <email>
"""

import sys
import os
from datetime import datetime, timedelta
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from database.database import SessionLocal, engine
from models.model import User, Subscription
from sqlalchemy.orm import Session
from services.subscription_service import PLAN_FEATURES

def upgrade_user_to_premium(email: str, db: Session):
    """Upgrade user to premium subscription"""
    user = db.query(User).filter(User.email == email).first()
    
    if not user:
        print(f"❌ User with email {email} not found")
        return False
    
    print(f"✅ Found user: {user.email} (ID: {user.id})")
    print(f"   Current plan: {user.subscription_plan}")
    print(f"   Current status: {user.subscription_status}")
    
    # Update user subscription fields
    user.subscription_plan = "premium"
    user.subscription_status = "active"
    user.subscription_expires_at = datetime.utcnow() + timedelta(days=365)  # 1 year from now
    user.subscription_canceled_at = None
    
    # Create or update subscription record
    subscription = db.query(Subscription).filter(
        Subscription.user_id == user.id
    ).order_by(Subscription.created_at.desc()).first()
    
    # Get correct premium price from PLAN_FEATURES
    premium_price = PLAN_FEATURES["premium"]["price"]
    
    if subscription:
        subscription.plan_type = "premium"
        subscription.status = "active"
        subscription.amount = premium_price
        subscription.current_period_start = datetime.utcnow()
        subscription.current_period_end = datetime.utcnow() + timedelta(days=30)
        subscription.cancel_at_period_end = False
        print(f"✅ Updated existing subscription (ID: {subscription.id})")
    else:
        subscription = Subscription(
            user_id=user.id,
            plan_type="premium",
            status="active",
            amount=premium_price,
            billing_cycle="monthly",
            current_period_start=datetime.utcnow(),
            current_period_end=datetime.utcnow() + timedelta(days=30),
            cancel_at_period_end=False
        )
        db.add(subscription)
        print(f"✅ Created new subscription")
    
    db.commit()
    
    print(f"\n✅ Successfully upgraded {email} to Premium!")
    print(f"   Plan: {user.subscription_plan}")
    print(f"   Status: {user.subscription_status}")
    print(f"   Expires: {user.subscription_expires_at}")
    print(f"   Subscription ID: {subscription.id}")
    
    return True

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python migrations/upgrade_user_to_premium.py <email>")
        sys.exit(1)
    
    email = sys.argv[1]
    db = SessionLocal()
    
    try:
        upgrade_user_to_premium(email, db)
    except Exception as e:
        print(f"❌ Error: {e}")
        db.rollback()
        sys.exit(1)
    finally:
        db.close()
