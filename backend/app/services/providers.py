from __future__ import annotations

from dataclasses import dataclass

from app.data.network import Lane, LogisticsNetwork
from app.integrations.aisstream import aisstream_client
from app.integrations.openrouteservice import openrouteservice_client
from app.integrations.openweather import openweather_client


@dataclass(frozen=True)
class WeatherSignal:
    severity: str
    summary: str
    delay_days: float
    cost_multiplier: float
    risk_delta: float
    source: str


@dataclass(frozen=True)
class CongestionSignal:
    level: str
    summary: str
    delay_days: float
    cost_multiplier: float
    risk_delta: float
    source: str


class WeatherProvider:
    def __init__(self, network: LogisticsNetwork) -> None:
        self.network = network

    async def get_signal(self, lane: Lane) -> WeatherSignal:
        origin_node = self.network.nodes[lane.origin]
        destination_node = self.network.nodes[lane.destination]
        origin_conditions = await openweather_client.get_conditions(origin_node.lat, origin_node.lon)
        destination_conditions = await openweather_client.get_conditions(destination_node.lat, destination_node.lon)
        scored_origin = openweather_client.score_conditions(origin_conditions)
        scored_destination = openweather_client.score_conditions(destination_conditions)
        source_conditions = origin_conditions if scored_origin[1] >= scored_destination[1] else destination_conditions
        severity, delay_days, risk_delta = scored_origin if scored_origin[1] >= scored_destination[1] else scored_destination
        mode_factor = {"Air": 1.0, "Sea": 1.35, "Road": 0.8}[lane.mode]
        return WeatherSignal(
            severity=severity,
            summary=source_conditions["summary"],
            delay_days=round(delay_days * mode_factor, 2),
            cost_multiplier=round((0.02 if severity == "watch" else 0.06 if severity == "severe" else 0.0) * mode_factor, 3),
            risk_delta=round(risk_delta * mode_factor, 2),
            source=source_conditions["source"],
        )


class CongestionProvider:
    def __init__(self, network: LogisticsNetwork) -> None:
        self.network = network

    async def get_signal(self, lane: Lane) -> CongestionSignal:
        origin_node = self.network.nodes[lane.origin]
        destination_node = self.network.nodes[lane.destination]
        if lane.mode == "Road":
            route = await openrouteservice_client.get_road_route(
                (origin_node.lat, origin_node.lon),
                (destination_node.lat, destination_node.lon),
            )
            duration_days = max(route["duration_days"] - lane.base_duration_days, 0.0)
            level = "high" if duration_days > 0.4 else "medium" if duration_days > 0.15 else "low"
            risk_delta = 1.2 if level == "high" else 0.6 if level == "medium" else 0.2
            cost_multiplier = 0.05 if level == "high" else 0.02 if level == "medium" else 0.0
            return CongestionSignal(
                level=level,
                summary=f"Road routing refreshed via {route['source']}.",
                delay_days=round(duration_days, 2),
                cost_multiplier=cost_multiplier,
                risk_delta=risk_delta,
                source=route["source"],
            )

        if lane.mode == "Sea":
            maritime_signal = await aisstream_client.get_port_activity(
                (origin_node.lat, origin_node.lon),
                (destination_node.lat, destination_node.lon),
            )
            return CongestionSignal(
                level=maritime_signal["level"],
                summary=maritime_signal["summary"],
                delay_days=maritime_signal["delay_days"],
                cost_multiplier=maritime_signal["cost_multiplier"],
                risk_delta=maritime_signal["risk_delta"],
                source=maritime_signal["source"],
            )

        return CongestionSignal(
            level="low",
            summary="Airside congestion remains low for this candidate route.",
            delay_days=0.1,
            cost_multiplier=0.0,
            risk_delta=0.2,
            source="static-air",
        )
