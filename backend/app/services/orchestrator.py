from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from app.core.metrics import metrics
from app.db.session import session_scope
from app.models import RejectedRoute, ResponseSummary, ShipmentRequest, ShipmentResponse
from app.repos.network_repo import network_repo
from app.repos.shipment_repo import shipment_repo
from app.services.optimizer import RouteOptimizer


class ShipmentOrchestrator:
    async def orchestrate(self, request: ShipmentRequest, shipment_id: str | None = None) -> ShipmentResponse:
        started_at = perf_counter()
        metrics.increment("orchestration_requests_total")
        with session_scope() as session:
            runtime = network_repo.load_runtime_network(session).network
            origin_node = runtime.resolve_city(request.origin)
            destination_node = runtime.resolve_city(request.destination)
            optimizer = RouteOptimizer(runtime)
            paths = optimizer.enumerate_paths(origin_node.id, destination_node.id, max_candidates=8)
            if not paths:
                raise ValueError("No network path exists between the selected locations.")

            evaluated = await asyncio.gather(
                *[
                    optimizer.evaluate_path(route_id=f"route-{index + 1}", path=path, request=request)
                    for index, path in enumerate(paths)
                ]
            )
            optimizer.compute_pareto(evaluated)
            optimizer.score_routes(evaluated, request)

            feasible_routes = [route for route in evaluated if route.feasible]
            rejected_routes = [route for route in evaluated if not route.feasible]
            if feasible_routes:
                ranked = sorted(
                    feasible_routes,
                    key=lambda route: (route.score, route.total_cost_usd, route.total_duration_days, route.total_risk_score),
                )
                selected = ranked[0]
                alternatives = ranked[1:4]
                feasible = True
                high_level_reasoning = (
                    f"Selected {selected.route_id} because it satisfies hard constraints and ranked best under the "
                    f"active scoring strategy."
                )
            else:
                ranked = sorted(
                    evaluated,
                    key=lambda route: (
                        len(route.violations),
                        max(route.total_duration_days - request.max_delivery_days, 0),
                        max(route.total_cost_usd - request.max_cost_usd, 0),
                        route.score,
                    ),
                )
                selected = ranked[0]
                alternatives = ranked[1:4]
                feasible = False
                high_level_reasoning = (
                    "No route satisfied all hard constraints. Returning the closest fallback option so planners can "
                    "inspect the trade-off and adjust SLA, budget, or weights."
                )

            decision_trace = [
                f"Loaded {len(runtime.nodes)} nodes and {len(runtime.lanes)} active directional lanes from the database.",
                f"Enumerated {len(paths)} candidate routes using k-shortest path search.",
                f"{len(feasible_routes)} routes satisfied hard constraints and {len(rejected_routes)} were rejected.",
                f"{sum(1 for route in evaluated if route.pareto_optimal)} routes remained on the Pareto frontier.",
                optimizer.strategy_description(request),
                f"{selected.route_id} achieved the best aggregate score of {selected.score}.",
            ]

            persisted_shipment_id = shipment_id
            if persisted_shipment_id is None:
                shipment = shipment_repo.create_shipment(session, request, origin_node.label, destination_node.label)
                persisted_shipment_id = shipment.id

            response = ShipmentResponse(
                shipment_id=persisted_shipment_id or f"SHIP-{uuid4().hex[:8].upper()}",
                requested_at=datetime.now(tz=timezone.utc),
                origin=request.origin,
                destination=request.destination,
                normalized_origin=origin_node.label,
                normalized_destination=destination_node.label,
                weight_kg=request.weight_kg,
                volume_cbm=request.volume_cbm,
                max_delivery_days=request.max_delivery_days,
                max_cost_usd=request.max_cost_usd,
                strategy=request.strategy,
                feasible=feasible,
                selected_route=selected.legs,
                total_cost_usd=selected.total_cost_usd,
                total_duration_days=selected.total_duration_days,
                total_risk_score=selected.total_risk_score,
                confidence_score=selected.confidence_score,
                eta=selected.eta,
                reasoning=high_level_reasoning,
                decision_trace=decision_trace,
                selected_option=optimizer.to_route_option(selected, request),
                alternative_routes=[optimizer.to_route_option(route, request) for route in alternatives],
                rejected_routes=[
                    RejectedRoute(
                        route_id=route.route_id,
                        total_cost_usd=route.total_cost_usd,
                        total_duration_days=route.total_duration_days,
                        primary_reason=route.violations[0],
                        violations=route.violations,
                        preview=[f"{leg.origin} -> {leg.destination} ({leg.mode})" for leg in route.legs],
                    )
                    for route in rejected_routes[:5]
                ],
                summary=ResponseSummary(
                    feasible_routes=len(feasible_routes),
                    rejected_routes=len(rejected_routes),
                    pareto_routes=sum(1 for route in evaluated if route.pareto_optimal),
                    strategy_description=optimizer.strategy_description(request),
                ),
            )

            shipment_repo.create_decision(session, persisted_shipment_id, response)
            metrics.observe("orchestration_latency_seconds", perf_counter() - started_at)
            metrics.increment("orchestration_success_total")
            metrics.set_gauge("active_feasible_shipments", float(len(feasible_routes)))
            return response


orchestrator = ShipmentOrchestrator()
