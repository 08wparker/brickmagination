# Contributing

Small fixes and clear bug reports are welcome. This is a hobby project, so replies may be slow.

- Open an issue first for anything bigger than a small fix.
- Set up: see "Install" in the README, then `uv run python -m bricknet fetch-meshes`.
- Run the tests for the files you changed, by name, for example
  `uv run pytest tests/test_guard.py tests/test_engine.py`. The suite in `.github/workflows/tests.yml` runs offline: it needs
  no API key and skips tests that need LPub3D. Do not add tests that call the Gemini API or cost money; the one live test is
  opt-in (`BRICKMAGINATION_LIVE=1`).
- Never commit a key, a `.env` file, a run folder (`runs/` is git-ignored) or your personal set list and palette (`inventory/` is git-ignored). Inventory tests use a small made-up fixture and must not call Rebrickable. Install the secret scan:
  `pip install pre-commit && pre-commit install`.
- Never pass `--fade-steps` or `--highlight-step` to LPub3D (see the README), and start LPub3D only through
  `src/brickmagination/lpub.py`.
- Changes to what a model-written script may do (`src/brickmagination/guard.py`) need a test in `tests/test_guard.py` and a note
  in `SECURITY.md`.
- Keep the style of the surrounding code. Plain language in docs and messages.

By contributing you agree your work is released under the MIT licence in `LICENSE`.
