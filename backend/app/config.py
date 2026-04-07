from __future__ import annotations

import os
from dataclasses import dataclass


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("SHIPMENT_APP_NAME", "Intelligent Shipment Orchestration Agent")
    frontend_origin: str = os.getenv("SHIPMENT_FRONTEND_ORIGIN", "http://localhost:5173")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./shipment.db")
    redis_url: str = os.getenv("REDIS_URL", "")
    openweather_api_key: str = os.getenv("OPENWEATHER_API_KEY", "")
    openrouteservice_api_key: str = os.getenv("OPENROUTESERVICE_API_KEY", "")
    aisstream_api_key: str = os.getenv("AISSTREAM_API_KEY", "")
    alert_webhook_url: str = os.getenv("ALERT_WEBHOOK_URL", "")
    alert_email_to: str = os.getenv("ALERT_EMAIL_TO", "ops@demo.local")
    api_timeout_seconds: float = float(os.getenv("API_TIMEOUT_SECONDS", "10"))
    cache_ttl_seconds: int = int(os.getenv("CACHE_TTL_SECONDS", "600"))
    auto_seed_network: bool = _as_bool(os.getenv("AUTO_SEED_NETWORK"), True)
    autonomous_loop_enabled: bool = _as_bool(os.getenv("AUTONOMOUS_LOOP_ENABLED"), True)
    monitor_interval_seconds: int = int(os.getenv("MONITOR_INTERVAL_SECONDS", "300"))
    monitor_batch_size: int = int(os.getenv("MONITOR_BATCH_SIZE", "100"))
    environment: str = os.getenv("ENVIRONMENT", "development")


settings = Settings()
