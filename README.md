# Intelligent Shipment Orchestration Agent

This project now evolves the original demo into a production-like autonomous shipment agent: a FastAPI backend, a React frontend, DB-backed network storage, Redis-ready caching, real OpenWeather, OpenRouteService, and AISStream-ready adapters, a directional-lane optimizer, and autonomous monitoring jobs that continuously re-evaluate stored shipments.

## What is included

- FastAPI backend with `POST /orchestrate_shipment`, `GET /locations`, and `GET /health`
- Multimodal network seeded into the database on startup for local development
- Route enumeration across directional air, sea, and road legs using k-shortest path search
- Rule engine for SLA, budget, weather, congestion, Pareto frontier detection, weighted scoring, and confidence
- React dashboard with shipment input, Leaflet route map, trade-off slider, live shipment polling, alternatives, and a reasoning trace
- Redis/job queue scaffolding for shipment monitoring
- Autonomous monitor loop that periodically recomputes routes, stores signal snapshots, and emits alerts
- Standalone scheduler service for deployment, plus Prometheus-style `/metrics`
- Shipment status, history, alerts, and external snapshot persistence
- Docker support for local full-stack startup with Postgres and Redis
- Backend tests for the main orchestration flow

## Project structure

- `backend/app/main.py`: FastAPI entrypoint
- `backend/app/services/orchestrator.py`: top-level orchestration flow
- `backend/app/services/optimizer.py`: k-shortest path search, scoring, Pareto analysis
- `backend/app/integrations/openweather.py`: weather adapter with fallback and caching
- `backend/app/integrations/openrouteservice.py`: road-route adapter with fallback and caching
- `backend/app/integrations/aisstream.py`: maritime activity adapter with fallback and caching
- `backend/app/repos/network_repo.py`: DB-backed network loading and seeding
- `backend/app/repos/shipment_repo.py`: shipment state, history, alert, and snapshot persistence
- `backend/app/db/models.py`: database schema
- `backend/app/worker/agent.py`: autonomous scheduler loop
- `backend/app/worker/jobs.py`: recompute, anomaly detection, and alert generation
- `backend/app/worker/runner.py`: standalone scheduler process entrypoint
- `backend/app/core/metrics.py`: in-memory metrics registry with `/metrics` export
- `backend/app/services/notifier.py`: webhook/email simulation for autonomous alerts
- `backend/app/data/network.py`: legacy seed data used to bootstrap the DB
- `frontend/src/App.tsx`: dashboard UI
- `frontend/src/components/RouteMap.tsx`: interactive Leaflet map
- `frontend/src/components/TradeoffSlider.tsx`: cost-vs-speed input

## Run locally

### Backend

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

By default the backend uses `sqlite:///./shipment.db` for fast local startup. For Postgres, set `DATABASE_URL`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Run tests

```bash
cd backend
python -m unittest discover -s tests -v
```

## Docker

```bash
docker compose up --build
```

Then open `http://localhost:4173` for the UI or `http://localhost:8000/docs` for the API docs.

The scheduler service runs the continuous autonomous loop. The worker consumes queued monitoring jobs. The backend serves the API and metrics endpoint.

## Environment Variables

```env
DATABASE_URL=postgresql+psycopg://shipment:shipment@localhost:5432/shipmentdb
REDIS_URL=redis://localhost:6379/0
OPENWEATHER_API_KEY=
OPENROUTESERVICE_API_KEY=
AISSTREAM_API_KEY=
ALERT_WEBHOOK_URL=
ALERT_EMAIL_TO=ops@example.com
API_TIMEOUT_SECONDS=10
CACHE_TTL_SECONDS=600
SHIPMENT_FRONTEND_ORIGIN=http://localhost:5173
AUTONOMOUS_LOOP_ENABLED=true
MONITOR_INTERVAL_SECONDS=300
MONITOR_BATCH_SIZE=100
```

## Example request

```json
{
  "origin": "Dubai",
  "destination": "Rotterdam",
  "weight_kg": 500,
  "volume_cbm": 3,
  "max_delivery_days": 5,
  "max_cost_usd": 4000,
  "strategy": "balanced",
  "planning_date": "2026-04-07",
  "cost_weight": 0.45,
  "time_weight": 0.35,
  "risk_weight": 0.20
}
```

## Notes and assumptions

- OpenWeather and OpenRouteService are used when API keys are provided; the app falls back gracefully for offline/demo use.
- AISStream is used for sea-lane activity when an API key is provided; otherwise the agent falls back to a maritime heuristic and records lower-confidence decisions.
- The network is now loaded from the database, but still seeded from the original legacy dataset for local development.
- For local/demo use, the FastAPI app can run the autonomous loop itself. For production, run the API, scheduler, and Redis worker as separate services.
