from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.network import Lane, LogisticsNetwork, Node, _base_lanes, _nodes
from app.db.models import LaneRecord, NodeRecord


@dataclass
class RuntimeNetwork:
    network: LogisticsNetwork
    legacy_loaded: bool = False


class NetworkRepository:
    def seed_if_empty(self, session: Session) -> bool:
        existing = session.scalar(select(NodeRecord.id).limit(1))
        if existing:
            return False

        legacy_nodes = {node.id: node for node in _nodes()}
        for node in legacy_nodes.values():
            session.add(
                NodeRecord(
                    id=node.id,
                    code=node.id,
                    name=node.label,
                    kind=node.kind,
                    country=node.country,
                    lat=node.lat,
                    lon=node.lon,
                    aliases=list(node.aliases),
                    metadata_json={},
                )
            )

        for lane in _base_lanes():
            session.add(
                LaneRecord(
                    id=lane.id,
                    origin_node_id=lane.origin,
                    destination_node_id=lane.destination,
                    mode=lane.mode,
                    carrier=lane.carrier,
                    distance_km=lane.distance_km,
                    active=True,
                    base_duration_days=lane.base_duration_days,
                    base_cost_usd=lane.base_cost_usd,
                    variable_cost_per_kg=lane.variable_cost_per_kg,
                    handling_fee_usd=lane.handling_fee_usd,
                    fuel_surcharge_rate=lane.fuel_surcharge_rate,
                    max_weight_kg=25000.0 if lane.mode != "Air" else 5000.0,
                    notes=lane.notes,
                    schedule_json={},
                    restrictions_json={},
                    metadata_json={},
                )
            )
        session.flush()
        return True

    def load_runtime_network(self, session: Session) -> RuntimeNetwork:
        nodes = session.execute(select(NodeRecord)).scalars().all()
        lanes = session.execute(select(LaneRecord).where(LaneRecord.active.is_(True))).scalars().all()
        runtime = LogisticsNetwork.__new__(LogisticsNetwork)
        runtime.nodes = {node.id: self._to_node(node) for node in nodes}
        runtime.lanes = [self._to_lane(lane) for lane in lanes]
        runtime.alias_lookup = self._build_alias_lookup(runtime.nodes.values())
        runtime.adjacency = {}
        for lane in runtime.lanes:
            runtime.adjacency.setdefault(lane.origin, []).append(lane)
        return RuntimeNetwork(network=runtime)

    def supported_cities(self, session: Session) -> list[Node]:
        nodes = session.execute(select(NodeRecord).where(NodeRecord.kind == "city")).scalars().all()
        return sorted((self._to_node(node) for node in nodes), key=lambda node: node.label)

    def resolve_city(self, session: Session, raw_name: str) -> Node:
        runtime = self.load_runtime_network(session).network
        return runtime.resolve_city(raw_name)

    @staticmethod
    def _to_node(node: NodeRecord) -> Node:
        return Node(
            id=node.id,
            label=node.name,
            kind=node.kind,
            country=node.country or "",
            lat=node.lat,
            lon=node.lon,
            aliases=tuple(node.aliases or []),
        )

    @staticmethod
    def _to_lane(lane: LaneRecord) -> Lane:
        return Lane(
            id=lane.id,
            origin=lane.origin_node_id,
            destination=lane.destination_node_id,
            mode=lane.mode,
            carrier=lane.carrier,
            distance_km=lane.distance_km,
            base_duration_days=lane.base_duration_days,
            base_cost_usd=lane.base_cost_usd,
            variable_cost_per_kg=lane.variable_cost_per_kg,
            handling_fee_usd=lane.handling_fee_usd,
            fuel_surcharge_rate=lane.fuel_surcharge_rate,
            notes=lane.notes,
            max_weight_kg=lane.max_weight_kg,
        )

    @staticmethod
    def _build_alias_lookup(nodes: Iterable[Node]) -> Dict[str, str]:
        lookup: Dict[str, str] = {}
        for node in nodes:
            if node.kind != "city":
                continue
            lookup[node.label.lower()] = node.id
            for alias in node.aliases:
                lookup[alias.lower()] = node.id
        return lookup


network_repo = NetworkRepository()
