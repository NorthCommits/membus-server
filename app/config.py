from pydantic_settings import BaseSettings
from typing import Literal


class Settings(BaseSettings):
    # Adapter selection
    adapter: Literal["memory", "redis", "supabase", "chroma"] = "memory"

    # API auth
    api_key: str = ""

    # OpenAI (used by manage() for LLM-powered compression/pruning)
    openai_api_key: str = ""

    # Redis
    redis_url: str = "redis://localhost:6379"

    # Supabase
    supabase_url: str = ""
    supabase_key: str = ""
    supabase_table: str = "membus_memories"

    # ChromaDB
    chroma_host: str = "localhost"
    chroma_port: int = 8000
    chroma_collection: str = "membus"

    class Config:
        env_file = ".env"
        env_prefix = "MEMBUS_"


settings = Settings()
