from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


Strategy = Literal["balanced", "lowest_cost", "fastest", "strict_sla"]


class ShipmentRequest(BaseModel):
    origin: str = Field(..., min_length=2)
    destination: str = Field(..., min_length=2)
    weight_kg: float = Field(..., gt=0)
    volume_cbm: float = Field(default=1.0, gt=0)
    max_delivery_days: float = Field(..., gt=0)
    max_cost_usd: float = Field(..., gt=0)
    strategy: Strategy = "balanced"
    planning_date: date | None = None
    cost_weight: float | None = Field(default=None, ge=0)
    time_weight: float | None = Field(default=None, ge=0)
    risk_weight: float | None = Field(default=None, ge=0)

    @field_validator("origin", "destination")
    @classmethod
    def trim_locations(cls, value: str) -> str:
        return value.strip()


class CostBreakdown(BaseModel):
    transport_usd: float
    handling_usd: float
    fuel_surcharge_usd: float
    weather_penalty_usd: float
    congestion_penalty_usd: float
    total_usd: float


class ExternalSignal(BaseModel):
    weather_severity: str
    weather_summary: str
    congestion_level: str
    congestion_summary: str
    added_delay_days: float
    added_cost_usd: float
    risk_delta: float


class RouteLeg(BaseModel):
    leg_id: int
    lane_id: str
    mode: str
    origin: str
    destination: str
    carrier: str
    cost_usd: float
    duration_days: float
    distance_km: int
    details: str
    cost_breakdown: CostBreakdown
    external_signals: ExternalSignal
    coordinates: list[list[float]]


class RouteOption(BaseModel):
    route_id: str
    strategy: Strategy
    feasible: bool
    pareto_optimal: bool
    total_cost_usd: float
    total_duration_days: float
    total_risk_score: float
    eta: str
    score: float
    confidence_score: float
    constraint_status: list[str]
    reasoning: list[str]
    rule_hits: list[str] = Field(default_factory=list)
    selected_route: list[RouteLeg]


class RejectedRoute(BaseModel):
    route_id: str
    total_cost_usd: float
    total_duration_days: float
    primary_reason: str
    violations: list[str]
    preview: list[str]


class ShipmentAlert(BaseModel):
    alert_type: str
    severity: str
    message: str
    created_at: datetime
    metadata: dict = Field(default_factory=dict)


class ExternalSnapshot(BaseModel):
    snapshot_type: str
    payload: dict = Field(default_factory=dict)
    created_at: datetime


class ResponseSummary(BaseModel):
    feasible_routes: int
    rejected_routes: int
    pareto_routes: int
    strategy_description: str


class ShipmentResponse(BaseModel):
    shipment_id: str
    requested_at: datetime
    origin: str
    destination: str
    normalized_origin: str
    normalized_destination: str
    weight_kg: float
    volume_cbm: float
    max_delivery_days: float
    max_cost_usd: float
    strategy: Strategy
    feasible: bool
    selected_route: list[RouteLeg]
    total_cost_usd: float
    total_duration_days: float
    total_risk_score: float
    confidence_score: float
    eta: str
    reasoning: str
    decision_trace: list[str]
    selected_option: RouteOption
    alternative_routes: list[RouteOption]
    rejected_routes: list[RejectedRoute]
    summary: ResponseSummary


class LocationOption(BaseModel):
    name: str
    country: str


class HealthResponse(BaseModel):
    status: str
    supported_locations: list[LocationOption]


class ShipmentStatus(BaseModel):
    shipment_id: str
    origin: str
    destination: str
    strategy: Strategy
    feasible: bool
    eta: str
    total_cost_usd: float
    total_duration_days: float
    total_risk_score: float
    confidence_score: float
    reasoning: str
    selected_option: RouteOption
    alternative_routes: list[RouteOption]
    alerts: list[ShipmentAlert]
    last_evaluated_at: datetime


class ShipmentHistoryEntry(BaseModel):
    decision_id: str
    selected_route_id: str
    feasible: bool
    eta: str
    total_cost_usd: float
    total_duration_days: float
    total_risk_score: float
    confidence_score: float
    reasoning: str
    created_at: datetime


class ShipmentHistory(BaseModel):
    shipment_id: str
    decisions: list[ShipmentHistoryEntry]
    alerts: list[ShipmentAlert]
    snapshots: list[ExternalSnapshot]
