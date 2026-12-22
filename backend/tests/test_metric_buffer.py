"""Bandwidth metrics are collected in memory and written together."""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.routing import APIRoute
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.services.polling_monitor as pm_module
from app.api import bandwidth, streams
from app.api.metrics import flush_pending_metrics
from app.database import Base
from app.models import BandwidthMetric
from app.services.polling_monitor import PollingMonitor


@pytest.fixture
async def sessions(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/m.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    await engine.dispose()


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(pm_module.time, "monotonic", lambda: now[0])
    return now


def monitor(sessions):
    pm = PollingMonitor.__new__(PollingMonitor)
    pm._get_db_session = sessions
    pm._metric_buffer = []
    pm._metric_buffer_since = 0.0
    pm._metric_lock = asyncio.Lock()
    return pm


def metric(value=1.0):
    return {"timestamp": datetime.now(timezone.utc), "qbittorrent_download_speed": value}


async def count(sessions):
    async with sessions() as db:
        return (await db.execute(select(func.count()).select_from(BandwidthMetric))).scalar()


async def test_rows_wait_in_memory_and_are_written_together(sessions, clock):
    pm = monitor(sessions)
    for _ in range(60):                      # 295 s of polling
        await pm._buffer_metric(metric())
        clock[0] += 5
    assert await count(sessions) == 0
    await pm._buffer_metric(metric())        # 300 s
    assert await count(sessions) == 61
    assert pm._metric_buffer == []


async def test_a_reader_sees_the_latest_rows(sessions, clock):
    pm = monitor(sessions)
    await pm._buffer_metric(metric())
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(polling_monitor=pm)))
    await flush_pending_metrics(request)
    assert await count(sessions) == 1
    request.app.state.polling_monitor = None  # setup mode
    await flush_pending_metrics(request)


@pytest.mark.parametrize("router,path", [
    (bandwidth.router, "/api/bandwidth/chart-data"),
    (bandwidth.router, "/api/bandwidth/history"),
    (streams.router, "/api/streams/summary"),
])
def test_every_metric_route_flushes_first(router, path):
    route = next(r for r in router.routes if isinstance(r, APIRoute) and r.path == path)
    assert flush_pending_metrics in [d.dependency for d in route.dependencies]


async def test_failed_write_keeps_the_rows_for_the_next_try(sessions, clock):
    pm = monitor(sessions)
    fail = [True]

    @asynccontextmanager
    async def flaky():
        async with sessions() as db:
            real = db.commit

            async def commit():
                await db.flush()             # rows already sent when it breaks
                if fail[0]:
                    raise OSError("disk full")
                await real()
            db.commit = commit
            yield db

    pm._get_db_session = flaky
    await pm._buffer_metric(metric(1.0))
    await pm._buffer_metric(metric(2.0))
    await pm.flush_metrics()
    assert len(pm._metric_buffer) == 2 and await count(sessions) == 0
    fail[0] = False
    await pm.flush_metrics()
    assert await count(sessions) == 2 and pm._metric_buffer == []


async def test_buffer_is_bounded_while_the_database_is_down(clock):
    def broken():
        raise OSError("gone")

    pm = monitor(broken)
    pm._metric_buffer = [metric() for _ in range(pm.METRIC_BUFFER_MAX + 50)]
    await pm.flush_metrics()
    assert len(pm._metric_buffer) == pm.METRIC_BUFFER_MAX


async def test_stop_writes_what_is_left(sessions, clock):
    pm = monitor(sessions)
    pm._download_task = pm._plex_task = None
    pm._reservations, pm._reservations_lock, pm.media_servers = [], asyncio.Lock(), {}
    await pm._buffer_metric(metric())
    await pm.stop()
    assert await count(sessions) == 1
