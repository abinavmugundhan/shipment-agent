from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from app.core.metrics import metrics
from app.db.models import ShipmentRecord
from app.db.session import session_scope
from app.models import ShipmentRequest
from app.repos.shipment_repo import shipment_repo
from app.services.orchestrator import ShipmentOrchestrator
from app.services.notifier import notifier


logger = logging.getLogger("shipment-jobs")


def _adaptive_weights(shipment: ShipmentRecord, previous_status) -> tuple[float, float, float]:
    cost_weight = 0.4
    time_weight = 0.4
    risk_weight = 0.2
    if previous_status is None:
        return cost_weight, time_weight, risk_weight

    if previous_status.total_duration_days > shipment.max_delivery_days * 0.9:
        time_weight += 0.15
        cost_weight -= 0.1
    if previous_status.total_cost_usd > shipment.max_cost_usd * 0.95:
        cost_weight += 0.1
        time_weight -= 0.05
    if previous_status.total_risk_score > 6:
        risk_weight += 0.1
        cost_weight -= 0.05
        time_weight -= 0.05

    total = cost_weight + time_weight + risk_weight
    return round(cost_weight / total, 2), round(time_weight / total, 2), round(risk_weight / total, 2)


def recompute_route(shipment_id: str) -> dict:
    with session_scope() as session:
        shipment = session.get(ShipmentRecord, shipment_id)
        if shipment is None:
            metrics.increment("monitor_missing_shipments_total")
            return {"status": "missing", "shipment_id": shipment_id}
        previous_status = shipment_repo.get_status(session, shipment_id)
        cost_weight, time_weight, risk_weight = _adaptive_weights(shipment, previous_status)
        request = ShipmentRequest(
            origin=shipment.origin,
            destination=shipment.destination,
            weight_kg=float(shipment.weight_kg),
            volume_cbm=float(shipment.volume_cbm),
            max_delivery_days=shipment.max_delivery_days,
            max_cost_usd=shipment.max_cost_usd,
            strategy=shipment.strategy,
            cost_weight=cost_weight,
            time_weight=time_weight,
            risk_weight=risk_weight,
        )
        shipment_repo.create_snapshot(
            session,
            shipment_id,
            "monitor_input",
            {
                "recorded_at": datetime.now(tz=timezone.utc).isoformat(),
                "adaptive_weights": {
                    "cost_weight": cost_weight,
                    "time_weight": time_weight,
                    "risk_weight": risk_weight,
                },
                "previous_eta": previous_status.eta if previous_status else None,
            },
        )

    response = asyncio.run(ShipmentOrchestrator().orchestrate(request, shipment_id=shipment_id))
    metrics.increment("route_recomputations_total")
    with session_scope() as session:
        shipment_repo.create_snapshot(
            session,
            shipment_id,
            "decision_output",
            {
                "recorded_at": datetime.now(tz=timezone.utc).isoformat(),
                "selected_route_id": response.selected_option.route_id,
                "eta": response.eta,
                "confidence_score": response.confidence_score,
                "feasible": response.feasible,
                "legs": [
                    {
                        "lane_id": leg.lane_id,
                        "mode": leg.mode,
                        "carrier": leg.carrier,
                        "weather_severity": leg.external_signals.weather_severity,
                        "congestion_level": leg.external_signals.congestion_level,
                    }
                    for leg in response.selected_route
                ],
            },
        )
    logger.info(
        "Recomputed shipment route shipment_id=%s feasible=%s eta=%s confidence=%.2f",
        shipment_id,
        response.feasible,
        response.eta,
        response.confidence_score,
    )
    return {
        "status": "ok",
        "shipment_id": shipment_id,
        "feasible": response.feasible,
        "eta": response.eta,
        "confidence_score": response.confidence_score,
    }


def detect_anomaly(shipment_id: str) -> dict:
    with session_scope() as session:
        shipment = session.get(ShipmentRecord, shipment_id)
        if shipment is None:
            metrics.increment("monitor_missing_shipments_total")
            return {"status": "missing", "shipment_id": shipment_id}

        history = shipment_repo.get_history(session, shipment_id)
        if history is None or len(history.decisions) < 2:
            return {"status": "ok", "shipment_id": shipment_id, "alerts_created": 0}

        latest = history.decisions[0]
        previous = history.decisions[1]
        alerts_created = 0

        if latest.eta != previous.eta:
            emit_alert(
                shipment_id,
                "eta_change",
                "warning",
                f"ETA changed from {previous.eta} to {latest.eta}.",
                {"previous_eta": previous.eta, "new_eta": latest.eta},
            )
            alerts_created += 1

        latest_route_id = latest.selected_route_id
        previous_route_id = previous.selected_route_id
        if latest_route_id and previous_route_id and latest_route_id != previous_route_id:
            emit_alert(
                shipment_id,
                "reroute_recommended",
                "warning",
                f"Best route changed from {previous_route_id} to {latest_route_id}.",
                {"previous_route_id": previous_route_id, "new_route_id": latest_route_id},
            )
            metrics.increment("reroutes_detected_total")
            alerts_created += 1

        if previous.feasible and not latest.feasible:
            emit_alert(
                shipment_id,
                "sla_risk",
                "critical",
                "Shipment is no longer feasible under current constraints.",
                {"reasoning": latest.reasoning},
            )
            alerts_created += 1

        if latest.total_duration_days > shipment.max_delivery_days * 0.9 and latest.feasible:
            emit_alert(
                shipment_id,
                "sla_watch",
                "warning",
                f"Shipment is within 10% of the SLA threshold with ETA {latest.eta}.",
                {"sla_days": shipment.max_delivery_days, "projected_days": latest.total_duration_days},
            )
            alerts_created += 1

        if latest.total_cost_usd > shipment.max_cost_usd:
            emit_alert(
                shipment_id,
                "cost_spike",
                "warning",
                f"Projected cost rose above budget to {latest.total_cost_usd:.2f}.",
                {"budget": shipment.max_cost_usd, "projected_cost": latest.total_cost_usd},
            )
            alerts_created += 1

        if latest.confidence_score < 0.55:
            emit_alert(
                shipment_id,
                "confidence_drop",
                "warning",
                "Confidence in the current best route dropped below the autonomous threshold.",
                {"confidence_score": latest.confidence_score},
            )
            alerts_created += 1

    return {"status": "ok", "shipment_id": shipment_id, "alerts_created": alerts_created}


def emit_alert(
    shipment_id: str,
    alert_type: str,
    severity: str,
    message: str,
    metadata: dict | None = None,
) -> dict:
    with session_scope() as session:
        shipment_repo.create_alert(session, shipment_id, alert_type, severity, message, metadata)
    notifier.notify_alert(shipment_id, alert_type, severity, message, metadata)
    metrics.increment("alerts_emitted_total")
    logger.warning(
        "Autonomous alert shipment_id=%s type=%s severity=%s message=%s",
        shipment_id,
        alert_type,
        severity,
        message,
    )
    return {"status": "ok", "shipment_id": shipment_id, "alert_type": alert_type}


def monitor_shipment(shipment_id: str) -> dict:
    try:
        recompute_result = recompute_route(shipment_id)
        anomaly_result = detect_anomaly(shipment_id)
        metrics.increment("monitor_cycles_total")
        return {
            "status": recompute_result["status"],
            "shipment_id": shipment_id,
            "recompute": recompute_result,
            "anomaly": anomaly_result,
        }
    except Exception:
        metrics.increment("monitor_failures_total")
        raise
