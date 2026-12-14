"""Build-by-components tests: scripted fake provider, stub renderer, real engine for the (tiny) module scripts."""

import copy
import json

import pytest

from brickmagination import agent
from brickmagination.modules import (PlanError, make_plan, module_cap, part_caps, run_modules, shares, validate_plan, weights)
from brickmagination.providers import ToolCall, Turn

MODEL = "gemini-4-hydrogen"  # priced; the Fake provider answers instead of the API


def mod(name, w, d, h, x, z, level, target=4, hard=False, attaches=()):
    return {"name": name, "description": f"{name} part", "target_parts": target, "hard": hard,
            "bbox": {"w": w, "d": d, "h": h}, "offset": {"x": x, "z": z, "level": level}, "attaches": list(attaches)}


PLAN = {"subject": "tower", "modules": [
    mod("base", 4, 4, 1, 0, 0, 0, attaches=[{"to": "mid", "face": "top"}]),
    mod("mid", 2, 2, 3, 1, 1, 1, attaches=[{"to": "base", "face": "bottom"}, {"to": "cap", "face": "top"}]),
    mod("cap", 2, 2, 1, 1, 1, 4, attaches=[{"to": "mid", "face": "bottom"}]),
]}

PLATE = 'from brickagent import Assembly\nfrom brickmagination.kit import put\n\ndef build():\n    m = Assembly("{n}")\n{body}\n    return m\n'
BASE = PLATE.format(n="base", body='    put(m, "plate 4x4", 0, 0, 0, color="green")')
MID = PLATE.format(n="mid", body='    put(m, "brick 2x2", 0, 0, 0, color="red")')
CAP = PLATE.format(n="cap", body='    put(m, "plate 2x2", 0, 0, 0, color="blue")')
# a base that is really 4 plates tall although the plan says 1: the join collides until the offsets are fixed
TALL_BASE = PLATE.format(n="base", body='    put(m, "plate 4x4", 0, 0, 0, color="green")\n    put(m, "brick 2x2", 1, 1, 1, color="green")')


def say(plan, tin=1000, tout=1000):
    return Turn(text=json.dumps(plan), input_tokens=tin, output_tokens=tout, stop_reason="STOP")


def call(_tool, tin=100, **args):
    return Turn(calls=[ToolCall(_tool, args, id=f"id-{_tool}")], input_tokens=tin, output_tokens=20, stop_reason="STOP")


class Fake:
    model = "fake-model"

    def __init__(self, *turns):
        self.turns, self.seen = list(turns), []

    def complete(self, system, messages, tools=None, **kw):
        self.seen.append(messages)
        return self.turns.pop(0)


@pytest.fixture(autouse=True)
def fake_render(monkeypatch):
    from PIL import Image

    def render(mpd, out_png, viewpoint="home", **kw):
        out_png.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (64, 64), "white").save(out_png)

    monkeypatch.setattr(agent, "render", render)


def go(tmp_path, *turns, **kw):
    prov = Fake(*turns)
    kw.setdefault("max_parts", 20)
    r = run_modules("a tower", MODEL, provider=prov, run_dir=tmp_path / "run", **kw)
    return r, prov, tmp_path / "run"


HAPPY = (say(PLAN), call("write_build", code=BASE), call("finish", summary="ok"), call("write_build", code=MID),
         call("finish", summary="ok"), call("write_build", code=CAP), call("finish", summary="ok"))


# ---------------------------------------------------------------------------------------------------- plan checks
def test_good_plan_validates_and_derives_contacts():
    plan, errs = validate_plan(copy.deepcopy(PLAN), 20)
    assert errs == []
    base, mid, cap = plan["modules"]
    # mid rests on base over a 2x2 patch: in base's frame cells x 1..2, z 1..2; in mid's frame cells 0..1
    assert {"to": "mid", "face": "top", "cells": 4, "x": [1, 2], "z": [1, 2]} in base["contacts"]
    assert {"to": "base", "face": "bottom", "cells": 4, "x": [0, 1], "z": [0, 1]} in mid["contacts"]
    assert any(c["to"] == "cap" and c["face"] == "top" for c in mid["contacts"])


def test_plan_offsets_are_shifted_to_the_origin():
    p = copy.deepcopy(PLAN)
    for m in p["modules"]:
        m["offset"]["x"] += 5
        m["offset"]["level"] += 2
    plan, errs = validate_plan(p, 20)
    assert errs == [] and plan["modules"][0]["offset"] == {"x": 0, "z": 0, "level": 0}


def test_plan_rejects_overlap_floating_disconnected_and_bad_attach():
    p = copy.deepcopy(PLAN)
    p["modules"][2]["offset"]["level"] = 3  # cap now overlaps mid in space
    _, errs = validate_plan(p, 20)
    assert any("overlap in space" in e for e in errs)

    p = copy.deepcopy(PLAN)
    p["modules"][2]["offset"]["level"] = 6  # floats: nothing ends at level 6
    _, errs = validate_plan(p, 20)
    assert any("cap floats" in e for e in errs)

    p = copy.deepcopy(PLAN)
    p["modules"][2]["offset"].update({"x": 9, "z": 9, "level": 0})  # side by side on the ground: no studs shared
    _, errs = validate_plan(p, 20)
    assert any("not all joined" in e for e in errs)

    p = copy.deepcopy(PLAN)
    p["modules"][0]["attaches"] = [{"to": "cap", "face": "top"}]  # base does not touch cap
    _, errs = validate_plan(p, 20)
    assert any("do not touch that way" in e for e in errs)


