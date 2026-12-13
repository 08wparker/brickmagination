# Brickmagination — build plan

A small command-line tool: **the LEGO you own + an image or a description → a buildable model and
step-by-step instructions**, using only common basic bricks. No website. MIT licence.

## Why this shape

Earlier attempts had a language model write brick coordinates directly and then tried to repair the
result by comparing renders. That never produced reliably buildable models. Research published in
October 2026 (BrickBench, BrickWright) found that the same models produce valid builds on close to
every prompt when they place bricks through an engine that rejects bad placements, against under 1%
to about 70% when they write the model file directly. So the model never writes coordinates here. It
drives an engine, and plain code measures the result.

Design rules:

- The engine decides what is valid (no collisions, real stud connections, stands up, within stock).
- Code measures quality where it can (symmetry, depth, proportions). The model judges the rest.
- Every stage is a separate command that reads and writes files, so any stage can be rerun alone.
- Every run writes a folder with its inputs, transcript, check results, renders and cost.
- Start with small whole builds and grow. Decide by experiment whether larger builds should be
  built whole and then split into modules, or built module by module.

## Pipeline (end state)

```
sets ──> inventory ──> palette.json
image / description ──> brief ──> references (optional) ──> build ──> review ──> consolidate ──> instructions
                                                             └──────── engine checks every edit ────────┘
```

| Stage | Module | What it does |
|---|---|---|
| Palette | `palette.py` | Built-in basic palette; later, set numbers → parts you own → reduced palette |
| Brief | `brief.py` | Expected shapes, proportions, symmetry, module split |
| References | `references.py` | Related known-good official models to learn from or start from |
| Build | `agent.py` | A frontier model places bricks through the engine until checks pass |
| Review | `review.py` | Measured quality checks plus model critique, a few bounded rounds |
| Consolidate | `consolidate.py` | Merge small pieces into larger ones, re-checking each merge |
| Instructions | `instructions.py` | Step order, modules, renders, PDF |
| Compare | `compare.py` | Same prompt across several models, side-by-side results |

## What we reuse

| Need | Tool | Licence |
|---|---|---|
| Build engine: connector placement, collision, connection, gravity, inventory cap, LDraw out | BrickAgent (`brickagent` on PyPI) | MIT |
| LDraw parsing, part meshes | BrickNet (`bricknet` on PyPI) | MIT |
| Parts per set, part categories, colours | Rebrickable API v3 | API key |
| Reference models | LDraw Official Model Repository (OMR) | CCAL (redistributable) |
| Renders and instruction PDF | LPub3D command line | GPL (separate program) |

Fallbacks if BrickAgent does not hold up: BrickLayer (the BrickWright SDK, MIT, no gravity check or
inventory cap, so we add those), or a small stud-grid engine of our own limited to the basic palette.

---

## Phase 0 — Engine go/no-go

**Goal:** confirm the engine works on a Mac and does what the plan assumes, before building on it.

- Install BrickAgent and fetch its part meshes.
- Hand-write a build of about 10 bricks and confirm it passes the checks.
- Confirm each of these is rejected: a floating brick, two overlapping bricks, a part over the stock
  limit, a top-heavy build that falls.
- Confirm it writes an LDraw file LPub3D can open.
- Find out: which basic parts it supports, whether it has any notion of sub-models, whether its
  renderer runs here or we render with LPub3D only, and how long a check takes.

**Exit:** all rejections work and LPub3D renders the output. If not, switch to a fallback engine and
repeat this phase.

**Deliverable:** `tests/test_engine_guards.py`, a short findings note.

## Phase 1 — Instructions from a known-good model

**Goal:** a correct model file becomes a readable instruction PDF. Built first because every later
phase is judged by looking at its output.

- Step ordering: bottom-up, small connected groups per step, never a piece before the one beneath it.
- Fixed camera so every page shares one angle and scale.
- LPub3D render and PDF export with timeouts, retries and stale-process cleanup.
- Cover page: finished model from three angles, then a parts list with counts and colours.

