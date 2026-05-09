from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.config import settings
from app.adapters.base import BaseAdapter

# All active adapters — initialised at startup
adapters: dict[str, BaseAdapter] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    global adapters

    # In-memory is always available — zero infra
    from app.adapters.inmemory import InMemoryAdapter
    adapters["memory"] = InMemoryAdapter()
    print("[membus] adapter loaded: memory")

    # Redis — only if configured
    if settings.redis_url:
        try:
            from app.adapters.redis import RedisAdapter
            adapters["redis"] = RedisAdapter()
            print("[membus] adapter loaded: redis")
        except Exception as e:
            print(f"[membus] redis adapter skipped: {e}")

    # Supabase — only if configured
    if settings.supabase_url and settings.supabase_key:
        try:
            from app.adapters.supabase import SupabaseAdapter
            adapters["supabase"] = SupabaseAdapter()
            print("[membus] adapter loaded: supabase")
        except Exception as e:
            print(f"[membus] supabase adapter skipped: {e}")

    # ChromaDB — only if configured
    if settings.chroma_host:
        try:
            from app.adapters.chroma import ChromaAdapter
            adapters["chroma"] = ChromaAdapter()
            print("[membus] adapter loaded: chroma")
        except Exception as e:
            print(f"[membus] chroma adapter skipped: {e}")

    loaded = list(adapters.keys())
    print(f"[membus] server ready — adapters: {loaded}")
    yield


app = FastAPI(
    title="MemBus Server",
    description="Scoped memory backend for LLM agents.",
    version="0.2.0",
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
    return {
        "status": "ok",
        "adapters": list(adapters.keys()),
    }