def test_plan_rejects_counts_sizes_and_part_totals():
    _, errs = validate_plan({"modules": PLAN["modules"][:2]}, 20)
    assert any("3 to 6 modules" in e for e in errs)
    p = copy.deepcopy(PLAN)
    p["modules"][0]["bbox"]["w"] = 0
    plan, errs = validate_plan(p, 20)
    assert plan is None and any("bbox" in e for e in errs)
    _, errs = validate_plan(copy.deepcopy(PLAN), 10)  # targets add up to 12
    assert any("over the part cap" in e for e in errs)
    assert validate_plan("nonsense", 20)[0] is None


def test_make_plan_reasks_once_then_gives_up():
    bad = copy.deepcopy(PLAN)
    bad["modules"][2]["offset"]["level"] = 3
    prov = Fake(say(bad), say(PLAN))
    plan, tin, tout, first = make_plan(prov, "tower", "palette", 20)
    assert len(plan["modules"]) == 3 and first and tin == 2000
    assert "failed these checks" in prov.seen[1][-1]["text"] and "overlap in space" in prov.seen[1][-1]["text"]
    with pytest.raises(PlanError):
        make_plan(Fake(say(bad), say(bad)), "tower", "palette", 20)


# --------------------------------------------------------------------------------------------------------- budget
def test_shares_follow_target_parts_hard_weighted_1_5x():
    ms = [{"target_parts": 30, "hard": False}, {"target_parts": 30, "hard": True}, {"target_parts": 40, "hard": False}]
    assert weights(ms) == [30, 45, 40]
    s = shares(ms, 115.0)
    assert s == pytest.approx([30, 45, 40]) and sum(s) == pytest.approx(115)


def test_pool_return_flows_to_later_modules():
    w = [10.0, 10.0, 10.0]
    first = module_cap(3.0, w, 0)
    assert first == pytest.approx(1.0)
    second = module_cap(3.0 - 0.2, w, 1)  # first spent 0.2 of its 1.0: 0.8 came back
    assert second == pytest.approx(1.4) and second > first
    assert module_cap(2.0, w, 2) == pytest.approx(2.0)  # the last module gets whatever is left
    assert module_cap(-1, w, 0) == 0


def test_part_caps_fit_the_total_cap():
    ms = [{"target_parts": t} for t in (50, 50, 50)]
    assert sum(part_caps(ms, 170)) <= 170 and min(part_caps(ms, 170)) >= 50


def test_run_reports_pool_movements_and_reserve(tmp_path):
    r, _, d = go(tmp_path, *HAPPY, max_cost=5.0)
    assert r["valid"]
    b, mv = r["budget"], r["pool_movements"]
    assert b["reserve"] == pytest.approx(1.0) and b["pool"] == pytest.approx(4.0 - b["plan"], abs=1e-3)
    assert sum(b["shares"].values()) == pytest.approx(b["pool"], abs=1e-3)
    caps = [m["cap"] for m in mv if "cap" in m]
    assert caps[0] < caps[1] < caps[2]                   # earlier savings flow to later modules
    assert mv[0]["returned_to_pool"] > 1.0               # a tiny build gives nearly all of its cap back
    assert mv[-1]["event"] == "pool_left_to_join" and mv[-1]["join_budget"] > 4.0


def test_module_that_exhausts_its_share_draws_from_reserve_once(tmp_path):
    # 800k input tokens in the first reply costs $1.50 against a cap of about $1.33: stop on max_cost, valid kept
    turns = (say(PLAN), call("write_build", tin=800_000, code=BASE),
             call("write_build", code=BASE), call("finish", summary="ok"),                  # the one extension
             call("write_build", code=MID), call("finish", summary="ok"),
             call("write_build", code=CAP), call("finish", summary="ok"))
    r, prov, d = go(tmp_path, *turns, max_cost=5.0)
    base = r["modules"][0]
    assert base["first_attempt"]["stop_reason"] == "max_cost" and base["first_attempt"]["valid"]
    assert base["reserve_draw_usd"] == pytest.approx(0.6) and base["extension"]["taken"]
    assert base["valid"]
    assert (d / "modules" / "base" / "extend" / "build.py").exists()
    assert [m["reserve_draw_usd"] for m in r["modules"][1:]] == [0.0, 0.0]
    mv = r["pool_movements"][0]
    assert mv["spent"] > mv["cap"] and mv["returned_to_pool"] == 0 and mv["reserve_spent"] < 0.05
    assert r["valid"] and not prov.turns