**Exit:** the Phase 0 hand-built model produces a PDF a person could follow.

## Phase 2 — Basic palette

**Goal:** a built-in parts list so nothing early depends on owning or listing sets.

- `--palette basic`: every basic shape the engine supports (bricks, plates, tiles, plain slopes,
  basic round pieces) in a fixed set of common colours. Needs no set numbers and no API key.
- Counts unlimited by default; `--stock N` caps every part at N.
- Shapes and colours live in a config file, which the later inventory phase reuses, so "basic"
  means the same thing in both modes.
- Write `palette.json` in the engine's stock format and a readable summary.

**Exit:** the engine enforces the basic palette (a non-basic part or an off-list colour is rejected).

## Phase 3 — Small whole builds (up to about 60 pieces)

**Goal:** description or image in, valid small model and instructions out, with one model.

- **Brief:** the model writes the expected proportions, symmetry axis if any, main masses, and what
  the subject looks like from front, side and top. Single module at this size.
- **Build loop:** the model gets the palette summary, the brief, and three tools: run a build
  script, run the engine check, look at renders. It loops until the check passes and it declares
  the build done, or it hits a turn or cost cap.
- **Provider layer:** one interface, first adapter only. Others come in Phase 5.
- Text prompt first, then image input.

- **One command, prompt to PDF:** `brickmagination run` chains brief → build → instructions, so a
  model-generated build goes through the instructions step (not only the hand-made samples).
- Share one LPub3D runner between the build loop's renders and the instructions module.
- Orchestrator re-runs the phase's scoped tests before sign-off.
- First local commit once the phase is signed off (nothing public).
- Build one generated model by hand from its PDF with real bricks, as the first physical check.

- **Caps and budget awareness:** per-run cost cap (`--max-cost`), total-token fallback, hard
  wall clock, render cap; the model is told its budget up front, after every tool call, and at
  75% / 90% of the tightest budget. A capped run keeps its last valid build.

**Exit:** five varied prompts each produce a valid build inside the palette and stock, with a PDF.

## Phase 4 — Quality: review and consolidate

**Goal:** builds that are valid become builds that look deliberate.

- **Measured checks (code):**
  - Mirror symmetry across the brief's axis, as a percentage, with the mismatched spots listed.
  - Depth against width and height. Flag flat reliefs, one-stud-thick walls and empty backs.
  - Bounding box against the brief's proportions.
  - Stray single pieces, holes in surfaces, colour speckle.
- **Model critique:** front, back, side and top renders beside the brief, with named fixes.
- **Rounds:** at most two or three. Keep the previous version and accept a round only if the
  measurements improve. Symmetry is advisory unless the brief declares it.
- **Consolidate:** merge adjacent same-colour pieces into larger ones that are in the palette and
  in stock (two 1x1 → one 1x2; three stacked plates → one brick). Re-run the engine check after
  each pass and undo any merge that makes the build invalid or unstable.

- **Review must catch what Phase 3 showed:** wall colour showing through a roof slope, gaps in a
  hull, features that do not fit the subject (smokestacks on a pirate ship).
- **Part cap:** both ships landed exactly on the 60-piece cap; check whether the cap is hurting
  quality and make it follow the brief's target instead of a fixed number.
- **Colour fallback:** when the reference colour is not in the palette (lime → green), choose the
  nearest palette colour deliberately and say so in the run output.
- **Instruction polish:** a new part partly hidden behind an older one must not be drawn over it;
  re-check the cover with a reference image; page numbering; unused space under the model;
  single-piece steps where merging is safe.

**Exit:** on the Phase 3 prompts, measured scores improve or hold, piece counts drop, and every
build still passes the engine.

## Phase 5 — Model comparison

**Goal:** find out which frontier models do this well, with numbers.

