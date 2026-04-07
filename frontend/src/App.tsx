import { FormEvent, useEffect, useMemo, useState } from "react";
import { fetchLocations, fetchShipmentStatus, orchestrateShipment } from "./api";
import { RouteMap } from "./components/RouteMap";
import { TradeoffSlider } from "./components/TradeoffSlider";
import { LocationOption, RouteLeg, RouteOption, ShipmentFormState, ShipmentResponse, ShipmentStatus, Strategy } from "./types";

const initialForm: ShipmentFormState = {
  origin: "Dubai",
  destination: "Rotterdam",
  weight_kg: 500,
  volume_cbm: 3,
  max_delivery_days: 5,
  max_cost_usd: 4000,
  strategy: "balanced",
  planning_date: "2026-04-07",
  cost_weight: 0.4,
  time_weight: 0.4,
  risk_weight: 0.2
};

const strategyLabels: Record<Strategy, string> = {
  balanced: "Balanced",
  lowest_cost: "Lowest Cost",
  fastest: "Fastest",
  strict_sla: "Strict SLA"
};

function formatCurrency(value: number): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(value);
}

function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short"
  }).format(new Date(value));
}

function RouteTimeline({ route }: { route: RouteLeg[] }) {
  return (
    <div className="timeline">
      {route.map((leg) => (
        <div key={leg.lane_id} className={`timeline-leg mode-${leg.mode.toLowerCase()}`}>
          <span className="mode-chip">{leg.mode}</span>
          <div>
            <strong>{leg.origin}</strong>
            <p>{leg.destination}</p>
          </div>
          <div className="timeline-meta">
            <span>{formatCurrency(leg.cost_usd)}</span>
            <span>{leg.duration_days.toFixed(1)} days</span>
          </div>
        </div>
      ))}
    </div>
  );
}

