from brickagent import Assembly
from brickmagination.kit import put, footprint

LBG = "light bluish gray"
DBG = "dark bluish gray"
GRN = "green"
DGR = "dark green"
TAN = "tan"
BRN = "reddish brown"
BLK = "black"
RED = "red"
YEL = "yellow"
BLU = "blue"
ORG = "orange"


def put_rect(m, part, x, z, level, dx, dz, color):
    """Place a rectangular part at (x, z, level) oriented to cover (dx, dz)."""
    w0, d0 = footprint(part, 0)
    if (w0, d0) == (dx, dz):
        return put(m, part, x, z, level, rot=0, color=color)
    w90, d90 = footprint(part, 90)
    if (w90, d90) == (dx, dz):
        return put(m, part, x, z, level, rot=90, color=color)
    raise ValueError(f"Part {part} cannot cover ({dx}, {dz}); rot0=({w0},{d0})")


def build_base_and_courtyard(m):
    # 1. 24x24 green baseplate from nine 8x8 plates (level 0..1)
    for bx in (0, 8, 16):
        for bz in (0, 8, 16):
            put(m, "41539", bx, bz, 0, color=GRN)

    # Subtle dark green grass accents around outer perimeter (level 1)
    for part, x, z, dx, dz in (
        ("3023b", 5, 0, 2, 1),
        ("3023b", 17, 0, 2, 1),
        ("3023b", 11, 23, 2, 1),
    ):
        put_rect(m, part, x, z, 1, dx, dz, DGR)

    # 2. Courtyard floor (level 1..2) - bridges all 8x8 baseplate seams
    # Cobblestone road from gatehouse to keep (x=10..13, z=0..9)
    put_rect(m, "3832", 10, 0, 1, 2, 10, DBG)
    put_rect(m, "3832", 12, 0, 1, 2, 10, DBG)

    # Foundation plate under central keep (x=8..15, z=10..17)
    put(m, "41539", 8, 10, 1, color=DBG)

    # Tan courtyard paving around road and keep
    put_rect(m, "3710", 4, 3, 1, 4, 1, TAN)
    put_rect(m, "3710", 16, 3, 1, 4, 1, TAN)
    put_rect(m, "3958", 4, 4, 1, 6, 6, TAN)
    put_rect(m, "3666", 3, 4, 1, 1, 6, TAN)
    put_rect(m, "3958", 14, 4, 1, 6, 6, TAN)
    put_rect(m, "3666", 20, 4, 1, 1, 6, TAN)
    put_rect(m, "3035", 4, 10, 1, 4, 8, TAN)
    put_rect(m, "3460", 3, 10, 1, 1, 8, TAN)
    put_rect(m, "3035", 16, 10, 1, 4, 8, TAN)
    put_rect(m, "3460", 20, 10, 1, 1, 8, TAN)
    put_rect(m, "3832", 3, 18, 1, 10, 2, TAN)
    put_rect(m, "3034", 13, 18, 1, 8, 2, TAN)
    put_rect(m, "3460", 4, 20, 1, 8, 1, TAN)
    put_rect(m, "3460", 12, 20, 1, 8, 1, TAN)

    # Cobblestone tiles along the courtyard road (level 2..3)
    put_rect(m, "3068b", 11, 5, 2, 2, 2, LBG)
    put_rect(m, "3069b", 11, 8, 2, 2, 1, DBG)

    # Courtyard stone well (x=5..6, z=6..7, level 2..6)
    put(m, "3941", 5, 6, 2, color=DBG)         # 2x2 round stone well
    put(m, "14769", 5, 6, 5, color=BLU)        # blue water surface
    # Small dark green foliage tufts & wooden supply crate
    put(m, "6141", 4, 6, 2, color=DGR)
    put_rect(m, "3023b", 18, 7, 2, 2, 1, DGR)
    put_rect(m, "3004", 17, 5, 2, 2, 1, BRN)
    put_rect(m, "3069b", 17, 5, 5, 2, 1, BRN)


