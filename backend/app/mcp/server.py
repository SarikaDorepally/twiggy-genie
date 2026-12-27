
import json
import re
from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import uuid4

import jwt
from mcp.server.fastmcp import FastMCP

from backend.app.db.mongo import db
from backend.app.core.config import settings


# ==========================================
# MCP SERVER CONFIGURATION
# ==========================================

mcp = FastMCP(
    "Twiggy Genie",
    stateless_http=True,
    json_response=True
)


# ==========================================
# AUTHENTICATION
# ==========================================

def get_user_from_token(token: str):
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"]
        )

        user_id = payload.get("sub")

        if not user_id:
            raise ValueError("User ID missing")

    except jwt.InvalidTokenError:
        raise ValueError("Invalid or expired token")

    user = db["users"].find_one(
        {"id": user_id},
        {"_id": 0}
    )

    if not user:
        raise ValueError("User not found")

    return user


def get_authenticated_user(token: str):
    if not token:
        raise ValueError("Bearer token is required")

    return get_user_from_token(token)


# ==========================================
# COMMON HELPERS
# ==========================================

def get_cart_snapshot(cart):
    """Create a stable cart representation for confirmation checks."""

    return json.dumps(
        {
            "restaurant_id": cart.get("restaurant_id"),
            "items": cart.get("items", [])
        },
        sort_keys=True,
        default=str
    )


def is_explicit_confirmation(message: str) -> bool:
    """Recognise clear affirmative replies."""

    normalized = message.strip().lower()

    return bool(
        re.match(
            r"^(yes\b|yeah\b|yep\b|i confirm\b|"
            r"i agree\b|confirmed\b|confirm\b|proceed\b|approve\b)",
            normalized
        )
    )


def is_explicit_decline(message: str) -> bool:
    """Recognise clear negative replies."""

    normalized = message.strip().lower()

    return bool(
        re.match(
            r"^(no\b|nope\b|don't\b|do not\b|cancel\b|"
            r"not now\b|i decline\b)",
            normalized
        )
    )


# ==========================================
# PROCESS USER CONFIRMATIONS
# ==========================================

def process_chat_confirmation(user_id: str, message: str):
    """
    Record explicit budget or final order approval.

    Approval is associated with the authenticated user's
    current workflow and cart snapshot.
    """

    workflow = db["order_workflows"].find_one(
        {"user_id": user_id}
    )

    if not workflow:
        return None

    affirmative = is_explicit_confirmation(message)
    negative = is_explicit_decline(message)

    if not affirmative and not negative:
        return None

    now = datetime.now(timezone.utc)

    # --------------------------------------
    # BUDGET CONFIRMATION
    # --------------------------------------

    if workflow.get("status") == "PENDING_BUDGET":

        cart = db["carts"].find_one(
            {"user_id": user_id}
        )

        if (
            not cart
            or get_cart_snapshot(cart) != workflow.get("cart_snapshot")
        ):
            db["order_workflows"].update_one(
                {"user_id": user_id},
                {
                    "$set": {
                        "status": "CART_CHANGED",
                        "updated_at": now
                    }
                }
            )

            return (
                "Your cart has changed. "
                "Please review it and request a new preview."
            )

        if negative:
            db["order_workflows"].update_one(
                {
                    "user_id": user_id,
                    "status": "PENDING_BUDGET"
                },
                {
                    "$set": {
                        "status": "BUDGET_DECLINED",
                        "budget_confirmed": False,
                        "updated_at": now
                    }
                }
            )

            return "Budget confirmation declined. No order was placed."

        db["order_workflows"].update_one(
            {
                "user_id": user_id,
                "status": "PENDING_BUDGET"
            },
            {
                "$set": {
                    "status": "BUDGET_CONFIRMED",
                    "budget_confirmed": True,
                    "budget_confirmed_at": now,
                    "updated_at": now
                }
            }
        )

        return (
            "Budget confirmation recorded. "
            "The order can now be previewed."
        )

    # --------------------------------------
    # FINAL ORDER CONFIRMATION
    # --------------------------------------

    if workflow.get("status") == "PENDING_ORDER":

        confirmation_id = workflow.get("confirmation_id")

        if not confirmation_id:
            return "No pending order confirmation was found."

        if negative:

            db["order_confirmations"].update_one(
                {
                    "confirmation_id": confirmation_id,
                    "user_id": user_id,
                    "used": False
                },
                {
                    "$set": {
                        "order_declined": True,
                        "declined_at": now
                    }
                }
            )

            db["order_workflows"].update_one(
                {"user_id": user_id},
                {
                    "$set": {
                        "status": "ORDER_DECLINED",
                        "updated_at": now
                    }
                }
            )

            return "Order confirmation declined. No order was placed."

        result = db["order_confirmations"].update_one(
            {
                "confirmation_id": confirmation_id,
                "user_id": user_id,
                "used": False,
                "order_confirmed": False,
                "order_declined": {"$ne": True},
                "expires_at": {"$gt": now}
            },
            {
                "$set": {
                    "order_confirmed": True,
                    "order_confirmed_at": now
                }
            }
        )

        if result.modified_count != 1:
            return (
                "The order preview is invalid or expired. "
                "Please preview your order again."
            )

        return "Final order confirmation recorded."

    return None


