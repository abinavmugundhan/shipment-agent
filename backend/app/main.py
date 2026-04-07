from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from app.config import settings
from app.core.cache import cache, RedisCache
from app.core.metrics import metrics
from app.db.session import init_db, session_scope
from app.models import HealthResponse, LocationOption, ShipmentAlert, ShipmentHistory, ShipmentRequest, ShipmentResponse, ShipmentStatus
from app.repos.network_repo import network_repo
from app.repos.shipment_repo import shipment_repo
from app.services.orchestrator import orchestrator
from app.worker.agent import agent


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("shipment-orchestrator")

app = FastAPI(title=settings.app_name, version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def bootstrap_application() -> None:
    init_db()
    with session_scope() as session:
        if settings.auto_seed_network:
            seeded = network_repo.seed_if_empty(session)
            if seeded:
                logger.info("Seeded initial network data into the database.")


bootstrap_application()


@app.on_event("startup")
async def startup_event() -> None:
    bootstrap_application()
    if isinstance(cache, RedisCache):
        try:
            await cache.ping()
            logger.info("Connected to Redis cache.")
        except Exception as exc:  # pragma: no cover
            logger.warning("Redis cache unavailable: %s", exc)
    if settings.autonomous_loop_enabled:
        agent.start()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    if settings.autonomous_loop_enabled:
        await agent.stop()


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    with session_scope() as session:
        supported = network_repo.supported_cities(session)
    return HealthResponse(status="ok", supported_locations=[LocationOption(name=node.label, country=node.country) for node in supported])


@app.get("/locations", response_model=list[LocationOption])
async def locations() -> list[LocationOption]:
    with session_scope() as session:
        supported = network_repo.supported_cities(session)
    return [LocationOption(name=node.label, country=node.country) for node in supported]


@app.get("/shipments/{shipment_id}", response_model=ShipmentStatus)
async def get_shipment_status(shipment_id: str) -> ShipmentStatus:
    with session_scope() as session:
        status = shipment_repo.get_status(session, shipment_id)
    if status is None:
        raise HTTPException(status_code=404, detail="Shipment not found.")
    return status


@app.get("/shipment/{shipment_id}/status", response_model=ShipmentStatus)
async def get_shipment_status_alias(shipment_id: str) -> ShipmentStatus:
    return await get_shipment_status(shipment_id)


@app.get("/shipment/{shipment_id}/history", response_model=ShipmentHistory)
async def get_shipment_history(shipment_id: str) -> ShipmentHistory:
    with session_scope() as session:
        history = shipment_repo.get_history(session, shipment_id)
    if history is None:
        raise HTTPException(status_code=404, detail="Shipment not found.")
    return history


@app.get("/alerts", response_model=list[ShipmentAlert])
async def get_alerts() -> list[ShipmentAlert]:
    with session_scope() as session:
        return shipment_repo.list_alerts(session, limit=100)


@app.get("/metrics", response_class=PlainTextResponse)
async def get_metrics() -> PlainTextResponse:
    return PlainTextResponse(metrics.render_prometheus())


@app.post("/orchestrate_shipment", response_model=ShipmentResponse)
async def orchestrate_shipment(request: ShipmentRequest) -> ShipmentResponse:
    logger.info(
        "Received orchestration request origin=%s destination=%s weight=%.2f strategy=%s",
        request.origin,
        request.destination,
        request.weight_kg,
        request.strategy,
    )
    try:
        return await orchestrator.orchestrate(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
