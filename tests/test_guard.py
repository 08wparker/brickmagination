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
    "import brickmagination.kit\nx = brickmagination.engine",
    "from brickmagination import kit as k\nx = k",
    "import dataclasses\nx = {'m': dataclasses}",
    "import typing\nx = typing.contextlib",
    "x = anything.re",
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
    ok = ("import random\nimport collections\nimport itertools\nimport functools\nd = {}\ne = d.copy()\nr = random.random()\n"
          "c = collections.abc.Mapping\nf = functools.reduce\nfrom brickmagination import kit\nk = kit.put\n"
          "import brickmagination.kit\nq = brickmagination.kit.put\n")
    assert check_source("import brickagent\n" + ok) == []


def test_foreign_modules_are_found_from_the_live_allowed_modules():
    from brickmagination.guard import allowed_modules, foreign_modules

    assert {"operator", "sys", "types"} <= foreign_modules("typing") | foreign_modules("dataclasses")
    assert "os" in foreign_modules("brickagent.catalog") and "np" in foreign_modules("brickmagination.kit")
    assert foreign_modules("math") == frozenset() and foreign_modules("no.such.module") == frozenset()
    assert {"brickagent", "brickagent.catalog", "brickmagination.kit", "collections.abc", "typing"} <= allowed_modules()
    assert "brickagent.sys" not in allowed_modules() and "brickmagination" not in allowed_modules()


def test_no_allowed_module_hands_out_another_module():
    """Every module object an allowed module holds that is outside the allowlist is rejected when reached through it."""
    import importlib
    from types import ModuleType

    from brickmagination.guard import allowed_modules

    allowed, checked = allowed_modules(), 0
    for name in sorted(allowed):
        mod = importlib.import_module(name)
        for attr, val in vars(mod).items():
            if not isinstance(val, ModuleType) or val.__name__ in allowed:
                continue
            checked += 1
            assert check_source(f"import {name} as m\nx = m.{attr}\n"), f"{name}.{attr} -> {val.__name__}"
            assert check_source(f"from {name} import {attr}\n"), f"from {name} import {attr}"
    assert checked > 10  # typing, dataclasses, collections, kit and brickagent's submodules re-export plenty


def test_checking_a_script_never_imports_what_it_names(monkeypatch):
    import importlib

    from brickmagination import guard

    guard._tables()  # the fixed tables are built first, here
    monkeypatch.setattr(importlib, "import_module", lambda n, *a, **k: pytest.fail(f"imported {n}"))
    for code in ("from brickagent import __main__", "from brickagent import export", "import brickagent.nonsense",
                 "from brickagent.sys import x", "import evil_module", "from evil_module import y"):
        assert check_source(code), code


def test_a_module_is_never_a_value():
    base = "import typing\nimport dataclasses\nimport brickagent\nfrom brickagent import catalog\n"
    for code in ("d = dataclasses", "(d := dataclasses)", "x: int = dataclasses", "a, b = dataclasses, 1",
                 "def f(m=dataclasses): pass", "def f(): return dataclasses", "for m in [dataclasses]: pass",
                 "print(dataclasses)", "x = [typing]", "y = brickagent.catalog", "z = catalog", "w = (typing for _ in [1])",
                 "with typing as m: pass", "x = lambda: dataclasses"):
        assert check_source(base + code), code
    # attribute access on a module is still what scripts do
    assert check_source(base + "x = dataclasses.dataclass\ny = brickagent.pose.Pose\nz = typing.Any\n") == []


def test_precise_bare_names():
    # a natural local variable may carry the name of something banned elsewhere
    for ok in ("for code in [1, 2]:\n    print(code)", "stat = 3\nprint(stat)", "view = 2\nprint(view)",
               "def f(code, write=1):\n    return code + write", "code = {c: 1 for c in range(3)}",
               "class types:\n    pass\nx = types", "[stat for stat in range(3)]", "def view(): pass\nview()",
               "try:\n    pass\nexcept ValueError as code:\n    print(code)"):
        assert check_source("import brickagent\n" + ok) == [], ok
    # but a name the script does not define, or one bound by importing the banned thing, is rejected
    for bad in ("x = code", "write(m, 'p')", "from brickagent import write", "from brickagent import write as w",
                "w = brickagent.write", "import brickagent as view", "x = open", "open = 1"):
        assert check_source("import brickagent\n" + bad), bad


def test_reasons_say_why():
    msg = check_file_text("import brickagent\nbrickagent.write(m, 'x')\nx = gi\ny = (i for i in [1]).gi_frame\n")
    assert "file writing" in msg and "frames and globals" in msg


def check_file_text(src):
    from brickmagination.guard import explain

    return explain(check_source(src))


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
    scripts = sorted(root.glob("*/build.py"))
    if not scripts:
        pytest.skip("no examples/ in this slice")
    for f in scripts:
        assert check_file(f) is None, f  # a generated join script is accepted by check_file, with its modules checked


