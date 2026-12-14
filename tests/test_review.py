import time

import pytest
from brickagent import Assembly

from brickmagination.kit import footprint, put
from brickmagination.review import flat_parts, improved, review, voxelise


def vox(m):
    return voxelise(flat_parts(m))


def base(m, w, d, colour="green"):
    """A one-plate base w x d studs at the origin (w >= d)."""
    part = {(6, 4): "3032", (8, 8): "41539", (4, 4): "3031"}[(w, d)]
    rot = 0 if footprint(part, 0) == (w, d) else 90
    put(m, part, 0, 0, 0, rot=rot, color=colour)


def box_house(front_gaps=(), back_gaps=(), course_colour="red"):
    """6 x 4 stud shell, 4 courses of 1x1-row walls on a plate; gaps are (x, course) 1x1 cells left empty."""
    m = Assembly("house")
    base(m, 6, 4)
    for c in range(4):
        level = 1 + 3 * c
        for z, gaps in ((0, front_gaps), (3, back_gaps)):
            for x in range(6):
                if (x, c) not in gaps:
                    put(m, "3005", x, z, level, color=course_colour)
        for z in (1, 2):
            for x in (0, 5):
                put(m, "3005", x, z, level, color=course_colour)
    return m


def test_voxel_counts_for_known_parts():
    m = Assembly("t")
    put(m, "3001", 0, 0, 0, color="red")  # brick 2x4 -> 4 x 2 studs, 3 plates
    v = vox(m)
    assert (v.occ > 0).sum() == 4 * 2 * 3 and v.shape == (4, 3, 2)
    m = Assembly("t")
    put(m, "3001", 3, 5, 2, rot=90, color="red")  # turned: 2 along x, 4 along z, bottom at level 2
    v = vox(m)
    assert (v.occ > 0).sum() == 24 and v.shape == (2, 3, 4)
    assert v.origin == (3, 2, 5)
    m = Assembly("t")
    put(m, "3020", 0, 0, 0, color="red")  # plate 2x4: one plate tall, studs do not count
    v = vox(m)
    assert (v.occ > 0).sum() == 8 and v.shape[1] == 1


def test_slope_cells_are_partial_and_colour_recorded():
    m = Assembly("t")
    put(m, "3298", 0, 0, 0, color="blue")  # slope 3x2
    v = vox(m)
    assert (v.occ == 2).sum() == (v.occ > 0).sum() > 0
    assert set(v.col[v.occ > 0]) == {1}


def test_symmetric_build_scores_full_and_asymmetric_names_the_side():
    brief = {"symmetry": "left-right"}
    m = Assembly("sym")
    base(m, 6, 4)
    for x in (0, 5):
        for level in (1, 4):
            put(m, "3005", x, 1, level, color="red")
    put(m, "3003", 2, 1, 1, color="blue")
    r = review(m, brief)
    assert r.measures["symmetry"]["axes"]["x"]["occupancy_match"] == 1.0
    assert r.scores["symmetry"] == pytest.approx(1.0)

    put(m, "3005", 0, 1, 7, color="red")  # a tower on the low-x side only
    put(m, "3005", 0, 1, 10, color="red")
    r2 = review(m, brief)
    assert r2.scores["symmetry"] < 1.0
    texts = [f.text for f in r2.findings if f.measure == "symmetry"]
    assert any(t.startswith("low-x side has") and "level 7..12" in t for t in texts), texts
    assert not any(t.startswith("high-x side has") for t in texts)


def test_symmetry_is_advisory_without_a_declared_axis():
    m = Assembly("a")
    base(m, 6, 4)
    put(m, "3005", 0, 0, 1, color="red")
    r = review(m, {"symmetry": "none"})
    assert "symmetry" not in r.scores and r.measures["symmetry"]["advisory"]


def test_colour_mismatch_across_the_mirror():
    m = Assembly("c")
    base(m, 6, 4)
    for x, colour in ((0, "red"), (5, "blue")):
        for z in (0, 1, 2):
            put(m, "3005", x, z, 1, color=colour)
    r = review(m, {"symmetry": "left-right"})
    ax = r.measures["symmetry"]["axes"]["x"]
    assert ax["occupancy_match"] == 1.0 and ax["colour_match"] < 1.0
    assert any("colours differ across the mirror" in f.text for f in r.findings)


def test_flat_wall_is_flagged_and_cube_is_not():
    wall = Assembly("wall")
    for c in range(4):
        for x in range(0, 8, 2):
            put(wall, "3004", x, 0, 3 * c, color="red")
    rw = review(wall)
    assert rw.measures["depth"]["flat_relief"] and rw.measures["depth"]["score"] <= 0.3
    assert any("flat relief" in f.text for f in rw.findings)

    cube = Assembly("cube")
    for c in range(4):
        for x in range(0, 4, 2):
            for z in range(4):
                put(cube, "3004", x, z, 3 * c, color="red")
    rc = review(cube)
    assert not rc.measures["depth"]["flat_relief"] and rc.measures["depth"]["score"] == 1.0
    assert not any("free-standing" in f.text for f in rc.findings)


