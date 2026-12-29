"""The streaming recognizer: its sound features against Kaldi's, and that looking at the text so far changes nothing.
What the model hears is checked where it has been downloaded."""
import types

import numpy as np
import pytest

from stentor_pro import instant_hebrew, zipformer
from stentor_pro.zipformer import FRAME, NEEDED, SHIFT, STRIDE, WINDOW, Stream, features, pcm16


def test_features_are_kaldis():
    """Reference: kaldi-native-fbank 1.22, dither 0, snip_edges off, 80 bands up to 7600 Hz, on a rising tone."""
    t = np.arange(NEEDED) / 16000
    pcm = (8000 * np.sin(2 * np.pi * (200 + 900 * t) * t) * (1 + np.sin(9 * t)) / 2).astype("<i2").tobytes()
    ours = features(pcm, False)
    assert ours.shape == (1, WINDOW, 80) and ours.dtype == np.float32
    np.testing.assert_allclose(ours[0, [0, 1, 70, 140]][:, ::13], [
        [-5.768, -4.317, -6.148, -7.077, -7.887, -8.841, -11.39],
        [-8.198, -9.502, -15.942, -15.942, -15.942, -15.547, -14.239],
        [-13.533, -15.942, -12.366, -7.089, -15.493, -14.992, -14.195],
        [-13.821, -15.942, -15.942, -14.441, 1.216, -15.535, -13.986]], atol=0.004)


def test_a_step_with_the_frame_before_it_gives_the_same_features():
    pcm = (np.random.default_rng(1).normal(0, 3000, NEEDED + SHIFT + STRIDE)).astype("<i2").tobytes()
    whole = np.concatenate([features(pcm[2 * i * SHIFT:2 * (i * SHIFT + NEEDED + SHIFT)], True)[0, :1] for i in range(5)])
    np.testing.assert_allclose(features(pcm[:2 * (NEEDED + SHIFT)], True)[0, :5], whole, atol=1e-5)


class Counting:
    """In place of the model: each step "hears" the frames it is given, as numbers that must follow on."""
    beginning = unmarked = None

    def __init__(self):
        self.initial = 0  # the frame the next step should start at
        self.spell = {i: chr(i) for i in range(1, 60000)}

    def step(self, pcm, state, ids, ctx, context, marks):
        frames = np.frombuffer(pcm, "<i2")[SHIFT * int(context):]
        if frames[0]:  # not yet the silence put after the end
            assert frames[0] == state + 1  # nothing skipped, nothing twice
        ids.append(state // zipformer.STEP + 65)
        return state + zipformer.STEP, ctx, marks

    def text(self, ids, marks):
        return "".join(self.spell[i] for i in ids[2:])


def numbered(seconds: float) -> bytes:
    """Audio in which every sample holds the number of its frame, from 1."""
    return (np.arange(int(seconds * 16000)) // SHIFT + 1).astype("<i2").tobytes()


@pytest.mark.parametrize("block", [320, 512, 5000])
def test_every_frame_goes_through_once_whatever_the_blocks_and_the_looks(block):
    pcm = numbered(6.0)
    looked, plain = Stream(Counting()), Stream(Counting())
    for i in range(0, len(pcm), 2 * block):
        looked.pcm += pcm[i:i + 2 * block]
        looked.advance()
        before = (bytes(looked.pcm), looked.state, list(looked.ids), looked.context)
        looked.result()  # a look at the text so far leaves the stream as it was
        assert (bytes(looked.pcm), looked.state, looked.ids, looked.context) == before
    plain.pcm += pcm
    plain.advance()
    assert looked.result() == plain.result() and len(plain.result()) >= 6.0 * 16000 // STRIDE
    assert len(looked.pcm) < 2 * (NEEDED + SHIFT)  # what was heard is let go


class Scores:
    """A Model without its weights: `frames` holds what the joiner would say at each frame."""

    def __init__(self, frames):
        self.model = model = object.__new__(zipformer.Model)
        model.spell = {0: "", 1: " yes", 3: ".", 4: "?", 5: ","}
        model.ends, model.unmarked = [3, 4], np.full(2, -np.inf, np.float32)
        model.names, model.context = ["x"], lambda last: None
        model.encoder = types.SimpleNamespace(run=lambda _, inputs: [np.zeros((1, len(frames), 1), np.float32)])
        model.joiner = types.SimpleNamespace(run=lambda _, inputs, rows=iter(frames): [np.array([next(rows)], np.float32)])

    def text(self):
        ids = [-1, 0]
        _, _, marks = self.model.step(numbered(1.5), [], ids, None, False, self.model.unmarked)
        return self.model.text(ids, marks)


# scores for: nothing, "yes", unknown, ".", "?", ","
YES, NEAR, FAR, COMMA = [0, 9, 0, 0, 0, 0], [0, -9, -9, -4, -2, -9], [0, -9, -9, -4, -5, -9], [0, 0, 0, 0, 0, 9]


@pytest.mark.parametrize("frames, text", [
    ([YES, FAR, NEAR, FAR], "yes?"),  # the mark that came closest, once the words are out
    ([YES, COMMA, NEAR], "yes?"),  # not ",?"
    ([YES, FAR], "yes"),  # none came close: the sentence may go on
    ([NEAR, YES, FAR], "yes"),  # what was close before the last word says nothing about the end
    ([NEAR, FAR], ""),  # no words, no mark
])
def test_an_end_mark_the_model_nearly_wrote_is_written(frames, text):
    assert Scores(frames).text() == text


def test_float_audio_becomes_its_samples_again():
    samples = np.array([0, 1, -1, 32767, -32768], np.int16)
    assert np.frombuffer(pcm16(samples.astype(np.float32) / 32768), "<i2").tolist() == samples.tolist()
    assert np.frombuffer(pcm16(np.array([2.0, -2.0], np.float32)), "<i2").tolist() == [32767, -32768]


@pytest.mark.skipif(not (instant_hebrew.installed() and instant_hebrew.downloaded()), reason="needs the 72 MB model")
def test_the_real_model_hears_nothing_in_silence():
    assert FRAME and instant_hebrew.Engine().transcribe(np.zeros(32000, np.float32)) == ""
