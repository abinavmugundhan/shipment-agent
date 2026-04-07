import { LocationOption, ShipmentFormState, ShipmentResponse, ShipmentStatus } from "./types";

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json"
    },
    ...init
  });

  if (!response.ok) {
    const payload = await response.json().catch(() => ({ detail: "Unexpected server error." }));
    throw new Error(payload.detail ?? "Unexpected server error.");
  }

  return response.json() as Promise<T>;
}

export function fetchLocations(): Promise<LocationOption[]> {
  return request<LocationOption[]>("/locations");
}

export function orchestrateShipment(payload: ShipmentFormState): Promise<ShipmentResponse> {
  return request<ShipmentResponse>("/orchestrate_shipment", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function fetchShipmentStatus(shipmentId: string): Promise<ShipmentStatus> {
  return request<ShipmentStatus>(`/shipments/${shipmentId}`);
}
