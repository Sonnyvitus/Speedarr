"""Shared dependency for routes that read bandwidth metrics."""
from fastapi import Request


async def flush_pending_metrics(request: Request) -> None:
    """Write metrics still held in memory, so readers always see the latest ones."""
    monitor = getattr(request.app.state, "polling_monitor", None)
    if monitor is not None:
        await monitor.flush_metrics()
