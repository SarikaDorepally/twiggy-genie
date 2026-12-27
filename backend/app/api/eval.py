
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

import jwt
from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.app.core.config import settings
from backend.app.db.mongo import db

router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


class EvalTokenRequest(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: float = 500


@router.post("/token")
def create_eval_token(data: EvalTokenRequest):
    user_id = f"eval_{uuid4().hex}"

    user = {
        "id": user_id,
        "name": "Twiggy Evaluation User",
        "email": f"{user_id}@eval.local",
        "city": data.city,
        "address": "",
        "diet": data.diet,
        "allergens": [
            allergen.strip().lower()
            for allergen in data.allergens
            if allergen.strip()
        ],
        "budget": data.budget,
        "is_eval_user": True,
        "created_at": datetime.now(timezone.utc)
    }

    db["users"].insert_one(user)

    payload = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(hours=24)
    }

    token = jwt.encode(
        payload,
        settings.jwt_secret,
        algorithm="HS256"
    )

    return {
        "token": token,
        "user_id": user_id,
        "profile": {
            "diet": user["diet"],
            "allergens": user["allergens"],
            "city": user["city"],
            "budget": user["budget"]
        }
    }
