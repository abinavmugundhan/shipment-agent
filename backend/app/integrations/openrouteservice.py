from __future__ import annotations

import math

import httpx

from app.config import settings
from app.core.cache import cache
from app.core.metrics import metrics


class OpenRouteServiceClient:
    BASE_URL = "https://api.openrouteservice.org/v2/directions/driving-car/geojson"

    async def get_road_route(self, origin: tuple[float, float], destination: tuple[float, float]) -> dict:
        cache_key = f"ors:{round(origin[0], 3)}:{round(origin[1], 3)}:{round(destination[0], 3)}:{round(destination[1], 3)}"
        cached = await cache.get(cache_key)
        if cached is not None:
            metrics.increment("openrouteservice_cache_hits_total")
            return cached

        if not settings.openrouteservice_api_key:
            fallback = self._fallback(origin, destination)
            await cache.set(cache_key, fallback)
            metrics.increment("openrouteservice_fallback_total")
            return fallback

        headers = {
            "Authorization": settings.openrouteservice_api_key,
            "Content-Type": "application/json",
        }
        body = {
            "coordinates": [
                [origin[1], origin[0]],
                [destination[1], destination[0]],
            ]
        }
        try:
            async with httpx.AsyncClient(timeout=settings.api_timeout_seconds) as client:
                response = await client.post(self.BASE_URL, headers=headers, json=body)
                response.raise_for_status()
                payload = response.json()
        except Exception:
            stale = await cache.get(cache_key)
            if stale is not None:
                metrics.increment("openrouteservice_stale_cache_total")
                return stale
            metrics.increment("openrouteservice_fallback_total")
            return self._fallback(origin, destination)

        feature = payload.get("features", [{}])[0]
        summary = feature.get("properties", {}).get("summary", {})
        coords = feature.get("geometry", {}).get("coordinates") or []
        normalized = {
            "distance_km": round(float(summary.get("distance", 0.0)) / 1000, 2),
            "duration_days": round(float(summary.get("duration", 0.0)) / 86400, 2),
            "geometry": [[lat, lon] for lon, lat in coords] if coords else [[origin[0], origin[1]], [destination[0], destination[1]]],
            "source": "openrouteservice",
        }
        await cache.set(cache_key, normalized)
        metrics.increment("openrouteservice_requests_total")
        return normalized

    @staticmethod
    def _fallback(origin: tuple[float, float], destination: tuple[float, float]) -> dict:
        distance_km = _haversine_km(origin[0], origin[1], destination[0], destination[1]) * 1.15
        return {
            "distance_km": round(distance_km, 2),
            "duration_days": round(distance_km / 650, 2),
            "geometry": [[origin[0], origin[1]], [destination[0], destination[1]]],
            "source": "fallback",
        }


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2) ** 2
    )
    return 2 * radius * math.atan2(math.sqrt(a), math.sqrt(1 - a))


openrouteservice_client = OpenRouteServiceClient()