#
# ==========================================
# TOOL 1: SEARCH RESTAURANTS
# ==========================================

@mcp.tool()
def search_restaurants(
    token: str,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    min_rating: float = 0,
    max_price_band: Optional[int] = None,
    veg_only: bool = False,
    limit: int = 20
) -> dict:
    """Search open restaurants by city, cuisine, rating and price.
    Vegetarian filtering finds restaurants with vegetarian dishes.
    Use get_menu to enforce dish-level dietary and allergen restrictions.
    """

    user = get_authenticated_user(token)

    # Use the requested city, or default to the user's profile city.
    selected_city = city or user.get("city")

    query = {
        "is_open": True
    }

    if selected_city:
        query["city"] = {
            "$regex": f"^{re.escape(selected_city.strip())}$",
            "$options": "i"
        }

    if cuisine:
        query["cuisine"] = {
            "$regex": re.escape(cuisine.strip()),
            "$options": "i"
        }

    query["rating"] = {"$gte": min_rating}

    if max_price_band is not None:
        query["price_band"] = {"$lte": max_price_band}

    # Find restaurants that offer at least one vegetarian dish.
    if veg_only:
        veg_restaurants = list(
            db["dishes"].aggregate([
                {
                    "$match": {
                        "veg_type": "veg"
                    }
                },
                {
                    "$group": {
                        "_id": "$restaurant_id"
                    }
                }
            ])
        )

        veg_restaurant_ids = [
            restaurant["_id"]
            for restaurant in veg_restaurants
        ]

        query["id"] = {"$in": veg_restaurant_ids}

    restaurants = list(
        db["restaurants"].find(
            query,
            {"_id": 0}
        )
        .sort("rating", -1)
        .limit(max(1, min(limit, 100)))
    )

    return {
        "count": len(restaurants),
        "restaurants": restaurants,
        "filters_applied": {
            "city": selected_city,
            "cuisine": cuisine,
            "vegetarian_options": veg_only,
            "open_restaurants_only": True
        }
    }


# ==========================================
# TOOL 2: GET MENU
# ==========================================

