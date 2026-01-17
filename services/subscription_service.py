"""
Subscription Service - Handles all subscription logic, access control, and plan management
"""
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from models.model import User, Subscription, FreeTrialUsage, Payment
from typing import Optional, Dict, Tuple
import logging

logger = logging.getLogger(__name__)

# Plan definitions with features
PLAN_FEATURES = {
    "free": {
        "name": "Free",
        "price": 0,
        "ai_designs_per_month": 1,
        "features": [
            "1 AI kitchen design",
            "Basic design consultation",
            "IP-based access (1 use only)"
        ],
        "limits": {
            "max_designs": 1,
            "ip_based": True
        }
    },
    "starter": {
        "name": "Starter",
        "price": 19.99,
        "ai_designs_per_month": 10,
        "features": [
            "10 AI kitchen designs per month",
            "Priority support",
            "Multiple design styles",
            "Image upload support",
            "Design history access",
            "Email support"
        ],
        "limits": {
            "max_designs": 10,
            "ip_based": False
        }
    },
    "premium": {
        "name": "Premium",
        "price": 39.99,
        "ai_designs_per_month": -1,  # Unlimited
        "features": [
            "Unlimited AI kitchen designs",
            "Priority support (24/7)",
            "All design styles & materials",
            "High-resolution exports",
            "Design history & favorites",
            "Advanced customization options",
            "Early access to new features",
            "Dedicated support channel"
        ],
        "limits": {
            "max_designs": -1,  # Unlimited
            "ip_based": False
        }
    }
}

def get_plan_features(plan_type: str) -> Dict:
    """Get features for a plan type"""
    return PLAN_FEATURES.get(plan_type, PLAN_FEATURES["free"])

def check_free_trial_access(ip_address: str, db: Session) -> Tuple[bool, str]:
    """
    Check if IP address can use free trial
    Returns: (allowed, message)
    """
    usage = db.query(FreeTrialUsage).filter(
        FreeTrialUsage.ip_address == ip_address
    ).first()
    
    if not usage:
        # First time user - allow
        usage = FreeTrialUsage(
            ip_address=ip_address,
            used_count=0,
            first_used_at=datetime.utcnow()
        )
        db.add(usage)
        db.commit()
        return True, "Free trial available"
    
    if usage.blocked:
        return False, "Free trial limit reached. Please upgrade to continue."
    
    if usage.used_count >= 1:
        usage.blocked = True
        usage.blocked_at = datetime.utcnow()
        db.commit()
        return False, "Free trial limit reached. Please upgrade to continue."
    
    return True, "Free trial available"

def record_free_trial_usage(ip_address: str, db: Session):
    """Record that free trial was used"""
    usage = db.query(FreeTrialUsage).filter(
        FreeTrialUsage.ip_address == ip_address
    ).first()
    
    if usage:
        usage.used_count += 1
        usage.last_used_at = datetime.utcnow()
        if usage.used_count >= 1:
            usage.blocked = True
            usage.blocked_at = datetime.utcnow()
        db.commit()

def check_user_subscription_access(user: User, db: Session) -> Tuple[bool, str, Dict]:
    """
    Check if user has access based on their subscription
    Returns: (has_access, message, usage_info)
    """
    if not user:
        return False, "Authentication required", {}
    
    # Get active subscription
    subscription = db.query(Subscription).filter(
        Subscription.user_id == user.id,
        Subscription.status == "active"
    ).order_by(Subscription.created_at.desc()).first()
    
    if not subscription:
        # Check if user has any payment history
        payment = db.query(Payment).filter(
            Payment.user_id == user.id,
            Payment.status == "completed"
        ).order_by(Payment.created_at.desc()).first()
        
        if payment:
            # User had payment but no subscription - create one
            subscription = create_subscription_from_payment(user, payment, db)
        else:
            return False, "No active subscription. Please upgrade.", {}
    
    # Check if subscription is expired
    if subscription.current_period_end < datetime.utcnow():
        subscription.status = "expired"
        user.subscription_status = "expired"
        db.commit()
        return False, "Subscription expired. Please renew.", {}
    
    plan_features = get_plan_features(subscription.plan_type)
    
    # Get usage count for current period
    usage_count = get_user_usage_count(user.id, subscription.current_period_start, db)
    max_designs = plan_features["limits"]["max_designs"]
    
    usage_info = {
        "plan": subscription.plan_type,
        "used": usage_count,
        "limit": max_designs,
        "remaining": max_designs - usage_count if max_designs > 0 else -1,
        "unlimited": max_designs == -1,
        "period_end": subscription.current_period_end.isoformat()
    }
    
    # Check if user has reached limit
    if max_designs > 0 and usage_count >= max_designs:
        return False, f"You've reached your monthly limit ({max_designs} designs). Upgrade for more.", usage_info
    
    return True, "Access granted", usage_info

def get_user_usage_count(user_id: int, period_start: datetime, db: Session) -> int:
    """Get number of AI designs used in current period"""
    # This would query your usage tracking table
    # For now, we'll use a simple count from audit logs
    from models.model import AuditLog
    count = db.query(AuditLog).filter(
        AuditLog.user_id == user_id,
        AuditLog.action == "ai_design_generated",
        AuditLog.timestamp >= period_start
    ).count()
    return count

