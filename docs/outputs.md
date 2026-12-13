# What a run produces

Everything a command writes goes under `runs/` (git-ignored, or the folder you give with `--out`). What matters to someone who
wants to build the model: **the instructions PDF and the `.mpd` file**. The rest is a record of how it was made. Read from real
runs, December 2026.

Finished booklets from real runs, with their piece counts, costs and times, are collected in the [manuals library](../examples/manuals/README.md).

## After `brickmagination run "a small yellow duck"`

```
runs/20261212-110907-a-small-yellow-duck-gemini-4-hydrogen/
├── small_yellow_duck_instructions.pdf   BUILDER: the step-by-step booklet (cover with three views, parts list, one page per step)
├── small_yellow_duck.mpd                BUILDER: the model with steps, open it in LDraw/LPub3D/Studio-style viewers
├── small_yellow_duck_cover.png          the cover image alone (the reference image goes here if you gave one)
├── final_home.png                       render of the final model, three-quarter view
├── build.py                             the final (last valid) build script: re-run with `brickmagination instructions <folder>`
├── model.mpd                            the same model without step breaks (what build.py produces)
├── result.json                          the summary, fields below
├── instructions_result.json             booklet details: files, steps, pages, part count, seconds per stage
├── prompt.txt                           your prompt (reference.png/jpg too if you gave --image)
├── brief.json                           the model's plan: size, masses, symmetry, views, target piece count
├── palette.json                         the parts and colours the engine allowed in this run
├── build_01.py, build_02.py ...         every script version the model wrote
├── model_01.mpd, model_02.mpd ...       the model each version produced (absent if the script crashed)
├── report_01.json, report_02.json ...   the engine's verdict on each version (ok, issues, part counts, stats) or the traceback
├── renders/                             images the model looked at (v01_front.png, v01_sheet01.png ...) and LPub3D's own log
├── transcript.jsonl                     the whole conversation: text and tool calls, no images, no API key
└── log.out                              output of the LPub3D launches (macOS prints harmless preference warnings)
```

`brickmagination build` writes the same without the booklet files. `brickmagination refine` adds `refine_01/`, `refine_02/` (one folder per
review round) and `refine_result.json` (scores before and after, cost, accepted or not) and keeps the better build in
`build.py` / `model.mpd`.

### `result.json`

| field | meaning |
|---|---|
| `model`, `prompt` | what you asked, and which model |
| `valid` | the last kept build passed the engine check, is one connected piece and is within the part cap |
| `parts`, `components` | piece count; connected pieces (1 when valid) |
| `versions`, `kept_version`, `turns`, `views` | scripts written, which one was kept (only when a cap stopped the run), model turns, render calls |
| `input_tokens`, `output_tokens` | tokens used (output includes thinking) |
| `est_cost_usd` | estimate at list price; `est_cost_capped_basis_usd` is the higher figure the cost cap uses (Gemini input at 1.25x) |
| `caps` | the limits in force: `max_turns`, `max_cost_usd`, `wall_clock_s`, `max_output_tokens`, `max_renders` |
| `seconds`, `stop_reason` | build time; `finished`, or the cap or error that stopped it (`max_cost`, `wall_clock`, `max_turns`, `no_tool_calls`, `error` ...) |
| `final_issues`, `final_home_render` | engine issues still open, and the render file |
| `instructions` | `pdf`, `pages`, `steps`, `seconds`; or `instructions_error` if the booklet failed |

`result.json` and `instructions_result.json` hold absolute paths on your machine. Strip them before sharing a folder
(the copies in `examples/` are trimmed).

## After `brickmagination inventory --sets 31108-1 10698-1`

```
inventory/                git-ignored; never committed
├── palette.json          {part: {colour: pieces you own}}, same format as the basic palette (read by the engine as BRICKAGENT_SET)
├── summary.txt           rules used, rows and pieces before and after, top shapes and colours, what was dropped and why
├── dropped.csv           every dropped row: reason, part, name, colour, quantity
└── cache/sets/<set>.json raw Rebrickable answer per set, so reruns are offline
```

A run made with `--palette` copies the palette it used to `palette.json` in the run folder, and `result.json` gains `palette_file`
and `pieces_available`.

## After `brickmagination compare "prompt" --models a,b`

```
runs/<time>-compare-<prompt>/
├── comparison.md        one table row per model: valid, parts, turns, tokens, cost, seconds, stop reason
├── contact_sheet.png    the final renders side by side
└── <model>/             one run folder per model, laid out as above (without the booklet)
```

## After `brickmagination run-modules "prompt"`

```
runs/<time>-modules-<prompt>-<model>/
├── plan.json            the module plan: names, descriptions, target parts, which are hard
├── modules/<name>/      one run folder per module (build.py, model.mpd, module_result.json, transcript, ...)
├── build.py             generated join script: places every module at its offset (it runs modules/*/build.py)
├── model.mpd, final_home.png, brief.json, palette.json, prompt.txt, log.out
├── <title>_instructions.pdf, <title>.mpd, <title>_cover.png, instructions_result.json
└── result.json          as above plus `mode` ("by-components"), per-module cost and parts, `pool_movements` (how budget moved
                         between modules) and `join`
```

## After a multi-provider comparison

```
runs/<time>-providers-<prompt>/
└── <provider>-<model>/  one run folder per provider and model, laid out as in the first tree (the booklet only for builds that were valid)
```

In these folders `model` in `result.json` is written `provider:model`, and a build that never became valid has `parts: 0` and
the reason in `stop_reason`. No summary table was in the folder when this was written; compare the `result.json` files.
