export type Strategy = "balanced" | "lowest_cost" | "fastest" | "strict_sla";

export interface LocationOption {
  name: string;
  country: string;
}

export interface CostBreakdown {
  transport_usd: number;
  handling_usd: number;
  fuel_surcharge_usd: number;
  weather_penalty_usd: number;
  congestion_penalty_usd: number;
  total_usd: number;
}

export interface ExternalSignal {
  weather_severity: string;
  weather_summary: string;
  congestion_level: string;
  congestion_summary: string;
  added_delay_days: number;
  added_cost_usd: number;
  risk_delta: number;
}

export interface RouteLeg {
  leg_id: number;
  lane_id: string;
  mode: string;
  origin: string;
  destination: string;
  carrier: string;
  cost_usd: number;
  duration_days: number;
  distance_km: number;
  details: string;
  cost_breakdown: CostBreakdown;
  external_signals: ExternalSignal;
  coordinates: number[][];
}

export interface RouteOption {
  route_id: string;
  strategy: Strategy;
  feasible: boolean;
  pareto_optimal: boolean;
  total_cost_usd: number;
  total_duration_days: number;
  total_risk_score: number;
  eta: string;
  score: number;
  confidence_score: number;
  constraint_status: string[];
  reasoning: string[];
  rule_hits: string[];
  selected_route: RouteLeg[];
}

export interface RejectedRoute {
  route_id: string;
  total_cost_usd: number;
  total_duration_days: number;
  primary_reason: string;
  violations: string[];
  preview: string[];
}

export interface ShipmentResponse {
  shipment_id: string;
  requested_at: string;
  origin: string;
  destination: string;
  normalized_origin: string;
  normalized_destination: string;
  weight_kg: number;
  volume_cbm: number;
  max_delivery_days: number;
  max_cost_usd: number;
  strategy: Strategy;
  feasible: boolean;
  selected_route: RouteLeg[];
  total_cost_usd: number;
  total_duration_days: number;
  total_risk_score: number;
  confidence_score: number;
  eta: string;
  reasoning: string;
  decision_trace: string[];
  selected_option: RouteOption;
  alternative_routes: RouteOption[];
  rejected_routes: RejectedRoute[];
  summary: {
    feasible_routes: number;
    rejected_routes: number;
    pareto_routes: number;
    strategy_description: string;
  };
}

export interface ShipmentFormState {
  origin: string;
  destination: string;
  weight_kg: number;
  volume_cbm: number;
  max_delivery_days: number;
  max_cost_usd: number;
  strategy: Strategy;
  planning_date: string;
  cost_weight?: number;
  time_weight?: number;
  risk_weight?: number;
}

export interface ShipmentAlert {
  alert_type: string;
  severity: string;
  message: string;
  created_at: string;
  metadata: Record<string, unknown>;
}

export interface ShipmentStatus {
  shipment_id: string;
  origin: string;
  destination: string;
  strategy: Strategy;
  feasible: boolean;
  eta: string;
  total_cost_usd: number;
  total_duration_days: number;
  total_risk_score: number;
  confidence_score: number;
  reasoning: string;
  selected_option: RouteOption;
  alternative_routes: RouteOption[];
  alerts: ShipmentAlert[];
  last_evaluated_at: string;
}
