"""Automatic local model for English: NVIDIA's Parakeet TDT 0.6B v2 instead of Whisper `small`.

For English it is about as accurate as `small` and much faster on a CPU: the text is there well under a second
after the key is let go, where `small` can take several seconds. The gain grows with the cores the computer has free.

It runs on ONNX Runtime through onnx-asr, not on faster-whisper, so this package transcribes those clips itself
(Extension.transcribe) and the app's own local engine never sees this model's name.

It is English only and takes no spelling hint, so Automatic picks it only when:

- the provider is local and English is the one language picked,
- there is no spelling hint and no learned word to lose,
- onnx-asr is installed (the offline install brings it) and the computer has 8 GB of memory or more,
- the model setting is Automatic or this model (`local_model_auto`, shared with the Hebrew model).

You can still pick it yourself with a spelling hint set; the hint is not used then. With another language picked,
or on a cloud service, the setting goes back to Automatic: nothing else could run this model."""
import importlib.util
import os

from stentor.audio import SAMPLE_RATE
from stentor.providers import physical_cores

from . import local_model
from .cloud import pieces

REPO = "nemo-parakeet-tdt-0.6b-v2"  # onnx-asr's name for it, and the name in the settings
HUB = "istupakov/parakeet-tdt-0.6b-v2-onnx"  # the ONNX conversion of nvidia/parakeet-tdt-0.6b-v2, both CC-BY-4.0
FILES = ["config.json", "vocab.txt", "encoder-model.int8.onnx", "decoder_joint-model.int8.onnx"]
NOTE = "English, faster: NVIDIA Parakeet TDT 0.6B v2, CC-BY-4.0 licence (about 620 MB). No spelling hint"
PIECE_SECONDS, SEARCH_SECONDS = 30.0, 8.0  # a long dictation goes in parts cut in a pause: whole, it lost words and took 2 GB


def installed() -> bool:
    try:
        return all(importlib.util.find_spec(name) is not None for name in ("onnx_asr", "onnxruntime", "huggingface_hub"))
    except (ImportError, ValueError):
        return False


def usable(cfg) -> bool:
    return cfg.provider == "local" and cfg.language_codes() == ["en"] and installed()


def hinted(cfg) -> bool:
    """A spelling hint or learned words, which this model can't take."""
    return bool(cfg.prompt.strip() or (cfg.setting("premium_learn", False) and str(cfg.setting("learned_terms", "")).strip()))


def wanted(cfg) -> bool:
    return usable(cfg) and not hinted(cfg) and local_model.memory() >= local_model.MIN_MEMORY


def folder(local_only: bool = True) -> str:
    from huggingface_hub import snapshot_download
    return snapshot_download(HUB, allow_patterns=FILES, local_files_only=local_only)


def download():
    folder(local_only=False)


def downloaded() -> bool:
    """All of it is on disk: a download cut short leaves the weights out."""
    try:
        path = folder()
        return all(os.path.isfile(os.path.join(path, name)) for name in FILES)
    except Exception:
        return False


class Engine(local_model.Engine):
    def open(self):
        import onnx_asr
        import onnxruntime
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = physical_cores()
        return onnx_asr.load_model(REPO, folder(), quantization="int8", sess_options=options)

    def run(self, model, audio) -> str:
        parts = pieces(audio, PIECE_SECONDS, SEARCH_SECONDS)
        return " ".join(t for t in (str(model.recognize(part, sample_rate=SAMPLE_RATE)).strip() for part in parts) if t)


class EnglishModel(local_model.LocalModel):
    repo, note, name, size = REPO, NOTE, "the English model", "620 MB"

    def __init__(self):
        super().__init__()
        self.engine = Engine()

    def usable(self, cfg) -> bool:
        return usable(cfg)

    def wanted(self, cfg) -> bool:
        return wanted(cfg)

    def on_disk(self) -> bool:
        return downloaded()

    def download(self):
        download()
