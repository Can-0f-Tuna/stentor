"""Listening along: when a recording ends after the key is up, and the text that is ready by then."""
import threading
import time
import types

import numpy as np
import pytest

from stentor.app import Dictation, Tail
from stentor.audio import BLOCK, speech_only
from stentor.config import Config
from stentor_pro import instant_hebrew, listening, zipformer
from stentor_pro.listening import Listener, StreamListener
from stentor_pro.silence import WINDOW, Ending, Silero

from helpers import FakeFeedback, Pasted, settle

VOICE, ROOM = np.full(BLOCK, 9000, np.int16), np.full(BLOCK, 20, np.int16)


@pytest.fixture(autouse=True)
def loud_is_a_voice(monkeypatch, request):
    if "real" not in request.keywords:
        monkeypatch.setattr(Ending, "_probability", lambda self, window: float(np.abs(window).max() > 1000))


class Mic:
    def __init__(self, on_level=None):
        self.chunks, self.samples, self.on_block = [], 0, None
        self.stopped = None

    def hear(self, *blocks):
        for block in blocks:
            self.chunks.append(block)
            self.samples += len(block)
            self.on_block()

    def stop(self, wait=True):
        self.stopped = wait
        return np.concatenate(self.chunks).astype(np.float32) / 32768


class Recognizer:
    """In place of zipformer.Stream: its text is how many loud blocks it was given."""

    def __init__(self, model):
        self.model, self.pcm = model, bytearray()

    def advance(self):
        if self.model.broken:
            raise RuntimeError("no such file")

    def result(self):
        self.model.looks += 1
        return str(int((np.frombuffer(self.pcm, "<i2") > 1000).sum()) // BLOCK)


@pytest.fixture
def engine(monkeypatch):
    monkeypatch.setattr(zipformer, "Stream", Recognizer)
    engine = instant_hebrew.Engine()
    model = types.SimpleNamespace(broken=False, looks=0)
    engine.open = lambda: model
    return engine


def wait_until(check):
    until = time.monotonic() + 2
    while not check() and time.monotonic() < until:
        time.sleep(0.002)
    return check()


def test_the_recording_ends_once_the_voice_has(capsys):
    mic = Mic()
    listener = Listener(mic)
    mic.hear(*[VOICE] * 20)
    tail = Tail(mic, 0.2)
    listener.release(tail)
    mic.hear(*[VOICE] * 2)
    assert not tail.cut.wait(0.05)  # still the last word
    mic.hear(*[ROOM] * 7)
    assert tail.cut.wait(1) and tail.voice_ended
    tail.run_out()
    assert mic.stopped is False  # and nobody waits for the device to close
    listener.close()
    listener.thread.join(1)
    assert not listener.thread.is_alive() and not capsys.readouterr().err


def test_a_pause_before_the_release_ends_it_at_once():
    mic = Mic()
    listener = Listener(mic)
    mic.hear(*[VOICE] * 20, *[ROOM] * 10)
    tail = Tail(mic, 0.2)
    listener.release(tail)
    assert tail.cut.wait(0.18)


def test_no_voice_at_all_keeps_the_whole_tail():
    """The detector may have missed a very quiet word: then the app waits as it always did."""
    mic = Mic()
    listener = Listener(mic)
    mic.hear(*[ROOM] * 30)
    tail = Tail(mic, 0.2)
    listener.release(tail)
    mic.hear(*[ROOM] * 8)
    assert not tail.cut.wait(0.05)
    listener.close()


def test_a_failure_keeps_the_whole_tail(monkeypatch, capsys):
    monkeypatch.setattr(Ending, "feed", lambda self, block: 1 / 0)
    mic = Mic()
    listener = Listener(mic)
    mic.hear(VOICE)
    listener.thread.join(1)
    tail = Tail(mic, 0.2)
    listener.release(tail)
    assert not tail.cut.is_set() and "ZeroDivisionError" in capsys.readouterr().err


def test_the_text_of_a_pause_is_used_only_while_the_pause_lasts(engine):
    mic = Mic()
    listener = StreamListener(mic, engine)
    mic.hear(*[VOICE] * 20, *[ROOM] * 6)
    assert wait_until(lambda: listener.answer == "20")
    mic.hear(*[VOICE] * 5)
    assert listener.text() == ("25", "as you spoke")

    mic = Mic()
    listener = StreamListener(mic, engine)
    mic.hear(*[VOICE] * 3, *[ROOM] * 6)
    assert wait_until(lambda: listener.answer)
    looks = engine.model.looks
    mic.hear(*[ROOM] * 3)
    assert listener.text() == ("3", "as you spoke") and engine.model.looks == looks  # nothing left to work out


def test_noise_has_no_text(engine):
    mic = Mic()
    listener = StreamListener(mic, engine)
    mic.hear(*[ROOM] * 30)
    assert listener.text()[0] == "" and engine.model.looks == 0


def dictation(pro, languages="he"):
    out = Pasted()
    cfg = Config(provider="local", languages=languages, local_model=instant_hebrew.REPO, min_hold=0, beeps=False, history_days=0)
    mics = []
    d = Dictation(cfg, FakeFeedback(), recorder_factory=lambda level: mics.append(Mic()) or mics[-1], paster=out.paste,
                  copier=out.copy, focus=lambda: "notes")
    return d, mics, out


def test_a_dictation_with_the_instant_model_pastes_what_it_heard_along(pro, engine):
    pro.instant.engine = engine
    d, mics, out = dictation(pro)
    d.on_action("start")
    assert isinstance(d.listener, StreamListener)
    mics[0].hear(*[ROOM] * 5, *[VOICE] * 30, *[ROOM] * 10)
    released = time.monotonic()
    d.on_action("stop")
    settle(d)
    assert [c["text"] for c in out.calls] == ["30"] and time.monotonic() - released < 0.19


def test_when_listening_along_fails_the_clip_is_transcribed_whole(pro, engine):
    pro.instant.engine = engine
    engine.open().broken = True
    d, mics, out = dictation(pro)
    d.on_action("start")
    listener = d.listener
    mics[0].hear(*[ROOM] * 5, *[VOICE] * 30, *[ROOM] * 10)
    listener.thread.join(1)
    engine.model.broken = False
    d.on_action("stop")
    settle(d)
    assert listener.failed and out.calls


def test_a_cancelled_press_lets_the_model_go(pro, engine):
    pro.instant.engine = engine
    d, mics, out = dictation(pro)
    d.on_action("start")
    listener = d.listener
    mics[0].hear(*[VOICE] * 30)
    d.on_action("cancel")
    listener.thread.join(1)
    assert not listener.thread.is_alive() and not engine.lock.locked() and not out.calls


def test_any_other_transcriber_gets_the_plain_listener(pro):
    d, _, _ = dictation(pro)
    d.cfg.local_model = "small"
    listener = pro.listen(d, Mic())
    assert type(listener) is Listener and not hasattr(listener, "text")
    listener.close()


@pytest.mark.real
def test_one_window_at_a_time_gives_the_models_probabilities():
    rng = np.random.default_rng(3)
    pcm = (rng.normal(size=WINDOW * 40) * np.repeat(rng.uniform(0, 6000, 40), WINDOW)).clip(-32000, 32000).astype(np.int16)
    pcm[100] = 32600  # the loudest sample first, so the level is the same throughout
    ending, got = Ending(), []
    real = ending._probability
    ending._probability = lambda window: got.append(real(window)) or got[-1]
    for i in range(0, len(pcm), BLOCK):
        ending.feed(pcm[i:i + BLOCK])
    whole = np.concatenate(list(Silero().probabilities(pcm.astype(np.float32), gain=0.3 / 32600)))
    np.testing.assert_allclose(got[:39], whole[:39], atol=1e-4)
