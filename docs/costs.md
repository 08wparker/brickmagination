# Costs and time

Measured from this project's own `runs/*/result.json`. **Every number is one run, December 2026.** Another run of the same prompt can
cost and take noticeably more or less; treat any single figure as one draw. These
are not benchmarks.

- **Cost** is `est_cost_usd`: tokens times Google's list price (gemini-4-hydrogen $1.50 in / $7.50 out per million tokens,
  gemini-4-neon $3 / $15, gemini-4-carbon $4 / $20), with output including thinking tokens. Google's pricing page says Gemini 4
  input is billed at **1.25x** the base rate. The estimate leaves that out; the "with 1.25x" column adds it, and the cost cap
  (`--max-cost`) always uses it. It has not been compared with a real bill, so check yours.
- **Build min** is wall-clock time of the model run. **Booklet** is the instruction PDF made by LPub3D afterwards.
- Pieces are the final valid build. "Not recorded" means no run folder holds the value.

## Whole builds, by size and model

| size | model | pieces | turns | cost | with 1.25x | build min | booklet pages | booklet min |
|---|---|---|---|---|---|---|---|---|
| duck | gemini-4-hydrogen | 42 | 6 | $0.43 | not recorded | 3.5 | 13 | 4.0 |
| red mushroom | gemini-4-hydrogen | 28 | 3 | $0.14 | $0.15 | 1.6 | 10 | 1.6 |
| ship 60 | gemini-4-hydrogen | 59 | 7 | $0.72 | $0.81 | 4.4 | 13 | 4.7 |
| ship 60 | gemini-4-neon | 60 | 5 | $1.14 | $1.25 | 6.2 | 13 | 4.5 |
| castle 60 | gemini-4-hydrogen | 53 | 5 | $0.26 | $0.28 | 2.5 | 11 | 2.7 |
| castle 60 | gemini-4-neon | 57 | 4 | $0.58 | $0.61 | 4.3 | 13 | 3.6 |
| castle 150 | gemini-4-hydrogen | 167 | 6 | $0.75 | $0.82 | 5.4 | 26 | 29.1 |
| castle 150 | gemini-4-neon | 170 | 7 | $1.60 | $1.80 | 9.2 | 28 | 30.6 |
| ship 150 | gemini-4-hydrogen | 170 | 9 | $1.58 | $1.80 | 8.6 | 29 | 34.9 |
| ship 150 | gemini-4-neon | 166 | 7 | $1.65 | $1.78 | 11.8 | 31 | 32.8 |
| castle 400 | gemini-4-neon | 449 | 9 | $3.98 | $4.53 | 14.9 | 77 | 17.8 |
| ship 400 | gemini-4-neon | 449 | 13 | $6.61 | $7.67 | 18.7 | 72 | 30.1 |
| galleon 1,000 | gemini-4-neon | 1,053 | 30 | $11.28 | $13.63 | 16.9 | 161 | 10.9 |

In short: about 30 to 60 pieces $0.14 to $1.14 and 2 to 6 minutes; 150 pieces $0.75 to $1.65 and 5 to 12 minutes; 400 pieces $4 to
$7 and 15 to 19 minutes; 1,000 pieces about $11 and 17 minutes. No 400 or 1,000-piece run was made on gemini-4-hydrogen.

**Booklet times.** The 150 and 400-piece booklet times above were recorded **before LPub3D renders were batched**: 18 to 35 minutes.
After batching, the 400-piece booklet takes about 1 minute (a later figure, not stored in a run folder, so not in the table). The
galleon's booklet was made after batching: 11 minutes, mostly the parts-list thumbnails.

### Other small runs

Earlier runs with earlier prompts and code, from `brickmagination compare`:

| prompt | model | pieces | turns | cost | build min |
|---|---|---|---|---|---|
| small red house | gemini-4-hydrogen / neon / carbon | 56 / 55 / 58 | 6 / 4 / 4 | $0.34 / $0.63 / $0.81 | 4.0 / 4.4 / 6.0 |
| small green tree | gemini-4-hydrogen / neon / carbon | 47 / 49 / 48 | 6 / 4 / 5 | $0.33 / $0.37 / $0.89 | 3.7 / 2.9 / 6.2 |
| small pirate ship, no sail | gemini-4-hydrogen / neon / carbon | 60 / 60 / 60 | 10 / 13 / 13 | $0.84 / $3.23 / $5.09 | 5.2 / 10.4 / 23.6 |

gemini-4-carbon was the slowest and most expensive on every prompt here and is only used when named. `gemini-4-argon` returned
an error (retired).

