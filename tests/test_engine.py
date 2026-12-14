import json
import subprocess
import sys
import textwrap

import pytest
from brickagent import Assembly, at

from brickmagination.engine import run_build_script, stats, validate
from brickmagination.palette import write_palette


def sound():
    m = Assembly("sound")
    base = m.add("plate 2x4", color="tan")
    m.attach("brick 2x4", to=base.stud[0], by=("hole", 0), color="red")
    return m


def test_validate_accepts_sound_build():
    r = validate(sound())
    assert r.ok and r.parts == 2 and r.components == 1 and not r.issues


def test_validate_rejects_two_loose_bricks():
    m = Assembly("loose")
    m.add("brick 2x4", color="red")
    m.add("brick 2x4", pose=at(5, 0, 0), color="red")
    r = validate(m)
    assert not r.ok and r.components == 2
    assert any("stray component" in i and "#1 3001" in i and "100.0" in i for i in r.issues)
    assert validate(m, require_single_component=False).ok


def test_validate_rejects_brick_on_tile():
    m = Assembly("ontile")
    m.add("3068b", color="tan")
    m.add("brick 2x2", pose=at(0, -1, 0), color="red")
    r = validate(m)
    assert not r.ok and r.components == 2
    assert any("stray component" in i for i in r.issues)


def test_validate_passes_engine_errors_through():
    m = Assembly("overlap")
    m.add("brick 2x4", color="red")
    m.add("brick 2x4", pose=at(1, 0, 0), color="blue")
    r = validate(m)
    assert not r.ok and any("collision" in i for i in r.issues)


def test_stats():
    s = stats(sound())
    assert s["parts"] == 2
    assert s["size_studs"] == [4.0, 2.0]
    assert s["by_part"] == {"3020": 1, "3001": 1}
    assert s["by_colour"] == {"tan": 1, "red": 1}


SCRIPT = textwrap.dedent(
    """
    from brickagent import Assembly
    def build():
        m = Assembly("m")
        base = m.add("plate 2x4", color="tan")
        m.attach("brick 2x4", to=base.stud[0], by=("hole", 0), color="red")
        print("noise")
        return m
    """
)


def test_run_build_script_round_trip(tmp_path):
    script = tmp_path / "b.py"
    script.write_text(SCRIPT)
    pal = write_palette(tmp_path / "p.json")
    r = run_build_script(script, pal, timeout=120, mpd_path=tmp_path / "m.mpd")
    assert r.exit_code == 0, r.stderr
    assert r.report["ok"] and r.report["parts"] == 2 and r.report["stats"]["parts"] == 2
    assert "noise" in r.stdout and "BRICKMAGINATION_REPORT" not in r.stdout
    assert (tmp_path / "m.mpd").exists()


def test_run_build_script_reports_crash_and_off_palette_colour(tmp_path):
    pal = write_palette(tmp_path / "p.json")
    bad_part = tmp_path / "a.py"
    bad_part.write_text("from brickagent import Assembly\ndef build():\n    m = Assembly('m'); m.add('technic brick 1x2 with holes'); return m\n")
    r = run_build_script(bad_part, pal)
    assert r.exit_code != 0 and r.report is None and "KeyError" in r.stderr
    bad_col = tmp_path / "b.py"
    bad_col.write_text("from brickagent import Assembly\ndef build():\n    m = Assembly('m'); m.add('brick 2x2', color='pink'); return m\n")
    r = run_build_script(bad_col, pal)
    assert r.exit_code == 0 and not r.report["ok"]
    assert any("stock" in i for i in r.report["issues"])


def test_run_build_script_timeout(tmp_path):
    s = tmp_path / "s.py"
    s.write_text("import time\ndef build():\n    time.sleep(60)\n")
    r = run_build_script(s, timeout=3, scrub_env=False)  # `import time` is outside the guard's allowlist
    assert r.timed_out and r.exit_code is None
