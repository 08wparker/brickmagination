from brickagent import Assembly
from brickmagination.kit import put, footprint


def put_wh(m, part, x, z, level, w, d, color):
    """Place a rectangular part covering w along x and d along z."""
    fw, fd = footprint(part, 0)
    if (fw, fd) == (w, d):
        rot = 0
    elif (fd, fw) == (w, d):
        rot = 90
    else:
        raise ValueError(f"Part {part} footprint {(fw, fd)} cannot match {(w, d)}")
    return put(m, part, x, z, level, rot=rot, color=color)


def build_tower(m, x0, z0, front_slit=True, slit_x_offset=1):
    """Build a 4x4 corner tower (levels 1..23, height 22 plates).
    front_slit=True places arrow slit on -z face (z0); False places on +z face (z0+3).
    """
    # Course 1 (level 1..4): Dark bluish gray foundation plinth
    put_wh(m, "3001", x0, z0, 1, 4, 2, "dark bluish gray")
    put_wh(m, "3001", x0, z0 + 2, 1, 4, 2, "dark bluish gray")

    # Course 2 (level 4..7): LBG rotated 90 to stagger seams
    put_wh(m, "3001", x0, z0, 4, 2, 4, "light bluish gray")
    put_wh(m, "3001", x0 + 2, z0, 4, 2, 4, "light bluish gray")

    # Course 3 (level 7..10): LBG
    put_wh(m, "3001", x0, z0, 7, 4, 2, "light bluish gray")
    put_wh(m, "3001", x0, z0 + 2, 7, 4, 2, "light bluish gray")

    # Course 4 (level 10..13): LBG with black 1x1 arrow slit on outer front/back face
    slit_z = z0 if front_slit else z0 + 3
    back_z = z0 + 1 if front_slit else z0

    if slit_x_offset == 2:
        put_wh(m, "3001", x0, z0, 10, 2, 4, "light bluish gray")
        put_wh(m, "3622", x0 + 2, back_z, 10, 1, 3, "light bluish gray")
        put(m, "3005", x0 + 2, slit_z, 10, color="black")
        put_wh(m, "3010", x0 + 3, z0, 10, 1, 4, "light bluish gray")
    else:
        put_wh(m, "3010", x0, z0, 10, 1, 4, "light bluish gray")
        put_wh(m, "3622", x0 + 1, back_z, 10, 1, 3, "light bluish gray")
        put(m, "3005", x0 + 1, slit_z, 10, color="black")
        put_wh(m, "3001", x0 + 2, z0, 10, 2, 4, "light bluish gray")

    # Course 5 (level 13..16): LBG
    put_wh(m, "3001", x0, z0, 13, 4, 2, "light bluish gray")
    put_wh(m, "3001", x0, z0 + 2, 13, 4, 2, "light bluish gray")

    # Course 6 (level 16..19): LBG
    put_wh(m, "3001", x0, z0, 16, 2, 4, "light bluish gray")
    put_wh(m, "3001", x0 + 2, z0, 16, 2, 4, "light bluish gray")

    # Parapet deck plate (level 19..20): DBG 4x4 plate
    put(m, "3031", x0, z0, 19, color="dark bluish gray")

    # Four corner merlons (level 20..23): LBG 1x1 bricks
    for dx in (0, 3):
        for dz in (0, 3):
            put(m, "3005", x0 + dx, z0 + dz, 20, color="light bluish gray")


