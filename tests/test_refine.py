"""Review rounds with a scripted fake provider and a stub renderer: no network, no LPub3D."""

import json

import pytest
from PIL import Image

from brickmagination import agent
from brickmagination.engine import run_build_script
from brickmagination.palette import write_palette
from brickmagination.providers import ToolCall, Turn
from brickmagination.refine import refine


def house(gap: bool, extra: int = 0) -> str:
    return f'''
from brickagent import Assembly
from brickmagination.kit import put

def build():
    m = Assembly("h")
    put(m, "3032", 0, 0, 0, color="green")
    for c in range(4):
        if c == 3:
            put(m, "3009", 0, 0, 10, color="red")  # a 1x6 lintel bridges whatever is missing below it
        else:
            for x in range(6):
                if not ({gap} and (x, c) == (2, 2)):
                    put(m, "3005", x, 0, 1 + 3 * c, color="red")
        for z in (1, 2):
            for x in (0, 5):
                put(m, "3005", x, z, 1 + 3 * c, color="red")
        for x in range(6):
            put(m, "3005", x, 3, 1 + 3 * c, color="red")
    for x, z in [(1, 0), (4, 3)][:{extra}]:
        put(m, "3005", x, z, 13, color="blue")  # lone 1x1s on the wall tops
    return m
'''


def call(name, **args):
    return Turn(calls=[ToolCall(name, args, id=name)], input_tokens=100, output_tokens=20, stop_reason="STOP")


class Fake:
    model = "fake-model"

    def __init__(self, *turns):
        self.turns, self.seen = list(turns), []

    def complete(self, system, messages, tools=None, **kw):
        self.seen.append(messages)
        return self.turns.pop(0)


@pytest.fixture(autouse=True)
def fake_render(monkeypatch):
    def render(mpd, out_png, viewpoint="home", **kw):
        out_png.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (64, 64), "white").save(out_png)

    monkeypatch.setattr(agent, "render", render)


def make_run(tmp_path, script):
    d = tmp_path / "run"
    d.mkdir()
    write_palette(d / "palette.json")
    (d / "prompt.txt").write_text("a red box")
    (d / "brief.json").write_text(json.dumps({"subject": "red box", "size_studs": {"width": 6, "depth": 4}}))
    (d / "build.py").write_text(script)
    run_build_script(d / "build.py", d / "palette.json", mpd_path=d / "model.mpd", cwd=d)
    assert (d / "model.mpd").exists()
    return d


def test_improving_round_is_accepted(tmp_path):
    d = make_run(tmp_path, house(gap=True))
    fake = Fake(call("write_build", code=house(gap=False)), call("finish", summary="filled the gap"))
    r = refine(d, "fake-model", rounds=1, provider=fake, max_parts=60)
    rd = r["rounds"][0]
    assert rd["accepted"] and rd["improved"] and rd["valid"] and rd["reason"] == "accepted"
    assert rd["scores_after"]["tidiness"] > rd["scores_before"]["tidiness"]
    assert "gap=False" not in (d / "build.py").read_text() and (d / "build.py").read_text() == house(gap=False)
    assert (d / "refine_01" / "previous_build.py").read_text() == house(gap=True)
    assert json.loads((d / "refine_result.json").read_text())["final"]["accepted_rounds"] == 1
    # the model was shown the current script, the review and the renders
    first = fake.seen[0][0]
    assert "CURRENT build.py" in first["text"] and "MEASURED REVIEW" in first["text"] and "missing brick" in first["text"]
    assert first["images"]


def test_worse_round_keeps_previous_version(tmp_path):
    d = make_run(tmp_path, house(gap=True))
    worse = house(gap=True, extra=2)  # still valid, but adds loose 1x1s without fixing the gap
    fake = Fake(call("write_build", code=worse), call("finish", summary="x"))
    r = refine(d, "fake-model", rounds=1, provider=fake, max_parts=100)
    rd = r["rounds"][0]
    assert not rd["accepted"] and rd["valid"] and not rd["improved"]
    assert (d / "build.py").read_text() == house(gap=True)
    assert (d / "refine_01" / "build.py").read_text() == worse  # kept for inspection


def test_invalid_round_is_rejected(tmp_path):
    d = make_run(tmp_path, house(gap=True))
    fake = Fake(call("write_build", code="def build():\n    raise RuntimeError('boom')\n"),
                call("write_build", code="def build():\n    raise RuntimeError('boom')\n"))
    r = refine(d, "fake-model", rounds=1, provider=fake, max_turns=2)
    assert not r["rounds"][0]["accepted"] and r["rounds"][0]["reason"] == "no valid build produced"
    assert (d / "build.py").read_text() == house(gap=True)


def test_clean_build_needs_no_round(tmp_path):
    d = make_run(tmp_path, house(gap=False))
    r = refine(d, "fake-model", rounds=2, provider=Fake(), min_severity=1.1)
    assert not r["rounds"][0]["accepted"] and "nothing" in r["rounds"][0]["reason"]


def test_cap_hit_is_flagged(tmp_path):
    d = make_run(tmp_path, house(gap=False))
    n = json.loads(json.dumps(refine(d, "fake-model", rounds=0, provider=Fake(), max_parts=1)))
    assert n["initial"]["cap_hit"] is False
    d2 = make_run(tmp_path / "b" if (tmp_path / "b").mkdir() is None else tmp_path, house(gap=False))
    parts = refine(d2, "fake-model", rounds=0, provider=Fake())["initial"]["parts"]
    assert refine(d2, "fake-model", rounds=0, provider=Fake(), max_parts=parts)["initial"]["cap_hit"] is True


def test_budget_exhausted_stops_rounds(tmp_path):
    d = make_run(tmp_path, house(gap=True))
    r = refine(d, "fake-model", rounds=2, provider=Fake(), budget=0.0)
    assert "budget used up" in r["rounds"][0]["reason"] and len(r["rounds"]) == 1


def test_round_cost_cap_is_passed_to_the_loop(tmp_path, monkeypatch):
    seen = {}
    real = agent.Run

    class Spy(real):
        def __init__(self, *a, **kw):
            seen.update(kw)
            super().__init__(*a, **kw)

    monkeypatch.setattr(agent, "Run", Spy)
    d = make_run(tmp_path, house(gap=True))
    refine(d, "fake-model", rounds=1, provider=Fake(call("finish", summary="x")), round_cost=0.4, budget=0.25, max_turns=1)
    assert seen["max_cost"] == 0.25  # the smaller of the round cap and what is left of the budget


def test_cap_follows_brief_target_with_headroom():
    assert agent.cap_from_brief({"target_parts": 40}) == 46
    assert agent.cap_from_brief({"target_parts": 6}) == 8
    assert agent.cap_from_brief({}) == agent.HARD_CAP and agent.cap_from_brief({"target_parts": "many"}) == agent.HARD_CAP
