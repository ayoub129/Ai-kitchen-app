"""
Account Management Router - My Account page with subscription management
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from database.database import get_db
from models import model
import tokens
from services.subscription_service import (
    get_user_subscription_info,
    upgrade_subscription,
    downgrade_subscription,
    PLAN_FEATURES
)
from datetime import datetime
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/account", tags=["Account"])
templates = Jinja2Templates(directory="templates")

@router.get("", response_class=HTMLResponse)
async def account_page(request: Request, db: Session = Depends(get_db)):
    """My Account page - subscription management"""
    # Check authentication
    if "access_token" not in request.cookies:
        return RedirectResponse(url="/login", status_code=302)
    
    try:
        token = request.cookies["access_token"].replace("Bearer ", "")
        payload = tokens.verify_token(token)
        user_email = payload.get("sub")
        current_user = db.query(model.User).filter(model.User.email == user_email).first()
        
        if not current_user:
            return RedirectResponse(url="/login", status_code=302)
    except Exception as e:
        logger.error(f"Auth error: {e}")
        return RedirectResponse(url="/login", status_code=302)
    
    # Get subscription info
    subscription_info = get_user_subscription_info(current_user, db)
    
    # Ensure subscription_info has all required fields with defaults
    if not subscription_info:
        subscription_info = {
            "plan": "free",
            "plan_name": "Free",
            "status": "inactive",
            "amount": 0,
            "billing_cycle": "monthly",
            "current_period_start": None,
            "current_period_end": None,
            "cancel_at_period_end": False,
            "usage": None,
            "features": [],
            "has_access": False
        }
    else:
        # Ensure all fields exist with defaults
        subscription_info.setdefault("plan", "free")
        subscription_info.setdefault("plan_name", "Free")
        subscription_info.setdefault("status", "inactive")
        subscription_info.setdefault("amount", 0)
        subscription_info.setdefault("billing_cycle", "monthly")
        subscription_info.setdefault("current_period_start", None)
        subscription_info.setdefault("current_period_end", None)
        subscription_info.setdefault("cancel_at_period_end", False)
        subscription_info.setdefault("usage", None)
        subscription_info.setdefault("features", [])
        subscription_info.setdefault("has_access", False)
    
    # Get all available plans for comparison
    available_plans = {
        plan_type: {
            "name": features["name"],
            "price": features["price"],
            "features": features["features"]
        }
        for plan_type, features in PLAN_FEATURES.items()
    }
    
    return templates.TemplateResponse("account.html", {
        "request": request,
        "current_user": current_user,
        "is_authenticated": True,
        "initials": (current_user.name[:2] if current_user.name else "AB").upper(),
        "title": "My Account",
        "subscription": subscription_info,
        "available_plans": available_plans
    })

@router.post("/upgrade")
async def upgrade_plan(
    request: Request,
    plan_type: str,
    db: Session = Depends(get_db)
):
    """Upgrade user subscription (takes effect immediately)"""
    if "access_token" not in request.cookies:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        token = request.cookies["access_token"].replace("Bearer ", "")
        payload = tokens.verify_token(token)
        user_email = payload.get("sub")
        current_user = db.query(model.User).filter(model.User.email == user_email).first()
        
        if not current_user:
            raise HTTPException(status_code=404, detail="User not found")
    except Exception as e:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if plan_type not in ["starter", "premium"]:
        raise HTTPException(status_code=400, detail="Invalid plan type")
    
    try:
        subscription = upgrade_subscription(current_user, plan_type, db)
        return JSONResponse({
            "status": "success",
            "message": f"Successfully upgraded to {plan_type} plan",
            "subscription": get_user_subscription_info(current_user, db)
        })
    except Exception as e:
        logger.error(f"Upgrade error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/downgrade")
async def downgrade_plan(
    request: Request,
    plan_type: str,
    db: Session = Depends(get_db)
):
    """Downgrade user subscription (takes effect at end of period)"""
    if "access_token" not in request.cookies:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        token = request.cookies["access_token"].replace("Bearer ", "")
        payload = tokens.verify_token(token)
        user_email = payload.get("sub")
        current_user = db.query(model.User).filter(model.User.email == user_email).first()
        
        if not current_user:
            raise HTTPException(status_code=404, detail="User not found")
    except Exception as e:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if plan_type not in ["free", "starter"]:
        raise HTTPException(status_code=400, detail="Invalid plan type")
    
    try:
        subscription = downgrade_subscription(current_user, plan_type, db)
        return JSONResponse({
            "status": "success",
            "message": f"Subscription will change to {plan_type} at end of current period",
            "subscription": get_user_subscription_info(current_user, db)
        })
    except Exception as e:
        logger.error(f"Downgrade error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/usage")
async def get_usage(request: Request, db: Session = Depends(get_db)):
    """Get current usage statistics"""
    if "access_token" not in request.cookies:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        token = request.cookies["access_token"].replace("Bearer ", "")
        payload = tokens.verify_token(token)
        user_email = payload.get("sub")
        current_user = db.query(model.User).filter(model.User.email == user_email).first()
        
        if not current_user:
            raise HTTPException(status_code=404, detail="User not found")
    except Exception as e:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    subscription_info = get_user_subscription_info(current_user, db)
    return JSONResponse(subscription_info)
