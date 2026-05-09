from abc import ABC, abstractmethod
from typing import Any, Optional


class BaseAdapter(ABC):
    """
    Abstract base class for all MemBus storage adapters.
    All adapters must implement these five methods.
    """

    @abstractmethod
    async def write(
        self,
        key: str,
        value: Any,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
        ttl: Optional[int] = None,
    ) -> None:
        """Store a memory entry."""
        ...

    @abstractmethod
    async def read(
        self,
        key: str,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> Optional[Any]:
        """Retrieve a memory entry. Returns None if not found."""
        ...

    @abstractmethod
    async def delete(
        self,
        key: str,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> bool:
        """Delete a single memory entry. Returns True if it existed."""
        ...

    @abstractmethod
    async def list_keys(
        self,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> list[str]:
        """List all keys for a given scope + scope_id."""
        ...

    @abstractmethod
    async def flush(
        self,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> int:
        """Delete all entries for a scope. Returns count of deleted entries."""
        ...

    @abstractmethod
    async def stats(self) -> dict:
        """Return adapter-level statistics (total keys, breakdown by scope)."""
        ...

    def _build_key(
        self,
        key: str,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> str:
        """Build a namespaced storage key."""
        parts = ["membus", scope, scope_id]
        if namespace:
            parts.append(namespace)
        parts.append(key)
        return ":".join(parts)

    def _parse_key(self, storage_key: str) -> dict:
        """Parse a storage key back into its components."""
        parts = storage_key.split(":")
        # membus:scope:scope_id[:namespace]:key
        if len(parts) == 4:
            return {"scope": parts[1], "scope_id": parts[2], "key": parts[3], "namespace": None}
        elif len(parts) == 5:
            return {"scope": parts[1], "scope_id": parts[2], "namespace": parts[3], "key": parts[4]}
        return {}
