from __future__ import annotations

from app.config import settings


def get_queue():
    try:
        from redis import Redis
        from rq import Queue
    except Exception:
        return None

    connection = Redis.from_url(settings.redis_url or "redis://localhost:6379/0")
    return Queue("shipment-monitor", connection=connection)


def enqueue_monitor_job(shipment_id: str) -> str | None:
    queue = get_queue()
    if queue is None:
        return None
    job = queue.enqueue("app.worker.jobs.monitor_shipment", shipment_id)
    return job.id
