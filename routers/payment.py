from fastapi import APIRouter, Depends, status, HTTPException, Request,Header
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials,OAuth2PasswordBearer
from sqlalchemy.orm import Session
from datetime import datetime
import paypalrestsdk
import logging
from typing import Dict, Optional
from database.database import get_db
from models.model import Payment,User 
import tokens
import os
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC 
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.hazmat.backends import default_backend
import hmac
import hashlib
import httpx
from schemas.payment import PaymentVerificationData
from datetime import timedelta
import json
from cryptography.hazmat.primitives.asymmetric import ec
import base64
import asyncio
from models.model import Payment,TrialSession,User,AuditLog
from sqlalchemy.exc import IntegrityError
from settings import config
import os
from dotenv import load_dotenv
from services.subscription_service import create_subscription, PLAN_FEATURES
from auth import auth
import hashing

load_dotenv() 

security = HTTPBearer()

router = APIRouter(prefix="/api/subscribe", tags=["payment"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

logger = logging.getLogger(__name__)

ip_tracker: Dict[str, dict] = {}


class PayPalClient:
   
    def __init__(self):
        self.client_id = os.getenv('PAYPAL_CLIENT_ID')
        self.secret = os.getenv('PAYPAL_SECRET')
        self.base_url =  os.getenv('PAYPAL_MODE')    # Use live URL for production

    async def verify_capture(self, capture_id: str):
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/v2/payments/captures/{capture_id}",
                auth=(self.client_id, self.secret)
            )
            response.raise_for_status()
            return response.json()
    
    async def verify_subscription(self, subscription_id: str):
        """Verify PayPal subscription"""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/v1/billing/subscriptions/{subscription_id}",
                auth=(self.client_id, self.secret)
            )
            response.raise_for_status()
            return response.json()
    
    async def create_subscription_plan(self, plan_name: str, amount: float, plan_type: str):
        """Create a PayPal subscription plan"""
        plan_data = {
            "product_id": os.getenv('PAYPAL_PRODUCT_ID', 'PROD_DEFAULT'),
            "name": f"{plan_name} Plan - Monthly",
            "description": f"Monthly subscription for {plan_name} plan",
            "status": "ACTIVE",
            "billing_cycles": [{
                "frequency": {
                    "interval_unit": "MONTH",
                    "interval_count": 1
                },
                "tenure_type": "REGULAR",
                "sequence": 1,
                "total_cycles": 0,  # 0 = infinite
                "pricing_scheme": {
                    "fixed_price": {
                        "value": str(amount),
                        "currency_code": "USD"
                    }
                }
            }],
            "payment_preferences": {
                "auto_bill_outstanding": True,
                "setup_fee": {
                    "value": "0",
                    "currency_code": "USD"
                },
                "setup_fee_failure_action": "CONTINUE",
                "payment_failure_threshold": 3
            }
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v1/billing/plans",
                auth=(self.client_id, self.secret),
                json=plan_data,
                headers={"Content-Type": "application/json"}
            )
            response.raise_for_status()
            return response.json()

MAX_TRIAL_TIME = 300
ip_tracker = {}


paypal_client = PayPalClient()

@router.post("/create-plan")
async def create_plan(request: Request, plan: str, amount: float):
    """Create a PayPal subscription plan"""
    try:
        plan_data = await paypal_client.create_subscription_plan(
            plan_name=plan.title(),
            amount=amount,
            plan_type=plan
        )
        return JSONResponse({
            "status": "success",
            "plan_id": plan_data.get("id")
        })
    except Exception as e:
        logger.error(f"Plan creation error: {str(e)}", exc_info=True)
        raise HTTPException(500, f"Failed to create subscription plan: {str(e)}")

@router.get("/pricing")
async def get_pricing():
    """Get pricing for all plans"""
    return {
        "free": {
            "price": PLAN_FEATURES["free"]["price"],
            "name": PLAN_FEATURES["free"]["name"],
            "features": PLAN_FEATURES["free"]["features"]
        },
        "starter": {
            "price": PLAN_FEATURES["starter"]["price"],
            "name": PLAN_FEATURES["starter"]["name"],
            "features": PLAN_FEATURES["starter"]["features"]
        },
        "premium": {
            "price": PLAN_FEATURES["premium"]["price"],
            "name": PLAN_FEATURES["premium"]["name"],
            "features": PLAN_FEATURES["premium"]["features"]
        }
    }

async def authenticate_user(request: Request, db: Session) -> Optional[User]:
    """Helper to authenticate user from cookies"""
    if not request.cookies.get("access_token"):
        return None
    try:
        token = request.cookies["access_token"].replace("Bearer ", "")
        payload = tokens.verify_token(token)
        user_email = payload.get("sub")
        if not user_email:
            return None
        return db.query(User).filter(User.email == user_email).first()
    except Exception:
        return None