def test_freestanding_thin_sheet_is_flagged_but_a_house_wall_is_not():
    sheet = Assembly("sheet")
    base(sheet, 6, 4)
    for c in range(4):
        for x in range(6):
            put(sheet, "3005", x, 1, 1 + 3 * c, color="red")  # one stud thick, nothing behind or beside it
    texts = [f.text for f in review(sheet).findings]
    assert any(t.startswith("free-standing") for t in texts), texts
    assert not any(t.startswith("free-standing") for t in (f.text for f in review(box_house()).findings))


def test_missing_brick_is_one_hole_at_the_right_place():
    r = review(box_house(front_gaps={(2, 2)}))
    gaps = [f for f in r.findings if f.where and f.where.get("kind") in ("small gap", "ragged gap")]
    assert len(gaps) == 1, [f.text for f in r.findings]
    assert "x=2" in gaps[0].text and "level 7..9" in gaps[0].text and "z=" not in gaps[0].text.split(" at ")[1].split(",")[0]
    assert gaps[0].where["kind"] == "small gap"
    assert {h["kind"] for h in review(box_house()).measures["loose_ends"]["holes"]} == {"well"}  # the open top only


def test_door_opening_is_not_called_ragged():
    gaps = {(x, c) for x in (2, 3) for c in range(3)}  # 2 wide, three courses high, standing on the plate
    r = review(box_house(front_gaps=gaps))
    kinds = {f.where["kind"] for f in r.findings if f.where and "kind" in f.where}
    assert "door-like opening" in kinds and "ragged gap" not in kinds, [f.text for f in r.findings]
    door = [f for f in r.findings if f.where and f.where.get("kind") == "door-like opening"][0]
    assert door.severity < 0.2


def test_ragged_gap_is_called_ragged():
    gaps = {(2, 1), (3, 1), (3, 2)}  # L-shaped hole in the middle of the wall
    r = review(box_house(front_gaps=gaps))
    assert any(f.where and f.where.get("kind") == "ragged gap" for f in r.findings)


def test_stray_single_piece_is_found():
    m = Assembly("stray")
    base(m, 6, 4)
    for x in range(6):
        for z in range(4):
            put(m, "3005", x, z, 1, color="red")
    put(m, "3005", 2, 1, 4, color="yellow")  # one lonely 1x1 on a flat roof
    r = review(m)
    stray = [f for f in r.findings if f.text.startswith("stray single piece")]
    assert len(stray) == 1 and "x=2, z=1, level 4..6" in stray[0].text and "3005" in stray[0].text
    assert not any(f.text.startswith("stray") for f in review(box_house()).findings)


def test_colour_speckle_and_bleed():
    m = Assembly("speck")
    base(m, 6, 4)
    for c in range(4):
        for x in range(6):
            for z in (0,):
                put(m, "3005", x, z, 1 + 3 * c, color="red" if (x, c) != (2, 1) else "white")
    r = review(m)
    assert any(f.text.startswith("colour speckle") for f in r.findings)

    m = Assembly("bleed")  # a 2-wide, 3-high white notch rising into a red surface from a white band
    base(m, 6, 4)
    for c in range(4):
        for x in range(6):
            colour = "white" if c == 0 else ("white" if x in (2, 3) and c < 3 else "red")
            put(m, "3005", x, 0, 1 + 3 * c, color=colour)
    r = review(m)
    assert any(f.text.startswith("colour bleed") for f in r.findings), [f.text for f in r.findings]


def test_proportions_against_the_brief():
    m = Assembly("p")
    for z in range(4):
        for x in range(0, 6, 2):
            put(m, "3004", x, z, 0, color="red")
    ok = review(m, {"size_studs": {"width": 6, "depth": 4}, "height_plates": 3})
    assert ok.measures["proportions"]["ratios"] == {"width": 1.0, "depth": 1.0, "height": 1.0}
    assert ok.scores["proportions"] == pytest.approx(1.0)
    bad = review(m, {"size_studs": {"width": 12, "depth": 4}, "height_plates": 9})
    texts = [f.text for f in bad.findings if f.measure == "proportions"]
    assert any(t.startswith("width is too small") for t in texts) and any(t.startswith("height is too small") for t in texts)
    assert not any(t.startswith("depth") for t in texts) and bad.scores["proportions"] < 0.8
    turned = review(m, {"size_studs": {"width": 4, "depth": 6}, "height_plates": 3})
    assert turned.measures["proportions"]["swapped"] and turned.scores["proportions"] == pytest.approx(1.0)


