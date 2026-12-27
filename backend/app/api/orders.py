
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from typing import Optional

import jwt
import threading
import time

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


router = APIRouter(prefix="/orders", tags=["Orders"])

security = HTTPBearer()

CONFIRMATION_EXPIRY_MINUTES = 5


# ==========================================
# REQUEST MODELS
# ==========================================

class PlaceOrderRequest(BaseModel):
    confirmation_id: str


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
# HELPER FUNCTIONS
# ==========================================

def calculate_subtotal(items):
    return sum(
        item["price"] * item["quantity"]
        for item in items
    )


def get_user_cart(user_id):
    cart = db["carts"].find_one(
        {"user_id": user_id},
        {"_id": 0}
    )

    if not cart or not cart.get("items"):
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty"
        )

    return cart


def get_restaurant(restaurant_id):
    restaurant = db["restaurants"].find_one(
        {"id": restaurant_id},
        {"_id": 0}
    )

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    if not restaurant.get("is_open", False):
        raise HTTPException(
            status_code=400,
            detail="Restaurant is currently closed"
        )

    return restaurant


# ==========================================
# 1. PREVIEW ORDER
# ==========================================

@router.post("/preview")
def preview_order(
    user: dict = Depends(get_current_user)
):

    cart = get_user_cart(user["id"])

    restaurant = get_restaurant(
        cart["restaurant_id"]
    )

    items = cart["items"]

    subtotal = calculate_subtotal(items)

    delivery_fee = 30 if subtotal < 500 else 0

    total = subtotal + delivery_fee

    if total > 2000:
        raise HTTPException(
            status_code=400,
            detail=(
                "Your order exceeds ₹2000. "
                "Please confirm your budget before proceeding."
            )
        )

    confirmation_id = str(uuid4())

    now = datetime.now(timezone.utc)

    expires_at = now + timedelta(
        minutes=CONFIRMATION_EXPIRY_MINUTES
    )

    confirmation = {
        "confirmation_id": confirmation_id,
        "user_id": user["id"],
        "cart_snapshot": cart["items"],
        "restaurant_id": restaurant["id"],
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": total,
        "created_at": now,
        "expires_at": expires_at,
        "used": False
    }

    db["order_confirmations"].insert_one(
        confirmation
    )

    return {
        "message": "Order preview generated successfully",
        "confirmation_id": confirmation_id,
        "expires_in_minutes": CONFIRMATION_EXPIRY_MINUTES,
        "restaurant": restaurant["name"],
        "items": items,
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": total,
        "delivery_address": user["address"],
        "requires_user_confirmation": True
    }


# ==========================================
# 2. PLACE ORDER
# ==========================================

@router.post("/place")
def place_order(
    data: PlaceOrderRequest,
    user: dict = Depends(get_current_user)
):

    now = datetime.now(timezone.utc)

    confirmation = db["order_confirmations"].find_one({
        "confirmation_id": data.confirmation_id,
        "user_id": user["id"],
        "used": False,
        "expires_at": {"$gt": now}
    })

    if not confirmation:
        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid, expired or already used confirmation ID. "
                "Please preview your order again."
            )
        )

    # Verify that cart has not changed after preview
    current_cart = db["carts"].find_one(
        {"user_id": user["id"]}
    )

    if not current_cart:
        raise HTTPException(
            status_code=400,
            detail="Cart not found. Please preview again."
        )

    if (
        current_cart.get("items") != confirmation["cart_snapshot"]
        or current_cart.get("restaurant_id") != confirmation["restaurant_id"]
    ):
        raise HTTPException(
            status_code=400,
            detail="Cart changed after preview. Please preview your order again."
        )

    # Check restaurant again
    get_restaurant(confirmation["restaurant_id"])

    order_id = "ORD-" + uuid4().hex[:10].upper()

    order = {
        "order_id": order_id,
        "user_id": user["id"],
        "restaurant_id": confirmation["restaurant_id"],
        "items": confirmation["cart_snapshot"],
        "subtotal": confirmation["subtotal"],
        "delivery_fee": confirmation["delivery_fee"],
        "total": confirmation["total"],
        "delivery_address": user["address"],
        "status": "PLACED",
        "status_history": [
            {
                "status": "PLACED",
                "timestamp": now
            }
        ],
        "created_at": now,
        "updated_at": now
    }

    # Atomically mark confirmation as used
    result = db["order_confirmations"].update_one(
        {
            "_id": confirmation["_id"],
            "used": False,
            "expires_at": {"$gt": now}
        },
        {
            "$set": {
                "used": True,
                "used_at": now
            }
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=400,
            detail="Confirmation already used. Preview your order again."
        )

    db["orders"].insert_one(order)

    db["carts"].delete_one(
        {"user_id": user["id"]}
    )

    return {
        "message": "Order placed successfully",
        "order_id": order_id,
        "status": "PLACED",
        "total": order["total"]
    }


# ==========================================
# 3. TRACK ORDER
# ==========================================

@router.get("/track/{order_id}")
def track_order(
    order_id: str,
    user: dict = Depends(get_current_user)
):

    order = db["orders"].find_one(
        {
            "order_id": order_id,
            "user_id": user["id"]
        },
        {"_id": 0}
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return {
        "order_id": order["order_id"],
        "status": order["status"],
        "items": order["items"],
        "total": order["total"],
        "status_history": order["status_history"]
    }


# ==========================================
# 4. CANCEL ORDER
# ==========================================

@router.post("/cancel/{order_id}")
def cancel_order(
    order_id: str,
    user: dict = Depends(get_current_user)
):

    order = db["orders"].find_one({
        "order_id": order_id,
        "user_id": user["id"]
    })

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order["status"] not in ["PLACED", "ACCEPTED"]:
        raise HTTPException(
            status_code=400,
            detail="This order can no longer be cancelled"
        )

    now = datetime.now(timezone.utc)

    result = db["orders"].update_one(
        {
            "_id": order["_id"],
            "status": {"$in": ["PLACED", "ACCEPTED"]}
        },
        {
            "$set": {
                "status": "CANCELLED",
                "updated_at": now
            },
            "$push": {
                "status_history": {
                    "status": "CANCELLED",
                    "timestamp": now
                }
            }
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=409,
            detail="Order status changed. Please try again."
        )

    return {
        "message": "Order cancelled successfully",
        "order_id": order_id,
        "status": "CANCELLED"
    }

# ==========================================
# 5. ORDER STATUS SIMULATOR
# ==========================================

ORDER_STATUSES = [
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED"
]


def simulate_order_status(order_id: str):
    """
    Simulates restaurant order processing.
    Each status changes after 15 seconds.
    """

    for status in ORDER_STATUSES:

        time.sleep(15)

        now = datetime.now(timezone.utc)

        result = db["orders"].update_one(
            {
                "order_id": order_id,
                "status": {
                    "$in": [
                        "PLACED",
                        "ACCEPTED",
                        "PREPARING",
                        "OUT_FOR_DELIVERY"
                    ]
                }
            },
            {
                "$set": {
                    "status": status,
                    "updated_at": now
                },
                "$push": {
                    "status_history": {
                        "status": status,
                        "timestamp": now
                    }
                }
            }
        )

        # Stop if the order was cancelled or changed
        if result.modified_count != 1:
            break


# ==========================================
# START SIMULATOR AFTER ORDER PLACEMENT
# ==========================================

def start_order_simulator(order_id: str):
    thread = threading.Thread(
        target=simulate_order_status,
        args=(order_id,),
        daemon=True
    )

    thread.start()
