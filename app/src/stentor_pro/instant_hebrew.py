"""A local model for Hebrew that has the text ready when you let go: Yakov Kolani's streaming Zipformer (zipformer.py).

It works while you speak (listening.py), so the wait after the key does not grow with the length of the dictation, and
it needs a fraction of the memory and the download of ivrit.ai's Whisper turbo. On ivrit.ai's two test sets it makes
5.3% and 8.8% word errors where that model makes 5.3% and 7.1%.

It writes English words badly and takes no spelling hint, so Automatic never means it: it is in the list when Hebrew is
the one language picked, for you to choose."""
import importlib.util
import os

from stentor.providers import physical_cores

from . import local_model, zipformer

REPO = "ivrit-ai/zipformer2-66m-streaming-he"
REVISION = "ee769a2a13b887f91572eec349458bfb0fe79e7a"
PARTS = "sherpa-onnx"  # the folder in it
FILES = ["encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"]
NOTE = "Hebrew, instant: Yakov Kolani's streaming Zipformer, CC-BY-4.0 licence (about 72 MB). Weak at English words, no spelling hint"


def installed() -> bool:
    try:
        return all(importlib.util.find_spec(name) is not None for name in ("onnxruntime", "huggingface_hub"))
    except (ImportError, ValueError):
        return False


def folder(local_only: bool = True) -> str:
    from huggingface_hub import snapshot_download
    found = snapshot_download(REPO, revision=REVISION, allow_patterns=[f"{PARTS}/{name}" for name in FILES], local_files_only=local_only)
    return os.path.join(found, PARTS)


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
        return zipformer.Model(folder(), threads=min(4, physical_cores()))

    def run(self, model, audio) -> str:
        """A whole clip at once, when nobody listened along."""
        stream = zipformer.Stream(model)
        stream.pcm += zipformer.pcm16(audio)
        stream.advance()
        return stream.result()


class InstantHebrew(local_model.LocalModel):
    repo, note, name, size = REPO, NOTE, "the instant Hebrew model", "72 MB"

    def __init__(self):
        super().__init__()
        self.engine = Engine()

    def usable(self, cfg) -> bool:
        return cfg.provider == "local" and cfg.language_codes() == ["he"] and installed()

    def on_disk(self) -> bool:
        return downloaded()

    def download(self):
        download()
