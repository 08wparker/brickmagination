from brickagent import Assembly
from brickmagination.kit import put, footprint

SECTIONS = []
def section(f):
    SECTIONS.append(f)
    return f

W_TOTAL = 22  # X in 0..21, center between x=10 and x=11

# Greedy rectangle tiling helpers (plates, tiles, bricks)
PLATE_SIZES = [
    (8, 8, "41539", 0),
    (8, 6, "3036", 0), (6, 8, "3036", 90),
    (6, 6, "3958", 0),
    (8, 4, "3035", 0), (4, 8, "3035", 90),
    (6, 4, "3032", 0), (4, 6, "3032", 90),
    (4, 4, "3031", 0),
    (10, 2, "3832", 0), (2, 10, "3832", 90),
    (8, 2, "3034", 0), (2, 8, "3034", 90),
    (6, 2, "3795", 0), (2, 6, "3795", 90),
    (4, 2, "3020", 0), (2, 4, "3020", 90),
    (3, 2, "3021", 0), (2, 3, "3021", 90),
    (2, 2, "3022", 0),
    (10, 1, "4477", 0), (1, 10, "4477", 90),
    (8, 1, "3460", 0), (1, 8, "3460", 90),
    (6, 1, "3666", 0), (1, 6, "3666", 90),
    (4, 1, "3710", 0), (1, 4, "3710", 90),
    (3, 1, "3623", 0), (1, 3, "3623", 90),
    (2, 1, "3023b", 0), (1, 2, "3023b", 90),
    (1, 1, "3024", 0),
]

TILE_SIZES = [
    (4, 4, "1751", 0),
    (4, 2, "87079", 0), (2, 4, "87079", 90),
    (3, 2, "26603", 0), (2, 3, "26603", 90),
    (2, 2, "3068b", 0),
    (8, 1, "4162", 0), (1, 8, "4162", 90),
    (6, 1, "6636", 0), (1, 6, "6636", 90),
    (4, 1, "2431", 0), (1, 4, "2431", 90),
    (3, 1, "63864", 0), (1, 3, "63864", 90),
    (2, 1, "3069b", 0), (1, 2, "3069b", 90),
    (1, 1, "3070b", 0),
]

BRICK_1W = [(12, "6112"), (10, "6111"), (8, "3008"), (6, "3009"), (4, "3010"), (3, "3622"), (2, "3004"), (1, "3005")]
BRICK_2W = [(10, "3006"), (8, "3007"), (6, "2456"), (4, "3001"), (3, "3002"), (2, "3003")]
PLATE_1W = [(10, "4477"), (8, "3460"), (6, "3666"), (4, "3710"), (3, "3623"), (2, "3023b"), (1, "3024")]
PLATE_2W = [(10, "3832"), (8, "3034"), (6, "3795"), (4, "3020"), (3, "3021"), (2, "3022")]
TILE_1W = [(8, "4162"), (6, "6636"), (4, "2431"), (3, "63864"), (2, "3069b"), (1, "3070b")]


def _check_rot(part, w, d, rot):
    fw, fd = footprint(part, rot)
    if (fw, fd) == (w, d):
        return rot
    if (fd, fw) == (w, d):
        return (rot + 90) % 360
    raise ValueError(f"Part {part} rot {rot} gives {(fw, fd)}, wanted {(w, d)}")


def run_x(m, parts_table, x0, length, z, lvl, color, width=1):
    """Place a 1-wide or 2-wide strip along X from x0 of given length."""
    x = x0
    rem = length
    while rem > 0:
        for L, pid in parts_table:
            if L <= rem:
                rot = _check_rot(pid, L, width, 0)
                put(m, pid, x, z, lvl, rot=rot, color=color)
                x += L
                rem -= L
                break


def run_z(m, parts_table, x, z0, length, lvl, color, width=1):
    """Place a 1-wide or 2-wide strip along Z from z0 of given length."""
    z = z0
    rem = length
    while rem > 0:
        for L, pid in parts_table:
            if L <= rem:
                rot = _check_rot(pid, width, L, 90)
                put(m, pid, x, z, lvl, rot=rot, color=color)
                z += L
                rem -= L
                break


def fill_plates(m, x0, z0, w, d, lvl, color):
    """Tile rectangle [x0..x0+w-1] x [z0..z0+d-1] with big plates."""
    grid = [[False] * w for _ in range(d)]
    for rz in range(d):
        for rx in range(w):
            if grid[rz][rx]:
                continue
            for pw, pd, pid, rot in PLATE_SIZES:
                if rx + pw <= w and rz + pd <= d:
                    ok = True
                    for dz in range(pd):
                        for dx in range(pw):
                            if grid[rz + dz][rx + dx]:
                                ok = False
                                break
                        if not ok:
                            break
                    if ok:
                        r = _check_rot(pid, pw, pd, rot)
                        put(m, pid, x0 + rx, z0 + rz, lvl, rot=r, color=color)
                        for dz in range(pd):
                            for dx in range(pw):
                                grid[rz + dz][rx + dx] = True
                        break


def sym_x(x, w):
    return W_TOTAL - x - w


def put_sym(m, part, x, z, lvl, rot, color, mirror_rot=None):
    """Place part on port side (x) and its mirror on starboard side."""
    fw, fd = footprint(part, rot)
    put(m, part, x, z, lvl, rot=rot, color=color)
    mx = sym_x(x, fw)
    if mirror_rot is None:
        # Mirror across X swaps 90 <-> 270, keeps 0 and 180
        mirror_rot = {0: 0, 180: 180, 90: 270, 270: 90}[rot]
    put(m, part, mx, z, lvl, rot=mirror_rot, color=color)


def hull_half_w_at(z, tier):
    """
    Returns half-width (in studs from center x=10.5) at given z and hull tier:
      tier 0 (lvl 0..2): keel, half_w = 1
      tier 1 (lvl 3..6): lower bilge, max half_w = 3 (width 6)
      tier 2 (lvl 7..10): mid bilge, max half_w = 5 (width 10)
      tier 3 (lvl 11..14): upper bilge, max half_w = 7 (width 14)
      tier 4 (lvl 15..22): gun deck hull, max half_w = 8 (width 16)
    """
    if tier == 0:
        return 1 if 14 <= z <= 51 else 0
    if tier == 1:
        if z < 12 or z > 51:
            return 0
        if z < 14:
            return 1
        if z < 16 or z >= 50:
            return 2
        return 3
    if tier == 2:
        if z < 10 or z > 51:
            return 0
        if z < 12:
            return 1
        if z < 14:
            return 2
        if z < 16 or z >= 50:
            return 3
        if z < 18 or z >= 48:
            return 4
        return 5
    if tier == 3:
        if z < 8 or z > 53:
            return 0
        if z < 10:
            return 1
        if z < 12:
            return 2
        if z < 14:
            return 3
        if z < 16 or z >= 52:
            return 4
        if z < 18 or z >= 50:
            return 5
        if z < 20 or z >= 46:
            return 6
        return 7
    if tier == 4:
        if z < 6 or z > 53:
            return 0
        if z < 8:
            return 1
        if z < 10:
            return 2
        if z < 12:
            return 3
        if z < 14:
            return 4
        if z < 16:
            return 5
        if z < 18 or z >= 48:
            return 6
        if z < 20 or z >= 44:
            return 7
        return 8
    return 0


