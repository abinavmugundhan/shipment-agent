from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Iterable

import networkx as nx

from app.data.network import Lane, LogisticsNetwork
from app.integrations.openrouteservice import openrouteservice_client
from app.models import CostBreakdown, ExternalSignal, RouteLeg, RouteOption, ShipmentRequest
from app.services.pricing import pricing_service
from app.services.providers import CongestionProvider, WeatherProvider


@dataclass
class EvaluatedRoute:
    route_id: str
    legs: list[RouteLeg]
    total_cost_usd: float
    total_duration_days: float
    total_risk_score: float
    eta: str
    feasible: bool
    violations: list[str]
    rule_hits: list[str]
    reasoning: list[str]
    confidence_score: float
    pareto_optimal: bool = False
    score: float = 0.0


@dataclass
class CandidatePath:
    node_ids: list[str]
    lanes: list[Lane] = field(default_factory=list)


class RouteOptimizer:
    def __init__(self, network_instance: LogisticsNetwork) -> None:
        self.network = network_instance
        self.weather_provider = WeatherProvider(self.network)
        self.congestion_provider = CongestionProvider(self.network)

    def enumerate_paths(self, origin_id: str, destination_id: str, max_candidates: int = 8) -> list[list[Lane]]:
        graph = nx.DiGraph()
        lane_lookup: dict[tuple[str, str], Lane] = {}
        for lane in self.network.lanes:
            edge_key = (lane.origin, lane.destination)
            edge_weight = lane.base_duration_days + (lane.base_cost_usd / 2500)
            current = graph.get_edge_data(lane.origin, lane.destination)
            if current and current["weight"] <= edge_weight:
                continue
            graph.add_edge(lane.origin, lane.destination, weight=edge_weight)
            lane_lookup[edge_key] = lane

        if not graph.has_node(origin_id) or not graph.has_node(destination_id):
            return []

        try:
            path_iterator = nx.shortest_simple_paths(graph, origin_id, destination_id, weight="weight")
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return []

        results: list[list[Lane]] = []
        for node_path in path_iterator:
            lanes = [lane_lookup[(node_path[index], node_path[index + 1])] for index in range(len(node_path) - 1)]
            results.append(lanes)
            if len(results) >= max_candidates:
                break
        return results

    async def _build_leg(self, leg_index: int, lane: Lane, request: ShipmentRequest) -> tuple[RouteLeg, float, float, list[str]]:
        weather, congestion = await asyncio.gather(
            self.weather_provider.get_signal(lane),
            self.congestion_provider.get_signal(lane),
        )
        pricing = pricing_service.quote(
            lane,
            weight_kg=request.weight_kg,
            volume_cbm=request.volume_cbm,
            weather_multiplier=weather.cost_multiplier,
            congestion_multiplier=congestion.cost_multiplier,
        )
        origin_node = self.network.nodes[lane.origin]
        destination_node = self.network.nodes[lane.destination]
        duration_days = round(lane.base_duration_days + weather.delay_days + congestion.delay_days, 2)
        coordinates = [[origin_node.lat, origin_node.lon], [destination_node.lat, destination_node.lon]]
        confidence = 0.85 if weather.source == "openweather" else 0.6
        confidence = min(confidence, 0.9 if congestion.source == "openrouteservice" else 0.7)
        rule_hits = []
        if lane.mode == "Road":
            route = await openrouteservice_client.get_road_route((origin_node.lat, origin_node.lon), (destination_node.lat, destination_node.lon))
            coordinates = route["geometry"]
            duration_days = max(duration_days, route["duration_days"])
            rule_hits.append(f"Road ETA refreshed from {route['source']}.")
            confidence = min(0.95, confidence + (0.15 if route["source"] == "openrouteservice" else 0.0))
        if weather.severity != "clear":
            rule_hits.append(f"Weather severity {weather.severity} added {weather.delay_days} day(s) delay.")
        if congestion.level != "low":
            rule_hits.append(f"Congestion level {congestion.level} added {congestion.delay_days} day(s) delay.")

        risk_score = round(weather.risk_delta + congestion.risk_delta + {"Air": 0.35, "Sea": 0.75, "Road": 0.25}[lane.mode], 2)
        detail_parts = [lane.notes]
        if weather.summary:
            detail_parts.append(f"Weather: {weather.summary}.")
        if congestion.summary:
            detail_parts.append(f"Congestion: {congestion.summary}.")

        leg = RouteLeg(
            leg_id=leg_index,
            lane_id=lane.id,
            mode=lane.mode,
            origin=origin_node.label,
            destination=destination_node.label,
            carrier=lane.carrier,
            cost_usd=pricing["total_usd"],
            duration_days=round(duration_days, 2),
            distance_km=lane.distance_km,
            details=" ".join(detail_parts),
            cost_breakdown=CostBreakdown(**pricing),
            external_signals=ExternalSignal(
                weather_severity=weather.severity,
                weather_summary=weather.summary,
                congestion_level=congestion.level,
                congestion_summary=congestion.summary,
                added_delay_days=round(weather.delay_days + congestion.delay_days, 2),
                added_cost_usd=round(pricing["weather_penalty_usd"] + pricing["congestion_penalty_usd"], 2),
                risk_delta=risk_score,
            ),
            coordinates=coordinates,
        )
        return leg, risk_score, confidence, rule_hits

    async def evaluate_path(self, route_id: str, path: list[Lane], request: ShipmentRequest) -> EvaluatedRoute:
        leg_results = await asyncio.gather(*[self._build_leg(index + 1, lane, request) for index, lane in enumerate(path)])
        legs = [leg for leg, _risk, _confidence, _rules in leg_results]
        total_cost = round(sum(leg.cost_usd for leg in legs), 2)
        total_duration = round(sum(leg.duration_days for leg in legs), 2)
        total_risk = round(sum(risk for _leg, risk, _confidence, _rules in leg_results), 2)
        confidence_score = round(sum(conf for _leg, _risk, conf, _rules in leg_results) / max(len(leg_results), 1), 2)
        planning_date = request.planning_date or date.today()
        eta = (planning_date + timedelta(days=math.ceil(total_duration))).isoformat()

        violations: list[str] = []
        rule_hits: list[str] = []
        reasoning: list[str] = []
        for _leg, _risk, _confidence, rules in leg_results:
            rule_hits.extend(rules)

        for lane in path:
            if lane.max_weight_kg is not None and request.weight_kg > lane.max_weight_kg:
                violations.append(
                    f"Weight exceeds lane capacity for {lane.id} by {round(request.weight_kg - lane.max_weight_kg, 2)} kg."
                )
        if any(lane.max_weight_kg is not None for lane in path) and not any("Weight exceeds" in violation for violation in violations):
            reasoning.append("Carrier capacity checks passed for all selected lanes.")
        if total_duration > request.max_delivery_days:
            violations.append(f"SLA exceeded by {round(total_duration - request.max_delivery_days, 2)} days.")
        else:
            reasoning.append(f"Met SLA with {round(request.max_delivery_days - total_duration, 2)} days of slack.")

        if total_cost > request.max_cost_usd:
            violations.append(f"Budget exceeded by ${round(total_cost - request.max_cost_usd, 2)}.")
        else:
            reasoning.append(f"Stayed within budget with ${round(request.max_cost_usd - total_cost, 2)} remaining.")

        if total_risk >= 8:
            reasoning.append("Route carries high operational risk and was heavily penalized.")
        elif total_risk >= 5:
            reasoning.append("Route has manageable risk with moderate disruption buffers.")
        else:
            reasoning.append("Route risk remains low relative to other available paths.")

        transfer_count = max(len(legs) - 1, 0)
        if transfer_count > 0:
            rule_hits.append(f"Transfer count: {transfer_count}.")
            reasoning.append(f"Route includes {transfer_count} transfer(s), which affects reliability and handling.")

        for leg in legs:
            if leg.mode == "Air" and request.max_delivery_days <= 5:
                reasoning.append(f"{leg.origin} to {leg.destination} uses air freight to protect the delivery window.")
                break

        return EvaluatedRoute(
            route_id=route_id,
            legs=legs,
            total_cost_usd=total_cost,
            total_duration_days=total_duration,
            total_risk_score=total_risk,
            eta=eta,
            feasible=not violations,
            violations=violations,
            rule_hits=rule_hits,
            reasoning=reasoning,
            confidence_score=confidence_score,
        )

    @staticmethod
    def _normalize(values: Iterable[float]) -> dict[float, float]:
        values = list(values)
        minimum = min(values)
        maximum = max(values)
        if math.isclose(minimum, maximum):
            return {value: 0.5 for value in values}
        return {value: (value - minimum) / (maximum - minimum) for value in values}

    @staticmethod
    def _strategy_weights(request: ShipmentRequest) -> tuple[float, float, float]:
        if request.cost_weight is not None and request.time_weight is not None and request.risk_weight is not None:
            total = request.cost_weight + request.time_weight + request.risk_weight
            if total > 0:
                return (
                    request.cost_weight / total,
                    request.time_weight / total,
                    request.risk_weight / total,
                )
        return {
            "balanced": (0.45, 0.35, 0.20),
            "lowest_cost": (0.60, 0.20, 0.20),
            "fastest": (0.20, 0.60, 0.20),
            "strict_sla": (0.15, 0.65, 0.20),
        }[request.strategy]

    @staticmethod
    def compute_pareto(routes: list[EvaluatedRoute]) -> None:
        for candidate in routes:
            dominated = False
            for other in routes:
                if other.route_id == candidate.route_id:
                    continue
                cheaper_or_equal = other.total_cost_usd <= candidate.total_cost_usd
                faster_or_equal = other.total_duration_days <= candidate.total_duration_days
                strictly_better = (
                    other.total_cost_usd < candidate.total_cost_usd
                    or other.total_duration_days < candidate.total_duration_days
                )
                if cheaper_or_equal and faster_or_equal and strictly_better:
                    dominated = True
                    break
            candidate.pareto_optimal = not dominated

    def score_routes(self, routes: list[EvaluatedRoute], request: ShipmentRequest) -> None:
        if not routes:
            return
        cost_norm = self._normalize(route.total_cost_usd for route in routes)
        time_norm = self._normalize(route.total_duration_days for route in routes)
        risk_norm = self._normalize(route.total_risk_score for route in routes)
        cost_weight, time_weight, risk_weight = self._strategy_weights(request)
        for route in routes:
            route.score = round(
                (cost_weight * cost_norm[route.total_cost_usd])
                + (time_weight * time_norm[route.total_duration_days])
                + (risk_weight * risk_norm[route.total_risk_score]),
                4,
            )

    @staticmethod
    def strategy_description(request: ShipmentRequest) -> str:
        if request.cost_weight is not None and request.time_weight is not None and request.risk_weight is not None:
            return "Custom weights are active for cost, time, and risk trade-off scoring."
        return {
            "balanced": "Balanced strategy favors efficient cost, time, and operational risk.",
            "lowest_cost": "Lowest cost strategy prioritizes price once hard constraints are satisfied.",
            "fastest": "Fastest strategy prioritizes transit time while still considering cost and risk.",
            "strict_sla": "Strict SLA strategy aggressively favors on-time delivery confidence.",
        }[request.strategy]

    def to_route_option(self, route: EvaluatedRoute, request: ShipmentRequest) -> RouteOption:
        return RouteOption(
            route_id=route.route_id,
            strategy=request.strategy,
            feasible=route.feasible,
            pareto_optimal=route.pareto_optimal,
            total_cost_usd=route.total_cost_usd,
            total_duration_days=route.total_duration_days,
            total_risk_score=route.total_risk_score,
            eta=route.eta,
            score=route.score,
            confidence_score=route.confidence_score,
            constraint_status=route.violations if route.violations else ["Meets SLA and budget constraints."],
            reasoning=route.reasoning,
            rule_hits=route.rule_hits,
            selected_route=route.legs,
        )
