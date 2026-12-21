"""The fork's image must compare itself with the fork, not with upstream develop."""
import app.services.version_service as vs


class _Response:
    status = 200

    def __init__(self, sha):
        self._sha = sha

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def json(self):
        return {"sha": self._sha}


def _fake_session(sha, urls):
    class _Session:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        def get(self, url, **kwargs):
            urls.append(url)
            return _Response(sha)

    return _Session


async def _check(monkeypatch, latest, current):
    urls = []
    monkeypatch.setattr(vs.aiohttp, "ClientSession", _fake_session(latest, urls))
    result = await vs.VersionChecker().check_for_updates("develop", current)
    assert urls == ["https://api.github.com/repos/Sonnyvitus/Speedarr/commits/main"]
    return result


async def test_same_commit_is_up_to_date(monkeypatch):
    assert await _check(monkeypatch, "abc1234" + "0" * 33, "abc1234") == {"update_available": False}


async def test_newer_fork_commit_links_to_the_fork(monkeypatch):
    result = await _check(monkeypatch, "fff9999" + "0" * 33, "abc1234")
    assert result["update_available"] is True
    assert result["latest_commit"] == "fff9999"
    assert result["release_url"] == "https://github.com/Sonnyvitus/Speedarr/compare/abc1234...main"