@section
def lower_hull(m):
    """Keel (lvl 0..2) and tapered lower hull (lvl 3..14) with black wale at lvl 14."""
    RB = "reddish brown"
    BK = "black"

    # --- TIER 0: Black Keel (levels 0..2, width 2, x=10..11, z=14..53; z=52..53 supports rudder) ---
    run_z(m, BRICK_2W, 10, 14, 40, 0, BK, width=2)

    # --- TIER 1: Levels 3..5 (33-deg inverted slopes outward from keel) & Level 6 tie plates ---
    # Bow cutwater stem at z=12..14 (base at z=14, overhangs to z=12)
    put(m, "3747b", 10, 12, 3, rot=0, color=BK)
    # Transition at z=15 (width 2 -> 4): 3665a (2x1 inverted) at x=9..10 and x=11..12
    put_sym(m, "3665a", 9, 15, 3, rot=270, color=RB)
    # Port & Starboard slopes along z=16..49 (width 2 -> 6, x=8..10 and x=11..13)
    for z in range(16, 50, 2):
        put_sym(m, "3747b", 8, z, 3, rot=270, color=RB)
    # Stern transition at z=50..51 (width 2 -> 4): 3660b at x=9..10 and x=11..12
    put_sym(m, "3660b", 9, 50, 3, rot=270, color=RB)

    # Level 6: Tie plates across Tier 1
    fill_plates(m, 10, 12, 2, 3, 6, BK)     # z=12..14, width 2
    fill_plates(m, 9, 15, 4, 1, 6, RB)      # z=15, width 4
    fill_plates(m, 8, 16, 6, 34, 6, RB)     # z=16..49, width 6
    fill_plates(m, 9, 50, 4, 2, 6, RB)      # z=50..51, width 4

    # --- TIER 2: Levels 7..9 (width 6 -> 10 midship) & Level 10 tie plates ---
    # Bow stem rake z=10..12 (base at z=12, overhangs to z=10)
    put(m, "3747b", 10, 10, 7, rot=0, color=BK)
    # Taper z=13..14 (sits on x=10..11 -> width 4)
    put_sym(m, "3660b", 9, 13, 7, rot=270, color=RB)
    # Taper z=15 (sits on x=9..12 -> width 6)
    put_sym(m, "3665a", 8, 15, 7, rot=270, color=RB)
    # Taper z=16..17 (sits on x=8..13 -> width 8)
    put_sym(m, "3660b", 7, 16, 7, rot=270, color=RB)
    # Full midship z=18..47 (width 6 -> 10: 3747b at x=6..8 and x=13..15)
    for z in range(18, 48, 2):
        put_sym(m, "3747b", 6, z, 7, rot=270, color=RB)
    # Stern taper z=48..49 (width 6 -> 8)
    put_sym(m, "3660b", 7, 48, 7, rot=270, color=RB)
    # Stern taper z=50..51 (width 4 -> 6)
    put_sym(m, "3660b", 8, 50, 7, rot=270, color=RB)
    # Internal ribs at levels 7..9
    for z in [18, 24, 30, 36, 42, 46]:
        put(m, "3001", 9, z, 7, rot=0, color=RB)  # 4x2 brick at x=9..12

    # Level 10: Tie plates across Tier 2
    fill_plates(m, 10, 10, 2, 3, 10, BK)    # z=10..12, width 2
    fill_plates(m, 9, 13, 4, 2, 10, RB)     # z=13..14, width 4
    fill_plates(m, 8, 15, 6, 1, 10, RB)     # z=15, width 6
    fill_plates(m, 7, 16, 8, 2, 10, RB)     # z=16..17, width 8
    fill_plates(m, 6, 18, 10, 30, 10, RB)   # z=18..47, width 10
    fill_plates(m, 7, 48, 8, 2, 10, RB)     # z=48..49, width 8
    fill_plates(m, 8, 50, 6, 2, 10, RB)     # z=50..51, width 6

    # --- TIER 3: Levels 11..13 (width 10 -> 14 midship) & Level 14 Black Wale + Gun Deck base ---
    # Bow stem rake z=8..10 (base at z=10, overhangs to z=8)
    put(m, "3747b", 10, 8, 11, rot=0, color=BK)
    # Bow taper:
    put_sym(m, "3660b", 9, 11, 11, rot=270, color=RB)   # z=11..12 (base x=10 -> width 4)
    put_sym(m, "3660b", 8, 13, 11, rot=270, color=RB)   # z=13..14 (base x=9 -> width 6)
    put_sym(m, "3665a", 7, 15, 11, rot=270, color=RB)   # z=15 (base x=8 -> width 8)
    put_sym(m, "3660b", 6, 16, 11, rot=270, color=RB)   # z=16..17 (base x=7 -> width 10)
    put_sym(m, "3660b", 5, 18, 11, rot=270, color=RB)   # z=18..19 (base x=6 -> width 12)
    # Full midship z=20..45 (width 10 -> 14: 3747b at x=4..6 and x=15..17)
    for z in range(20, 46, 2):
        put_sym(m, "3747b", 4, z, 11, rot=270, color=RB)
    # Stern taper:
    put_sym(m, "3660b", 5, 46, 11, rot=270, color=RB)   # z=46..47 (base x=6 -> width 12)
    put_sym(m, "3660b", 6, 48, 11, rot=270, color=RB)   # z=48..49 (base x=7 -> width 10)
    put_sym(m, "3660b", 7, 50, 11, rot=270, color=RB)   # z=50..51 (base x=8 -> width 8)
    # Stern aft overhang at z=51..53 (base at z=51, x=9..12 -> 2x 3747b)
    put(m, "3747b", 9, 51, 11, rot=180, color=RB)
    put(m, "3747b", 11, 51, 11, rot=180, color=RB)
    # Internal ribs at levels 11..13 (avoid colliding with outer slopes!)
    put(m, "3001", 9, 16, 11, rot=0, color=RB)
    for z in [22, 28, 34, 40, 46]:
        put(m, "3007", 7, z, 11, rot=0, color=RB)  # 8x2 brick at x=7..14

    # Level 14: Lower BLACK WALE perimeter + interior floor ties
    fill_plates(m, 10, 8, 2, 3, 14, BK)  # z=8..10, width 2
    for z, x_out, dz in [(11, 9, 2), (13, 8, 2), (15, 7, 1), (16, 6, 2), (18, 5, 2)]:
        if dz == 2:
            put_sym(m, "3023b", x_out, z, 14, rot=90, color=BK)
        else:
            put_sym(m, "3024", x_out, z, 14, rot=0, color=BK)
        w_in = W_TOTAL - 2 * (x_out + 1)
        if w_in > 0:
            fill_plates(m, x_out + 1, z, w_in, dz, 14, RB)
    # Midship black wale along z=20..45 at x=4 and x=17
    run_z(m, PLATE_1W, 4, 20, 26, 14, BK)
    run_z(m, PLATE_1W, 17, 20, 26, 14, BK)
    fill_plates(m, 5, 20, 12, 26, 14, RB)
    # Stern black wale & interior z=46..53
    for z, x_out in [(46, 5), (48, 6), (50, 7)]:
        put_sym(m, "3023b", x_out, z, 14, rot=90, color=BK)
        w_in = W_TOTAL - 2 * (x_out + 1)
        fill_plates(m, x_out + 1, z, w_in, 2, 14, RB)
    # Aft transom plate at z=52..53 (x=9..12)
    put(m, "3020", 9, 52, 14, rot=0, color=BK)  # 4x2 black wale at stern tip



def build():
    m = Assembly("pirate_galleon")
    for fn in SECTIONS:
        fn(m)
    return m



GUN_PORT_ZS = [22, 26, 30, 34, 38]


