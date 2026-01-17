from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session
from database.database import get_db
from models import model
import tokens
import os
import json
import base64
from typing import List, Optional
import uuid
from pathlib import Path
from services.subscription_service import (
    check_free_trial_access, 
    record_free_trial_usage,
    check_user_subscription_access,
    get_user_subscription_info
)


router = APIRouter(prefix="/api/assistant", tags=["Assistant"])

# Create uploads directory if it doesn't exist
UPLOAD_DIR = Path("static/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

GENERATED_DIR = Path("static/generated")
GENERATED_DIR.mkdir(parents=True, exist_ok=True)

def write_log(message: str):
    """Write directly to log file as backup"""
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            from datetime import datetime
            f.write(f"[{datetime.now().isoformat()}] {message}\n")
            f.flush()
    except Exception as e:
        print(f"Failed to write to log file: {e}")

@router.get("/test")
async def test_endpoint(request: Request):
    """Test endpoint to verify routing works"""
    print("=== TEST ENDPOINT CALLED ===", file=sys.stderr, flush=True)
    return {"status": "ok", "message": "Assistant router is working"}

@router.post("/test-post")
async def test_post_endpoint(request: Request):
    """Test POST endpoint to verify routing works"""
    print("=== TEST POST ENDPOINT CALLED ===", file=sys.stderr, flush=True)
    try:
        form = await request.form()
        write_log(f"Form keys: {list(form.keys())}")
    except Exception as e:
        write_log(f"Error reading form: {e}")
    return {"status": "ok", "message": "Assistant POST router is working"}

@router.post("/generate")
async def generate_images(
    request: Request,
    db: Session = Depends(get_db),
    images: Optional[List[UploadFile]] = File(default=None)
):
    """
    Generate AI kitchen designs based on user selections and uploaded images
    Access control:
    - Free plan: IP-based, 1 use only
    - Paid plans: Account-based, feature limits
    """
    write_log("=" * 80)
    write_log("=== /api/assistant/generate ENDPOINT CALLED ===")
    write_log("=" * 80)
    
    # Log that we've reached the endpoint
    print("=" * 80, file=sys.stderr)
    print("=== /api/assistant/generate ENDPOINT CALLED ===", file=sys.stderr)
    print("=" * 80, file=sys.stderr)
    
    try:
        write_log("Step 1: Checking authentication and access control...")
        
        # Get client IP
        client_ip = request.client.host
        if "x-forwarded-for" in request.headers:
            client_ip = request.headers["x-forwarded-for"].split(",")[0].strip()
        
        # Get current user
        current_user = None
        if "access_token" in request.cookies:
            write_log("Access token found in cookies")
            token = request.cookies["access_token"].replace("Bearer ", "")
            try:
                payload = tokens.verify_token(token)
                user_email = payload.get("sub")
                write_log(f"Token verified for user: {user_email}")
                current_user = db.query(model.User).filter(model.User.email == user_email).first()
                if current_user:
                    write_log(f"User found in database: {current_user.email} (ID: {current_user.id})")
                else:
                    write_log(f"User not found in database: {user_email}")
            except Exception as e:
                write_log(f"Token verification failed: {e}")
                import traceback
                write_log(traceback.format_exc())
        else:
            write_log("No access_token in cookies")

        # Access Control Logic
        if not current_user:
            # Free plan - IP-based access control
            write_log(f"Free plan access check for IP: {client_ip}")
            
            has_access, message = check_free_trial_access(client_ip, db)
            if not has_access:
                write_log(f"Access denied: {message}")
                return JSONResponse(
                    status_code=403,
                    content={
                        "error": "Free trial limit reached",
                        "message": message,
                        "upgrade_required": True,
                        "redirect_url": "/pricing"
                    }
                )
            
            # Record usage before proceeding
            record_free_trial_usage(client_ip, db)
            write_log("Free trial usage recorded")
        else:
            # Paid plan - Account-based access control
            write_log(f"Paid plan access check for user: {current_user.email}")
            
            has_access, message, usage_info = check_user_subscription_access(current_user, db)
            if not has_access:
                write_log(f"Access denied: {message}")
                return JSONResponse(
                    status_code=403,
                    content={
                        "error": "Subscription limit reached",
                        "message": message,
                        "usage_info": usage_info,
                        "upgrade_required": True,
                        "redirect_url": "/account"
                    }
                )
            
            write_log(f"Access granted. Usage info: {usage_info}")
            
            # Record usage in audit log
            from models.model import AuditLog
            audit_log = AuditLog(
                user_id=current_user.id,
                action="ai_design_generated",
                details=f"Generated AI design - Plan: {usage_info.get('plan', 'unknown')}",
                ip_address=client_ip
            )
            db.add(audit_log)
            db.commit()

        write_log("Step 2: Parsing form data...")
        # Parse form data for selections
        form = await request.form()
        form_keys = list(form.keys())
        write_log(f"Form keys: {form_keys}")
        selections_json = form.get("selections")
        if not selections_json:
            write_log("No selections provided in form data")
            raise HTTPException(status_code=400, detail="No selections provided")
        
        write_log(f"Selections JSON received (length: {len(selections_json)})")
        try:
            selections = json.loads(selections_json)
            write_log(f"Selections parsed successfully: {selections}")
        except json.JSONDecodeError as e:
            write_log(f"JSON decode error: {e}")
            write_log(f"Raw selections: {selections_json[:200]}...")
            raise HTTPException(status_code=400, detail="Invalid selections format")
        
        write_log("Step 3: Handling uploaded images...")
        # Handle uploaded images
        uploaded_files = []
        if images:
            write_log(f"Received {len(images)} image(s)")
            for idx, file in enumerate(images):
                if file and file.filename:
                    write_log(f"Processing image {idx+1}: {file.filename}")
                    try:
                        file_id = str(uuid.uuid4())
                        file_ext = os.path.splitext(file.filename)[1] or '.jpg'
                        file_path = UPLOAD_DIR / f"{file_id}{file_ext}"
                        
                        write_log(f"Saving to: {file_path}")
                        logger.info(f"Saving to: {file_path}")
                        content = await file.read()
                        write_log(f"File size: {len(content)} bytes")
                        logger.info(f"File size: {len(content)} bytes")
                        with open(file_path, "wb") as f:
                            f.write(content)
                        write_log(f"File saved successfully: {file_path}")
                        logger.info(f"File saved successfully: {file_path}")
                        
                        uploaded_files.append({
                            "id": file_id,
                            "path": str(file_path),
                            "url": f"/static/uploads/{file_id}{file_ext}"
                        })
                        write_log(f"Image {idx+1} added to uploaded_files list")
                    except Exception as e:
                        write_log(f"Error saving file {file.filename}: {e}")
                        import traceback
                        write_log(traceback.format_exc())
                        continue
                else:
                    write_log(f"Image {idx+1} is None or has no filename")
        else:
            write_log("No images provided")

        write_log(f"Total uploaded files: {len(uploaded_files)}")

        write_log("Step 4: Building prompt...")
        # Generate prompt for AI
        prompt = build_prompt(selections, uploaded_files)
        write_log(f"Prompt built (length: {len(prompt)} characters)")
        
        write_log("Step 5: Calling generate_ai_images...")
        # Generate images using AI
        user_id = current_user.id if current_user else None
        generated_images = await generate_ai_images(prompt, uploaded_files, user_id)
        write_log(f"Generated {len(generated_images)} image(s)")
        
        write_log("Step 6: Returning success response")
        # Save to design history if user has Starter or Premium plan
        if current_user:
            try:
                subscription_info = get_user_subscription_info(current_user, db)
                plan = subscription_info.get("plan", "free")
                
                # Only save history for Starter and Premium plans
                if plan in ["starter", "premium"]:
                    design_history = model.DesignHistory(
                        user_id=current_user.id,
                        prompt=prompt,
                        selections=selections_json,
                        image_urls=json.dumps(generated_images)
                    )
                    db.add(design_history)
                    db.commit()
                    write_log(f"Design saved to history for user {current_user.id}")
            except Exception as e:
                write_log(f"Error saving design history: {e}")
                # Don't fail the request if history save fails
                db.rollback()
        
        return JSONResponse({
            "status": "success",
            "images": generated_images,
            "selections": selections
        })
        
    except HTTPException:
        # Re-raise HTTPExceptions as-is (they already have proper status codes and messages)
        raise
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        write_log(f"ERROR in /api/assistant/generate:")
        write_log(f"Error message: {str(e)}")
        write_log(f"Full traceback:\n{error_trace}")
        # Return error details to help debug
        error_message = str(e)
        raise HTTPException(
            status_code=500, 
            detail=f"Error generating images: {error_message}. Check server logs for details."
        )


def build_prompt(selections: dict, uploaded_files: List[dict]) -> str:
    """Build a detailed prompt for AI image generation"""
    prompt_parts = [
        "A kitchen design with the following specifications:",
        f"Layout: {selections.get('layout', 'Not specified')}",
        f"Style: {selections.get('style', 'Not specified')}",
        f"Cabinet Color: {selections.get('cabinetColor', 'Not specified')}",
        f"Worktop Material: {selections.get('worktopMaterial', 'Not specified')}",
        f"Backsplash Material: {selections.get('backsplashMaterial', 'Not specified')}",
        f"Budget: {selections.get('budget', 'Not specified')}",
        f"Timeline: {selections.get('timeline', 'Not specified')}",
    ]
    
    if selections.get('prompt'):
        prompt_parts.append(f"Additional requirements: {selections.get('prompt')}")
    
    if uploaded_files:
        prompt_parts.append(f"Based on {len(uploaded_files)} reference image(s) provided.")
    
    return ". ".join(prompt_parts)


def convert_image_to_supported_format(image_path: Path) -> Path:
    """
    Convert image to a format supported by OpenAI (JPEG, PNG, or WebP)
    Returns the path to the converted image (or original if already supported)
    """
    try:
        from PIL import Image
        import mimetypes
        
        # Check if already in supported format
        mime_type, _ = mimetypes.guess_type(str(image_path))
        supported_mimes = ['image/jpeg', 'image/png', 'image/webp']
        
        if mime_type in supported_mimes:
            return image_path
        
        # Convert to JPEG (most compatible)
        write_log(f"Converting image from {mime_type} to JPEG")
        
        img = Image.open(image_path)
        # Convert RGBA to RGB if necessary (JPEG doesn't support transparency)
        if img.mode in ('RGBA', 'LA', 'P'):
            background = Image.new('RGB', img.size, (255, 255, 255))
            if img.mode == 'P':
                img = img.convert('RGBA')
            background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
            img = background
        elif img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Create new path with .jpg extension
        converted_path = image_path.with_suffix('.jpg')
        img.save(converted_path, 'JPEG', quality=95)
        write_log(f"Converted image saved to: {converted_path}")
        
        return converted_path
    except ImportError:
        write_log("PIL/Pillow not available, cannot convert image format")
        return image_path
    except Exception as e:
        logger.error(f"Error converting image: {e}")
        write_log(f"Error converting image: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return image_path


async def generate_ai_images(prompt: str, uploaded_files: List[dict], user_id: Optional[int] = None) -> List[str]:
    """
    Generate AI images using OpenAI DALL-E 3 or Gemini
    Sends user selections and uploaded images to AI for generation
    user_id is None for free plan users
    """
    write_log("=" * 80)
    write_log("=== generate_ai_images() CALLED ===")
    write_log(f"User ID: {user_id or 'Free User'}, Prompt length: {len(prompt)}, Files: {len(uploaded_files)}")
    logger.info("=" * 80)
    logger.info("=== generate_ai_images() CALLED ===")
    logger.info(f"User ID: {user_id or 'Free User'}, Prompt length: {len(prompt)}, Files: {len(uploaded_files)}")
    
    generated_urls = []
    
    # Get API key from environment
    openai_api_key = os.getenv("OPENAI_API_KEY")
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    banana_api_key = os.getenv("BANANA_API_KEY")
    
    # Debug: Log API key status (without exposing the key)
    write_log("=== AI Generation Debug ===")
    logger.info("=== AI Generation Debug ===")
    if openai_api_key:
        write_log(f"✓ OpenAI API key found: {openai_api_key[:15]}... (length: {len(openai_api_key)})")
        logger.info(f"✓ OpenAI API key found: {openai_api_key[:15]}... (length: {len(openai_api_key)})")
    else:
        write_log("✗ WARNING: OPENAI_API_KEY not found in environment")
        logger.warning("✗ WARNING: OPENAI_API_KEY not found in environment")
        openai_vars = [k for k in os.environ.keys() if 'OPENAI' in k.upper()]
        write_log(f"Available env vars with 'OPENAI': {openai_vars}")
        logger.warning(f"Available env vars with 'OPENAI': {openai_vars}")
        # Try to read from systemd environment
        import subprocess
        try:
            result = subprocess.run(['systemctl', 'show', 'fastapi.service', '--property=Environment'], 
                                  capture_output=True, text=True)
            write_log(f"Systemd Environment: {result.stdout}")
            logger.warning(f"Systemd Environment: {result.stdout}")
        except Exception as e:
            write_log(f"Could not read systemd env: {e}")
            logger.warning(f"Could not read systemd env: {e}")
    
    # Convert images to supported formats before sending to AI
    converted_files = []
    for uploaded_file in uploaded_files:
        original_path = Path(uploaded_file["path"])
        converted_path = convert_image_to_supported_format(original_path)
        converted_file = uploaded_file.copy()
        converted_file["path"] = str(converted_path)
        converted_files.append(converted_file)
    
    # Try OpenAI first, then Gemini, then Banana
    try:
        if openai_api_key:
            write_log("Attempting to generate with OpenAI...")
            logger.info("Attempting to generate with OpenAI...")
            generated_urls = await generate_with_openai(prompt, converted_files, openai_api_key)
        elif gemini_api_key:
            write_log("Attempting to generate with Gemini...")
            logger.info("Attempting to generate with Gemini...")
            generated_urls = await generate_with_gemini(prompt, converted_files, gemini_api_key)
        elif banana_api_key:
            write_log("Attempting to generate with Banana...")
            logger.info("Attempting to generate with Banana...")
            generated_urls = await generate_with_banana(prompt, converted_files, banana_api_key)
        else:
            # Fallback to placeholder if no API keys
            write_log("No AI API keys found, using placeholder images")
            logger.warning("No AI API keys found, using placeholder images")
            generated_urls = await create_placeholder_images(uploaded_files)
    except Exception as e:
        write_log(f"Error generating images with AI: {e}")
        logger.error(f"Error generating images with AI: {e}")
        import traceback
        error_trace = traceback.format_exc()
        write_log(f"Full traceback:\n{error_trace}")
        logger.error(f"Full traceback:\n{error_trace}")
        # Re-raise the error instead of silently falling back to placeholders
        # This allows the frontend to show the actual error message
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate images: {str(e)}. Please try again with a different image format (JPEG, PNG, or WebP)."
        )
    
    write_log(f"Returning {len(generated_urls)} generated image(s)")
    logger.info(f"Returning {len(generated_urls)} generated image(s)")
    return generated_urls


async def generate_with_openai(prompt: str, uploaded_files: List[dict], api_key: str) -> List[str]:
    """Generate images using OpenAI GPT Image Edit endpoint"""
    try:
        from openai import AsyncOpenAI
        import base64
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        
        # Check if it's a project key (starts with sk-proj-)
        # Project keys require OPENAI_PROJECT_ID
        project_id = os.getenv("OPENAI_PROJECT_ID")
        if api_key.startswith("sk-proj-"):
            if project_id:
                logger.info(f"Using project-based API key with project ID")
                client = AsyncOpenAI(api_key=api_key, project=project_id, timeout=120.0)
            else:
                logger.warning("WARNING: Project API key detected but OPENAI_PROJECT_ID not set")
                logger.warning("Attempting without project ID (may fail)")
                client = AsyncOpenAI(api_key=api_key, timeout=120.0)
        else:
            client = AsyncOpenAI(api_key=api_key, timeout=120.0)
        
        logger.info("OpenAI async client initialized successfully")
        
        generated_urls = []
        
        # Build enhanced prompt for kitchen design
        enhanced_prompt = f"""
Generate a photorealistic kitchen design image based on the reference images provided.
{prompt}

Create a professional, high-quality kitchen interior design that incorporates the style, layout, and features from the reference images.
The design should be realistic, well-lit, and showcase modern kitchen aesthetics.
"""
        
        try:
            # Prepare image files for OpenAI API
            # Use pathlib.Path directly - the async client can handle Path objects correctly
            # Path objects preserve file information and the library can detect MIME type from the file
            from pathlib import Path
            
            image_files = []
            for uploaded_file in uploaded_files:
                image_path = uploaded_file["path"]
                if not os.path.exists(image_path):
                    raise FileNotFoundError(f"Image file not found: {image_path}")
                
                # Verify the file is in a supported format
                import mimetypes
                mime_type, _ = mimetypes.guess_type(image_path)
                supported_mimes = ['image/jpeg', 'image/png', 'image/webp']
                if mime_type not in supported_mimes:
                    raise ValueError(f"Image format {mime_type} is not supported. Please convert to JPEG, PNG, or WebP.")
                
                # Convert to Path object - the library will handle file reading and MIME type detection
                path_obj = Path(image_path)
                image_files.append(path_obj)
                logger.info(f"Prepared image file: {image_path} (mime: {mime_type})")
            
            # Use OpenAI image edit endpoint with GPT Image model
            if image_files:
                logger.info(f"Calling OpenAI images.edit with {len(image_files)} image(s)")
                logger.info(f"Model: gpt-image-1.5")
                logger.info(f"Prompt length: {len(enhanced_prompt)} characters")
                logger.info(f"Prompt preview: {enhanced_prompt[:150]}...")
                
                try:
                    # Call the API asynchronously
                    # Pass Path objects directly - the library handles file reading and MIME type detection
                    # For single image, pass the Path; for multiple, pass as list
                    logger.info("Making OpenAI API call (async)...")
                    result = await client.images.edit(
                        model="gpt-image-1.5",
                        image=image_files[0] if len(image_files) == 1 else image_files,
                        prompt=enhanced_prompt,
                        timeout=120.0,
                        n=1  # Generate only 1 image
                    )
                    logger.info("✓ OpenAI API call successful!")
                    logger.info(f"Response type: {type(result)}")
                except Exception as api_error:
                    error_type = type(api_error).__name__
                    error_msg = str(api_error)
                    logger.error(f"✗ OpenAI API error: {error_type}")
                    logger.error(f"Error message: {error_msg}")
                    
                    # Try to get more error details
                    if hasattr(api_error, 'response'):
                        try:
                            if hasattr(api_error.response, 'json'):
                                error_body = await api_error.response.json()
                                logger.error(f"API Error Response (JSON): {error_body}")
                            elif hasattr(api_error.response, 'text'):
                                error_text = await api_error.response.text()
                                logger.error(f"API Error Response (text): {error_text}")
                            else:
                                logger.error(f"API Response (raw): {api_error.response}")
                        except Exception as e:
                            logger.error(f"Could not parse error response: {e}")
                    
                    if hasattr(api_error, 'body'):
                        logger.error(f"Error body: {api_error.body}")
                    if hasattr(api_error, 'status_code'):
                        logger.error(f"HTTP Status: {api_error.status_code}")
                    
                    # Log full traceback
                    import traceback
                    logger.error(f"Full traceback:\n{traceback.format_exc()}")
                    
                    # Re-raise with more context
                    raise Exception(f"OpenAI API Error ({error_type}): {error_msg}") from api_error
            else:
                # If no images, use generate endpoint instead
                result = await client.images.generate(
                    model="dall-e-3",
                    prompt=enhanced_prompt,
                    size="1024x1024",
                    quality="standard",
                    n=1,
                )
                # For generate, we get URL, need to download
                import aiohttp
                async with aiohttp.ClientSession() as session:
                    async with session.get(result.data[0].url) as resp:
                        if resp.status == 200:
                            content = await resp.read()
                            image_id = str(uuid.uuid4())
                            image_path = GENERATED_DIR / f"{image_id}.jpg"
                            # Write file in thread pool to avoid blocking
                            executor = ThreadPoolExecutor(max_workers=2)
                            loop = asyncio.get_event_loop()
                            def write_file(path, data):
                                with open(path, "wb") as f:
                                    f.write(data)
                            await loop.run_in_executor(executor, write_file, image_path, content)
                            generated_urls.append(f"/static/generated/{image_id}.jpg")
                            executor.shutdown(wait=False)
                return generated_urls
            
            # Get base64 image from edit result
            if not result or not result.data or len(result.data) == 0:
                raise ValueError("No image data returned from OpenAI API")
            
            # Check if result has b64_json or url
            if hasattr(result.data[0], 'b64_json') and result.data[0].b64_json:
                image_base64 = result.data[0].b64_json
                image_bytes = base64.b64decode(image_base64)
            elif hasattr(result.data[0], 'url') and result.data[0].url:
                # If URL is returned instead, download it
                logger.info("Downloading image from URL...")
                import aiohttp
                async with aiohttp.ClientSession() as session:
                    async with session.get(result.data[0].url) as resp:
                        if resp.status == 200:
                            image_bytes = await resp.read()
                        else:
                            raise ValueError(f"Failed to download image from URL: {resp.status}")
            else:
                raise ValueError("No image data found in API response")
            
            # Save the image using thread pool to avoid blocking
            image_id = str(uuid.uuid4())
            image_path = GENERATED_DIR / f"{image_id}.jpg"
            
            executor = ThreadPoolExecutor(max_workers=2)
            loop = asyncio.get_event_loop()
            
            def write_file(path, data):
                with open(path, "wb") as f:
                    f.write(data)
            
            await loop.run_in_executor(executor, write_file, image_path, image_bytes)
            generated_urls.append(f"/static/generated/{image_id}.jpg")
            
            executor.shutdown(wait=False)
            return generated_urls
            
        except Exception as e:
            logger.error(f"Error generating image with OpenAI: {e}")
            import traceback
            error_trace = traceback.format_exc()
            logger.error(f"Full traceback:\n{error_trace}")
            # Fallback to placeholder
            return await create_placeholder_images(uploaded_files)
        
    except ImportError:
        logger.error("OpenAI library not installed. Install with: pip install openai")
        return await create_placeholder_images(uploaded_files)
    except Exception as e:
        logger.error(f"OpenAI generation error: {e}")
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"Full traceback:\n{error_trace}")
        return await create_placeholder_images(uploaded_files)


