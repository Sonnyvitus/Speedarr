"""A client that already runs on its limits is not written to again."""
import asyncio

import pytest

from app.clients.qbittorrent import QBittorrentClient
from app.services.controller_manager import ControllerManager
from app.utils.bandwidth import bytes_per_sec_to_mbps, mbps_to_bytes_per_sec

QB = "qbittorrent_1"


class Client:
    reports_exact_limits = True


def manager(client, written=True):
    cm = ControllerManager.__new__(ControllerManager)
    cm.clients = {QB: client}
    cm.client_configs = {}
    cm._write_lock = asyncio.Lock()
    cm._written = {QB: ""} if written else {}
    return cm


def throttle(down, up):
    return {QB: {"action": "throttle", "download_limit": down, "upload_limit": up}}


def reported(down, up, **extra):
    """qBittorrent rounds a limit down to whole KiB/s."""
    kib = [bytes_per_sec_to_mbps(mbps_to_bytes_per_sec(v) // 1024 * 1024) for v in (down, up)]
    return {QB: {"download_limit": kib[0], "upload_limit": kib[1], **extra}}


def test_qbittorrent_is_marked_as_exact():
    assert QBittorrentClient.reports_exact_limits is True


@pytest.mark.parametrize("down,up", [(1100.0, 75.0), (871.12, 46.61), (1.0, 1.0)])
def test_unchanged_limits_are_not_pending(down, up):
    assert manager(Client()).pending_decisions(throttle(down, up), reported(down, up)) == {}


@pytest.mark.parametrize("stats", [
    reported(1100.0, 60.0),                    # upload differs, e.g. changed by hand
    reported(900.0, 75.0),
    reported(1100.0, 75.0, error="timeout"),   # not readable
    {QB: {}},
    {},
])
def test_anything_else_is_written(stats):
    decisions = throttle(1100.0, 75.0)
    assert manager(Client()).pending_decisions(decisions, stats) == decisions


def test_first_write_and_inexact_clients_are_never_skipped():
    decisions, stats = throttle(1100.0, 75.0), reported(1100.0, 75.0)
    assert manager(Client(), written=False).pending_decisions(decisions, stats) == decisions
    assert manager(object()).pending_decisions(decisions, stats) == decisions


def test_restore_is_never_skipped():
    decisions = {QB: {"action": "restore"}}
    assert manager(Client()).pending_decisions(decisions, reported(1100.0, 75.0)) == decisions