def test_names_a_library_module_merely_imported_are_not_reachable_through_it():
    for code in ("import brickagent\nx = brickagent.catalog.files",
                 "from brickagent.catalog import files",
                 "from brickagent.catalog import Path",
                 "import brickagent\nx = brickagent.physics.TemporaryDirectory",
                 "from brickagent.physics import TemporaryDirectory",
                 "from brickagent import catalog\nx = catalog.load_catalog",
                 "x = p.write_bytes(b'x')", "x = p.write_text('x')", "p.mkdir()", "p.touch()", "p.unlink()", "p.rmdir()",
                 "p.rename('a')", "p.symlink_to('a')", "p.chmod(0o777)", "x = a.TemporaryDirectory", "x = a.mkdtemp",
                 "x = a.rmtree", "x = a.system", "x = a.popen", "x = a.Popen", "x = a.NamedTemporaryFile", "x = a.copyfile",
                 "x = a.files", "x = p.read_text()"):
        assert check_source(code), code
    # the API itself, and ordinary methods that share a name with something banned elsewhere
    ok = "from brickagent import Assembly, move, spin, Pose\nx = 'a b'.replace('a', 'c')\nh = m.add('brick 2x2')\nh.open\n"
    assert check_source(ok) == [], check_source(ok)


def test_module_allowed_and_the_tables_are_the_fixed_allowlist():
    from brickmagination.guard import module_allowed

    assert module_allowed("brickagent") and module_allowed("collections.abc") and module_allowed("brickmagination.kit")
    assert not module_allowed("os") and not module_allowed("brickagent.nonsense") and not module_allowed("brickmagination")


def test_a_module_that_failed_to_import_is_rejected_in_every_import_form(monkeypatch):
    import dataclasses

    from brickmagination import guard

    t = guard._tables()
    broken = dataclasses.replace(t, broken=t.broken | {"brickagent.catalog", "brickmagination.kit"})
    monkeypatch.setattr(guard, "_cache", broken)
    for code in ("import brickagent.catalog", "from brickagent.catalog import canonical", "from brickagent import catalog",
                 "import brickagent.catalog as c", "from brickmagination import kit", "from brickmagination.kit import put",
                 "import brickmagination.kit"):
        assert check_source(code), code
    assert check_source("from brickmagination import kit as _kit")  # a private alias is rejected like in every other import form


def test_an_unavailable_table_build_is_a_harness_error_and_is_retried(monkeypatch, tmp_path):
    from brickmagination import guard
    from brickmagination.engine import run_build_script

    monkeypatch.setattr(guard, "_cache", None)
    monkeypatch.setattr(guard, "_build_tables", lambda: guard._UNAVAILABLE)
    script = tmp_path / "b.py"
    script.write_text("import math\n")
    for call in (lambda: check_source("import math\n"), lambda: check_file(script), guard.allowed_modules,
                 lambda: guard.module_allowed("math"), lambda: guard.foreign_modules("typing"),
                 lambda: run_build_script(script, cwd=tmp_path)):
        with pytest.raises(guard.GuardUnavailable, match="could not start"):
            call()
    assert guard._cache is None  # the failure was not remembered
    monkeypatch.undo()
    assert check_source("import math\n") == []  # and the next call builds the tables again


def test_a_real_subprocess_failure_is_unavailable_not_empty_tables(monkeypatch):
    import subprocess
    import sys

    from brickmagination import guard

    real = subprocess.run
    monkeypatch.setattr(guard.subprocess, "run", lambda cmd, **kw: real([sys.executable, "-c", "import sys; sys.exit('tables-boom')"], **kw))
    assert guard._build_tables() is guard._UNAVAILABLE and "tables-boom" in guard._last_failure and "exit code 1" in guard._last_failure
    monkeypatch.setattr(guard, "_cache", None)
    with pytest.raises(guard.GuardUnavailable, match="tables-boom"):
        check_source("import math\n")
    for snippet in ("raise SystemExit(3)",  # non-zero exit
                    f"print({guard._TABLES_MARK!r} + '[1]'); raise SystemExit(0)",  # marker with a payload of the wrong shape
                    f"print({guard._TABLES_MARK!r} + '{{}}')"):  # marker with missing keys
        monkeypatch.setattr(guard.subprocess, "run", lambda cmd, **kw: real([sys.executable, "-c", snippet], **kw))
        assert guard._build_tables() is guard._UNAVAILABLE, snippet


def test_a_foreign_object_that_is_not_otherwise_banned_is_rejected():
    for code in ("from brickagent.physics import cKDTree", "import brickagent\nx = brickagent.pose.Rotation",
                 "from brickagent import pose\nx = pose.Rotation"):
        v = check_source(code)
        assert v and any("outside brickagent" in m or "not part of" in m for m in v), (code, v)
    assert check_source("from brickagent.pose import Pose\n") == []


def test_attribute_access_to_a_broken_submodule_is_rejected(monkeypatch):
    import dataclasses

    from brickmagination import guard

    t = guard._tables()
    monkeypatch.setattr(guard, "_cache", dataclasses.replace(t, broken=t.broken | {"brickagent.catalog"}))
    assert check_source("import brickagent\nx = brickagent.catalog")
    assert check_source("import brickagent as b\nx = b.catalog")


def test_the_summary_states_the_module_rule():
    from brickmagination.guard import explain

    assert "cannot be assigned, passed or returned" in explain(["line 1: x"])
