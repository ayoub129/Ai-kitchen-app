from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Request,Depends,Response,status
from starlette.websockets import WebSocketState  # 
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates 
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, confloat, ValidationError
import logging
import uvicorn
import os
import numpy as np
from typing import Dict, Any, List
import json
from datetime import datetime
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware
import asyncio
from pydantic import ValidationError
import traceback
import logging
import os
import json
import asyncio
import traceback
from typing import Dict, Any, List
from typing import Literal
import os
from pathlib import Path
from typing import Dict, List,Optional 
import json
from database.database import engine,get_db
from models import model
from sqlalchemy.orm import Session
from auth import auth
from routers import contact_us,payment,user,assistant,account
import tokens
from datetime import datetime, timedelta
from models.model import Payment,TrialSession,User
from sqlalchemy.orm import Session
from schemas import custom

ip_tracker: Dict[str, dict] = {}

MAX_TRIAL_TIME = 60 

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
app = FastAPI()

# Add request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all requests, especially to assistant endpoint"""
    path_str = str(request.url.path)
    if "/api/assistant" in path_str:
        # Log to console
        print(f"[MIDDLEWARE] Request: {request.method} {path_str}", flush=True)
        logger.info(f"Request: {request.method} {path_str}")
        logger.info(f"Headers: {dict(request.headers)}")
        logger.info(f"Cookies: {dict(request.cookies)}")
        
        # Also log to assistant log file
        try:
            from pathlib import Path
            LOG_DIR = Path("/root/ar-dream-home/logs")
            LOG_FILE = LOG_DIR / "assistant.log"
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                from datetime import datetime
                f.write(f"[{datetime.now().isoformat()}] [MIDDLEWARE] REQUEST: {request.method} {path_str}\n")
                f.write(f"Headers: {dict(request.headers)}\n")
                f.write(f"Cookies: {dict(request.cookies)}\n")
                f.flush()
        except Exception as e:
            print(f"[MIDDLEWARE] Failed to write log: {e}", flush=True)
            logger.error(f"Failed to write request log: {e}")
    
    try:
        response = await call_next(request)
        if "/api/assistant" in path_str:
            status = response.status_code if hasattr(response, 'status_code') else 'unknown'
            print(f"[MIDDLEWARE] Response: {status} for {request.method} {path_str}", flush=True)
            logger.info(f"Response: {status} for {request.method} {path_str}")
        return response
    except Exception as e:
        if "/api/assistant" in path_str:
            error_msg = f"Exception in request handler: {e}"
            print(f"[MIDDLEWARE] {error_msg}", flush=True)
            logger.error(error_msg)
            import traceback
            tb = traceback.format_exc()
            print(f"[MIDDLEWARE] Traceback:\n{tb}", flush=True)
            logger.error(tb)
            
            # Also write to assistant log
            try:
                from pathlib import Path
                LOG_DIR = Path("/root/ar-dream-home/logs")
                LOG_FILE = LOG_DIR / "assistant.log"
                with open(LOG_FILE, "a", encoding="utf-8") as f:
                    from datetime import datetime
                    f.write(f"[{datetime.now().isoformat()}] [MIDDLEWARE] EXCEPTION: {error_msg}\n")
                    f.write(f"Traceback:\n{tb}\n")
                    f.flush()
            except:
                pass
        raise

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

model.Base.metadata.create_all(engine)

MATERIALS_BASE_PATH = "static/assets/customization/materials"
COMPONENTS_BASE_PATH = "static/assets/customization/components"