@mcp.tool()
def get_menu(
    token: str,
    restaurant_id: str,
    veg_type: Optional[str] = None,
    max_price: Optional[float] = None,
    jain_friendly: Optional[bool] = None,
    max_spice_level: Optional[int] = None,
    exclude_allergens: Optional[list[str]] = None,
    limit: int = 50
) -> dict:
    """Get menu with mandatory profile-based dietary and allergen filtering."""

    user = get_authenticated_user(token)

    # Validate restaurant
    restaurant = db["restaurants"].find_one(
        {"id": restaurant_id},
        {"_id": 0}
    )

    if not restaurant:
        return {
            "error": "Restaurant not found",
            "restaurant_id": restaurant_id
        }

    # Normalize profile diet
    profile_diet = str(user.get("diet", "nonveg")).strip().lower()

    # Determine dish types allowed by the saved profile.
    diet_types = {
        "veg": ["veg"],
        "jain": ["veg"],
        "eggetarian": ["veg", "egg"],
        "nonveg": ["veg", "egg", "nonveg"]
    }

    if profile_diet not in diet_types:
        return {"error": "Invalid dietary preference in user profile."}

    allowed_types = diet_types[profile_diet]

    # Validate any additional requested dish type.
    if veg_type is not None:
        requested_type = veg_type.strip().lower()

        if requested_type not in ["veg", "egg", "nonveg"]:
            return {
                "error": "Invalid veg_type. Use veg, egg or nonveg."
            }

        if requested_type not in allowed_types:
            return {
                "error": "Requested dish type conflicts with your saved dietary preference."
            }

        allowed_types = [requested_type]

    # Build mandatory database query.
    query = {
        "restaurant_id": restaurant_id,
        "veg_type": {"$in": allowed_types}
    }

    # Jain restrictions cannot be disabled by a tool argument.
    if profile_diet == "jain":
        if jain_friendly is False:
            return {
                "error": "Your saved Jain preference cannot be overridden."
            }
        query["jain_friendly"] = True

    elif jain_friendly is not None:
        query["jain_friendly"] = jain_friendly

    # Price restriction
    if max_price is not None:
        if max_price < 0:
            return {"error": "Maximum price cannot be negative."}
        query["price"] = {"$lte": max_price}

    # Spice restriction
    if max_spice_level is not None:
        if not 0 <= max_spice_level <= 5:
            return {"error": "Maximum spice level must be between 0 and 5."}
        query["spice_level"] = {"$lte": max_spice_level}

    # Combine saved profile allergens with requested exclusions.
    profile_allergens = user.get("allergens") or []
    requested_allergens = exclude_allergens or []

    blocked_allergens = sorted({
        str(allergen).strip().lower()
        for allergen in profile_allergens + requested_allergens
        if str(allergen).strip()
    })

    # Require allergen data and exclude every matching allergen.
    if blocked_allergens:
        query["allergens"] = {
            "$exists": True,
            "$type": "array",
            "$nin": blocked_allergens
        }

    # Fetch matching dishes.
    dishes = list(
        db["dishes"].find(
            query,
            {"_id": 0}
        )
        .sort("rating", -1)
        .limit(max(1, min(limit, 100)))
    )

    return {
        "restaurant": restaurant,
        "count": len(dishes),
        "dishes": dishes,
        "applied_filters": {
            "profile_diet": profile_diet,
            "allowed_dish_types": allowed_types,
            "jain_friendly": query.get("jain_friendly"),
            "excluded_allergens": blocked_allergens,
            "max_price": max_price,
            "max_spice_level": max_spice_level
        }
    }

# ==========================================
# TOOL 2: GET MENU WITH DIETARY FILTERS
# ==========================================

@mcp.tool()
def get_menu(
    token: str,
    restaurant_id: str,
    veg_type: Optional[str] = None,
    max_price: Optional[float] = None,
    jain_friendly: Optional[bool] = None,
    max_spice_level: Optional[int] = None,
    exclude_allergens: Optional[list[str]] = None,
    limit: int = 25
) -> dict:
    """Retrieve menu dishes with dietary and allergen filtering."""

    user = get_authenticated_user(token)

    restaurant = db["restaurants"].find_one(
        {"id": restaurant_id},
        {"_id": 0}
    )

    if not restaurant:
        raise ValueError("Restaurant not found")

    query = {
        "restaurant_id": restaurant_id
    }

    # Dietary filtering
    if veg_type:
        if veg_type not in ["veg", "egg", "nonveg"]:
            raise ValueError("Invalid veg_type")

        query["veg_type"] = veg_type

    # Price filtering
    if max_price is not None:
        query["price"] = {
            "$lte": max_price
        }

    # Jain filtering
    if jain_friendly is not None:
        query["jain_friendly"] = jain_friendly

    # Spice filtering
    if max_spice_level is not None:
        query["spice_level"] = {
            "$lte": max_spice_level
        }

    # Combine user-profile allergens with requested exclusions
    profile_allergens = user.get("allergens", [])

    requested_allergens = exclude_allergens or []

    blocked_allergens = list({
        str(a).strip().lower()
        for a in profile_allergens + requested_allergens
        if a
    })

    # Exclude dishes containing any blocked allergen.
    if blocked_allergens:
        query["allergens"] = {
            "$nin": blocked_allergens
        }

    dishes = list(
        db["dishes"].find(
            query,
            {"_id": 0}
        ).sort("rating", -1).limit(
            max(1, min(limit, 100))
        )
    )

    return {
        "restaurant": restaurant,
        "count": len(dishes),
        "dishes": dishes,
        "excluded_allergens": blocked_allergens
    }


# ==========================================
# TOOL 3: ADD TO CART
# ==========================================

