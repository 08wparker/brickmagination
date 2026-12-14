# Phase 0 findings: BrickAgent engine

Run on this Mac (Python 3.12, brickagent 0.1.0, bricknet, pybullet, LPub3D installed, Node v25.6). Every claim
below comes from code run on 2026-12-12; "not tested" is stated where that applies. Tests: `uv run pytest
tests/test_engine_guards.py -v` gives **12 passed, 2 xfailed**.

## Verdict: GO, with two gaps the plan must cover itself

The engine rejects floating bricks, overlaps, over-stock, absent colours, absent parts and a tipping build, and its
output renders in LPub3D. Two kinds of bad build it accepts (below) need our own check.

## Guard results

| Case | Result | How it fails |
|---|---|---|
| Sound 6-part wall | pass | |
| Floating brick (30 plates up) | rejected | `unstable component ... 164 LDU above #4 ...` (2 components, falls in sim) |
| Overlapping bricks (shifted 1 stud) | rejected | `collision: ... bounds overlap 60 x 28 x 40 LDU` |
| Half-stud off-grid stack | rejected | `collision` (studs hit the lower brick's walls), not "unconnected" |
| Top-heavy cantilever (1x1 column, 1x8 beam, 2x4 at the end) | rejected | `unstable component top level: moved more than 3 LDU` |
| Over stock (2 used, 1 allowed) | rejected | `stock: 3001, color 4: used 2, available 1` |
| Colour absent from stock file | rejected | `stock: 3001, color 1: used 1, available 0` |
| Part absent from stock file | rejected earlier, at `add()` | `KeyError: '3003' is not in the set` |
| **Brick resting on a smooth tile, no stud connection** | **ACCEPTED** (xfail) | 2 components, stable, so it passes |
| **Two loose bricks side by side on the ground** | **ACCEPTED** (xfail) | each component is stable on the ground |

**Surprise:** the engine does not require the model to be one connected piece. Anything that stays put under gravity
passes, including separate pieces and a piece merely resting on another. Connectivity is only enforced for
connections the code itself authored via `attach()` (inexact or missing authored contacts are errors). Phase 3/4
should add our own "exactly one connected component" check using `connections(model).components`, and probably
refuse `add()`-placed (non-`attach`) bricks unless they end up in the main component. Note that a brick stacked on
exact grid via plain `add()` is detected as connected (1 component of 2) and passes, which is correct.

## 3a. Supported parts

`catalog._keys()` lists 14,441 supported stems (includes printed/sticker variants). By name:

- Bricks: all of 1x1, 1x2, 1x3, 1x4, 1x6, 1x8, 1x10, 1x12, 2x2, 2x3, 2x4, 2x6, 2x8, 2x10 present (22 plain `brick NxM`
  sizes total, up to 12x24).
- Plates: 34 plain sizes, 1x1 to 6x24, incl. 1x1..1x12, 2x2..2x16, 4x4..4x12, 6x6..6x16, 8x8. No plain 1x16 plate (the part does not exist in LDraw as such).
- Tiles: the common ones exist but are titled "with groove" (3070b 1x1, 3069b 1x2, 2431 1x4, 3068b 2x2) plus 87079 2x4,
  63864 1x3, 6636 1x6, 4162 1x8, 1751 4x4. 1877 stems start with "tile" mostly printed variants.
- Slopes: all requested present: 3040(b), 3039, 3037, 3298, 4286, 3665(a), 3660(b). Also 3038, 3299, 3300, 3045,
  3046, 3678, 3684, 3685, 3688, 15068, 11477, 54200, 85984. 776 stems begin with "slope brick".
- Round: 3062b, 3941, 4032a, 6141 (alias target of 4073), 98138 round tile, 85861, 18674. Only 9 "brick round" stems total.
- Also present: 2357 corner brick, 3659 arch 1x4, 49 arch stems, 125 wedge stems, 1017 technic stems.
- Aliases resolve (4073 -> 6141, 3040 -> 3040b). **Missing:** 3245 (only 3245c exists), 3756. Nothing common otherwise.

## 3b. Colours

`color()` takes an LDraw int or a name; names are case-, space-, underscore- and hyphen-insensitive. Catalog
holds 258 names (colors.json has 322 entries). Notable codes: red 4, blue 1, green 2, black 0, yellow 14,
white 15, tan 19, orange 25, lime 27, brown 6, reddish brown 70, dark red 320, `dark bluish gray` 72, `light bluish
gray` 71. **Trap:** `dark gray` is 8 and `light gray` is 7 (the old greys), not the modern bluish greys. Numeric
strings ("16") are rejected; unknown names raise `KeyError` listing near names.

## 3c. Sub-models

`write()` to `.mpd` emits separate `0 FILE leg.ldr` blocks, one per distinct Assembly definition, shared when the
same Assembly is added twice (`.ldr` output is flattened). Example (table, one plate + two copies of a 2-brick leg):

```
0 FILE main.ldr
1 72 0 -32 0 ... 3035.dat
1 16 -60 0 0 ... leg.ldr
1 16 60 0 0 ... leg.ldr
0 FILE leg.ldr
1 4 0 0 0 ... 3003.dat
1 4 0 -24 0 ... 3003.dat
```

`check()` flattens through sub-assemblies correctly (5 parts, passes), and LPub3D rendered this MPD fine (viewed PNG).
Good for instruction sections. Sub-assembly names become file names, so keep them unique and filename-safe.

## 3d. Mirror

`Assembly.mirror("x")` on a 3-part asymmetric build (plate + 1x2 + 1x1) negated every x position and
`check()` passed (3 parts). Mirrored parts use native counterparts and raise `NoMate` if none exists (not exercised).
Mirroring is about the origin (`about=` in LDU), so adding a mirrored copy of an off-centre build on top of the original collides; set `about` deliberately.

## 3e. check() timing

Staggered 2-wide wall, warm process, three runs each: 11 parts 0.03-0.07 s; 61 parts 0.03 s; 201 parts 0.06 s.
Cheap. (Not measured: wide/branching builds with many components, or the 1 GB mesh first-load cost in a cold process;
the whole test file runs in about 11 s including a LPub3D render and subprocesses.)

## 3f. view()

Does not run: `KeyError: 'BRICKAGENT_LDRAW'` (needs an LDraw library path env var, plus Node, three.js deps and Mesa
per the plan). Not pursued as instructed; use LPub3D.

## 3g. Stock enforcement

Yes, both ways: a part not in the stock JSON cannot even be resolved (`KeyError ... is not in the set`, also by
name: `brick 2x2` fails), and a colour not listed for a part fails `check()` with `available 0`. `None` as a count
means unlimited (4 bricks passed). Stock is read once per process from `BRICKAGENT_SET`, so tests use subprocesses.

## LPub3D

`write(wall, "wall.mpd", check=True)` then `LPub3D --liblego -i out.png -w 800 -h 800 --viewpoint home wall.mpd` saved
a PNG in about 1 s; viewed it: plate base plus two staggered tan courses, studs on top, as built. Covered by
`test_lpub3d_renders_engine_output` (skipped if LPub3D is absent). Run from a scratch cwd: LPub3D drops a `log.out` in the cwd.

## Other notes for later phases

- Coordinates: part origins sit at the TOP of bricks/plates (tile bounds y 0..8, brick -4..24 incl. studs), so
  `at(x, y, z)` placement by hand is easy to get wrong; prefer `attach()`.
- `check()` prints "N parts" to stdout on success; strip or redirect in the CLI.
- Error messages are detailed and name part index, location and LDU, good for feeding back to the model.
- pybullet needs `CFLAGS="-Dfdopen=fdopen"` to build here.

## Not verified

Behaviour with `contacts=`, `stability=False`, curved/Technic connectors, `mirror` with missing counterparts, very wide
builds (>200 parts across many components), cold-start timing, view() with a configured LDraw library.
