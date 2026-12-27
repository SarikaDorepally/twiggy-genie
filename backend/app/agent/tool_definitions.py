
from google.genai import types

TOOL_DECLARATIONS = [

    # 1. Search restaurants
    types.FunctionDeclaration(
        name="search_restaurants",
        description="Search restaurants by city, cuisine, rating, price band and vegetarian availability.",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "city": types.Schema(type="STRING"),
                "cuisine": types.Schema(type="STRING"),
                "min_rating": types.Schema(type="NUMBER"),
                "max_price_band": types.Schema(type="INTEGER"),
                "veg_only": types.Schema(type="BOOLEAN"),
                "limit": types.Schema(type="INTEGER"),
            },
        ),
    ),

    # 2. Get menu
    types.FunctionDeclaration(
        name="get_menu",
        description="Get dishes from a restaurant menu with dietary, price, Jain and spice filters.",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "restaurant_id": types.Schema(type="STRING"),
                "veg_type": types.Schema(type="STRING"),
                "max_price": types.Schema(type="NUMBER"),
                "jain_friendly": types.Schema(type="BOOLEAN"),
                "max_spice_level": types.Schema(type="INTEGER"),
                "limit": types.Schema(type="INTEGER"),
                "exclude_allergens": types.Schema(type="ARRAY", items=types.Schema(type="STRING"))
            },
            required=["restaurant_id"],
        ),
    ),

    # 3. Add dish
    types.FunctionDeclaration(
        name="add_to_cart",
        description="Add the specified quantity of a dish to the user's cart. This increases the existing quantity.",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "dish_id": types.Schema(type="STRING"),
                "quantity": types.Schema(type="INTEGER"),
            },
            required=["dish_id", "quantity"],
        ),
    ),

    # 4. View cart
    types.FunctionDeclaration(
        name="view_cart",
        description="View the authenticated user's current cart, including dish IDs, quantities and prices.",
        parameters=types.Schema(
            type="OBJECT",
            properties={},
        ),
    ),

    # 5. Preview order
    types.FunctionDeclaration(
        name="preview_order",
        description="Preview cart items and calculate subtotal, delivery fee and total. Does not place an order.",
        parameters=types.Schema(
            type="OBJECT",
            properties={},
        ),
    ),

    # 6. Place order
    types.FunctionDeclaration(
        name="place_order",
        description="Place an order using a valid unexpired confirmation ID returned by preview_order, only after explicit user confirmation.",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "confirmation_id": types.Schema(type="STRING"),
            },
            required=["confirmation_id"],
        ),
    ),

    # 7. Track order
    types.FunctionDeclaration(
        name="track_order",
        description="Track an order belonging to the authenticated user.",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "order_id": types.Schema(type="STRING"),
            },
            required=["order_id"],
        ),
    ),

    # 8. Cancel order
    types.FunctionDeclaration(
        name="cancel_order",
        description="Cancel an authenticated user's order if its current status permits cancellation.",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "order_id": types.Schema(type="STRING"),
            },
            required=["order_id"],
        ),
    ),

    # 9. Set exact quantity
    types.FunctionDeclaration(
        name="update_cart_item",
        description=(
            "Set an existing cart dish to an exact quantity. "
            "Use this when the user says make it 1, reduce it, increase it "
            "to a specific quantity, or replace one item with another. "
            "Do not use add_to_cart for quantity reductions."
        ),
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "dish_id": types.Schema(type="STRING"),
                "quantity": types.Schema(type="INTEGER"),
            },
            required=["dish_id", "quantity"],
        ),
    ),

    # 10. Remove dish
    types.FunctionDeclaration(
        name="remove_cart_item",
        description=(
            "Remove a specific dish completely from the user's cart. "
            "Use only when the user explicitly asks to remove that dish."
        ),
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "dish_id": types.Schema(type="STRING"),
            },
            required=["dish_id"],
        ),
    ),
]

GEMINI_TOOLS = [
    types.Tool(
        function_declarations=TOOL_DECLARATIONS
    )
]
