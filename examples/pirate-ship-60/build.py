from brickagent import Assembly
from brickmagination.kit import put, footprint


def put_rect(m, part, x, z, level, w, d, color):
    """Place a symmetric rectangular brick/plate/tile sized (w, d) at (x, z, level)."""
    fw, fd = footprint(part, 0)
    if (fw, fd) == (w, d):
        return put(m, part, x, z, level, rot=0, color=color)
    fw90, fd90 = footprint(part, 90)
    if (fw90, fd90) == (w, d):
        return put(m, part, x, z, level, rot=90, color=color)
    raise ValueError(f"Part {part} cannot match footprint ({w}, {d}): got ({fw},{fd}) and ({fw90},{fd90})")


def build():
    m = Assembly("pirate_ship")

    # 1. Keel base (level 0..1): x=1..4, z=4..11
    put_rect(m, "3035", 1, 4, 0, 4, 8, color="black")

    # 2. Lower hull (level 1..4): flared inverted slopes around keel perimeter
    # Left & right flared sides (x=0..1 and x=4..5, z=5..10)
    for z in (5, 7, 9):
        put(m, "3660b", 0, z, 1, rot=270, color="black")
        put(m, "3660b", 4, z, 1, rot=90, color="black")

    # Bow raked stem (x=2..3, z=2..4) and bow cheeks (x=1, x=4, z=3..4)
    put(m, "3747b", 2, 2, 1, rot=0, color="black")
    put(m, "3665a", 1, 3, 1, rot=0, color="black")
    put(m, "3665a", 4, 3, 1, rot=0, color="black")

    # Stern overhang (x=1..2 and x=3..4, z=11..12)
    put(m, "3660b", 1, 11, 1, rot=180, color="black")
    put(m, "3660b", 3, 11, 1, rot=180, color="black")

    # 3. Main deck (level 4..5): tan planking & waterline band
    put_rect(m, "3036", 0, 5, 4, 6, 8, color="tan")
    put_rect(m, "3020", 1, 3, 4, 4, 2, color="tan")
    put_rect(m, "3023b", 2, 2, 4, 2, 1, color="tan")

    # 4. Waist cargo hatch (level 5..7)
    put_rect(m, "3022", 2, 6, 5, 2, 2, color="dark bluish gray")
    put_rect(m, "3068b", 2, 6, 6, 2, 2, color="reddish brown")

    # 5. Waist gunwales (level 5..9): x=0 and x=5, z=5..9 with alternating gunports
    for x in (0, 5):
        put(m, "3005", x, 5, 5, color="reddish brown")
        put(m, "3005", x, 6, 5, color="black")
        put(m, "3005", x, 7, 5, color="reddish brown")
        put(m, "3005", x, 8, 5, color="black")
        put(m, "3005", x, 9, 5, color="reddish brown")
        put_rect(m, "2431", x, 5, 8, 1, 4, color="black")
        put(m, "3070b", x, 9, 8, color="black")

    # 6. Bow and bowsprit (level 5..11): z=0..4
    put(m, "3660b", 2, 1, 5, rot=0, color="reddish brown")
    put_rect(m, "3003", 2, 3, 5, 2, 2, color="reddish brown")
    put(m, "3040b", 1, 3, 5, rot=0, color="reddish brown")
    put(m, "3040b", 4, 3, 5, rot=0, color="reddish brown")
    put_rect(m, "3020", 2, 0, 8, 2, 4, color="reddish brown")
    put_rect(m, "26603", 2, 1, 9, 2, 3, color="reddish brown")
    put_rect(m, "2431", 1, 4, 8, 4, 1, color="black")
    put(m, "85984", 2, 0, 9, rot=0, color="yellow")

    # 7. Stern cabin (level 5..11): z=10..13, two bricks tall
    # Lower course (level 5..8)
    put_rect(m, "3010", 0, 10, 5, 1, 4, color="reddish brown")
    put_rect(m, "3010", 5, 10, 5, 1, 4, color="reddish brown")
    put(m, "3005", 1, 10, 5, color="reddish brown")
    put_rect(m, "3004", 2, 10, 5, 2, 1, color="black")  # cabin door
    put(m, "3005", 4, 10, 5, color="reddish brown")
    put_rect(m, "3001", 1, 12, 5, 4, 2, color="reddish brown")

    # Upper course (level 8..11)
    put_rect(m, "3010", 0, 10, 8, 1, 4, color="reddish brown")
    put_rect(m, "3010", 5, 10, 8, 1, 4, color="reddish brown")
    put_rect(m, "3010", 1, 10, 8, 4, 1, color="reddish brown")
    put(m, "3005", 1, 13, 8, color="yellow")  # left stern window
    put_rect(m, "3004", 2, 13, 8, 2, 1, color="reddish brown")
    put(m, "3005", 4, 13, 8, color="yellow")  # right stern window

    # 8. Quarterdeck (level 11..12)
    put_rect(m, "3032", 0, 10, 11, 6, 4, color="tan")

    # 9. Stern taffrail and lanterns (level 12..16)
    put(m, "4286", 0, 10, 12, rot=0, color="black")
    put(m, "4286", 5, 10, 12, rot=0, color="black")
    put_rect(m, "3710", 1, 13, 12, 4, 1, color="yellow")
    put_rect(m, "2431", 1, 13, 13, 4, 1, color="black")
    put(m, "3062b", 0, 13, 12, color="yellow")
    put(m, "6141", 0, 13, 15, color="black")
    put(m, "3062b", 5, 13, 12, color="yellow")
    put(m, "6141", 5, 13, 15, color="black")

    return m
