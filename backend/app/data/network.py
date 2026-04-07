from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List


@dataclass(frozen=True)
class Node:
    id: str
    label: str
    kind: str
    country: str
    lat: float
    lon: float
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class Lane:
    id: str
    origin: str
    destination: str
    mode: str
    carrier: str
    distance_km: int
    base_duration_days: float
    base_cost_usd: float
    variable_cost_per_kg: float
    handling_fee_usd: float
    fuel_surcharge_rate: float
    notes: str
    max_weight_kg: float | None = None


def _nodes() -> List[Node]:
    return [
        Node("city_dubai", "Dubai", "city", "UAE", 25.2048, 55.2708, ("dubai", "dubai city")),
        Node(
            "airport_dxb",
            "Dubai International Airport (DXB)",
            "airport",
            "UAE",
            25.2532,
            55.3657,
            ("dxb", "dubai airport", "dubai international airport"),
        ),
        Node("port_jebel_ali", "Jebel Ali Port", "port", "UAE", 25.0111, 55.0614, ("jebel ali", "jebel ali port")),
        Node("city_rotterdam", "Rotterdam", "city", "Netherlands", 51.9244, 4.4777, ("rotterdam", "rotterdam city")),
        Node("port_rotterdam", "Rotterdam Port", "port", "Netherlands", 51.9475, 4.1380, ("rtm", "rotterdam port")),
        Node(
            "airport_ams",
            "Amsterdam Airport Schiphol (AMS)",
            "airport",
            "Netherlands",
            52.3105,
            4.7683,
            ("ams", "schiphol", "amsterdam airport", "amsterdam airport schiphol"),
        ),
        Node("city_frankfurt", "Frankfurt", "city", "Germany", 50.1109, 8.6821, ("frankfurt", "frankfurt city")),
        Node("airport_fra", "Frankfurt Airport (FRA)", "airport", "Germany", 50.0379, 8.5622, ("fra", "frankfurt airport")),
        Node("city_hamburg", "Hamburg", "city", "Germany", 53.5511, 9.9937, ("hamburg", "hamburg city")),
        Node("port_hamburg", "Hamburg Port", "port", "Germany", 53.5461, 9.9661, ("hamburg port", "port of hamburg")),
        Node("city_singapore", "Singapore", "city", "Singapore", 1.3521, 103.8198, ("singapore", "singapore city")),
        Node(
            "airport_sin",
            "Singapore Changi Airport (SIN)",
            "airport",
            "Singapore",
            1.3644,
            103.9915,
            ("sin", "changi", "changi airport", "singapore airport"),
        ),
        Node("port_singapore", "Singapore Port", "port", "Singapore", 1.2644, 103.8223, ("singapore port",)),
        Node("city_mumbai", "Mumbai", "city", "India", 19.0760, 72.8777, ("mumbai", "bombay", "mumbai city")),
        Node("airport_bom", "Mumbai Airport (BOM)", "airport", "India", 19.0896, 72.8656, ("bom", "mumbai airport")),
        Node("port_nhava_sheva", "Nhava Sheva Port", "port", "India", 18.9498, 72.9523, ("nhava sheva", "jnpt")),
    ]


