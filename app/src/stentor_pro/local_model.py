"""A local model that the settings can name besides the Whisper sizes the app has itself: whether Automatic means it, its
download, and its row in the list. HebrewModel, EnglishModel and InstantHebrew say what each one is and when it fits.

The download runs in the background with a notice before and after, and the model in use stays until it is done: a
dictation never waits minutes for it."""
import os
import sys
import threading
import time

from stentor.providers import TranscribeError

AUTOMATIC = "small"  # what the app's Automatic stores
MIN_MEMORY = 7 * 2**30  # an "8 GB" computer reports a little under 8 GiB
FIELD = "local_model_auto"  # False once you pick another model than Automatic means
FIELDS = {FIELD: True}


def memory() -> int:
    """Bytes of memory in the computer, 0 when it can't tell."""
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("free", ctypes.c_ulonglong), ("pagefile", ctypes.c_ulonglong), ("pagefree", ctypes.c_ulonglong),
                            ("virtual", ctypes.c_ulonglong), ("virtualfree", ctypes.c_ulonglong), ("extended", ctypes.c_ulonglong)]
            status = Status()
            status.length = ctypes.sizeof(Status)
            return status.total if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else 0
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (ValueError, OSError, AttributeError):
        return 0


class Engine:
    """A model this package runs itself: in memory from its first use until a stretch without any."""

    def __init__(self):
        self.model = None
        self.used = 0.0
        self.lock = threading.Lock()  # the live words and the final text can ask at the same time

    def open(self):
        """The model, read from disk."""
        raise NotImplementedError

    def run(self, model, audio) -> str:
        raise NotImplementedError

    def load(self):
        if self.model is None:
            self.model = self.open()
        return self.model

    def transcribe(self, audio) -> str:
        with self.lock:
            text = self.run(self.load(), audio)
            self.used = time.monotonic()
            return text

    def unload_idle(self, seconds: float):
        if self.model is not None and time.monotonic() - self.used >= seconds and self.lock.acquire(blocking=False):
            try:
                self.model = None
            finally:
                self.lock.release()


def settle(models: list, new, changes: dict):
    """At each save: the local model the settings should have."""
    if "local_model" in changes:
        new.extra[FIELD] = new.local_model == AUTOMATIC  # or a model says that Automatic means it
    for model in models:
        model.release(new)
    for model in models:
        model.check(new, changes)


