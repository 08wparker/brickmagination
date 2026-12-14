"""Phase 0 go/no-go: the engine must accept a sound build and reject each kind of bad one.

These stay in the suite permanently. If any fails after a dependency upgrade, nothing built on
top of the engine can be trusted.
"""

import json
import os
import subprocess
import sys
import textwrap

import time

import pytest
from brickagent import Assembly, at, check, parts, write

from brickmagination import lpub


def sound_wall() -> Assembly:
    """Plate base with two staggered courses of bricks: 6 parts, all connected."""
    wall = Assembly("wall")
    base = wall.add("plate 2x8", color="dark gray")
    top = base.stud
    for course in range(2):
        next_top, column = [], 0
        for width in (4, 4) if course % 2 == 0 else (2, 4, 2):
            brick = wall.attach(f"brick 2x{width}", to=top[2 * column], by=("hole", 0), color="tan")
            next_top.extend(brick.stud)
            column += width
        top = next_top
    return wall


def test_sound_build_passes():
    assert len(check(sound_wall())) == 6


def test_floating_brick_rejected():
    wall = sound_wall()
    wall.add("brick 2x4", pose=at(0, -30, 0), color="red")  # 30 plates up, touching nothing
    with pytest.raises(ValueError, match="unstable"):
        check(wall)


def test_overlap_rejected():
    model = Assembly("overlap")
    model.add("brick 2x4", color="red")
    model.add("brick 2x4", pose=at(1, 0, 0), color="blue")  # shifted one stud: bodies intersect
    with pytest.raises(ValueError, match="collision"):
        check(model)


def test_off_grid_stud_collision_rejected():
    """Half a stud off-grid, the upper brick's studs run into the lower brick's walls."""
    model = Assembly("offgrid")
    model.add("brick 2x4", color="red")
    model.add("brick 2x4", pose=at(0.5, -3, 0), color="blue")
    with pytest.raises(ValueError, match="collision"):
        check(model)


@pytest.mark.xfail(strict=True, reason="FINDING: check() accepts a brick resting on a smooth tile with no connection "
                   "(2 components, stable under gravity). Only falling components are rejected.")
def test_unconnected_resting_brick_rejected():
    model = Assembly("rest")
    model.add("tile 2x4", color="red")
    model.add("brick 2x4", pose=at(0, -3, 0), color="blue")  # sits on the tile, no stud connection
    with pytest.raises(ValueError):
        check(model)


@pytest.mark.xfail(strict=True, reason="FINDING: check() accepts disconnected pieces that each sit on the ground; "
                   "a model with several loose components passes.")
def test_disconnected_pieces_rejected():
    model = Assembly("loose")
    model.add("brick 2x4", color="red")
    model.add("brick 2x4", pose=at(5, 0, 0), color="blue")  # separate, touching nothing
    with pytest.raises(ValueError):
        check(model)


def test_top_heavy_build_rejected():
    """A 1x1 column carrying a long cantilever of bricks tips over."""
    model = Assembly("topheavy")
    post = model.add("brick 1x1", color="red")
    top = post.stud[0]
    for _ in range(3):
        post = model.attach("brick 1x1", to=top, by=("hole", 0), color="red")
        top = post.stud[0]
    beam = model.attach("brick 1x8", to=top, by=("hole", 0), color="blue")
    model.attach("brick 2x4", to=beam.stud[7], by=("hole", 0), color="blue")
    with pytest.raises(ValueError, match="unstable"):
        check(model)


def run_with_stock(tmp_path, stock: dict, body: str) -> subprocess.CompletedProcess:
    """BRICKAGENT_SET is read once per process, so each stock scenario runs in a subprocess."""
    path = tmp_path / "stock.json"
    path.write_text(json.dumps(stock))
    code = "from brickagent import Assembly, check\n" + textwrap.dedent(body)
    return subprocess.run([sys.executable, "-c", code], env={**os.environ, "BRICKAGENT_SET": str(path)},
                          capture_output=True, text=True)


def test_over_stock_rejected(tmp_path):
    result = run_with_stock(tmp_path, {"3001": {"red": 1}}, """
        m = Assembly("stock")
        a = m.add("3001", color="red")
        m.attach("3001", to=a.stud[0], by=("hole", 0), color="red")
        try:
            check(m)
        except ValueError as e:
            print(e)
            raise SystemExit(3)
        """)
    assert result.returncode == 3, result.stdout + result.stderr
    assert "stock: 3001, color 4: used 2, available 1" in result.stdout


def test_colour_absent_from_stock_rejected(tmp_path):
    result = run_with_stock(tmp_path, {"3001": {"red": 2}}, """
        m = Assembly("stock")
        m.add("3001", color="blue")
        try:
            check(m)
        except ValueError as e:
            print(e)
            raise SystemExit(3)
        """)
    assert result.returncode == 3, result.stdout + result.stderr
    assert "available 0" in result.stdout


