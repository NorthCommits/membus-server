import asyncio
import time
from typing import Any, Optional
from app.adapters.base import BaseAdapter


class InMemoryAdapter(BaseAdapter):
    """
    Zero-infra in-memory adapter. Stores everything in a plain dict.
    Data is lost when the server restarts — ideal for development and testing.
    Supports optional TTL via a parallel expiry dict.
    """

    def __init__(self):
        self._store: dict[str, Any] = {}
        self._expiry: dict[str, float] = {}  # key -> unix timestamp of expiry
        self._lock = asyncio.Lock()

    def _is_expired(self, storage_key: str) -> bool:
        exp = self._expiry.get(storage_key)
        if exp is None:
            return False
        return time.time() > exp

    def _cleanup_expired(self):
        now = time.time()
        expired = [k for k, exp in self._expiry.items() if now > exp]
        for k in expired:
            self._store.pop(k, None)
            self._expiry.pop(k, None)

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
        async with self._lock:
            self._store[storage_key] = value
            if ttl is not None:
                self._expiry[storage_key] = time.time() + ttl
            else:
                self._expiry.pop(storage_key, None)

    async def read(
        self,
        key: str,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> Optional[Any]:
        storage_key = self._build_key(key, scope, scope_id, namespace)
        async with self._lock:
            if self._is_expired(storage_key):
                self._store.pop(storage_key, None)
                self._expiry.pop(storage_key, None)
                return None
            return self._store.get(storage_key)

    async def delete(
        self,
        key: str,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> bool:
        storage_key = self._build_key(key, scope, scope_id, namespace)
        async with self._lock:
            existed = storage_key in self._store
            self._store.pop(storage_key, None)
            self._expiry.pop(storage_key, None)
            return existed

    async def list_keys(
        self,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> list[str]:
        prefix = self._build_key("", scope, scope_id, namespace).rstrip(":")
        async with self._lock:
            self._cleanup_expired()
            return [
                k.split(":")[-1]
                for k in self._store
                if k.startswith(prefix + ":")
            ]

    async def flush(
        self,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> int:
        prefix = self._build_key("", scope, scope_id, namespace).rstrip(":")
        async with self._lock:
            to_delete = [k for k in self._store if k.startswith(prefix + ":")]
            for k in to_delete:
                del self._store[k]
                self._expiry.pop(k, None)
            return len(to_delete)

    async def stats(self) -> dict:
        async with self._lock:
            self._cleanup_expired()
            by_scope: dict[str, int] = {}
            for k in self._store:
                parts = k.split(":")
                if len(parts) >= 2:
                    scope = parts[1]
                    by_scope[scope] = by_scope.get(scope, 0) + 1
            return {
                "total_keys": len(self._store),
                "by_scope": by_scope,
                "adapter": "memory",
            }