@router.get("/trial-time")
async def get_trial_time(request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host
    now = datetime.utcnow()
    FREE_TIER_MONTHLY_LIMIT = 1  # Changed to 1 for free plan
    response_data = {
        "subscription": False,
        "remaining": FREE_TIER_MONTHLY_LIMIT,
        "blocked": False,
        "server_time": now.isoformat(),
        "designs_used": 0,
        "designs_remaining": FREE_TIER_MONTHLY_LIMIT,
        "monthly_limit": FREE_TIER_MONTHLY_LIMIT
    }

    try:
        # Authenticated User Flow
        if request.cookies.get("access_token"):
            user = await authenticate_user(request, db)
            if not user:
                raise HTTPException(status_code=401, detail="Invalid credentials")

            # Check for active subscription
            from services.subscription_service import check_user_subscription_access
            has_access, message, usage_info = check_user_subscription_access(user, db)
            
            if has_access:
                response_data.update({
                    "subscription": True,
                    "remaining": usage_info.get("remaining", 999) if usage_info.get("remaining", -1) >= 0 else 999,
                    "is_authenticated": True,
                    "designs_remaining": usage_info.get("remaining", 999),
                    "designs_used": usage_info.get("used", 0),
                    "monthly_limit": usage_info.get("limit", 999),
                    "plan": usage_info.get("plan", "free")
                })
            else:
                response_data.update({
                    "subscription": False,
                    "remaining": 0,
                    "is_authenticated": True,
                    "designs_remaining": 0,
                    "blocked": True
                })
        else:
            # Free tier - IP based
            from services.subscription_service import check_free_trial_access
            has_access, message = check_free_trial_access(client_ip, db)
            if not has_access:
                response_data.update({
                    "blocked": True,
                    "remaining": 0,
                    "designs_remaining": 0
                })

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Trial time check error: {str(e)}", exc_info=True)

    return response_data

async def verify_payment(payment_id: str) -> Dict:
    """Verify PayPal payment"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{paypal_client.base_url}/v2/payments/captures/{payment_id}",
                auth=(paypal_client.client_id, paypal_client.secret),
                timeout=10.0
            )
            response.raise_for_status()
            capture = response.json()
            
            if capture.get("status") != "COMPLETED":
                return {
                    "valid": False,
                    "reason": f"Payment status: {capture.get('status')}"
                }
            
        return {
            "valid": True,
            "amount": float(capture.get("amount", {}).get("value", 0)),
            "currency": capture.get("amount", {}).get("currency_code", ""),
            "payer_email": capture.get("payer", {}).get("email_address", "")
        }
        
    except httpx.HTTPStatusError as e:
        logger.error(f"PayPal API error: {e.response.text}")
        return {"valid": False, "reason": f"HTTP error {e.response.status_code}"}
    except Exception as e:
        logger.error(f"Payment verification error: {str(e)}", exc_info=True)
        return {"valid": False, "reason": "Payment verification failed"}

@router.post("/verify-upgrade")
async def verify_upgrade(
    payment_data: PaymentVerificationData,
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Verify payment and create/update subscription
    Flow: Payment first → Create account if needed → Link subscription
    SECURITY: Always validate amount against PLAN_FEATURES - ignore client-provided amount
    """
    is_authenticated = False
    current_user = None
    
    # SECURITY: Always get the correct price from PLAN_FEATURES, ignore client-provided amount
    from services.subscription_service import PLAN_FEATURES
    if payment_data.plan not in PLAN_FEATURES:
        raise HTTPException(400, "Invalid plan type")
    
    # Override amount with the correct price from backend
    correct_amount = PLAN_FEATURES[payment_data.plan]["price"]
    if abs(payment_data.amount - correct_amount) > 0.01:  # Allow small floating point differences
        logger.warning(f"Price mismatch detected! Client sent {payment_data.amount}, but plan price is {correct_amount}. Using correct price.")
        payment_data.amount = correct_amount
    
    try:
        # Check if user is authenticated
        if "access_token" in request.cookies:
            try:
                token = request.cookies["access_token"].replace("Bearer ", "")
                payload = tokens.verify_token(token)
                user_email = payload.get("sub")
                if user_email:
                    current_user = db.query(User).filter(User.email == user_email).first()
                    if current_user:
                        is_authenticated = True
            except Exception as e:
                logger.warning(f"Auth check error: {str(e)}")
        
        # Payment/Subscription validation
        payment_valid = False
        payer_email = None
        paypal_subscription_id = None
        
        if payment_data.subscription_id:
            # Handle recurring subscription
            try:
                subscription_data = await paypal_client.verify_subscription(payment_data.subscription_id)
                status = subscription_data.get("status", "").upper()
                
                if status in ["ACTIVE", "APPROVAL_PENDING"]:
                    payment_valid = True
                    paypal_subscription_id = payment_data.subscription_id
                    # Get payer email from subscription
                    subscriber = subscription_data.get("subscriber", {})
                    payer_email = subscriber.get("email_address") or subscriber.get("payer_id")
                else:
                    raise HTTPException(402, f"Subscription status: {status}")
            except httpx.HTTPStatusError as e:
                logger.error(f"Subscription verification error: {e.response.text}")
                raise HTTPException(402, "Subscription verification failed")
        elif payment_data.payment_id:
            # Handle one-time payment (backward compatibility)
            for attempt in range(3):
                try:
                    result = await verify_payment(payment_data.payment_id)
                    if result.get("valid"):
                        payment_valid = True
                        payer_email = result.get("payer_email")
                        break
                    await asyncio.sleep(1)
                except Exception as e:
                    logger.warning(f"Payment check attempt {attempt} failed: {str(e)}")
        else:
            raise HTTPException(400, "Either payment_id or subscription_id is required")

        if not payment_valid:
            raise HTTPException(402, "Payment/Subscription verification failed")

        # Database operations
        try:
            with db.begin_nested():
                # Check for duplicate payment/subscription
                if payment_data.subscription_id:
                    existing_sub = db.query(model.Subscription).filter(
                        model.Subscription.paypal_subscription_id == payment_data.subscription_id
                    ).first()
                    if existing_sub:
                        raise HTTPException(409, "Duplicate subscription detected")
                elif payment_data.payment_id:
                    if db.query(Payment).filter_by(payment_id=payment_data.payment_id).first():
                        raise HTTPException(409, "Duplicate payment detected")

                # Create account if user doesn't exist
                if not current_user:
                    # Create user account from PayPal email
                    if not payer_email:
                        raise HTTPException(400, "Could not determine user email from payment")
                    
                    # Check if user already exists
                    existing_user = db.query(User).filter(User.email == payer_email).first()
                    if existing_user:
                        current_user = existing_user
                    else:
                        # Create new user account
                        # Generate a temporary password (user will need to reset)
                        import secrets
                        temp_password = secrets.token_urlsafe(16)
                        hashed_password = hashing.hash_password(temp_password)
                        
                        current_user = User(
                            email=payer_email,
                            name=payer_email.split("@")[0],  # Use email prefix as name
                            password=hashed_password,
                            subscription_plan=payment_data.plan,
                            subscription_status="active"
                        )
                        db.add(current_user)
                        db.flush()  # Flush to get user ID
                        
                        # Create audit log
                        db.add(AuditLog(
                            user_id=current_user.id,
                            action="account_created_from_payment",
                            details=f"Account created after payment {payment_data.payment_id}",
                            ip_address=request.client.host
                        ))

                # Create payment record (if one-time payment)
                if payment_data.payment_id:
                    new_payment = Payment(
                        payment_id=payment_data.payment_id,
                        amount=payment_data.amount,
                        status="completed",
                        ip_address=request.client.host,
                        user_id=current_user.id,
                        plan_type=payment_data.plan
                    )
                    db.add(new_payment)

                # Create subscription with PayPal subscription ID for recurring payments
                subscription = create_subscription(
                    current_user,
                    payment_data.plan,
                    payment_data.amount,
                    paypal_subscription_id=paypal_subscription_id,
                    db=db
                )
                
                current_user.subscription_status = "active"
                current_user.subscription_plan = payment_data.plan
                current_user.subscription_expires_at = subscription.current_period_end
                if paypal_subscription_id:
                    current_user.paypal_subscription_id = paypal_subscription_id

                # Create audit log
                db.add(AuditLog(
                    user_id=current_user.id,
                    action="payment_processed",
                    details=f"Payment {payment_data.payment_id} completed for {payment_data.plan} plan"
                ))

            # Trial session management - unblock if blocked
            trial_session = db.query(TrialSession).filter(
                TrialSession.ip_address == request.client.host
            ).first()
                
            if not trial_session:
                trial_session = TrialSession(
                    user_id=current_user.id,
                    ip_address=request.client.host,
                    first_seen=datetime.utcnow(),
                    blocked=False
                )
                db.add(trial_session)

            trial_session.blocked = False
            trial_session.unblocked_at = datetime.utcnow()
            db.commit()

            # Generate auth token for new user
            auth_token = None
            if not is_authenticated:
                from datetime import timedelta
                auth_token = tokens.create_access_token(
                    data={"sub": current_user.email},
                    expires_delta=timedelta(days=30)
                )

        except IntegrityError as ie:
            db.rollback()
            logger.error(f"Database integrity error: {str(ie)}")
            raise HTTPException(500, "Database operation failed")

        return JSONResponse({
            "status": "success",
            "message": "Payment verified and subscription activated",
            "user_created": not is_authenticated,
            "auth_token": auth_token,  # Return token for new users
            "subscription": {
                "plan": payment_data.plan,
                "status": "active"
            }
        })

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Payment verification error: {str(e)}", exc_info=True)
        raise HTTPException(500, f"Internal server error: {str(e)}")
