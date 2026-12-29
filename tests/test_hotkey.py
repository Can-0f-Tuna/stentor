import os
import struct
import sys
import threading
import time

import pytest

from stentor.hotkey import EV_FORMAT, EvdevBackend, HoldDetector, parse_hotkey, parse_paste_last_hotkey

ALT, SPACE, SHIFT = 56, 57, 42


def test_parse():
    assert str(parse_hotkey("Alt+Space")) == "alt+space"
    assert str(parse_hotkey("option+space")) == "alt+space"
    assert str(parse_hotkey("ctrl+shift+d")) == "ctrl+shift+d"
    assert str(parse_hotkey("f9")) == "f9"


@pytest.mark.parametrize("bad", ["", "space", "alt+", "alt+shift", "alt+pageup", "foo+space"])
def test_parse_rejects(bad):
    with pytest.raises(ValueError):
        parse_hotkey(bad)


def test_hold_cycle():
    d = HoldDetector(parse_hotkey("alt+space"))
    assert d.feed("space", 57, True) is None  # no alt yet
    d.feed("space", 57, False)
    assert d.feed("alt", 56, True) is None
    assert d.feed("space", 57, True) == "start"
    assert d.feed("space", 57, True) is None  # no double start
    assert d.feed("space", 57, False) == "stop"
    assert d.feed("space", 57, True) == "start"  # alt still held
    assert d.feed("alt", 56, False) == "stop"  # releasing the modifier also stops
    assert d.feed("space", 57, False) is None


def test_left_and_right_alt():
    d = HoldDetector(parse_hotkey("alt+space"))
    d.feed("alt", 56, True)
    d.feed("alt", 100, True)
    d.feed("alt", 56, False)
    assert d.is_down("alt")
    assert d.feed("space", 57, True) == "start"


def _event(code, value):
    return struct.pack(EV_FORMAT, 0, 0, 1, code, value)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="evdev is Linux only")
def test_evdev_backend_reads_events():
    r, w = os.pipe()
    seq = [(ALT, 1), (SPACE, 1), (SPACE, 2), (SPACE, 0), (ALT, 0), (30, 1)]
    os.write(w, b"".join(_event(c, v) for c, v in seq))
    os.close(w)
    actions = []
    EvdevBackend([os.fdopen(r, "rb", buffering=0)]).run(HoldDetector(parse_hotkey("alt+space")), actions.append)
    assert actions == ["start", "stop"]


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="evdev is Linux only")
def test_typing_does_not_run_the_tick_at_every_key(monkeypatch):
    """The tick reads files, and it ran for every event of every key typed in any app."""
    r, w = os.pipe()
    ticks, reads = [], []

    class Keyboard:
        def fileno(self):
            return r

        def read(self, n):
            reads.append(n)
            return os.read(r, n)

    os.write(w, b"".join(_event(30, i % 2) for i in range(100)))

    def tick():
        ticks.append(time.monotonic())
        os.close(w)
    began = time.monotonic()
    EvdevBackend([Keyboard()]).run(HoldDetector(parse_hotkey("alt+space")), lambda action: None, on_tick=tick, tick_seconds=0.1)
    os.close(r)
    assert len(ticks) == 1 and ticks[0] - began >= 0.09 and len(reads) <= 3


@pytest.mark.skipif(sys.platform == "win32", reason="Linux keyboards; select() takes only sockets on Windows")
def test_a_keyboard_that_disappears_leaves_the_others_working():
    """A Bluetooth headset turning off made read() raise ENODEV, and the hotkey died with it (#1)."""
    class Gone:
        def __init__(self, r):
            self.r = r

        def fileno(self):
            return self.r

        def read(self, n):
            raise OSError(19, "No such device")

    gone_r, gone_w = os.pipe()
    os.write(gone_w, b"x")  # readable, so select() hands it to the loop
    r, w = os.pipe()
    os.write(w, b"".join(_event(c, v) for c, v in [(ALT, 1), (SPACE, 1), (SPACE, 0), (ALT, 0)]))
    os.close(w)
    actions = []
    EvdevBackend([Gone(gone_r), os.fdopen(r, "rb", buffering=0)]).run(HoldDetector(parse_hotkey("alt+space")), actions.append)
    assert actions == ["start", "stop"]
    os.close(gone_r), os.close(gone_w)