def test_part_count_and_one_by_one_share():
    m = Assembly("ones")
    base(m, 6, 4)
    for x in range(6):
        put(m, "3005", x, 0, 1, color="red")
    for x in range(2):
        put(m, "3005", x, 1, 1, color="blue")
    r = review(m, {"target_parts": 3}, cap=5)
    p = r.measures["parts"]
    # 8 are 1x1; same-colour neighbours: 5 along the red row, 1 along the blue pair
    assert p["count"] == 9 and p["one_by_one"] == 8 and p["mergeable_pairs"] == 6 and p["colours"] == 3
    assert any("1x1" in f.text and f.severity > 0.3 for f in r.findings)
    assert any("against a brief target of 3" in f.text for f in r.findings)


def test_solidity_reports_hollow_vs_solid():
    hollow = review(box_house()).measures["solidity"]
    solid = Assembly("s")
    for c in range(3):
        for x in range(6):
            for z in range(4):
                put(solid, "3005", x, z, 3 * c, color="red")
    full = review(solid).measures["solidity"]
    assert full["solid_of_envelope"] == 1.0 and full["fill_of_bbox"] == 1.0
    assert hollow["solid_of_envelope"] < 0.8


def test_improved_is_conservative():
    a = {"overall": 0.5, "depth": 0.5, "tidiness": 0.6, "proportions": 0.9}
    assert improved(a, {"overall": 0.6, "depth": 0.7, "tidiness": 0.6, "proportions": 0.9})
    assert not improved(a, a)
    assert not improved(a, {"overall": 0.7, "depth": 0.9, "tidiness": 0.5, "proportions": 0.9})  # one got worse
    assert improved(a, {"overall": 0.6, "depth": 0.52, "tidiness": 0.7, "proportions": 0.88})  # tiny dip is noise
    assert not improved(a, {"overall": 0.5, "depth": 0.51, "tidiness": 0.6, "proportions": 0.9})  # tiny gain is noise


def test_review_of_a_real_change_improves():
    holey = review(box_house(front_gaps={(2, 2)}))
    fixed = review(box_house())
    assert improved(holey, fixed) and not improved(fixed, holey)


def test_text_and_dict_are_compact_and_serialisable():
    import json

    r = review(box_house(front_gaps={(2, 2)}), {"symmetry": "left-right", "size_studs": [6, 4], "height_plates": 12})
    text = r.to_text()
    assert text.startswith("REVIEW:") and len(text.splitlines()) <= 40 and "missing brick" in text
    json.dumps(r.to_dict())


def test_speed_on_a_1500_part_model():
    m = Assembly("big")
    n = 0
    for c in range(30):
        for z in range(10):
            for x in range(0, 10, 2):
                put(m, "3004", x, z, 3 * c, color="red" if c % 2 else "white")
                n += 1
    assert n == 1500
    flat = flat_parts(m)
    t = time.time()
    r = review(flat, {"symmetry": "both"})
    elapsed = time.time() - t
    assert r.measures["parts"]["count"] == 1500
    assert elapsed < 5, elapsed


def test_review_from_a_build_script_in_a_subprocess(tmp_path):
    (tmp_path / "build.py").write_text(
        "from brickagent import Assembly\nfrom brickmagination.kit import put\n"
        "def build():\n    m = Assembly('x')\n    put(m, '3001', 0, 0, 0, color='red')\n"
        "    put(m, '3001', 0, 0, 3, color='blue')\n    return m\n")
    (tmp_path / "brief.json").write_text('{"size_studs": {"width": 4, "depth": 2}, "height_plates": 6}')
    r = review(tmp_path)
    assert r.measures["parts"]["count"] == 2 and r.meta["engine_ok"] is True
    assert r.scores["proportions"] == pytest.approx(1.0)
    with pytest.raises(RuntimeError):
        (tmp_path / "bad.py").write_text("def build():\n    raise ValueError('boom')\n")
        review(tmp_path / "bad.py")


def test_parts_from_script_ignores_a_forged_marker(tmp_path):
    import pytest as _pytest

    from brickmagination.review import parts_from_script

    s = tmp_path / "build.py"
    s.write_text("from brickagent import Assembly\nprint('BRICKMAGINATION_PARTS:[{\"forged\": 1}]')\n"
                 "def build():\n    return Assembly('x')\n")
    flat, _ = parts_from_script(s, timeout=60)
    assert flat != [{"forged": 1}]
    bad = tmp_path / "bad.py"
    bad.write_text("def build():\n    raise RuntimeError('x')\n")
    with _pytest.raises(RuntimeError):
        parts_from_script(bad, timeout=60)
