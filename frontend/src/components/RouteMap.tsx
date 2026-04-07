import { useMemo } from "react";
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer } from "react-leaflet";
import { RouteLeg } from "../types";

interface RouteMapProps {
  route: RouteLeg[];
}

function collectPoints(route: RouteLeg[]) {
  return route
    .flatMap((leg) => leg.coordinates)
    .filter((point, index, array) => index === 0 || point[0] !== array[index - 1][0] || point[1] !== array[index - 1][1]);
}

export function RouteMap({ route }: RouteMapProps) {
  const points = useMemo(() => collectPoints(route), [route]);
  const center = points[0] ?? [20, 0];

  return (
    <div className="leaflet-shell">
      <MapContainer center={center as [number, number]} zoom={3} scrollWheelZoom={false} className="leaflet-map">
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {route.map((leg) => (
          <Polyline
            key={leg.lane_id}
            positions={leg.coordinates as [number, number][]}
            pathOptions={{
              color: leg.mode === "Air" ? "#38bdf8" : leg.mode === "Sea" ? "#14b8a6" : "#f97316",
              weight: 4
            }}
          />
        ))}
        {points.map((point, index) => (
          <CircleMarker key={`${point[0]}-${point[1]}-${index}`} center={point as [number, number]} radius={7} pathOptions={{ color: "#f8fafc", fillColor: "#0f172a", fillOpacity: 0.9 }}>
            <Popup>
              {index === 0 ? route[0]?.origin : index === points.length - 1 ? route[route.length - 1]?.destination : "Transfer point"}
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}