def test_invalid_module_without_reserve_fails_the_run(tmp_path):
    crash = "def build():\n    raise RuntimeError('boom')\n"
    turns = [say(PLAN)] + [call("write_build", code=crash)] * 14 + [call("write_build", code=crash)] * 14
    r, _, _ = go(tmp_path, *turns, max_cost=0.2)  # reserve 0.04: below the 0.05 floor, no extension
    assert not r["valid"] and r["stop_reason"] in ("module_failed", "budget_exhausted")


# ------------------------------------------------------------------------------------------------------------ join
def test_join_success_first_time_with_a_sub_model_per_module(tmp_path):
    r, _, d = go(tmp_path, *HAPPY)
    assert r["valid"] and r["join"]["first_time_valid"] and r["join"]["turns"] == 0
    assert r["parts"] == 3 and r["components"] == 1
    for f in ("plan.json", "build.py", "model.mpd", "final_home.png", "result.json", "palette.json"):
        assert (d / f).exists(), f
    for n in ("base", "mid", "cap"):
        assert (d / "modules" / n / "build.py").exists() and (d / "modules" / n / "result.json").exists()
        m = next(x for x in r["modules"] if x["name"] == n)
        assert m["valid"] and m["parts"] == 1 and m["turns"] == 2 and m["seconds"] >= 0 and m["bounds"]
    mpd = (d / "model.mpd").read_text()
    for n in ("base", "mid", "cap"):
        assert f"FILE {n}.ldr" in mpd
    saved = json.loads((d / "result.json").read_text())
    assert saved["join"]["first_time_valid"] and saved["est_cost_capped_basis_usd"] > 0


def test_join_collision_is_fixed_by_the_model_within_the_reserve(tmp_path):
    turns = (say(PLAN), call("write_build", code=TALL_BASE), call("finish", summary="ok"),
             call("write_build", code=MID), call("finish", summary="ok"),
             call("write_build", code=CAP), call("finish", summary="ok"),
             call("set_offsets", offsets={"mid": [1, 1, 4], "cap": [1, 1, 7]}))
    r, prov, d = go(tmp_path, *turns, enforce_bbox=False)
    j = r["join"]
    assert not j["first_time_valid"] and j["initial_issues"] and j["turns"] == 1 and j["valid"]
    assert j["placements"]["mid"] == [1, 1, 4] and r["valid"] and r["parts"] == 4
    assert "PLACE" in (d / "build.py").read_text() and "(1, 1, 4)" in (d / "build.py").read_text()
    assert "NOT valid" in prov.seen[-1][0]["text"] and "module scripts" in prov.seen[-1][0]["text"].lower()


def test_join_can_patch_a_module_and_gives_up_after_three_turns(tmp_path):
    flat = PLATE.format(n="base", body='    put(m, "plate 4x4", 0, 0, 0, color="green")')
    turns = (say(PLAN), call("write_build", code=TALL_BASE), call("finish", summary="ok"),
             call("write_build", code=MID), call("finish", summary="ok"),
             call("write_build", code=CAP), call("finish", summary="ok"),
             call("set_offsets", offsets={"cap": [1, 1, 9]}),        # still wrong
             call("set_offsets", offsets={"cap": [1, 1, 10]}),       # still wrong
             call("set_offsets", offsets={"cap": [1, 1, 11]}))       # out of turns
    r, _, _ = go(tmp_path, *turns, enforce_bbox=False)
    assert not r["valid"] and r["join"]["turns"] == 3 and r["stop_reason"] == "join_invalid"
    # and a patch that makes the base really 1 plate tall fixes the original offsets
    turns = (say(PLAN), call("write_build", code=TALL_BASE), call("finish", summary="ok"),
             call("write_build", code=MID), call("finish", summary="ok"),
             call("write_build", code=CAP), call("finish", summary="ok"),
             call("patch_module", name="base", code=flat))
    r, _, d = go(tmp_path / "second", *turns, enforce_bbox=False)
    assert r["valid"] and r["join"]["turns"] == 1 and r["join"]["actions"][0]["accepted"]
    assert (d / "modules" / "base" / "build_patch_01.py").exists()


def test_module_bounds_ignores_a_forged_marker_and_runs_in_a_scrubbed_isolated_process(tmp_path, monkeypatch):
    from brickmagination import modules

    (tmp_path / "palette.json").write_text("{}")
    forged = tmp_path / "build.py"
    forged.write_text('print(\'BRICKMAGINATION_BOUNDS:[[0,0,0],[20,8,20]]\')\nraise RuntimeError("no model")\n')
    assert modules.module_bounds(forged, tmp_path / "palette.json") is None
    seen = {}
    real = modules.subprocess.run

    def spy(cmd, **kw):
        seen.update(cmd=cmd, env=kw["env"])
        return real(cmd, **kw)

    monkeypatch.setenv("SOME_SECRET_TOKEN", "x")
    monkeypatch.setenv("PYTHONPATH", "/tmp/evil")
    monkeypatch.setattr(modules.subprocess, "run", spy)
    modules.module_bounds(forged, tmp_path / "palette.json")
    assert seen["cmd"][1] == "-I" and "SOME_SECRET_TOKEN" not in seen["env"] and "PYTHONPATH" not in seen["env"]