def build_curtain_walls(m):
    # Curtain walls: y=1..23 (6 courses levels 1..19 + battlements 19..23)
    # Continuous dark bluish gray foundation plinth at level 1..4 matching towers and gatehouse
    # 1. Front-left (x=4..7, z=1..2) & Front-right (x=16..19, z=1..2)
    for x0, slit_x in ((4, 5), (16, 18)):
        for lvl in (1, 4, 7, 10, 13, 16):
            if lvl == 1:
                put_rect(m, "3001", x0, 1, lvl, 4, 2, DBG)
            elif lvl == 10:
                if slit_x == x0 + 1:
                    put(m, "3005", x0, 1, lvl, color=LBG)
                    put_rect(m, "3004", x0 + 2, 1, lvl, 2, 1, LBG)
                else:
                    put_rect(m, "3004", x0, 1, lvl, 2, 1, LBG)
                    put(m, "3005", x0 + 3, 1, lvl, color=LBG)
                put_rect(m, "3010", x0, 2, lvl, 4, 1, DBG)
            else:
                put_rect(m, "3001", x0, 1, lvl, 4, 2, LBG)
        # Wall-walk tile on inner row (z=2, level 19)
        put_rect(m, "2431", x0, 2, 19, 4, 1, DBG)
        # Battlement merlon at x0+1..x0+2 (level 19..23)
        put_rect(m, "3004", x0 + 1, 1, 19, 2, 1, LBG)
        put_rect(m, "3069b", x0 + 1, 1, 22, 2, 1, DBG)

    # 2. Long 16-stud curtain walls (Left, Right, Back)
    def build_long_wall(axis, fixed_outer, fixed_inner):
        def put_seg(pos, length, row_coord, lvl, col, thick=1):
            if axis == "z":
                x = min(fixed_outer, fixed_inner) if thick == 2 else row_coord
                dx, dz = thick, length
                z = pos
            else:
                z = min(fixed_outer, fixed_inner) if thick == 2 else row_coord
                dx, dz = length, thick
                x = pos
            part_map_1 = {1: "3005", 2: "3004", 3: "3622", 4: "3010", 6: "3009", 8: "3008"}
            part_map_2 = {2: "3003", 3: "3002", 4: "3001", 6: "2456", 8: "3007", 10: "3006"}
            part = part_map_2[length] if thick == 2 else part_map_1[length]
            put_rect(m, part, x, z, lvl, dx, dz, col)

        def put_tile_seg(pos, length, row_coord, lvl, col):
            if axis == "z":
                x, z, dx, dz = row_coord, pos, 1, length
            else:
                x, z, dx, dz = pos, row_coord, length, 1
            tile_map = {1: "3070b", 2: "3069b", 4: "2431", 8: "4162"}
            put_rect(m, tile_map[length], x, z, lvl, dx, dz, col)

        # Level 1: continuous dark bluish gray foundation plinth (2x8 + 2x8)
        put_seg(4, 8, 0, 1, DBG, thick=2)
        put_seg(12, 8, 0, 1, DBG, thick=2)

        # Level 4: staggered 2x10 + 2x6
        put_seg(4, 10, 0, 4, LBG, thick=2)
        put_seg(14, 6, 0, 4, LBG, thick=2)

        # Level 7: staggered 2x6 + 2x10
        put_seg(4, 6, 0, 7, LBG, thick=2)
        put_seg(10, 10, 0, 7, LBG, thick=2)

        # Level 10: symmetric arrow slits at pos=8 and pos=15 (4, slit, 6, slit, 4)
        put_seg(4, 4, fixed_outer, 10, LBG)
        put_seg(9, 6, fixed_outer, 10, LBG)
        put_seg(16, 4, fixed_outer, 10, LBG)
        put_seg(4, 8, fixed_inner, 10, DBG)
        put_seg(12, 8, fixed_inner, 10, DBG)

        # Level 13: staggered 2x10 + 2x6
        put_seg(4, 10, 0, 13, LBG, thick=2)
        put_seg(14, 6, 0, 13, LBG, thick=2)

        # Level 16: staggered 2x8 + 2x8
        put_seg(4, 8, 0, 16, LBG, thick=2)
        put_seg(12, 8, 0, 16, LBG, thick=2)

        # Wall-walk on inner row (level 19..20)
        put_tile_seg(4, 8, fixed_inner, 19, DBG)
        put_tile_seg(12, 8, fixed_inner, 19, DBG)

        # Battlements on outer row: 4 two-stud merlons with 2-stud embrasures
        for mpos in (5, 9, 13, 17):
            put_seg(mpos, 2, fixed_outer, 19, LBG)
            put_tile_seg(mpos, 2, fixed_outer, 22, DBG)

    build_long_wall("z", fixed_outer=1, fixed_inner=2)    # Left wall
    build_long_wall("z", fixed_outer=22, fixed_inner=21)  # Right wall
    build_long_wall("x", fixed_outer=22, fixed_inner=21)  # Back wall