- Adapters for Anthropic, OpenAI and Google models. The exact Gemini model names are checked
  against Google's current documentation when the adapter is written.
- `compare` runs one prompt across the chosen models and writes a sheet: valid or not, pieces,
  rounds, measured quality scores, cost, time, final render.
- A fixed prompt set of 10 to 15 subjects, text and image, kept in the repo.

- Cost estimates apply the provider's real billing rules (Gemini 4 input is billed at 1.25× the
  base rate; not applied in Phase 3's estimates) and are checked once against an actual bill.
- Several runs per model per prompt before ranking; one run each is not enough to compare.
- Retired models (gemini-4-argon) are dropped from the default list.

- **Budget calibration from real examples:** run a small matrix (easy / medium / hard subject ×
  30 / 60 / 120-piece targets × models) with generous caps, and record for each run the cost,
  time, turns, and at which turn and cost the first valid build and the final build appeared.
  From that, set default caps per size tier (a table in config, not one fixed number), and
  report how much quality the spend after the first valid build actually bought.
- `--budget small|medium|large|N` picks a tier; the brief's target piece count picks one by default.

- **Size ladder (work up, stop where it breaks):** 60 → 150 → 400 pieces built whole, each rung
  run only after looking at the one below. Sizes for reference: small 60–150 (polybag, small
  box), medium 300–500 (typical set), large 1,000–1,500 (big set); 4,000+ is out of scope.
  Record where whole builds stop being valid, good-looking, or affordable.
- **Ladder subject: a pirate ship with no sails**, grown rung by rung (60: hull, deck, raised
  stern → 150: shaped bow, stern cabin with windows, mast stubs, railing → 400: multi-level stern,
  gun ports and cannons, keel taper, deck details → 1,000–1,500: full galleon hull with interior
  decks, captain's cabin, three masts with crow's nests and yards, figurehead, rowboat).
  **Control: a castle** at each rung (easy, rectangular), to separate "the approach broke" from
  "the subject is hard". The whole-vs-components decision is made rung by rung, not at the end.
- **Whole vs. sub-builds, same prompts at each rung from 150 up:** (a) build whole, then segment
  into modules for the instructions; (b) build by segment and join (needs the minimal Phase 8
  loop). Compare validity, review scores, a side-by-side look, cost, time, and rework. Decision
  rule: use whole-then-segment up to the largest size where it is still valid and within about
  1.5× the cost of (b); above that, build by segment. 1,000+ is only attempted by segment.

**Exit:** a results table from real runs, and a default model chosen from it.

## Phase 6 — Reference lookup

**Goal:** learn from, or start from, related known-good models when they exist.

- Search the official model repository by subject and theme. Rebrickable is used only to find
  candidates, since it does not serve model geometry.
- Give the model one to three references as renders, proportions and notes on how the main shapes
  were built.
- If one is close, reduce it to the palette and let the model adapt it instead of starting empty.
- No good match → build from the brief alone.
- Official repository models may be built off. Fan designs are inspiration only and are never
  copied or redistributed.

**Exit:** comparison runs with and without references show whether they help, and by how much.

## Phase 7 — Medium builds and modules (about 150 to 500 pieces)

**Goal:** instructions organised the way real LEGO booklets are, in modules.

