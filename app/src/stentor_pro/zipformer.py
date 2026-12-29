"""A streaming speech recognizer: the text is worked out while you speak, so little is left to do when you stop.

It runs Zipformer2 transducers exported by icefall for sherpa-onnx (encoder, decoder, joiner and tokens.txt), greedily,
on ONNX Runtime. The model for Hebrew is Yakov Kolani's 66M one (CC BY 4.0). It hears 1.28 s at a time; `result` gives
the text of everything so far, the unfinished step included, and the recording can go on after it.

The sound features are Kaldi's 80 mel bands, worked out with numpy (tests/test_zipformer.py has reference values)."""
from pathlib import Path

import numpy as np

RATE = 16000
SHIFT = 160  # samples between two frames: 10 ms
FRAME = 400  # samples in a frame: 25 ms
WINDOW = 141  # frames the encoder takes at a time
STEP = 128  # frames it moves on by
STRIDE = STEP * SHIFT
NEEDED = (WINDOW + 1) * SHIFT  # a frame reaches 120 samples to either side of its 10 ms
PADDING = bytes(2 * 24000)  # silence that brings the last words out of the encoder
MARGIN = 3.0  # an end mark this close behind "nothing here" is written. Chosen on 149 reviewed dictations


def _mel_weights() -> np.ndarray:
    """(256 FFT bins, 80 bands): Kaldi's triangles from 20 Hz to 7600 Hz."""
    mel = lambda hz: 1127 * np.log(1 + hz / 700)
    edges = np.linspace(mel(20), mel(RATE / 2 - 400), 82)
    bins = mel(np.arange(256) * RATE / 512)[:, None]
    up = (bins - edges[:-2]) / (edges[1:-1] - edges[:-2])
    down = (edges[2:] - bins) / (edges[2:] - edges[1:-1])
    return np.maximum(0, np.minimum(up, down)).astype(np.float32)


MEL = _mel_weights()
TAPER = ((0.5 - 0.5 * np.cos(2 * np.pi * np.arange(FRAME) / (FRAME - 1))) ** 0.85).astype(np.float32)


def pcm16(audio) -> bytes:
    """The 16-bit samples of float audio in -1..1."""
    return (np.clip(audio, -1, 32767 / 32768) * 32768).astype("<i2").tobytes()


def features(pcm, context: bool) -> np.ndarray:
    """The encoder's next WINDOW frames from 16-bit samples. `context`: the samples start one frame early."""
    audio = np.frombuffer(pcm, "<i2").astype(np.float32) / 32768
    side = (FRAME - SHIFT) // 2
    audio = np.concatenate((audio[:side][::-1], audio))  # Kaldi mirrors the start of a recording
    frames = np.lib.stride_tricks.sliding_window_view(audio, FRAME)[::SHIFT][int(context):int(context) + WINDOW]
    frames = frames - frames.mean(axis=1, keepdims=True)
    before = np.concatenate((frames[:, :1], frames[:, :-1]), axis=1)
    spectrum = np.fft.rfft((frames - 0.97 * before) * TAPER, 512)[:, :256]
    power = (spectrum.real ** 2 + spectrum.imag ** 2).astype(np.float32)
    return np.log(np.maximum(power @ MEL, np.finfo(np.float32).eps))[None].astype(np.float32)


def _session(path: Path, threads: int):
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")  # idle threads sleep between steps
    options.add_free_dimension_override_by_name("N", 1)
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


class Model:
    """The weights. Any number of streams can share one."""

    def __init__(self, folder, threads: int = 2):
        folder = Path(folder)
        self.encoder = _session(folder / "encoder.int8.onnx", threads)
        self.decoder = _session(folder / "decoder.int8.onnx", 1)
        self.joiner = _session(folder / "joiner.int8.onnx", 1)
        ports = self.encoder.get_inputs()
        self.names = [port.name for port in ports]
        meta = self.encoder.get_modelmeta().custom_metadata_map
        if (meta["model_type"], int(meta["T"]), int(meta["decode_chunk_len"])) != ("zipformer2", WINDOW, STEP):
            raise ValueError("this Zipformer has another kind or step")
        self.initial = [np.zeros([1 if size == "N" else size for size in port.shape],
                                 np.int64 if port.type == "tensor(int64)" else np.float32) for port in ports[1:]]
        self.spell = {}
        for line in (folder / "tokens.txt").read_text(encoding="utf-8").splitlines():
            token, number = line.rsplit(" ", 1)
            self.spell[int(number)] = token.replace("▁", " ")
        self.ends = [i for i, token in self.spell.items() if token in (".", "?", "!")]
        self.unmarked = np.full(len(self.ends), -np.inf, np.float32)
        self.beginning = self.context([-1, 0])

    def context(self, last: list) -> np.ndarray:
        return self.decoder.run(None, {"y": np.array([last], dtype=np.int64)})[0]

    def step(self, pcm, state: list, ids: list, ctx, context: bool, marks) -> tuple:
        """One encoder step. Adds what it heard to `ids` and returns the state after it. `marks`: how close each end mark
        has come since the last token."""
        encoded, *state = self.encoder.run(None, dict(zip(self.names, [features(pcm, context), *state], strict=True)))
        for i in range(encoded.shape[1]):
            logits = self.joiner.run(None, {"encoder_out": encoded[0, i:i + 1], "decoder_out": ctx})[0]
            symbol = int(logits.argmax())
            if symbol not in (0, 2):  # blank, unknown
                ids.append(symbol)
                ctx = self.context(ids[-2:])
                marks = self.unmarked
            else:
                marks = np.maximum(marks, logits[0, self.ends] - logits[0, 0])
        return state, ctx, marks

    def text(self, ids: list, marks) -> str:
        """The words, and the end mark that the model nearly wrote: it leaves out most of them, and knows which it is."""
        text = "".join(self.spell[i] for i in ids[2:]).strip()
        if text and text[-1] not in ".?!:;…" and marks.max() > -MARGIN:
            text = text.rstrip(",") + self.spell[self.ends[int(marks.argmax())]]
        return text


class Stream:
    """One recording. Put 16-bit samples into `pcm` and call advance(); only whole steps are committed."""

    def __init__(self, model: Model):
        self.model = model
        self.pcm = bytearray()
        self.ids = [-1, 0]
        self.ctx = model.beginning
        self.state = model.initial
        self.marks = model.unmarked
        self.context = False  # a frame from the step before is in front of `pcm`

    def ready(self) -> bool:
        return len(self.pcm) >= 2 * (NEEDED + self.context * SHIFT)

    def advance(self):
        while self.ready():
            self.state, self.ctx, self.marks = self.model.step(self.pcm[:2 * (NEEDED + self.context * SHIFT)], self.state,
                                                               self.ids, self.ctx, self.context, self.marks)
            del self.pcm[:2 * (STRIDE if self.context else STRIDE - SHIFT)]
            self.context = True

    def result(self) -> str:
        """The text so far. Works on copies: ONNX Runtime returns new state arrays, so the stream can go on."""
        pending = self.pcm + PADDING
        state, ids, ctx, context, marks = self.state, self.ids.copy(), self.ctx, self.context, self.marks
        while (len(pending) // 2 + SHIFT // 2) // SHIFT > WINDOW + context:
            state, ctx, marks = self.model.step(pending[:2 * (NEEDED + context * SHIFT)], state, ids, ctx, context, marks)
            del pending[:2 * (STRIDE if context else STRIDE - SHIFT)]
            context = True
        return self.model.text(ids, marks)
