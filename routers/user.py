# api/endpoints/user.py
from fastapi import FastAPI,APIRouter, WebSocket, WebSocketDisconnect, HTTPException, Request,Depends,Response,status
from oauth2 import get_current_user
from starlette.websockets import WebSocketState  # 
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates 
from database.database import engine,get_db 
from models import model
from sqlalchemy.orm import Session
from datetime import datetime 
import logging
import tokens

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/account", tags=["Account"])

router.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


@router.get("/subscription")
async def subscription(
    request: Request,
    db: Session = Depends(get_db)
):
    context = {
        "request": request,
        "current_user": None,
        "is_authenticated": False,
        "title": "Subscription",
        "active_subscription": None,
        "server_time": datetime.utcnow().isoformat()
    }

    try:
        if "access_token" in request.cookies:
            token = request.cookies["access_token"].replace("Bearer ", "")
            payload = tokens.verify_token(token)
            
            if not (user_email := payload.get("sub")):
                raise HTTPException(status_code=401, detail="Invalid token")
            
            current_user = db.query(model.User).filter(
                model.User.email == user_email
            ).first()
            
            if current_user:
                context.update({
                    "current_user": current_user,
                    "is_authenticated": True,
                    "initials": (current_user.name[:2] if current_user.name else "AB").upper()
                })

                subscription = db.query(model.Payment).filter(
                    model.Payment.user_id == current_user.id
                ).order_by(model.Payment.created_at.desc()).first()
                
                # Check subscription status
                subscription_status = "Free trial"
                if subscription:
                    if subscription.status == "completed":
                        subscription_status = "Active"
                    else:
                        subscription_status = "Expired"
                
                context.update({
                    "active_subscription": subscription,
                    "subscription_status": subscription_status,
                })

    except HTTPException as e:
        logger.error(f"Subscription page auth error: {str(e)}")
    except Exception as e:
        logger.error(f"Subscription page error: {str(e)}")

    return templates.TemplateResponse("subscription.html", context)

@router.get("/subscribe")
async def subscribe_page(
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Subscribe page - Payment first, then account creation
    Allows unauthenticated users to pay first, then creates account
    """
    # Get plan from query params
    plan = request.query_params.get("plan", "starter")
    
    # Validate plan and ALWAYS get amount from PLAN_FEATURES (ignore URL amount parameter for security)
    from services.subscription_service import PLAN_FEATURES
    if plan not in PLAN_FEATURES:
        plan = "starter"
    
    # ALWAYS use the price from PLAN_FEATURES - ignore any amount in URL for security
    amount = PLAN_FEATURES[plan]["price"]
    
    # Get PayPal client ID from environment
    import os
    paypal_client_id = os.getenv('PAYPAL_CLIENT_ID', '')
    
    # Check if user is authenticated (optional)
    current_user = None
    is_authenticated = False
    initials = "AB"
    
    if "access_token" in request.cookies:
        try:
            token = request.cookies["access_token"].replace("Bearer ", "")
            payload = tokens.verify_token(token)
            user_email = payload.get("sub")
            if user_email:
                current_user = db.query(model.User).filter(model.User.email == user_email).first()
                if current_user:
                    is_authenticated = True
                    initials = (current_user.name[:2] if current_user.name else "AB").upper()
        except Exception:
            pass  # Continue without auth - payment-first flow
    
    # ALWAYS use price from PLAN_FEATURES (security: ignore any URL amount parameter)
    plan_price = PLAN_FEATURES[plan]["price"]
    
    return templates.TemplateResponse("subscribe.html", {
        "request": request,
        "current_user": current_user,
        "is_authenticated": is_authenticated,
        "initials": initials,
        "title": "Subscribe",
        "plan": plan,
        "amount": plan_price,  # Always from backend, never from URL
        "plan_price": plan_price,  # Same value for consistency
        "paypal_client_id": paypal_client_id,
        "plan_features": PLAN_FEATURES.get(plan, PLAN_FEATURES["starter"])
    })