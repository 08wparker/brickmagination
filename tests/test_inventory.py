"""Inventory from your own sets. Offline: the "Rebrickable responses" are a small synthetic fixture written to a cache folder."""

import os
import json
import subprocess
import sys
import textwrap

import pytest

from brickmagination import agent, cli, doctor, inventory as inv, palette as pal
from brickmagination.agent import run_build
from brickmagination.providers import ToolCall, Turn


def part(num, colour, qty, ld=None, ldcolour=None, spare=False, name=""):
    """One row shaped like a Rebrickable set-parts result."""
    ext = {"LDraw": {"ext_ids": [ldcolour]}} if ldcolour is not None else {}
    return {"part": {"part_num": num, "name": name or num, "external_ids": {"LDraw": ld if ld is not None else [num]}},
            "color": {"id": 0, "name": colour, "external_ids": ext}, "quantity": qty, "is_spare": spare}


# Two small made-up sets.
SET_A = [
    part("3001", "Red", 4, ldcolour=4),
    part("3004", "Blue", 6, ldcolour=1),
    part("3001", "Red", 1, spare=True, ldcolour=4),       # spare: skipped by default
    part("3703", "Red", 2, ldcolour=4),                   # technic brick: not a basic shape (engine can place it)
    part("3062a", "Black", 3, ldcolour=0),                # old mould of the round 1x1 brick
    part("3023", "Tan", 5, ldcolour=19),                  # plate 1x2 under its alias
    part("3069bpr0001", "White", 2, ldcolour=15),         # printed tile
    part("9999999", "Red", 1, ldcolour=4),                # no such part
    part("3024", "Light Bluish Gray", 2),                 # colour by name only (no LDraw id in the row)
]
SET_B = [
    part("3001", "Red", 3, ldcolour=4),
    part("3004", "Blue", 1, ldcolour=1),
    part("3005", "Dark Orange", 2, ldcolour=484),          # a one-off
    part("3003", "Zorp", 3),                               # colour nobody has heard of
]


@pytest.fixture
def cache(tmp_path):
    root = tmp_path / "cache"
    (root / "sets").mkdir(parents=True)
    for num, rows in (("11111-1", SET_A), ("22222-1", SET_B)):
        (root / "sets" / f"{num}.json").write_text(json.dumps({"set_num": num, "results": rows}))
    return root


def no_network(*a, **k):
    raise AssertionError("the tests must not call the network")


def build(cache, **opt):
    return inv.build_inventory(sets=["11111", "22222-1"], cache_dir=cache, get=no_network, opts=inv.Options(**opt))


def test_totals_across_two_sets_and_spares_skipped(cache):
    res = build(cache)
    assert res.palette["3001"] == {"red": 7}          # 4 + 3, the spare is not counted
    assert res.palette["3004"] == {"blue": 7}
    assert res.skipped["spare rows"] == 1 and res.skipped["spare pieces"] == 1
    kept = build(cache, include_spares=True)
    assert kept.palette["3001"] == {"red": 8} and not kept.skipped      # include_spares keeps the spare piece


def test_reduction_rules_and_reasons(cache):
    res = build(cache)
    assert "3703" not in res.palette                                       # technic: not a basic shape
    assert [r.part_num for r in res.dropped["not a basic shape"]] == ["3703"]
    assert [r.part_num for r in res.dropped["printed"]] == ["3069bpr0001"]
    assert [r.part_num for r in res.dropped["unmapped part"]] == ["9999999"]
    assert [r.colour for r in res.dropped["unmapped colour"]] == ["Zorp"]
    assert res.palette["3024"] == {"light bluish gray": 2}                 # colour found by name
    assert res.kept_rows == sum(len(v) for v in res.palette.values())
    assert res.kept_pieces == sum(n for v in res.palette.values() for n in v.values())
    assert res.total_pieces == res.kept_pieces + sum(r.quantity for rows in res.dropped.values() for r in rows)


def test_default_keeps_every_owned_basic_row_and_colour(cache):
    res = build(cache)
    assert res.palette["3005"] == {"dark orange": 2}    # one piece type, 2 pieces, a colour outside the basic list: kept
    assert inv.Options.from_config().min_count == 1 and inv.Options.from_config().top_colours == 0


