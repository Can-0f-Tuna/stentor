"""Hears each recording while it is made (the app's `listen` hook), so that less is left to do when the key comes up.

Listener ends the recording as soon as the voice has ended. The app keeps the microphone on for 0.2 s after the
release, because people let go before the last word is out; most of the time they don't, and that wait was for
nothing. This is for every transcriber: Stentor's cloud, a key of your own, the local models.

StreamListener also transcribes as you speak, with a model that can. At each pause it works out the text so far, so when
you let go after one the text is already there."""
import sys
import threading
import time

from . import zipformer
from .silence import Ending


class Listener:
    def __init__(self, recorder):
        self.blocks = recorder.chunks
        self.ending = Ending()
        self.taken = self.samples = 0  # of what was recorded: blocks, and the samples in them
        self.tail = None
        self.over = threading.Event()  # nothing more to hear
        self._news = threading.Event()
        recorder.on_block = self._news.set
        self.thread = threading.Thread(target=self._listen, daemon=True)
        self.thread.start()

    def release(self, tail):
        self.tail = tail
        self._news.set()

    def close(self):
        self.over.set()
        self._news.set()

    def _listen(self):
        try:
            while not self.over.is_set():
                self._news.wait()
                self._news.clear()
                self._hear()
        except Exception as e:  # the type only: nothing of the audio. The recording runs its whole length then
            print(f"stentor: listening along failed ({type(e).__name__})", file=sys.stderr, flush=True)
        finally:
            self.over.set()

    def _hear(self):
        tail = self.tail  # before the blocks: what is recorded after it is not needed to decide
        blocks = self.blocks[self.taken:]
        self.taken += len(blocks)
        for block in blocks:
            self.samples += len(block)
            self._take(block, self.ending.feed(block))
        if tail and self.samples >= tail.released and self.ending.ended():
            tail.end()
            self.over.set()

    def _take(self, block, voice: bool):
        pass


class StreamListener(Listener):
    """`engine` runs a zipformer.Model. It is loaded while you speak, if it isn't in memory yet."""

    def __init__(self, recorder, engine):
        self.engine = engine
        self.stream = None
        self.answer = None  # the text up to a pause that still lasts
        self.failed = False
        super().__init__(recorder)

    def _hear(self):
        try:
            with self.engine.lock:
                if self.stream is None:
                    self.stream = zipformer.Stream(self.engine.load())
                super()._hear()
                self.engine.used = time.monotonic()
                self.stream.advance()
                if self.answer is None and self.ending.asks():
                    self.answer = self.stream.result()
        except Exception:
            self.failed = True
            raise

    def _take(self, block, voice: bool):
        self.stream.pcm += block.astype("<i2", copy=False).tobytes()
        if voice:
            self.answer = None

    def text(self):
        """Once the recording has stopped. None when listening failed: the whole clip is transcribed then."""
        self.close()
        self.thread.join()
        if self.failed:
            return None
        self._hear()  # what came after the last look
        if not self.ending.heard:
            return "", "nobody spoke"
        return self.stream.result() if self.answer is None else self.answer, "as you spoke"
