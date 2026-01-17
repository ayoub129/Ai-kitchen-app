from typing import Dict, Any, List,Optional,Literal
from pydantic import BaseModel, Field, confloat, ValidationError
class KitchenScanRequest(BaseModel):
    length: confloat(gt=0.1, le=50) = Field(..., example=3.0, description="Length in meters (0.1-50)")
    width: confloat(gt=0.1, le=50) = Field(..., example=3.0, description="Width in meters (0.1-50)")
    height: confloat(gt=0.1, le=10) = Field(..., example=2.4, description="Height in meters (0.1-10)")
    type: str = Field(..., example="l-shape", description="Kitchen layout type")

class RealTimeScanData(BaseModel):
    type: Literal["scan_data"]  # Explicitly require type field
    depth_data: List[List[float]]
    motion_data: Dict[str, float] = Field(default_factory=dict)
    device_position: Dict[str, float] = Field(default_factory=dict)
    timestamp: float

class PlaneDetectionResult(BaseModel):
    plane_type: str  # 'floor', 'wall', 'ceiling', 'table'
    position: Dict[str, float]
    normal: Dict[str, float]
    extent: Dict[str, float]
    confidence: float
class ComponentOption(BaseModel):
    id: str
    name: str
    type: str  # 'worktop', 'tile', 'cabinet'
    preview: str
    model_path: str
    material_path: Optional[str] = None
    compatible_with: List[str]

class MaterialOption(BaseModel):
    id: str
    name: str
    type: str  # 'countertop', 'tile', 'wood'
    preview: str
    textures: Dict[str, str]

class ModelMetadata(BaseModel):
    customizable_components: List[str] = Field(
        default=["worktop", "cabinet_doors", "tiles"],
        description="List of customizable components in this model"
    )
    anchor_points: List[Dict]
    material_slots: List[str]
