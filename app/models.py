from pydantic import BaseModel, Field
from typing import Any, Literal, Optional


Scope = Literal["user", "session", "agent", "org"]
ManageOperation = Literal["prune", "compress", "deduplicate"]


class WriteRequest(BaseModel):
    key: str = Field(..., description="Memory key")
    value: Any = Field(..., description="Value to store (any JSON-serializable type)")
    scope: Scope = Field(..., description="Memory scope")
    scope_id: str = Field(..., description="ID for the scope (user_id, session_id, etc.)")
    namespace: Optional[str] = Field(None, description="Optional sub-namespace within scope")
    ttl: Optional[int] = Field(None, description="Time-to-live in seconds (None = no expiry)")
    adapter: Optional[str] = Field(None, description="Adapter to use (memory, redis, supabase, chroma)")


class ReadRequest(BaseModel):
    key: str
    scope: Scope
    scope_id: str
    namespace: Optional[str] = None
    adapter: Optional[str] = None


class ManageRequest(BaseModel):
    scope: Scope
    scope_id: str
    operation: ManageOperation
    namespace: Optional[str] = None
    adapter: Optional[str] = None


class FlushRequest(BaseModel):
    scope: Scope
    scope_id: str
    namespace: Optional[str] = None
    adapter: Optional[str] = None


class WriteResponse(BaseModel):
    success: bool
    key: str
    scope: Scope
    scope_id: str


class ReadResponse(BaseModel):
    key: str
    value: Any
    scope: Scope
    scope_id: str
    found: bool


class ManageResponse(BaseModel):
    operation: ManageOperation
    scope: Scope
    scope_id: str
    affected: int
    detail: str


class StatsResponse(BaseModel):
    total_keys: int
    by_scope: dict[str, int]
    adapter: str


class FlushResponse(BaseModel):
    success: bool
    deleted: int