def test_a_keyboard_that_comes_back_is_opened_again(tmp_path, monkeypatch):
    device = tmp_path / "event7"
    device.write_bytes(b"")
    listed = [str(device)]
    monkeypatch.setattr("stentor.hotkey.keyboard_devices", lambda: list(listed))
    backend = EvdevBackend()
    first = backend.devices[0]
    backend._drop(first)
    assert backend.devices == [] and first.closed
    backend.rescan()
    backend.rescan()  # looking twice opens it once
    assert [backend.paths[d] for d in backend.devices] == [str(device)]


def test_two_hotkeys_the_more_specific_wins():
    d = HoldDetector(parse_hotkey("alt+space"), parse_hotkey("alt+shift+space"))
    d.feed("alt", 56, True)
    assert d.feed("space", 57, True) == "start"
    assert d.feed("shift", 42, True) is None  # one at a time
    assert d.feed("space", 57, False) == "stop"
    assert d.feed("space", 57, True) == "second:start"  # alt and shift are down now
    assert d.feed("space", 57, True) is None
    assert d.feed("shift", 42, False) == "second:stop"  # letting go of any part of it stops
    assert d.feed("space", 57, False) is None
    assert d.feed("space", 57, True) == "start"
    assert d.feed("alt", 56, False) == "stop"


def test_second_hotkey_can_change_or_turn_off_while_held():
    d = HoldDetector(parse_hotkey("alt+space"), parse_hotkey("ctrl+e"))
    d.feed("ctrl", 29, True)
    assert d.feed("e", 18, True) == "second:start"
    assert d.set_hotkey(parse_hotkey("alt+d")) is None  # dictation wasn't running
    assert d.set_second_hotkey(None) == "second:stop"
    d.feed("e", 18, False)
    assert d.feed("e", 18, True) is None  # off
    assert [str(h) for h in d.hotkeys()] == ["alt+d"]


def test_paste_last_uses_hotkey_syntax_and_can_be_off():
    main = parse_hotkey("alt+space")
    assert parse_paste_last_hotkey("", main, None) is None
    assert str(parse_paste_last_hotkey("Control + Option + V", main, None)) == "alt+ctrl+v"
    with pytest.raises(ValueError, match="Invalid paste-last shortcut"):
        parse_paste_last_hotkey("v", main, None)


def test_paste_last_fires_once_per_press_and_can_change_live():
    d = HoldDetector(parse_hotkey("alt+v"), paste_last=parse_hotkey("ctrl+alt+v"))
    d.feed("alt", 56, True)
    d.feed("ctrl", 29, True)
    assert d.feed("v", 47, True) == "paste-last"
    assert d.feed("v", 47, True) is None  # pynput can report repeats
    assert d.feed("v", 47, False) is None  # no recording to stop
    assert d.feed("v", 47, True) == "paste-last"
    d.feed("v", 47, False)
    d.paste_last = None
    assert d.feed("v", 47, True) == "start"
    assert d.feed("v", 47, False) == "stop"


def test_wait_released():
    d = HoldDetector(parse_hotkey("alt+space"))
    d.feed("alt", 56, True)
    assert d.wait_released(0.05) is False
    threading.Timer(0.05, lambda: d.feed("alt", 56, False)).start()
    assert d.wait_released(1.0) is True


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="evdev is Linux only")
def test_evdev_backend_reports_which_hotkey():
    ev = lambda code, value: struct.pack(EV_FORMAT, 0, 0, 1, code, value)
    r, w = os.pipe()
    seq = [(56, 1), (57, 1), (57, 0), (42, 1), (57, 1), (57, 0), (42, 0), (56, 0)]
    os.write(w, b"".join(ev(c, v) for c, v in seq))
    os.close(w)
    actions = []
    detector = HoldDetector(parse_hotkey("alt+space"), parse_hotkey("alt+shift+space"))
    EvdevBackend([os.fdopen(r, "rb", buffering=0)]).run(detector, actions.append)
    assert actions == ["start", "stop", "second:start", "second:stop"]


