import json
from typing import Any, Optional
from app.adapters.base import BaseAdapter
from app.config import settings


class SupabaseAdapter(BaseAdapter):
    """
    Supabase (Postgres) backed adapter using the supabase-py client.
    Requires a table with this schema:

        CREATE TABLE membus_memories (
            id          BIGSERIAL PRIMARY KEY,
            storage_key TEXT UNIQUE NOT NULL,
            scope       TEXT NOT NULL,
            scope_id    TEXT NOT NULL,
            namespace   TEXT,
            key         TEXT NOT NULL,
            value       JSONB NOT NULL,
            created_at  TIMESTAMPTZ DEFAULT NOW(),
            expires_at  TIMESTAMPTZ
        );
        CREATE INDEX ON membus_memories (scope, scope_id, namespace);

    Env vars:
        MEMBUS_SUPABASE_URL
        MEMBUS_SUPABASE_KEY
        MEMBUS_SUPABASE_TABLE  (default: membus_memories)
    """

    def __init__(self):
        from supabase import create_client
        self._client = create_client(settings.supabase_url, settings.supabase_key)
        self._table = settings.supabase_table

    def _table_ref(self):
        return self._client.table(self._table)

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
        expires_at = None
        if ttl is not None:
            from datetime import datetime, timedelta, timezone
            expires_at = (datetime.now(timezone.utc) + timedelta(seconds=ttl)).isoformat()

        record = {
            "storage_key": storage_key,
            "scope": scope,
            "scope_id": scope_id,
            "namespace": namespace,
            "key": key,
            "value": value,
            "expires_at": expires_at,
        }
        # Upsert on storage_key
        self._table_ref().upsert(record, on_conflict="storage_key").execute()

    async def read(
        self,
        key: str,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> Optional[Any]:
        from datetime import datetime, timezone
        storage_key = self._build_key(key, scope, scope_id, namespace)
        result = (
            self._table_ref()
            .select("value, expires_at")
            .eq("storage_key", storage_key)
            .single()
            .execute()
        )
        row = result.data
        if not row:
            return None
        # Check expiry
        if row.get("expires_at"):
            exp = datetime.fromisoformat(row["expires_at"])
            if datetime.now(timezone.utc) > exp:
                await self.delete(key, scope, scope_id, namespace)
                return None
        return row["value"]

    async def delete(
        self,
        key: str,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> bool:
        storage_key = self._build_key(key, scope, scope_id, namespace)
        result = (
            self._table_ref()
            .delete()
            .eq("storage_key", storage_key)
            .execute()
        )
        return len(result.data) > 0

    async def list_keys(
        self,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> list[str]:
        from datetime import datetime, timezone
        query = (
            self._table_ref()
            .select("key, expires_at")
            .eq("scope", scope)
            .eq("scope_id", scope_id)
        )
        if namespace is not None:
            query = query.eq("namespace", namespace)
        else:
            query = query.is_("namespace", "null")
        result = query.execute()
        now = datetime.now(timezone.utc)
        return [
            row["key"]
            for row in result.data
            if not row.get("expires_at")
            or datetime.fromisoformat(row["expires_at"]) > now
        ]

    async def flush(
        self,
        scope: str,
        scope_id: str,
        namespace: Optional[str] = None,
    ) -> int:
        query = (
            self._table_ref()
            .delete()
            .eq("scope", scope)
            .eq("scope_id", scope_id)
        )
        if namespace is not None:
            query = query.eq("namespace", namespace)
        result = query.execute()
        return len(result.data)

    async def stats(self) -> dict:
        result = self._table_ref().select("scope").execute()
        by_scope: dict[str, int] = {}
        for row in result.data:
            s = row["scope"]
            by_scope[s] = by_scope.get(s, 0) + 1
        return {
            "total_keys": len(result.data),
            "by_scope": by_scope,
            "adapter": "supabase",
        }
