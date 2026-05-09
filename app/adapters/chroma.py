import json
from typing import Any, Optional
from app.adapters.base import BaseAdapter
from app.config import settings


class ChromaAdapter(BaseAdapter):
    """
    ChromaDB vector-store adapter.
    Stores memory values as documents with metadata for scope filtering.
    Enables semantic (embedding-based) retrieval via ChromaDB's query API.

    Env vars:
        MEMBUS_CHROMA_HOST        (default: localhost)
        MEMBUS_CHROMA_PORT        (default: 8000)
        MEMBUS_CHROMA_COLLECTION  (default: membus)
    """

    def __init__(self):
        import chromadb
        self._chroma = chromadb.HttpClient(
            host=settings.chroma_host,
            port=settings.chroma_port,
        )
        self._collection = self._chroma.get_or_create_collection(
            name=settings.chroma_collection,
            metadata={"hnsw:space": "cosine"},
        )

    def _doc_id(self, storage_key: str) -> str:
        # ChromaDB requires string IDs without colons in some versions — encode it
        return storage_key.replace(":", "__")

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
        doc_id = self._doc_id(storage_key)

        # Serialize value to string for the document body
        document = json.dumps(value) if not isinstance(value, str) else value

        metadata = {
            "scope": scope,
            "scope_id": scope_id,
            "key": key,
            "namespace": namespace or "",
            "storage_key": storage_key,
        }
        if ttl is not None:
            import time
            metadata["expires_at"] = str(time.time() + ttl)

        self._collection.upsert(
            ids=[doc_id],
            documents=[document],
            metadatas=[metadata],
        )

    async def read(
        self,
        key: str,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> Optional[Any]:
        import time
        storage_key = self._build_key(key, scope, scope_id, namespace)
        doc_id = self._doc_id(storage_key)

        result = self._collection.get(ids=[doc_id], include=["documents", "metadatas"])
        if not result["ids"]:
            return None

        meta = result["metadatas"][0]
        # Check TTL
        if "expires_at" in meta:
            if time.time() > float(meta["expires_at"]):
                await self.delete(key, scope, scope_id, namespace)
                return None

        raw = result["documents"][0]
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return raw

    async def delete(
        self,
        key: str,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> bool:
        storage_key = self._build_key(key, scope, scope_id, namespace)
        doc_id = self._doc_id(storage_key)
        existing = self._collection.get(ids=[doc_id])
        if not existing["ids"]:
            return False
        self._collection.delete(ids=[doc_id])
        return True

    async def list_keys(
        self,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> list[str]:
        import time
        where = {"scope": scope, "scope_id": scope_id}
        if namespace:
            where["namespace"] = namespace

        result = self._collection.get(where=where, include=["metadatas"])
        now = time.time()
        keys = []
        for meta in result["metadatas"]:
            if "expires_at" in meta and now > float(meta["expires_at"]):
                continue
            keys.append(meta["key"])
        return keys

    async def flush(
        self,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> int:
        where = {"scope": scope, "scope_id": scope_id}
        if namespace:
            where["namespace"] = namespace

        result = self._collection.get(where=where)
        ids = result["ids"]
        if ids:
            self._collection.delete(ids=ids)
        return len(ids)

    async def stats(self) -> dict:
        result = self._collection.get(include=["metadatas"])
        by_scope: dict[str, int] = {}
        for meta in result["metadatas"]:
            s = meta.get("scope", "unknown")
            by_scope[s] = by_scope.get(s, 0) + 1
        return {
            "total_keys": len(result["ids"]),
            "by_scope": by_scope,
            "adapter": "chroma",
        }