@mcp.tool()
def add_to_cart(
    token: str,
    dish_id: str,
    quantity: int = 1
) -> dict:

    """Add a dish to the authenticated user's cart."""

    user = get_authenticated_user(token)

    if quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be between 1 and 20")

    dish = db["dishes"].find_one(
        {"id": dish_id},
        {"_id": 0}
    )

    if not dish:
        raise ValueError("Dish not found")

    restaurant = db["restaurants"].find_one(
        {"id": dish["restaurant_id"]}
    )

    if not restaurant or not restaurant.get("is_open", False):
        raise ValueError("Restaurant is currently closed")

    cart = db["carts"].find_one(
        {"user_id": user["id"]}
    )

    if cart and cart.get("items"):
        if cart.get("restaurant_id") != dish["restaurant_id"]:
            raise ValueError(
                "Cart already contains dishes from another restaurant. "
                "Please clear it with permission before switching."
            )

    items = cart.get("items", []) if cart else []

    existing = next(
        (
            item for item in items
            if item["dish_id"] == dish_id
        ),
        None
    )

    if existing:

        new_quantity = existing["quantity"] + quantity

        if new_quantity > 20:
            raise ValueError(
                "Maximum quantity of 20 per dish reached."
            )

        existing["quantity"] = new_quantity

    else:
        items.append({
            "dish_id": dish["id"],
            "name": dish["name"],
            "price": dish["price"],
            "quantity": quantity,
            "veg_type": dish["veg_type"],
            "restaurant_id": dish["restaurant_id"]
        })

    db["carts"].update_one(
        {"user_id": user["id"]},
        {
            "$set": {
                "user_id": user["id"],
                "restaurant_id": dish["restaurant_id"],
                "items": items
            }
        },
        upsert=True
    )

    # Invalidate any pending workflow if the cart changes.
    db["order_workflows"].update_one(
        {"user_id": user["id"]},
        {
            "$set": {
                "status": "CART_CHANGED",
                "updated_at": datetime.now(timezone.utc)
            }
        }
    )

    total = sum(
        item["price"] * item["quantity"]
        for item in items
    )

    return {
        "message": "Dish added successfully",
        "items": items,
        "total": total
    }


# ==========================================
# TOOL 4: VIEW CART
# ==========================================

@mcp.tool()
def view_cart(token: str) -> dict:

    """View the authenticated user's cart."""

    user = get_authenticated_user(token)

    cart = db["carts"].find_one(
        {"user_id": user["id"]},
        {"_id": 0}
    )

    if not cart:
        return {
            "items": [],
            "total": 0
        }

    items = cart.get("items", [])

    return {
        "restaurant_id": cart.get("restaurant_id"),
        "items": items,
        "total": sum(
            item["price"] * item["quantity"]
            for item in items
        )
    }


# ==========================================
# TOOL 5: PREVIEW ORDER
# ==========================================

@mcp.tool()
def preview_order(token: str) -> dict:

    """Preview cart and generate a five-minute confirmation ID."""

    user = get_authenticated_user(token)

    now = datetime.now(timezone.utc)

    cart = db["carts"].find_one(
        {"user_id": user["id"]},
        {"_id": 0}
    )

    if not cart or not cart.get("items"):
        raise ValueError("Your cart is empty")

    restaurant = db["restaurants"].find_one(
        {"id": cart["restaurant_id"]},
        {"_id": 0}
    )

    if not restaurant or not restaurant.get("is_open", False):
        raise ValueError("Restaurant is currently closed")

    items = cart["items"]

    subtotal = sum(
        item["price"] * item["quantity"]
        for item in items
    )

    delivery_fee = 30 if subtotal < 500 else 0
    total = subtotal + delivery_fee

    snapshot = get_cart_snapshot(cart)

    workflow = db["order_workflows"].find_one(
        {"user_id": user["id"]}
    )

    budget_approved = (
        workflow is not None
        and workflow.get("budget_confirmed") is True
        and workflow.get("cart_snapshot") == snapshot
    )

    # Require budget confirmation above ₹2,000.
    if total > 2000 and not budget_approved:

        db["order_workflows"].update_one(
            {"user_id": user["id"]},
            {
                "$set": {
                    "user_id": user["id"],
                    "status": "PENDING_BUDGET",
                    "budget_confirmed": False,
                    "cart_snapshot": snapshot,
                    "total": total,
                    "updated_at": now
                },
                "$unset": {
                    "confirmation_id": "",
                    "budget_confirmed_at": ""
                }
            },
            upsert=True
        )

        return {
            "requires_budget_confirmation": True,
            "total": total,
            "message": (
                f"Your order total is ₹{total}. "
                "Please confirm your budget before previewing."
            )
        }

    confirmation_id = str(uuid4())

    # Generate new confirmation.
    db["order_confirmations"].insert_one({
        "confirmation_id": confirmation_id,
        "user_id": user["id"],
        "cart_snapshot": snapshot,
        "items": items,
        "restaurant_id": restaurant["id"],
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": total,
        "created_at": now,
        "expires_at": now + timedelta(minutes=5),
        "used": False,
        "order_confirmed": False,
        "order_declined": False
    })

    # Keep budget approval independent of order status.
    db["order_workflows"].update_one(
        {"user_id": user["id"]},
        {
            "$set": {
                "user_id": user["id"],
                "status": "PENDING_ORDER",
                "budget_confirmed": budget_approved,
                "confirmation_id": confirmation_id,
                "cart_snapshot": snapshot,
                "updated_at": now
            }
        },
        upsert=True
    )

    return {
        "confirmation_id": confirmation_id,
        "restaurant": restaurant["name"],
        "items": items,
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": total,
        "requires_user_confirmation": True,
        "message": (
            "Review this order and explicitly confirm "
            "before placing it."
        )
    }


