from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


class NodeRecord(Base):
    __tablename__ = "nodes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    code: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    country: Mapped[str | None] = mapped_column(String(128), nullable=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    outgoing_lanes: Mapped[list["LaneRecord"]] = relationship(
        back_populates="origin_node",
        foreign_keys="LaneRecord.origin_node_id",
    )
    incoming_lanes: Mapped[list["LaneRecord"]] = relationship(
        back_populates="destination_node",
        foreign_keys="LaneRecord.destination_node_id",
    )


class LaneRecord(Base):
    __tablename__ = "lanes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    origin_node_id: Mapped[str] = mapped_column(ForeignKey("nodes.id"), nullable=False)
    destination_node_id: Mapped[str] = mapped_column(ForeignKey("nodes.id"), nullable=False)
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    carrier: Mapped[str] = mapped_column(String(128), nullable=False)
    distance_km: Mapped[int] = mapped_column(nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    base_duration_days: Mapped[float] = mapped_column(Float, nullable=False)
    base_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    variable_cost_per_kg: Mapped[float] = mapped_column(Float, nullable=False)
    handling_fee_usd: Mapped[float] = mapped_column(Float, nullable=False)
    fuel_surcharge_rate: Mapped[float] = mapped_column(Float, nullable=False)
    max_weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False)
    schedule_json: Mapped[dict] = mapped_column("schedule", JSON, default=dict)
    restrictions_json: Mapped[dict] = mapped_column("restrictions", JSON, default=dict)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSON, default=dict)

    origin_node: Mapped[NodeRecord] = relationship(back_populates="outgoing_lanes", foreign_keys=[origin_node_id])
    destination_node: Mapped[NodeRecord] = relationship(back_populates="incoming_lanes", foreign_keys=[destination_node_id])


class ShipmentRecord(Base):
    __tablename__ = "shipments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    origin: Mapped[str] = mapped_column(String(255), nullable=False)
    destination: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_origin: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_destination: Mapped[str] = mapped_column(String(255), nullable=False)
    weight_kg: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    volume_cbm: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    max_delivery_days: Mapped[float] = mapped_column(Float, nullable=False)
    max_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    strategy: Mapped[str] = mapped_column(String(32), nullable=False)
    planning_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ShipmentDecisionRecord(Base):
    __tablename__ = "shipment_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), nullable=False)
    feasible: Mapped[bool] = mapped_column(Boolean, nullable=False)
    selected_route_json: Mapped[dict] = mapped_column("selected_route", JSON, default=dict)
    alternatives_json: Mapped[list] = mapped_column("alternatives", JSON, default=list)
    rejected_routes_json: Mapped[list] = mapped_column("rejected_routes", JSON, default=list)
    total_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    total_duration_days: Mapped[float] = mapped_column(Float, nullable=False)
    total_risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    reasoning: Mapped[str] = mapped_column(Text, nullable=False)
    decision_trace_json: Mapped[list] = mapped_column("decision_trace", JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ShipmentAlertRecord(Base):
    __tablename__ = "shipment_alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), nullable=False)
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="info")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ExternalSnapshotRecord(Base):
    __tablename__ = "external_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), nullable=False)
    snapshot_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[dict] = mapped_column("payload", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
