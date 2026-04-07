from __future__ import annotations

import asyncio
import logging

from app.config import settings
from app.core.metrics import metrics
from app.db.session import session_scope
from app.repos.shipment_repo import shipment_repo
from app.worker.jobs import monitor_shipment
from app.worker.queue import enqueue_monitor_job


logger = logging.getLogger("shipment-agent")


class AutonomousMonitorAgent:
    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._stopping = asyncio.Event()

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        self._stopping.set()
        if self._task is not None:
            await self._task
            self._task = None

    async def _run_loop(self) -> None:
        logger.info("Autonomous shipment monitor started. interval=%ss", settings.monitor_interval_seconds)
        while not self._stopping.is_set():
            try:
                await self._tick()
            except Exception as exc:  # pragma: no cover
                logger.exception("Autonomous monitor tick failed: %s", exc)
            try:
                await asyncio.wait_for(self._stopping.wait(), timeout=settings.monitor_interval_seconds)
            except asyncio.TimeoutError:
                continue

    async def _tick(self) -> None:
        with session_scope() as session:
            shipments = shipment_repo.list_shipments(session, limit=settings.monitor_batch_size)
        metrics.set_gauge("shipments_under_monitoring", float(len(shipments)))

        for shipment in shipments:
            if settings.redis_url and enqueue_monitor_job(shipment.id):
                metrics.increment("monitor_jobs_enqueued_total")
                continue
            else:
                await asyncio.to_thread(monitor_shipment, shipment.id)


agent = AutonomousMonitorAgent()
