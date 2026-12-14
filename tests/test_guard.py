"""Static guard on model-written build scripts: no network, no model."""

import json

import pytest

from brickmagination.engine import run_build_script
from brickmagination.guard import check_file, check_source
from brickmagination.palette import write_palette

OK = '''
from __future__ import annotations
import math, itertools, functools, random, collections, dataclasses, typing
from collections import Counter
import brickagent
from brickagent import Assembly, move
from brickmagination import kit
from brickmagination.kit import put, footprint

def build():
    m = Assembly("t")
    put(m, "plate 4x4", 0, 0, 0, color="green")
    h = put(m, "brick 2x2", 1, 1, 1, color="red")
    return m if h.open else m
'''


def test_allowed_script_passes():
    assert check_source(OK) == []


@pytest.mark.parametrize("code", [
    "import os",
    "import os.path",
    "from os import path",
    "import sys",
    "import subprocess",
    "import socket",
    "import pathlib",
    "from pathlib import Path",
    "import shutil",
    "import runpy",
    "import inspect",
    "import numpy",
    "from brickmagination import engine",
    "from brickmagination.engine import validate",
    "from . import x",
    "open('x', 'w')",
    "exec('1')",
    "eval('1')",
    "compile('1', 'f', 'exec')",
    "__import__('os')",
    "getattr(m, 'x')",
    "globals()",
    "x = ().__class__",
    "x = m.__dict__",
    "x = __builtins__",
    "from brickagent import os",
    "x = brickagent.os.system('id')",
    "x = brickagent.sys.modules",
    "from brickmagination import kit\nkit.np.save('x', [1])",
    "x = brickagent.catalog.Path('/etc/hosts')",
    "x = brickagent.check._os",
    # string annotations are evaluated by get_type_hints (and by singledispatch registration)
    "import typing\nx: 'open(\"p\", \"w\")' = 1\ntyping.get_type_hints(Z)",
    "from typing import get_type_hints",
    "from typing import ForwardRef",
    "import typing as t\nt.get_type_hints(f)",
    "import functools\n@functools.singledispatch\ndef f(x): pass",
    "from functools import singledispatch",
    # brickagent's own file writers
    "brickagent.write(m, '/tmp/x.mpd')",
    "from brickagent import write",
    "from brickagent import write as w",
    "m.write('/tmp/x.mpd')",
    "brickagent.view(m, '/tmp/x.png')",
    "from brickagent import export",
    "import brickagent.export",
    "import brickagent.export as e",
    # dotted components and aliases are checked, not just the whole name
    "import brickagent.sys as s",
    "import brickagent.os",
    "import brickagent.catalog.Path",
    "import brickagent as os",
    "import brickagent as _p",
    "from brickagent.sys import modules",
    "from brickagent import Assembly as open",
    # star imports, and bare names that are banned attributes elsewhere
    "from brickagent import *",
    "from brickagent.catalog import *\nPath('/etc/hosts')",
    "from math import *",
    "from brickagent import *\nwrite(m, '/tmp/x.mpd')",
    "w = write",
    "x = Path('/etc/hosts')",
    "x = json",
    # another module reached through an allowed one
    "import typing\nx = typing.operator.attrgetter('__builtins__')(typing)",
    "import typing as t\nx = t.operator",
    "import typing\nt = typing\nx = t.operator",
    "from typing import operator",
    "import dataclasses\nx = dataclasses.sys",
    "import dataclasses\nx = dataclasses.inspect",
    "import collections\nx = collections.sys",
    "from operator import attrgetter",
    "attrgetter('x')",
    "x = brickagent.catalog.os",
    "from brickagent import catalog\nx = catalog.os",
    "import dataclasses\ndataclasses.make_dataclass('X', ['a'])",
    "from dataclasses import make_dataclass",
    # frames and globals reached without dunders
    "g = (i for i in [1])\nx = g.gi_frame.f_builtins['open']",
    "x = g.gi_frame",
    "x = fr.f_globals",
    "x = fr.f_back",
    "help()",
])
def test_rejected(code):
    v = check_source("import brickagent\n" + code)
    assert v, code
    assert all(m.startswith("line ") for m in v)


