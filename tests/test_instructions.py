"""Step ordering, LDraw emit, and an end-to-end PDF through LPub3D (skipped when LPub3D is absent)."""

import numpy as np
import pytest
from brickagent import check, connections
from pypdf import PdfReader

from brickmagination import lpub
from brickmagination.instructions import (count_parts, count_steps, emit_mpd, make_instructions, order_steps, parts_list,
                                    _bounds)
from brickmagination.samples import bridge, house


@pytest.fixture(scope="module", params=["house", "bridge"])
def built(request):
    model = {"house": house, "bridge": bridge}[request.param]()
    check(model)
    return model


def test_samples_pass_check():
    assert len(check(house())) >= 25


def test_every_part_once(built):
    flat, steps = order_steps(built)
    seen = [i for s in steps for i in s.parts]
    assert sorted(seen) == list(range(len(flat)))


def test_step_cap_respected(built):
    for cap in (3, 8):
        _, steps = order_steps(built, cap)
        assert max(len(s.parts) for s in steps) <= cap


def test_never_before_part_beneath(built):
    """For every connected pair, the part lower down is in the same or an earlier step; never later."""
    flat, steps = order_steps(built, cap=4)
    step_of = {i: n for n, s in enumerate(steps) for i in s.parts}
    bottom = [_bounds(p)[1][1] for p in flat]
    pairs = 0
    for e in connections(built).edges:
        a, b = int(e["a"]), int(e["b"])
        if abs(bottom[a] - bottom[b]) < 0.5:
            continue
        lower, upper = (a, b) if bottom[a] > bottom[b] else (b, a)
        assert step_of[lower] < step_of[upper]  # strictly earlier: a step never holds a part and what it rests on
        pairs += 1
    assert pairs > 0


def test_layers_never_go_backwards(built):
    _, steps = order_steps(built)
    layers = [s.layer for s in steps]
    assert layers == sorted(layers)


def test_no_tiny_remainder_steps():
    """Layers split into even groups, so a 9-part layer is 5+4, not 8+1."""
    from brickmagination.instructions import order_steps as o
    flat, steps = o(house(), cap=8)
    sizes = {}
    for s in steps:
        sizes.setdefault(s.layer, []).append(len(s.parts))
    assert all(max(v) - min(v) <= 1 for v in sizes.values())


def test_bridge_beam_after_both_pillars():
    flat, steps = order_steps(bridge(), cap=2)
    step_of = {i: n for n, s in enumerate(steps) for i in s.parts}
    beam = next(i for i, p in enumerate(flat) if p.stem == "3006")
    pillars = [i for i, p in enumerate(flat) if p.stem == "3003"]
    assert len(pillars) == 4 and all(step_of[i] < step_of[beam] for i in pillars)


def test_emit_counts_and_reparse(built):
    flat, steps = order_steps(built)
    text = emit_mpd(flat, steps, "t")
    assert count_steps(text) == len(steps)
    assert count_parts(text) == len(flat)
    assert "0 !LPUB ASSEM CAMERA_ANGLES GLOBAL 30 45" in text
    plain = emit_mpd(flat, steps, "t", with_steps=False)
    assert count_steps(plain) == 0 and count_parts(plain) == len(flat)


def test_emit_positions_roundtrip(built):
    flat, steps = order_steps(built)
    rows = [ln.split() for ln in emit_mpd(flat, steps, "t").splitlines() if ln.startswith("1 ")]
    order = [i for s in steps for i in s.parts]
    for row, i in zip(rows, order):
        assert int(row[1]) == flat[i].color and row[-1] == f"{flat[i].stem}.dat"
        assert np.allclose([float(v) for v in row[2:5]], flat[i].pos, atol=1e-5)


def test_parts_list_counts():
    flat, _ = order_steps(house())
    assert sum(n for _, _, n in parts_list(flat)) == len(flat)


@pytest.mark.skipif(not lpub.available(), reason="LPub3D not installed")
def test_pdf_end_to_end(tmp_path):
    from brickagent import Assembly, move
    model = Assembly("tiny")  # a few parts keep the uncached run to about a minute
    model.add("plate 2x4", color="green")
    model.add("brick 2x2", pose=move(-20, -24, 0), color="red")
    model.add("brick 2x2", pose=move(-20, -48, 0), color="white")
    check(model)
    info = make_instructions(model, tmp_path, "Test Tiny", views=("home",))
    assert info["pdf"].exists() and info["cover"].exists()
    assert info["pages"] == len(PdfReader(str(info["pdf"])).pages)
    assert info["pages"] == info["steps"] + 1 >= 3  # cover plus one page per step


# ---------------------------------------------------------------- batched renders

def test_recolour_steps_colours_by_step_and_keeps_geometry():
    from brickmagination import lpub_batch
    text = "0 FILE m\n1 7 1 2 3 1 0 0 0 1 0 0 0 1 3001.dat\n0 STEP\n1 7 4 5 6 1 0 0 0 1 0 0 0 1 3001.dat\n0 STEP\n0 NOFILE\n"
    out = lpub_batch.recolour_steps(text).splitlines()
    assert [ln.split()[1] for ln in out if ln.startswith("1 ")] == ["4", "1"]
    assert out[1].split()[2:] == text.splitlines()[1].split()[2:]


def test_new_part_masks_find_changed_pixels(tmp_path):
    from PIL import Image
    from brickmagination import lpub_batch
    paths = []
    for n, box in enumerate([None, (2, 2, 6, 6)]):
        img = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
        if box:
            img.paste((255, 0, 0, 255), box)
        paths.append(tmp_path / f"{n}.png")
        img.save(paths[-1])
    masks = lpub_batch.new_part_masks(paths)
    assert masks[0] is None and masks[1].getbbox() == (2, 2, 6, 6)


def test_render_steps_rejects_wrong_picture_count(monkeypatch, tmp_path):
    from brickmagination import lpub_batch
    monkeypatch.setattr(lpub, "run", lambda args, **kw: (tmp_path / "s01.png").write_bytes(b"x"))
    with pytest.raises(lpub_batch.BatchError):
        lpub_batch.render_steps(tmp_path / "m.mpd", "s", 3, work=tmp_path, args=[], size=10)


def test_booklet_falls_back_when_batch_fails(monkeypatch, tmp_path):
    from brickmagination import instructions, lpub_batch
    called = []
    monkeypatch.setattr(instructions, "_batch_step_renders", lambda *a, **k: (_ for _ in ()).throw(lpub_batch.BatchError("x")))
    monkeypatch.setattr(instructions, "_single_step_renders", lambda *a, **k: called.append(1) or (_ for _ in ()).throw(StopIteration))
    model = house()
    flat, steps = order_steps(model)
    with pytest.raises(StopIteration):
        instructions.build_booklet(flat, steps, "t", tmp_path / "c.png", tmp_path / "o.pdf", tmp_path, tmp_path, angles=(30, 45), timeout=5)
    assert called


def test_no_fade_flags_remain():
    import inspect
    assert "fade_opacity" not in inspect.getsource(lpub) and '"--fade' not in inspect.getsource(lpub)
    assert "fade_opacity" not in inspect.signature(make_instructions).parameters