function TradeoffBars({ option }: { option: RouteOption }) {
  const costWidth = Math.min(100, (option.total_cost_usd / 5000) * 100);
  const timeWidth = Math.min(100, (option.total_duration_days / 12) * 100);
  const riskWidth = Math.min(100, (option.total_risk_score / 12) * 100);
  return (
    <div className="tradeoff-bars">
      {[
        ["Cost", costWidth, "cost"],
        ["Time", timeWidth, "time"],
        ["Risk", riskWidth, "risk"]
      ].map(([label, width, css]) => (
        <div key={label}>
          <label>{label}</label>
          <div className="bar-shell">
            <div className={`bar-fill ${css}`} style={{ width: `${width}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}

function RouteOptionCard({ option, title, emphasized = false }: { option: RouteOption; title: string; emphasized?: boolean }) {
  return (
    <article className={`route-card ${emphasized ? "is-selected" : ""}`}>
      <div className="route-card-head">
        <div>
          <p className="eyebrow">{title}</p>
          <h3>{option.route_id}</h3>
        </div>
        <div className="route-badges">
          {option.pareto_optimal && <span className="badge">Pareto Optimal</span>}
          <span className={`badge ${option.feasible ? "success" : "warning"}`}>{option.feasible ? "Feasible" : "Fallback"}</span>
        </div>
      </div>
      <div className="route-metrics">
        <div><span>Cost</span><strong>{formatCurrency(option.total_cost_usd)}</strong></div>
        <div><span>Duration</span><strong>{option.total_duration_days.toFixed(1)} days</strong></div>
        <div><span>ETA</span><strong>{option.eta}</strong></div>
        <div><span>Confidence</span><strong>{Math.round(option.confidence_score * 100)}%</strong></div>
      </div>
      <TradeoffBars option={option} />
      <RouteTimeline route={option.selected_route} />
      <div className="bullet-stack">{option.reasoning.map((reason) => <p key={reason}>{reason}</p>)}</div>
      <div className="bullet-stack muted">{option.rule_hits.map((item) => <p key={item}>{item}</p>)}</div>
      <div className="bullet-stack muted">{option.constraint_status.map((item) => <p key={item}>{item}</p>)}</div>
    </article>
  );
}

export default function App() {
  const [locations, setLocations] = useState<LocationOption[]>([]);
  const [form, setForm] = useState<ShipmentFormState>(initialForm);
  const [tradeoff, setTradeoff] = useState(50);
  const [result, setResult] = useState<ShipmentResponse | null>(null);
  const [shipmentStatus, setShipmentStatus] = useState<ShipmentStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchLocations().then(setLocations).catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    const costWeight = Number((0.8 * (tradeoff / 100)).toFixed(2));
    const timeWeight = Number((0.8 - costWeight).toFixed(2));
    setForm((current) => ({
      ...current,
      cost_weight: costWeight,
      time_weight: timeWeight,
      risk_weight: 0.2
    }));
  }, [tradeoff]);

  useEffect(() => {
    if (!result?.shipment_id) {
      return;
    }
    const poll = async () => {
      try {
        setShipmentStatus(await fetchShipmentStatus(result.shipment_id));
      } catch {
        // Keep last known result if polling fails.
      }
    };
    poll();
    const interval = window.setInterval(poll, 15000);
    return () => window.clearInterval(interval);
  }, [result?.shipment_id]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const response = await orchestrateShipment(form);
      setResult(response);
      setShipmentStatus(null);
    } catch (err) {
      setResult(null);
      setShipmentStatus(null);
      setError(err instanceof Error ? err.message : "Unable to orchestrate shipment.");
    } finally {
      setLoading(false);
    }
  }

  const displayedStatus = shipmentStatus ?? (result
    ? {
        shipment_id: result.shipment_id,
        origin: result.origin,
        destination: result.destination,
        strategy: result.strategy,
        feasible: result.feasible,
        eta: result.eta,
        total_cost_usd: result.total_cost_usd,
        total_duration_days: result.total_duration_days,
        total_risk_score: result.total_risk_score,
        confidence_score: result.confidence_score,
        reasoning: result.reasoning,
        selected_option: result.selected_option,
        alternative_routes: result.alternative_routes,
        alerts: [],
        last_evaluated_at: result.requested_at
      }
    : null);

  const allOptions = displayedStatus
    ? [displayedStatus.selected_option, ...displayedStatus.alternative_routes]
    : [];

  const tradeoffLabel = useMemo(() => {
    if (tradeoff < 35) return "Speed priority";
    if (tradeoff > 65) return "Cost priority";
    return "Balanced";
  }, [tradeoff]);

  return (
    <div className="app-shell">
      <header className="hero">
        <div className="hero-copy">
          <p className="eyebrow">Multimodal Logistics Decision Engine</p>
          <h1>Intelligent Shipment Orchestration Agent</h1>
          <p className="hero-text">
            Evaluate air, sea, and road routes against SLA, budget, congestion, and weather. The planner now stores
            shipments, supports live status polling, and exposes a cost-vs-speed trade-off control.
          </p>
        </div>
        <div className="hero-metrics">
          <div><span>Supported cities</span><strong>{locations.length || "..."}</strong></div>
          <div><span>Decision mode</span><strong>{tradeoffLabel}</strong></div>
          <div><span>Live status</span><strong>{displayedStatus ? "Polling" : "Idle"}</strong></div>
        </div>
      </header>

      <main className="dashboard">
        <section className="panel form-panel">
          <div className="panel-head">
            <div><p className="eyebrow">Planner Input</p><h2>Shipment brief</h2></div>
            <button type="button" className="ghost-button" onClick={() => { setForm(initialForm); setTradeoff(50); }}>Load sample</button>
          </div>
          <form onSubmit={handleSubmit} className="shipment-form">
            <label>Origin<input list="locations" value={form.origin} onChange={(event) => setForm({ ...form, origin: event.target.value })} /></label>
            <label>Destination<input list="locations" value={form.destination} onChange={(event) => setForm({ ...form, destination: event.target.value })} /></label>
            <label>Weight (kg)<input type="number" min="1" value={form.weight_kg} onChange={(event) => setForm({ ...form, weight_kg: Number(event.target.value) })} /></label>
            <label>Volume (cbm)<input type="number" step="0.1" min="0.1" value={form.volume_cbm} onChange={(event) => setForm({ ...form, volume_cbm: Number(event.target.value) })} /></label>
            <label>Max delivery days<input type="number" step="0.1" min="0.1" value={form.max_delivery_days} onChange={(event) => setForm({ ...form, max_delivery_days: Number(event.target.value) })} /></label>
            <label>Max cost (USD)<input type="number" min="100" value={form.max_cost_usd} onChange={(event) => setForm({ ...form, max_cost_usd: Number(event.target.value) })} /></label>
            <label>
              Strategy
              <select value={form.strategy} onChange={(event) => setForm({ ...form, strategy: event.target.value as Strategy })}>
                {Object.entries(strategyLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
            <label>Planning date<input type="date" value={form.planning_date} onChange={(event) => setForm({ ...form, planning_date: event.target.value })} /></label>
            <div className="form-span">
              <TradeoffSlider value={tradeoff} onChange={setTradeoff} />
            </div>
            <button type="submit" className="primary-button" disabled={loading}>{loading ? "Evaluating routes..." : "Orchestrate shipment"}</button>
          </form>
          <datalist id="locations">{locations.map((location) => <option key={location.name} value={location.name}>{location.country}</option>)}</datalist>
          {error && <p className="error-banner">{error}</p>}
        </section>

        <section className="panel results-panel">
          <div className="panel-head">
            <div><p className="eyebrow">Decision Output</p><h2>Recommendation</h2></div>
            {displayedStatus && (
              <div className="result-pill">
                <span>{displayedStatus.feasible ? "Feasible plan" : "Fallback plan"}</span>
                <strong>{displayedStatus.shipment_id}</strong>
              </div>
            )}
          </div>
          {!displayedStatus && !loading && <div className="empty-state"><h3>Run the planner to see route options</h3><p>The selected route, Pareto alternatives, shipment status, and reasoning trace will appear here.</p></div>}
          {displayedStatus && (
            <>
              <div className="summary-grid">
                <div><span>Total cost</span><strong>{formatCurrency(displayedStatus.total_cost_usd)}</strong></div>
                <div><span>Transit time</span><strong>{displayedStatus.total_duration_days.toFixed(1)} days</strong></div>
                <div><span>ETA</span><strong>{displayedStatus.eta}</strong></div>
                <div><span>Confidence</span><strong>{Math.round(displayedStatus.confidence_score * 100)}%</strong></div>
              </div>
              <p className="result-reasoning">{displayedStatus.reasoning}</p>
              <RouteMap route={displayedStatus.selected_option.selected_route} />
              {displayedStatus.alerts.length > 0 && (
                <section className="alert-stack">
                  {displayedStatus.alerts.map((alert) => (
                    <div key={`${alert.alert_type}-${alert.created_at}`} className={`alert-banner ${alert.severity}`}>
                      <strong>{alert.alert_type}</strong>
                      <span>{alert.message}</span>
                      <small>{formatDateTime(alert.created_at)}</small>
                    </div>
                  ))}
                </section>
              )}
              <RouteOptionCard option={displayedStatus.selected_option} title="Selected Route" emphasized />
              {displayedStatus.alternative_routes.length > 0 && (
                <section className="subsection">
                  <div className="panel-head compact"><div><p className="eyebrow">Trade-off Frontier</p><h3>Alternative routes</h3></div></div>
                  <div className="route-grid">{displayedStatus.alternative_routes.map((option) => <RouteOptionCard key={option.route_id} option={option} title="Alternative" />)}</div>
                </section>
              )}
              {result && (
                <section className="trace-grid">
                  <article className="trace-card">
                    <p className="eyebrow">Reasoning Trace</p>
                    <h3>Why this route won</h3>
                    <div className="bullet-stack">{result.decision_trace.map((step) => <p key={step}>{step}</p>)}</div>
                  </article>
                  <article className="trace-card">
                    <p className="eyebrow">Monitoring</p>
                    <h3>Shipment status</h3>
                    <div className="bullet-stack muted">
                      <p>Last evaluated: {formatDateTime(displayedStatus.last_evaluated_at)}</p>
                      <p>Shipment ID: {displayedStatus.shipment_id}</p>
                      <p>Polling interval: 15 seconds</p>
                    </div>
                  </article>
                </section>
              )}
            </>
          )}
        </section>
      </main>

      {allOptions.length > 0 && <footer className="footer-note"><p>{result?.summary.strategy_description ?? "Stored shipment status is active."}</p></footer>}
    </div>
  );
}
