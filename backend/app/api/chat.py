
import jwt

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from backend.app.core.config import settings
from backend.app.db.mongo import db
from backend.app.agent.genie import generate_response
from backend.app.mcp.server import (
    process_chat_confirmation,
    place_order
)


router = APIRouter(
    prefix="/chat",
    tags=["Genie Chat"]
)

security = HTTPBearer()


class HistoryMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=5000
    )

    conversation_history: list[HistoryMessage] = Field(
        default_factory=list
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=["HS256"]
        )

        user_id = payload.get("sub")

        if not user_id:
            raise HTTPException(
                status_code=401,
                detail="Invalid authentication token."
            )

        user = db["users"].find_one(
            {"id": user_id},
            {"_id": 0, "password_hash": 0}
        )

        if not user:
            raise HTTPException(
                status_code=401,
                detail="User not found."
            )

        return user

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Authentication token has expired."
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication token."
        )


@router.post("/")
def chat(
    data: ChatRequest,
    user=Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    try:

        # -----------------------------------
        # STEP 1: Handle confirmation messages
        # -----------------------------------

        confirmation_result = process_chat_confirmation(
            user_id=user["id"],
            message=data.message
        )

        # -----------------------------------
        # STEP 2: Handle final order approval
        # -----------------------------------

        if confirmation_result == "Final order confirmation recorded.":

            workflow = db["order_workflows"].find_one(
                {
                    "user_id": user["id"],
                    "status": "PENDING_ORDER"
                }
            )

            if not workflow or not workflow.get("confirmation_id"):
                raise HTTPException(
                    status_code=400,
                    detail="No valid pending order confirmation found."
                )

            order_result = place_order(
                token=credentials.credentials,
                confirmation_id=workflow["confirmation_id"]
            )

            return {
                "success": True,
                "response": (
                    "Your order has been successfully placed!"
                ),
                "order": order_result,
                "user": {
                    "id": user["id"],
                    "name": user.get("name")
                }
            }

        # -----------------------------------
        # STEP 3: Handle budget/order declines
        # and pending confirmation responses
        # -----------------------------------

        if confirmation_result is not None:

            return {
                "success": True,
                "response": confirmation_result,
                "confirmation_status": confirmation_result,
                "user": {
                    "id": user["id"],
                    "name": user.get("name")
                }
            }

        # -----------------------------------
        # STEP 4: Prepare conversation history
        # -----------------------------------

        history = [
            {
                "role": item.role,
                "content": item.content
            }
            for item in data.conversation_history
            if item.role in ["user", "model"]
        ][-30:]

        # -----------------------------------
        # STEP 5: Generate Genie response
        # with evaluation metrics
        # -----------------------------------

        result = generate_response(
            message=data.message,
            token=credentials.credentials,
            conversation_history=history,
            return_metadata=True
        )

        return {
            "success": True,
            "response": result["response"],
            "metrics": result["metrics"],
            "user": {
                "id": user["id"],
                "name": user.get("name")
            }
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("Genie chat error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to process your message. Please try again."
        )
