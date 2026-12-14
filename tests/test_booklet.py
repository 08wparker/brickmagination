"""make_booklet's subprocess handling, with subprocess.run replaced: no LPub3D, no model, no API."""

import json
import subprocess
import sys

import pytest

from brickmagination import booklet
from brickmagination.engine import scrubbed_env

BUILD = "from brickagent import Assembly\ndef build():\n    return Assembly('m')\n"


@pytest.fixture
def run_dir(tmp_path):
    (tmp_path / "build.py").write_text(BUILD)
    (tmp_path / "palette.json").write_text("{}")
    return tmp_path


def test_booklet_runs_isolated_with_a_scrubbed_environment(run_dir, monkeypatch):
    for k in ("GEMINI_API_KEY", "DATABASE_URL", "PYTHONPATH", "SSH_AUTH_SOCK", "QT_PLUGIN_PATH", "LPUB3D_BIN"):
        monkeypatch.setenv(k, "x")
    seen = {}

    def fake_run(cmd, **kw):
        seen.update(cmd=cmd, **kw)
        info = json.dumps({"pages": 3})
        return subprocess.CompletedProcess(cmd, 0, stdout=f"{booklet._MARK}{info}\n", stderr="")

    monkeypatch.setattr(booklet.subprocess, "run", fake_run)
    assert booklet.make_booklet(run_dir, title="t") == {"pages": 3}
    assert seen["cmd"][:2] == [sys.executable, "-I"]
    env = seen["env"]
    assert not {"GEMINI_API_KEY", "DATABASE_URL", "PYTHONPATH", "SSH_AUTH_SOCK"} & set(env)
    assert env["BRICKAGENT_SET"] == str(run_dir.resolve() / "palette.json") or env["BRICKAGENT_SET"].endswith("palette.json")
    assert env["LPUB3D_BIN"] == "x" and env["QT_PLUGIN_PATH"] == "x"  # a custom LPub3D keeps working
    assert seen["errors"] == "replace" and seen["cwd"] == run_dir.resolve()


def test_tool_variables_are_only_for_the_booklet_process():
    environ = {"QT_PLUGIN_PATH": "q", "DYLD_LIBRARY_PATH": "d", "LD_LIBRARY_PATH": "l", "PATH": "/bin", "API_KEY": "k"}
    assert scrubbed_env(environ) == {"PATH": "/bin"}
    assert scrubbed_env(environ, for_tools=True) == {"QT_PLUGIN_PATH": "q", "DYLD_LIBRARY_PATH": "d", "LD_LIBRARY_PATH": "l",
                                                     "PATH": "/bin"}


def test_a_timeout_becomes_a_runtime_error(run_dir, monkeypatch):
    def fake_run(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 5, stderr=b"partial \xff output")

    monkeypatch.setattr(booklet.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="timed out after 5s"):
        booklet.make_booklet(run_dir, title="t", timeout=5)


def test_a_failed_run_reports_the_stderr_tail(run_dir, monkeypatch):
    monkeypatch.setattr(booklet.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(
        cmd, 1, stdout="", stderr="pybullet build time\nValueError: boom\n"))
    with pytest.raises(RuntimeError, match="boom") as e:
        booklet.make_booklet(run_dir, title="t")
    assert "pybullet" not in str(e.value)


def test_a_rejected_script_is_not_run(run_dir, monkeypatch):
    (run_dir / "build.py").write_text("import os\n" + BUILD)
    monkeypatch.setattr(booklet.subprocess, "run", lambda *a, **k: pytest.fail("must not run"))
    with pytest.raises(RuntimeError, match="not made"):
        booklet.make_booklet(run_dir, title="t")


def test_non_utf8_output_does_not_crash_the_real_runner(tmp_path):
    from brickmagination.engine import run_build_script

    (tmp_path / "s.py").write_text("import sys\nsys.stderr.buffer.write(b'bad \\xff\\xfe bytes')\n"
                                   "from brickagent import Assembly\ndef build():\n    return Assembly('m')\n")
    r = run_build_script(tmp_path / "s.py", scrub_env=False)  # `sys` is outside the guard: trusted run
    assert "bad" in r.stderr and "�" in r.stderr