async def analyze_images_with_openai_vision(uploaded_files: List[dict], client) -> str:
    """Analyze uploaded kitchen images using OpenAI Vision"""
    try:
        # Analyze first image (or combine analysis of multiple)
        image_path = uploaded_files[0]["path"]
        
        # Read and encode image
        with open(image_path, "rb") as image_file:
            image_data = image_file.read()
            image_base64 = base64.b64encode(image_data).decode('utf-8')
            
            # Determine image format
            import mimetypes
            mime_type, _ = mimetypes.guess_type(image_path)
            if not mime_type:
                mime_type = "image/jpeg"
            
            response = client.chat.completions.create(
                model="gpt-4o",  # Updated to latest GPT-4 model with vision support
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": "Analyze this kitchen image and describe the current layout, style, colors, and key features. Provide a brief summary that can be used to generate similar designs."
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{mime_type};base64,{image_base64}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=300
            )
        
        return response.choices[0].message.content
    except Exception as e:
        print(f"Error in image analysis: {e}")
        import traceback
        traceback.print_exc()
        return ""


async def generate_with_gemini(prompt: str, uploaded_files: List[dict], api_key: str) -> List[str]:
    """Generate images using Google Gemini (via text-to-image or prompt enhancement)"""
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        
        # Gemini can analyze images and enhance prompts
        model = genai.GenerativeModel('gemini-pro-vision')
        
        enhanced_prompt = prompt
        if uploaded_files:
            # Analyze images with Gemini
            try:
                image_path = uploaded_files[0]["path"]
                with open(image_path, "rb") as img_file:
                    response = model.generate_content([
                        "Analyze this kitchen image and describe the layout, style, and features:",
                        img_file.read()
                    ])
                    enhanced_prompt = f"{prompt}\n\nReference analysis: {response.text}"
            except Exception as e:
                print(f"Error analyzing with Gemini: {e}")
        
        # Note: Gemini doesn't directly generate images, but we can use it to enhance prompts
        # For actual image generation, you'd need to use Gemini's image generation API or
        # use the enhanced prompt with another service
        # For now, return placeholders
        return await create_placeholder_images(uploaded_files)
    except ImportError:
        print("Google Generative AI library not installed. Install with: pip install google-generativeai")
        return await create_placeholder_images(uploaded_files)
    except Exception as e:
        print(f"Gemini generation error: {e}")
        return await create_placeholder_images(uploaded_files)