class LocalModel:
    repo = ""  # its name in the settings
    note = ""  # its row in the list
    name = ""  # in the notices: "the Hebrew model"
    size = ""
    engine = None  # what runs it here; without one the app's own local engine does

    def __init__(self):
        self.ready = None  # downloaded: None until checked, then True once it is
        self.fetching = None  # the download thread
        self.picked = False  # you chose this model before it was here: it goes in when the download is done
        self.settled = False  # the settings have had the model they should have since the app started
        self.cfg = self.save = None  # the running app's, and its settings server's save, once it has started
        self.notify = lambda message: None
        self.lock = threading.Lock()

    # ---------- what each model says about itself ----------

    def usable(self, cfg) -> bool:
        """It can do these settings' dictations at all. Where it can't, the setting goes back to Automatic."""
        return True

    def wanted(self, cfg) -> bool:
        """It would be the better Automatic choice here."""
        return False

    def on_disk(self) -> bool:
        raise NotImplementedError

    def download(self):
        raise NotImplementedError

    # ---------- transcribing ----------

    def takes(self, cfg) -> bool:
        """The settings name this model and it runs here, so its dictations don't go to the app's own local engine."""
        return self.engine is not None and cfg.provider == "local" and cfg.local_model == self.repo

    def transcribe(self, speech) -> str:
        try:
            return self.engine.transcribe(speech)
        except Exception as e:  # the type only: nothing of the audio or the text
            print(f"stentor: {self.name} failed ({type(e).__name__})", file=sys.stderr, flush=True)
            raise TranscribeError(f"{self.name} didn't run ({type(e).__name__}). Pick another model in the settings.",
                                  f"{self.title()} didn't run. Pick another model in the settings.") from None

    # ---------- the setting ----------

    def title(self) -> str:
        return self.name[0].upper() + self.name[1:]

    def is_ready(self) -> bool:
        if not self.ready:
            self.ready = self.on_disk()
        return self.ready

    def recommended(self, cfg) -> str:
        """What Automatic means for these settings right now, as far as this model goes."""
        return self.repo if self.wanted(cfg) and self.is_ready() else AUTOMATIC

    def models(self, rows: list, cfg) -> list:
        """The list of local models with this one in it while it can run: first while Automatic means it."""
        rest = [row for row in rows if row[0] != self.repo]
        if not self.usable(cfg):
            return rest
        if self.is_ready():
            row = [self.repo, self.note]
            return [row] + rest if self.wanted(cfg) else rest + [row]
        status = "downloading" if self.fetching and self.fetching.is_alive() else "downloads when you pick it"
        return rest + [[self.repo, f"{self.note}; {status}"]]

    def release(self, new):
        """At each save, through settle(): settings this one can't serve go back to Automatic."""
        if new.local_model == self.repo and not self.usable(new):
            new.local_model, new.extra[FIELD] = AUTOMATIC, True

    def check(self, new, changes: dict):
        """At each save, through settle(): the model the settings should have. Never changes one you chose yourself."""
        if not self.usable(new):
            return
        wanted = self.wanted(new)
        if "local_model" in changes:  # you chose; it stays Automatic only if you picked what Automatic means here
            self.picked = new.local_model == self.repo
            if wanted:
                new.extra[FIELD] = new.local_model in (self.repo, self.recommended(new))
        if new.local_model == self.repo and not self.is_ready():
            self.fetch()
            new.local_model = AUTOMATIC  # until it is here; the download saves it when it is done
        elif new.extra.get(FIELD, True) and new.local_model in (AUTOMATIC, self.repo):
            if wanted and not self.is_ready():
                self.fetch()
            new.local_model = self.recommended(new)

    def started(self, cfg, save, notify):
        self.cfg, self.save, self.notify = cfg, save, notify
        self.tick()

    def tick(self):
        """Frees the model when it has not been used for a while, and, until it has worked once, saves the model the
        settings should have. A save the settings refuse (a value they can't take) is tried again at the next tick."""
        cfg = self.cfg
        if cfg is None:
            return
        if self.engine:
            self.engine.unload_idle(cfg.idle_unload_seconds)
        if self.settled:
            return
        if cfg.local_model == self.repo and not self.usable(cfg):
            pass  # release() puts another in
        elif not cfg.extra.get(FIELD, True) or cfg.local_model not in (AUTOMATIC, self.repo) or cfg.local_model == self.recommended(cfg):
            self.settled = True
            if cfg.extra.get(FIELD, True) and self.wanted(cfg) and not self.is_ready():
                self.fetch()  # the download saves it
            return
        try:
            self.save({})  # release() and check() pick the model
            self.settled = True
        except ValueError:
            pass

    # ---------- the download ----------

    def fetch(self):
        with self.lock:
            if self.ready or (self.fetching and self.fetching.is_alive()):
                return
            self.fetching = threading.Thread(target=self._download, daemon=True)
            self.fetching.start()

    def _download(self):
        self.notify(f"Downloading {self.name} ({self.size}). Dictation works as before until it is ready.")
        try:
            self.download()
        except Exception as e:  # offline, or the disk is full: the next start tries again
            print(f"stentor: {self.name} didn't download ({type(e).__name__}); staying on {AUTOMATIC}", file=sys.stderr, flush=True)
            return
        self.ready = True
        if self.save is None:
            return
        try:
            self.save({"local_model": self.repo} if self.picked else {})
        except ValueError:  # refused by the settings: tick() tries again
            self.settled = False
            return
        self.notify(f"{self.title()} is ready. Your next dictation uses it.")
