
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import bcrypt
import jwt

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Literal

from backend.app.db.mongo import db
from backend.app.core.config import settings


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# Request model for registration
class SignupRequest(BaseModel):
    name: str = Field(min_length=2)
    email: str
    password: str = Field(min_length=8)

    city: str
    address: str

    diet: Literal["veg", "nonveg", "jain", "eggetarian"] = "veg"
    allergens: list[str] = []
    budget: float = Field(default=500, gt=0)


# Request model for login
class LoginRequest(BaseModel):
    email: str
    password: str


def create_access_token(user_id: str):
    payload = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(days=7)
    }

    return jwt.encode(
        payload,
        settings.jwt_secret,
        algorithm="HS256"
    )


# USER SIGNUP
@router.post("/signup")
def signup(data: SignupRequest):

    existing_user = db["users"].find_one(
        {"email": data.email.lower()}
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    hashed_password = bcrypt.hashpw(
        data.password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    user_id = str(uuid4())

    user = {
        "id": user_id,
        "name": data.name,
        "email": data.email.lower(),
        "password_hash": hashed_password,
        "city": data.city,
        "address": data.address,
        "diet": data.diet,
        "allergens": data.allergens,
        "budget": data.budget,
        "created_at": datetime.now(timezone.utc)
    }

    db["users"].insert_one(user)

    token = create_access_token(user_id)

    return {
        "message": "Signup successful",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user_id,
            "name": data.name,
            "email": data.email.lower(),
            "city": data.city,
            "diet": data.diet
        }
    }


# USER LOGIN
@router.post("/login")
def login(data: LoginRequest):

    user = db["users"].find_one(
        {"email": data.email.lower()}
    )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    password_valid = bcrypt.checkpw(
        data.password.encode("utf-8"),
        user["password_hash"].encode("utf-8")
    )

    if not password_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_access_token(user["id"])

    return {
        "message": "Login successful",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "city": user["city"],
            "diet": user["diet"]
        }
    }
