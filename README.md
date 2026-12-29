<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/hero-still.png">
    <img src="assets/hero.svg" alt="Alt and Space are held down while a helmet speaks and a small pill shows the voice. When the keys are let go, the voice's dots fly to the cursor and become text: an English sentence in an email, then a Hebrew sentence with an English word in a chat." width="550">
  </picture>
</p>

<h1 align="center">Stentor</h1>

<p align="center">
  Hold <b>Alt+Space</b> (<b>Ctrl+Alt+Space</b> on Linux), speak, let go. The text is typed at your cursor, in any app.<br>
  Free, open-source voice typing that can run entirely on your own computer.
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="docs/settings.md">Settings</a> ·
  <a href="docs/commands.md">Commands</a> ·
  <a href="docs/platforms.md">Platform notes</a> ·
  <a href="https://stentor-app.vercel.app">Website</a>
</p>

- **Mix languages in one sentence**, such as Hebrew with English words.
- **Hold to talk, or tap to start and stop.** Your music turns down while you dictate and comes back after.
- **Fix how it writes.** Give it your own word replacements, drop "um" and "uh", and set per app whether Enter follows the text.
- **Find what you said.** Dictations stay searchable on your computer for 7 days, or as long as you choose. Audio is never kept.

> [!NOTE]
> Stentor is a pre-release for Windows, macOS and Linux. It was tested end to end on Linux with Wayland and the local model. On Windows and macOS the code passes its automated tests, but the shortcut, permissions and pasting haven't been tried on a real machine yet, and a live call to OpenAI hasn't been tested with this version. [What has been tested](docs/platforms.md#what-has-been-tested)

## Install

macOS and Linux, in a terminal:

```sh
curl -fsSL https://stentor-app.vercel.app/install.sh | sh
```

Windows, in PowerShell:

```powershell
irm https://stentor-app.vercel.app/install.ps1 | iex
```

This installs Stentor and [uv](https://docs.astral.sh/uv/), starts Stentor now and at every login, and opens its settings in your browser. On Linux it also installs the audio and paste helpers and adds your user to the `input` group, so Stentor can see the shortcut. Both need `sudo`.

Then dictate something:

1. In the settings, install the offline engine. It is free and needs no account. It is a large download, and the first dictation also downloads the speech model.
2. Click into any text box.
3. Hold **Alt+Space** (**Option+Space** on a Mac, **Ctrl+Alt+Space** on Linux), say a sentence and let go.

The sentence appears at the cursor. If it doesn't, run `stentor doctor`: it checks the microphone, keyboard access and pasting, and gives a fix for each problem. On Linux you may have to log out and in once first. On a Mac, allow Microphone and Accessibility / Input Monitoring when asked.

<details>
<summary>Let an AI coding agent install it</summary>

Paste the prompt from [install/agent.md](install/agent.md) into Claude Code, Codex, Cursor or another agent. It installs Stentor, lets you choose where your speech is transcribed and runs the checks. If something can't be fixed, it shows you a GitHub issue to approve before posting it.

</details>

<details>
<summary>Install straight from GitHub with uv</summary>

```sh
uv tool install --python 3.13 git+https://github.com/Can-0f-Tuna/stentor
stentor service install
stentor settings
```

This installs the app alone, from the main branch: no Stentor Cloud, and no automatic Hebrew and English models. On Linux, install PortAudio and the [paste helpers](docs/platforms.md#pasting) yourself and add your user to the `input` group.

</details>

<details>
<summary>Coming from hold-dictate</summary>

Stentor was called hold-dictate until version 0.10. A hold-dictate install does not update itself to Stentor: run the install command above once. It installs Stentor, copies your settings, history and sign-in out of the old folder (which stays where it is), takes away the old start-at-login entry, and removes the old `hold-dictate` tool. Variables you set as `HOLD_DICTATE_*` are still read.

</details>

<details>
<summary>Uninstall</summary>

```sh
stentor service uninstall
uv tool uninstall stentor
```

Your settings and history stay in the folder that `stentor config` prints. Run that first if you want to delete them too.

</details>

## Where your speech is transcribed

You choose in the settings, and can change it at any time.

| | Cost | Where the audio goes |
| --- | --- | --- |
| **This computer** (default) | Free | Nowhere. It works offline once the model is downloaded |
| **Your own key** | What the service charges | Straight to OpenAI or another server you choose |
| **Stentor Cloud** | Paid subscription, not open yet | To our server, and from there to Groq for transcription. We don't store it |

The other server needs an OpenAI-style `/audio/transcriptions` endpoint. This computer is usually the slowest of the three. If a request to a service fails and the offline engine is installed, Stentor uses the local model instead.

Stentor Cloud is for people who don't want to set up a key or run a model. It will also clean up what you said, rewrite selected text by voice and learn the words you correct.

## What leaves your computer

With **This computer**, your audio and text stay on it. Stentor still goes online to download the speech model once and to look for a new version every 10 minutes; you can turn that check off.

With **Stentor Cloud**, the audio and the text its features work on go through our server to Groq, and we don't store them. The clean-up also sends the name of the app you dictate into and the title of its window.

An API key is saved in your user config file and sent only to the service it is for. If you sign in, Stentor may ask to use your recordings to improve its models. Nothing is shared unless you say yes, and dictations transcribed on this computer never are. The [privacy page](https://stentor-app.vercel.app/privacy) covers the account and Stentor Cloud.

## Good to know

- By default the text arrives all at once when you let go. It can also be typed while you speak, which can be a little less accurate.
- Per-app rules don't work on GNOME and KDE with Wayland, because they don't say which window is focused.
- GNOME on Wayland needs `ydotool` for pasting. Without it the text waits on the clipboard.
- The recording pill needs [quickshell](https://quickshell.org) on Linux and is off by default on Windows. Without it you hear short beeps.
- `stentor transcribe FILE` turns an audio or video file into text. The other [commands](docs/commands.md) cover history, updates and shortcuts bound by your desktop.

## What is open source

Everything that runs on your computer, under the [MIT license](LICENSE): the app, the package that adds the account, the Stentor Cloud client and the local Hebrew and English models, and the install scripts. The Stentor Cloud server and the website are separate, closed projects. The app works completely without them.

To work on the code, see [Development](docs/development.md). For a problem or an idea, [open an issue](https://github.com/Can-0f-Tuna/stentor/issues).