@section
def gun_deck_and_cannons(m):
    """Levels 15..22: Flared gun-deck hull sides, yellow trim, 5 gun ports + cannons per side, black wale & main deck sub-floor."""
    RB = "reddish brown"
    BK = "black"
    YL = "yellow"
    TN = "tan"
    RD = "red"
    DG = "dark bluish gray"

    # --- LEVELS 15..17: Flared lower gun-deck hull (midship width 14 -> 16) ---
    # Bow stem rake z=6..8 (base on z=8, overhangs to z=6)
    put(m, "3747b", 10, 6, 15, rot=0, color=BK)
    # Bow flare
    put_sym(m, "3660b", 9, 9, 15, rot=270, color=RB)    # z=9..10 -> width 4
    put_sym(m, "3660b", 8, 11, 15, rot=270, color=RB)   # z=11..12 -> width 6
    put_sym(m, "3660b", 7, 13, 15, rot=270, color=RB)   # z=13..14 -> width 8
    put_sym(m, "3665a", 6, 15, 15, rot=270, color=RB)   # z=15 -> width 10
    put_sym(m, "3660b", 5, 16, 15, rot=270, color=RB)   # z=16..17 -> width 12
    put_sym(m, "3660b", 4, 18, 15, rot=270, color=RB)   # z=18..19 -> width 14
    # Full midship z=20..45 (width 14 -> 16: x=3..18)
    for z in range(20, 46, 2):
        put_sym(m, "3660b", 3, z, 15, rot=270, color=RB)
    # Stern taper z=46..53
    put_sym(m, "3660b", 4, 46, 15, rot=270, color=RB)   # z=46..47 -> width 14
    put_sym(m, "3660b", 5, 48, 15, rot=270, color=RB)   # z=48..49 -> width 12
    put_sym(m, "3660b", 6, 50, 15, rot=270, color=RB)   # z=50..51 -> width 10
    # Stern z=52..53: expand from width 4 (x=9..12) to width 8 (x=7..14) using 3747b
    put_sym(m, "3747b", 7, 52, 15, rot=270, color=RB)   # x=7..9 and x=12..14
    put(m, "3003", 10, 52, 15, rot=0, color=RB)         # center fill x=10..11

    # Internal support ribs at levels 15..17 for gun deck floor
    put(m, "3001", 9, 14, 15, rot=0, color=RB)
    for z in [18, 22, 26, 30, 34, 38, 42, 46]:
        put(m, "3006", 6, z, 15, rot=0, color=RB)       # 10x2 brick x=6..15
    put(m, "3001", 9, 50, 15, rot=0, color=RB)

    # --- LEVEL 18: Yellow lower trim stripe + Gun Deck Floor ---
    fill_plates(m, 10, 6, 2, 3, 18, BK)                 # stem tip z=6..8
    bow_steps = [(9, 9, 2), (11, 8, 2), (13, 7, 2), (15, 6, 1), (16, 5, 2), (18, 4, 2)]
    for z, x_out, dz in bow_steps:
        if dz == 2:
            put_sym(m, "3023b", x_out, z, 18, rot=90, color=YL)
        else:
            put_sym(m, "3024", x_out, z, 18, rot=0, color=YL)
        w_in = W_TOTAL - 2 * (x_out + 1)
        if w_in > 0:
            fill_plates(m, x_out + 1, z, w_in, dz, 18, RB)
    # Midship yellow trim & gun deck floor (z=20..45)
    run_z(m, PLATE_1W, 3, 20, 26, 18, YL)
    run_z(m, PLATE_1W, 18, 20, 26, 18, YL)
    fill_plates(m, 4, 20, 14, 26, 18, RB)
    # Stern yellow trim & floor (z=46..53)
    for z, x_out in [(46, 4), (48, 5), (50, 6)]:
        put_sym(m, "3023b", x_out, z, 18, rot=90, color=YL)
        fill_plates(m, x_out + 1, z, W_TOTAL - 2 * (x_out + 1), 2, 18, RB)
    put_sym(m, "3023b", 7, 52, 18, rot=90, color=YL)
    run_x(m, PLATE_1W, 8, 6, 53, 18, YL)                # rear yellow transom strip
    run_x(m, PLATE_1W, 8, 6, 52, 18, RB)

    # --- LEVELS 19..21: Gun Deck Hull Walls, 5 Gun Ports/Side & 10 Cannons ---
    # Bow stem & stepped bow hull walls
    put(m, "3002", 10, 6, 19, rot=90, color=BK)         # 2x3 stem z=6..8
    for z, x_out, dz in bow_steps:
        if dz == 2:
            put_sym(m, "3004", x_out, z, 19, rot=90, color=RB)
        else:
            put_sym(m, "3005", x_out, z, 19, rot=0, color=RB)
    # Bow interior tie bricks (support level 22 sub-floor cleanly)
    put(m, "3003", 10, 10, 19, rot=0, color=RB)
    put(m, "3001", 9, 12, 19, rot=0, color=RB)
    put(m, "3001", 9, 14, 19, rot=0, color=RB)
    put(m, "3007", 7, 16, 19, rot=0, color=RB)
    put(m, "3006", 6, 18, 19, rot=0, color=RB)

    # Midship hull walls (x=3 & x=18) with 5 gun port openings at z=22, 26, 30, 34, 38
    for z_pillar in [20, 24, 28, 32, 36]:
        put_sym(m, "3004", 3, z_pillar, 19, rot=90, color=RB)
    # Solid wall aft of 5th gun port (z=40..45)
    run_z(m, BRICK_1W, 3, 40, 6, 19, RB)
    run_z(m, BRICK_1W, 18, 40, 6, 19, RB)

    # 10 Broadside Cannons (5 port, 5 starboard)
    for zc in GUN_PORT_ZS:
        # Port cannon
        put(m, "3022", 4, zc, 19, rot=0, color=TN)          # tan 2x2 carriage x=4..5
        put(m, "3710", 2, zc, 20, rot=0, color=BK)          # black 1x4 barrel x=2..5
        put(m, "3069b", 3, zc, 21, rot=0, color=BK)         # black 1x2 barrel top x=3..4
        put(m, "6141", 2, zc, 21, rot=0, color=DG)          # dark gray muzzle ring x=2
        # Starboard cannon (mirrored)
        put(m, "3022", 16, zc, 19, rot=0, color=TN)         # tan 2x2 carriage x=16..17
        put(m, "3710", 16, zc, 20, rot=0, color=BK)         # black 1x4 barrel x=16..19
        put(m, "3069b", 17, zc, 21, rot=0, color=BK)        # black 1x2 barrel top x=17..18
        put(m, "6141", 19, zc, 21, rot=0, color=DG)         # dark gray muzzle ring x=19

    # Internal support pillars for Main Deck (levels 19..21)
    for z in [20, 25, 30, 35, 40, 45]:
        put(m, "3001", 9, z, 19, rot=0, color=RB)           # center pillars x=9..12
    # Shadow backing wall inside gun deck so you don't see daylight straight through
    run_z(m, BRICK_1W, 8, 22, 18, 19, BK)
    run_z(m, BRICK_1W, 13, 22, 18, 19, BK)

    # Stern hull walls (levels 19..21)
    for z, x_out in [(46, 4), (48, 5), (50, 6), (52, 7)]:
        put_sym(m, "3004", x_out, z, 19, rot=90, color=RB)
    run_x(m, BRICK_1W, 8, 6, 53, 19, RB)                    # rear stern wall z=53
    put(m, "3006", 6, 47, 19, rot=0, color=RB)              # stern internal support z=47..48
    put(m, "3001", 9, 51, 19, rot=0, color=RB)              # stern internal support z=51..52

    # --- LEVEL 22: Upper BLACK WALE + 10 Raised RED Gun-Port Shutters + Main Deck Sub-Floor ---
    fill_plates(m, 10, 6, 2, 3, 22, BK)
    for z, x_out, dz in bow_steps:
        if dz == 2:
            put_sym(m, "3023b", x_out, z, 22, rot=90, color=BK)
        else:
            put_sym(m, "3024", x_out, z, 22, rot=0, color=BK)
        w_in = W_TOTAL - 2 * (x_out + 1)
        if w_in > 0:
            fill_plates(m, x_out + 1, z, w_in, dz, 22, RB)
    # Midship upper black wale & red open gun-port shutters
    for z_pillar in [20, 24, 28, 32, 36]:
        put_sym(m, "3023b", 3, z_pillar, 22, rot=90, color=BK)
    for zc in GUN_PORT_ZS:
        # Raised red 2x2 shutters overhanging 1 stud outward above each cannon!
        put(m, "3022", 2, zc, 22, rot=0, color=RD)          # port shutter x=2..3
        put(m, "3022", 18, zc, 22, rot=0, color=RD)         # starboard shutter x=18..19
    run_z(m, PLATE_1W, 3, 40, 6, 22, BK)
    run_z(m, PLATE_1W, 18, 40, 6, 22, BK)
    # Main Deck Sub-Floor (z=20..45, x=4..17)
    fill_plates(m, 4, 20, 14, 26, 22, RB)

    # Stern upper black wale & sub-floor (z=46..53)
    for z, x_out in [(46, 4), (48, 5), (50, 6)]:
        put_sym(m, "3023b", x_out, z, 22, rot=90, color=BK)
        fill_plates(m, x_out + 1, z, W_TOTAL - 2 * (x_out + 1), 2, 22, RB)
    put_sym(m, "3023b", 7, 52, 22, rot=90, color=BK)
    run_x(m, PLATE_1W, 8, 6, 53, 22, BK)
    run_x(m, PLATE_1W, 8, 6, 52, 22, RB)



