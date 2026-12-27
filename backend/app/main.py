
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from backend.app.db.mongo import check_database_connection
from backend.app.api.restaurants import router as restaurants_router
from backend.app.api.menus import router as menus_router
from backend.app.api.auth import router as auth_router
from backend.app.api.cart import router as cart_router
from backend.app.api.orders import router as orders_router
from backend.app.api.eval import router as eval_router
from backend.app.mcp.server import mcp, mcp_app
from backend.app.api.chat import router as chat_router
from fastapi.middleware.cors import CORSMiddleware
@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API",
    version="0.1.0",
    description="AI-powered food ordering commerce API",
    lifespan=lifespan
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register REST APIs
app.include_router(restaurants_router)
app.include_router(menus_router)
app.include_router(auth_router)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(chat_router)
app.include_router(eval_router)

@app.get("/")
def root():
    return {"message": "Twiggy Genie API is running"}


@app.get("/health")
def health():
    try:
        check_database_connection()
        return {"status": "ok", "database": "connected"}
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        ) from exc


# Mount MCP app last.
# The MCP app handles its own /mcp endpoint.
app.mount("/", mcp_app)
