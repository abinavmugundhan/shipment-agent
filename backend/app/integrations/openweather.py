from __future__ import annotations

import math

import httpx

from app.config import settings
from app.core.cache import cache
from app.core.metrics import metrics


class OpenWeatherClient:
    BASE_URL = "https://api.openweathermap.org/data/2.5/weather"

    async def get_conditions(self, lat: float, lon: float) -> dict:
        cache_key = f"weather:{round(lat, 2)}:{round(lon, 2)}"
        cached = await cache.get(cache_key)
        if cached is not None:
            metrics.increment("openweather_cache_hits_total")
            return cached

        if not settings.openweather_api_key:
            fallback = self._fallback_conditions(lat, lon)
            await cache.set(cache_key, fallback)
            metrics.increment("openweather_fallback_total")
            return fallback

        params = {
            "lat": lat,
            "lon": lon,
            "appid": settings.openweather_api_key,
            "units": "metric",
        }
        try:
            async with httpx.AsyncClient(timeout=settings.api_timeout_seconds) as client:
                response = await client.get(self.BASE_URL, params=params)
                response.raise_for_status()
                payload = response.json()
        except Exception:
            stale = await cache.get(cache_key)
            if stale is not None:
                metrics.increment("openweather_stale_cache_total")
                return stale
            metrics.increment("openweather_fallback_total")
            return self._fallback_conditions(lat, lon)

        normalized = {
            "summary": payload.get("weather", [{}])[0].get("description", "clear conditions"),
            "weather_code": payload.get("weather", [{}])[0].get("id", 800),
            "wind_speed": float(payload.get("wind", {}).get("speed", 0.0)),
            "temperature_c": float(payload.get("main", {}).get("temp", 20.0)),
            "source": "openweather",
        }
        await cache.set(cache_key, normalized)
        metrics.increment("openweather_requests_total")
        return normalized

    @staticmethod
    def score_conditions(payload: dict) -> tuple[str, float, float]:
        code = int(payload.get("weather_code", 800))
        wind = float(payload.get("wind_speed", 0.0))
        delay = 0.0
        risk = 0.2
        severity = "clear"
        if 200 <= code < 600:
            severity = "watch"
            delay += 0.2
            risk += 0.5
        if code >= 600:
            severity = "severe"
            delay += 0.5
            risk += 0.9
        if wind >= 12:
            severity = "severe"
            delay += 0.3
            risk += 0.7
        elif wind >= 8:
            severity = "watch"
            delay += 0.1
            risk += 0.3
        return severity, round(delay, 2), round(risk, 2)

    @staticmethod
    def _fallback_conditions(lat: float, lon: float) -> dict:
        variation = abs(math.sin(lat) + math.cos(lon))
        return {
            "summary": "estimated local conditions",
            "weather_code": 800 if variation < 1.0 else 500,
            "wind_speed": round(3.0 + (variation * 2), 2),
            "temperature_c": 22.0,
            "source": "fallback",
        }


openweather_client = OpenWeatherClient()