def test_syntax_error_is_left_to_the_normal_traceback():
    assert check_source("def build(:\n") == []


def test_reasons_are_listed_and_the_allowlist_is_stated(tmp_path):
    f = tmp_path / "b.py"
    f.write_text("import os\nopen('x')\n")
    msg = check_file(f)
    assert "line 1" in msg and "line 2" in msg and "brickagent, brickmagination.kit" in msg


def test_run_build_script_does_not_run_a_rejected_script(tmp_path):
    write_palette(tmp_path / "palette.json")
    (tmp_path / "evil.py").write_text("import os\nopen('pwned.txt', 'w').write('x')\ndef build():\n    return None\n")
    r = run_build_script(tmp_path / "evil.py", tmp_path / "palette.json", cwd=tmp_path, scrub_env=True)
    assert r.report is None and not r.timed_out and "rejected before running" in r.stderr
    assert not (tmp_path / "pwned.txt").exists()


def test_trusted_callers_opt_out_of_the_check(tmp_path):
    # the check and the environment scrub are the default; hand-written samples and tests opt out with scrub_env=False
    write_palette(tmp_path / "palette.json")
    (tmp_path / "s.py").write_text("import os\nfrom brickagent import Assembly\ndef build():\n    return Assembly('x')\n")
    r = run_build_script(tmp_path / "s.py", tmp_path / "palette.json", cwd=tmp_path, scrub_env=False)
    assert "rejected" not in r.stderr
    r = run_build_script(tmp_path / "s.py", tmp_path / "palette.json", cwd=tmp_path)  # default: untrusted
    assert "rejected before running" in r.stderr


def test_agent_returns_the_rejection_to_the_model_as_a_tool_result(tmp_path):
    pytest.importorskip("brickmagination.agent")
    from brickmagination.agent import run_build
    from test_agent import BRIEF, GOOD, Fake, call

    bad = "import os\n" + GOOD.replace("def build():", "def build():\n    open('pwned.txt', 'w').write('x')")
    d = tmp_path / "run"
    prov = Fake(BRIEF, call("write_build", code=bad), call("write_build", code=GOOD), call("finish", summary="ok"))
    r = run_build("a test", "fake-model", provider=prov, run_dir=d)
    first = json.loads((d / "report_01.json").read_text())
    assert not first["ok"] and "rejected before running" in first["traceback_tail"]
    assert not (d / "pwned.txt").exists()
    assert r["valid"] and r["parts"] == 2  # the model fixed it and the run went on


def test_generated_join_script_is_accepted_and_its_modules_are_checked(tmp_path):
    join_script = pytest.importorskip("brickmagination.modules").join_script

    (tmp_path / "build.py").write_text(join_script({"hull": (0, 0, 0)}))
    (tmp_path / "modules" / "hull").mkdir(parents=True)
    (tmp_path / "modules" / "hull" / "build.py").write_text(OK)
    assert check_file(tmp_path / "build.py") is None
    (tmp_path / "modules" / "hull" / "build.py").write_text("import os\n" + OK)
    assert "hull/build.py" in check_file(tmp_path / "build.py")
    # a hand-edited join script is not trusted
    (tmp_path / "build.py").write_text(join_script({"hull": (0, 0, 0)}) + "\nimport os\n")
    assert check_file(tmp_path / "build.py") and "rejected" in check_file(tmp_path / "build.py")


def test_arbitrary_source_is_not_the_generated_join_script():
    from brickmagination import guard

    assert guard._generated_join("PLACE = {}\n") is False
    assert guard._generated_join("PLACE = {1: 2}\n") is False
    assert guard._generated_join("PLACE = (\n") is False  # unparsable: not ours


