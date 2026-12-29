"""Automatic local model for Hebrew: ivrit.ai's Whisper turbo instead of `small`, on a computer that can run it.

A model trained on Hebrew, it makes far fewer errors in Hebrew than `small`. It needs about 2 GB of memory while it
runs and a 1.6 GB download, so it is picked only when:

- the provider is local,
- the languages include Hebrew, or none are picked and the computer's own language is Hebrew,
- the computer has 8 GB of memory or more,
- the model setting is Automatic (`small`, the app's first choice) or this model, and the user didn't pick `small`
  over it (`local_model_auto` turns off then).

The app's own local engine runs it, with faster-whisper."""
import locale
import os
import subprocess
import sys

from . import local_model
from .local_model import LocalModel

REPO = "ivrit-ai/whisper-large-v3-turbo-ct2"
NOTE = "Hebrew, most accurate: ivrit.ai's Whisper large-v3 turbo, Apache-2.0 licence (about 1.6 GB)"


def system_hebrew() -> bool:
    """True when the computer's language is Hebrew ('he' or the old code 'iw')."""
    names = [os.environ.get(name, "") for name in ("LC_ALL", "LC_MESSAGES", "LANG")]
    try:
        names.append(locale.getlocale()[0] or "")
    except ValueError:
        pass
    if sys.platform == "win32":
        try:
            import ctypes
            names.append("he" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0D else "")
        except (AttributeError, OSError):
            pass
    elif sys.platform == "darwin":
        try:
            names.append(subprocess.run(["defaults", "read", "-g", "AppleLocale"], capture_output=True, text=True, timeout=2).stdout)
        except (OSError, subprocess.SubprocessError):
            pass
    return any(name.strip().lower()[:2] in ("he", "iw") for name in names)


def speaks_hebrew(cfg) -> bool:
    codes = cfg.language_codes()
    return "he" in codes if codes else system_hebrew()


def wanted(cfg) -> bool:
    return cfg.provider == "local" and speaks_hebrew(cfg) and local_model.memory() >= local_model.MIN_MEMORY


def download():
    from faster_whisper.utils import download_model
    download_model(REPO)


def downloaded() -> bool:
    """All of it is on disk: a download cut short leaves the weights out, and loading would fetch them then.
    Asks the download cache alone: faster-whisper brings PyAV's libraries with it, which macOS checks on their
    first load after an install or an update, and the app started only after that, a minute or more later."""
    try:
        from huggingface_hub import try_to_load_from_cache
        return isinstance(path := try_to_load_from_cache(REPO, "model.bin"), str) and os.path.isfile(path)
    except Exception:
        return False


class HebrewModel(LocalModel):
    repo, note, name, size = REPO, NOTE, "the Hebrew model", "1.6 GB"

    def wanted(self, cfg) -> bool:
        return wanted(cfg)

    def on_disk(self) -> bool:
        return downloaded()

    def download(self):
        download()
