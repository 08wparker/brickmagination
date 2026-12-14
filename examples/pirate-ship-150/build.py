from brickagent import Assembly
from brickmagination.kit import put, footprint


def put_wh(m, part, x, z, level, w, d, color):
    """Place a symmetric brick/plate/tile covering (w, d) by choosing rot=0 or 90."""
    w0, d0 = footprint(part, 0)
    if (w0, d0) == (w, d):
        return put(m, part, x, z, level, rot=0, color=color)
    w90, d90 = footprint(part, 90)
    if (w90, d90) == (w, d):
        return put(m, part, x, z, level, rot=90, color=color)
    raise ValueError(f"Part {part} cannot cover ({w}, {d}); rot0=({w0},{d0}), rot90=({w90},{d90})")


def build():
    m = Assembly("pirate_ship")

    # =========================================================
    # 1. KEEL & LOWER HULL (levels 0..6, black)
    # =========================================================
    # Level 0: flat keel plates (x=2..5, z=7..20 -> 4x14)
    put_wh(m, "3035", 2, 7, 0, 4, 8, "black")   # z=7..14
    put_wh(m, "3032", 2, 15, 0, 4, 6, "black")  # z=15..20

    # --- Levels 1..3: First flare (width 4 -> width 6) + bow & stern rakes ---
    # Bow rake at z=5..7 (x=2..5): two 3747b (3x2 inverted 33 slope)
    put(m, "3747b", 2, 5, 1, rot=0, color="black")  # x=2..3, z=5..7
    put(m, "3747b", 4, 5, 1, rot=0, color="black")  # x=4..5, z=5..7

    # Center core z=8..19 (x=3..4)
    put_wh(m, "3007", 3, 8, 1, 2, 8, "black")   # z=8..15
    put_wh(m, "3001", 3, 16, 1, 2, 4, "black")  # z=16..19

    # Side inverted 45 slopes 2x2 (3660b) z=8..19 (6 pairs = 12)
    for z in range(8, 20, 2):
        put(m, "3660b", 1, z, 1, rot=270, color="black")  # x=1..2
        put(m, "3660b", 5, z, 1, rot=90, color="black")   # x=5..6

    # Stern rake at z=20..22 (x=2..5): two 3747b
    put(m, "3747b", 2, 20, 1, rot=180, color="black")  # x=2..3, z=20..22
    put(m, "3747b", 4, 20, 1, rot=180, color="black")  # x=4..5, z=20..22

    # --- Levels 4..6: Second flare (width 6 -> width 8) + bow & stern steps ---
    # Bow step at z=3..5 (x=3..4): 3747b (reddish brown) raking forward from z=5 to z=3
    put(m, "3747b", 3, 3, 4, rot=0, color="reddish brown")  # x=3..4, z=3..5
    # Bow side-cheeks at z=5 (x=2 and x=5) resting on the level 1..3 3747b below
    put(m, "3005", 2, 5, 4, color="black")
    put(m, "3005", 5, 5, 4, color="black")
    # Bow shoulders at z=6..7 (x=2..5 -> flare to x=1..6)
    put(m, "3660b", 1, 6, 4, rot=270, color="black")   # x=1..2, z=6..7
    put(m, "3660b", 5, 6, 4, rot=90, color="black")    # x=5..6, z=6..7
    put_wh(m, "3003", 3, 6, 4, 2, 2, "black")          # x=3..4, z=6..7

    # Midship & aft flare from x=1..6 to x=0..7 along z=8..19
    for z in range(8, 20, 2):
        put(m, "3660b", 0, z, 4, rot=270, color="black")  # x=0..1
        put(m, "3660b", 6, z, 4, rot=90, color="black")   # x=6..7

    # Solid inner hull tie-bricks at levels 4..6 (x=2..5, z=8..19)
    put_wh(m, "2356", 2, 8, 4, 4, 6, "black")   # x=2..5, z=8..13
    put_wh(m, "2356", 2, 14, 4, 4, 6, "black")  # x=2..5, z=14..19

    # Stern flare at z=20..21 (x=1..6) and overhang to z=22..23
    put(m, "3660b", 1, 20, 4, rot=270, color="black")  # x=1..2, z=20..21
    put(m, "3660b", 5, 20, 4, rot=90, color="black")   # x=5..6, z=20..21
    put_wh(m, "3003", 3, 20, 4, 2, 2, "black")         # x=3..4, z=20..21
    # Stern overhang at z=22..23 (x=2..5)
    put(m, "3660b", 2, 22, 4, rot=180, color="black")  # x=2..3, z=22..23
    put(m, "3660b", 4, 22, 4, rot=180, color="black")  # x=4..5, z=22..23

    # =========================================================
    # 2. MAIN DECK & YELLOW TRIM STRIPE (level 7, h=1)
    # =========================================================
    # Main deck (tan) x=1..6, z=8..16
    put_wh(m, "3036", 1, 8, 7, 6, 8, "tan")   # x=1..6, z=8..15
    put_wh(m, "3666", 1, 16, 7, 6, 1, "tan")  # x=1..6, z=16

    # Stern cabin floor (x=1..6, z=17..22)
    put_wh(m, "3958", 1, 17, 7, 6, 6, "black")

    # Outer yellow stripe at level 7
    put_wh(m, "3460", 0, 8, 7, 1, 8, "yellow")   # x=0, z=8..15
    put_wh(m, "3460", 7, 8, 7, 1, 8, "yellow")   # x=7, z=8..15
    put_wh(m, "3460", 0, 16, 7, 1, 8, "yellow")  # x=0, z=16..23
    put_wh(m, "3460", 7, 16, 7, 1, 8, "yellow")  # x=7, z=16..23
    put_wh(m, "3666", 1, 23, 7, 6, 1, "yellow")  # rear transom z=23

    # Bow deck & trim at level 7 (z=3..7)
    put_wh(m, "3020", 2, 6, 7, 4, 2, "tan")            # x=2..5, z=6..7
    put_wh(m, "3023b", 1, 6, 7, 1, 2, "yellow")        # x=1, z=6..7
    put_wh(m, "3023b", 6, 6, 7, 1, 2, "yellow")        # x=6, z=6..7
    put_wh(m, "3022", 3, 4, 7, 2, 2, "reddish brown")  # x=3..4, z=4..5
    put_wh(m, "3024", 2, 5, 7, 1, 1, "yellow")         # x=2, z=5
    put_wh(m, "3024", 5, 5, 7, 1, 1, "yellow")         # x=5, z=5
    put_wh(m, "3023b", 3, 3, 7, 2, 1, "yellow")        # golden figurehead accent z=3

    # =========================================================
    # 3. SHAPED BOW & UPWARD-RAKING BOWSPRIT (z=0..7, levels 8..15)
    # =========================================================
    # Prow side bulwarks at levels 8..10
    put_wh(m, "3004", 1, 6, 8, 1, 2, "reddish brown")
    put_wh(m, "3004", 6, 6, 8, 1, 2, "reddish brown")
    put_wh(m, "3005", 2, 5, 8, 1, 1, "reddish brown")
    put_wh(m, "3005", 5, 5, 8, 1, 1, "reddish brown")
    # Prow center stem (z=5) + forward-raking inverted 33 slope (z=2..4)
    put_wh(m, "3004", 3, 5, 8, 2, 1, "reddish brown")       # x=3..4, z=5
    put(m, "3747b", 3, 2, 8, rot=0, color="reddish brown")  # x=3..4, z=2..4 (rakes over golden figurehead at z=3!)

    # Stepped upward-raking bowsprit (levels 11..15, z=5 -> z=0)
    put_wh(m, "3069b", 3, 5, 11, 2, 1, "black")             # prow cap z=5, lvl 11
    put_wh(m, "3020", 3, 1, 11, 2, 4, "reddish brown")      # lower spar z=1..4, lvl 11
    put_wh(m, "3069b", 3, 4, 12, 2, 1, "reddish brown")     # z=4, lvl 12
    put_wh(m, "3069b", 3, 3, 12, 2, 1, "black")             # iron band z=3, lvl 12
    put_wh(m, "3021", 3, 0, 12, 2, 3, "reddish brown")      # upper spar z=0..2, lvl 12
    put_wh(m, "3069b", 3, 2, 13, 2, 1, "reddish brown")     # z=2, lvl 13
    put_wh(m, "3069b", 3, 1, 13, 2, 1, "black")             # iron band z=1, lvl 13
    put(m, "85984", 3, 0, 13, rot=180, color="reddish brown")  # upward-pointing tip z=0, lvl 13..14

    # Bow railing tiles at level 11 (z=5..7)
    put_wh(m, "3069b", 1, 6, 11, 1, 2, "black")
    put_wh(m, "3069b", 6, 6, 11, 1, 2, "black")
    put_wh(m, "3070b", 2, 5, 11, 1, 1, "black")
    put_wh(m, "3070b", 5, 5, 11, 1, 1, "black")

    # =========================================================
    # 4. UPPER HULL WALLS & DECK RAILINGS (midships z=8..16, levels 8..12)
    # =========================================================
    for x in (0, 7):
        put_wh(m, "3004", x, 8, 8, 1, 2, "reddish brown")   # z=8..9
        # Gunport 1 at z=10: framed round dark bluish gray cannon port
        put(m, "3024", x, 10, 8, color="reddish brown")
        put(m, "6141", x, 10, 9, color="dark bluish gray")
        put(m, "3024", x, 10, 10, color="reddish brown")
        put_wh(m, "3622", x, 11, 8, 1, 3, "reddish brown")  # z=11..13
        # Gunport 2 at z=14: framed round dark bluish gray cannon port
        put(m, "3024", x, 14, 8, color="reddish brown")
        put(m, "6141", x, 14, 9, color="dark bluish gray")
        put(m, "3024", x, 14, 10, color="reddish brown")
        put_wh(m, "3004", x, 15, 8, 1, 2, "reddish brown")  # z=15..16

    # Railing top cap at level 11 (h=1)
    for x in (0, 7):
        put_wh(m, "4162", x, 8, 11, 1, 8, "black")    # z=8..15
        put_wh(m, "3070b", x, 16, 11, 1, 1, "black")  # z=16

    # Central cargo grate on main deck (z=11..12, x=3..4, levels 8..9)
    put_wh(m, "3022", 3, 11, 8, 2, 2, "dark bluish gray")
    put_wh(m, "3069b", 3, 11, 9, 2, 1, "black")
    put_wh(m, "3069b", 3, 12, 9, 2, 1, "dark bluish gray")

    # =========================================================
    # 5. STERN CABIN (z=17..23, x=0..7, levels 8..14)
    # =========================================================
    # Lower cabin walls (levels 8..10, h=3)
    put_wh(m, "3622", 0, 17, 8, 3, 1, "reddish brown")  # x=0..2, z=17
    put_wh(m, "3004", 3, 17, 8, 2, 1, "black")          # cabin door x=3..4, z=17
    put_wh(m, "3622", 5, 17, 8, 3, 1, "reddish brown")  # x=5..7, z=17

    put_wh(m, "3009", 0, 18, 8, 1, 6, "reddish brown")  # x=0, z=18..23
    put_wh(m, "3009", 7, 18, 8, 1, 6, "reddish brown")  # x=7, z=18..23
    put_wh(m, "2456", 1, 22, 8, 6, 2, "reddish brown")  # x=1..6, z=22..23

    # Cabin trim / window sill layer (level 11, h=1, black) - solid tie plate!
    put_wh(m, "3036", 0, 17, 11, 8, 6, "black")         # x=0..7, z=17..22
    put_wh(m, "3460", 0, 23, 11, 8, 1, "black")         # x=0..7, z=23

    # Cabin window level (levels 12..14, h=3)
    put_wh(m, "3008", 0, 17, 12, 8, 1, "reddish brown")

    # Side walls: symmetrical black window frames + glowing yellow panes
    for x in (0, 7):
        put_wh(m, "3005", x, 18, 12, 1, 1, "black")
        put_wh(m, "3005", x, 19, 12, 1, 1, "yellow")
        put_wh(m, "3005", x, 20, 12, 1, 1, "black")
        put_wh(m, "3005", x, 21, 12, 1, 1, "yellow")
        put_wh(m, "3005", x, 22, 12, 1, 1, "black")
    # Solid interior window backing
    put_wh(m, "3010", 1, 18, 12, 1, 4, "black")
    put_wh(m, "3010", 6, 18, 12, 1, 4, "black")

    # Rear transom z=23 (x=0..7): 3 yellow windows framed by brown corners & black mullions
    put_wh(m, "3005", 0, 23, 12, 1, 1, "reddish brown")
    put_wh(m, "3005", 1, 23, 12, 1, 1, "yellow")
    put_wh(m, "3005", 2, 23, 12, 1, 1, "black")
    put_wh(m, "3004", 3, 23, 12, 2, 1, "yellow")
    put_wh(m, "3005", 5, 23, 12, 1, 1, "black")
    put_wh(m, "3005", 6, 23, 12, 1, 1, "yellow")
    put_wh(m, "3005", 7, 23, 12, 1, 1, "reddish brown")
    put_wh(m, "3009", 1, 22, 12, 6, 1, "black")

    # =========================================================
    # 6. POOP DECK & STERN RAILING (z=17..23, levels 15..21)
    # =========================================================
    put_wh(m, "3036", 0, 17, 15, 8, 6, "tan")
    put_wh(m, "3460", 0, 23, 15, 8, 1, "tan")

    put_wh(m, "3666", 0, 17, 16, 1, 6, "reddish brown")
    put_wh(m, "3666", 7, 17, 16, 1, 6, "reddish brown")
    put_wh(m, "3460", 0, 23, 16, 8, 1, "reddish brown")
    put_wh(m, "3023b", 1, 17, 16, 2, 1, "reddish brown")
    put_wh(m, "3023b", 5, 17, 16, 2, 1, "reddish brown")

    put_wh(m, "6636", 0, 17, 17, 1, 6, "black")
    put_wh(m, "6636", 7, 17, 17, 1, 6, "black")
    put_wh(m, "3069b", 1, 17, 17, 2, 1, "black")
    put_wh(m, "3069b", 5, 17, 17, 2, 1, "black")
    put_wh(m, "3069b", 1, 23, 17, 2, 1, "black")
    put_wh(m, "3069b", 5, 23, 17, 2, 1, "black")

    put(m, "54200", 0, 23, 17, rot=0, color="black")
    put(m, "54200", 7, 23, 17, rot=0, color="black")

    # Central stern lantern (z=23, x=3..4, sleek 2-plate glowing glass + black base & cap)
    put_wh(m, "3023b", 3, 23, 17, 2, 1, "black")
    put_wh(m, "3023b", 3, 23, 18, 2, 1, "yellow")
    put_wh(m, "3023b", 3, 23, 19, 2, 1, "yellow")
    put_wh(m, "3069b", 3, 23, 20, 2, 1, "black")

    # =========================================================
    # 7. FOREMAST & MAINMAST STUBS (levels 8..21 and 8..24)
    # =========================================================
    # Foremast stub at x=3..4, z=8..9 (height 13 plates: 8..21)
    put(m, "3941", 3, 8, 8, color="reddish brown")
    put(m, "18674", 3, 8, 11, color="black")
    put(m, "3941", 3, 8, 12, color="reddish brown")
    put(m, "18674", 3, 8, 15, color="black")
    put(m, "3941", 3, 8, 16, color="reddish brown")
    put(m, "18674", 3, 8, 19, color="black")
    put(m, "14769", 3, 8, 20, color="reddish brown")

    # Mainmast stub at x=3..4, z=14..15 (height 16 plates: 8..24)
    put(m, "3941", 3, 14, 8, color="reddish brown")
    put(m, "18674", 3, 14, 11, color="black")
    put(m, "3941", 3, 14, 12, color="reddish brown")
    put(m, "18674", 3, 14, 15, color="black")
    put(m, "3941", 3, 14, 16, color="reddish brown")
    put(m, "18674", 3, 14, 19, color="black")
    put(m, "3941", 3, 14, 20, color="reddish brown")
    put(m, "14769", 3, 14, 23, color="reddish brown")

    return m