## Whole versus by sections (150 pieces, gemini-4-hydrogen)

| subject | approach | pieces | turns | cost | build min | booklet pages |
|---|---|---|---|---|---|---|
| pirate ship | whole | 170 | 9 | $1.58 | 8.6 | 29 |
| pirate ship | by sections (`run-modules`) | 155 | 40 | $2.83 | 20.0 | 28 |
| castle | whole | 167 | 6 | $0.75 | 5.4 | 26 |
| castle | by sections (`run-modules`) | 163 | 24 | $1.45 | 13.1 | 27 |

Building by sections cost about 1.8 to 1.9 times as much and took about 2.3 to 2.4 times as long for these two subjects, with a similar
number of booklet pages (28 against 29, 27 against 26). One run each, and I did not compare the pictures; the sections path is experimental.

## Review rounds (`brickmagination refine`, up to 2 rounds)

| run | model | spent | rounds kept | overall score before / after | pieces before / after |
|---|---|---|---|---|---|
| castle | gemini-4-hydrogen | $0.60 | 2 of 2 | 0.872 / 0.917 | 53 / 51 |
| castle | gemini-4-neon | $1.80 | 1 of 2 | 0.887 / 0.979 | 57 / 52 |
| pirate ship | gemini-4-hydrogen | $1.02 | 2 of 2 | 0.884 / 0.928 | 59 / 59 |
| pirate ship | gemini-4-neon | $1.79 | 2 of 2 | 0.918 / 0.972 | 60 / 52 |

Average **$1.30 per build** (range $0.60 to $1.80). A round is kept only if the build stays valid and the measured scores improve;
the second round of the neon castle was discarded for that reason. The scores are rough measurements, and the visible change was
small; the gains show mostly in the tidiness and economy scores.

## Same prompt, seven models

Prompt: "a red fire engine with a grey extending ladder, black wheels and a white stripe, about 100 pieces". All seven builds were valid.
This is **one run per model**, so it is an illustration, not a ranking. Another run can differ a lot. Costs are list-price estimates
from token counts (Gemini input without the 1.25x). kimi-k3p1-pro has no list price in our table, so no cost is shown; its run was limited by a token cap instead. Pictures: [examples/fire-engine-providers](../examples/fire-engine-providers/).

| model | pieces | turns | est. cost | build time | booklet pages |
|---|---|---|---|---|---|
| claude-opus-5-5 | 83 | 4 | $0.38 | 2.1 min | 16 |
| kimi-k3 | 90 | 7 | $1.08 | 15.6 min | 16 |
| kimi-k3p1-pro | 104 | 21 | no list price | 12.5 min | 18 |
| qwen3p8-max | 94 | 13 | $1.26 | 17.1 min | 16 |
| gemini-4-neon | 108 | 5 | $0.74 | 6.8 min | 23 |
| gpt-6.1-sol | 100 | 11 | $0.29 | 3.6 min | 19 |
| gpt-6.2-astra | 100 | 8 | $0.62 | 2.1 min | 24 |

Note: gpt-6.3-astra was run once on a different 100-piece character figure (not published) with the same settings: valid, 100 parts, 13 turns, about $1.43 at list price (148,701 input / 5,931 output tokens, cache discounts not counted), 3.0 min build; not directly comparable with the rows above.

## Default caps and what to set

Defaults: `--max-cost 3.00`, `--max-turns 25`, `--wall-clock 1800` s, `--max-output-tokens 250000`, `--max-renders 20`, and a part
cap that follows the brief's target (the brief model is offered at most 60 pieces unless you pass `--max-parts`). A run that hits a cap
stops and keeps its last valid build. The values used for the runs above, which finished with room to spare, were:

| size | `--max-parts` | `--max-cost` | `--max-turns` | `--wall-clock` | `--max-renders` | observed |
|---|---|---|---|---|---|---|
| to about 60 | default | default (3.00) | default | default | default | $0.14 to $1.14 |
| about 150 | 175 | 5 | 40 | 3600 | 30 | $0.75 to $1.65 |
| about 400 | 460 | 12 | 60 | 7200 | 40 | $4.0 to $6.6 (cap basis $4.5 to $7.7) |
| about 1,000 | 1100 | 30 | 80 | 14400 | 50 | $11.3 (cap basis $13.6) |

Also `--max-output-tokens` 800000 for 400 pieces and 2000000 for 1,000. The cost cap uses the 1.25x figure, so set it at least that
high: the 400-piece ship needed $7.7 on that basis, so the old default of $3 would have stopped it early. Setting a cap two to
three times the cost you expect is cheap insurance, because a capped run is stopped, not refunded.