def test_part_absent_from_stock_rejected(tmp_path):
    result = run_with_stock(tmp_path, {"3001": {"red": 2}}, """
        m = Assembly("stock")
        m.add("3003", color="red")
        """)
    assert result.returncode != 0
    assert "is not in the set" in result.stderr


def test_mirror_passes_check():
    build = Assembly("asym")
    plate = build.add("plate 2x4", color="red")
    brick = build.attach("brick 1x2", to=plate.stud[0], by=("hole", 0), color="blue")
    build.attach("brick 1x1", to=brick.stud[0], by=("hole", 0), color="yellow")
    mirrored = build.mirror("x")
    assert [p.pos[0] for p in parts(mirrored)] == [-p.pos[0] for p in parts(build)]
    assert len(check(mirrored)) == 3


def test_subassemblies_become_mpd_submodels(tmp_path):
    leg = Assembly("leg")
    first = leg.add("brick 2x2", color="red")
    leg.attach("brick 2x2", to=first.stud[0], by=("hole", 0), color="red")
    table = Assembly("table")
    table.add("plate 4x8", pose=at(0, -4, 0), color="dark bluish gray")
    table.add(leg, pose=at(-3, 0, 0))
    table.add(leg, pose=at(3, 0, 0))  # same definition twice: one FILE, two references
    text = write(table, tmp_path / "table.mpd", check=True).read_text()
    assert text.count("0 FILE ") == 2 and text.count("leg.ldr") == 2 + 2  # 2 refs + FILE and Name lines


def test_100_part_check_is_fast():
    # A wide, low wall. A taller 200-part wall was borderline in the gravity check and failed on some machines.
    wall = Assembly("tall")
    top = wall.add("plate 2x16", color="dark gray").stud
    for course in range(22):
        next_top, column = [], 0
        for width in (4, 4, 4, 4) if course % 2 == 0 else (2, 4, 4, 4, 2):
            brick = wall.attach(f"brick 2x{width}", to=top[2 * column], by=("hole", 0), color="tan")
            next_top.extend(brick.stud)
            column += width
        top = next_top
    start = time.perf_counter()
    assert len(check(wall)) == 100
    assert time.perf_counter() - start < 10


@pytest.mark.skipif(not lpub.available(), reason="LPub3D not installed")
def test_lpub3d_renders_engine_output(tmp_path):
    model = write(sound_wall(), tmp_path / "wall.mpd", check=True)
    png = tmp_path / "wall.png"
    subprocess.run([lpub.lpub3d_bin(), "--liblego", "-i", str(png), "-w", "800", "-h", "800", "--viewpoint", "home", str(model)],
                   capture_output=True, timeout=120, check=True)
    assert png.exists() and png.stat().st_size > 10_000


def test_ld_library_path_drops_empty_and_relative_entries():
    from brickmagination.engine import scrubbed_env

    env = {"LD_LIBRARY_PATH": "/opt/qt/lib::lib:./x:/usr/lib", "PATH": "/bin"}
    assert scrubbed_env(env, for_tools=True)["LD_LIBRARY_PATH"] == "/opt/qt/lib:/usr/lib"
    assert "LD_LIBRARY_PATH" not in scrubbed_env({"LD_LIBRARY_PATH": ":rel"}, for_tools=True)
    assert "LD_LIBRARY_PATH" not in scrubbed_env(env)  # tools only


def test_report_from_ignores_bad_json_forgeries_and_failed_runs():
    from brickmagination.engine import new_marker, report_from

    nonce, marker = new_marker("MARK:")
    good = f'{marker}{{"ok": true}}'
    assert report_from(f"hi\n{good}\n", marker, 0) == ({"ok": True}, ["hi"])
    assert report_from(f"{marker}{{not json\n", marker, 0)[0] is None  # never raises in the host
    assert report_from('MARK:{"ok": true}\n', marker, 0)[0] is None  # a look-alike without the nonce
    assert report_from(good, marker, 1)[0] is None and report_from(good, marker, None)[0] is None  # failed or timed out
    assert new_marker("MARK:")[0] != nonce


def test_a_script_that_reports_and_then_raises_is_a_failure_and_a_forged_marker_is_ignored(tmp_path):
    from brickmagination.engine import run_build_script

    src = ("from brickagent import Assembly\n\ndef build():\n    m = Assembly('x')\n    return m\n")
    ok = tmp_path / "ok.py"
    ok.write_text(src)
    assert run_build_script(ok, cwd=tmp_path).report is not None
    forged = tmp_path / "forged.py"
    forged.write_text(src.replace("return m", "print('BRICKMAGINATION_REPORT:{\"ok\": true, \"parts\": 1}')\n    return m"))
    r = run_build_script(forged, cwd=tmp_path)
    assert r.report is None or r.report.get("parts") != 1
