"""Hand-made sample models, built on the brickagent engine. Reused by later phases and tests."""

from brickagent import Assembly, move, spin

_TURN = spin((0, 1, 0), 90)  # parts are long along x; this makes them long along z


def _brick(model: Assembly, name: str, w: int, d: int, gx: int, gz: int, y: float, base: tuple[int, int], color: str):
    """Place a w-by-d (studs, along x and z) part with its corner at stud (gx, gz) of a base of `base` studs.

    `y` is the LDU height of the part origin (top of the body); the base is centred on the origin.
    """
    cx = -10 * base[0] + 20 * gx + 10 * w
    cz = -10 * base[1] + 20 * gz + 10 * d
    pose = move(cx, y, cz) if w >= d else move(cx, y, cz) @ _TURN
    return model.add(name, pose=pose, color=color)


def _tile(start: int, end: int, odd: bool) -> list[tuple[int, int]]:
    """Cut studs [start, end) into 1xN brick lengths; odd courses begin with a short piece so seams stagger."""
    out, pos = [], start
    sizes = (6, 4, 3, 2, 1)
    while pos < end:
        room = end - pos
        n = max(s for s in sizes if s <= room)
        if odd and pos == start and n > 2 and room > 2:
            n = 2
        out.append((pos, n))
        pos += n
    return out


def house() -> Assembly:
    """A small cottage: green base, four courses of white walls with a door and a window, a red roof, a chimney.

    The course above the door and window is a lintel that bridges the gap. About 36 parts, 5 colours.
    """
    model = Assembly("house")
    base = (16, 6)
    model.add("plate 6x16", pose=move(0, 0, 0), color="green")

    x0, x1 = 2, 14  # wall footprint 12 studs in x ...
    z0, z1 = 1, 5  # ... and 4 in z, leaving a yard front and back
    door = (7, 9)
    window = (4, 6)
    for course in range(4):
        y = -24 * (course + 1)
        colour = "reddish brown" if course == 3 else "white"
        odd = course % 2 == 1
        for z, gap in ((z0, door), (z1 - 1, window)):
            segments = [(x0, x1)]
            if course in (0, 1, 2) and (z == z0 or course in (1, 2)):
                segments = [(x0, gap[0]), (gap[1], x1)]
            for a, b in segments:
                for pos, n in _tile(a, b, odd):
                    _brick(model, f"brick 1x{n}", n, 1, pos, z, y, base, colour)
        for gx in (x0, x1 - 1):  # short side walls between the long walls
            _brick(model, "brick 1x2", 1, 2, gx, z0 + 1, y, base, colour)

    top = -96
    _brick(model, "plate 4x12", 12, 4, x0, z0, top - 8, base, "red")
    _brick(model, "plate 2x8", 8, 2, x0 + 1, z0 + 1, top - 16, base, "red")
    _brick(model, "brick 2x2", 2, 2, x1 - 2, z0 + 1, top - 8 - 24, base, "dark bluish gray")
    _brick(model, "brick 2x2", 2, 2, x1 - 2, z0 + 1, top - 8 - 48, base, "dark bluish gray")
    return model


def bridge() -> Assembly:
    """Two pillars joined by a beam, with a plate on the beam: exercises bridging and an overhang."""
    model = Assembly("bridge")
    base = (4, 10)
    model.add("plate 4x10", pose=_TURN, color="dark bluish gray")
    for gz in (0, 8):
        for course in range(2):
            _brick(model, "brick 2x2", 2, 2, 1, gz, -24 * (course + 1), base, "tan")
    _brick(model, "brick 2x10", 2, 10, 1, 0, -72, base, "red")  # z-long beam bridging both pillars
    _brick(model, "plate 2x6", 2, 6, 1, 4, -80, base, "blue")  # on the beam, overhanging nothing below
    return model
