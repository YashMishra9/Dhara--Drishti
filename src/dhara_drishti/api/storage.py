"""Optional caching (Redis / in-memory) and spatial audit persistence (PostgreSQL/PostGIS)."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol


class AreaCacheBackend(Protocol):
    """Protocol for area-analysis response caches."""

    backend_name: str

    def get(self, key: str) -> dict[str, Any] | None: ...

    def set(self, key: str, value: dict[str, Any], ttl_sec: int = 3600) -> None: ...


class SpatialAuditBackend(Protocol):
    """Protocol for optional persistent PostGIS audit records."""

    backend_name: str

    def check_ready(self) -> None: ...

    def record_area_query(
        self, *, city_id: str, run_id: str, geometry: dict[str, Any], summary: dict[str, Any]
    ) -> None: ...


def build_area_cache_key(
    city_id: str, run_id: str, support_mode: str, geometry: dict[str, Any]
) -> str:
    canonical = json.dumps(geometry, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(
        f"turf-v3:{city_id}:{run_id}:{support_mode}:{canonical}".encode("utf-8")
    ).hexdigest()[:24]
    return f"dhara:area:{city_id}:{support_mode}:{digest}"


class InMemoryAreaCache:
    """Bounded deterministic in-process cache used when Redis is omitted."""

    backend_name = "memory"

    def __init__(self, max_entries: int = 256) -> None:
        self._max_entries = max(16, max_entries)
        self._store: dict[str, tuple[float, str]] = {}
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> dict[str, Any] | None:
        with self._lock:
            entry = self._store.get(key)
            if entry is None or entry[0] <= time.monotonic():
                self._store.pop(key, None)
                self.misses += 1
                return None
            self.hits += 1
        return json.loads(entry[1])

    def set(self, key: str, value: dict[str, Any], ttl_sec: int = 3600) -> None:
        encoded = json.dumps(value, separators=(",", ":"))
        with self._lock:
            if len(self._store) >= self._max_entries and key not in self._store:
                self._store.pop(next(iter(self._store)))
            self._store[key] = (time.monotonic() + ttl_sec, encoded)


class RedisAreaCache:
    """Optional Redis JSON cache active only when DHARA_REDIS_URL is configured."""

    backend_name = "redis"

    def __init__(self, redis_url: str, *, client: Any | None = None) -> None:
        self.redis_url = redis_url
        if client is not None:
            self._client = client
        else:
            try:
                import redis  # type: ignore[import-not-found]
            except ImportError as exc:  # pragma: no cover - optional [db] extra
                raise RuntimeError(
                    "DHARA_REDIS_URL is set but `redis` package is missing. "
                    "Install optional extra `pip install -e .[db]`."
                ) from exc
            self._client = redis.Redis.from_url(redis_url, decode_responses=True)

    def get(self, key: str) -> dict[str, Any] | None:
        raw = self._client.get(key)
        if not raw:
            return None
        return json.loads(raw)

    def set(self, key: str, value: dict[str, Any], ttl_sec: int = 3600) -> None:
        self._client.setex(key, ttl_sec, json.dumps(value, separators=(",", ":")))


class NullSpatialAuditStore:
    """Default zero-database no-op store preserving standalone static/local operation."""

    backend_name = "disabled"

    def check_ready(self) -> None:
        return None

    def record_area_query(
        self, *, city_id: str, run_id: str, geometry: dict[str, Any], summary: dict[str, Any]
    ) -> None:
        return None


@dataclass(frozen=True)
class PostgresSpatialAuditStore:
    """Optional PostgreSQL/PostGIS audit ledger for area-analysis requests."""

    database_url: str
    connect_fn: Any | None = None
    backend_name: str = "postgis"

    INSERT_SQL = (
        "INSERT INTO dhara_area_queries "
        "(city_id, run_id, spatial_support, valid_px, median_vel_mmyr, geom, summary_json, queried_utc) "
        "VALUES (%s, %s, %s, %s, %s, ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326), %s::jsonb, %s)"
    )

    SCHEMA_SQL = (
        "CREATE EXTENSION IF NOT EXISTS postgis;\n"
        "CREATE TABLE IF NOT EXISTS dhara_area_queries (\n"
        "  id BIGSERIAL PRIMARY KEY,\n"
        "  city_id TEXT NOT NULL,\n"
        "  run_id TEXT NOT NULL,\n"
        "  spatial_support TEXT NOT NULL,\n"
        "  valid_px INTEGER NOT NULL,\n"
        "  median_vel_mmyr DOUBLE PRECISION,\n"
        "  geom geometry(Geometry, 4326) NOT NULL,\n"
        "  summary_json JSONB NOT NULL,\n"
        "  queried_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()\n"
        ");\n"
    )

    def _connect(self) -> Any:
        if self.connect_fn is not None:
            return self.connect_fn(self.database_url)
        try:
            import psycopg  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover - optional [db] extra
            raise RuntimeError(
                "DHARA_DATABASE_URL is set but `psycopg` package is missing. "
                "Install optional extra `pip install -e .[db]`."
            ) from exc
        return psycopg.connect(
            self.database_url, connect_timeout=4, options="-c statement_timeout=5000"
        )

    def check_ready(self) -> None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT has_table_privilege('dhara_area_queries','INSERT'), "
                "has_sequence_privilege('dhara_area_queries_id_seq','USAGE'), "
                "NOT pg_is_in_recovery(), NOT current_setting('transaction_read_only')::boolean, "
                "EXISTS (SELECT 1 FROM pg_index WHERE indexrelid = "
                "'dhara_area_queries_geom_idx'::regclass AND indisvalid)"
            ).fetchone()
            if not row or not all(row):
                raise OSError("Audit sink unavailable")

    def ensure_schema(self) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(self.SCHEMA_SQL)
            conn.commit()

    def record_area_query(
        self, *, city_id: str, run_id: str, geometry: dict[str, Any], summary: dict[str, Any]
    ) -> None:
        vel = summary.get("velocity") or {}
        median_vel = vel.get("median")
        params = (
            city_id,
            run_id,
            summary.get("spatial_support", "unknown"),
            int(summary.get("valid", 0)),
            float(median_vel) if median_vel is not None else None,
            json.dumps(geometry, separators=(",", ":")),
            json.dumps(summary, separators=(",", ":")),
            datetime.now(timezone.utc).isoformat(),
        )
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(self.INSERT_SQL, params)
            conn.commit()


def resolve_optional_backends_from_env() -> tuple[AreaCacheBackend, SpatialAuditBackend]:
    """Resolve optional Redis / PostGIS backends from env while defaulting to zero-DB."""
    redis_url = os.getenv("DHARA_REDIS_URL", "").strip()
    db_url = os.getenv("DHARA_DATABASE_URL", "").strip()
    cache: AreaCacheBackend = RedisAreaCache(redis_url) if redis_url else InMemoryAreaCache()
    audit: SpatialAuditBackend = (
        PostgresSpatialAuditStore(db_url) if db_url else NullSpatialAuditStore()
    )
    return cache, audit