async def generate_with_banana(prompt: str, uploaded_files: List[dict], api_key: str) -> List[str]:
    """Generate images using Banana.dev API"""
    # Banana.dev hosts various models - implementation depends on specific model
    # This is a placeholder structure
    try:
        import aiohttp
        
        # Example structure - adjust based on Banana.dev API
        async with aiohttp.ClientSession() as session:
            # This would call Banana.dev's API
            # Implementation depends on the specific model endpoint
            pass
        
        return await create_placeholder_images(uploaded_files)
    except Exception as e:
        print(f"Banana.dev generation error: {e}")
        return await create_placeholder_images(uploaded_files)


async def create_placeholder_images(uploaded_files: List[dict]) -> List[str]:
    """Create placeholder images when AI generation is not available"""
    generated_urls = []
    # Generate only 1 placeholder image
    image_id = str(uuid.uuid4())
    image_path = GENERATED_DIR / f"{image_id}.jpg"
    await create_single_placeholder(image_path, 1)
    generated_urls.append(f"/static/generated/{image_id}.jpg")
    return generated_urls


@router.get("/history")
async def get_design_history(
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Get design history for authenticated users with Starter or Premium plans
    """
    # Check authentication
    if "access_token" not in request.cookies:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        token = request.cookies["access_token"].replace("Bearer ", "")
        payload = tokens.verify_token(token)
        user_email = payload.get("sub")
        if not user_email:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        current_user = db.query(model.User).filter(model.User.email == user_email).first()
        if not current_user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Check subscription - only Starter and Premium can access history
        subscription_info = get_user_subscription_info(current_user, db)
        plan = subscription_info.get("plan", "free")
        
        if plan not in ["starter", "premium"]:
            raise HTTPException(
                status_code=403,
                detail="Design history is only available for Starter and Premium plans. Please upgrade to access this feature."
            )
        
        # Get design history
        history_items = db.query(model.DesignHistory).filter(
            model.DesignHistory.user_id == current_user.id
        ).order_by(model.DesignHistory.created_at.desc()).limit(50).all()
        
        history_data = []
        for item in history_items:
            try:
                selections = json.loads(item.selections) if item.selections else {}
                image_urls = json.loads(item.image_urls) if item.image_urls else []
            except:
                selections = {}
                image_urls = []
            
            history_data.append({
                "id": item.id,
                "design_name": item.design_name or f"Design {item.id}",
                "prompt": item.prompt,
                "selections": selections,
                "image_urls": image_urls,
                "created_at": item.created_at.isoformat() if item.created_at else None
            })
        
        return JSONResponse({
            "status": "success",
            "history": history_data
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting design history: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to retrieve design history")

@router.delete("/history/{history_id}")
async def delete_design_history(
    history_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Delete a design from history
    """
    # Check authentication
    if "access_token" not in request.cookies:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        token = request.cookies["access_token"].replace("Bearer ", "")
        payload = tokens.verify_token(token)
        user_email = payload.get("sub")
        if not user_email:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        current_user = db.query(model.User).filter(model.User.email == user_email).first()
        if not current_user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Get and verify ownership
        design = db.query(model.DesignHistory).filter(
            model.DesignHistory.id == history_id,
            model.DesignHistory.user_id == current_user.id
        ).first()
        
        if not design:
            raise HTTPException(status_code=404, detail="Design not found")
        
        db.delete(design)
        db.commit()
        
        return JSONResponse({
            "status": "success",
            "message": "Design deleted successfully"
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting design history: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to delete design")

async def create_single_placeholder(image_path: Path, design_num: int):
    """Create a single placeholder image"""
    try:
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new('RGB', (1024, 1024), color=(240, 240, 240))
        draw = ImageDraw.Draw(img)
        
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40)
        except:
            try:
                font = ImageFont.load_default()
            except:
                font = None
        
        text = f"Design {design_num}\nAI Generation\nComing Soon"
        if font:
            draw.text((512, 512), text, fill=(100, 100, 100), font=font, anchor="mm")
        else:
            draw.text((512, 512), text, fill=(100, 100, 100))
        img.save(image_path, "JPEG")
    except ImportError:
        # PIL not available
        import shutil
        placeholder_src = Path("static/placeholder.jpg")
        if placeholder_src.exists():
            shutil.copy(placeholder_src, image_path)
        else:
            with open(image_path, 'w') as f:
                f.write(f"Placeholder Design {design_num}")
