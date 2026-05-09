from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.config import settings
from app.adapters import get_adapter
from app.adapters.base import BaseAdapter

# Shared adapter instance (initialised at startup)
adapter: BaseAdapter = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global adapter
    adapter = get_adapter(settings.adapter)
    print(f"[membus] started with adapter={settings.adapter!r}")
    yield
    # Teardown (if needed by adapters in future)


app = FastAPI(
    title="MemBus Server",
    description="Scoped memory backend for LLM agents.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.routes.memory import router as memory_router
app.include_router(memory_router)


@app.get("/health")
async def health():
    return {"status": "ok", "adapter": settings.adapter}
