from fastapi import APIRouter, Depends, status, HTTPException, Response, Form, UploadFile, File, Request, Body
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import func
from database.database import get_db
from schemas.user import UserCreate, UserLogin
from models import model
from crud.user import create_user
import hashing
import tokens
from schemas import user
import oauth2
from fastapi.security import OAuth2PasswordRequestForm
from datetime import datetime
import os
import hashlib
import json
router = APIRouter(prefix="/auth", tags=["Auth"])
templates = Jinja2Templates(directory="templates")

@router.post("/sign-up")
@router.post("/register")
async def register(
    request: Request,
    db: Session = Depends(get_db)
):
    content_type = request.headers.get("content-type", "")
    error_message = None
    
    # Handle JSON requests
    if "application/json" in content_type:
        try:
            body = await request.json()
            user_data = UserCreate(**body)
            name = user_data.name
            email = user_data.email
            password = user_data.password
        except Exception as e:
            error_message = f"Invalid data: {str(e)}"
    else:
        # Handle form data
        form_data = await request.form()
        name = form_data.get("name")
        email = form_data.get("email")
        password = form_data.get("password")
        
        if not name or not email or not password:
            error_message = "Please fill in all required fields"
    
    # If there's an error, handle based on content type
    if error_message:
        if "application/json" in content_type:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=400, content={"detail": error_message})
        else:
            return templates.TemplateResponse("signup.html", {
                "request": request,
                "current_user": None,
                "is_authenticated": False,
                "initials": "AB",
                "title": "Sign Up",
                "error_message": error_message,
                "name": name if 'name' in locals() else "",
                "email": email if 'email' in locals() else "",
            })
    
    # Check if user already exists
    val_user = db.query(model.User).filter(model.User.email == email).first()
    if val_user:
        error_msg = "An account with this email already exists. Please sign in instead."
        if "application/json" in content_type:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=400, content={"detail": error_msg})
        else:
            return templates.TemplateResponse("signup.html", {
                "request": request,
                "current_user": None,
                "is_authenticated": False,
                "initials": "AB",
                "title": "Sign Up",
                "error_message": error_msg,
                "name": name,
                "email": email,
            })
    
    try:
        # Create UserCreate object
        user_create = UserCreate(name=name, email=email, password=password)
        new_user = create_user(db, user_create)
        
        # Auto-login after registration
        access_token = tokens.create_access_token(data={"sub": new_user.email})
        from fastapi.responses import RedirectResponse
        
        # Check if plan and amount are in query params
        plan = request.query_params.get("plan")
        amount = request.query_params.get("amount")
        
        if plan and amount:
            # Redirect to PayPal subscription page
            response = RedirectResponse(url=f"/account/subscribe?plan={plan}&amount={amount}", status_code=303)
        else:
            # Redirect to assistant
            response = RedirectResponse(url="/assistant", status_code=303)
        
        response.set_cookie(
            key="access_token",
            value=f"Bearer {access_token}",
            httponly=True,
            max_age=3600,
            secure=True,
            samesite="Lax"
        )
        return response
    except Exception as e:
        error_msg = f"An error occurred: {str(e)}"
        if "application/json" in content_type:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=500, content={"detail": error_msg})
        else:
            return templates.TemplateResponse("signup.html", {
                "request": request,
                "current_user": None,
                "is_authenticated": False,
                "initials": "AB",
                "title": "Sign Up",
                "error_message": error_msg,
                "name": name,
                "email": email,
            })

@router.post("/sign-in")
@router.post("/login")
async def login(
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):
    content_type = request.headers.get("content-type", "")
    error_message = None
    
    # Handle JSON requests
    if "application/json" in content_type:
        try:
            body = await request.json()
            credentials = UserLogin(**body)
            email = credentials.email
            password = credentials.password
        except Exception as e:
            error_message = f"Invalid data: {str(e)}"
    else:
        # Handle form data
        form_data = await request.form()
        email = form_data.get("email")
        password = form_data.get("password")
        
        if not email or not password:
            error_message = "Please fill in all required fields"
    
    # If there's an error, handle based on content type
    if error_message:
        if "application/json" in content_type:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=400, content={"detail": error_message})
        else:
            return templates.TemplateResponse("signin.html", {
                "request": request,
                "current_user": None,
                "is_authenticated": False,
                "initials": "AB",
                "title": "Sign In",
                "error_message": error_message,
                "email": email if 'email' in locals() else "",
            })
    
    user = db.query(model.User).filter(
        model.User.email == email
    ).first()

    if not user:
        error_msg = "No account found with this email address."
        if "application/json" in content_type:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=404, content={"detail": error_msg})
        else:
            return templates.TemplateResponse("signin.html", {
                "request": request,
                "current_user": None,
                "is_authenticated": False,
                "initials": "AB",
                "title": "Sign In",
                "error_message": error_msg,
                "email": email,
            })
    
    if not hashing.verify_password(password, user.password):
        error_msg = "Incorrect password. Please try again."
        if "application/json" in content_type:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=401, content={"detail": error_msg})
        else:
            return templates.TemplateResponse("signin.html", {
                "request": request,
                "current_user": None,
                "is_authenticated": False,
                "initials": "AB",
                "title": "Sign In",
                "error_message": error_msg,
                "email": email,
            })

    access_token = tokens.create_access_token(
        data={"sub": user.email}  
    )

    # Redirect to /assistant after login
    from fastapi.responses import RedirectResponse
    redirect_response = RedirectResponse(url="/assistant", status_code=303)
    
    # Set cookie on the redirect response
    redirect_response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        max_age=3600,
        secure=True,
        samesite="Lax"
    )
    
    return redirect_response


@router.get("/logout")
def logout(response: Response):
    response = RedirectResponse(url="/")
    response.delete_cookie("access_token")
    return response