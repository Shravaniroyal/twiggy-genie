from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import router
from .db import init_db
from .mcp_server import McpAuthMiddleware, mcp


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["Mcp-Session-Id"])
app.include_router(router)


@app.get("/health")
def health():
    return {"ok": True}


# MCP endpoint at /mcp (mounted last so /api and /health match first)
app.mount("/", McpAuthMiddleware(mcp.streamable_http_app()))