def build():
    m = Assembly("medieval_castle")

    # 1. Grass Base (18x16, level 0..1) from six 6x8 green plates
    for gx in (0, 6, 12):
        for gz in (0, 8):
            put_wh(m, "3036", gx, gz, 0, 6, 8, "green")

    # 2. Courtyard Floor (8x8 tan plate at x=5..12, z=4..11, level 1..2)
    put(m, "41539", 5, 4, 1, color="tan")

    # Gate Road (4x4 tan plate at x=7..10, z=0..3, level 1..2)
    put(m, "3031", 7, 0, 1, color="tan")

    # Courtyard Flagstones (level 2..3): dark bluish gray 2x2 tiles surrounding central well
    for fx, fz in ((6, 5), (10, 5), (6, 9), (10, 9)):
        put(m, "3068b", fx, fz, 2, color="dark bluish gray")

    # 3. Four Corner Towers (4x4, levels 1..23)
    # Front faces -z (z=0), Back faces +z (z=15)
    build_tower(m, 0, 0, front_slit=True, slit_x_offset=1)    # Front-Left
    build_tower(m, 14, 0, front_slit=True, slit_x_offset=2)   # Front-Right
    build_tower(m, 0, 12, front_slit=False, slit_x_offset=1)  # Back-Left
    build_tower(m, 14, 12, front_slit=False, slit_x_offset=2) # Back-Right

    # 4. Left & Right Curtain Walls (2x8, x=1..2 and x=15..16, z=4..11, levels 1..17)
    for wx, merlon_x in ((1, 1), (15, 16)):
        put_wh(m, "3007", wx, 4, 1, 2, 8, "dark bluish gray")
        for lvl in (4, 7, 10):
            put_wh(m, "3007", wx, 4, lvl, 2, 8, "light bluish gray")
        put_wh(m, "3034", wx, 4, 13, 2, 8, "dark bluish gray")
        for mz in (4, 7, 10):
            put_wh(m, "3004", merlon_x, mz, 14, 1, 2, "light bluish gray")

    # 5. Back Curtain Wall (10x2, x=4..13, z=13..14, levels 1..17)
    put_wh(m, "3006", 4, 13, 1, 10, 2, "dark bluish gray")
    for lvl in (4, 7, 10):
        put_wh(m, "3006", 4, 13, lvl, 10, 2, "light bluish gray")
    put_wh(m, "3832", 4, 13, 13, 10, 2, "dark bluish gray")
    for mx in (5, 8, 11):
        put_wh(m, "3004", mx, 14, 14, 2, 1, "light bluish gray")

    # 6. Front Wall Links (1x2 recessed at x=4 and x=13, z=1..2, levels 1..17)
    for lx in (4, 13):
        put_wh(m, "3004", lx, 1, 1, 1, 2, "dark bluish gray")
        for lvl in (4, 7, 10):
            put_wh(m, "3004", lx, 1, lvl, 1, 2, "light bluish gray")
        put_wh(m, "3023b", lx, 1, 13, 1, 2, "dark bluish gray")
        put(m, "3005", lx, 1, 14, color="light bluish gray")

    # 7. Gatehouse (8x4, x=5..12, z=0..3, levels 1..26)
    # Course 1 (level 1..4): DBG piers
    put_wh(m, "3001", 5, 0, 1, 2, 4, "dark bluish gray")
    put_wh(m, "3001", 11, 0, 1, 2, 4, "dark bluish gray")

    # Course 2 (level 4..7): LBG piers
    put_wh(m, "3001", 5, 0, 4, 2, 4, "light bluish gray")
    put_wh(m, "3001", 11, 0, 4, 2, 4, "light bluish gray")

    # Course 3 (level 7..10): Corbelled arch with four 2x2 inverted 45 slopes (3660b)
    put_wh(m, "3010", 5, 0, 7, 1, 4, "light bluish gray")
    put_wh(m, "3010", 12, 0, 7, 1, 4, "light bluish gray")
    # Left corbels at x=6..7 (base at x=6, overhanging toward +x)
    put(m, "3660b", 6, 0, 7, rot=90, color="light bluish gray")
    put(m, "3660b", 6, 2, 7, rot=90, color="light bluish gray")
    # Right corbels at x=10..11 (base at x=11, overhanging toward -x)
    put(m, "3660b", 10, 0, 7, rot=270, color="light bluish gray")
    put(m, "3660b", 10, 2, 7, rot=270, color="light bluish gray")
    # Reddish brown 1x2 plate portcullis accent under lintel at front of arch (z=0)
    put_wh(m, "3023b", 8, 0, 9, 2, 1, "reddish brown")

    # Course 4 (level 10..13): Lintel spanning full 8 studs
    put_wh(m, "3007", 5, 0, 10, 8, 2, "light bluish gray")
    put_wh(m, "3007", 5, 2, 10, 8, 2, "light bluish gray")

    # Course 5 (level 13..16): Twin black arrow slits + red royal crest base on front (z=0)
    put_wh(m, "3007", 5, 2, 13, 8, 2, "light bluish gray")
    put_wh(m, "3008", 5, 1, 13, 8, 1, "light bluish gray")
    put(m, "3005", 5, 0, 13, color="light bluish gray")
    put(m, "3005", 6, 0, 13, color="black")
    put(m, "3005", 7, 0, 13, color="light bluish gray")
    put_wh(m, "3004", 8, 0, 13, 2, 1, "red")
    put(m, "3005", 10, 0, 13, color="light bluish gray")
    put(m, "3005", 11, 0, 13, color="black")
    put(m, "3005", 12, 0, 13, color="light bluish gray")

    # Course 6 (level 16..19): Yellow royal crest crown + solid flanking stonework
    put_wh(m, "3007", 5, 2, 16, 8, 2, "light bluish gray")
    put_wh(m, "3002", 5, 0, 16, 3, 2, "light bluish gray")
    put_wh(m, "3004", 8, 1, 16, 2, 1, "light bluish gray")
    put_wh(m, "3004", 8, 0, 16, 2, 1, "yellow")
    put_wh(m, "3002", 10, 0, 16, 3, 2, "light bluish gray")

    # Course 7 (level 19..22): Solid tie course above windows/crest
    put_wh(m, "3007", 5, 0, 19, 8, 2, "light bluish gray")
    put_wh(m, "3007", 5, 2, 19, 8, 2, "light bluish gray")

    # Gatehouse Roof Parapet Plate (level 22..23): DBG 4x8 plate
    put_wh(m, "3035", 5, 0, 22, 8, 4, "dark bluish gray")

    # Gatehouse Merlons (level 23..26): 1x2 bricks along front (z=0) and back (z=3) edges
    for mx in (5, 8, 11):
        put_wh(m, "3004", mx, 0, 23, 2, 1, "light bluish gray")
    for mx in (5, 11):
        put_wh(m, "3004", mx, 3, 23, 2, 1, "light bluish gray")

    # 8. Gatehouse Flagpole (x=8..9, z=2, levels 23..30)
    put(m, "3062b", 8, 2, 23, color="black")
    put(m, "3062b", 8, 2, 26, color="black")
    put_wh(m, "3023b", 8, 2, 29, 2, 1, "red")

    # 9. Courtyard Well (centered at x=8..9, z=7..8, levels 2..6)
    put(m, "3941", 8, 7, 2, color="dark bluish gray")
    put(m, "14769", 8, 7, 5, color="blue")

    # 10. Courtyard Props along inner back wall (z=12, levels 1..4)
    # Symmetrical reddish brown barrels and smooth tiled wooden steps/benches
    put(m, "3062b", 5, 12, 1, color="reddish brown")
    put_wh(m, "3023b", 6, 12, 1, 2, 1, "reddish brown")
    put_wh(m, "3069b", 6, 12, 2, 2, 1, "reddish brown")
    put_wh(m, "3023b", 10, 12, 1, 2, 1, "reddish brown")
    put_wh(m, "3069b", 10, 12, 2, 2, 1, "reddish brown")
    put(m, "3062b", 12, 12, 1, color="reddish brown")

    return m
