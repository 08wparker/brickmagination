# Security

## The important one: brickmagination runs Python written by a language model

`brickmagination build`, `run`, `refine`, `run-modules` and `instructions` ask a Gemini model to write a Python script, and then
**execute that script on your computer**. The model's output depends on your prompt and on any reference image, and it can
be steered by text inside an image or prompt (prompt injection). Treat every generated script as untrusted code.

### What happens today

- The script runs in a separate Python process (`engine.run_build_script`), started with the run folder as its working
  directory, under a timeout (120 s per script by default; 3,600 s for the booklet). On timeout that process is killed.
- Before it starts, a static check (`src/brickmagination/guard.py`) parses the script and refuses to run it if it imports
  anything outside `brickagent`, `brickmagination.kit`, `math`, `itertools`, `functools`, `random`, `dataclasses`, `typing`,
  `collections`; uses names such as `open`, `exec`, `eval`, `compile`, `__import__`, `getattr`, `os`, `sys`, `subprocess`,
  `socket`, `pathlib`, `shutil`; or touches dunder or underscore-private attributes. The reason goes back to the model as an
  ordinary tool result, so it can fix the script, and the script is not run.
- The process gets a copy of your environment with every variable whose name contains `KEY`, `TOKEN`, `SECRET` or
  `PASSWORD` removed (case-insensitive). The Gemini key is therefore not visible to scripts.
- The key is held in memory, sent only in an HTTP header to Google, and never written to run folders, transcripts or logs.

### What this does NOT protect against

**The static check is a guard rail, not a sandbox.** It stops common accidents and obvious mischief. It does not stop a
determined or lucky script: Python is too dynamic to police by reading the source, and the allowed modules expose other
modules and objects as attributes. We block the ones we know of; we cannot promise there are no others. Also:

- The process runs as you. It can read and write any file you can, use the network, and start other programs, unless the
  static check stops the code that tries.
- Variables not named like secrets stay visible: for example `SSH_AUTH_SOCK`, `DATABASE_URL`, `HOME`, `PATH`, or a secret
  stored under an unusual name.
- Nothing limits memory, CPU or disk use, only wall-clock time. The timeout kills the script's own process, not anything it
  started.
- The same applies to `uv run` of anything you did not write. LPub3D is a separate program that opens files brickmagination
  generates; brickmagination does not sandbox it.

### What to do

- For prompts or images you do not trust, **run brickmagination in a container or a VM** with no mounted secrets, no access to
  your home folder, and only the network access it needs (Google's API). A throwaway VM or a Docker container with a
  mounted run folder is enough.
- Keep your API key in a project-scoped key with a spending limit, so a leaked key costs little. Revoke it if in doubt.
- Do not run scripts from a run folder you got from someone else (`brickmagination instructions <folder>` runs its `build.py`;
  it is checked first, with the same limits as above).
- Read `runs/<run>/build.py` before sharing a run folder, and never share `.env`.

## Reporting a vulnerability

Please do not open a public issue. Use GitHub's private vulnerability reporting (the repository's Security tab, "Report a
vulnerability"). Include the brickmagination version, what you did, and what happened. This is a hobby project: expect a reply
within about a week, not a service-level agreement.

## Supported versions

Only the latest release on `main`.