def _base_lanes() -> List[Lane]:
    return [
        Lane("road-dubai-dxb", "city_dubai", "airport_dxb", "Road", "DHL Freight", 32, 0.2, 55, 0.06, 18, 0.08, "Road transfer from shipper to airport."),
        Lane("road-dubai-jebel", "city_dubai", "port_jebel_ali", "Road", "Maersk Inland", 42, 0.25, 70, 0.07, 22, 0.08, "Road drayage from shipper to seaport."),
        Lane("road-rotterdam-city", "port_rotterdam", "city_rotterdam", "Road", "DHL Freight", 25, 0.2, 48, 0.05, 16, 0.08, "Final mile from port to consignee."),
        Lane("road-ams-rotterdam", "airport_ams", "city_rotterdam", "Road", "DHL Freight", 70, 0.9, 95, 0.11, 24, 0.09, "Cross-dock and road delivery from Schiphol."),
        Lane("road-fra-rotterdam", "airport_fra", "city_rotterdam", "Road", "DB Schenker Road", 430, 1.4, 215, 0.2, 28, 0.1, "Road haul from Frankfurt into the Netherlands."),
        Lane("road-hamburg-rotterdam", "port_hamburg", "city_rotterdam", "Road", "DB Schenker Road", 465, 1.5, 225, 0.18, 28, 0.1, "Trucking leg from Hamburg to Rotterdam."),
        Lane("road-frankfurt-fra", "city_frankfurt", "airport_fra", "Road", "DHL Freight", 18, 0.15, 40, 0.05, 16, 0.08, "Road feed into Frankfurt airport."),
        Lane("road-hamburg-port", "city_hamburg", "port_hamburg", "Road", "DHL Freight", 15, 0.15, 40, 0.05, 16, 0.08, "Road feed into Hamburg port."),
        Lane("road-singapore-air", "city_singapore", "airport_sin", "Road", "DHL Freight", 22, 0.15, 42, 0.05, 16, 0.08, "Road feed into Singapore airport."),
        Lane("road-singapore-port", "city_singapore", "port_singapore", "Road", "PSA Inland", 15, 0.15, 38, 0.05, 16, 0.08, "Road feed into Singapore port."),
        Lane("road-mumbai-bom", "city_mumbai", "airport_bom", "Road", "Blue Dart", 18, 0.15, 42, 0.05, 16, 0.08, "Road feed into Mumbai airport."),
        Lane("road-mumbai-port", "city_mumbai", "port_nhava_sheva", "Road", "Blue Dart", 35, 0.2, 50, 0.06, 18, 0.08, "Road drayage to Nhava Sheva."),
        Lane("air-dxb-ams", "airport_dxb", "airport_ams", "Air", "Emirates SkyCargo", 5170, 1.2, 680, 2.85, 135, 0.11, "Direct wide-body cargo flight with minimal transshipment."),
        Lane("air-dxb-fra", "airport_dxb", "airport_fra", "Air", "Lufthansa Cargo", 4840, 1.1, 620, 2.5, 130, 0.11, "Daily cargo service into continental Europe."),
        Lane("air-dxb-sin", "airport_dxb", "airport_sin", "Air", "Singapore Airlines Cargo", 5840, 1.3, 750, 2.95, 140, 0.11, "Long-haul air service into Southeast Asia."),
        Lane("air-bom-fra", "airport_bom", "airport_fra", "Air", "Lufthansa Cargo", 6560, 1.6, 780, 2.7, 145, 0.11, "Long-haul air service from India into Frankfurt."),
        Lane("air-sin-ams", "airport_sin", "airport_ams", "Air", "KLM Cargo", 10510, 1.8, 980, 3.05, 155, 0.12, "Intercontinental air route with premium uplift."),
        Lane("sea-jebel-rotterdam", "port_jebel_ali", "port_rotterdam", "Sea", "Maersk", 11800, 8.2, 420, 1.25, 120, 0.09, "Direct ocean freight service into Rotterdam."),
        Lane("sea-jebel-hamburg", "port_jebel_ali", "port_hamburg", "Sea", "Hapag-Lloyd", 11500, 7.8, 400, 1.18, 118, 0.09, "Ocean freight service into Hamburg."),
        Lane("sea-jebel-singapore", "port_jebel_ali", "port_singapore", "Sea", "Maersk", 5850, 4.4, 280, 0.95, 100, 0.08, "Regional ocean service between the Gulf and Singapore."),
        Lane("sea-singapore-rotterdam", "port_singapore", "port_rotterdam", "Sea", "MSC", 15400, 11.0, 510, 1.15, 130, 0.09, "Long-haul ocean route from Singapore to Rotterdam."),
        Lane("sea-singapore-hamburg", "port_singapore", "port_hamburg", "Sea", "ONE", 15100, 10.5, 500, 1.12, 128, 0.09, "Long-haul ocean route from Singapore to Hamburg."),
        Lane("sea-nhava-rotterdam", "port_nhava_sheva", "port_rotterdam", "Sea", "MSC", 10150, 7.6, 360, 1.05, 115, 0.09, "Ocean service from India into Rotterdam."),
    ]


class LogisticsNetwork:
    def __init__(self) -> None:
        self.nodes: Dict[str, Node] = {node.id: node for node in _nodes()}
        self.lanes: List[Lane] = []
        self._add_lanes_with_reverse(_base_lanes())
        self.alias_lookup = self._build_alias_lookup()
        self.adjacency: Dict[str, List[Lane]] = {}
        for lane in self.lanes:
            self.adjacency.setdefault(lane.origin, []).append(lane)

    def _add_lanes_with_reverse(self, lanes: Iterable[Lane]) -> None:
        for lane in lanes:
            self.lanes.append(lane)
            self.lanes.append(
                Lane(
                    f"{lane.id}-rev",
                    lane.destination,
                    lane.origin,
                    lane.mode,
                    lane.carrier,
                    lane.distance_km,
                    lane.base_duration_days,
                    lane.base_cost_usd,
                    lane.variable_cost_per_kg,
                    lane.handling_fee_usd,
                    lane.fuel_surcharge_rate,
                    lane.notes,
                )
            )

    def _build_alias_lookup(self) -> Dict[str, str]:
        lookup: Dict[str, str] = {}
        for node in self.nodes.values():
            if node.kind != "city":
                continue
            lookup[node.label.lower()] = node.id
            for alias in node.aliases:
                lookup[alias.lower()] = node.id
        return lookup

    def resolve_city(self, raw_name: str) -> Node:
        key = raw_name.strip().lower()
        node_id = self.alias_lookup.get(key)
        if not node_id:
            supported = ", ".join(sorted(node.label for node in self.nodes.values() if node.kind == "city"))
            raise ValueError(f"Unsupported location '{raw_name}'. Supported city inputs: {supported}.")
        return self.nodes[node_id]

    def supported_cities(self) -> List[Node]:
        return sorted((node for node in self.nodes.values() if node.kind == "city"), key=lambda node: node.label)


network = LogisticsNetwork()