@pytest.fixture
def fake_pynput(monkeypatch):
    """A pynput whose listener sends Alt+Space down and up from start(), the way the OS hook calls it."""
    import types

    class Key:
        def __init__(self, name):
            self.name = name

    class Listener:
        def __init__(self, on_press, on_release, **kw):
            self.on_press, self.on_release, self.done = on_press, on_release, False

        def start(self):
            for key, down in [("alt", True), ("space", True), ("space", False), ("alt", False)]:
                (self.on_press if down else self.on_release)(Key(key))
            self.done = True

        def is_alive(self):
            return not self.done

    keyboard = types.SimpleNamespace(Key=Key, Listener=Listener)
    monkeypatch.setitem(sys.modules, "pynput", types.SimpleNamespace(keyboard=keyboard))
    monkeypatch.setitem(sys.modules, "pynput.keyboard", keyboard)
    monkeypatch.setattr(sys, "platform", "linux")  # no Windows filter or macOS tap in the fake


def test_the_os_hook_returns_before_the_recording_starts(fake_pynput):
    from stentor.hotkey import PynputBackend
    release, actions = threading.Event(), []

    def slow(action):  # opening the microphone can wait on a macOS prompt
        release.wait(5)
        actions.append(action)

    thread = threading.Thread(target=PynputBackend().run, args=(HoldDetector(parse_hotkey("alt+space")), slow), kwargs={"tick_seconds": 0.01})
    thread.start()
    thread.join(2)
    assert not thread.is_alive() and actions == []  # the hook came back while the first action still waits
    release.set()
    for _ in range(100):
        if len(actions) == 2:
            break
        threading.Event().wait(0.02)
    assert actions == ["start", "stop"]


def test_macos_waits_for_accessibility_and_then_listens_without_a_restart(fake_pynput, monkeypatch):
    from stentor import hotkey, macos
    monkeypatch.setattr(sys, "platform", "darwin")
    answers = iter([False, False, True])
    monkeypatch.setattr(hotkey, "_mac_trusted", lambda: next(answers, True))
    monkeypatch.setattr(macos, "ask_accessibility", lambda: None)
    monkeypatch.setattr(macos, "grantee", lambda: ("python3.12", "/opt/py/bin/python3.12"))
    monkeypatch.setattr(hotkey.time, "sleep", lambda s: None)
    backend, problems, actions = hotkey.PynputBackend(), [], []
    backend.on_problem = problems.append
    backend.run(HoldDetector(parse_hotkey("alt+space")), actions.append, tick_seconds=0.01)
    assert len(problems) == 2 and problems[1] == ""
    assert "Accessibility" in problems[0] and problems[0].endswith("\n    /opt/py/bin/python3.12")
    for _ in range(100):
        if len(actions) == 2:
            break
        threading.Event().wait(0.02)
    assert actions == ["start", "stop"]  # the listener started once it was allowed


def test_a_letter_is_known_by_its_key_not_by_what_it_types():
    """ctrl+alt+v: with Option held V types "√" on macOS and with Ctrl a control character, and in the Hebrew
    layout it types "ה"; the key is still V."""
    from stentor.hotkey import _key_name
    for typed in ("√", "\x16", "ה"):
        assert _key_name(9, typed, "darwin") == "v"
        assert _key_name(0x56, typed, "win32") == "v"
    assert _key_name(29, "º", "darwin") == "0"
    assert _key_name(None, "V", "linux") == "v"  # X11 tells the letter itself
    assert _key_name(None, None, "darwin") is None


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="a Linux desktop's own shortcuts")
def test_doctor_names_what_the_desktop_does_with_the_hotkey(tmp_path, monkeypatch):
    """Alt+Space opens Xfce's window menu and KDE's KRunner; Stentor can't keep the key from them."""
    import subprocess
    from stentor import hotkey
    from stentor.hotkey import desktop_keeps, parse_hotkey
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/xfconf-query" if name == "xfconf-query" else None)
    xfce = "/xfwm4/custom/<Alt>space   popup_menu_key\n/xfwm4/custom/<Primary><Alt>Down   down_workspace_key\n"
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, xfce, ""))
    assert desktop_keeps(parse_hotkey("alt+space")) == "Xfce's popup_menu_key"
    assert desktop_keeps(parse_hotkey("ctrl+alt+space")) == ""
    monkeypatch.setattr("shutil.which", lambda name: None)
    (tmp_path / "kglobalshortcutsrc").write_text(
        "[krunner.desktop]\n_launch=Alt+Space\\tAlt+F2\\tSearch,Alt+Space\\tAlt+F2\\tSearch,KRunner\n")
    assert desktop_keeps(parse_hotkey("alt+space")) == "KDE's KRunner"
    assert desktop_keeps(parse_hotkey("ctrl+alt+space")) == ""
    assert hotkey  # the module, for the patches above