def test_min_count_top_colours_and_colour_rule(cache):
    res = build(cache, min_count=3)
    assert "3005" not in res.palette and "3024" not in res.palette and res.palette["3001"] == {"red": 7}
    assert {r.part_num for r in res.dropped["below min count"]} >= {"3005", "3024"}
    top = build(cache, top_colours=2)
    assert set(top.pieces_by_colour()) == {"red", "blue"}
    assert top.dropped["outside top colours"]
    basic = build(cache, colours="basic")                                  # basic colour list only
    assert "3005" not in basic.palette and "3001" in basic.palette
    assert [r.part_num for r in basic.dropped["not a basic colour"]] == ["3005"]
    with pytest.raises(inv.InventoryError):
        inv.Options(min_count=0)


def test_shapes_all_admits_owned_parts_the_engine_can_place(cache):
    res = build(cache, shapes="all")
    assert res.palette["3703"] == {"red": 2}
    assert "3703" in pal.summary(res.palette)                              # listed for the model under "other"


def test_part_variants_and_aliases(cache):
    res = build(cache)
    assert res.palette["3062b"] == {"black": 3}      # 3062a counted as the basic 3062b
    assert res.palette["3023b"] == {"tan": 5}        # alias 3023 -> 3023b
    assert res.folded["variant"] == 3
    row = inv.Row("3001a", "", "Red", 2, ldraw_colour=4)  # a letter that LDraw does not have: same shape as 3001
    assert inv.map_part(row, inv.Options(), inv._basic_stems(pal.load_config()))[0] == "3001"
    assert inv.map_part(inv.Row("3070b", "", "Red", 1), inv.Options(), inv._basic_stems(pal.load_config()))[0] == "3070b"
    printed = build(cache, include_printed=True)
    assert printed.palette["3069b"] == {"white": 2}  # print removed, plain tile 1x2


def test_cache_makes_reruns_offline_and_missing_key_is_a_clear_error(tmp_path, cache):
    rows, cached = inv.fetch_set_parts("11111-1", cache_dir=cache, get=no_network)
    assert cached and len(rows) == len(SET_A)
    with pytest.raises(inv.InventoryError, match="REBRICKABLE_API_KEY"):
        inv.fetch_set_parts("33333-1", cache_dir=cache, get=no_network)
    with pytest.raises(inv.InventoryError):
        inv.normalise_set_num("not a set")
    assert inv.normalise_set_num("31108") == "31108-1"


def test_fetch_follows_pages_and_writes_the_cache(tmp_path):
    pages = {
        f"{inv.API_ROOT}/sets/44444-1/parts/?page_size=1000": {"results": SET_B[:2], "next": f"{inv.API_ROOT}/p2"},
        f"{inv.API_ROOT}/p2": {"results": SET_B[2:], "next": None},
    }
    seen = []

    def get(url, key):
        seen.append((url, key))
        return pages[url]

    rows, cached = inv.fetch_set_parts("44444-1", key="k", cache_dir=tmp_path, get=get, pause=0)
    assert not cached and len(rows) == len(SET_B) and all(k == "k" for _, k in seen)
    again, cached = inv.fetch_set_parts("44444-1", key="", cache_dir=tmp_path, get=no_network)
    assert cached and again == rows


def test_key_is_only_sent_to_rebrickable():
    with pytest.raises(inv.InventoryError, match="refusing"):
        inv._get("https://example.com/api/v3/lego/sets/1-1/parts/", "secret")
    with pytest.raises(inv.InventoryError, match="refusing"):
        inv._get("http://rebrickable.com/api/v3/lego/sets/1-1/parts/", "secret")