MODEL_METADATA = {
    "l-shape": {
        "path": "assets/models/l-shape-kitchen.glb",
        "base_size": {"x": 3.0, "y": 2.4, "z": 3.0},
        "preview": "/static/assets/previews/l-shape.jpg",
        "customizable_components": ["worktop", "cabinet_doors", "backsplash", "handles"],
        "material_slots": ["countertop", "wall_tiles", "floor_tiles", "cabinet_front"],
        "component_anchors": {
            "worktop": {
                "position": [0, 0.9, 0],  # Mounting position in model space
                "rotation": [0, 0, 0],
                "scale_range": [0.8, 1.2],
                "compatible_variants": ["granite", "quartz", "marble", "wood"]
            },
            "backsplash": {
                "position": [0, 1.1, 0.2],
                "rotation": [0, 0, 0],
                "height_range": [0.3, 0.6],
                "compatible_variants": ["subway", "mosaic", "stone", "glass"]
            }
        },
        "anchor_points": [
            {
                "position": [0, 0, 0], 
                "type": "corner",
                "customization_options": {
                    "cabinet_style": ["modern", "classic", "rustic"],
                    "handle_type": ["bar", "knob", "cup"]
                }
            },
            {
                "position": [3, 0, 0], 
                "type": "wall",
                "material_slots": ["wall_tiles"]
            }
        ],
        "default_materials": {
            "countertop": "granite",
            "wall_tiles": "subway_white",
            "floor_tiles": "wood_oak"
        }
    },
    "u-shape": {
        "path": "assets/models/u-shape-kitchen.glb",
        "base_size": {"x": 3.5, "y": 2.4, "z": 3.0},
        "preview": "/static/assets/previews/u-shape.jpg",
        "customizable_components": ["worktop", "island", "cabinet_doors", "appliances"],
        "material_slots": ["countertop", "flooring", "wall_paint"],
        "component_anchors": {
            "island": {
                "position": [1.75, 0, 1.5],
                "rotation": [0, 0, 0],
                "size_range": {
                    "length": [1.0, 2.5],
                    "width": [0.8, 1.5]
                },
                "compatible_variants": ["basic", "storage", "breakfast_bar"]
            },
            "appliances": {
                "positions": [
                    {"type": "oven", "position": [0.5, 0.9, 0.2]},
                    {"type": "hob", "position": [1.75, 0.9, 1.5]}
                ],
                "compatible_brands": ["Bosch", "Siemens", "Miele"]
            }
        },
        "anchor_points": [
            {
                "position": [0, 0, 0], 
                "type": "corner",
                "electrical_outlets": 2,
                "plumbing_connections": True
            }
        ],
        "default_materials": {
            "countertop": "quartz_white",
            "flooring": "tile_porcelain",
            "wall_paint": "neutral_grey"
        }
    },
    "straight-shape": {
        "path": "assets/models/straight-kitchen.glb",
        "base_size": {"x": 4.0, "y": 2.4, "z": 2.0},
        "preview": "/static/assets/previews/straight.jpg",
        "customizable_components": ["worktop", "upper_cabinets", "lighting"],
        "material_slots": ["countertop", "splashback", "flooring"],
        "component_anchors": {
            "upper_cabinets": {
                "position": [0, 1.8, 0],
                "height_range": [0.4, 0.8],
                "depth_range": [0.3, 0.6],
                "compatible_styles": ["glass_front", "solid_wood", "open_shelving"]
            },
            "lighting": {
                "positions": [
                    {"type": "spotlight", "position": [1.0, 2.2, 0.1]},
                    {"type": "pendant", "position": [3.0, 2.1, 0.1]}
                ],
                "wattage_limits": [20, 50]
            }
        },
        "anchor_points": [
            {
                "position": [0, 0, 0], 
                "type": "wall",
                "material_slots": ["splashback"],
                "max_length": 4.0
            }
        ],
        "default_materials": {
            "countertop": "laminate_wood",
            "splashback": "glass_clear",
            "flooring": "vinyl_wood"
        }
    }
}

def load_manifest():
    with open('manifest.json') as f:
        data = json.load(f)
    # Create model lookup dictionary
    model_lookup = {model['id']: model for model in data['models']}
    return data, model_lookup

