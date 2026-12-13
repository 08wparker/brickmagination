from brickagent import Assembly
from brickmagination.kit import put, footprint

def build():
    m = Assembly("small_red_mushroom")

    # 1. Grassy base: 6x6 green plate + 4 dark green 1x1 corner moss plates
    put(m, "3958", 0, 0, 0, color="green")
    for x, z in [(0, 0), (5, 0), (0, 5), (5, 5)]:
        put(m, "3024", x, z, 1, color="dark green")

    # 2. Stem: two stacked white 2x2 round bricks in the center
    put(m, "3941", 2, 2, 1, color="white")
    put(m, "3941", 2, 2, 4, color="white")

    # 3. Gills: tan 4x4 plate centered on top of stem
    put(m, "3031", 1, 1, 7, color="tan")

    # 4. Cap lower dome (plates 8 to 11): 2x2 core, 4x 1x1 corners, 4x 2x2 45-degree slopes
    put(m, "3003", 2, 2, 8, color="red")
    for x, z in [(1, 1), (4, 1), (1, 4), (4, 4)]:
        put(m, "3005", x, z, 8, color="red")

    # Slopes around the core, overhanging 1 stud on cardinal sides
    put(m, "3039", 2, 0, 8, rot=0, color="red")    # North (-z), high end +z
    put(m, "3039", 2, 4, 8, rot=180, color="red")  # South (+z), high end -z
    put(m, "3039", 0, 2, 8, rot=270, color="red")  # West (-x), high end +x
    put(m, "3039", 4, 2, 8, rot=90, color="red")   # East (+x), high end -x

    # 5. Cap upper dome (plates 11 to 14)
    put(m, "3031", 1, 1, 11, color="red")

    # 4 white 1x1 round tiles at the diagonal corner studs
    for x, z in [(1, 1), (4, 1), (1, 4), (4, 4)]:
        put(m, "98138", x, z, 12, color="white")

    # 4 red 1x2 cheese slopes along the four edges
    # Check footprint of 85984 just in case
    w0, d0 = footprint("85984", 0)
    if (w0, d0) == (2, 1):
        put(m, "85984", 2, 1, 12, rot=0, color="red")    # North (-z)
        put(m, "85984", 2, 4, 12, rot=180, color="red")  # South (+z)
        put(m, "85984", 1, 2, 12, rot=270, color="red")  # West (-x)
        put(m, "85984", 4, 2, 12, rot=90, color="red")   # East (+x)
    else:
        put(m, "85984", 2, 1, 12, rot=90, color="red")
        put(m, "85984", 2, 4, 12, rot=270, color="red")
        put(m, "85984", 1, 2, 12, rot=0, color="red")
        put(m, "85984", 4, 2, 12, rot=180, color="red")

    # Center crown: 2x2 red plate + 2x2 red round tile
    put(m, "3022", 2, 2, 12, color="red")
    put(m, "14769", 2, 2, 13, color="red")

    return m
