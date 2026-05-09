from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # API auth
    api_key: str = ""

    # OpenAI (used by manage() for LLM-powered compression/pruning)
    openai_api_key: str = ""

    # Redis — leave empty to skip this adapter
    redis_url: str = ""

    # Supabase — leave empty to skip this adapter
    supabase_url: str = ""
    supabase_key: str = ""
    supabase_table: str = "membus_memories"

    # ChromaDB — leave empty to skip this adapter
    chroma_host: str = ""
    chroma_port: int = 8000
    chroma_collection: str = "membus"

    class Config:
        env_file = ".env"
        env_prefix = "MEMBUS_"


settings = Settings()
