from app.adapters.base import BaseAdapter
from app.adapters.inmemory import InMemoryAdapter


def get_adapter(adapter_type: str) -> BaseAdapter:
    """Factory — returns the correct adapter based on config."""
    if adapter_type == "memory":
        return InMemoryAdapter()

    elif adapter_type == "redis":
        from app.adapters.redis import RedisAdapter
        return RedisAdapter()

    elif adapter_type == "supabase":
        from app.adapters.supabase import SupabaseAdapter
        return SupabaseAdapter()

    elif adapter_type == "chroma":
        from app.adapters.chroma import ChromaAdapter
        return ChromaAdapter()

    else:
        raise ValueError(f"Unknown adapter: {adapter_type!r}. Choose from: memory, redis, supabase, chroma")


__all__ = ["BaseAdapter", "get_adapter"]
