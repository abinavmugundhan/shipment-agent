from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from app.config import settings

try:
    import redis.asyncio as redis
except Exception:  # pragma: no cover - optional dependency at import time
    redis = None


class MemoryCache:
    def __init__(self) -> None:
        self._items: dict[str, tuple[float, Any]] = {}
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Any | None:
        async with self._lock:
            entry = self._items.get(key)
            if not entry:
                return None
            expires_at, value = entry
            if expires_at < time.time():
                self._items.pop(key, None)
                return None
            return value

    async def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        ttl = ttl_seconds or settings.cache_ttl_seconds
        async with self._lock:
            self._items[key] = (time.time() + ttl, value)


class RedisCache:
    def __init__(self, url: str) -> None:
        self.client = redis.from_url(url, decode_responses=True)

    async def get(self, key: str) -> Any | None:
        payload = await self.client.get(key)
        return json.loads(payload) if payload else None

    async def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        ttl = ttl_seconds or settings.cache_ttl_seconds
        await self.client.set(key, json.dumps(value), ex=ttl)

    async def ping(self) -> bool:
        return bool(await self.client.ping())


cache = RedisCache(settings.redis_url) if settings.redis_url and redis is not None else MemoryCache()