def test_local_json_import(tmp_path):
    db = {"sets": [{"setNum": "1-1"}], "inventory": [
        {"partNum": "3001", "partName": "Brick 2 x 4", "colorName": "Dark Bluish Gray", "quantity": 5},
        {"partNum": "3001", "partName": "Brick 2 x 4", "colorName": "Dark Bluish Gray", "quantity": 2},
        {"partNum": "3003", "partName": "Brick 2 x 2", "colorName": "Trans-Clear", "quantity": 1}]}
    path = tmp_path / "db.json"
    path.write_text(json.dumps(db))
    res = inv.build_inventory(local_json=path, opts=inv.Options())
    assert res.palette == {"3001": {"dark bluish gray": 7}, "3003": {"trans clear": 1}}
    with pytest.raises(inv.InventoryError):
        inv.build_inventory(sets=["1-1"], local_json=path)


def test_outputs_summary_and_dropped_list(tmp_path, cache):
    res = build(cache)
    out, summ, dropped = inv.write_outputs(res, tmp_path / "mine" / "palette.json")
    assert json.loads(out.read_text()) == res.palette
    text = summ.read_text()
    for needle in ("Before:", "Kept:", "Top shapes:", "Colours:", "not a basic shape: 1 rows", "Could not be mapped", "9999999"):
        assert needle in text, needle
    assert "3703" in dropped.read_text()


# ------------------------------------------------------------------------------ the palette file is the engine's palette
def engine(tmp_path, palette_path, body):
    code = "import brickagent as ba\n" + textwrap.dedent(body)
    env = {**os.environ, "BRICKAGENT_SET": str(palette_path)}
    return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, cwd=tmp_path)


@pytest.fixture
def mine(tmp_path, cache):
    return inv.write_outputs(build(cache), tmp_path / "out" / "palette.json")[0]


def test_palette_file_loads_through_the_same_path_as_the_basic_one(mine):
    data = pal.load_palette(mine)
    assert data["3001"] == {"red": 7}
    assert pal.palette_for(None, mine) == data
    assert pal.palette_for(3, mine)["3001"] == {"red": 3} and pal.palette_for(3, mine)["3005"] == {"dark orange": 2}  # --stock caps
    assert pal.palette_for(None, None) == pal.build_palette(None)
    assert pal.pieces_available(data) == sum(n for v in data.values() for n in v.values())
    assert pal.pieces_available(pal.build_palette(None)) is None
    assert pal.write_palette_data(mine.parent / "copy.json", data).read_text() == mine.read_text()


def test_bad_palette_files_are_refused(tmp_path):
    for bad in ({}, {"3001": {"nocolour": 1}}, {"3001": {"red": 0}}, {"3001": {}}, {"99999999": {"red": 1}}):
        p = tmp_path / "bad.json"
        p.write_text(json.dumps(bad))
        with pytest.raises((ValueError, KeyError)):
            pal.load_palette(p)
    with pytest.raises(FileNotFoundError):
        pal.resolve_palette_path(tmp_path / "missing.json")


def test_mine_resolves_to_the_default_output(tmp_path, monkeypatch, mine):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FileNotFoundError, match="bmag inventory"):
        pal.resolve_palette_path("mine")
    (tmp_path / "inventory").mkdir()
    (tmp_path / "inventory" / "palette.json").write_text(mine.read_text())
    assert pal.resolve_palette_path("mine") == pal.DEFAULT_PERSONAL
    assert pal.palette_for(None, "mine")["3001"] == {"red": 7}


def test_engine_enforces_basic_AND_owned(tmp_path, mine):
    ok = engine(tmp_path, mine, "m = ba.Assembly('m'); m.add('3001', color='red'); ba.check(m)")
    assert ok.returncode == 0, ok.stderr
    # A basic shape the user does not own (brick 2x2 3003 only exists in an unknown colour) is rejected at add().
    not_owned = engine(tmp_path, mine, "m = ba.Assembly('m'); m.add('3003', color='red')")
    assert not_owned.returncode != 0 and "KeyError" in not_owned.stderr
    # An owned part that is not a basic shape was left out of the palette: rejected at add().
    non_basic = engine(tmp_path, mine, "m = ba.Assembly('m'); m.add('3703', color='red')")
    assert non_basic.returncode != 0 and "KeyError" in non_basic.stderr
    # A colour that is not owned for that part fails the stock check.
    wrong_colour = engine(tmp_path, mine, "m = ba.Assembly('m'); m.add('3001', color='blue'); ba.check(m)")
    assert wrong_colour.returncode != 0 and "stock" in wrong_colour.stderr
    # More than owned (7 red 2x4) fails the stock check; exactly 7 does not.
    many = "m = ba.Assembly('m')\nfor i in range({n}):\n    m.add('3001', color='red', pose=ba.at(i * 100, 0, 0))\nba.check(m)"
    over = engine(tmp_path, mine, many.format(n=8))
    assert over.returncode != 0 and "used 8, available 7" in over.stderr
    fits = engine(tmp_path, mine, many.format(n=7))
    assert "stock" not in fits.stderr