def create_subscription_from_payment(user: User, payment: Payment, db: Session) -> Subscription:
    """Create subscription from payment"""
    now = datetime.utcnow()
    period_end = now + timedelta(days=30)  # Monthly
    
    subscription = Subscription(
        user_id=user.id,
        plan_type=payment.plan_type or "starter",
        status="active",
        amount=payment.amount,
        billing_cycle="monthly",
        current_period_start=now,
        current_period_end=period_end
    )
    
    db.add(subscription)
    user.subscription_plan = subscription.plan_type
    user.subscription_status = "active"
    user.subscription_expires_at = period_end
    db.commit()
    
    return subscription

def create_subscription(user: User, plan_type: str, amount: float, paypal_subscription_id: Optional[str] = None, db: Session = None) -> Subscription:
    """Create a new subscription"""
    now = datetime.utcnow()
    period_end = now + timedelta(days=30)  # Monthly
    
    subscription = Subscription(
        user_id=user.id,
        plan_type=plan_type,
        status="active",
        amount=amount,
        billing_cycle="monthly",
        current_period_start=now,
        current_period_end=period_end,
        paypal_subscription_id=paypal_subscription_id
    )
    
    db.add(subscription)
    user.subscription_plan = plan_type
    user.subscription_status = "active"
    user.subscription_expires_at = period_end
    db.commit()
    
    return subscription

def upgrade_subscription(user: User, new_plan: str, db: Session) -> Subscription:
    """Upgrade user subscription (takes effect immediately)"""
    # Cancel current subscription
    current_sub = db.query(Subscription).filter(
        Subscription.user_id == user.id,
        Subscription.status == "active"
    ).first()
    
    if current_sub:
        current_sub.status = "canceled"
        current_sub.canceled_at = datetime.utcnow()
    
    # Create new subscription
    plan_features = get_plan_features(new_plan)
    subscription = create_subscription(
        user, 
        new_plan, 
        plan_features["price"],
        db=db
    )
    
    return subscription

def downgrade_subscription(user: User, new_plan: str, db: Session) -> Subscription:
    """Downgrade user subscription (takes effect at end of current period)"""
    current_sub = db.query(Subscription).filter(
        Subscription.user_id == user.id,
        Subscription.status == "active"
    ).first()
    
    if current_sub:
        # Mark to cancel at period end and create new subscription
        current_sub.cancel_at_period_end = True
        current_sub.status = "active"  # Keep active until period ends
        
        # Create new subscription starting at period end
        plan_features = get_plan_features(new_plan)
        subscription = Subscription(
            user_id=user.id,
            plan_type=new_plan,
            status="pending",  # Will activate when current period ends
            amount=plan_features["price"],
            billing_cycle="monthly",
            current_period_start=current_sub.current_period_end,
            current_period_end=current_sub.current_period_end + timedelta(days=30)
        )
        db.add(subscription)
        db.commit()
        return subscription
    
    # No current subscription, create new one
    plan_features = get_plan_features(new_plan)
    return create_subscription(user, new_plan, plan_features["price"], db=db)

def get_user_subscription_info(user: User, db: Session) -> Dict:
    """Get comprehensive subscription information for user"""
    subscription = db.query(Subscription).filter(
        Subscription.user_id == user.id,
        Subscription.status == "active"
    ).order_by(Subscription.created_at.desc()).first()
    
    if not subscription:
        plan_features = get_plan_features("free")
        return {
            "plan": "free",
            "plan_name": plan_features["name"],
            "status": "inactive",
            "amount": 0,
            "billing_cycle": "monthly",
            "current_period_start": None,
            "current_period_end": None,
            "cancel_at_period_end": False,
            "usage": {
                "used": 0,
                "limit": plan_features["limits"]["max_designs"],
                "remaining": plan_features["limits"]["max_designs"],
                "unlimited": plan_features["limits"]["max_designs"] == -1
            },
            "features": plan_features["features"],
            "has_access": False
        }
    
    plan_features = get_plan_features(subscription.plan_type)
    usage_count = get_user_usage_count(user.id, subscription.current_period_start, db)
    
    return {
        "plan": subscription.plan_type,
        "plan_name": plan_features["name"],
        "status": subscription.status,
        "amount": subscription.amount,
        "billing_cycle": subscription.billing_cycle,
        "current_period_start": subscription.current_period_start.isoformat(),
        "current_period_end": subscription.current_period_end.isoformat(),
        "cancel_at_period_end": subscription.cancel_at_period_end,
        "usage": {
            "used": usage_count,
            "limit": plan_features["limits"]["max_designs"],
            "remaining": plan_features["limits"]["max_designs"] - usage_count if plan_features["limits"]["max_designs"] > 0 else -1,
            "unlimited": plan_features["limits"]["max_designs"] == -1
        },
        "features": plan_features["features"],
        "has_access": subscription.status == "active" and subscription.current_period_end > datetime.utcnow()
    }