@section
def bow_forecastle_figurehead_bowsprit(m):
    """Bow prow, raised forecastle (lvl 23..30), 2 bow anchors, sculpted yellow/white figurehead & stepped black bowsprit."""
    RB = "reddish brown"
    BK = "black"
    YL = "yellow"
    TN = "tan"
    WH = "white"
    DG = "dark bluish gray"

    bow_steps = [(9, 9, 2), (11, 8, 2), (13, 7, 2), (15, 6, 1), (16, 5, 2), (18, 4, 2)]

    # --- LEVELS 23..25: Forecastle outer walls & aft bulkhead (z=19) ---
    for z, x_out, dz in bow_steps:
        if dz == 2:
            put_sym(m, "3004", x_out, z, 23, rot=90, color=RB)
        else:
            put_sym(m, "3005", x_out, z, 23, rot=0, color=RB)
    # Forecastle aft bulkhead at z=19 (facing main deck) with dark central doorway (x=9..12)
    put_sym(m, "3010", 5, 19, 23, rot=0, color=RB)          # walls x=5..8 & x=13..16
    put_sym(m, "3005", 9, 19, 23, rot=0, color=BK)          # doorway jambs x=9 & x=12
    put(m, "3004", 10, 18, 23, rot=0, color=BK)             # dark recessed door panel x=10..11, z=18
    # Forecastle interior support bricks (levels 23..25)
    put(m, "3002", 10, 8, 23, rot=90, color=BK)             # bowsprit anchor block z=8..10, x=10..11
    put(m, "3001", 9, 12, 23, rot=0, color=RB)
    put(m, "3007", 7, 15, 23, rot=0, color=RB)

    # --- LEVEL 26: Forecastle Deck Sub-floor + Yellow Trim + Catheads ---
    for z, x_out, dz in bow_steps:
        if z == 13:
            # Cathead beam at z=13 sticking 1 stud out (x=6..7 and x=14..15) for anchors!
            put_sym(m, "3023b", 6, 13, 26, rot=0, color=BK)
            put_sym(m, "3024", 7, 14, 26, rot=0, color=YL)
        elif dz == 2:
            put_sym(m, "3023b", x_out, z, 26, rot=90, color=YL)
        else:
            put_sym(m, "3024", x_out, z, 26, rot=0, color=YL)
        w_in = W_TOTAL - 2 * (x_out + 1)
        if w_in > 0:
            # Leave z=9..10 x=10..11 clear for bowsprit mount
            if z == 9:
                put(m, "3020", 10, 8, 26, rot=90, color=BK)  # bowsprit base step 1: z=8..11, x=10..11!
            elif z == 11:
                put_sym(m, "3023b", 9, 11, 26, rot=90, color=RB)  # x=9 & x=12, z=11..12
                put(m, "3023b", 10, 12, 26, rot=0, color=RB)      # x=10..11, z=12 (z=11 taken by bowsprit)
            else:
                fill_plates(m, x_out + 1, z, w_in, dz, 26, RB)

    # --- TWO BOW ANCHORS (hung under catheads at z=12..14, x=6 & x=15) ---
    put_sym(m, "3005", 6, 13, 23, rot=0, color=DG)          # anchor shank hanging down from lvl 26 cathead
    put_sym(m, "3623", 6, 12, 22, rot=90, color=DG)         # anchor flukes z=12..14
    put_sym(m, "54200", 6, 12, 23, rot=0, color=DG)         # front fluke tip
    put_sym(m, "54200", 6, 14, 23, rot=180, color=DG)       # aft fluke tip

    # --- LEVEL 27: Forecastle Tan Planked Deck + Bitts ---
    # Plank tiles along Z where we don't need studs; plates for foremast (z=18..19, x=10..11) & bitts (z=14)
    put_sym(m, "3069b", 9, 11, 27, rot=90, color=TN)        # z=11..12, x=9 & 12
    put_sym(m, "2431", 8, 13, 27, rot=90, color=TN)         # z=13..16, x=8 & 13
    put_sym(m, "2431", 7, 15, 27, rot=90, color=TN)         # z=15..18, x=7 & 14
    put_sym(m, "3069b", 6, 16, 27, rot=90, color=TN)        # z=16..17, x=6 & 15
    put_sym(m, "3069b", 5, 18, 27, rot=90, color=TN)        # z=18..19, x=5 & 16
    put_sym(m, "3069b", 6, 18, 27, rot=90, color=TN)        # z=18..19, x=6 & 15
    put_sym(m, "2431", 9, 13, 27, rot=90, color=TN)         # z=13..16, x=9 & 12
    put_sym(m, "3069b", 9, 17, 27, rot=90, color=TN)        # z=17..18, x=9 & 12
    put_sym(m, "3069b", 8, 17, 27, rot=90, color=TN)        # z=17..18, x=8 & 13
    put(m, "3022", 10, 13, 27, rot=0, color=TN)             # anchor bitts base z=13..14, x=10..11
    put(m, "3023b", 10, 14, 28, rot=0, color=BK)            # dark anchor bitts crossbar
    put(m, "3068b", 10, 15, 27, rot=0, color=TN)            # tan 2x2 tile z=15..16, x=10..11
    put(m, "3023b", 10, 17, 27, rot=0, color=TN)            # plate ahead of foremast
    put(m, "3022", 10, 18, 27, rot=0, color=BK)             # FOREMAST BASE PLATE z=18..19, x=10..11

    # --- LEVELS 27..30: Forecastle Bulwark Railings (black cap tiles at lvl 30) ---
    for z, x_out, dz in bow_steps:
        if dz == 2:
            put_sym(m, "3004", x_out, z, 27, rot=90, color=RB)
            put_sym(m, "3069b", x_out, z, 30, rot=90, color=BK)
        else:
            put_sym(m, "3005", x_out, z, 27, rot=0, color=RB)
            put_sym(m, "3070b", x_out, z, 30, rot=0, color=BK)
    # Forecastle aft guardrail along z=19 (x=7..9 & x=12..14, leaving x=5..6 & 15..16 open for side steps!)
    put_sym(m, "3622", 7, 19, 27, rot=0, color=RB)
    put_sym(m, "63864", 7, 19, 30, rot=0, color=BK)

    # --- SCULPTED YELLOW & WHITE FIGUREHEAD (z=4..7, lvl=19..28) ---
    put(m, "3020", 10, 4, 23, rot=90, color=YL)             # golden mount bracket z=4..7, x=10..11
    put(m, "3660b", 10, 4, 20, rot=0, color=WH)             # white flowing lower dress z=4..5
    put(m, "3023b", 10, 5, 19, rot=0, color=YL)             # golden scroll base
    put(m, "3710", 9, 5, 24, rot=0, color=YL)               # golden outstretched arms/wings x=9..12, z=5
    put(m, "3023b", 10, 4, 24, rot=0, color=WH)             # white bodice front z=4
    put(m, "3004", 10, 5, 25, rot=0, color=WH)              # white upper torso z=5, lvl 25..27
    put(m, "54200", 10, 4, 25, rot=180, color=YL)           # sculpted golden chest left
    put(m, "54200", 11, 4, 25, rot=180, color=YL)           # sculpted golden chest right
    put_sym(m, "54200", 9, 5, 25, rot=270, color=WH)        # white swept wing tips x=9 & x=12
    put(m, "3022", 10, 4, 28, rot=0, color=YL)              # golden shoulders/neck z=4..5, lvl=28
    put(m, "6141", 10, 4, 29, rot=0, color=WH)              # white/gold sculpted head left
    put(m, "6141", 11, 4, 29, rot=0, color=WH)              # white/gold sculpted head right

    # Close 1-stud daylight gap behind figurehead (z=6..7, lvl=24..25)
    put(m, "3022", 10, 6, 24, rot=0, color=BK)
    put(m, "3022", 10, 6, 25, rot=0, color=BK)

    # --- STEPPED UPWARD-ANGLED BLACK BOWSPRIT (z=0..10, x=10..11, lvl=27..35) + SPRITSAIL YARD ---
    # Note: step 1 (z=8..11, lvl=26) was placed above!
    put(m, "3020", 10, 7, 27, rot=90, color=BK)             # z=7..10, lvl 27
    put(m, "3021", 10, 6, 28, rot=90, color=BK)             # z=6..8, lvl 28
    put(m, "3021", 10, 5, 29, rot=90, color=BK)             # z=5..7, lvl 29
    put(m, "3021", 10, 4, 30, rot=90, color=BK)             # z=4..6, lvl 30
    put(m, "3021", 10, 3, 31, rot=90, color=BK)             # z=3..5, lvl 31
    put(m, "3021", 10, 2, 32, rot=90, color=BK)             # z=2..4, lvl 32
    put(m, "3021", 10, 1, 33, rot=90, color=BK)             # z=1..3, lvl 33
    put(m, "3021", 10, 0, 34, rot=90, color=BK)             # z=0..2, lvl 34
    # Smooth angled cheese slopes along bowsprit spine & golden tip finial
    put(m, "85984", 10, 9, 28, rot=180, color=BK)           # z=9, x=10..11
    put(m, "85984", 10, 6, 31, rot=180, color=BK)           # z=6, x=10..11
    put(m, "85984", 10, 4, 33, rot=180, color=BK)           # z=4, x=10..11
    put(m, "3069b", 10, 1, 35, rot=0, color=BK)             # smooth black tile near tip z=1
    put(m, "6141", 10, 0, 35, rot=0, color=YL)              # gold bowsprit tip trim left
    put(m, "6141", 11, 0, 35, rot=0, color=YL)              # gold bowsprit tip trim right
    # Small bare black spritsail yard (width 8, x=7..14, at z=3, lvl=34..35)
    put(m, "3460", 7, 3, 34, rot=0, color=BK)               # 1x8 plate x=7..14
    put(m, "4162", 7, 3, 35, rot=0, color=BK)               # 1x8 tile cap x=7..14