# ------------------------------------------------------------------------------ wiring into builds
def test_summary_shows_real_counts_and_total(mine):
    text = pal.summary(pal.load_palette(mine))
    assert "Total pieces available:" in text and "3001: red 7" in text and "dark orange" in text
    assert "unlimited" not in text
    assert "Total pieces available" not in pal.summary(pal.build_palette(3))   # the basic palette summary is unchanged


def test_part_cap_never_exceeds_the_pieces_owned():
    assert agent.cap_from_brief({"target_parts": 400}) == 460
    assert agent.cap_from_brief({"target_parts": 400}, limit=300) == 300
    assert agent.cap_from_brief({"target_parts": 20}, limit=300) == 23
    assert agent.cap_from_brief({}, limit=10) == 10


class Fake:
    model = "fake-model"

    def __init__(self, *turns):
        self.turns, self.seen = list(turns), []

    def complete(self, system, messages, tools=None, **kw):
        self.seen.append(messages)
        return self.turns.pop(0)


def test_run_build_tells_the_model_and_caps_to_the_palette(tmp_path, mine):
    brief = Turn(text=json.dumps({"subject": "t", "target_parts": 400}), input_tokens=1, output_tokens=1)
    stop = Turn(calls=[ToolCall("finish", {"summary": "x"}, id="1")], input_tokens=1, output_tokens=1, stop_reason="STOP")
    prov = Fake(brief, stop)
    total = pal.pieces_available(pal.load_palette(mine))
    r = run_build("a test", "fake-model", provider=prov, run_dir=tmp_path / "run", palette=str(mine), max_turns=1)
    first_brief = prov.seen[0][0]["text"]
    assert f"Part cap: {total} parts" in first_brief and "Total pieces available" in first_brief
    first_build = prov.seen[1][0]["text"] if prov.seen[1][0]["role"] == "user" else ""
    assert f"at most {total} parts" in first_build and "3001: red 7" in first_build
    assert json.loads((tmp_path / "run" / "palette.json").read_text()) == pal.load_palette(mine)
    assert r["pieces_available"] == total and r["palette_file"] == str(mine)


