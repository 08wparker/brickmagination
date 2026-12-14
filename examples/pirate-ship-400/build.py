from brickagent import Assembly
from brickmagination.kit import put, footprint

CX = 7  # Ship centerline x=7 (main beam x=2..12 = 11 studs, cannons x=1..13 = 13 studs)

PLATE_PARTS = [
    (8, 8, "41539"), (6, 8, "3036"), (6, 6, "3958"),
    (4, 8, "3035"), (4, 6, "3032"), (4, 4, "3031"),
    (2, 10, "3832"), (2, 8, "3034"), (2, 6, "3795"),
    (2, 4, "3020"), (2, 3, "3021"), (2, 2, "3022"),
    (1, 10, "4477"), (1, 8, "3460"), (1, 6, "3666"),
    (1, 4, "3710"), (1, 3, "3623"), (1, 2, "3023b"), (1, 1, "3024"),
]

BRICK_PARTS = [
    (4, 6, "2356"),
    (2, 10, "3006"), (2, 8, "3007"), (2, 6, "2456"),
    (2, 4, "3001"), (2, 3, "3002"), (2, 2, "3003"),
    (1, 12, "6112"), (1, 10, "6111"), (1, 8, "3008"),
    (1, 6, "3009"), (1, 4, "3010"), (1, 3, "3622"),
    (1, 2, "3004"), (1, 1, "3005"),
]

TILE_PARTS = [
    (4, 4, "1751"), (2, 4, "87079"), (2, 3, "26603"), (2, 2, "3068b"),
    (1, 8, "4162"), (1, 6, "6636"), (1, 4, "2431"),
    (1, 3, "63864"), (1, 2, "3069b"), (1, 1, "3070b"),
]

KIND_MAP = {"plate": PLATE_PARTS, "brick": BRICK_PARTS, "tile": TILE_PARTS}


def _find_part_rot(part, target_w, target_d):
    for rot in (0, 90):
        if footprint(part, rot) == (target_w, target_d):
            return rot
    raise ValueError(f"Part {part} cannot fit ({target_w}, {target_d})")


def fill_rect(m, x0, x1, z0, z1, level, kind="plate", color="black"):
    """Greedily fill inclusive rectangle [x0..x1] x [z0..z1] with largest parts."""
    if x0 > x1 or z0 > z1:
        return
    W = x1 - x0 + 1
    D = z1 - z0 + 1
    grid = [[False] * D for _ in range(W)]
    catalog = KIND_MAP[kind]

    options = []
    for a, b, part in catalog:
        options.append((a * b, a, b, part))
        if a != b:
            options.append((a * b, b, a, part))
    options.sort(key=lambda t: (-t[0], -max(t[1], t[2])))

    for zi in range(D):
        for xi in range(W):
            if grid[xi][zi]:
                continue
            for _, pw, pd, part in options:
                if xi + pw > W or zi + pd > D:
                    continue
                if all(not grid[xi + dx][zi + dz] for dx in range(pw) for dz in range(pd)):
                    rot = _find_part_rot(part, pw, pd)
                    put(m, part, x0 + xi, z0 + zi, level, rot=rot, color=color)
                    for dx in range(pw):
                        for dz in range(pd):
                            grid[xi + dx][zi + dz] = True
                    break


def fill_line_z(m, x, z0, z1, level, kind="plate", color="black"):
    fill_rect(m, x, x, z0, z1, level, kind=kind, color=color)


def fill_line_x(m, x0, x1, z, level, kind="plate", color="black"):
    fill_rect(m, x0, x1, z, z, level, kind=kind, color=color)


def put_slope_both_sides(m, part, port_x, z, level, color):
    """Place slope symmetrically on port (outward -x, rot=270) and starboard (outward +x, rot=90)."""
    w, _ = footprint(part, 270)
    put(m, part, port_x, z, level, rot=270, color=color)
    stbd_x = 2 * CX - port_x - w + 1
    put(m, part, stbd_x, z, level, rot=90, color=color)


