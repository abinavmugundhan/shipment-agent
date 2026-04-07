from __future__ import annotations

import logging

import httpx

from app.config import settings
from app.core.metrics import metrics


logger = logging.getLogger("shipment-notifier")


class NotificationService:
    def notify_alert(self, shipment_id: str, alert_type: str, severity: str, message: str, metadata: dict | None = None) -> None:
        payload = {
            "shipment_id": shipment_id,
            "alert_type": alert_type,
            "severity": severity,
            "message": message,
            "metadata": metadata or {},
            "email_to": settings.alert_email_to,
        }

        logger.warning(
            "Simulated email alert email_to=%s shipment_id=%s type=%s severity=%s message=%s",
            settings.alert_email_to,
            shipment_id,
            alert_type,
            severity,
            message,
        )
        metrics.increment("alerts_notified_total")

        if not settings.alert_webhook_url:
            return

        try:
            response = httpx.post(settings.alert_webhook_url, json=payload, timeout=settings.api_timeout_seconds)
            response.raise_for_status()
            metrics.increment("alert_webhook_success_total")
        except Exception as exc:  # pragma: no cover
            metrics.increment("alert_webhook_failure_total")
            logger.warning("Alert webhook failed shipment_id=%s error=%s", shipment_id, exc)


notifier = NotificationService()
