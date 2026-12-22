"""Other devices' traffic on the WAN lowers the client limits, for upload as well."""
import pytest

import app.services.decision_engine as de
from tests.conftest import stats

QB = "qbittorrent_1"
REMOTE = {"is_lan": False, "stream_bitrate_mbps": 1e-6}
LAN = {"is_lan": True, "stream_bitrate_mbps": 20.0}


@pytest.fixture
def now(monkeypatch):
    t = [1000.0]
    monkeypatch.setattr(de.clock, "monotonic", lambda: t[0])
    return t


def wan(up, down=0.0, **extra):
    return {"download": down, "upload": up, **extra}


def limits(engine, snmp, up=0.0, down=0.0, streams=(REMOTE,), **kwargs):
    decision = engine.calculate_throttle(list(streams), stats({QB: down}, {QB: up}), snmp, **kwargs)[QB]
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


@pytest.mark.parametrize("streams", [(), (LAN,)])
def test_without_a_remote_stream_the_limits_stay_full(engine, streams):
    for reading in (wan(up=60.0, down=900.0), wan(up=0.0, down=1711.0)):
        decision = limits(engine, reading, streams=streams)
        assert decision["download_limit"] == pytest.approx(1000.0)
        assert decision["upload_limit"] == pytest.approx(75.0)


def test_lan_stream_counts_when_its_server_says_so(engine):
    stream = {**LAN, "include_lan_streams": True, "stream_bitrate_mbps": 1e-6}
    assert limits(engine, wan(up=20.0), streams=(stream,))["upload_limit"] == pytest.approx(55.0)


def test_room_is_still_made_while_an_ended_stream_is_held(engine):
    decision = limits(engine, wan(up=30.0), streams=(), reserved_bandwidth_mbps=10.0)
    assert decision["upload_limit"] == pytest.approx(75.0 - 10.0 - 20.0)


def test_remote_stream_takes_effect_at_once_and_ends_cleanly(engine):
    stream = {**REMOTE, "stream_bitrate_mbps": 20.0}
    assert limits(engine, None, streams=(stream,))["upload_limit"] <= 55.0
    assert limits(engine, None, streams=())["upload_limit"] == pytest.approx(75.0)


def test_noise_does_not_move_the_limits(engine):
    seen = {limits(engine, wan(up=20.0 + n))["upload_limit"] for n in (0, 1.5, -2, 3, 0.4)}
    assert len(seen) == 1
    assert limits(engine, wan(up=40.0))["upload_limit"] == pytest.approx(35.0)


def test_unusable_reading_keeps_the_last_figure(engine):
    limits(engine, wan(up=20.0, down=300.0))
    bad = wan(up=500.0, down=1711.0, upload_window=None, download_window=None)
    decision = limits(engine, bad)
    assert decision["upload_limit"] == pytest.approx(55.0)
    assert decision["download_limit"] == pytest.approx(700.0)


def test_download_uses_the_steadier_figure(engine):
    reading = wan(up=0.0, down=980.0, download_steady=100.0, download_window=90.0)
    assert limits(engine, reading)["download_limit"] == pytest.approx(900.0)
