# Settings

A local page at `http://127.0.0.1:47811` that only this computer can open. Open it from the tray icon next to the clock (Windows), the menu-bar icon (macOS), **Stentor settings** in the app menu (Linux), or `stentor settings`. It sets:

- where your speech is turned into text: Stentor Cloud, this computer, or a service you have a key for (with a check that the key works)
- the model: Automatic uses the one we recommend for that service; **Choose another** lets you pick one
- the languages you speak (pick as many as you like, for example Hebrew and English), the hotkey (press the keys to record it), and how it works: **hold** to talk (the default), **tap or hold** (a quick tap starts, the next tap stops; holding longer works like hold) or **tap to start and stop**. In the tap modes it can stop by itself after a few seconds of quiet
- **Paste last dictation** records a shortcut to paste your last dictation again. It starts off disabled. Pick a different shortcut from those used to record.
- when the text is typed: all at once when you finish (the default), or as you speak, into the text box you are in, in steps of a few seconds. Typed words can't be corrected, so it can be a little less accurate. It sends a short request every few seconds, which counts toward your speech service's limits. On Windows and macOS, while the shortcut is held, the text waits until you let go. It is not used with a text hook, or the copy-only and do-nothing app rules
- what happens to music and videos while you dictate: turned down (the default), silenced, or left alone. On macOS this reaches only Spotify and Music
- sounds, and the recording pill: style (Dots, the default, or the original Lines), colour, position and size. On Windows the pill is off until you turn it on, because it hasn't been tried there yet
- automatic updates
- text clean-up: drop phrases Whisper invents from noise ("Thanks for watching", on by default), remove filler words (um, uh, אה, אממ), turn spoken punctuation into symbols ("comma" / "פסיק", "new line" / "שורה חדשה"), and your own word replacements (a Hebrew word also matches with a joined prefix: "ורסל" → "Vercel" turns "בורסל" into "ב-Vercel")
- pasting: press Enter after pasting, and rules per app (paste without Enter, paste and press Enter, Ctrl+Shift+V, copy only, or do nothing). The page shows the last dictation and which app it went to
- history: how long dictations are kept (see [History](#history)), with search, copy, delete and clear
- health: the same checks as `stentor doctor`, with one fix for each failed item and a **Check again** button. On macOS it names the permission that is missing. It looks only at this computer, so the key is checked as saved; **Check and save** under Transcription tries it with the service
- a text hook (Advanced): a shell command that gets the text on stdin; what it prints is pasted instead, empty output keeps the text, exit code 77 pastes nothing. It has 5 seconds and sees `STENTOR_APP` and `STENTOR_PROVIDER`

Changes apply immediately; no restart needed. Prefer the terminal? `stentor setup` still works.

The defaults suit most people. On a new install the only thing you have to choose is [where your speech is transcribed](../README.md#where-your-speech-is-transcribed).

## Local models

With **This computer**, Automatic starts with Whisper `small` through faster-whisper. With the official install and 8 GB of memory or more it can move to a model made for your language, which downloads in the background while the current one keeps working:

| You dictate | Automatic uses | Download |
| --- | --- | --- |
| English as the only picked language, with no spelling hint or learned words | NVIDIA Parakeet TDT 0.6B v2 | about 620 MB |
| Hebrew among the picked languages, or none picked on a computer set to Hebrew | ivrit.ai Whisper large-v3 turbo | about 1.6 GB |
| Anything else | Whisper `small` | on first use |

With Hebrew as the only picked language, **Choose another** also offers **Hebrew, instant** (Yakov Kolani's streaming Zipformer, 72 MB). It transcribes while you speak, so the text is there right after you let go, and it needs far less memory. It writes English words badly and takes no spelling hint, so Automatic never picks it.

If a request to a speech service fails and the offline engine is installed, Stentor falls back to the local model.

## History

Dictations that were pasted are kept in `history.json`, beside `config.toml`: the final text, what was heard, the time and the app. Audio is never kept, and the file never leaves your computer. It is readable only by you on Linux and macOS.

Keep them for 1, 7 (the default), 30, 90 or 365 days, or Off. A new install starts at 7 days. If you used Stentor before history existed it stays Off until you turn it on. The newest 2000 entries and 4 MB are kept at most, and the oldest go first.

Off stops saving new dictations and deletes nothing. **Clear all**, or `stentor history clear`, deletes them. Apps with a copy-only or do-nothing rule are never saved, nor is text a hook stops, a paste that failed, or a recording made with an extension's second shortcut. `paste-last` and `copy-last` don't use the file: they work from memory, with history on or off.

## Updates

Stentor looks for a new version every 10 minutes and, while you are not dictating, installs it and restarts itself. A copy from the official install command asks `stentor-app.vercel.app`; one installed straight from GitHub asks GitHub. Turn this off in the settings.

When an update is waiting (automatic updates off, or the install failed), the recording pill on Linux shows a small **!** tab; click it to install, or run `stentor update`.

## Shortcuts

Hotkey format: modifiers (`alt`, `ctrl`, `shift`, `super`) plus one key (`space`, a-z, 0-9, f1-f12), for example `ctrl+alt+d`.

After you let go, the microphone stays on for up to 200 ms, because the last word often isn't over yet. With the official install it stops sooner once your voice has ended, which the Silero voice detector tells from other sounds. The stop sound and your music come back at the release itself. A clip with no speech before the release stays silent, whatever comes after it.

## Per-app rules

The app is told apart by its window class on X11, Hyprland, Sway and niri, by its name on macOS and its program name on Windows. GNOME and KDE on Wayland do not say which window is focused, so per-app rules do not apply there.

## Config file

Settings live in a TOML file: `~/.config/stentor/config.toml` (Linux), `~/Library/Application Support/stentor/config.toml` (macOS), `%APPDATA%\stentor\config.toml` (Windows).

| Option | Values |
| --- | --- |
| `provider` | `local`, the default, `openai` or `custom` |
| `api_key` | the key for your own service |
| `base_url` | for `custom` |
| `model` | empty = Automatic |
| `languages` | comma-separated codes such as `"he,en"`; empty means any language |
| `prompt` | spelling hint: words and names to spell your way |
| `hotkey` | see [Shortcuts](#shortcuts) |
| `paste_last_hotkey` | for example `ctrl+alt+v`, empty = off, the default |
| `hotkey_mode` | `hold`, `auto` or `toggle` |
| `silence_stop` | seconds, 0 = off |
| `live_text` | type while you speak, off by default |
| `local_model` | a faster-whisper model name or Hugging Face repo |
| `local_fallback` | use the local model when a request fails, on by default |
| `beeps` | short sounds on start, stop and error |
| `background_audio` | `lower`, `mute` or `off` |
| `min_hold` | seconds; shorter presses are ignored (0.3) |
| `timeout` | seconds before a request is given up (15) |
| `auto_update` | on by default |
| `desktop_indicator` | the pill on macOS and Windows |
| `overlay_style` | `dots` or `lines` |
| `overlay_bg` | the pill's background colour |
| `overlay_bars` | the pill's bar colour |
| `overlay_position` | `bottom` or `top` |
| `overlay_size` | 0.75 to 1.5 |
| `drop_hallucinations` | on by default |
| `remove_fillers` | off by default |
| `filler_words` | comma-separated, empty = built-in |
| `spoken_punctuation` | off by default |
| `word_overrides` | a table: `{ "get hub" = "GitHub" }` |
| `history_days` | 0 = off |
| `auto_submit` | press Enter after pasting, off by default |
| `app_rules` | a table: `{ "slack" = "submit", "keepassxc" = "off" }`; values `paste`, `submit`, `shift`, `clipboard`, `off`; a name matches part of the app name |
| `post_hook` | the text hook |
