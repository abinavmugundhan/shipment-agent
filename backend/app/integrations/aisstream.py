from __future__ import annotations

import asyncio
import json

from app.config import settings
from app.core.cache import cache
from app.core.metrics import metrics

try:
    import websockets
except Exception:  # pragma: no cover - optional until installed
    websockets = None


class AisStreamClient:
    WS_URL = "wss://stream.aisstream.io/v0/stream"

    async def get_port_activity(self, origin: tuple[float, float], destination: tuple[float, float]) -> dict:
        cache_key = f"ais:{round(origin[0], 2)}:{round(origin[1], 2)}:{round(destination[0], 2)}:{round(destination[1], 2)}"
        cached = await cache.get(cache_key)
        if cached is not None:
            metrics.increment("aisstream_cache_hits_total")
            return cached

        if not settings.aisstream_api_key or websockets is None:
            fallback = self._fallback()
            await cache.set(cache_key, fallback)
            metrics.increment("aisstream_fallback_total")
            return fallback

        try:
            async with asyncio.timeout(min(settings.api_timeout_seconds, 6.0)):
                async with websockets.connect(self.WS_URL, open_timeout=settings.api_timeout_seconds) as websocket:
                    await websocket.send(
                        json.dumps(
                            {
                                "APIKey": settings.aisstream_api_key,
                                "BoundingBoxes": [
                                    self._bounding_box(origin),
                                    self._bounding_box(destination),
                                ],
                                "FilterMessageTypes": ["PositionReport"],
                            }
                        )
                    )
                    samples = await self._collect_samples(websocket)
        except Exception:
            stale = await cache.get(cache_key)
            if stale is not None:
                metrics.increment("aisstream_stale_cache_total")
                return stale
            metrics.increment("aisstream_fallback_total")
            return self._fallback()

        normalized = self._normalize(samples)
        await cache.set(cache_key, normalized)
        metrics.increment("aisstream_requests_total")
        return normalized

    async def _collect_samples(self, websocket) -> list[dict]:
        samples: list[dict] = []
        deadline = asyncio.get_running_loop().time() + min(settings.api_timeout_seconds, 4.0)
        while asyncio.get_running_loop().time() < deadline and len(samples) < 25:
            timeout = max(0.25, deadline - asyncio.get_running_loop().time())
            try:
                raw_message = await asyncio.wait_for(websocket.recv(), timeout=timeout)
            except asyncio.TimeoutError:
                break
            payload = json.loads(raw_message)
            message = payload.get("Message", {}).get("PositionReport")
            if message:
                samples.append(message)
        return samples

    @staticmethod
    def _bounding_box(coords: tuple[float, float], delta: float = 0.25) -> list[list[float]]:
        lat, lon = coords
        return [[lat - delta, lon - delta], [lat + delta, lon + delta]]

    @staticmethod
    def _normalize(samples: list[dict]) -> dict:
        vessel_count = len(samples)
        average_speed = round(
            sum(float(sample.get("Sog", 0.0)) for sample in samples) / vessel_count,
            2,
        ) if vessel_count else 0.0
        if vessel_count >= 12:
            level = "high"
            delay_days = 0.8
            cost_multiplier = 0.06
            risk_delta = 1.6
        elif vessel_count >= 6:
            level = "medium"
            delay_days = 0.4
            cost_multiplier = 0.03
            risk_delta = 0.9
        else:
            level = "low"
            delay_days = 0.15
            cost_multiplier = 0.01
            risk_delta = 0.3
        return {
            "level": level,
            "vessel_count": vessel_count,
            "average_speed_knots": average_speed,
            "delay_days": delay_days,
            "cost_multiplier": cost_multiplier,
            "risk_delta": risk_delta,
            "summary": f"AISStream sampled {vessel_count} vessel position reports near the sea corridor.",
            "source": "aisstream",
        }

    @staticmethod
    def _fallback() -> dict:
        return {
            "level": "medium",
            "vessel_count": 0,
            "average_speed_knots": 0.0,
            "delay_days": 0.35,
            "cost_multiplier": 0.03,
            "risk_delta": 0.8,
            "summary": "Fallback maritime congestion heuristic was used.",
            "source": "fallback",
        }


aisstream_client = AisStreamClient()
