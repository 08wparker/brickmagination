"""Instructions PDF for a finished run: rebuild the model from the run's build.py and call make_instructions.

The build script is untrusted model code and BRICKAGENT_SET is per-process, so both the rebuild and the booklet run
in one scrubbed-environment subprocess (palette env only), with the run folder as working directory.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from .palette import write_palette

_MARK = "BRICKMAGINATION_BOOKLET:"
_RUNNER = f"""
import json, runpy, sys
from pathlib import Path
import brickagent
from brickmagination.instructions import make_instructions
script, out, title, ref = sys.argv[1:5]
model = runpy.run_path(script, run_name="build_script")["build"]()
brickagent.check(model)
info = make_instructions(model, out, title, ref or None)
print("{_MARK}" + json.dumps({{k: str(v) if isinstance(v, Path) else v for k, v in info.items()}}))
"""


def resolve_run(path: str | Path) -> Path:
    """A run folder, or a build.py / model.mpd inside one, -> the run folder."""
    p = Path(path).resolve()
    d = p if p.is_dir() else p.parent
    if not (d / "build.py").exists():
        raise FileNotFoundError(f"no build.py in {d}: instructions need the build script, not just an .mpd")
    return d


def make_booklet(run: str | Path, title: str | None = None, reference: str | Path | None = None,
                 timeout: float = 3600) -> dict:
    d = resolve_run(run)
    if not (d / "palette.json").exists():
        write_palette(d / "palette.json")
    if title is None:
        brief = d / "brief.json"
        title = (json.loads(brief.read_text()).get("subject") if brief.exists() else None) or \
            ((d / "prompt.txt").read_text().strip() if (d / "prompt.txt").exists() else "") or "Model"
    if reference is None:
        refs = sorted(d.glob("reference.*"))
        reference = refs[0] if refs else None
    from .guard import check_file

    problem = check_file(d / "build.py")  # model-written script: same static check as before any other run
    if problem:
        raise RuntimeError("instructions not made: " + problem)
    env = {k: v for k, v in os.environ.items() if not any(w in k.upper() for w in ("KEY", "TOKEN", "SECRET", "PASSWORD"))}
    env["BRICKAGENT_SET"] = str(d / "palette.json")
    p = subprocess.run([sys.executable, "-c", _RUNNER, str(d / "build.py"), str(d), title[:60], str(reference or "")],
                       cwd=d, env=env, capture_output=True, text=True, timeout=timeout)
    for line in p.stdout.splitlines():
        if line.startswith(_MARK):
            info = json.loads(line[len(_MARK):])
            (d / "instructions_result.json").write_text(json.dumps(info, indent=1))
            return info
    err = "\n".join(l for l in p.stderr.splitlines() if not l.startswith("pybullet"))
    raise RuntimeError("instructions failed:\n" + err[-1500:])
