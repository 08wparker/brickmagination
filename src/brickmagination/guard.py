"""Static guard rail for build scripts written by a language model.

This is NOT a sandbox. It is a cheap AST check run before a model-written script is executed. It rejects:
  * imports outside a short allowlist (and star imports);
  * the Python builtins that open files, run code or reach internals (open, exec, eval, getattr, ...);
  * dunder and private attribute access;
  * names that give access to files, the network, processes, evaluation of strings or frames (os, sys, write, get_type_hints,
    gi_frame, ...): as an attribute anywhere, and as a bare name when the script has not defined it itself;
  * another module reached through an allowed one (typing.operator, dataclasses.sys), and any use of an imported module as a
    value (assigned, passed, returned): an imported module name may only be the base of an attribute access.
Nothing named in the script is ever imported by this check; the module tables are built once from the fixed allowlist.
A determined script can probably still get around a static check; see SECURITY.md. The point is to stop the common accidents
and the obvious mischief, and to tell the model why, as an ordinary tool result, so it can fix the script.
"""

from __future__ import annotations

import ast
import importlib
import pkgutil
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import ModuleType

ALLOWED_IMPORTS = ("brickagent", "brickmagination.kit", "math", "itertools", "functools", "random", "dataclasses", "typing",
                   "collections", "__future__")
_EXTRA_ALLOWED = ("collections.abc",)  # importable and reachable as collections.abc, in addition to ALLOWED_IMPORTS

# Builtins a script may not use in any form (not even as a local name): open, exec, eval, getattr, ...
BANNED_BUILTINS = frozenset({
    "open", "exec", "eval", "compile", "__import__", "getattr", "setattr", "delattr", "globals", "locals", "vars",
    "breakpoint", "input", "help", "exit", "quit", "copyright", "credits", "license",
})
_WRITERS = frozenset({"write", "view", "export"})  # brickagent's own file writers: write(model, path), Assembly.write, view(...)
_EVALUATORS = frozenset({  # evaluate strings as code, or build code from strings
    "get_type_hints", "ForwardRef", "evaluate_forward_ref", "singledispatch", "singledispatchmethod",
    "attrgetter", "methodcaller", "make_dataclass"})
_FRAMES = frozenset({  # from a value to frames, code and globals without a dunder: gen.gi_frame.f_builtins["open"]
    "gi_frame", "gi_code", "gi_yieldfrom", "cr_frame", "cr_code", "cr_await", "cr_origin", "ag_frame", "ag_code", "ag_await",
    "f_globals", "f_locals", "f_builtins", "f_back", "f_code", "f_trace", "tb_frame", "tb_next"})
_MODULES = frozenset({  # standard and third-party modules that give files, processes, the network, or interpreter internals
    "subprocess", "os", "sys", "socket", "pathlib", "shutil", "builtins", "importlib", "inspect", "ctypes", "runpy", "pickle",
    "marshal", "urllib", "http", "requests", "signal", "threading", "multiprocessing", "tempfile", "io", "operator", "types",
    "gc", "traceback", "linecache", "code", "codeop", "dis", "opcode", "site", "copyreg", "weakref", "atexit", "warnings",
    "glob", "posixpath", "ntpath", "genericpath", "stat", "posix", "nt", "zipimport", "imp", "sysconfig", "pkgutil",
    "contextlib", "json", "lzma", "keyword", "re", "pb",
    # libraries that engine/helper modules import for themselves and so expose as attributes (kit.np.save, catalog.Path)
    "np", "numpy", "scipy", "pybullet", "Path", "PurePath", "platformdirs"})
# Attribute names banned wherever they appear; as bare names they are banned only when the script does not define them.
# (Builtin names such as `open` are only banned bare: `conn.open` is a real engine attribute.)
BANNED_ATTRS = _WRITERS | _EVALUATORS | _FRAMES | _MODULES
_NEEDED_ATTRS = frozenset({"copy", "abc"})  # re-exported module names that are also ordinary attributes (list.copy, collections.abc)
_DUNDER_NAME_OK = {"__name__"}
_MAX_REPORTED = 8


def _why(name: str) -> str:
    if name in BANNED_BUILTINS:
        return "a builtin that opens files, runs code or reaches Python internals"
    if name in _WRITERS:
        return "brickagent's file writing; the harness writes and renders the model itself"
    if name in _EVALUATORS:
        return "it can evaluate strings as code"
    if name in _FRAMES:
        return "it reaches frames and globals"
    return "it gives access to files, the network, processes or Python internals"


def _is_dunder(s: str) -> bool:
    return len(s) > 4 and s.startswith("__") and s.endswith("__")


def _bad_component(part: str) -> bool:
    """True for a module-path component or imported/alias name that is banned, private or dunder."""
    return (part in BANNED_BUILTINS or part in BANNED_ATTRS or (part.startswith("_") and part != "__future__"))


