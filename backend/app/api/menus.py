
from typing import Optional

from fastapi import APIRouter, Query, HTTPException

from backend.app.db.mongo import db

router = APIRouter(
    prefix="/restaurants",
    tags=["Menus"]
)


@router.get("/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    veg_type: Optional[str] = None,
    max_price: Optional[float] = Query(default=None, ge=0),
    jain_friendly: Optional[bool] = None,
    max_spice_level: Optional[int] = Query(default=None, ge=0, le=5),
    limit: int = Query(default=25, ge=1, le=100)
):
    restaurant = db["restaurants"].find_one(
        {"id": restaurant_id},
        {"_id": 0}
    )

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    query = {"restaurant_id": restaurant_id}

    if veg_type:
        if veg_type not in ["veg", "egg", "nonveg"]:
            raise HTTPException(
                status_code=400,
                detail="Invalid veg_type. Use veg, egg, or nonveg."
            )
        query["veg_type"] = veg_type

    if max_price is not None:
        query["price"] = {"$lte": max_price}

    if jain_friendly is not None:
        query["jain_friendly"] = jain_friendly

    if max_spice_level is not None:
        query["spice_level"] = {"$lte": max_spice_level}

    dishes = list(
        db["dishes"]
        .find(query, {"_id": 0})
        .sort("rating", -1)
        .limit(limit)
    )

    return {
        "restaurant": restaurant,
        "count": len(dishes),
        "dishes": dishes
    }