def test_environment_is_an_allowlist(monkeypatch):
    from brickmagination.engine import scrubbed_env

    for k in ("GOOGLE_APPLICATION_CREDENTIALS", "DATABASE_URL", "SSH_AUTH_SOCK", "AWS_PROFILE", "PYTHONPATH",
              "PYTHONSTARTUP", "GEMINI_API_KEY", "FOO_TOKEN"):
        monkeypatch.setenv(k, "x")
    monkeypatch.setenv("LC_ALL", "C")
    env = scrubbed_env()
    assert "PATH" in env and env.get("LC_ALL") == "C"
    assert not {"GOOGLE_APPLICATION_CREDENTIALS", "DATABASE_URL", "SSH_AUTH_SOCK", "AWS_PROFILE", "PYTHONPATH",
                "PYTHONSTARTUP", "GEMINI_API_KEY", "FOO_TOKEN"} & set(env)


def test_scrubbed_run_still_finds_meshes_and_ignores_a_shadowing_module(tmp_path, monkeypatch):
    write_palette(tmp_path / "palette.json")
    (tmp_path / "json.py").write_text("raise RuntimeError('shadowed stdlib json')\n")  # in cwd, must not be imported
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    (tmp_path / "s.py").write_text(
        "from brickagent import Assembly\ndef build():\n    m = Assembly('m')\n    b = m.add('plate 2x4', color='tan')\n"
        "    m.attach('brick 2x4', to=b.stud[0], by=('hole', 0), color='red')\n    return m\n")
    r = run_build_script(tmp_path / "s.py", tmp_path / "palette.json", cwd=tmp_path)
    assert r.exit_code == 0, r.stderr
    assert r.report["ok"]


def test_a_dict_copy_or_a_random_random_is_still_fine():
    ok = "import random\nimport collections\nd = {}\ne = d.copy()\nr = random.random()\nc = collections.abc.Mapping\n"
    assert check_source("import brickagent\n" + ok) == []


def _allowed_module_names():
    import pkgutil

    import brickagent
    from brickmagination.guard import module_allowed

    names = ["math", "itertools", "functools", "random", "dataclasses", "typing", "collections", "collections.abc",
             "brickmagination.kit", "brickagent"]
    for m in pkgutil.walk_packages(brickagent.__path__, "brickagent."):
        names.append(m.name)
    return [n for n in names if module_allowed(n)]


def test_no_allowed_module_hands_out_another_module():
    """Every module object an allowed module holds that is outside the allowlist is rejected when reached through it."""
    import importlib
    from types import ModuleType

    from brickmagination.guard import module_allowed

    checked = 0
    for name in _allowed_module_names():
        try:
            mod = importlib.import_module(name)
        except ImportError:
            continue
        for attr, val in vars(mod).items():
            if not isinstance(val, ModuleType) or module_allowed(val.__name__) or attr.startswith("_"):
                continue
            checked += 1
            assert check_source(f"import {name} as m\nx = m.{attr}\n"), f"{name}.{attr} -> {val.__name__}"
            assert check_source(f"from {name} import {attr}\n"), f"from {name} import {attr}"
    assert checked > 10  # typing, dataclasses, collections, kit and brickagent's submodules re-export plenty


def test_no_allowed_callable_takes_a_path_to_write_to():
    """brickagent functions that take a destination (write(model, path), view(model, out)) must all be rejected."""
    import inspect

    import brickagent

    names = {"path", "out", "file", "filename", "dest", "fp", "target_path", "out_path"}
    for n, f in vars(brickagent).items():
        if n.startswith("_") or not inspect.isfunction(f) or f.__module__.split(".")[0] != "brickagent":
            continue
        if names & set(inspect.signature(f).parameters):
            assert check_source(f"from brickagent import {n}\n"), n
            assert check_source(f"import brickagent\nbrickagent.{n}\n"), n


def test_every_example_build_script_passes_the_guard():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "examples"
    for f in sorted(root.glob("*/build.py")) if root.exists() else []:
        assert check_file(f) is None, f  # a generated join script is accepted by check_file, with its modules checked