@dataclass(frozen=True)
class _Tables:
    allowed: frozenset[str]  # modules a script may import
    broken: frozenset[str]  # allowed modules that failed to import here: scripts naming them are rejected (fail closed)
    modattrs: dict[str, dict[str, str]]  # allowed module -> {attribute: allowed module it holds}
    foreign: dict[str, frozenset[str]]  # allowed module -> attributes that hold modules outside the allowlist
    foreign_names: frozenset[str]  # union of those names, minus the ones that are also ordinary attributes


@lru_cache(maxsize=None)
def _tables() -> _Tables:
    """Built once from the fixed allowlist and the installed brickagent package; no name from a script is ever imported."""
    names = {m for m in ALLOWED_IMPORTS if m != "__future__"} | set(_EXTRA_ALLOWED)
    broken: set[str] = set()
    try:
        import brickagent

        names |= {m.name for m in pkgutil.walk_packages(brickagent.__path__, "brickagent.", onerror=lambda _n: None)}
    except Exception:  # noqa: BLE001 - fail closed: brickagent itself stays in `names` and is marked broken below
        pass
    mods: dict[str, ModuleType] = {}
    for n in sorted(names):
        try:
            mods[n] = importlib.import_module(n)
        except Exception:  # noqa: BLE001 - any failure to import an allowlisted module makes scripts using it be rejected
            broken.add(n)
    modattrs: dict[str, dict[str, str]] = {"brickmagination": {"kit": "brickmagination.kit"}}
    foreign: dict[str, frozenset[str]] = {}
    for n, m in mods.items():
        held = {a: v.__name__ for a, v in vars(m).items() if isinstance(v, ModuleType) and not a.startswith("_")}
        modattrs[n] = {a: t for a, t in held.items() if t in names}
        foreign[n] = frozenset(a for a, t in held.items() if t not in names)
    union = frozenset(a for f in foreign.values() for a in f) - _NEEDED_ATTRS
    return _Tables(frozenset(names), frozenset(broken), modattrs, foreign, union)


def allowed_modules() -> frozenset[str]:
    """Every module a script may import (the allowlist plus brickagent's own submodules)."""
    return _tables().allowed


def module_allowed(name: str) -> bool:
    return name in _tables().allowed


def foreign_modules(module: str) -> frozenset[str]:
    """Names in allowed module `module` that hold modules outside the allowlist (typing.operator, dataclasses.sys, ...)."""
    return _tables().foreign.get(module, frozenset())


def _resolve(node: ast.AST, bound: dict[str, str]) -> str | None:
    """The allowed module that `node` is, when it is an imported module name or an attribute chain of submodules; else None."""
    t = _tables()
    if isinstance(node, ast.Name):
        return bound.get(node.id)
    if isinstance(node, ast.Attribute):
        base = _resolve(node.value, bound)
        if base:
            return t.modattrs.get(base, {}).get(node.attr)
    return None


def _import_violations(node: ast.AST, line: int, bound: dict[str, str], out: list[str]) -> None:
    t = _tables()
    if isinstance(node, ast.Import):
        for a in node.names:
            bad = [p for p in a.name.split(".") + ([a.asname] if a.asname else []) if _bad_component(p)]
            if bad:
                out.append(f"line {line}: import of '{a.name}' is not allowed ('{bad[0]}': {_why(bad[0])})")
            elif a.name not in t.allowed and a.name not in ALLOWED_IMPORTS:
                out.append(f"line {line}: import of '{a.name}' is not allowed")
            elif a.name in t.broken:
                out.append(f"line {line}: import of '{a.name}' is not available here")
            else:
                if a.asname:
                    bound[a.asname] = a.name
                else:
                    root = a.name.split(".")[0]  # `import a.b.c` binds `a`
                    bound[root] = root
        return
    mod = node.module or ""
    if node.level:
        out.append(f"line {line}: relative imports are not allowed")
        return
    for a in node.names:
        if a.name == "*":
            out.append(f"line {line}: star imports are not allowed; import the names you use")
    if mod == "brickmagination":  # `from brickmagination import kit` is fine, nothing else is
        for a in node.names:
            if a.name == "kit":
                bound[a.asname or "kit"] = "brickmagination.kit"
            elif a.name != "*":
                out.append(f"line {line}: 'from brickmagination import {a.name}' is not allowed (only brickmagination.kit)")
        return
    bad = [p for p in mod.split(".") if mod and _bad_component(p)]
    if bad:
        out.append(f"line {line}: import from '{mod}' is not allowed ('{bad[0]}': {_why(bad[0])})")
        return
    if mod != "__future__" and mod not in t.allowed:
        out.append(f"line {line}: import from '{mod}' is not allowed")
        return
    if mod in t.broken:
        out.append(f"line {line}: import from '{mod}' is not available here")
        return
    for a in node.names:
        if a.name == "*":
            continue
        for part in (a.name, a.asname):
            if part and _bad_component(part):
                out.append(f"line {line}: importing the name '{part}' is not allowed ({_why(part)})")
                break
        else:
            if a.name in t.foreign.get(mod, ()):
                out.append(f"line {line}: importing the module '{a.name}' from '{mod}' is not allowed")
            elif a.name in t.modattrs.get(mod, {}) or f"{mod}.{a.name}" in t.allowed:
                bound[a.asname or a.name] = t.modattrs.get(mod, {}).get(a.name) or f"{mod}.{a.name}"


