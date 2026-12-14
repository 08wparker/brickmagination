"""kit.stack / kit.connectors, and the galleon proof (no API, no LPub3D)."""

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
def test_galleon_example_passes_the_guard_with_the_same_parts():
    """examples/galleon-1000/build.py was converted from getattr/inspect to kit.stack; same 1053 parts, guard-clean."""
    src = GALLEON[0].read_text()
    assert "getattr" not in src and "inspect" not in src and "_conn" not in src and "m.attach" not in src
    assert guard.check_source(src) == []
    ns: dict = {}
    exec(compile(src, "galleon", "exec"), ns)
    rep = validate(ns["build"]())
    assert rep.parts == 1053 and rep.ok and rep.components == 1, rep.issues[:3]