@section
def main_deck_rowboat_and_details(m):
    """Main deck bulwark railings (lvl 23..27), tan planked deck, 10x4 rowboat, cargo grate, stairs & barrels."""
    RB = "reddish brown"
    BK = "black"
    YL = "yellow"
    TN = "tan"
    DG = "dark bluish gray"

    # --- MAIN DECK BULWARK RAILINGS (z=20..41, x=3 & x=18, lvl=23..27) ---
    for x in (3, 18):
        run_z(m, PLATE_1W, x, 20, 22, 23, YL)               # yellow gunwale trim stripe
        run_z(m, BRICK_1W, x, 20, 22, 24, RB)               # reddish brown bulwark wall (lvl 24..26)
        run_z(m, TILE_1W, x, 20, 22, 27, BK)                # black cap-tile railing

    # Track occupied cells on main deck level 23 (x in 4..17, z in 20..41)
    blocked = set()
    def block_rect(x0, z0, w, d):
        for zz in range(z0, z0 + d):
            for xx in range(x0, x0 + w):
                blocked.add((xx, zz))

    # --- FORWARD COMPANIONWAY STAIRS (up to forecastle lvl 27, port x=5..6 & stbd x=15..16, z=20..22) ---
    # z=22: lvl 23 (tan plate), z=21: lvl 23..24 (2 plates), z=20: lvl 23..25 (brick)
    put_sym(m, "3023b", 5, 22, 23, rot=0, color=TN)         # bottom step lvl 23
    put_sym(m, "3023b", 5, 21, 23, rot=0, color=RB)         # mid step riser
    put_sym(m, "3069b", 5, 21, 24, rot=0, color=TN)         # mid step tread lvl 24
    put_sym(m, "3004", 5, 20, 23, rot=0, color=RB)          # top step riser lvl 23..25
    put_sym(m, "3069b", 5, 20, 26, rot=0, color=TN)         # top step tread lvl 26
    block_rect(5, 20, 2, 3)
    block_rect(15, 20, 2, 3)

    # --- AFT COMPANIONWAY STAIRS (up to quarterdeck lvl 27, port x=5..6 & stbd x=15..16, z=39..41) ---
    put_sym(m, "3023b", 5, 39, 23, rot=0, color=TN)         # bottom step lvl 23
    put_sym(m, "3023b", 5, 40, 23, rot=0, color=RB)         # mid step riser
    put_sym(m, "3069b", 5, 40, 24, rot=0, color=TN)         # mid step tread lvl 24
    put_sym(m, "3004", 5, 41, 23, rot=0, color=RB)          # top step riser lvl 23..25
    put_sym(m, "3069b", 5, 41, 26, rot=0, color=TN)         # top step tread lvl 26
    block_rect(5, 39, 2, 3)
    block_rect(15, 39, 2, 3)

    # --- DECK ROWBOAT ON CRADLE (z=22..31, x=9..12, 4x10 studs, lvl=23..29) ---
    # Tan deck plates under cradle chocks at z=24 and z=29
    put(m, "3023b", 10, 24, 23, rot=0, color=TN)
    put(m, "3023b", 10, 29, 23, rot=0, color=TN)
    block_rect(10, 24, 2, 1)
    block_rect(10, 29, 2, 1)
    # Black cradle chocks (lvl 24)
    put(m, "3023b", 10, 24, 24, rot=0, color=BK)
    put(m, "3023b", 10, 29, 24, rot=0, color=BK)
    # Rowboat bottom keel plate (lvl 25): 2x8 RB at x=10..11, z=23..30
    put(m, "3034", 10, 23, 25, rot=90, color=RB)
    # Rowboat floor (lvl 26): 4x6 RB at x=9..12, z=24..29
    put(m, "3032", 9, 24, 26, rot=90, color=RB)
    # Tapered inverted-slope bow (z=22..23) and stern (z=30..31) at lvl 26..28
    put(m, "3660b", 10, 22, 26, rot=0, color=RB)            # bow raked forward
    put(m, "3660b", 10, 30, 26, rot=180, color=RB)          # stern raked aft
    # Rowboat side gunwales (x=9 & x=12, z=24..29, lvl=27..28 -> hollow cockpit!)
    for lvl in (27, 28):
        put_sym(m, "3666", 9, 24, lvl, rot=90, color=RB)
    # Two tan thwart benches inside cockpit (z=25 and z=28, x=10..11, lvl=27)
    put(m, "3023b", 10, 25, 27, rot=0, color=TN)
    put(m, "3023b", 10, 28, 27, rot=0, color=TN)
    # Stowed tan 1x4 tile oars on port & starboard gunwales (lvl 29) + smooth bow/stern caps
    put_sym(m, "2431", 9, 25, 29, rot=90, color=TN)         # stowed tan oars x=9 & x=12, z=25..28
    put(m, "3069b", 10, 22, 29, rot=0, color=RB)            # bow cap tile
    put(m, "3069b", 10, 31, 29, rot=0, color=RB)            # stern cap tile

    # --- MAINMAST BASE PLATE (z=34..35, x=10..11, lvl=23) ---
    put(m, "3022", 10, 34, 23, rot=0, color=BK)
    block_rect(10, 34, 2, 2)

    # --- CARGO GRATE HATCH (z=37..40, x=9..12, 4x4 dark bluish gray framed grate, lvl=23..24) ---
    put(m, "3031", 9, 37, 23, rot=0, color=BK)              # black 4x4 coaming base
    put(m, "2431", 9, 37, 24, rot=0, color=DG)              # front coaming bar
    put(m, "2431", 9, 40, 24, rot=0, color=DG)              # rear coaming bar
    for zz in (38, 39):
        put(m, "3070b", 9, zz, 24, rot=0, color=DG)         # port coaming
        put(m, "3070b", 12, zz, 24, rot=0, color=DG)        # stbd coaming
        put(m, "3070b", 10 if zz == 38 else 11, zz, 24, rot=0, color=DG)  # recessed grate checkerboard
        put(m, "3070b", 11 if zz == 38 else 10, zz, 24, rot=0, color=BK)
    block_rect(9, 37, 4, 4)

    # --- DECK BARRELS & ROPE COILS ALONG BULWARKS (x=4 & x=17) ---
    # Wooden barrels at z=26 and z=27
    for zb in (26, 27):
        put_sym(m, "3024", 4, zb, 23, rot=0, color=TN)
        put_sym(m, "3062b", 4, zb, 24, rot=0, color=RB)
        put_sym(m, "98138", 4, zb, 27, rot=0, color=DG)
        block_rect(4, zb, 1, 1)
        block_rect(17, zb, 1, 1)
    # Coiled tan ropes at z=34
    put_sym(m, "3024", 4, 34, 23, rot=0, color=TN)
    put_sym(m, "6141", 4, 34, 24, rot=0, color=TN)
    put_sym(m, "6141", 4, 34, 25, rot=0, color=TN)
    block_rect(4, 34, 1, 1)
    block_rect(17, 34, 1, 1)

    # --- MAIN DECK TAN PLANKING (fore-and-aft tiles along Z for all free cells in x=4..17, z=20..41) ---
    for x in range(4, 18):
        z = 20
        while z <= 41:
            if (x, z) in blocked:
                z += 1
                continue
            z_start = z
            while z <= 41 and (x, z) not in blocked:
                z += 1
            run_z(m, TILE_1W, x, z_start, z - z_start, 23, TN)



