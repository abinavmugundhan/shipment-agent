from __future__ import annotations

import asyncio

from app.worker.agent import agent


async def _run() -> None:
    agent.start()
    try:
        while True:
            await asyncio.sleep(3600)
    except KeyboardInterrupt:  # pragma: no cover
        pass
    finally:
        await agent.stop()


if __name__ == "__main__":
    asyncio.run(_run())
