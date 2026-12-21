"""Other devices' traffic on the WAN lowers the client limits, for upload as well."""
import pytest

import app.services.decision_engine as de
from tests.conftest import stats

QB = "qbittorrent_1"


@pytest.fixture
def now(monkeypatch):
    t = [1000.0]
    monkeypatch.setattr(de.clock, "monotonic", lambda: t[0])
    return t


def wan(up, down=0.0, **extra):
    return {"download": down, "upload": up, **extra}


def limits(engine, snmp, up=0.0, down=0.0, **kwargs):
    decision = engine.calculate_throttle([], stats({QB: down}, {QB: up}), snmp, **kwargs)[QB]
    return decision


@pytest.fixture
def engine(make_engine, now):
    return make_engine(upload_total=75.0, download_total=1000.0)


def test_other_upload_is_taken_off_the_torrent_limit(engine):
    decision = limits(engine, wan(up=50.0), up=30.0)
    assert decision["upload_limit"] == pytest.approx(55.0)
    assert "Other devices: 20.0 Mbps up" in decision["reason"]


def test_own_torrent_upload_does_not_count_against_itself(engine):
    assert limits(engine, wan(up=70.0), up=70.0)["upload_limit"] == pytest.approx(75.0)


def test_no_wan_source_leaves_upload_alone(engine):
    assert limits(engine, None, up=10.0)["upload_limit"] == pytest.approx(75.0)


def test_unsettled_upload_reading_is_ignored(engine):
    assert limits(engine, wan(up=60.0, upload_window=None))["upload_limit"] == pytest.approx(75.0)


def test_stream_reserve_is_not_subtracted_twice(engine):
    # 20 reserved for a stream that really sends 16, plus 10 from a phone
    decision = limits(engine, wan(up=30.0), reserved_bandwidth_mbps=20.0)
    assert decision["upload_limit"] == pytest.approx(75.0 - 20.0 - 10.0)


def test_limit_never_reaches_unlimited_zero(engine):
    assert limits(engine, wan(up=500.0))["upload_limit"] >= de.HARD_MIN_MBPS


def test_slowing_torrents_are_not_mistaken_for_other_devices(engine, now):
    """The WAN value is an average: it still carries the torrents' old speed."""
    for _ in range(18):
        limits(engine, wan(up=70.0, upload_window=90.0), up=70.0)
        now[0] += 5
    decision = limits(engine, wan(up=65.0, upload_window=90.0), up=5.0)
    assert decision["upload_limit"] == pytest.approx(75.0)


def test_slowing_downloads_are_not_mistaken_for_other_devices(engine, now):
    for _ in range(6):
        limits(engine, wan(up=0.0, down=900.0), down=900.0)
        now[0] += 5
    assert limits(engine, wan(up=0.0, down=750.0), down=0.0)["download_limit"] == pytest.approx(1000.0)


def test_client_history_is_bounded(engine, now):
    for _ in range(100):
        limits(engine, wan(up=1.0))
        now[0] += 5
    assert len(engine._client_history["upload"]) <= 19