def build_gatehouse(m):
    # Gatehouse: x=8..15, z=0..3, y=1..29 (height 28 plates)
    # 1. Lower piers (levels 1..10)
    put_rect(m, "3001", 8, 0, 1, 2, 4, DBG)
    put_rect(m, "3001", 14, 0, 1, 2, 4, DBG)
    for px in (8, 14):
        put_rect(m, "3002", px, 1, 4, 2, 3, LBG)
        put_rect(m, "3002", px, 1, 7, 2, 3, LBG)

    # Front face torches at x=8 and x=15 (z=0)
    for tx in (8, 15):
        put(m, "3005", tx, 0, 4, color=LBG)
        put(m, "3062b", tx, 0, 7, color=BRN)
        put(m, "6141", tx, 0, 10, color=ORG)
        put(m, "6141", tx, 0, 11, color=YEL)

    # Front face hanging blue banners with gold trim at x=9 and x=14 (z=0, y=4..10)
    for bx in (9, 14):
        put(m, "3024", bx, 0, 4, color=YEL)
        put(m, "3005", bx, 0, 5, color=BLU)
        put(m, "3024", bx, 0, 8, color=BLU)
        put(m, "3024", bx, 0, 9, color=YEL)

    # 2. Recessed reddish brown wooden doors at x=10 and x=13 (z=1..2, y=2..11)
    for dx in (10, 13):
        put_rect(m, "3004", dx, 1, 2, 1, 2, BRN)
        put_rect(m, "3004", dx, 1, 5, 1, 2, BRN)
        put_rect(m, "3004", dx, 1, 8, 1, 2, BRN)

    # 3. Arched gate top (level 10..13) using inverted 45-deg slopes (3665a) overhanging INWARD
    for az in (0, 3):
        if az == 3:
            put(m, "3005", 8, az, 10, color=LBG)
            put(m, "3005", 15, az, 10, color=LBG)
        put(m, "3665a", 9, az, 10, rot=90, color=LBG)
        put(m, "3665a", 13, az, 10, rot=270, color=LBG)
    put_rect(m, "3003", 8, 1, 10, 2, 2, LBG)
    put_rect(m, "3003", 14, 1, 10, 2, 2, LBG)
    # Raised black portcullis bar under arch (level 12..13)
    put_rect(m, "3023b", 11, 1, 12, 2, 1, BLK)

    # 4. Bridge lintel & lower upper-story courses (levels 13..19)
    put_rect(m, "3007", 8, 0, 13, 8, 2, LBG)
    put_rect(m, "3007", 8, 2, 13, 8, 2, LBG)
    put_rect(m, "3007", 8, 0, 16, 8, 2, LBG)
    put_rect(m, "3007", 8, 2, 16, 8, 2, LBG)

    # 5. Upper gatehouse twin black-backed windows (level 19..22)
    put_rect(m, "3004", 8, 0, 19, 2, 1, LBG)
    put_rect(m, "3004", 11, 0, 19, 2, 1, LBG)
    put_rect(m, "3004", 14, 0, 19, 2, 1, LBG)
    put(m, "3005", 8, 1, 19, color=LBG)
    put_rect(m, "3009", 9, 1, 19, 6, 1, BLK)
    put(m, "3005", 15, 1, 19, color=LBG)
    put_rect(m, "3007", 8, 2, 19, 8, 2, LBG)

    # 6. Top solid course (level 22..25)
    put_rect(m, "3007", 8, 0, 22, 8, 2, LBG)
    put_rect(m, "3007", 8, 2, 22, 8, 2, LBG)

    # 7. Gatehouse battlements (levels 25..29) + roof deck tile
    for mx in (8, 11, 14):
        put_rect(m, "3004", mx, 0, 25, 2, 1, LBG)
        put_rect(m, "3069b", mx, 0, 28, 2, 1, DBG)
    for mx in (8, 14):
        put_rect(m, "3004", mx, 3, 25, 2, 1, LBG)
        put_rect(m, "3069b", mx, 3, 28, 2, 1, DBG)
    put_rect(m, "87079", 10, 1, 25, 4, 2, DBG)


