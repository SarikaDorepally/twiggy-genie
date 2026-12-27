
import json
import traceback

from backend.app.mcp.server import (
    search_restaurants,
    get_menu,
    add_to_cart,
    view_cart,
    preview_order,
    place_order,
    track_order,
    cancel_order,
    update_cart_item,
    remove_cart_item,
)


def execute_tool(function_name: str, arguments: dict, token: str):

    try:

        if function_name == "search_restaurants":
            result = search_restaurants(token=token, **arguments)

        elif function_name == "get_menu":
            result = get_menu(token=token, **arguments)

        elif function_name == "add_to_cart":
            result = add_to_cart(token=token, **arguments)

        elif function_name == "view_cart":
            result = view_cart(token=token, **arguments)

        elif function_name == "preview_order":
            result = preview_order(token=token, **arguments)

        elif function_name == "place_order":
            result = place_order(token=token, **arguments)

        elif function_name == "track_order":
            result = track_order(token=token, **arguments)

        elif function_name == "cancel_order":
            result = cancel_order(token=token, **arguments)

        elif function_name == "update_cart_item":
            result = update_cart_item(token=token, **arguments)

        elif function_name == "remove_cart_item":
            result = remove_cart_item(token=token, **arguments)

        else:
            raise ValueError(f"Tool not allowed: {function_name}")

        return json.loads(json.dumps(result, default=str))

    except Exception:
        print("\n========== MCP TOOL EXECUTION ERROR ==========")
        print("Tool:", function_name)
        print("Arguments:", arguments)
        traceback.print_exc()
        print("===============================================\n")
        raise
