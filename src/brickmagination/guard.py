"""Static guard rail for build scripts written by a language model.

This is NOT a sandbox. It is a cheap AST check run before a model-written script is executed: it rejects imports outside a
short allowlist, a list of dangerous names (open, exec, eval, os, sys, subprocess, ...), and dunder attribute access. A
determined script can probably still get around a static check; see SECURITY.md. The point is to stop the common accidents
and the obvious mischief, and to tell the model why, as an ordinary tool result, so it can fix the script.
"""

from __future__ import annotations

import ast
from pathlib import Path

ALLOWED_IMPORTS = ("brickagent", "brickmagination.kit", "math", "itertools", "functools", "random", "dataclasses", "typing",
                   "collections", "__future__")
_ROOTS = {m.split(".")[0] for m in ALLOWED_IMPORTS}

# Names that may not appear as a variable, an attribute (m.os), or an imported name.
BANNED_NAMES = frozenset({
    "open", "exec", "eval", "compile", "__import__", "subprocess", "os", "sys", "socket", "pathlib", "shutil",
    "getattr", "setattr", "delattr", "globals", "locals", "vars", "breakpoint", "input", "builtins", "importlib",
    "inspect", "ctypes", "runpy", "pickle", "marshal", "urllib", "http", "requests", "signal", "threading",
    "multiprocessing", "tempfile", "io",
    # evaluate string annotations (typing.get_type_hints("...") runs eval on them; singledispatch registration calls it)
    "get_type_hints", "ForwardRef", "evaluate_forward_ref", "singledispatch", "singledispatchmethod",
})
# Attribute names that may not be reached through an object either (m.os, brickagent.sys). Builtin names such as `open`
# are only banned as bare names: `conn.open` is a real engine attribute.
BANNED_ATTRS = frozenset(n for n in BANNED_NAMES if n in {
    "subprocess", "os", "sys", "socket", "pathlib", "shutil", "builtins", "importlib", "inspect", "ctypes", "runpy",
    "pickle", "marshal", "urllib", "requests", "signal", "threading", "multiprocessing", "tempfile"}) | {
    "get_type_hints", "ForwardRef", "evaluate_forward_ref", "singledispatch", "singledispatchmethod",
    # modules that engine/helper modules import for themselves and so expose as attributes (kit.np.save, catalog.Path)
    # brickagent's own file writers (write(model, path), Assembly.write, view(model, out), the export module)
    "write", "view", "export",
    "np", "numpy", "scipy", "pybullet", "Path", "PurePath", "json", "platformdirs", "pkgutil", "sysconfig"}
_DUNDER_NAME_OK = {"__name__"}
_MAX_REPORTED = 8


def _is_dunder(s: str) -> bool:
    return len(s) > 4 and s.startswith("__") and s.endswith("__")


def _bad_component(part: str) -> bool:
    """True for a module-path component or imported/alias name that is banned, private or dunder."""
    return part in BANNED_NAMES or part in BANNED_ATTRS or part.startswith("_") and part != "__future__"


def _import_ok(module: str) -> bool:
    return module in ALLOWED_IMPORTS or any(module.startswith(m + ".") for m in ALLOWED_IMPORTS if m == "brickagent")


def check_source(source: str) -> list[str]:
    """Return one message per violation (empty list = allowed). A syntax error is not a violation: running the script
    reports it with the usual traceback."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    out: list[str] = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.Import):
            for a in node.names:
                if not _import_ok(a.name):
                    out.append(f"line {line}: import of '{a.name}' is not allowed")
                for part in a.name.split(".") + ([a.asname] if a.asname else []):
                    if _bad_component(part):
                        out.append(f"line {line}: import of '{a.name}' is not allowed ('{part}')")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level:
                out.append(f"line {line}: relative imports are not allowed")
            elif mod == "brickmagination":  # `from brickmagination import kit` is fine, nothing else is
                for a in node.names:
                    if a.name != "kit":
                        out.append(f"line {line}: 'from brickmagination import {a.name}' is not allowed (only brickmagination.kit)")
            elif not _import_ok(mod):
                out.append(f"line {line}: import from '{mod}' is not allowed")
            for part in mod.split("."):
                if mod and _bad_component(part):
                    out.append(f"line {line}: import from '{mod}' is not allowed ('{part}')")
            for a in node.names:
                if _bad_component(a.name) or (a.asname and _bad_component(a.asname)):
                    out.append(f"line {line}: importing the name '{a.name}' is not allowed")
        elif isinstance(node, ast.Name):
            if node.id in BANNED_NAMES:
                out.append(f"line {line}: use of '{node.id}' is not allowed")
            elif _is_dunder(node.id) and node.id not in _DUNDER_NAME_OK:
                out.append(f"line {line}: use of '{node.id}' is not allowed")
        elif isinstance(node, ast.Attribute):
            if _is_dunder(node.attr):
                out.append(f"line {line}: dunder attribute access '.{node.attr}' is not allowed")
            elif node.attr.startswith("_"):
                out.append(f"line {line}: private attribute access '.{node.attr}' is not allowed")
            elif node.attr in BANNED_ATTRS:
                out.append(f"line {line}: attribute '.{node.attr}' is not allowed")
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
