
from datetime import datetime, timezone
from typing import Optional

import jwt
from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)
from pydantic import BaseModel, Field

from backend.app.db.mongo import db
from backend.app.core.config import settings


router = APIRouter(prefix="/cart", tags=["Cart"])

security = HTTPBearer()


# ==========================================
# REQUEST MODELS
# ==========================================

class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class UpdateCartRequest(BaseModel):
    quantity: int = Field(ge=1, le=20)


# ==========================================
# AUTHENTICATION
# ==========================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"]
        )

        user_id = payload.get("sub")

        if not user_id:
            raise HTTPException(
                status_code=401,
                detail="Invalid token"
            )

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Token expired"
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )

    user = db["users"].find_one(
        {"id": user_id},
        {"_id": 0}
    )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    return user


# ==========================================
# HELPER: CALCULATE CART TOTAL
# ==========================================

def calculate_total(items):
    return sum(
        item["price"] * item["quantity"]
        for item in items
    )


# ==========================================
# 1. ADD DISH TO CART
# ==========================================

@router.post("/add")
def add_to_cart(
    data: AddToCartRequest,
    user: dict = Depends(get_current_user)
):

    # Find dish
    dish = db["dishes"].find_one(
        {"id": data.dish_id},
        {"_id": 0}
    )

    if not dish:
        raise HTTPException(
            status_code=404,
            detail="Dish not found"
        )

    # Find restaurant
    restaurant = db["restaurants"].find_one(
        {"id": dish["restaurant_id"]},
        {"_id": 0}
    )

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    # Check restaurant availability
    if not restaurant.get("is_open", False):
        raise HTTPException(
            status_code=400,
            detail="Restaurant is currently closed"
        )

    # Find user's cart
    cart = db["carts"].find_one(
        {"user_id": user["id"]}
    )

    # Prevent multiple restaurants in one cart
    if cart and cart.get("items"):

        if cart.get("restaurant_id") != dish["restaurant_id"]:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Your cart contains dishes from another restaurant. "
                    "Clear your cart before adding dishes from this restaurant."
                )
            )

    # Create new cart if required
    if not cart:
        cart = {
            "user_id": user["id"],
            "restaurant_id": dish["restaurant_id"],
            "items": [],
            "created_at": datetime.now(timezone.utc)
        }

    items = cart.get("items", [])

    # Check whether dish already exists
    existing_item = next(
        (
            item for item in items
            if item["dish_id"] == data.dish_id
        ),
        None
    )

    if existing_item:
        existing_item["quantity"] += data.quantity

    else:
        items.append({
            "dish_id": dish["id"],
            "name": dish["name"],
            "price": dish["price"],
            "quantity": data.quantity,
            "veg_type": dish["veg_type"],
            "restaurant_id": dish["restaurant_id"]
        })

    cart["items"] = items
    cart["updated_at"] = datetime.now(timezone.utc)

    # Save cart
    db["carts"].update_one(
        {"user_id": user["id"]},
        {"$set": cart},
        upsert=True
    )

    return {
        "message": "Dish added to cart successfully",
        "items": items,
        "total": calculate_total(items)
    }


# ==========================================
# 2. VIEW CART
# ==========================================

@router.get("/")
def view_cart(
    user: dict = Depends(get_current_user)
):

    cart = db["carts"].find_one(
        {"user_id": user["id"]},
        {"_id": 0}
    )

    if not cart:
        return {
            "message": "Your cart is empty",
            "items": [],
            "total": 0
        }

    items = cart.get("items", [])

    return {
        "restaurant_id": cart.get("restaurant_id"),
        "items": items,
        "total": calculate_total(items)
    }


# ==========================================
# 3. UPDATE CART ITEM QUANTITY
# ==========================================

@router.put("/update/{dish_id}")
def update_cart_item(
    dish_id: str,
    data: UpdateCartRequest,
    user: dict = Depends(get_current_user)
):

    cart = db["carts"].find_one(
        {"user_id": user["id"]}
    )

    if not cart:
        raise HTTPException(
            status_code=404,
            detail="Cart not found"
        )

    items = cart.get("items", [])
    found = False

    for item in items:

        if item["dish_id"] == dish_id:
            item["quantity"] = data.quantity
            found = True
            break

    if not found:
        raise HTTPException(
            status_code=404,
            detail="Dish not found in cart"
        )

    db["carts"].update_one(
        {"user_id": user["id"]},
        {
            "$set": {
                "items": items,
                "updated_at": datetime.now(timezone.utc)
            }
        }
    )

    return {
        "message": "Cart updated successfully",
        "items": items,
        "total": calculate_total(items)
    }


# ==========================================
# 4. REMOVE DISH FROM CART
# ==========================================

@router.delete("/remove/{dish_id}")
def remove_cart_item(
    dish_id: str,
    user: dict = Depends(get_current_user)
):

    cart = db["carts"].find_one(
        {"user_id": user["id"]}
    )

    if not cart:
        raise HTTPException(
            status_code=404,
            detail="Cart not found"
        )

    old_items = cart.get("items", [])

    new_items = [
        item for item in old_items
        if item["dish_id"] != dish_id
    ]

    if len(old_items) == len(new_items):
        raise HTTPException(
            status_code=404,
            detail="Dish not found in cart"
        )

    # Delete cart if empty
    if not new_items:

        db["carts"].delete_one(
            {"user_id": user["id"]}
        )

        return {
            "message": "Cart is now empty",
            "items": [],
            "total": 0
        }

    db["carts"].update_one(
        {"user_id": user["id"]},
        {
            "$set": {
                "items": new_items,
                "updated_at": datetime.now(timezone.utc)
            }
        }
    )

    return {
        "message": "Dish removed successfully",
        "items": new_items,
        "total": calculate_total(new_items)
    }


# ==========================================
# 5. CLEAR ENTIRE CART
# ==========================================

@router.delete("/clear")
def clear_cart(
    user: dict = Depends(get_current_user)
):

    db["carts"].delete_one(
        {"user_id": user["id"]}
    )

    return {
        "message": "Cart cleared successfully"
    }