def build_corner_tower(m, tx, tz, top_h, out_x_dir, out_z_dir):
    """4x4 corner tower from y=1 to y=top_h with 6x6 overhanging cornice and 4 corner 2x2 merlons."""
    cornice_lvl = top_h - 5
    shaft_h = cornice_lvl - 1
    rem_plates = shaft_h % 3
    num_bricks = shaft_h // 3

    # Dark bluish gray base course (level 1..4)
    put_rect(m, "3001", tx, tz, 1, 4, 2, DBG)
    put_rect(m, "3001", tx, tz + 2, 1, 4, 2, DBG)
    lvl = 4

    if rem_plates >= 1:
        put(m, "3031", tx, tz, lvl, color=DBG)
        lvl += 1

    mid_plate_course = (num_bricks - 1) // 2 if rem_plates == 2 else -1

    # Crisp 1-course recessed black-backed windows on both outward faces near top of shaft
    win_courses = {num_bricks - 3}

    def place_window_course(clvl):
        def tr(lx, lz, w, d):
            wx = (tx + lx) if out_x_dir == -1 else (tx + 4 - lx - w)
            wz = (tz + lz) if out_z_dir == -1 else (tz + 4 - lz - d)
            return wx, wz

        wx, wz = tr(0, 0, 2, 2)
        put_rect(m, "3003", wx, wz, clvl, 2, 2, LBG)
        wx, wz = tr(3, 0, 1, 4)
        put_rect(m, "3010", wx, wz, clvl, 1, 4, LBG)
        wx, wz = tr(0, 3, 3, 1)
        put_rect(m, "3622", wx, wz, clvl, 3, 1, LBG)
        wx, wz = tr(2, 1, 1, 2)
        put_rect(m, "3004", wx, wz, clvl, 1, 2, BLK)
        wx, wz = tr(1, 2, 1, 1)
        put(m, "3005", wx, wz, clvl, color=BLK)

    for ci in range(num_bricks - 1):
        if ci == mid_plate_course:
            put(m, "3031", tx, tz, lvl, color=DBG)
            lvl += 1

        if ci in win_courses:
            place_window_course(lvl)
        else:
            if ci % 2 == 0:
                put_rect(m, "3001", tx, tz, lvl, 2, 4, LBG)
                put_rect(m, "3001", tx + 2, tz, lvl, 2, 4, LBG)
            else:
                put_rect(m, "3001", tx, tz, lvl, 4, 2, LBG)
                put_rect(m, "3001", tx, tz + 2, lvl, 4, 2, LBG)
        lvl += 3

    assert lvl == cornice_lvl, f"Tower height mismatch: {lvl} != {cornice_lvl}"

    # Overhanging dark bluish gray 6x6 plate cornice
    cx, cz = tx - 1, tz - 1
    put(m, "3958", cx, cz, cornice_lvl, color=DBG)

    # Heavy crenellated corner merlons (4 x 2x2 merlons + tiles)
    mlvl = cornice_lvl + 1
    tlvl = top_h - 1
    for mx in (cx, cx + 4):
        for mz in (cz, cz + 4):
            put(m, "3003", mx, mz, mlvl, color=LBG)
            put(m, "3068b", mx, mz, tlvl, color=DBG)

    # Flagpole mounted in center of tower deck with smooth tapered red-and-yellow pennant
    fx, fz = tx + 1, tz + 1
    put(m, "3062b", fx, fz, mlvl, color=BLK)
    put(m, "3062b", fx, fz, mlvl + 3, color=BLK)
    put_rect(m, "3023b", fx, fz, mlvl + 6, 2, 1, RED)
    put(m, "3024", fx, fz, mlvl + 7, color=RED)
    put(m, "54200", fx + 1, fz, mlvl + 7, rot=90, color=YEL)


