"""The instant Hebrew model in the settings: there for Hebrew alone, never picked for you, gone when it can't serve."""
import pytest

from stentor.providers import TranscribeError
from stentor_pro import hebrew_model, instant_hebrew
from stentor_pro.instant_hebrew import REPO

from test_hebrew_model import machine, start, wait_until  # noqa: F401


@pytest.fixture
def instant(machine, monkeypatch):  # noqa: F811
    machine.instant, machine.installed = False, True
    monkeypatch.setattr(instant_hebrew, "installed", lambda: machine.installed)
    monkeypatch.setattr(instant_hebrew, "downloaded", lambda: machine.instant)

    def download():
        machine.fetched.append(REPO)
        machine.instant = True
    monkeypatch.setattr(instant_hebrew, "download", download)
    return machine


def listed(server):
    return [row[0] for row in server.state()["local_models"]]


def test_it_is_offered_for_hebrew_alone_and_automatic_stays_what_it_was(instant, start):  # noqa: F811
    cfg, server, _ = start(languages="he")
    assert cfg.local_model == hebrew_model.REPO and listed(server)[0] == hebrew_model.REPO and listed(server)[-1] == REPO
    assert instant.fetched == []
    server.save({"languages": ["he", "en"]})
    assert REPO not in listed(server)
    server.save({"languages": ["he"]})
    instant.installed = False
    assert REPO not in listed(server)


def test_picked_it_downloads_and_stays_until_it_cant_serve(instant, start, pro):  # noqa: F811
    cfg, server, _ = start(languages="he")
    server.save({"local_model": REPO})
    assert wait_until(lambda: cfg.local_model == REPO) and instant.fetched == [REPO]
    server.save({"beeps": False})
    assert cfg.local_model == REPO and pro.transcribes(cfg)
    server.save({"languages": ["he", "en"]})
    assert cfg.local_model == hebrew_model.REPO and not pro.transcribes(cfg)  # back to Automatic, not to the smallest


def test_a_model_that_doesnt_run_says_so(instant, start, pro, monkeypatch):  # noqa: F811
    monkeypatch.setattr(pro.instant.engine, "open", lambda: 1 / 0)
    with pytest.raises(TranscribeError, match="instant Hebrew model didn't run"):
        pro.instant.transcribe(None)
