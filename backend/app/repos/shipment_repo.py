from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from sqlalchemy import desc, select

from app.db.models import ExternalSnapshotRecord, ShipmentAlertRecord, ShipmentDecisionRecord, ShipmentRecord
from app.models import ExternalSnapshot, ShipmentAlert, ShipmentHistory, ShipmentHistoryEntry, ShipmentRequest, ShipmentResponse, ShipmentStatus


class ShipmentRepository:
    def create_shipment(
        self,
        session: Session,
        request: ShipmentRequest,
        normalized_origin: str,
        normalized_destination: str,
    ) -> ShipmentRecord:
        planning_date = None
        if request.planning_date is not None:
            planning_date = datetime.combine(request.planning_date, datetime.min.time())
        record = ShipmentRecord(
            origin=request.origin,
            destination=request.destination,
            normalized_origin=normalized_origin,
            normalized_destination=normalized_destination,
            weight_kg=request.weight_kg,
            volume_cbm=request.volume_cbm,
            max_delivery_days=request.max_delivery_days,
            max_cost_usd=request.max_cost_usd,
            strategy=request.strategy,
            planning_date=planning_date,
        )
        session.add(record)
        session.flush()
        return record

    def create_decision(self, session: Session, shipment_id: str, response: ShipmentResponse) -> ShipmentDecisionRecord:
        record = ShipmentDecisionRecord(
            shipment_id=shipment_id,
            feasible=response.feasible,
            selected_route_json=response.selected_option.model_dump(mode="json"),
            alternatives_json=[route.model_dump(mode="json") for route in response.alternative_routes],
            rejected_routes_json=[route.model_dump(mode="json") for route in response.rejected_routes],
            total_cost_usd=response.total_cost_usd,
            total_duration_days=response.total_duration_days,
            total_risk_score=response.total_risk_score,
            confidence_score=response.confidence_score,
            reasoning=response.reasoning,
            decision_trace_json=response.decision_trace,
        )
        session.add(record)
        session.flush()
        return record

    def create_alert(
        self,
        session: Session,
        shipment_id: str,
        alert_type: str,
        severity: str,
        message: str,
        metadata: dict | None = None,
    ) -> ShipmentAlertRecord:
        dedupe_after = datetime.now(tz=timezone.utc) - timedelta(minutes=30)
        existing = session.execute(
            select(ShipmentAlertRecord)
            .where(ShipmentAlertRecord.shipment_id == shipment_id)
            .where(ShipmentAlertRecord.alert_type == alert_type)
            .where(ShipmentAlertRecord.message == message)
            .where(ShipmentAlertRecord.created_at >= dedupe_after)
            .order_by(desc(ShipmentAlertRecord.created_at))
            .limit(1)
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        record = ShipmentAlertRecord(
            shipment_id=shipment_id,
            alert_type=alert_type,
            severity=severity,
            message=message,
            metadata_json=metadata or {},
        )
        session.add(record)
        session.flush()
        return record

    def create_snapshot(
        self,
        session: Session,
        shipment_id: str,
        snapshot_type: str,
        payload: dict | None = None,
    ) -> ExternalSnapshotRecord:
        record = ExternalSnapshotRecord(
            shipment_id=shipment_id,
            snapshot_type=snapshot_type,
            payload_json=payload or {},
        )
        session.add(record)
        session.flush()
        return record

    def get_status(self, session: Session, shipment_id: str) -> ShipmentStatus | None:
        shipment = session.get(ShipmentRecord, shipment_id)
        if shipment is None:
            return None

        decision = session.execute(
            select(ShipmentDecisionRecord)
            .where(ShipmentDecisionRecord.shipment_id == shipment_id)
            .order_by(desc(ShipmentDecisionRecord.created_at))
            .limit(1)
        ).scalar_one_or_none()
        if decision is None:
            return None

        alerts = session.execute(
            select(ShipmentAlertRecord)
            .where(ShipmentAlertRecord.shipment_id == shipment_id)
            .order_by(desc(ShipmentAlertRecord.created_at))
            .limit(10)
        ).scalars().all()

        selected_option = decision.selected_route_json
        alternative_routes = decision.alternatives_json or []
        return ShipmentStatus(
            shipment_id=shipment.id,
            origin=shipment.origin,
            destination=shipment.destination,
            strategy=shipment.strategy,
            feasible=decision.feasible,
            eta=selected_option["eta"],
            total_cost_usd=decision.total_cost_usd,
            total_duration_days=decision.total_duration_days,
            total_risk_score=decision.total_risk_score,
            confidence_score=decision.confidence_score,
            reasoning=decision.reasoning,
            selected_option=selected_option,
            alternative_routes=alternative_routes,
            alerts=[
                ShipmentAlert(
                    alert_type=alert.alert_type,
                    severity=alert.severity,
                    message=alert.message,
                    created_at=alert.created_at,
                    metadata=alert.metadata_json or {},
                )
                for alert in alerts
            ],
            last_evaluated_at=decision.created_at,
        )

    def get_history(self, session: Session, shipment_id: str) -> ShipmentHistory | None:
        shipment = session.get(ShipmentRecord, shipment_id)
        if shipment is None:
            return None

        decisions = session.execute(
            select(ShipmentDecisionRecord)
            .where(ShipmentDecisionRecord.shipment_id == shipment_id)
            .order_by(desc(ShipmentDecisionRecord.created_at))
            .limit(25)
        ).scalars().all()
        alerts = session.execute(
            select(ShipmentAlertRecord)
            .where(ShipmentAlertRecord.shipment_id == shipment_id)
            .order_by(desc(ShipmentAlertRecord.created_at))
            .limit(25)
        ).scalars().all()
        snapshots = session.execute(
            select(ExternalSnapshotRecord)
            .where(ExternalSnapshotRecord.shipment_id == shipment_id)
            .order_by(desc(ExternalSnapshotRecord.created_at))
            .limit(25)
        ).scalars().all()

        return ShipmentHistory(
            shipment_id=shipment_id,
            decisions=[
                ShipmentHistoryEntry(
                    decision_id=decision.id,
                    selected_route_id=decision.selected_route_json["route_id"],
                    feasible=decision.feasible,
                    eta=decision.selected_route_json["eta"],
                    total_cost_usd=decision.total_cost_usd,
                    total_duration_days=decision.total_duration_days,
                    total_risk_score=decision.total_risk_score,
                    confidence_score=decision.confidence_score,
                    reasoning=decision.reasoning,
                    created_at=decision.created_at,
                )
                for decision in decisions
            ],
            alerts=[
                ShipmentAlert(
                    alert_type=alert.alert_type,
                    severity=alert.severity,
                    message=alert.message,
                    created_at=alert.created_at,
                    metadata=alert.metadata_json or {},
                )
                for alert in alerts
            ],
            snapshots=[
                ExternalSnapshot(
                    snapshot_type=snapshot.snapshot_type,
                    payload=snapshot.payload_json or {},
                    created_at=snapshot.created_at,
                )
                for snapshot in snapshots
            ],
        )

    def list_alerts(self, session: Session, limit: int = 50) -> list[ShipmentAlert]:
        alerts = session.execute(
            select(ShipmentAlertRecord).order_by(desc(ShipmentAlertRecord.created_at)).limit(limit)
        ).scalars().all()
        return [
            ShipmentAlert(
                alert_type=alert.alert_type,
                severity=alert.severity,
                message=alert.message,
                created_at=alert.created_at,
                metadata=alert.metadata_json or {},
            )
            for alert in alerts
        ]

    def list_shipments(self, session: Session, limit: int | None = None) -> list[ShipmentRecord]:
        query = select(ShipmentRecord).order_by(desc(ShipmentRecord.created_at))
        if limit is not None:
            query = query.limit(limit)
        return list(session.execute(query).scalars().all())


shipment_repo = ShipmentRepository()