def build_mast_seq(m, x, z, start_level, steps):
    """Build a slim 1x1 cylindrical mast:
    'B' = 3062b reddish brown (h=3), 'k' = 6141 black band (h=1),
    'X' = 3623 black 1x3 crossbar (h=1), 'T' = 98138 black cap (h=1).
    """
    lv = start_level
    for tok in steps:
        if tok == "B":
            put(m, "3062b", x, z, lv, color="reddish brown")
            lv += 3
        elif tok == "k":
            put(m, "6141", x, z, lv, color="black")
            lv += 1
        elif tok == "X":
            put(m, "3623", x - 1, z, lv, rot=0, color="black")
            lv += 1
        elif tok == "T":
            put(m, "98138", x, z, lv, color="black")
            lv += 1
    return lv


def build():
    m = Assembly("pirate_ship")

    # =========================================================================
    # 1. TAPERED KEEL (L0..L2, h=3) - Black (narrow 3-stud keel shoe!)
    # =========================================================================
    fill_rect(m, 6, 8, 10, 27, 0, kind="brick", color="black")
    put(m, "3665a", 7, 8, 0, rot=0, color="black")
    put(m, "3665a", 7, 28, 0, rot=180, color="black")

    # =========================================================================
    # 2. LOWER HULL TIER 1 (L3..L5, h=3) - Reddish Brown (flares 3 -> 7)
    # =========================================================================
    for z in range(10, 28, 2):
        put_slope_both_sides(m, "3747b", 4, z, 3, color="reddish brown")
    fill_line_z(m, 7, 9, 28, 3, kind="brick", color="reddish brown")
    put_slope_both_sides(m, "3665a", 5, 9, 3, color="reddish brown")
    put(m, "3665a", 7, 7, 3, rot=0, color="reddish brown")
    put_slope_both_sides(m, "3665a", 5, 28, 3, color="reddish brown")
    put(m, "3665a", 7, 29, 3, rot=180, color="black")

    # =========================================================================
    # 3. LOWER HULL TIE-PLATE (L6, h=1) - Reddish Brown (large plates!)
    # =========================================================================
    fill_rect(m, 4, 10, 10, 27, 6, kind="plate", color="reddish brown")
    fill_rect(m, 5, 9, 9, 9, 6, kind="plate", color="reddish brown")
    fill_rect(m, 6, 8, 8, 8, 6, kind="plate", color="reddish brown")
    put(m, "3024", 7, 7, 6, color="reddish brown")
    fill_rect(m, 5, 9, 28, 28, 6, kind="plate", color="reddish brown")
    fill_rect(m, 6, 8, 29, 29, 6, kind="plate", color="reddish brown")
    put(m, "3024", 7, 30, 6, color="black")

    # =========================================================================
    # 4. LOWER HULL TIER 2 (L7..L9, h=3) - Reddish Brown (flares 7 -> 11)
    # =========================================================================
    for z in range(10, 28, 2):
        put_slope_both_sides(m, "3747b", 2, z, 7, color="reddish brown")
    put(m, "3001", 5, 18, 7, rot=0, color="reddish brown")
    put_slope_both_sides(m, "3665a", 4, 9, 7, color="reddish brown")
    fill_line_x(m, 6, 8, 9, 7, kind="brick", color="reddish brown")
    put_slope_both_sides(m, "3665a", 5, 8, 7, color="reddish brown")
    put(m, "3005", 7, 8, 7, color="reddish brown")
    put(m, "3665a", 7, 6, 7, rot=0, color="reddish brown")
    put_slope_both_sides(m, "3665a", 4, 28, 7, color="reddish brown")
    fill_line_x(m, 6, 8, 28, 7, kind="brick", color="reddish brown")
    put_slope_both_sides(m, "3665a", 5, 29, 7, color="reddish brown")
    put(m, "3005", 7, 29, 7, color="reddish brown")
    put(m, "3005", 7, 30, 7, color="black")

    # =========================================================================
    # 5. GUN DECK FLOOR (L10) & MID HULL (L11..L17) - Black + Yellow Stripe
    # =========================================================================
    fill_rect(m, 2, 12, 10, 27, 10, kind="plate", color="black")
    fill_rect(m, 4, 10, 9, 9, 10, kind="plate", color="black")
    fill_rect(m, 5, 9, 8, 8, 10, kind="plate", color="black")
    fill_rect(m, 6, 8, 7, 7, 10, kind="plate", color="black")
    put(m, "3024", 7, 6, 10, color="black")
    fill_rect(m, 4, 10, 28, 28, 10, kind="plate", color="black")
    fill_rect(m, 5, 9, 29, 29, 10, kind="plate", color="black")
    fill_line_x(m, 6, 8, 30, 10, kind="plate", color="black")

    # --- L11..13: Mid Hull Lower Black Wall ---
    fill_line_z(m, 2, 10, 27, 11, kind="brick", color="black")
    fill_line_z(m, 12, 10, 27, 11, kind="brick", color="black")
    fill_line_z(m, 3, 12, 25, 11, kind="brick", color="reddish brown")
    fill_line_z(m, 11, 12, 25, 11, kind="brick", color="reddish brown")
    # Bow stepped walls
    put(m, "3004", 4, 9, 11, rot=0, color="black")
    put(m, "3004", 9, 9, 11, rot=0, color="black")
    put(m, "3004", 5, 8, 11, rot=0, color="black")
    put(m, "3004", 8, 8, 11, rot=0, color="black")
    put(m, "3622", 6, 7, 11, rot=0, color="black")
    put(m, "3665a", 7, 5, 11, rot=0, color="black")
    # Stern stepped walls
    put(m, "3004", 4, 28, 11, rot=0, color="black")
    put(m, "3004", 9, 28, 11, rot=0, color="black")
    put(m, "3004", 5, 29, 11, rot=0, color="black")
    put(m, "3004", 8, 29, 11, rot=0, color="black")
    put(m, "3622", 6, 30, 11, rot=0, color="black")
    # Internal deck support bulkheads (z=10 & z=18)
    fill_line_x(m, 3, 11, 10, 11, kind="brick", color="black")
    fill_line_x(m, 4, 10, 18, 11, kind="brick", color="black")

    # --- L14: Yellow Accent Stripe + Red Gun Sills + Carriage Ledges ---
    GUN_Z = [12, 16, 20, 24]
    for x_side in (2, 12):
        for z0, z1 in [(10, 11), (13, 15), (17, 19), (21, 23), (25, 27)]:
            fill_line_z(m, x_side, z0, z1, 14, kind="plate", color="yellow")
        for gz in GUN_Z:
            put(m, "3024", x_side, gz, 14, color="red")
    fill_line_z(m, 3, 12, 25, 14, kind="plate", color="reddish brown")
    fill_line_z(m, 11, 12, 25, 14, kind="plate", color="reddish brown")
    # Yellow stripe bow
    put(m, "3023b", 3, 9, 14, rot=0, color="yellow")
    put(m, "3023b", 10, 9, 14, rot=0, color="yellow")
    put(m, "3023b", 4, 8, 14, rot=0, color="yellow")
    put(m, "3023b", 9, 8, 14, rot=0, color="yellow")
    put(m, "3023b", 5, 7, 14, rot=0, color="yellow")
    put(m, "3023b", 8, 7, 14, rot=0, color="yellow")
    put(m, "3023b", 7, 5, 14, rot=90, color="yellow")
    # Yellow stripe stern
    put(m, "3023b", 3, 28, 14, rot=0, color="yellow")
    put(m, "3023b", 10, 28, 14, rot=0, color="yellow")
    put(m, "3023b", 4, 29, 14, rot=0, color="yellow")
    put(m, "3023b", 9, 29, 14, rot=0, color="yellow")
    fill_line_x(m, 5, 9, 30, 14, kind="plate", color="yellow")
    # Internal bulkhead tie plates
    fill_line_x(m, 3, 11, 10, 14, kind="plate", color="black")
    fill_line_x(m, 4, 10, 18, 14, kind="plate", color="black")

    # --- L15..17: Gun Port Wall + 8 Cannons + Overhanging Stern Base ---
    for x_side in (2, 12):
        for z0, z1 in [(10, 11), (13, 15), (17, 19), (21, 23), (25, 27)]:
            fill_line_z(m, x_side, z0, z1, 15, kind="brick", color="black")
    for gz in GUN_Z:
        put(m, "3623", 1, gz, 15, rot=0, color="dark bluish gray")
        put(m, "63864", 1, gz, 16, rot=0, color="dark bluish gray")
        put(m, "3623", 11, gz, 15, rot=0, color="dark bluish gray")
        put(m, "63864", 11, gz, 16, rot=0, color="dark bluish gray")
    # Bow upper hull + yellow figurehead prow ornament
    put(m, "3004", 3, 9, 15, rot=0, color="black")
    put(m, "3004", 10, 9, 15, rot=0, color="black")
    put(m, "3004", 4, 8, 15, rot=0, color="black")
    put(m, "3004", 9, 8, 15, rot=0, color="black")
    put(m, "3004", 5, 7, 15, rot=0, color="black")
    put(m, "3004", 8, 7, 15, rot=0, color="black")
    put(m, "3665a", 7, 4, 15, rot=0, color="yellow")
    put(m, "3005", 7, 6, 15, color="black")
    # Stern upper hull + overhanging gallery tier 1
    put(m, "3004", 3, 28, 15, rot=0, color="black")
    put(m, "3004", 10, 28, 15, rot=0, color="black")
    put_slope_both_sides(m, "3665a", 3, 29, 15, color="black")
    put(m, "3660b", 5, 30, 15, rot=180, color="black")
    put(m, "3665a", 7, 30, 15, rot=180, color="black")
    put(m, "3660b", 8, 30, 15, rot=180, color="black")
    # Internal deck support beams
    fill_line_x(m, 3, 11, 10, 15, kind="brick", color="black")
    fill_line_x(m, 3, 11, 18, 15, kind="brick", color="black")

    # =========================================================================
    # 6. MAIN DECK FLOOR (L18) & DECK DETAILS (L19+)
    # =========================================================================
    fill_line_z(m, 2, 10, 27, 18, kind="plate", color="black")
    fill_line_z(m, 12, 10, 27, 18, kind="plate", color="black")
    fill_rect(m, 3, 11, 11, 26, 18, kind="plate", color="tan")

    # Smooth bow-shoulder transition slopes at (2, 10) and (12, 10)
    put(m, "54200", 2, 10, 19, rot=0, color="black")
    put(m, "54200", 12, 10, 19, rot=0, color="black")

    # Main Deck Bulwark Railings (z=11..25, open balusters!)
    RAIL_POSTS_Z = [11, 14, 18, 22, 25]
    for x_side in (2, 12):
        for pz in RAIL_POSTS_Z:
            put(m, "3005", x_side, pz, 19, color="black")
        for z0, z1 in [(12, 13), (15, 17), (19, 21), (23, 24)]:
            fill_line_z(m, x_side, z0, z1, 19, kind="plate", color="reddish brown")
        fill_line_z(m, x_side, 11, 25, 22, kind="plate", color="reddish brown")
        fill_line_z(m, x_side, 11, 25, 23, kind="tile", color="black")

    # Main Deck Plank Tiles & Details
    for x_side in (4, 10):
        put(m, "2431", x_side, 14, 19, rot=90, color="reddish brown")
        put(m, "63864", x_side, 20, 19, rot=90, color="tan")

    # Central Cargo Hatch Grate (z=15..17, x=6..8)
    fill_line_x(m, 6, 8, 15, 19, kind="plate", color="reddish brown")
    fill_line_x(m, 6, 8, 17, 19, kind="plate", color="reddish brown")
    put(m, "3623", 6, 16, 19, rot=0, color="black")
    put(m, "63864", 6, 15, 20, rot=0, color="dark bluish gray")
    put(m, "63864", 6, 17, 20, rot=0, color="dark bluish gray")
    put(m, "3070b", 7, 16, 20, color="dark bluish gray")

    # Capstan (centered at x=7, z=23)
    put(m, "6141", 7, 23, 19, color="black")
    put(m, "3062b", 7, 23, 20, color="reddish brown")
    put(m, "3623", 6, 23, 23, rot=0, color="dark bluish gray")
    put(m, "98138", 7, 23, 24, color="black")

    # Cargo Crates & Barrel
    put(m, "3004", 3, 18, 19, rot=90, color="reddish brown")
    put(m, "3069b", 3, 18, 22, rot=90, color="tan")
    put(m, "3004", 11, 15, 19, rot=90, color="reddish brown")
    put(m, "3069b", 11, 15, 22, rot=90, color="tan")
    put(m, "3062b", 11, 18, 19, color="dark bluish gray")
    put(m, "98138", 11, 18, 22, color="reddish brown")

    # Stepped stairs to Forecastle & Stern
    for sx in (4, 10):
        put(m, "3023b", sx, 11, 19, rot=90, color="reddish brown")
    for sx in (3, 11):
        put(m, "3024", sx, 24, 19, color="reddish brown")
        put(m, "3005", sx, 25, 19, color="reddish brown")

    # =========================================================================
    # 7. RAISED FORECASTLE (L18..25, z=4..10) & STEEPER ANGLED BOWSPRIT (z=0..6)
    # =========================================================================
    fill_line_x(m, 3, 11, 10, 18, kind="brick", color="reddish brown")
    put(m, "3004", 3, 9, 18, rot=0, color="black")
    put(m, "3004", 10, 9, 18, rot=0, color="black")
    put(m, "3004", 4, 8, 18, rot=0, color="black")
    put(m, "3004", 9, 8, 18, rot=0, color="black")
    put(m, "3004", 5, 7, 18, rot=0, color="black")
    put(m, "3004", 8, 7, 18, rot=0, color="black")
    put(m, "3004", 7, 5, 18, rot=90, color="black")
    put(m, "54200", 7, 4, 18, rot=0, color="white")

    # Forecastle Deck Floor at L21: BLACK exterior perimeter, TAN deck inside!
    fill_rect(m, 5, 9, 8, 10, 21, kind="plate", color="tan")
    put(m, "3022", 3, 9, 21, color="black")
    put(m, "3022", 10, 9, 21, color="black")
    put(m, "3024", 4, 8, 21, color="black")
    put(m, "3024", 10, 8, 21, color="black")
    fill_line_x(m, 5, 9, 7, 21, kind="plate", color="black")
    fill_line_x(m, 6, 8, 6, 21, kind="plate", color="black")
    put(m, "3024", 7, 5, 21, color="black")

    # Raised Forecastle Bulwarks (L22..25 — 2 plates higher than midship rail!)
    put(m, "3004", 3, 9, 22, rot=90, color="reddish brown")
    put(m, "3004", 11, 9, 22, rot=90, color="reddish brown")
    put(m, "3069b", 3, 9, 25, rot=90, color="black")
    put(m, "3069b", 11, 9, 25, rot=90, color="black")
    for px, z in [(4, 8), (5, 7), (6, 6)]:
        put(m, "3024", px, z, 22, color="reddish brown")
        put(m, "3024", 2 * CX - px, z, 22, color="reddish brown")
        put(m, "54200", px, z, 23, rot=0, color="black")
        put(m, "54200", 2 * CX - px, z, 23, rot=0, color="black")

    # Proud Steeper Angled Bowsprit Stub (centerline x=7, z=0..6, rising L22..28!)
    put(m, "3023b", 7, 5, 22, rot=90, color="black")
    put(m, "3023b", 7, 4, 23, rot=90, color="black")
    put(m, "3023b", 7, 3, 24, rot=90, color="reddish brown")
    put(m, "3023b", 7, 2, 25, rot=90, color="black")
    put(m, "3023b", 7, 1, 26, rot=90, color="reddish brown")
    put(m, "3623", 6, 2, 27, rot=0, color="black")
    put(m, "3023b", 7, 0, 27, rot=90, color="black")
    put(m, "3070b", 7, 0, 28, color="yellow")

    # =========================================================================
    # 8. GRAND MULTI-LEVEL STERN: CAPTAIN'S CABIN (L18..25, z=26..32, width 9!)
    # =========================================================================
    fill_rect(m, 3, 11, 27, 30, 18, kind="plate", color="black")
    fill_line_x(m, 4, 10, 31, 18, kind="plate", color="black")
    put(m, "3069b", 2, 26, 19, rot=90, color="black")
    put(m, "3069b", 12, 26, 19, rot=90, color="black")

    # L19..21: Straight Grand Cabin Lower Walls + Overhanging Gallery to z=32!
    fill_line_z(m, 3, 26, 30, 19, kind="brick", color="reddish brown")
    fill_line_z(m, 11, 26, 30, 19, kind="brick", color="reddish brown")
    put(m, "3004", 4, 26, 19, rot=0, color="reddish brown")
    fill_line_x(m, 6, 8, 26, 19, kind="brick", color="black")
    put(m, "3004", 9, 26, 19, rot=0, color="reddish brown")
    # Overhanging stern gallery inverted slopes (z=31..32, x=4..10)
    put(m, "3660b", 4, 31, 19, rot=180, color="reddish brown")
    put(m, "3660b", 6, 31, 19, rot=180, color="reddish brown")
    put(m, "3665a", 8, 31, 19, rot=180, color="reddish brown")
    put(m, "3660b", 9, 31, 19, rot=180, color="reddish brown")

    # L22: Continuous Yellow Trim Band wrapping entire Captain's Cabin
    fill_line_z(m, 3, 26, 30, 22, kind="plate", color="yellow")
    fill_line_z(m, 11, 26, 30, 22, kind="plate", color="yellow")
    fill_line_x(m, 4, 10, 26, 22, kind="plate", color="yellow")
    put(m, "3023b", 3, 31, 22, rot=0, color="yellow")
    put(m, "3023b", 10, 31, 22, rot=0, color="yellow")
    fill_line_x(m, 4, 10, 32, 22, kind="plate", color="yellow")

    # L23..25: Cabin Window Band (Side Windows + 3 Grand Rear Stern Windows!)
    for x_side in (3, 11):
        put(m, "3005", x_side, 26, 23, color="black")
        put(m, "3005", x_side, 27, 23, color="white")
        put(m, "3005", x_side, 28, 23, color="black")
        put(m, "3005", x_side, 29, 23, color="white")
        put(m, "3005", x_side, 30, 23, color="black")
        put(m, "3005", x_side, 31, 23, color="light bluish gray")
    for wx in (4, 6, 8, 10):
        put(m, "3005", wx, 32, 23, color="black")
    for wx in (5, 7, 9):
        put(m, "3005", wx, 32, 23, color="white")
    put(m, "3005", 4, 26, 23, color="reddish brown")
    put(m, "3005", 5, 26, 23, color="white")
    fill_line_x(m, 6, 8, 26, 23, kind="brick", color="reddish brown")
    put(m, "3005", 9, 26, 23, color="white")
    put(m, "3005", 10, 26, 23, color="reddish brown")

    # =========================================================================
    # 9. POOP DECK (L26..32, z=26..32) + HELM WHEEL + STERN CROWN & LANTERN
    # =========================================================================
    # Full 4-sided YELLOW cornice framing cabin roof + TAN poop deck inside!
    fill_line_z(m, 3, 26, 31, 26, kind="plate", color="yellow")
    fill_line_z(m, 11, 26, 31, 26, kind="plate", color="yellow")
    fill_line_x(m, 4, 10, 26, 26, kind="plate", color="yellow")
    fill_line_x(m, 4, 10, 32, 26, kind="plate", color="yellow")
    fill_rect(m, 4, 10, 27, 31, 26, kind="plate", color="tan")

    # Poop Deck Side Railings (L27..31)
    for x_side in (3, 11):
        for pz in (26, 29, 31):
            put(m, "3005", x_side, pz, 27, color="black")
        put(m, "3023b", x_side, 27, 27, rot=90, color="reddish brown")
        put(m, "3024", x_side, 30, 27, color="reddish brown")
        fill_line_z(m, x_side, 26, 31, 30, kind="plate", color="reddish brown")
        fill_line_z(m, x_side, 26, 31, 31, kind="tile", color="black")
    # Rear Stern Arched Taffrail & Crown (z=31..32, x=4..10; 1x2 corners lock z=31 tan floor!)
    put(m, "3004", 4, 31, 27, rot=90, color="black")
    put(m, "3004", 10, 31, 27, rot=90, color="black")
    put(m, "3070b", 4, 31, 30, color="black")
    put(m, "3070b", 10, 31, 30, color="black")
    fill_line_x(m, 5, 9, 32, 27, kind="brick", color="reddish brown")
    fill_line_x(m, 4, 10, 32, 30, kind="plate", color="yellow")
    fill_line_x(m, 5, 9, 32, 31, kind="plate", color="black")
    put(m, "3070b", 4, 32, 31, color="black")
    put(m, "3070b", 10, 32, 31, color="black")
    put(m, "3069b", 5, 32, 32, rot=0, color="reddish brown")
    put(m, "3069b", 8, 32, 32, rot=0, color="reddish brown")
    # Front poop deck balcony rail (2x2 corner blocks lock z=27..30 tan floor to z=26 yellow cornice!)
    put(m, "3003", 4, 26, 27, color="reddish brown")
    put(m, "3003", 9, 26, 27, color="reddish brown")
    put(m, "3068b", 4, 26, 30, color="black")
    put(m, "3068b", 9, 26, 30, color="black")

    # Stern Lantern (centered at x=7, z=32, L32..36)
    put(m, "3062b", 7, 32, 32, color="yellow")
    put(m, "6141", 7, 32, 35, color="black")
    put(m, "98138", 7, 32, 36, color="black")

    # Ship's Wheel / Helm (centered at x=7, z=27 on poop deck)
    put(m, "3005", 7, 27, 27, color="reddish brown")
    put(m, "3623", 6, 27, 30, rot=0, color="black")
    put(m, "6141", 7, 27, 31, color="yellow")
    put(m, "3069b", 5, 28, 27, rot=90, color="reddish brown")
    put(m, "3069b", 9, 28, 27, rot=90, color="reddish brown")

    # =========================================================================
    # 10. THREE SLIM MAST STUBS (Strictly 1-stud wide cylindrical masts on x=7!)
    #     Staggered galleon heights: Foremast L43, Mainmast L49, Mizzenmast L42!
    # =========================================================================
    # --- Foremast (x=7, z=12, L19..43) ---
    put(m, "3623", 6, 12, 19, rot=0, color="black")
    build_mast_seq(m, 7, 12, 20, "BBkBBBXBT")

    # --- Mainmast (x=7, z=20, L19..49 - tallest, with crow's nest & yardarm!) ---
    put(m, "3623", 6, 20, 19, rot=0, color="black")
    lv = build_mast_seq(m, 7, 20, 20, "BBkBBkB")
    # Connected 3x3 crow's nest / fighting top at L37..38
    put(m, "3021", 6, 19, lv, rot=0, color="black")
    put(m, "3623", 6, 21, lv, rot=0, color="black")
    put(m, "3623", 6, 19, lv + 1, rot=90, color="reddish brown")
    put(m, "3623", 8, 19, lv + 1, rot=90, color="reddish brown")
    # Upper topmast stub L38..49 (with crossbar at L41!)
    build_mast_seq(m, 7, 20, lv + 1, "BXBBT")

    # --- Mizzenmast (x=7, z=30, on poop deck L27..42) ---
    put(m, "3623", 6, 30, 27, rot=0, color="black")
    build_mast_seq(m, 7, 30, 28, "BBBXBT")

    return m
