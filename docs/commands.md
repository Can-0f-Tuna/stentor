# Commands

| Command | Does |
| --- | --- |
| `stentor settings` | Opens the settings page |
| `stentor setup` | Guided setup in the terminal (safe to run again) |
| `stentor doctor` | Checks microphone, keyboard access, paste helpers and API key. `--offline` stays on this computer, `--json` is for scripts |
| `stentor history` | Lists saved dictations. Also `history search WORDS`, `history delete ID`, `history clear` |
| `stentor transcribe FILE` | Transcribes WAV, MP3, M4A, MP4, MOV, FLAC, OGG, WebM or AIFF. Formats other than WAV need PyAV (included in `stentor[local]`) or `ffmpeg` on `PATH` |
| `stentor offline` | Installs the offline engine, to dictate without internet |
| `stentor service install\|uninstall\|status` | Start at login |
| `stentor update` | Installs the latest release now |
| `stentor paste-last` | Pastes the last dictation again (also available as a shortcut in Settings) |
| `stentor dictation start\|stop\|toggle` | Starts or stops a recording, as the hotkey would. For a key bound in your desktop's own keyboard settings |
| `stentor copy-last` | Copies the last dictation to the clipboard (also in the tray menu) |
| `stentor config` | Prints the config file path |

`stentor --help` lists them all, and `stentor <command> --help` shows the options of one.
