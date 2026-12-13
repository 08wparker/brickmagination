"""kit.stack / kit.connectors, and the galleon proof (no API, no LPub3D)."""

import re
from pathlib import Path

import pytest
from brickagent import Assembly

from brickmagination import guard, kit
from brickmagination.engine import validate
from brickmagination.kit import put, stack

GALLEON = [p for p in [Path(__file__).resolve().parents[1] / "examples" / "galleon-1000" / "build.py"] if p.exists()]


def test_connectors_lists_kinds():
    assert kit.connectors("3062b") == {"clip": 1, "socket": 1, "tube": 1, "open": 1}
    assert kit.connectors("3024") == {"hole": 1, "stud": 1}


def test_stack_mast_and_yard():
    m = Assembly("t")
    base = put(m, "3001", 0, 0, 0, color="red")
    mast = stack(m, "3062b", base, color="reddish brown")
    top = stack(m, "3062b", mast, color="reddish brown")      # round on round (open studs)
    yard = stack(m, "3710", top, color="tan", yaw=90)         # plate on the round top
    assert mast.pose.t[1] < base.pose.t[1] and top.pose.t[1] < mast.pose.t[1] and yard.pose.t[1] < top.pose.t[1]
    rep = validate(m)
    assert rep.ok and rep.parts == 4 and rep.components == 1, rep.issues


def test_stack_errors_name_valid_connectors():
    m = Assembly("t")
    base = put(m, "3001", 0, 0, 0, color="red")
    with pytest.raises(ValueError, match=r"has no hole\[3\]; its connectors: \{'clip'"):
        stack(m, "3062b", base, color="tan", by=("hole", 3))
    with pytest.raises(ValueError, match=r"onto_index 99: 3001 has 8 upward studs"):
        stack(m, "3062b", base, color="tan", onto_index=99)
    with pytest.raises(ValueError, match="no upward stud"):
        stack(m, "3062b", put(m, "3068b", 5, 5, 0, color="tan"), color="tan")  # a tile has no studs


def test_kit_is_allowed_in_guard():
    src = "from brickmagination.kit import put, stack, connectors\nm = None\n"
    assert guard.check_source(src) == []


@pytest.mark.skipif(not GALLEON, reason="galleon example not present")
def test_galleon_without_getattr_inspect_same_parts(tmp_path):
    src = GALLEON[0].read_text()
    assert "def _conn(" in src and "inspect.signature" in src and "getattr" in src
    assert guard.check_source(src)  # the original is rejected by the guard
    # attach(P, to=_conn(X, ("stud", "open"), I), by=B, color=C[, **kw])  ->  stack(m, P, X, onto_index=I, by=B, color=C[, yaw=270])
    call = re.compile(r'm\.attach\(([^,]+), to=_conn\((\w+), \("stud", "open"\), ([^()]*?)\), by=(\([^()]*\)), color=(\w+)(, \*\*kw)?\)')
    new, n = call.subn(lambda g: f"stack(m, {g[1]}, {g[2]}, onto_index={g[3]}, by={g[4]}, color={g[5]}{', yaw=270' if g[6] else ''})", src)
    assert n >= 18
    new = re.sub(r"def _conn\(occ, names, idx=0\):.*?raise RuntimeError\(.*?\)\n", "", new, flags=re.S)
    new = re.sub(r"    import inspect\n|        sig = inspect.*\n        rot_kw = .*\n        kw = .*\n", "", new)
    new = new.replace("from brickmagination.kit import put", "from brickmagination.kit import stack, put", 1)
    assert "getattr" not in new and "inspect" not in new and "_conn" not in new and "m.attach" not in new
    assert guard.check_source(new) == []
    ns: dict = {}
    exec(compile(new, "galleon", "exec"), ns)
    asm = ns["build"]()
    rep = validate(asm)
    assert rep.parts == 1053 and rep.ok and rep.components == 1, rep.issues[:3]