MANIFEST, MODEL_LOOKUP = load_manifest()


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    # Handle bytes in body by converting to string if needed
    body = exc.body
    if isinstance(body, bytes):
        try:
            body = body.decode('utf-8')
        except:
            body = str(body)
    
    logger.error(f"Validation error on {request.url.path}: {exc.errors()}")
    return JSONResponse(
        status_code=422,
        content={"detail": exc.errors(), "body": body},
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler to catch all unhandled exceptions"""
    import traceback
    error_trace = traceback.format_exc()
    
    # Log the error
    logger.error(f"Unhandled exception on {request.method} {request.url.path}")
    logger.error(f"Error: {str(exc)}")
    logger.error(f"Full traceback:\n{error_trace}")
    
    # Also write to assistant log if it's an assistant endpoint
    if "/api/assistant" in str(request.url.path):
        try:
            from pathlib import Path
            LOG_DIR = Path("/root/ar-dream-home/logs")
            LOG_FILE = LOG_DIR / "assistant.log"
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                from datetime import datetime
                f.write(f"[{datetime.now().isoformat()}] GLOBAL EXCEPTION HANDLER\n")
                f.write(f"Path: {request.url.path}\n")
                f.write(f"Error: {str(exc)}\n")
                f.write(f"Traceback:\n{error_trace}\n")
                f.write("=" * 80 + "\n")
                f.flush()
        except Exception as log_error:
            logger.error(f"Failed to write to assistant log: {log_error}")
    
    # Return error response
    return JSONResponse(
        status_code=500,
        content={
            "detail": f"Internal server error: {str(exc)}. Check server logs for details.",
            "error_type": type(exc).__name__
        }
    )
# Active WebSocket connections
active_connections = {}

@app.get("/", response_class=HTMLResponse)
async def render_index(
    request: Request,
    db: Session = Depends(get_db)
):
    current_user = None
    is_authenticated = False
    initials = "AB"

    if "access_token" in request.cookies:
            token = request.cookies["access_token"].replace("Bearer ", "")
            payload = tokens.verify_token(token)
            user_email = payload.get("sub")
            print(user_email)
            current_user = db.query(model.User).filter(
                model.User.email == user_email
            ).first()
            
            if current_user:
                is_authenticated = True
                initials = current_user.name[:2].upper() or "AB"
    return templates.TemplateResponse("index.html", {
        "request": request,
        "models": MANIFEST['models'],
        "current_user": current_user,
        "is_authenticated": is_authenticated,
        "initials": initials
    })
    
@app.get("/scan", response_class=HTMLResponse)
async def render_scan_page(request: Request):
    """AR scanning interface - disabled"""
    raise HTTPException(status_code=404, detail="Page not found")

@app.get("/model-manifest")
async def get_model_manifest():
    """Return available models with preview images and metadata"""
    return {
        "models": {
            model['id']: {
                "preview": model['preview'],
                "display_name": " ".join(model['id'].split("-")).title(),
                "base_size": model['base_size'],
                "anchor_points": model.get('anchor_points', []),
                "customizable_components": model.get('customizable_components', [])
            }
            for model in MANIFEST['models']
        }
    }

@app.post("/process-scan")
async def process_scan(
    scan_request: custom.KitchenScanRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    client_ip = request.client.host
    now = datetime.utcnow()

    # Check for payment first (bypass trial if paid)
    payment = db.query(Payment).filter(Payment.ip_address == client_ip).first()
    if not payment:
        # Check if user has payment
        if request.cookies.get("access_token"):
            try:
                token = request.cookies["access_token"].replace("Bearer ", "")
                payload = tokens.verify_token(token)
                user_email = payload.get("sub")
                current_user = db.query(User).filter(User.email == user_email).first()
                if current_user:
                    payment = db.query(Payment).filter(Payment.user_id == current_user.id).first()
            except Exception:
                pass

    # If no payment, check free tier (3 designs per month)
    if not payment:
        trial_session = db.query(TrialSession).filter(TrialSession.ip_address == client_ip).first()
        
        # Create trial session if doesn't exist
        if not trial_session:
            trial_session = TrialSession(
                ip_address=client_ip, 
                test_count=0, 
                blocked=False,
                design_count=0,
                month_reset_date=now
            )
            db.add(trial_session)
            db.commit()
        
        # Check if we need to reset monthly count (new month)
        if trial_session.month_reset_date.month != now.month or trial_session.month_reset_date.year != now.year:
            trial_session.design_count = 0
            trial_session.month_reset_date = now
            trial_session.blocked = False
            db.commit()
        
        # Check if monthly design limit exceeded (3 designs per month for free tier)
        FREE_TIER_MONTHLY_LIMIT = 3
        if trial_session.design_count >= FREE_TIER_MONTHLY_LIMIT:
            raise HTTPException(
                status_code=403,
                detail=f"You've reached your monthly limit of {FREE_TIER_MONTHLY_LIMIT} AI designs. Please upgrade to continue or wait for next month."
            )
        
        # Increment design count for this month
        trial_session.design_count += 1
        trial_session.last_updated = now
        db.commit()

    try:
        # Validate kitchen type exists in manifest
        if scan_request.type not in MODEL_LOOKUP:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid kitchen type. Available types: {list(MODEL_LOOKUP.keys())}"
            )

        model_meta = MODEL_LOOKUP[scan_request.type]
        model_path = os.path.join("static", model_meta["path"].lstrip("/"))

        if not os.path.exists(model_path):
            logger.error(f"Model not found: {model_path}")
            raise HTTPException(status_code=404, detail="Model file not found")

        # Validate dimensions against manifest data
        base_size = model_meta["base_size"]
        try:
            scale_factors = {
                "x": scan_request.length / base_size["x"],
                "y": scan_request.height / base_size["y"],
                "z": scan_request.width / base_size["z"]
            }
            MAX_SCALE = 5.0
            scale_factors = {k: min(v, MAX_SCALE) for k, v in scale_factors.items()}
        except ZeroDivisionError:
            raise HTTPException(status_code=400, detail="Invalid model dimensions in manifest")

        return {
            "status": "success",
            "data": {
                "model_url": f"/static/{model_meta['path']}",
                "scale": scale_factors,
                "preview": model_meta["preview"],
                "alignment": {"floor": True, "wall": False},
                "metadata": {
                    "original_size": base_size,
                    "requested_size": scan_request.dict(),
                    "anchor_points": model_meta.get("anchor_points", []),
                    "customization_options": {
                        "materials": model_meta.get("material_slots", []),
                        "components": model_meta.get("customizable_components", [])
                    }
                }
            }
        }

    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error(f"Unexpected error: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail="Internal server error")



@app.websocket("/ws/scan")
async def websocket_scan(websocket: WebSocket):
    await websocket.accept()
    client_id = id(websocket)
    active_connections[client_id] = {"websocket": websocket, "alive": True}
    
    try:
        # Immediately check connection state
        if not active_connections[client_id]["alive"]:
            return

        await websocket.send_json({"status": "connected", "client_id": client_id})
        
        async def heartbeat():
            while True:
                try:
                    # Triple-check connection state
                    if not active_connections.get(client_id, {}).get("alive", False):
                        break
                        
                    if active_connections[client_id]["alive"]:
                        await websocket.send_json({"type": "heartbeat"})
                    
                    # Use wait_for instead of sleep to allow cancellation
                    await asyncio.wait_for(asyncio.sleep(10), timeout=10)
                except (asyncio.CancelledError, asyncio.TimeoutError):
                    break
                except Exception as e:
                    logger.error(f"Heartbeat failed: {str(e)}")
                    break

        heartbeat_task = asyncio.create_task(heartbeat())

        while active_connections[client_id]["alive"]:
            try:
                data = await asyncio.wait_for(websocket.receive_json(), timeout=30.0)
                
                # Immediate state check after receiving data
                if not active_connections[client_id]["alive"]:
                    break

                if data.get("type") == "scan_data":
                    try:
                        scan_data = custom.RealTimeScanData(**data)
                        planes = detect_planes(scan_data.depth_data)
                        
                        # Add connection check before sending
                        if active_connections[client_id]["alive"]:
                            await websocket.send_json({
                                "type": "processing_update",
                                "planes": [plane.dict() for plane in planes],
                                "timestamp": scan_data.timestamp
                            })
                            
                    except ValidationError as ve:
                        if active_connections[client_id]["alive"]:
                            await websocket.send_json({
                                "type": "error",
                                "message": "Invalid scan data format",
                                "errors": ve.errors()
                            })
                            # Close connection on validation errors
                            break

            except asyncio.TimeoutError:
                continue
            except json.JSONDecodeError:
                logger.error("Invalid JSON received")
                if active_connections[client_id]["alive"]:
                    await websocket.send_json({
                        "type": "error",
                        "message": "Invalid JSON format"
                    })
                break
            except WebSocketDisconnect:
                break
            except Exception as e:
                logger.error(f"Unexpected error: {traceback.format_exc()}")
                break

    except Exception as e:
        logger.error(f"WebSocket error: {traceback.format_exc()}")
    finally:
        # Ensure proper cleanup order
        active_connections[client_id]["alive"] = False
        
        # Cancel heartbeat first
        if heartbeat_task:
            try:
                heartbeat_task.cancel()
                await heartbeat_task
            except:
                pass
        
        # Close connection if still open
        try:
            if websocket.client_state != WebSocketState.DISCONNECTED:
                await websocket.close(code=1000)
        except RuntimeError:
            pass
        
        # Remove from active connections
        if client_id in active_connections:
            del active_connections[client_id]
                       
@app.get("/validate-model/{model_type}")
async def validate_model(model_type: str):
    """Validate model existence and return metadata"""
    if model_type not in MODEL_METADATA:
        raise HTTPException(status_code=404, detail="Model type not found")
    
    model_info = MODEL_METADATA[model_type]
    model_path = os.path.join("static", model_info["path"].lstrip("/"))
    
    if not os.path.exists(model_path):
        return JSONResponse(
            status_code=404,
            content={"status": "error", "message": "Model file not found"}
        )
    
    return {
        "status": "success",
        "path": model_info["path"],
        "preview": model_info["preview"],
        "base_size": model_info["base_size"],
        "anchor_points": model_info.get("anchor_points", [])
    }

@app.post("/save-room-layout/{session_id}")
async def save_room_layout(session_id: str):
    """Save the scanned room layout for a session"""
    if session_id not in active_connections:
        raise HTTPException(status_code=404, detail="Session not found")
    
    room_data = active_connections[session_id]["room_data"]
    if not room_data:
        raise HTTPException(status_code=400, detail="No room data available")
    
    # In a production system, you would save this to a database
    return {
        "status": "success",
        "session_id": session_id,
        "saved_data": room_data
    }

# Add new endpoints
@app.get("/customization-options", response_model=Dict[str, List[custom.ComponentOption]])
async def get_customization_options():
    """Return available customization options"""
    return {
        "worktops": [
            custom.ComponentOption(
                id="granite",
                name="Granite Worktop",
                type="worktop",
                preview="/static/assets/customization/worktops/granite/preview.jpg",
                model_path="/static/assets/customization/worktops/granite/model.glb",
                compatible_with=["l-shape", "u-shape"]
            ),
            # Add more worktops
        ],
        "tiles": [
            custom.MaterialOption(
                id="subway_white",
                name="White Subway Tiles",
                type="tile",
                preview="/static/assets/customization/tiles/subway_white/preview.jpg",
                textures={
                    "base": "/static/assets/customization/tiles/subway_white/base.jpg",
                    "normal": "/static/assets/customization/tiles/subway_white/normal.jpg",
                    "roughness": "/static/assets/customization/tiles/subway_white/roughness.jpg"
                }
            ),
            # Add more materials
        ]
    }

@app.get("/component/{component_type}/{variant_id}", response_model=custom.ComponentOption)
async def get_component(component_type: str, variant_id: str):
    """Get specific component data"""
    components = load_components()  # Implement loading from DB/filesystem
    component = next((c for c in components[component_type] if c.id == variant_id), None)
    
    if not component:
        raise HTTPException(status_code=404, detail="Component not found")
    
    return component

@app.get("/material/{material_type}/{variant_id}", response_model=custom.MaterialOption)
async def get_material(material_type: str, variant_id: str):
    """Get specific material data"""
    materials = load_materials()  # Implement loading from DB/filesystem
    material = next((m for m in materials[material_type] if m.id == variant_id), None)
    
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
    
    return material

def detect_planes(depth_data: List[List[float]]) -> List[custom.PlaneDetectionResult]:
    try:
        # Validate input data
        if not depth_data or not all(isinstance(row, list) for row in depth_data):
            return []

        # Convert depth data to point cloud
        points = []
        try:
            height = len(depth_data)
            width = len(depth_data[0]) if height > 0 else 0
            
            for y in range(height):
                for x in range(width):
                    z = depth_data[y][x]
                    if z > 0:  # Valid depth
                        points.append([x, y, z])
        except IndexError:
            logger.error("Invalid depth data structure")
            return []

        if len(points) < 100:
            return []
        # Convert to numpy array
        point_cloud = np.array(points)
        
        # Simple plane detection (in production, use ARCore/ARKit data or more sophisticated algorithms)
        planes = []
        
        # Detect floor (assuming lowest points form the floor)
        min_z = np.min(point_cloud[:, 2])
        floor_points = point_cloud[point_cloud[:, 2] < min_z + 0.1]  # 10cm threshold
        
        if len(floor_points) > 50:
            floor_center = np.mean(floor_points, axis=0)
            floor_normal = np.array([0, 0, 1])  # Assuming floor is horizontal
            floor_extent = np.ptp(floor_points[:, :2], axis=0)  # Peak-to-peak in x and y
            
            planes.append(custom.PlaneDetectionResult(
                plane_type="floor",
                position={"x": float(floor_center[0]), "y": float(floor_center[1]), "z": float(floor_center[2])},
                normal={"x": float(floor_normal[0]), "y": float(floor_normal[1]), "z": float(floor_normal[2])},
                extent={"width": float(floor_extent[0]), "height": float(floor_extent[1])},
                confidence=0.9
            ))
        
        # Detect walls (vertical planes)
        # This is a simplified version - real implementation would use proper plane fitting
        wall_candidates = point_cloud[point_cloud[:, 2] > min_z + 0.2]  # Above floor
        
        if len(wall_candidates) > 100:
            # Find dominant vertical planes
            x_extent = np.ptp(wall_candidates[:, 0])
            y_extent = np.ptp(wall_candidates[:, 1])
            
            if x_extent > y_extent:
                # Likely wall along y-axis
                planes.append(custom.PlaneDetectionResult(
                    plane_type="wall",
                    position={"x": float(np.mean(wall_candidates[:, 0])), "y": 0, "z": float(np.mean(wall_candidates[:, 2]))},
                    normal={"x": 1, "y": 0, "z": 0},
                    extent={"width": float(y_extent), "height": float(np.ptp(wall_candidates[:, 2]))},
                    confidence=0.7
                ))
            else:
                # Likely wall along x-axis
                planes.append(custom.PlaneDetectionResult(
                    plane_type="wall",
                    position={"x": 0, "y": float(np.mean(wall_candidates[:, 1])), "z": float(np.mean(wall_candidates[:, 2]))},
                    normal={"x": 0, "y": 1, "z": 0},
                    extent={"width": float(x_extent), "height": float(np.ptp(wall_candidates[:, 2]))},
                    confidence=0.7
                ))
        
        return planes
    except Exception as e:
        logger.error(f"Plane detection failed: {traceback.format_exc()}")
        return []

def calculate_optimal_placement(planes: List[custom.PlaneDetectionResult]) -> Dict[str, Any]:
    """Calculate optimal kitchen placement based on detected planes"""
    floor = next((p for p in planes if p.plane_type == "floor"), None)
    walls = [p for p in planes if p.plane_type == "wall"]
    
    if not floor:
        return None
        
    placement = {
        "position": {
            "x": floor.position["x"],
            "y": floor.position["y"],
            "z": floor.position["z"]
        },
        "rotation": {"x": 0, "y": 0, "z": 0},
        "alignment": "floor"
    }
    
    if walls:
        # Find the largest wall to align with
        largest_wall = max(walls, key=lambda w: w.extent["width"] * w.extent["height"])
        
        # Position kitchen 0.5m from the wall
        wall_normal = np.array([largest_wall.normal["x"], largest_wall.normal["y"], largest_wall.normal["z"]])
        wall_position = np.array([largest_wall.position["x"], largest_wall.position["y"], largest_wall.position["z"]])
        
        # Calculate position offset from wall
        offset_distance = 0.5  # meters
        placement_position = wall_position + wall_normal * offset_distance
        
        placement["position"] = {
            "x": float(placement_position[0]),
            "y": float(placement_position[1]),
            "z": float(placement_position[2])
        }
        
        # Calculate rotation to face away from wall
        if wall_normal[0] != 0:  # Wall facing x-direction
            placement["rotation"]["y"] = -np.pi/2 if wall_normal[0] > 0 else np.pi/2
        elif wall_normal[1] != 0:  # Wall facing y-direction
            placement["rotation"]["x"] = np.pi/2 if wall_normal[1] > 0 else -np.pi/2
        
        placement["alignment"] = "wall"
    
    return placement

def load_materials() -> Dict[str, List[custom.MaterialOption]]:
    """Load material definitions from filesystem"""
    materials = {}
    
    for material_type in os.listdir(MATERIALS_BASE_PATH):
        type_path = os.path.join(MATERIALS_BASE_PATH, material_type)
        if not os.path.isdir(type_path):
            continue
            
        materials[material_type] = []
        for variant in os.listdir(type_path):
            variant_path = os.path.join(type_path, variant)
            manifest_path = os.path.join(variant_path, "manifest.json")
            
            if not os.path.exists(manifest_path):
                logger.warning(f"Missing manifest for {material_type}/{variant}")
                continue
                
            try:
                with open(manifest_path) as f:
                    manifest = json.load(f)
                    
                # Validate texture files exist
                required_textures = ["base", "normal", "roughness"]
                for tex in required_textures:
                    if not os.path.exists(os.path.join(variant_path, manifest["textures"][tex])):
                        raise FileNotFoundError(f"Missing {tex} texture")
                        
                materials[material_type].append(custom.MaterialOption(
                    id=variant,
                    name=manifest.get("name", variant),
                    type=material_type,
                    preview=f"/static/assets/customization/materials/{material_type}/{variant}/{manifest['preview']}",
                    textures={
                        tex_type: f"/static/assets/customization/materials/{material_type}/{variant}/{tex_path}"
                        for tex_type, tex_path in manifest["textures"].items()
                    }
                ))
            except Exception as e:
                logger.error(f"Failed loading {variant_path}: {str(e)}")
    
    return materials

def load_components() -> Dict[str, List[custom.ComponentOption]]:
    """Load component definitions from filesystem"""
    components = {}
    
    for component_type in os.listdir(COMPONENTS_BASE_PATH):
        type_path = os.path.join(COMPONENTS_BASE_PATH, component_type)
        if not os.path.isdir(type_path):
            continue
            
        components[component_type] = []
        for variant in os.listdir(type_path):
            variant_path = os.path.join(type_path, variant)
            manifest_path = os.path.join(variant_path, "manifest.json")
            model_path = os.path.join(variant_path, "model.glb")
            
            if not os.path.exists(manifest_path):
                logger.warning(f"Missing manifest for {component_type}/{variant}")
                continue
            if not os.path.exists(model_path):
                logger.warning(f"Missing model for {component_type}/{variant}")
                continue
                
            try:
                with open(manifest_path) as f:
                    manifest = json.load(f)
                    
                components[component_type].append(custom.ComponentOption(
                    id=variant,
                    name=manifest.get("name", variant),
                    type=component_type,
                    preview=f"/static/assets/customization/components/{component_type}/{variant}/{manifest['preview']}",
                    model_path=f"/static/assets/customization/components/{component_type}/{variant}/model.glb",
                    material_path=manifest.get("material"),
                    compatible_with=manifest.get("compatible_with", [])
                ))
            except Exception as e:
                logger.error(f"Failed loading {variant_path}: {str(e)}")
    
    return components

# Add WebSocket message handlers
async def websocket_scan(websocket: WebSocket):
    await websocket.accept()
    client_id = id(websocket)
    # Add customization state tracking
    active_connections[client_id]["customization"] = {
        "selected_components": {},
        "active_materials": {}
    }

    while active_connections[client_id]["alive"]:
        data = await asyncio.wait_for(websocket.receive_json(), timeout=30.0)
        
        if data.get("type") == "customization_update":
            # Handle real-time customization updates
            await handle_customization_update(
                websocket,
                client_id,
                data["component_type"],
                data["variant_id"]
            )

async def handle_customization_update(websocket, client_id, component_type, variant_id):
    try:
        # Validate component compatibility
        current_model = active_connections[client_id].get("current_model")
        if current_model and component_type not in MODEL_METADATA[current_model]["customizable_components"]:
            await websocket.send_json({
                "type": "error",
                "message": f"{component_type} not customizable in this model"
            })
            return

        # Get component data
        component = await get_component(component_type, variant_id)
        
        # Update client state
        active_connections[client_id]["customization"]["selected_components"][component_type] = component
        
        # Send confirmation
        await websocket.send_json({
            "type": "customization_applied",
            "component_type": component_type,
            "variant_id": variant_id,
            "model_url": component.model_path,
            "material_data": component.material_path
        })

    except Exception as e:
        logger.error(f"Customization error: {str(e)}")
        await websocket.send_json({
            "type": "error",
            "message": f"Failed to apply customization: {str(e)}"
        })

# Add material application endpoint
@app.post("/apply-material/{session_id}")
async def apply_material(session_id: str, material_data: Dict):
    """Store material choices for a session"""
    if session_id not in active_connections:
        raise HTTPException(status_code=404, detail="Session not found")
    
    active_connections[session_id]["customization"]["active_materials"].update(material_data)
    
    return {"status": "success", "applied_materials": material_data}

# Add physics validation endpoint
@app.post("/validate-customization/{session_id}")
async def validate_customization(session_id: str, customization: Dict):
    """Validate physical constraints of customization"""
    # Implement collision detection, measurement validation
    # This would integrate with your physics engine
    return {
        "valid": True,
        "constraints": {
            "max_length": 3.5,
            "supported_materials": ["granite", "quartz"]
        }
    }
@app.get("/contact-us")
async def contactus(request:Request,db:Session = Depends(get_db)):
    current_user = None
    is_authenticated = False
    initials = "AB"

    if "access_token" in request.cookies:
            token = request.cookies["access_token"].replace("Bearer ", "")
            payload = tokens.verify_token(token)
            user_email = payload.get("sub")
            print(user_email)
            current_user = db.query(model.User).filter(
                model.User.email == user_email
            ).first()
            
            if current_user:
                is_authenticated = True
                initials = current_user.name[:2].upper() or "AB"

    return templates.TemplateResponse("contact-us.html",{
        "request": request,
          "current_user": current_user,
        "is_authenticated": is_authenticated,
        "initials": initials,
        "title": "Contact Us",
    })


@app.get("/login")
@app.get("/sign-in")
async def signin(request: Request, db: Session = Depends(get_db)):
    current_user = None
    is_authenticated = False
    initials = "AB"

    # Check if the access token exists in cookies
    if "access_token" in request.cookies:
        token = request.cookies["access_token"].replace("Bearer ", "")
        try:
            payload = tokens.verify_token(token)
            user_email = payload.get("sub")
            current_user = db.query(model.User).filter(model.User.email == user_email).first()
            
            if current_user:
                is_authenticated = True
                initials = (current_user.name[:2].upper() if current_user.name else "AB")
        except Exception as e:
            print(f"Token verification error: {str(e)}")

    if is_authenticated:
        return RedirectResponse(url="/assistant", status_code=302)

    return templates.TemplateResponse("signin.html", {
        "request": request,
        "current_user": current_user,
        "is_authenticated": is_authenticated,
        "initials": initials,
        "title": "Sign In",
    })

@app.get("/register")
@app.get("/sign-up")
async def signup(request: Request, db: Session = Depends(get_db)):
    current_user = None
    is_authenticated = False
    initials = "AB"

    if "access_token" in request.cookies:
        token = request.cookies["access_token"].replace("Bearer ", "")
        try:
            payload = tokens.verify_token(token)
            user_email = payload.get("sub")
            current_user = db.query(model.User).filter(model.User.email == user_email).first()
            
            if current_user:
                is_authenticated = True
                initials = (current_user.name[:2].upper() if current_user.name else "AB")
        except Exception as e:
            print(f"Token verification error: {str(e)}")

    if is_authenticated:
        return RedirectResponse(url="/assistant", status_code=302)

    return templates.TemplateResponse("signup.html", {
        "request": request,
        "current_user": current_user,
        "is_authenticated": is_authenticated,
        "initials": initials,
           "title": "Sign Up",
    })

@app.get("/pricing")
async def pricing_page(request: Request):
    """Pricing page - shows all available plans"""
    return templates.TemplateResponse("pricing.html", {
        "request": request,
        "title": "Pricing"
    })

@app.get("/assistant")
async def assistant_page(request: Request, db: Session = Depends(get_db)):
    current_user = None
    is_authenticated = False
    initials = "AB"

    if "access_token" in request.cookies:
        token_cookie = request.cookies["access_token"]
        # Remove "Bearer " prefix if present
        token = token_cookie.replace("Bearer ", "").strip()
        try:
            payload = tokens.verify_token(token)
            user_email = payload.get("sub")
            if user_email:
                current_user = db.query(model.User).filter(model.User.email == user_email).first()
                
                if current_user:
                    is_authenticated = True
                    initials = (current_user.name[:2].upper() if current_user.name else "AB")
        except Exception as e:
            print(f"Token verification error: {str(e)}")
            # Clear invalid token
            pass

    # Allow free users (no authentication required for free plan)
    # Access control is handled in the assistant endpoint itself
    
    return templates.TemplateResponse("assistant.html", {
        "request": request,
        "current_user": current_user,
        "is_authenticated": is_authenticated,
        "initials": initials,
        "title": "AI Assistant"
    })

@app.get("/terms")
async def terms_and_conditions(
    request: Request,
    db: Session = Depends(get_db)
):
    context = {
        "request": request,
        "current_user": None,
        "is_authenticated": False,
        "initials": "AB",
        "title": "Terms & Conditions",
        "last_updated": datetime.utcnow().strftime("%B %d, %Y")
    }

    try:
        if "access_token" in request.cookies:
            token = request.cookies["access_token"].replace("Bearer ", "")
            payload = tokens.verify_token(token)
            
            if (user_email := payload.get("sub")):
                current_user = db.query(model.User).filter(
                    model.User.email == user_email
                ).first()
                
                if current_user:
                    context.update({
                        "current_user": current_user,
                        "is_authenticated": True,
                        "initials": (current_user.name[:2] or "AB").upper()
                    })

    except Exception as e:
        logger.error(f"Terms page error: {str(e)}")

    return templates.TemplateResponse("terms.html", context)
app.include_router(auth.router)
app.include_router(user.router)
app.include_router(contact_us.router)
app.include_router(payment.router)
app.include_router(assistant.router)
app.include_router(account.router)

# Add root-level subscribe route for easier access (redirects to /account/subscribe)
@app.get("/subscribe")
async def subscribe_redirect(request: Request, db: Session = Depends(get_db)):
    """Redirect /subscribe to /account/subscribe for backward compatibility
    SECURITY: Ignore amount parameter - price always comes from backend"""
    from fastapi.responses import RedirectResponse
    plan = request.query_params.get("plan", "")
    # Ignore amount parameter for security - price always comes from backend
    if plan:
        return RedirectResponse(url=f"/account/subscribe?plan={plan}", status_code=302)
    else:
        return RedirectResponse(url="/account/subscribe", status_code=302)

# Add root-level logout route for easier access
@app.get("/logout")
async def logout_redirect(request: Request):
    """Redirect /logout to /auth/logout for backward compatibility"""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/auth/logout", status_code=302)