@section
def stern_cabin_poop_deck_and_lanterns(m):
    """Rudder, quarterdeck (lvl 23..30), 2-story overhanging captain's cabin w/ yellow windows (lvl 27..35), poop deck, helm, 3 lanterns & flagstaff."""
    RB = "reddish brown"
    BK = "black"
    YL = "yellow"
    TN = "tan"
    RD = "red"
    WH = "white"
    DG = "dark bluish gray"

    # --- RUDDER BLADE (rising from aft keel extension at z=52..53, x=10..11, lvl=3..10) ---
    put(m, "3003", 10, 52, 3, rot=0, color=DG)
    put(m, "3003", 10, 52, 6, rot=0, color=BK)
    put(m, "3022", 10, 52, 9, rot=0, color=BK)
    put(m, "3022", 10, 52, 10, rot=0, color=BK)

    # --- LEVELS 23..25: Quarterdeck riser & Lower Stern Overhang ---
    # Quarterdeck front bulkhead at z=42 (x=4..17) with dark under-deck doorway (x=9..12)
    put_sym(m, "3010", 4, 42, 23, rot=0, color=RB)          # x=4..7 & x=14..17
    put_sym(m, "3005", 8, 42, 23, rot=0, color=RB)
    put_sym(m, "3005", 9, 42, 23, rot=0, color=BK)          # doorway jambs x=9 & x=12
    put(m, "3004", 10, 43, 23, rot=0, color=BK)             # recessed dark door z=43
    # Quarterdeck outer walls z=42..45 at x=3 & x=18
    put_sym(m, "3010", 3, 42, 23, rot=90, color=RB)
    # Internal support brick at z=44..45 (also ties #448 plate cleanly!)
    put(m, "3006", 6, 44, 23, rot=0, color=RB)              # x=6..15, z=44..45

    # Stern gallery flare (z=46..55, lvl=23..25)
    put_sym(m, "3004", 4, 46, 23, rot=90, color=RB)         # z=46..47, width 14
    put_sym(m, "3660b", 4, 48, 23, rot=270, color=RB)       # z=48..49: width 12 -> 14
    put_sym(m, "3747b", 4, 50, 23, rot=270, color=RB)       # z=50..51: width 10 -> 14
    put_sym(m, "3747b", 5, 52, 23, rot=270, color=RB)       # z=52..53: width 8 -> 12
    # Rear transom overhang aft (z=53..55, x=8..13)
    for x in (8, 10, 12):
        put(m, "3747b", x, 53, 23, rot=180, color=RB)
    # Internal cabin support bricks
    put(m, "3007", 7, 48, 23, rot=0, color=RB)
    put(m, "3001", 9, 51, 23, rot=0, color=RB)

    # --- LEVEL 26: Quarterdeck & Captain's Cabin Floor + Yellow Trim ---
    run_z(m, PLATE_1W, 3, 42, 4, 26, YL)                    # z=42..45 port yellow trim
    run_z(m, PLATE_1W, 18, 42, 4, 26, YL)                   # z=42..45 stbd yellow trim
    fill_plates(m, 4, 42, 14, 4, 26, RB)                    # quarterdeck sub-floor z=42..45
    run_z(m, PLATE_1W, 4, 46, 6, 26, YL)                    # z=46..51 port yellow trim
    run_z(m, PLATE_1W, 17, 46, 6, 26, YL)                   # z=46..51 stbd yellow trim
    fill_plates(m, 5, 46, 12, 6, 26, RB)                    # cabin floor z=46..51
    put_sym(m, "3023b", 5, 52, 26, rot=90, color=YL)        # z=52..53 yellow edge
    fill_plates(m, 6, 52, 10, 3, 26, RB)                    # z=52..54 cabin rear floor (bridges x=6..15 onto z=52..53 & z=54)
    run_x(m, PLATE_1W, 6, 10, 55, 26, BK)                   # z=55 rear overhang black trim (x=6..15)
    # Wait: x=6..7 and x=14..15 at z=55 need stud connection from z=54: tie z=54..55 with 2x4/2x2 plates!
    # Replace z=54..55 with 2-wide plates spanning z=54..55 cleanly:
    # (Done below by editing or doing cleanly right here—wait, we haven't placed z=55 yet if we don't duplicate!
    # Let's avoid collision: fill_plates above covers z=52..54 x=6..15; at z=55 x=8..13 connects to 3747b at z=53..55!
    # And run_x(6, 10, 55) uses 4477 (1x10) which spans x=6..15 and connects firmly onto x=8..13! Zero floating!)

    # --- LEVEL 27..30: QUARTERDECK (z=42..46) ---
    # Quarterdeck side railings (x=3 & x=18, z=42..45)
    put_sym(m, "3010", 3, 42, 27, rot=90, color=RB)
    put_sym(m, "2431", 3, 42, 30, rot=90, color=BK)
    # Quarterdeck forward guardrail (z=42, x=7..9 & x=12..14, leaving x=5..6 & 15..16 open for stairs)
    put_sym(m, "3622", 7, 42, 27, rot=0, color=RB)
    put_sym(m, "63864", 7, 42, 30, rot=0, color=BK)
    # Capstan at z=42..43, x=10..11
    put(m, "3022", 10, 42, 27, rot=0, color=TN)
    put(m, "3941", 10, 42, 28, rot=0, color=RB)             # 2x2 round brick capstan drum
    put(m, "3022", 10, 42, 31, rot=0, color=BK)             # capstan head
    put(m, "3710", 9, 42, 32, rot=0, color=TN)              # tan capstan bars x=9..12
    put(m, "3069b", 10, 43, 32, rot=0, color=BK)            # capstan top finish
    # Mizzenmast Base Plate at z=44..45, x=10..11
    put(m, "3022", 10, 44, 27, rot=0, color=BK)
    # Tan planked quarterdeck around capstan & mizzenmast (z=42..46, x=4..17)
    for x in (4, 5, 6, 15, 16, 17):
        run_z(m, TILE_1W, x, 42, 4, 27, TN)                 # z=42..45
    for x in (7, 8, 9, 12, 13, 14):
        run_z(m, TILE_1W, x, 43, 4, 27, TN)                 # z=43..46
    for x in (5, 6, 15, 16):
        put(m, "3070b", x, 46, 27, rot=0, color=TN)         # z=46 in front of cabin
    put(m, "3069b", 10, 46, 27, rot=0, color=TN)            # z=46 threshold to cabin door
    # Quarterdeck aft step-in rail at z=46, x=4 & x=17
    put_sym(m, "3005", 4, 46, 27, rot=0, color=RB)
    put_sym(m, "3070b", 4, 46, 30, rot=0, color=BK)

    # --- LEVELS 27..35: CAPTAIN'S CABIN (z=47..55, x=4..17) ---
    # Levels 27..29: Lower Cabin Walls + Flare z=52..53 out to width 14 (x=4..17)
    # Front cabin bulkhead (z=47, x=5..16) with central cabin doorway (x=9..12)
    put_sym(m, "3010", 5, 47, 27, rot=0, color=RB)          # x=5..8 & x=13..16
    put_sym(m, "3005", 9, 47, 27, rot=0, color=BK)          # door frame x=9 & x=12
    put(m, "3004", 10, 48, 27, rot=0, color=BK)             # dark cabin door interior z=48
    # Side cabin walls z=47..51 at x=4 & x=17
    put_sym(m, "3010", 4, 47, 27, rot=90, color=RB)         # z=47..50
    put_sym(m, "3005", 4, 51, 27, rot=0, color=RB)          # z=51
    # Flare z=52..53 out from x=5..16 to x=4..17 using 3660b!
    put_sym(m, "3660b", 4, 52, 27, rot=270, color=RB)
    # Rear lower transom wall (z=54, x=6..15) + corner tie at x=5 & 16?
    run_x(m, BRICK_1W, 6, 10, 54, 27, RB)
    # Internal center support column (lvl 27..34) for poop deck floor
    put(m, "3001", 9, 50, 27, rot=0, color=RB)
    put(m, "3001", 9, 50, 30, rot=0, color=RB)
    put(m, "3020", 9, 50, 33, rot=0, color=RB)              # lvl 33
    put(m, "3832", 6, 50, 34, rot=0, color=RB)              # 2x10 crossbeam x=6..15, lvl 34 (locks full poop deck floor!)

    # Level 30: Continuous YELLOW Cabin Window Sill & Stern Gallery Belt
    run_z(m, PLATE_1W, 4, 47, 7, 30, YL)                    # port sill z=47..53
    run_z(m, PLATE_1W, 17, 47, 7, 30, YL)                   # stbd sill z=47..53
    run_x(m, PLATE_1W, 5, 12, 47, 30, YL)                   # front cabin trim z=47
    run_x(m, PLATE_1W, 5, 12, 54, 30, YL)                   # rear gallery sill z=54, x=5..16

    # Levels 31..33: GLOWING YELLOW MULTI-PANE CABIN WINDOWS (Side, Rear & Front)
    # Port (x=4) & Starboard (x=17) side windows along z=47..53
    put_sym(m, "3005", 4, 47, 31, rot=0, color=BK)          # front corner post
    put_sym(m, "3004", 4, 48, 31, rot=90, color=YL)         # Side Window 1 (z=48..49)
    put_sym(m, "3005", 4, 50, 31, rot=0, color=BK)          # center mullion
    put_sym(m, "3004", 4, 51, 31, rot=90, color=YL)         # Side Window 2 (z=51..52)
    put_sym(m, "3005", 4, 53, 31, rot=0, color=BK)          # aft corner post
    # Rear Transom Multi-Pane Windows (z=54, x=5..16): 3 grand yellow window bays!
    put_sym(m, "3005", 5, 54, 31, rot=0, color=BK)          # outer posts x=5 & x=16
    put_sym(m, "3622", 6, 54, 31, rot=0, color=YL)          # Rear Bay 1 & 3 (x=6..8 & x=13..15)
    put_sym(m, "3005", 9, 54, 31, rot=0, color=BK)          # center mullions x=9 & x=12
    put(m, "3004", 10, 54, 31, rot=0, color=YL)             # Rear Center Bay (x=10..11)
    # Front Cabin Wall (z=47, x=5..16): door top + 2 glowing front windows
    put_sym(m, "3005", 5, 47, 31, rot=0, color=RB)
    put_sym(m, "3004", 6, 47, 31, rot=0, color=YL)          # front cabin windows x=6..7 & 14..15
    put_sym(m, "3005", 8, 47, 31, rot=0, color=RB)
    put(m, "3010", 9, 47, 31, rot=0, color=BK)              # doorway header x=9..12

    # Level 34: Black Upper Cabin Frieze (wrapping all 4 sides)
    run_z(m, PLATE_1W, 4, 47, 7, 34, BK)
    run_z(m, PLATE_1W, 17, 47, 7, 34, BK)
    run_x(m, PLATE_1W, 5, 12, 47, 34, BK)
    run_x(m, PLATE_1W, 5, 12, 54, 34, BK)

    # Level 35: Yellow Crown Molding + Poop Deck Sub-floor (flush rear transom at z=54)
    run_z(m, PLATE_1W, 4, 47, 7, 35, YL)
    run_z(m, PLATE_1W, 17, 47, 7, 35, YL)
    run_x(m, PLATE_1W, 5, 12, 47, 35, YL)
    run_x(m, PLATE_1W, 5, 12, 54, 35, YL)                   # flush rear yellow crown at z=54!
    fill_plates(m, 5, 48, 12, 6, 35, RB)

    # --- LEVELS 36..46: POOP DECK, RAILINGS, HELM, 3 STERN LANTERNS & FLAGSTAFF ---
    # Poop Deck Side Railings (x=4 & x=17, z=47..53, length 7, lvl=36..39)
    for x in (4, 17):
        run_z(m, BRICK_1W, x, 47, 7, 36, RB)
        run_z(m, TILE_1W, x, 47, 7, 39, BK)

    # Front Poop Deck Guardrail (z=47, x=5..8 & x=13..16)
    put_sym(m, "3010", 5, 47, 36, rot=0, color=RB)
    put_sym(m, "2431", 5, 47, 39, rot=0, color=BK)
    # Rear Taffrail Wall (z=54, x=5..16, lvl=36..38) + ornate stepped cap (lvl=39)
    put_sym(m, "3010", 5, 54, 36, rot=0, color=RB)          # x=5..8 & x=13..16
    put(m, "3010", 9, 54, 36, rot=0, color=BK)              # center dark taffrail x=9..12
    # Cap tiles on rear taffrail (leaving lantern mount studs at x=6, x=10..11, x=15!)
    put_sym(m, "3070b", 5, 54, 39, rot=0, color=BK)
    put_sym(m, "3069b", 7, 54, 39, rot=0, color=BK)
    put_sym(m, "3070b", 9, 54, 39, rot=0, color=YL)

    # THREE GLOWING YELLOW REAR STERN LANTERNS (mounted on z=55..56!)
    put_sym(m, "3023b", 6, 54, 39, rot=90, color=BK)        # bracket z=54..55
    put_sym(m, "6141", 6, 55, 40, rot=0, color=BK)          # lantern base
    put_sym(m, "3062b", 6, 55, 41, rot=0, color=YL)         # glowing yellow lantern globe (lvl 41..43)
    put_sym(m, "6141", 6, 55, 44, rot=0, color=BK)          # lantern roof
    put_sym(m, "98138", 6, 55, 45, rot=0, color=BK)         # lantern finial cap
    # Grand Central Admiral's Lantern (x=10..11, z=55..56, elevated 1 plate higher!)
    put(m, "3023b", 10, 54, 39, rot=0, color=YL)            # golden central riser x=10..11, z=54
    put(m, "3021", 10, 54, 40, rot=90, color=BK)            # black 2x3 bracket z=54..56, x=10..11
    put(m, "3022", 10, 55, 41, rot=0, color=BK)             # lantern base x=10..11, z=55..56
    put(m, "3941", 10, 55, 42, rot=0, color=YL)             # grand 2x2 glowing yellow globe (lvl 42..44)
    put(m, "3022", 10, 55, 45, rot=0, color=BK)             # lantern roof
    put(m, "14769", 10, 55, 46, rot=0, color=BK)            # round tile finial cap

    # SHIP'S WHEEL HELM & COMPASS BINNACLE (z=48..50, x=10..11, lvl=36..41)
    put(m, "3020", 10, 48, 36, rot=90, color=TN)            # tan deck plate base z=48..51, x=10..11
    put(m, "3023b", 10, 48, 37, rot=0, color=DG)            # binnacle box z=48
    put(m, "6141", 10, 48, 38, rot=0, color=YL)             # brass compass left
    put(m, "6141", 11, 48, 38, rot=0, color=YL)             # brass compass right
    put(m, "3004", 10, 49, 37, rot=0, color=RB)             # helm pedestal z=49 (lvl 37..39)
    put(m, "3023b", 10, 49, 40, rot=0, color=BK)            # wheel axle
    put(m, "18674", 10, 49, 41, rot=0, color=TN)            # ship's wheel round plate z=49..50

    # SLIM STERN FLAGSTAFF & PIRATE BANNER (centered 1x1 round pole via 18674 at z=52..53, lvl=36..52)
    put(m, "3022", 10, 52, 36, rot=0, color=BK)             # flagstaff pedestal z=52..53, x=10..11
    fcur = put(m, "18674", 10, 52, 37, rot=90, color=BK)    # rotated 90 so attached flag streams aft (+Z) with mainmast pennant!
    for _ in range(4):
        fcur = m.attach("3062b", to=_conn(fcur, ("stud", "open"), 0), by=("tube", 0), color=BK)
    # Sleek 1-stud-thin pirate flag streaming aft (+Z) above central lantern
    fb = m.attach("3710", to=_conn(fcur, ("stud", "open"), 0), by=("hole", 0), color=BK)
    m0 = m.attach("3024", to=_conn(fb, ("stud", "open"), 0), by=("hole", 0), color=BK)
    m.attach("3024", to=_conn(fb, ("stud", "open"), 1), by=("hole", 0), color=RD)
    m.attach("3024", to=_conn(fb, ("stud", "open"), 2), by=("hole", 0), color=WH)
    m.attach("3024", to=_conn(fb, ("stud", "open"), 3), by=("hole", 0), color=RD)
    ft = m.attach("3710", to=_conn(m0, ("stud", "open"), 0), by=("hole", 0), color=BK)
    m.attach("6141", to=_conn(ft, ("stud", "open"), 0), by=("tube", 0), color=YL)

    # POOP DECK TAN PLANKING (z=47..53, x=5..16, lvl=36)
    for x in (5, 6, 7, 8, 9, 12, 13, 14, 15, 16):
        run_z(m, TILE_1W, x, 48, 6, 36, TN)                 # 1x6 tan planks along z=48..53
    put(m, "3069b", 10, 47, 36, rot=0, color=TN)            # front center overlook tan tile z=47



