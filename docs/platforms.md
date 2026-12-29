# Platform notes

## macOS

Allow Microphone and Accessibility / Input Monitoring when prompted. `alt` is the Option key.

The recording pill is on by default: it shows the recording with its live level, the work after it, and problems. It never takes the keyboard, clicks go through it, and it stays out of the Dock and Cmd+Tab. So it can't open the settings as on Linux; a notification says what went wrong. It has no update tab either. Turn it off with **Show the recording pill**, and the beeps stay as you set them.

## Windows

Alt+Space normally opens the window menu. Stentor hides that press while you dictate.

The recording pill is written but has not been tried on real Windows, so it is off: turn on **Show the recording pill** in the settings (`desktop_indicator = true`) to try it. Otherwise you get the beeps.

## Linux

### The shortcut

The shortcut is Ctrl+Alt+Space, because the desktops keep Alt+Space for themselves (the window menu on GNOME, Xfce, Cinnamon and MATE, KRunner on KDE) and Stentor can't hide a key from them; `stentor doctor` says when the desktop uses your shortcut too.

The keyboard is read through `/dev/input`, so your user must be in the `input` group. The installer does this; log out and in once. In an X11 session the installer also adds the X11 keyboard library (`stentor[x11]`), so the shortcut works before that.

Without that group, bind a key in your desktop's keyboard settings instead: `stentor dictation toggle` on one key, or `dictation start` on its press and `dictation stop` on its release where the desktop has both (Sway: `bindsym --no-repeat F9 exec stentor dictation start` and `bindsym --release F9 exec stentor dictation stop`).

On a Wayland desktop that has the GlobalShortcuts portal (GNOME, KDE, Hyprland), Stentor asks the desktop for the shortcut when it cannot read the keyboard: approve the request if the desktop shows one. The desktop may assign another key or refuse, and the settings page says what it did; on Hyprland bind `io.github.stentor:dictation` in its config. This path has been tried on GNOME 51, and not yet on KDE or Hyprland. `STENTOR_HOTKEY_BACKEND=evdev`, `portal` or `pynput` picks one way.

On Wayland, bind your shortcut to a no-op in your compositor so a stray space isn't typed (niri: `Ctrl+Alt+Space repeat=false { spawn "true"; }`).

### Pasting

Pasting uses `wl-clipboard` + `wtype` (Wayland) or `xclip` + `xdotool` (X11). GNOME on Wayland does not accept `wtype`; install `ydotool`, or the text is left on the clipboard for you to paste.

### The recording pill

A recording pill is shown if [quickshell](https://quickshell.org) is installed; other setups use short beeps. When something goes wrong the pill's bars settle into a flat line and turn red, and a mark appears beside it for a moment: a crossed-out microphone or network sign, or a "!". A click opens the settings, which explain it. Without the pill you get a desktop notification.

## What has been tested

Stentor is a pre-release. It was tested end to end on Linux (Wayland, PipeWire) with a mock provider and the local model. The Windows and macOS code paths are unit-tested and run in CI, but the hotkey hooks, permissions and paste have not yet been tried on real machines of those systems. A live call to OpenAI has not been tested with this version either. The tray icon (Windows, macOS) and self-update on Windows have not been tried on a real machine yet.

The recording pill on macOS was run on one Intel Mac VM (macOS 26): the app, its hotkey and paste into TextEdit, with the microphone and the speech service faked; the no-microphone error was real. Focus stayed in TextEdit and clicks went through. Apple silicon, several displays, full-screen apps and a real microphone are untested. On Windows the pill has never run on a real machine.