- **Segment after:** split a finished build into modules for the instructions (connected regions
  along the brief's main masses), written as sub-models so LPub3D gives each its own section.
  Mirrored modules are built once and shown "×2".
- Consolidation stays inside a module so the split survives.
- Review runs per module and on the whole.

- **Budget for modules (segment-after):** one build budget for the whole model, sized by tier;
  module review rounds draw from a separate, smaller review budget.

**Exit:** medium builds produce a sectioned PDF, each module one connected piece, the whole stable.

## Phase 8 — Large builds (about 1,000 to 1,500 pieces)

**Goal:** settle whether to build whole and segment, or build by segment.

- **Build by segment:** the brief fixes each module's size, position and attachment studs before
  building. Modules are built and reviewed separately, then joined, and the engine checks the
  joined whole and each stage of assembly.
- Run both approaches on the same prompts and keep whichever measures better on validity, quality
  scores, cost and rework.

- **Budget allocation across sub-builds (build-by-segment):** the run has one total budget. The
  brief assigns each module a share in proportion to its target piece count, weighted up for
  modules it marks as hard (curves, overhangs, joins); a reserve (about 20%) is held back for
  joining and whole-model review. A module that finishes under budget returns the remainder to
  the pool; one that exhausts its share keeps its last valid version and may draw from the
  reserve once. Each module's loop sees its own budget line and the pool's.
- Compare total cost and time of build-by-segment against build-whole on the same prompts, using
  the Phase 5 calibration as the baseline.

**Exit:** a measured answer, and that approach becomes the default above a size threshold.

## Phase 9 — Inventory from your own sets

**Goal:** turn sets you own into a small, practical list of parts.

**Status: built** (`src/brickmagination/inventory.py`, `bmag inventory`, `--palette` on every build command). Choices that differ from
the first sketch below: the defaults keep everything you own (minimum count 1, no colour limit, colours are any the engine knows)
because the rule is a strict AND with what you own. Drop one-offs, the top-K colours and the basic colour list are flags
(`--min-count`, `--top-colours`, `--colours basic`). Mould variants (3062a to 3062b) are counted as the basic shape; printed parts
are dropped unless `--include-printed`. Checked on two real sets: see `docs/outputs.md` for the files it writes.

- Fetch parts for each set number, total by part and colour, cache on disk.
- Reduce, each rule adjustable in the Phase 2 config file:
  - **Basic shapes only:** bricks, plates, tiles, plain slopes, basic round pieces. Everything else
    is dropped (Technic, minifigure parts, hinges, printed and one-purpose pieces).
  - **Drop one-offs:** any part-and-colour with fewer than N pieces (default 4).
  - **Limit colours:** keep the top K colours by piece count (default 8). Optional merging of
    near-identical shades, off by default.
  - **Engine support:** drop parts the engine cannot place.
- Write `palette.json` in the engine's stock format and a readable summary of what was kept and
  what was dropped, with counts.

- An earlier prototype (not part of this repository) had a set-and-parts fetch, a totals-across-sets
  step and a Rebrickable → LDraw colour mapping that can be rewritten here.

**Exit:** two or three real sets produce a palette, and the engine enforces it.

## Phase 10 — Release

- README with install steps, a worked example and honest limits.
- Example outputs in the repo.
- Licence file, and notices for the tools and data it depends on.
- Publish on GitHub.

---

## Testing

- Scoped tests per module, run against the files that changed.
- Engine guard tests (Phase 0) stay in the suite permanently.
- Inventory reduction on a cached fixture set, so tests do not call the API.
- Consolidation on small hand-built grids: merges happen, validity holds, stock is never exceeded.
- Step ordering: no piece is placed before the one beneath it.
- Review measurements on hand-built cases with known answers (a symmetric build scores 100%, a flat
  wall is flagged).

## Earlier prototype

An earlier, separate prototype (not in this repository) had working LPub3D flags, cover-page code, an
LDraw flatten/rasterise/retile converter and downloaded official example models. Ideas from it were
rewritten in Python here where they were needed; none of its code is included.

## Known risks

- **The engine is new.** Phase 0 exists to find out early.
- **Valid is not the same as good-looking.** The research found design quality is the open gap.
  Expect recognisable, blocky models.
- **A basic palette limits detail.** No minifigures, and curves become steps.
- **Reference coverage is patchy.** Many subjects will have no close official model.
- **Refinement can stall or make things worse.** Rounds are capped and only accepted on measured
  improvement.
- **Joining modules is the hard part of building by segment.** Attachment studs are fixed up front
  and the engine checks every join.