def _bindings(tree: ast.AST) -> set[str]:
    """Names the script itself binds (assignment, loop and with targets, function arguments, def/class, except/match captures)."""
    names: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            names.add(n.id)
        elif isinstance(n, ast.arg):
            names.add(n.arg)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            names.add(n.name)
        elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
            names.add(n.name)
        elif isinstance(n, ast.MatchMapping) and n.rest:
            names.add(n.rest)
    return names


def check_source(source: str) -> list[str]:
    """Return one message per violation (empty list = allowed). A syntax error is not a violation: running the script
    reports it with the usual traceback."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    t = _tables()
    out: list[str] = []
    bound: dict[str, str] = {}  # imported module name (or alias) -> the allowed module it is
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            _import_violations(node, getattr(node, "lineno", 0), bound, out)
    local = _bindings(tree)
    parent = {id(c): p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}

    def is_base(n: ast.AST) -> bool:
        p = parent.get(id(n))
        return isinstance(p, ast.Attribute) and p.value is n

    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.Name):
            if node.id in BANNED_BUILTINS:
                out.append(f"line {line}: use of '{node.id}' is not allowed ({_why(node.id)})")
            elif _is_dunder(node.id) and node.id not in _DUNDER_NAME_OK:
                out.append(f"line {line}: use of '{node.id}' is not allowed")
            elif node.id in BANNED_ATTRS and isinstance(node.ctx, ast.Load) and node.id not in local:
                out.append(f"line {line}: use of '{node.id}' is not allowed ({_why(node.id)}; the script does not define it)")
            elif node.id in bound and isinstance(node.ctx, ast.Load) and not is_base(node):
                out.append(f"line {line}: the module '{node.id}' cannot be used as a value; only attribute access "
                           f"('{node.id}.name') is allowed")
        elif isinstance(node, ast.Attribute):
            if _is_dunder(node.attr):
                out.append(f"line {line}: dunder attribute access '.{node.attr}' is not allowed")
                continue
            if node.attr.startswith("_"):
                out.append(f"line {line}: private attribute access '.{node.attr}' is not allowed")
                continue
            if node.attr in BANNED_ATTRS:
                out.append(f"line {line}: attribute '.{node.attr}' is not allowed ({_why(node.attr)})")
                continue
            if node.attr in t.foreign_names:
                out.append(f"line {line}: attribute '.{node.attr}' is not allowed (it names a module that allowed modules re-export)")
                continue
            base = _resolve(node.value, bound)
            if base == "brickmagination" and node.attr != "kit":
                out.append(f"line {line}: 'brickmagination.{node.attr}' is not allowed (only brickmagination.kit)")
            elif base and node.attr in t.foreign.get(base, ()):
                out.append(f"line {line}: '{base}.{node.attr}' is another module and is not allowed")
            elif _resolve(node, bound) and not is_base(node) and isinstance(node.ctx, ast.Load):
                out.append(f"line {line}: the module '{_resolve(node, bound)}' cannot be used as a value; only attribute "
                           "access is allowed")
    return sorted(set(out), key=lambda m: (int(m.split(":")[0].split()[1]), m))


def explain(violations: list[str]) -> str:
    shown = violations[:_MAX_REPORTED]
    more = f"\n... and {len(violations) - len(shown)} more" if len(violations) > len(shown) else ""
    return ("script rejected before running: it uses something build scripts may not use.\n"
            + "\n".join(shown) + more
            + "\nBuild scripts may import only: " + ", ".join(m for m in ALLOWED_IMPORTS if m != "__future__")
            + ". They may not touch files, the network, the operating system, or Python internals "
            "(open, exec, eval, os, sys, subprocess, getattr, dunder attributes, ...). "
            "Place bricks through brickagent and brickmagination.kit only.")


def _generated_join(source: str) -> bool:
    """True if `source` is exactly the join script brickmagination.modules generates (it uses runpy/pathlib itself)."""
    try:
        from .modules import join_script
    except ImportError:  # modules.py is not part of every slice of the package
        return False
    try:
        for node in ast.parse(source).body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "PLACE" for t in node.targets):
                return source == join_script(ast.literal_eval(node.value))
    except (SyntaxError, ValueError, TypeError, MemoryError, RecursionError):  # not our generated script
        return False
    return False


def check_file(path: str | Path) -> str | None:
    """Message to show the model if the script at `path` must not run, else None.

    The join script that brickmagination itself generates for the modules path is accepted verbatim, and the module scripts it
    runs (modules/*/build.py, model-written) are checked too."""
    p = Path(path)
    source = p.read_text()
    if _generated_join(source):
        for sub in sorted((p.parent / "modules").glob("*/build.py")):
            v = check_source(sub.read_text())
            if v:
                return f"module script {sub.parent.name}/build.py: " + explain(v)
        return None
    v = check_source(source)
    return explain(v) if v else None