def test_cli_rejects_a_missing_palette_before_any_model_call(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    called = []
    monkeypatch.setattr(cli, "run_build", lambda *a, **k: called.append(1))
    for argv in (["run", "x", "--palette", "mine"], ["build", "x", "--palette", "nope.json"],
                 ["run-modules", "x", "--palette", "mine"]):
        with pytest.raises(SystemExit):
            cli.main(argv)
    assert not called and "bmag inventory" in capsys.readouterr().err


def test_doctor_reports_personal_palette(tmp_path, monkeypatch, mine):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("REBRICKABLE_API_KEY", raising=False)
    monkeypatch.setattr(doctor, "_present", lambda var: "")
    assert doctor.check_personal_palette().detail.startswith("no")
    (tmp_path / "inventory").mkdir()
    (tmp_path / "inventory" / "palette.json").write_text(mine.read_text())
    c = doctor.check_personal_palette()
    data = json.loads(mine.read_text())
    assert c.ok and c.detail.startswith("yes") and f"{sum(len(v) for v in data.values())} rows" in c.detail
    assert f"{sum(n for v in data.values() for n in v.values())} pieces" in c.detail and "REBRICKABLE_API_KEY: no" in c.detail


def test_inventory_command_end_to_end_offline(tmp_path, cache, capsys):
    out = tmp_path / "o" / "palette.json"
    rc = cli.main(["inventory", "--sets", "11111-1", "22222-1", "--cache-dir", str(cache), "--out", str(out), "--min-count", "2"])
    assert rc == 0 and out.exists() and (out.parent / "summary.txt").exists()
    assert "min count=2" in capsys.readouterr().out


def test_sets_are_additive_across_runs_and_cached(tmp_path, cache):
    out = tmp_path / "o" / "palette.json"
    base = ["inventory", "--cache-dir", str(cache), "--out", str(out)]
    assert cli.main([*base, "--sets", "11111-1"]) == 0
    one = json.loads(out.read_text())
    assert cli.main([*base, "--sets", "22222"]) == 0                      # adds a set; the first stays; nothing is fetched
    two = json.loads(out.read_text())
    assert json.loads((out.parent / "sets.json").read_text()) == ["11111-1", "22222-1"]
    assert two["3001"] == {"red": 7} and one["3001"] == {"red": 4}
    assert cli.main([*base, "--min-count", "3"]) == 0                     # no --sets: rebuild from the saved list, new rule
    assert "3005" not in json.loads(out.read_text())
    assert cli.main([*base, "--sets", "11111-1", "--replace"]) == 0
    assert json.loads((out.parent / "sets.json").read_text()) == ["11111-1"]


def test_default_is_still_the_basic_palette(tmp_path):
    """Nothing changes unless --palette is given: same palette file, same prompt text, no inventory fields in the result."""
    brief = Turn(text=json.dumps({"subject": "t", "target_parts": 400}), input_tokens=1, output_tokens=1)
    stop = Turn(calls=[ToolCall("finish", {"summary": "x"}, id="1")], input_tokens=1, output_tokens=1, stop_reason="STOP")
    prov = Fake(brief, stop)
    r = run_build("a test", "fake-model", provider=prov, run_dir=tmp_path / "run", max_turns=1, stock=3)
    assert json.loads((tmp_path / "run" / "palette.json").read_text()) == pal.build_palette(3)
    assert "Total pieces available" not in prov.seen[0][0]["text"] and "Owned (part" not in prov.seen[1][0]["text"]
    assert prov.seen[0][0]["text"].count(pal.summary(pal.build_palette(3))) == 1
    assert "pieces_available" not in r and "palette_file" not in r
    assert agent.cap_from_brief({"target_parts": 400}) == 460


def test_retry_after_accepts_seconds_an_http_date_and_garbage():
    assert inv.retry_after_seconds("7") == 7 and inv.retry_after_seconds(None) == 5 and inv.retry_after_seconds("soon") == 5
    assert inv.retry_after_seconds("Wed, 21 Oct 2026 07:28:00 GMT", now=1792567680 - 30) == 30  # 2026-10-21 07:28:00 UTC
    assert inv.retry_after_seconds("Wed, 21 Oct 2015 07:28:00 GMT") == 0  # a date in the past
    assert inv.retry_after_seconds("-3") == 0


def test_rebrickable_requests_never_follow_a_redirect(monkeypatch):
    import http.server
    import threading

    hits = []

    class Evil(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(("evil", self.headers.get("Authorization")))
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *a):
            pass

    evil = http.server.HTTPServer(("127.0.0.1", 0), Evil)

    class Redirect(Evil):
        def do_GET(self):
            hits.append(("first", self.headers.get("Authorization")))
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{evil.server_port}/x")
            self.send_header("Content-Length", "0")
            self.end_headers()

    first = http.server.HTTPServer(("127.0.0.1", 0), Redirect)
    for srv in (evil, first):
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    real = inv.urlparse
    # point the host check at the local server; the request itself goes through the real no-redirect opener
    monkeypatch.setattr(inv, "urlparse", lambda u: type("U", (), {"scheme": "https", "hostname": "rebrickable.com"})())
    try:
        with pytest.raises(inv.InventoryError, match="HTTP 302"):
            inv._get(f"http://127.0.0.1:{first.server_port}/api", "KEY")
    finally:
        first.shutdown()
        evil.shutdown()
        inv.urlparse = real
    assert [h[0] for h in hits] == ["first"]  # the redirect target never saw the key