def _conn(occ, names, idx=0):
    for n in names:
        c = getattr(occ, n, None)
        if c is not None and len(c) > idx:
            return c[idx]
    raise RuntimeError(f"No connector {names}[{idx}] on {occ}")


def _add_lower_yard(m, zm, lvl, half_arm_len, tile_len):
    """Build a symmetric, tapered bare black lower yard centered on 2x2 mast (x=10..11, z=zm..zm+1)."""
    BK = "black"
    # Center reinforcing plate (lvl) spanning across x=10..11
    if half_arm_len >= 8:
        put(m, "3666", 8, zm, lvl, rot=0, color=BK)         # 1x6 center brace x=8..13
    else:
        put(m, "3710", 9, zm, lvl, rot=0, color=BK)         # 1x4 center brace x=9..12
    put(m, "3023b", 10, zm + 1, lvl, rot=0, color=BK)       # mast back spacer
    # Main yard spar (lvl+1): left arm + center 1x2 + right arm
    arm_pid = {10: "4477", 8: "3460", 6: "3666", 4: "3710"}[half_arm_len]
    put(m, arm_pid, 10 - half_arm_len, zm, lvl + 1, rot=0, color=BK)
    put(m, "3023b", 10, zm, lvl + 1, rot=0, color=BK)
    put(m, arm_pid, 12, zm, lvl + 1, rot=0, color=BK)
    put(m, "3023b", 10, zm + 1, lvl + 1, rot=0, color=BK)   # mast continues on top at lvl+2
    # Smooth tapered cap tiles (lvl+2) on inner arms
    tile_pid = {8: "4162", 6: "6636", 4: "2431"}[tile_len]
    put(m, tile_pid, 10 - tile_len, zm, lvl + 2, rot=0, color=BK)
    put(m, tile_pid, 12, zm, lvl + 2, rot=0, color=BK)


