# Development

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
```

The `app/` package's tests, with the app from this checkout:

```sh
cd app
uv run --no-project --with pytest --with-editable .. --with-editable . pytest -q tests
```

Install the core with `--with-editable ..` as above: with `--with ..`, uv may reuse a cached build of the core from before your last change, even with `--refresh-package stentor`.

## Repository layout

- `src/stentor`, `tests/`: the app itself, the `stentor` package (`pyproject.toml` at the root).
- `app/`: the `stentor-pro` package (`app/src/stentor_pro`, `app/tests`, its own `app/pyproject.toml`): the account and sign-in, the Stentor Cloud client, the clean-up and edit-by-voice client, the extra local models for Hebrew and English, listening along while you speak, the voice check (Silero VAD) and the opt-in recordings client. It plugs into the app through the `stentor.extensions` entry point group; `src/stentor/extensions.py` lists what an extension can do. The install command on the website brings both; the scripts in `install/` and a plain `uv tool install` bring only the app.
- `install/`: the install scripts.

## Releases

Releases are made by pushing a tag that matches `__version__` in `src/stentor/__init__.py`:

```sh
git tag vX.Y.Z && git push origin vX.Y.Z
```

The Release workflow runs the tests and publishes the GitHub release as a pre-release, which copies installed from GitHub skip. `gh release edit <tag> --prerelease=false --latest=false` lets them pick it up, within 10 minutes. Never mark a Stentor release **Latest**: that label stays on hold-dictate 0.9.4, so copies installed before the rename (which can only update to a package called hold-dictate) stay where they are.

Copies from the official install command follow `stentor-release.json` on the website instead of the GitHub flag.