# ==========================================
# TOOL 6: PLACE ORDER
# ==========================================

@mcp.tool()
def place_order(
    token: str,
    confirmation_id: str
) -> dict:

    """Place an order only after verified final approval."""

    user = get_authenticated_user(token)

    now = datetime.now(timezone.utc)

    confirmation = db["order_confirmations"].find_one({
        "confirmation_id": confirmation_id,
        "user_id": user["id"],
        "used": False,
        "order_confirmed": True,
        "order_declined": {"$ne": True},
        "expires_at": {"$gt": now}
    })

    # Check that the workflow matches the exact confirmation ID.
    workflow = db["order_workflows"].find_one({
        "user_id": user["id"],
        "status": "PENDING_ORDER",
        "confirmation_id": confirmation_id
    })

    if not workflow:
        raise ValueError(
            "No matching approved order workflow found."
        )

    if not confirmation:
        raise ValueError(
            "Order is not approved, or its confirmation ID "
            "is invalid, expired or already used."
        )

    cart = db["carts"].find_one(
        {"user_id": user["id"]}
    )

    if not cart:
        raise ValueError("Cart not found")

    if get_cart_snapshot(cart) != confirmation["cart_snapshot"]:
        raise ValueError(
            "Cart changed. Please preview your order again."
        )

    restaurant = db["restaurants"].find_one({
        "id": confirmation["restaurant_id"]
    })

    if not restaurant or not restaurant.get("is_open", False):
        raise ValueError("Restaurant is currently closed")

    order_id = "ORD-" + uuid4().hex[:10].upper()

    order = {
        "order_id": order_id,
        "user_id": user["id"],
        "restaurant_id": confirmation["restaurant_id"],
        "items": confirmation["items"],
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

    # Atomically claim the confirmation ID.
    claimed = db["order_confirmations"].update_one(
        {
            "_id": confirmation["_id"],
            "used": False,
            "order_confirmed": True,
            "expires_at": {"$gt": now}
        },
        {
            "$set": {
                "used": True,
                "used_at": now
            }
        }
    )

    if claimed.modified_count != 1:
        raise ValueError(
            "This confirmation has already been used."
        )

    try:
        db["orders"].insert_one(order)

        db["carts"].delete_one(
            {"user_id": user["id"]}
        )

        db["order_workflows"].update_one(
            {"user_id": user["id"]},
            {
                "$set": {
                    "status": "ORDER_PLACED",
                    "order_id": order_id,
                    "updated_at": now
                }
            }
        )

    except Exception:
        # Release confirmation if order insertion failed.
        db["order_confirmations"].update_one(
            {
                "_id": confirmation["_id"],
                "used": True
            },
            {
                "$set": {"used": False},
                "$unset": {"used_at": ""}
            }
        )
        raise

    return {
        "message": "Order placed successfully",
        "order_id": order_id,
        "status": "PLACED",
        "total": order["total"]
    }


# ==========================================
# TOOL 7: TRACK ORDER
# ==========================================

@mcp.tool()
def track_order(
    token: str,
    order_id: str
) -> dict:

    """Track an order belonging to the authenticated user."""

    user = get_authenticated_user(token)

    order = db["orders"].find_one(
        {
            "order_id": order_id,
            "user_id": user["id"]
        },
        {"_id": 0}
    )

    if not order:
        raise ValueError("Order not found")

    return {
        "order_id": order["order_id"],
        "status": order["status"],
        "items": order["items"],
        "total": order["total"],
        "status_history": order["status_history"]
    }

# ==========================================
# TOOL 9: UPDATE EXACT CART QUANTITY
# ==========================================

@mcp.tool()
def update_cart_item(
    token: str,
    dish_id: str,
    quantity: int
) -> dict:
    """Set an existing cart dish to an exact quantity."""

    user = get_authenticated_user(token)

    if quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be between 1 and 20.")

    cart = db["carts"].find_one(
        {"user_id": user["id"]}
    )

    if not cart:
        raise ValueError("Your cart is empty.")

    items = cart.get("items", [])

    existing_item = next(
        (item for item in items if item["dish_id"] == dish_id),
        None
    )

    if not existing_item:
        raise ValueError("Dish not found in your cart.")

    existing_item["quantity"] = quantity

    now = datetime.now(timezone.utc)

    db["carts"].update_one(
        {"user_id": user["id"]},
        {
            "$set": {
                "items": items,
                "updated_at": now
            }
        }
    )

    # Invalidate any pending order confirmation.
    db["order_workflows"].update_one(
        {"user_id": user["id"]},
        {
            "$set": {
                "status": "CART_CHANGED",
                "updated_at": now
            }
        }
    )

    total = sum(
        item["price"] * item["quantity"]
        for item in items
    )

    return {
        "message": "Cart quantity updated successfully.",
        "updated_dish": existing_item["name"],
        "quantity": quantity,
        "items": items,
        "total": total
    }


# ==========================================
# TOOL 10: REMOVE DISH FROM CART
# ==========================================

@mcp.tool()
def remove_cart_item(
    token: str,
    dish_id: str
) -> dict:
    """Remove one specific dish from the user's cart."""

    user = get_authenticated_user(token)

    cart = db["carts"].find_one(
        {"user_id": user["id"]}
    )

    if not cart:
        raise ValueError("Your cart is empty.")

    old_items = cart.get("items", [])

    new_items = [
        item for item in old_items
        if item["dish_id"] != dish_id
    ]

    if len(old_items) == len(new_items):
        raise ValueError("Dish not found in your cart.")

    now = datetime.now(timezone.utc)

    if not new_items:
        db["carts"].delete_one(
            {"user_id": user["id"]}
        )
    else:
        db["carts"].update_one(
            {"user_id": user["id"]},
            {
                "$set": {
                    "items": new_items,
                    "updated_at": now
                }
            }
        )

    # Invalidate any pending order confirmation.
    db["order_workflows"].update_one(
        {"user_id": user["id"]},
        {
            "$set": {
                "status": "CART_CHANGED",
                "updated_at": now
            }
        }
    )

    total = sum(
        item["price"] * item["quantity"]
        for item in new_items
    )

    return {
        "message": "Dish removed successfully.",
        "items": new_items,
        "total": total
    }


# ==========================================
# STREAMABLE HTTP APP
# ==========================================

mcp_app = mcp.streamable_http_app()


# ==========================================
# TOOL 8: CANCEL ORDER
# ==========================================

@mcp.tool()
def cancel_order(
    token: str,
    order_id: str
) -> dict:

    """Cancel an eligible order belonging to the user."""

    user = get_authenticated_user(token)

    order = db["orders"].find_one({
        "order_id": order_id,
        "user_id": user["id"]
    })

    if not order:
        raise ValueError("Order not found")

    if order["status"] not in ["PLACED", "ACCEPTED"]:
        raise ValueError(
            "This order can no longer be cancelled."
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
        raise ValueError(
            "Order status changed. Please try again."
        )

    return {
        "message": "Order cancelled successfully",
        "order_id": order_id,
        "status": "CANCELLED"
    }


# ==========================================
# STREAMABLE HTTP APP
# ==========================================

mcp_app = mcp.streamable_http_app()
