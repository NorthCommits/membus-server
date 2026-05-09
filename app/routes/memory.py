import json
from fastapi import APIRouter, Depends, HTTPException, Header
from typing import Optional

from app.models import (
    WriteRequest, WriteResponse,
    ReadRequest, ReadResponse,
    ManageRequest, ManageResponse,
    FlushRequest, FlushResponse,
    StatsResponse,
)
from app.adapters.base import BaseAdapter
from app.config import settings

router = APIRouter(prefix="/memory", tags=["memory"])


def get_adapter() -> BaseAdapter:
    """Dependency — returns the shared adapter instance from app state."""
    from app.main import adapter
    return adapter


def verify_api_key(x_api_key: Optional[str] = Header(None)):
    """Optional API key auth. If MEMBUS_API_KEY is set, enforce it."""
    if settings.api_key and x_api_key != settings.api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


@router.post("/write", response_model=WriteResponse)
async def write_memory(
    req: WriteRequest,
    adapter: BaseAdapter = Depends(get_adapter),
    _: None = Depends(verify_api_key),
):
    await adapter.write(
        key=req.key,
        value=req.value,
        scope=req.scope,
        scope_id=req.scope_id,
        namespace=req.namespace,
        ttl=req.ttl,
    )
    return WriteResponse(
        success=True,
        key=req.key,
        scope=req.scope,
        scope_id=req.scope_id,
    )


@router.post("/read", response_model=ReadResponse)
async def read_memory(
    req: ReadRequest,
    adapter: BaseAdapter = Depends(get_adapter),
    _: None = Depends(verify_api_key),
):
    value = await adapter.read(
        key=req.key,
        scope=req.scope,
        scope_id=req.scope_id,
        namespace=req.namespace,
    )
    return ReadResponse(
        key=req.key,
        value=value,
        scope=req.scope,
        scope_id=req.scope_id,
        found=value is not None,
    )


@router.post("/manage", response_model=ManageResponse)
async def manage_memory(
    req: ManageRequest,
    adapter: BaseAdapter = Depends(get_adapter),
    _: None = Depends(verify_api_key),
):
    keys = await adapter.list_keys(
        scope=req.scope,
        scope_id=req.scope_id,
        namespace=req.namespace,
    )

    if req.operation == "prune":
        # Delete keys whose value is None, empty string, or empty list/dict
        pruned = 0
        for key in keys:
            value = await adapter.read(key, req.scope, req.scope_id, req.namespace)
            if value in (None, "", [], {}):
                await adapter.delete(key, req.scope, req.scope_id, req.namespace)
                pruned += 1
        return ManageResponse(
            operation=req.operation,
            scope=req.scope,
            scope_id=req.scope_id,
            affected=pruned,
            detail=f"Pruned {pruned} empty/null memories.",
        )

    elif req.operation == "deduplicate":
        # Remove exact-value duplicates, keeping the first occurrence
        seen_values: dict[str, str] = {}  # json_value -> first key
        removed = 0
        for key in keys:
            value = await adapter.read(key, req.scope, req.scope_id, req.namespace)
            fingerprint = json.dumps(value, sort_keys=True)
            if fingerprint in seen_values:
                await adapter.delete(key, req.scope, req.scope_id, req.namespace)
                removed += 1
            else:
                seen_values[fingerprint] = key
        return ManageResponse(
            operation=req.operation,
            scope=req.scope,
            scope_id=req.scope_id,
            affected=removed,
            detail=f"Removed {removed} duplicate memories.",
        )

    elif req.operation == "compress":
        # LLM-powered compression: summarise all memories into a compact form
        if not settings.openai_api_key:
            raise HTTPException(
                status_code=501,
                detail="compress requires OPENAI_API_KEY to be set.",
            )
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.openai_api_key)

        # Gather all current memories
        memories: dict[str, any] = {}
        for key in keys:
            memories[key] = await adapter.read(key, req.scope, req.scope_id, req.namespace)

        if not memories:
            return ManageResponse(
                operation=req.operation,
                scope=req.scope,
                scope_id=req.scope_id,
                affected=0,
                detail="No memories to compress.",
            )

        prompt = (
            "You are a memory compression assistant. "
            "Given the following key-value memories, rewrite each value to be as concise as possible "
            "while preserving all important information. "
            "Return a JSON object with the same keys but compressed values.\n\n"
            f"Memories:\n{json.dumps(memories, indent=2)}"
        )

        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )

        compressed = json.loads(response.choices[0].message.content)
        for key, new_value in compressed.items():
            if key in memories:
                await adapter.write(key, new_value, req.scope, req.scope_id, req.namespace)

        return ManageResponse(
            operation=req.operation,
            scope=req.scope,
            scope_id=req.scope_id,
            affected=len(compressed),
            detail=f"Compressed {len(compressed)} memories using LLM.",
        )

    raise HTTPException(status_code=400, detail=f"Unknown operation: {req.operation}")


@router.get("/stats", response_model=StatsResponse)
async def stats(
    adapter: BaseAdapter = Depends(get_adapter),
    _: None = Depends(verify_api_key),
):
    data = await adapter.stats()
    return StatsResponse(**data)


@router.post("/flush", response_model=FlushResponse)
async def flush_memory(
    req: FlushRequest,
    adapter: BaseAdapter = Depends(get_adapter),
    _: None = Depends(verify_api_key),
):
    deleted = await adapter.flush(
        scope=req.scope,
        scope_id=req.scope_id,
        namespace=req.namespace,
    )
    return FlushResponse(success=True, deleted=deleted)