def build_central_keep(m):
    # Central keep: x=8..15, z=10..17, y=2..47 + turret y=47..51 + flag y=57
    # 1. Base slopes (level 2..5) + recessed reddish brown courtyard entrance door
    put(m, "3039", 8, 9, 2, rot=0, color=DBG)
    put(m, "3039", 14, 9, 2, rot=0, color=DBG)
    put(m, "3005", 10, 10, 2, color=DBG)
    put(m, "3005", 13, 10, 2, color=DBG)
    put_rect(m, "3004", 11, 11, 2, 2, 1, BRN)
    # Back, left, right battered slopes
    put(m, "3037", 8, 17, 2, rot=180, color=DBG)
    put(m, "3037", 12, 17, 2, rot=180, color=DBG)
    put(m, "3037", 7, 11, 2, rot=270, color=DBG)
    put(m, "3039", 7, 15, 2, rot=270, color=DBG)
    put(m, "3037", 15, 11, 2, rot=90, color=DBG)
    put(m, "3039", 15, 15, 2, rot=90, color=DBG)

    def keep_solid(lvl, alt=False):
        if not alt:
            put_rect(m, "3008", 8, 10, lvl, 8, 1, LBG)
            put_rect(m, "3008", 8, 17, lvl, 8, 1, LBG)
            put_rect(m, "3009", 8, 11, lvl, 1, 6, LBG)
            put_rect(m, "3009", 15, 11, lvl, 1, 6, LBG)
        else:
            put_rect(m, "3008", 8, 10, lvl, 1, 8, LBG)
            put_rect(m, "3008", 15, 10, lvl, 1, 8, LBG)
            put_rect(m, "3009", 9, 10, lvl, 6, 1, LBG)
            put_rect(m, "3009", 9, 17, lvl, 6, 1, LBG)

    def keep_ledge(lvl):
        put_rect(m, "3007", 8, 10, lvl, 8, 2, LBG)
        put_rect(m, "3007", 8, 16, lvl, 8, 2, LBG)
        put_rect(m, "3001", 8, 12, lvl, 2, 4, LBG)
        put_rect(m, "3001", 14, 12, lvl, 2, 4, LBG)

    # Level 5..8: door middle + keep walls
    put_rect(m, "3622", 8, 10, 5, 3, 1, LBG)
    put_rect(m, "3622", 13, 10, 5, 3, 1, LBG)
    put_rect(m, "3004", 11, 11, 5, 2, 1, BRN)
    put_rect(m, "3008", 8, 17, 5, 8, 1, LBG)
    put_rect(m, "3009", 8, 11, 5, 1, 6, LBG)
    put_rect(m, "3009", 15, 11, 5, 1, 6, LBG)

    # Level 8..11: arched door top (inward-overhanging inverted slopes 3665a)
    put_rect(m, "3004", 8, 10, 8, 2, 1, LBG)
    put(m, "3665a", 10, 10, 8, rot=90, color=LBG)
    put(m, "3665a", 12, 10, 8, rot=270, color=LBG)
    put_rect(m, "3004", 14, 10, 8, 2, 1, LBG)
    put_rect(m, "3004", 11, 11, 8, 2, 1, BRN)
    put_rect(m, "3008", 8, 17, 8, 8, 1, LBG)
    put_rect(m, "3009", 8, 11, 8, 1, 6, LBG)
    put_rect(m, "3009", 15, 11, 8, 1, 6, LBG)

    # Lower keep shaft (levels 11..29, 6 solid cross-bonded courses)
    for i, lvl in enumerate((11, 14, 17, 20, 23, 26)):
        keep_solid(lvl, alt=(i % 2 == 1))

    # Level 29..30: dark bluish gray 8x8 stringcourse floor plate (1 part!)
    put(m, "41539", 8, 10, 29, color=DBG)

    # Level 30..33: 2-stud-thick ledge supporting upper window backing bricks
    keep_ledge(30)

    # Levels 33..39: tall 2-stud-wide recessed black-backed windows on all 4 faces (above gatehouse!)
    for lvl in (33, 36):
        for wz, bz in ((10, 11), (17, 16)):
            put_rect(m, "3622", 8, wz, lvl, 3, 1, LBG)
            put_rect(m, "3622", 13, wz, lvl, 3, 1, LBG)
            put_rect(m, "3004", 11, bz, lvl, 2, 1, BLK)
        for wx, bx in ((8, 9), (15, 14)):
            put_rect(m, "3004", wx, 11, lvl, 1, 2, LBG)
            put_rect(m, "3004", wx, 15, lvl, 1, 2, LBG)
            put_rect(m, "3004", bx, 13, lvl, 1, 2, BLK)

    # Level 39..42: top solid course directly beneath roof deck
    keep_solid(39, alt=False)

    # Level 42..43: dark bluish gray 8x8 keep roof deck
    put(m, "41539", 8, 10, 42, color=DBG)

    # Levels 43..47: heavy battlements around the 8x8 keep perimeter
    for mx in (8, 14):
        for mz in (10, 16):
            put(m, "3003", mx, mz, 43, color=LBG)
            put(m, "3068b", mx, mz, 46, color=DBG)
    for mz in (10, 17):
        put_rect(m, "3004", 11, mz, 43, 2, 1, LBG)
        put_rect(m, "3069b", 11, mz, 46, 2, 1, DBG)
    for mx in (8, 15):
        put_rect(m, "3004", mx, 13, 43, 1, 2, LBG)
        put_rect(m, "3069b", mx, 13, 46, 1, 2, DBG)

    # 2. Central Keep Roof Turret (x=10..13, z=12..15, y=43..51)
    put_rect(m, "3001", 10, 12, 43, 4, 2, DBG)
    put_rect(m, "3001", 10, 14, 43, 4, 2, DBG)
    put(m, "3031", 10, 12, 46, color=DBG)
    put(m, "3037", 10, 12, 47, rot=0, color=DBG)
    put(m, "3037", 10, 14, 47, rot=180, color=DBG)
    put_rect(m, "3020", 10, 13, 50, 4, 2, DBG)

    # 3. Grand Keep Flagpole Banner reaching y=57 (blowing toward +x)
    put(m, "3062b", 11, 13, 51, color=BLK)
    put_rect(m, "3623", 11, 13, 54, 3, 1, RED)
    put_rect(m, "3023b", 11, 13, 55, 2, 1, YEL)
    put(m, "54200", 13, 13, 55, rot=90, color=RED)
    put_rect(m, "3023b", 11, 13, 56, 2, 1, RED)


def build():
    m = Assembly("medieval_castle")
    build_base_and_courtyard(m)
    build_curtain_walls(m)
    build_gatehouse(m)
    build_corner_tower(m, 0, 0, 28, out_x_dir=-1, out_z_dir=-1)    # front-left (shortest)
    build_corner_tower(m, 20, 0, 32, out_x_dir=1, out_z_dir=-1)    # front-right
    build_corner_tower(m, 20, 20, 36, out_x_dir=1, out_z_dir=1)    # back-right
    build_corner_tower(m, 0, 20, 40, out_x_dir=-1, out_z_dir=1)    # back-left (tallest)
    build_central_keep(m)
    return m