def _add_crows_nest(m, zm, lvl):
    """4x4 plated crow's nest centered on 2x2 mast (x=9..12, z=zm-1..zm+2) at lvl..lvl+4."""
    RB = "reddish brown"
    BK = "black"
    put(m, "3031", 9, zm - 1, lvl, rot=0, color=BK)         # 4x4 black floor plate for crisp trim
    # Perimeter walls (lvl+1..lvl+3)
    put(m, "3010", 9, zm - 1, lvl + 1, rot=0, color=RB)     # front wall
    put(m, "3010", 9, zm + 2, lvl + 1, rot=0, color=RB)     # back wall
    put(m, "3004", 9, zm, lvl + 1, rot=90, color=RB)        # port wall
    put(m, "3004", 12, zm, lvl + 1, rot=90, color=RB)       # stbd wall
    # Black cap tiles (lvl+4)
    put(m, "2431", 9, zm - 1, lvl + 4, rot=0, color=BK)
    put(m, "2431", 9, zm + 2, lvl + 4, rot=0, color=BK)
    put(m, "3069b", 9, zm, lvl + 4, rot=90, color=BK)
    put(m, "3069b", 12, zm, lvl + 4, rot=90, color=BK)


def _add_upper_mast(m, zm, nest_floor_lvl, lower_cnt, upper_cnt, upper_arm_len, has_pennant=False):
    """Centered slim 1x1 round-brick upper mast mounted via 18674 jumper inside crow's nest, with smooth capped bare black upper yard."""
    import inspect
    TN = "tan"
    BK = "black"
    YL = "yellow"
    RD = "red"

    # Place 18674 jumper plate dead-center inside crow's nest floor
    cur = put(m, "18674", 10, zm, nest_floor_lvl + 1, rot=0, color=TN)
    # Stack lower_cnt 1x1 round bricks (3062b) up to upper yard
    for _ in range(lower_cnt):
        cur = m.attach("3062b", to=_conn(cur, ("stud", "open"), 0), by=("tube", 0), color=TN)

    # Upper bare black yard centered on 1x1 mast + smooth black cap tiles on inner arms
    yard_core = m.attach("3623", to=_conn(cur, ("stud", "open"), 0), by=("hole", 1), color=BK)
    arm_pid = {8: "3460", 6: "3666", 4: "3710"}[upper_arm_len]
    left_arm = m.attach(arm_pid, to=_conn(yard_core, ("stud", "open"), 0), by=("hole", upper_arm_len - 1), color=BK)
    right_arm = m.attach(arm_pid, to=_conn(yard_core, ("stud", "open"), 2), by=("hole", 0), color=BK)
    # Cap inner portion of each upper yardarm with sleek black tiles (leaves slim 1-plate tips!)
    cap_map = {8: ("6636", 6), 6: ("2431", 4), 4: ("63864", 3)}
    cap_pid, cap_len = cap_map[upper_arm_len]
    m.attach(cap_pid, to=_conn(left_arm, ("stud", "open"), upper_arm_len - 1), by=("hole", cap_len - 1), color=BK)
    m.attach(cap_pid, to=_conn(right_arm, ("stud", "open"), 0), by=("hole", 0), color=BK)

    # Continue slim upper mast from center stud (stud[1]) of yard_core
    cur = yard_core
    for i in range(upper_cnt):
        cur = m.attach("3062b", to=_conn(cur, ("stud", "open"), 1 if i == 0 else 0), by=("tube", 0), color=TN)

    if has_pennant:
        # Red-and-black top pennant streaming aft (+Z) from mainmast top
        sig = inspect.signature(m.attach).parameters
        rot_kw = next((k for k in ("rotate", "rot", "angle", "rotation", "yaw", "turn", "deg") if k in sig), None)
        kw = {rot_kw: 270} if rot_kw else {}
        p1 = m.attach("3710", to=_conn(cur, ("stud", "open"), 0), by=("hole", 0), color=BK, **kw)
        m.attach("63864", to=_conn(p1, ("stud", "open"), 1), by=("hole", 0), color=RD)
        m.attach("6141", to=_conn(p1, ("stud", "open"), 0), by=("tube", 0), color=YL)
    else:
        m.attach("6141", to=_conn(cur, ("stud", "open"), 0), by=("tube", 0), color=YL)


@section
def three_masts_crows_nests_and_yards(m):
    """Foremast (lvl 28..76), Mainmast (lvl 24..90), Mizzenmast (lvl 28..68) — slim, tapered, no sails."""
    TN = "tan"

    # --- 1. FOREMAST (z=18..19, lvl=28..76) ---
    for lvl in (28, 31, 34, 37, 40):
        put(m, "3941", 10, 18, lvl, rot=0, color=TN)
    _add_lower_yard(m, 18, 43, half_arm_len=8, tile_len=6)  # width 18 (x=2..19)
    for lvl in (45, 48):
        put(m, "3941", 10, 18, lvl, rot=0, color=TN)
    _add_crows_nest(m, 18, 51)
    _add_upper_mast(m, 18, 51, lower_cnt=4, upper_cnt=3, upper_arm_len=6, has_pennant=False)

    # --- 2. MAINMAST (z=34..35, lvl=24..90 — tallest mast!) ---
    for lvl in (24, 27, 30, 33, 36, 39):
        put(m, "3941", 10, 34, lvl, rot=0, color=TN)
    _add_lower_yard(m, 34, 42, half_arm_len=10, tile_len=8) # width 22 (x=0..21)
    for lvl in (44, 47, 50, 53):
        put(m, "3941", 10, 34, lvl, rot=0, color=TN)
    _add_crows_nest(m, 34, 56)
    _add_upper_mast(m, 34, 56, lower_cnt=5, upper_cnt=4, upper_arm_len=8, has_pennant=True)

    # --- 3. MIZZENMAST (z=44..45, lvl=28..68) ---
    for lvl in (28, 31, 34, 37):
        put(m, "3941", 10, 44, lvl, rot=0, color=TN)
    _add_lower_yard(m, 44, 40, half_arm_len=6, tile_len=4)  # width 14 (x=4..17)
    for lvl in (42, 45):
        put(m, "3941", 10, 44, lvl, rot=0, color=TN)
    _add_crows_nest(m, 44, 48)
    _add_upper_mast(m, 44, 48, lower_cnt=3, upper_cnt=2, upper_arm_len=4, has_pennant=False)
