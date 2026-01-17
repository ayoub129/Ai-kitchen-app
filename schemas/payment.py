from pydantic import BaseModel, Field, confloat
from typing import Literal, Optional

class PaymentVerificationData(BaseModel):
    payment_id: Optional[str] = Field(None, min_length=5, example="PAYID-MOCK123")
    subscription_id: Optional[str] = Field(None, min_length=5, example="I-BW452GLLEP1G")
    amount: confloat(gt=0) = Field(..., example=9.99)
    plan: Literal["starter", "premium", "free"] = Field(..., example="starter")

    class Config:
        schema_extra = {
            "example": {
                "subscription_id": "I-BW452GLLEP1G",
                "amount": 19.99,
                "plan": "starter"
            }
        }