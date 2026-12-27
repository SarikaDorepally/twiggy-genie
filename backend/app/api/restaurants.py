
from fastapi import APIRouter, Query
from typing import Optional

from backend.app.db.mongo import db

router = APIRouter(
    prefix="/restaurants",
    tags=["Restaurants"]
)


@router.get("/search")
def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    min_rating: float = Query(default=0, ge=0, le=5),
    max_price_band: Optional[int] = Query(default=None, ge=1, le=4),
    veg_only: bool = False,
    limit: int = Query(default=20, ge=1, le=100)
):
    query = {}

    if city:
        query["city"] = {
            "$regex": f"^{city}$",
            "$options": "i"
        }

    if cuisine:
        query["cuisine"] = {
            "$regex": cuisine,
            "$options": "i"
        }

    query["rating"] = {"$gte": min_rating}

    if max_price_band is not None:
        query["price_band"] = {"$lte": max_price_band}

    if veg_only:
        veg_restaurant_ids = db["dishes"].distinct(
            "restaurant_id",
            {"veg_type": "veg"}
        )
        query["id"] = {"$in": veg_restaurant_ids}

    restaurants = list(
        db["restaurants"]
        .find(query, {"_id": 0})
        .sort("rating", -1)
        .limit(limit)
    )

    return {
        "count": len(restaurants),
        "restaurants": restaurants
    }
