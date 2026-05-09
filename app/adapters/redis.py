import json
from typing import Any, Optional
from app.adapters.base import BaseAdapter
from app.config import settings


class RedisAdapter(BaseAdapter):
    """
    Redis-backed adapter using redis-py (async).
    Supports TTL natively via Redis EXPIRE.
    Requires: MEMBUS_REDIS_URL env var (default: redis://localhost:6379)
    """

    def __init__(self):
        import redis.asyncio as aioredis
        self._client = aioredis.from_url(settings.redis_url, decode_responses=True)

    async def write(
        self,
        key: str,
        value: Any,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
        ttl: Optional[int] = None,
    ) -> None:
        storage_key = self._build_key(key, scope, scope_id, namespace)
        serialized = json.dumps(value)
        if ttl is not None:
            await self._client.setex(storage_key, ttl, serialized)
        else:
            await self._client.set(storage_key, serialized)
        # Track scope membership in a Redis Set for fast listing
        scope_index_key = f"membus:_index:{scope}:{scope_id}"
        if namespace:
            scope_index_key += f":{namespace}"
        await self._client.sadd(scope_index_key, storage_key)

    async def read(
        self,
        key: str,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> Optional[Any]:
        storage_key = self._build_key(key, scope, scope_id, namespace)
        raw = await self._client.get(storage_key)
        if raw is None:
            return None
        return json.loads(raw)

    async def delete(
        self,
        key: str,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> bool:
        storage_key = self._build_key(key, scope, scope_id, namespace)
        deleted = await self._client.delete(storage_key)
        scope_index_key = f"membus:_index:{scope}:{scope_id}"
        if namespace:
            scope_index_key += f":{namespace}"
        await self._client.srem(scope_index_key, storage_key)
        return bool(deleted)

    async def list_keys(
        self,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> list[str]:
        scope_index_key = f"membus:_index:{scope}:{scope_id}"
        if namespace:
            scope_index_key += f":{namespace}"
        raw_keys = await self._client.smembers(scope_index_key)
        # Filter out keys that have expired (no longer in Redis)
        alive = []
        for rk in raw_keys:
            exists = await self._client.exists(rk)
            if exists:
                alive.append(rk.split(":")[-1])
            else:
                await self._client.srem(scope_index_key, rk)
        return alive

    async def flush(
        self,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> int:
        scope_index_key = f"membus:_index:{scope}:{scope_id}"
        if namespace:
            scope_index_key += f":{namespace}"
        raw_keys = await self._client.smembers(scope_index_key)
        if not raw_keys:
            return 0
        deleted = await self._client.delete(*raw_keys)
        await self._client.delete(scope_index_key)
        return deleted

    async def stats(self) -> dict:
        # Scan all membus index keys and tally by scope
        by_scope: dict[str, int] = {}
        total = 0
        async for index_key in self._client.scan_iter("membus:_index:*"):
            parts = index_key.split(":")
            if len(parts) >= 3:
                scope = parts[2]
                count = await self._client.scard(index_key)
                by_scope[scope] = by_scope.get(scope, 0) + count
                total += count
        return {
            "total_keys": total,
            "by_scope": by_scope,
            "adapter": "redis",
        }
